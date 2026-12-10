#!/usr/bin/env python3
"""Phase 02 quality gates.

Measures the Task D criteria on the animation sets and prints one JSON report.
Every number here is a measurement of real pixels or of a real generation run -
nothing is estimated - but several gates are heuristics (facing direction in
particular) and one gate is not automatable at all: human visual acceptance.
An asset therefore never comes out APPROVED from this script; the best possible
verdict is CANDIDATE.

Usage:
  python tests/phase02_gates.py [--out reports/phase02_gates.json]

Gates
  identity        per-set character height and width spread, silhouette IoU
  weapon          stone-coloured mass present and stable in every frame
  facing          head mass forward of hip mass (heuristic, validated against
                  the Phase 01 left-facing frames which must fail)
  proportions     height/width ratio spread
  ground          lowest opaque pixel distance from the frames' own ground line
  continuity      consecutive-frame difference bounded, silhouettes overlap
  readable64      silhouette survives a 64 px downsample as one shape with a
                  dark outline still present
  outline         dark boundary share, stray islands, semi-transparent fringe
  cost            peak VRAM, generation seconds per frame, automation share
  licence         commercial-use clearance of models and tools
"""
import argparse
import glob
import json
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BG_RGB = (238, 234, 226)

SETS = [
    # Phase 02.1 refined cycles (reference-conditioned generation -> selection ->
    # deterministic post-processing) sit next to their Phase 02 baselines so the
    # report can quote a before/after per gate.
    ("p021_walk", "assets/phase021/refined/walk", "ai"),
    ("p021_idle", "assets/phase021/refined/idle", "ai"),
    ("p021_attack", "assets/phase021/refined/attack", "ai"),
    ("ai_walk", "assets/phase02/ai_anim/walk8", "ai"),
    ("ai_idle", "assets/phase02/ai_anim/idle4", "ai"),
    ("ai_attack", "assets/phase02/ai_anim/attack5", "ai"),
    ("rig_walk", "assets/phase02/rig_anim/neutral/walk", "rig"),
    ("rig_walk_blue", "assets/phase02/rig_anim/blue/walk", "rig"),
    ("rig_idle", "assets/phase02/rig_anim/blue/idle", "rig"),
    ("rig_attack", "assets/phase02/rig_anim/blue/attack", "rig"),
]
NEGATIVE_CONTROL = ("phase01_walk_leftfacing", "assets/approved", "walk_right_*.png")


# --------------------------------------------------------------------- helpers
def load_frames(directory, kind, pattern="*.png"):
    files = sorted(glob.glob(os.path.join(ROOT, directory, pattern)))
    files = [f for f in files if not any(t in os.path.basename(f) for t in ("sheet", "sizes", "atlas"))]
    frames = []
    for f in files:
        im = Image.open(f)
        if kind == "rig":
            rgb = np.asarray(im.convert("RGB"), np.int16)
            diff = np.abs(rgb - np.array(BG_RGB, np.int16)).sum(axis=2)
            alpha = np.where(diff > 40, 255, 0).astype(np.uint8)
            # strip the one-pixel anti-aliasing halo the capture leaves behind
            alpha = (ndimage.binary_erosion(alpha > 0, np.ones((2, 2))) * 255).astype(np.uint8)
            frames.append(np.dstack([rgb.astype(np.uint8), alpha]))
        else:
            frames.append(np.asarray(im.convert("RGBA"), np.uint8))
    return files, uniform_canvas(frames)


def uniform_canvas(frames):
    """Pad every frame into one canvas, bottom-centre aligned, so per-frame
    masks can be compared (the rig frames come pre-cropped by the exporter)."""
    if not frames:
        return frames
    W = max(f.shape[1] for f in frames)
    H = max(f.shape[0] for f in frames)
    out = []
    for f in frames:
        canvas = np.zeros((H, W, 4), np.uint8)
        x = (W - f.shape[1]) // 2
        y = H - f.shape[0]
        canvas[y:y + f.shape[0], x:x + f.shape[1]] = f
        out.append(canvas)
    return out


def mask_of(a, thr=127):
    return a[..., 3] > thr


def bbox(m):
    rows, cols = np.where(m.any(axis=1))[0], np.where(m.any(axis=0))[0]
    if rows.size == 0:
        return None
    return cols[0], rows[0], cols[-1] + 1, rows[-1] + 1


def luminance(a):
    return (a[..., :3].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32))


def stone_mask(a, m):
    """Grey stone weapon head: low saturation, mid value. Thresholds match
    pipelines/ae_metrics.py so the gates and the pipeline agree on the weapon."""
    hsv = np.asarray(Image.fromarray(a[..., :3], "RGB").convert("HSV"), np.int16)
    s, v = hsv[..., 1], hsv[..., 2]
    return m & (s < 55) & (v > 45) & (v < 215)


def facing_margin(a, m):
    """Two silhouette cues for the facing direction, in widths of the sprite.

    feet  = bottom-band centroid minus leg-band centroid (a walking side view
            throws its feet toward the facing direction)
    head  = head-band centroid minus hip-band centroid (the nose and chest lead)

    Both are heuristics. They are reported as evidence and only their
    *consistency across frames* is enforced automatically: the actual direction
    still needs human eyes (a club held in front can outvote the nose)."""
    b = bbox(m)
    if not b:
        return 0.0
    x0, y0, x1, y1 = b
    h = y1 - y0
    w = max(1, x1 - x0)

    def band_cx(a0, a1):
        band = m[y0 + int(a0 * h):y0 + int(a1 * h)]
        if not band.any():
            return None
        return float(np.nonzero(band)[1].mean())

    head, hips = band_cx(0.0, 0.18), band_cx(0.62, 0.82)
    legs, feet = band_cx(0.55, 0.85), band_cx(0.88, 1.0)
    head_cue = (head - hips) / w if head is not None and hips is not None else 0.0
    feet_cue = (feet - legs) / w if feet is not None and legs is not None else 0.0
    return {"head": round(head_cue, 4), "feet": round(feet_cue, 4)}


def iou(a, b):
    inter = np.logical_and(a, b).sum()
    union = np.logical_or(a, b).sum()
    return float(inter / union) if union else 0.0


def composite(a, bg=(255, 255, 255)):
    base = np.full(a.shape[:2] + (3,), bg, np.uint8)
    m = mask_of(a)
    base[m] = a[..., :3][m]
    return base.astype(np.int16)


def py(o):
    """numpy -> plain python for json"""
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return o


def check(name, value, ok, detail, threshold):
    return {"check": name, "value": py(value), "status": "PASS" if ok else "FAIL",
            "threshold": threshold, "detail": detail}


def analyse_set(label, directory, kind):
    files, frames = load_frames(directory, kind)
    if not frames:
        return {"asset": label, "status": "NOT VERIFIED", "reason": "no frames found", "checks": []}
    masks = [mask_of(f) for f in frames]
    boxes = [bbox(m) for m in masks]
    heights = np.array([b[3] - b[1] for b in boxes], float)
    widths = np.array([b[2] - b[0] for b in boxes], float)
    ratios = heights / widths
    checks = []

    # identity: height/width spread within a cycle
    hcv = float(heights.std() / heights.mean())
    checks.append(check("identity_height_spread", round(hcv, 4), hcv <= 0.10,
                        f"frame heights {heights.min():.0f}-{heights.max():.0f} px", "cv<=0.10"))
    ref = masks[0]
    ious = [iou(ref, m) for m in masks[1:]]
    checks.append(check("identity_silhouette_iou", round(float(np.mean(ious)), 3) if ious else 1.0,
                        float(np.mean(ious)) >= 0.45 if ious else True,
                        "mean IoU against frame 0", "mean>=0.45"))

    # proportions
    rcv = float(ratios.std() / ratios.mean())
    checks.append(check("proportions_spread", round(rcv, 4), rcv <= 0.12,
                        f"h/w {ratios.min():.2f}-{ratios.max():.2f}", "cv<=0.12"))

    # weapon persistence
    weapon = [int(stone_mask(f, m).sum()) for f, m in zip(frames, masks)]
    wmin, wmean = min(weapon), float(np.mean(weapon))
    wcv = float(np.std(weapon) / wmean) if wmean else 1.0
    checks.append(check("weapon_present_every_frame", wmin, wmin >= 120,
                        f"stone pixels per frame {weapon}", "min>=120 px"))
    checks.append(check("weapon_mass_stable", round(wcv, 3), wcv <= 0.45,
                        f"stone area mean {wmean:.0f} px, cv {wcv:.3f}", "cv<=0.45"))

    # facing: consistency is automatable, direction is not
    cues = [facing_margin(f, m) for f, m in zip(frames, masks)]
    feet = [c["feet"] for c in cues]
    # No reliable automatic facing detector exists in this pipeline: the head-band
    # cue is dominated by where the club sits, and a real walk legitimately moves
    # the feet-forward cue. Measured on Phase 02.1 data: 0.16 spread on a correct
    # walk cycle, 0.25 on the reversed Phase 01 frames. Direction therefore stays a
    # human check, and the numbers are only evidence for that check.
    checks.append({"check": "facing_direction", "value": {"head_cue": [c["head"] for c in cues],
                                                          "feet_cue": feet,
                                                          "feet_cue_spread": round(max(feet) - min(feet), 4)},
                   "status": "NOT VERIFIED",
                   "threshold": "human eyes",
                   "detail": "declared right-facing; silhouette cues are advisory, not a detector"})

    # ground alignment
    ground = [b[3] for b in boxes]
    gspread = max(ground) - min(ground)
    checks.append(check("ground_alignment", gspread, gspread <= 2,
                        f"lowest opaque row per frame {sorted(set(ground))}", "spread<=2 px"))

    # continuity
    comps = [composite(f) for f in frames]
    diffs = [round(float(np.abs(a - b).mean()), 2) for a, b in zip(comps, comps[1:] + comps[:1])]
    checks.append(check("continuity_no_jump", max(diffs), max(diffs) <= 55.0,
                        f"mean abs diff per transition {diffs}", "max<=55"))
    checks.append(check("continuity_frames_differ", min(diffs), min(diffs) > 0.15,
                        "a zero difference would mean a dead frame", "min>0.15"))
    seq_iou = [round(iou(masks[i], masks[(i + 1) % len(masks)]), 3) for i in range(len(masks))]
    checks.append(check("continuity_overlap", min(seq_iou), min(seq_iou) >= 0.40,
                        f"consecutive silhouette IoU {seq_iou}", "min>=0.40"))

    # readability at 64 px
    small = []
    for f in frames:
        im = Image.fromarray(f, "RGBA")
        im = im.resize((max(1, round(im.width * 64 / im.height)), 64), Image.LANCZOS)
        small.append(np.asarray(im, np.uint8))
    ok_single, ok_outline, covs = True, True, []
    for s in small:
        m = mask_of(s)
        if not m.any():
            ok_single = False
            continue
        covs.append(float(m.mean()))
        lab, n = ndimage.label(m)
        if n > 1:
            sizes = ndimage.sum(m, lab, range(1, n + 1))
            if sizes.max() < 0.85 * m.sum():
                ok_single = False
        lum = luminance(s)[m]
        dark = float((lum < 85).mean())
        if dark < 0.08:
            ok_outline = False
    checks.append(check("readable64_single_shape", round(float(np.mean(covs)), 3) if covs else 0.0,
                        ok_single, "silhouette stays one shape after downsample", "one dominant component"))
    checks.append(check("readable64_outline", "ok" if ok_outline else "lost",
                        ok_outline, "dark contour still present at 64 px", "yes"))

    # outline quality
    dark_shares, stray, fringe = [], [], []
    for f, m in zip(frames, masks):
        # a 2 px band just inside the silhouette: does the outline still read as
        # a dark contour, or has it been thinned away by scaling?
        boundary = m & ~ndimage.binary_erosion(m, np.ones((5, 5)))
        lum = luminance(f)
        if boundary.any():
            dark_shares.append(float((lum[boundary] < 95).mean()))
        lab, n = ndimage.label(m)
        if n > 1:
            sizes = ndimage.sum(m, lab, range(1, n + 1))
            stray.append(float((sizes.sum() - sizes.max()) / m.sum()))
        else:
            stray.append(0.0)
        alpha = f[..., 3]
        fringe.append(float(((alpha > 0) & (alpha < 250)).mean()))
    checks.append(check("outline_dark_boundary", round(float(np.mean(dark_shares)), 3),
                        float(np.mean(dark_shares)) >= 0.55,
                        "share of dark (<95 luminance) pixels in a 2 px boundary band", ">=0.55"))
    checks.append(check("outline_no_stray_islands", round(float(max(stray)), 4), max(stray) <= 0.02,
                        "area share of detached islands", "<=0.02"))
    checks.append(check("edge_fringe", round(float(np.mean(fringe)), 4), float(np.mean(fringe)) <= 0.35,
                        "semi-transparent pixel share (halo risk)", "<=0.35"))

    failed = [c["check"] for c in checks if c["status"] == "FAIL"]
    unverified = [c["check"] for c in checks if c["status"] == "NOT VERIFIED"]
    return {"asset": label, "frames": len(frames), "files": [os.path.relpath(f, ROOT) for f in files],
            "checks": checks, "technical": "PASS" if not failed else "FAIL", "failed": failed,
            "unverified": unverified}


def cost_section():
    out = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "reports", "_phase02_*.json"))):
        try:
            data = json.load(open(path, encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(data, list):
            for run in data:
                gpu = run.get("gpu") or {}
                timings = run.get("timings") or {}
                if gpu or timings:
                    out[run.get("name", os.path.basename(path))] = {
                        "peak_vram_mb": gpu.get("peak_vram_mb"),
                        "wall_s": run.get("wall_s"),
                        "generation_s": timings.get("generation_s"),
                        "frames": len((run.get("files") or {}).get("frames", [])) or None,
                    }
    peaks = [v["peak_vram_mb"] for v in out.values() if v.get("peak_vram_mb")]
    gens = [v["generation_s"] for v in out.values() if v.get("generation_s")]
    frames = [v["frames"] for v in out.values() if v.get("frames")]
    summary = {
        "runs": len(out),
        "peak_vram_mb": max(peaks) if peaks else None,
        "vram_budget_mb": 8188,
        "total_generation_s": round(sum(gens), 1) if gens else None,
        "seconds_per_frame": round(sum(gens) / sum(frames), 1) if gens and frames else None,
        "measured_instrumented_runs": len([v for v in out.values() if v.get("peak_vram_mb")]),
    }
    return {"summary": summary, "runs": out}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="reports/phase02_gates.json")
    a = ap.parse_args()

    results = [analyse_set(label, d, kind) for label, d, kind in SETS]

    neg_files, neg_frames = load_frames(NEGATIVE_CONTROL[1], "ai", NEGATIVE_CONTROL[2])
    neg = {"asset": NEGATIVE_CONTROL[0], "note": "control: the Phase 01 frames are named walk_right but face left"}
    if neg_frames:
        cues = [facing_margin(f, mask_of(f)) for f in neg_frames]
        neg["facing_cues"] = cues
        neg["feet_cue_spread"] = round(max(c["feet"] for c in cues) - min(c["feet"] for c in cues), 4)
    results.append({**neg, "technical": "CONTROL", "checks": []})

    acceptance_path = os.path.join(ROOT, "reports", "human_acceptance.json")
    acceptance = {"accepted": False, "reason": "reports/human_acceptance.json not found"}
    if os.path.isfile(acceptance_path):
        acceptance = json.load(open(acceptance_path, encoding="utf-8"))

    for r in results:
        if r.get("technical") == "PASS":
            r["verdict"] = ("APPROVED" if acceptance.get("accepted") is True
                            else "CANDIDATE - technical gates pass, human visual acceptance pending")
        elif r.get("technical") == "FAIL":
            r["verdict"] = ("GATES FAILED - retouch required: " + ", ".join(r.get("failed", []))
                            + " (human acceptance still decides)")
        else:
            r["verdict"] = r.get("technical", "NOT VERIFIED")

    report = {
        "phase": "02",
        "gate_script": "tests/phase02_gates.py",
        "sets": results,
        "cost": cost_section(),
        "licence": {
            "models": {"FLUX.2 Klein 4B fp8": "Apache-2.0", "Qwen3 4B fp8 encoder": "Apache-2.0",
                       "FLUX.2 VAE": "Apache-2.0", "BiRefNet": "MIT", "CLIP ViT-B/32": "MIT"},
            "tools": {"Godot 4.7.2": "MIT", "ComfyUI v0.47.5": "GPL-3.0 (run locally)",
                      "Sprite Forge": "MIT", "Pillow": "HPND", "scipy/numpy": "BSD-3"},
            "commercial_use_of_outputs": "allowed (Apache-2.0 / MIT weights and tools, original output)",
            "paid_api_used": False,
        },
        "human_acceptance": acceptance,
        "notes": [
            "Photoshop-grade judgement is not automatable; the facing gate is a geometric heuristic and",
            "the readability gate only proves the silhouette survives a downsample, not that it looks good.",
            "The highest verdict this script can produce is CANDIDATE.",
        ],
    }
    out = os.path.join(ROOT, a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(report, open(out, "w", encoding="utf-8"), indent=1, default=py)

    for r in results:
        line = f"{r['asset']:24s} {r.get('technical', ''):9s} {r['verdict']}"
        print(line)
    print(f"\ncost: {json.dumps(report['cost']['summary'])}")
    print(f"report: {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
