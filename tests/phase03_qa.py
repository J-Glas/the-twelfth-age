#!/usr/bin/env python3
"""Phase 03 automated QA - measurements only, no approvals.

Every number here is recomputed from the committed frames; nothing is copied out
of a generation log. Gates produce PASS / FAIL / NOT VERIFIED - never "probably".

The facing check deserves a word. Phase 02 could not verify facing (decision D25)
and Phase 03 was asked for a method that is validated against mirrored negative
controls. This script therefore does both halves of that validation:

  sensitivity - mirror the frame; a metric that claims to measure facing must
                flip its sign exactly
  specificity - on frames that are known to face right, the metric must keep one
                sign with a usable margin

Two candidate metrics are measured (foot-band mass skew, head-edge thickness
asymmetry). Both are perfectly sensitive to mirroring and both fail specificity
within a single cycle, so facing stays NOT VERIFIED. That is a measurement, not a
concession: the numbers are in reports/phase03_qa.json.

One gate takes a declared exception instead of a looser number: a frame whose
animation is specified to draw something leaving the barrel may name that one
detached component in pipelines/phase03_declared_exceptions.json, and the credit
is bounded by MAX_EXCEPTION_SHARE and MAX_EXCEPTION_GAP_PX in this file. The
measured mass stays in the report next to the verdict (D72).

Usage:
  tools/venv/Scripts/python.exe tests/phase03_qa.py
"""
import glob
import json
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipelines"))
import ae_metrics as M  # noqa: E402

DEFAULTS = os.path.join(ROOT, "pipelines", "phase03_defaults.json")
STATE = os.path.join(ROOT, "reports", "_p03_state.json")
BASE = os.path.join(ROOT, "assets", "phase03")
REPORT = os.path.join(ROOT, "reports", "phase03_qa.json")

# gates
MAX_GROUND_SPREAD = 1          # px, ground line must not wobble
MAX_ISLAND_FRAMES = 0.20       # share of frames with a detached island
MIN_INGAME_AREA = 350          # silhouette pixels at 64 px height
MIN_INGAME_INK = 0.03          # ink outline survives the downscale
MIN_INGAME_LEVELS = 4          # cel shading bands survive the downscale
PALETTE_SIZE = 48              # the refiner's per-cycle palette; more colours = the lock failed
MIN_DOMINANT = 0.90            # one component carries most of the silhouette

# Declared in docs/ART_BIBLE.md section 2 and read back from this file by the
# `assets` suite (tests/asset_integrity.py), which fails when a number here and a
# number there are not the same number. Change one, change both.
MIN_CONSECUTIVE_IOU = 0.40     # art bible: consecutive silhouette overlap, worst transition
MAX_JUMP = 55.0                # art bible: mean absolute frame-to-frame difference
MIN_DARK_BOUNDARY = 0.55       # art bible: dark share inside a 2 px boundary band
MAX_STRAY_SHARE = 0.02         # art bible: detached silhouette area as a share of the frame
MAX_SIGNIFICANT_COMPONENTS = 2 # art bible: significant components per frame (>= 1 % of area)

# A declared exception is not a relaxed limit (D72). An attack cycle is asked to draw
# something leaving the barrel - `units/specs_ext/industrial_grenadier.json` pose 03 is
# "a short muzzle flash leaving the wide barrel" - and anything drawn leaving a barrel is
# detached by construction, which is the very thing the stray-area gate counts. So one
# frame may be declared in pipelines/phase03_declared_exceptions.json, with its reason.
# The two ceilings are the most a declaration can ever buy: never more than 3 % of the
# frame, never anything more than 8 px from the body. MAX_STRAY_SHARE still holds for
# every other frame, and docs/ART_BIBLE.md section 2 carries the wording.
DECLARATIONS = os.path.join(ROOT, "pipelines", "phase03_declared_exceptions.json")
MAX_EXCEPTION_SHARE = 0.03     # ceiling for a declared component, not the gate's limit
MAX_EXCEPTION_GAP_PX = 8       # ceiling for its distance from the frame's largest component

# Gate profiles per cycle. A single set of thresholds across five cycles measures
# the cycle type, not the quality: an idle is SUPPOSED to have near-identical
# frames, a death is SUPPOSED to collapse, and an attack legitimately produces a
# muzzle flash. The mean-overlap floor is the art bible's 0.45 wherever the
# silhouette is supposed to hold (idle is stricter, a death is exempt because the
# collapse is the animation), and the width/height spread a hit reaction is
# allowed to move is recorded in docs/DECISIONS.md D70.
PROFILES = {
    "idle":   {"height": 0.10, "aspect": 0.30, "mean_iou": (0.90, 0.995), "lower": "min"},
    "walk":   {"height": 0.10, "aspect": 0.30, "mean_iou": (0.45, 0.97), "lower": "max"},
    "attack": {"height": 0.10, "aspect": 0.35, "mean_iou": (0.45, 0.97), "lower": "max"},
    "hit":    {"height": 0.12, "aspect": 0.45, "mean_iou": (0.45, 0.97), "lower": "max"},
    "death":  {"height": None, "aspect": None, "mean_iou": (0.20, 0.97), "lower": "max"},
}


def eye_cue(mask, rgb):
    """Third attempt: where is the eye, relative to the head box?

    A profile face carries one eye near the front of the head, so the offset of the
    eye whites from the head's horizontal centre is a direct facing cue - the first
    two cues were outline statistics and measured limb position instead. It only
    exists when the character has a visible face: helmets, visors and hoods hide it.
    """
    from scipy import ndimage
    ys, xs = np.nonzero(mask)
    if len(ys) == 0:
        return None
    y0, y1 = ys.min(), ys.max()
    h = y1 - y0 + 1
    band = np.zeros_like(mask)
    band[y0:y0 + int(0.36 * h) + 1] = True
    mx = rgb.max(axis=2).astype(np.int16)
    mn = rgb.min(axis=2).astype(np.int16)
    sat = np.where(mx > 0, (mx - mn) * 255 // np.maximum(mx, 1), 0)
    bright = (mx > 195) & (sat < 70) & band & mask
    lab, n = ndimage.label(bright)
    if n == 0:
        return None
    sizes = ndimage.sum(bright, lab, range(1, n + 1))
    if sizes.max() < 15:
        return None
    blob = lab == (1 + int(np.argmax(sizes)))
    bx = float(np.nonzero(blob)[1].mean())
    cols = np.nonzero(band & mask)[1]
    width = max(1.0, float(cols.max() - cols.min()))
    return round((bx - (cols.min() + cols.max()) / 2.0) / width, 4)


def facing_probe(mask, rgb=None):
    """Facing cues on the frame and on its mirror: two silhouette metrics + the eye."""
    out = {}
    for tag, m in (("frame", mask), ("mirror", mask[:, ::-1])):
        rgb_m = None if rgb is None else (rgb if tag == "frame" else rgb[:, ::-1])
        ys, xs = np.nonzero(m)
        if len(xs) == 0:
            return None
        x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
        w, h = x1 - x0 + 1, y1 - y0 + 1
        centre = (x0 + x1) / 2.0
        feet = m[y0 + int(0.88 * h): y1 + 1, :]
        fcols = np.nonzero(feet)[1]
        feet_skew = float((fcols.mean() - centre) / w) if len(fcols) else None
        band = m[y0: y0 + int(0.32 * h) + 1, :]
        bcols = np.nonzero(band.any(axis=0))[0]
        if len(bcols) >= 4:
            bx0, bx1 = bcols.min(), bcols.max()
            k = max(1, int(0.12 * (bx1 - bx0 + 1)))
            right = band[:, bx1 - k + 1: bx1 + 1].sum(axis=0).mean()
            left = band[:, bx0: bx0 + k].sum(axis=0).mean()
            head = float((left - right) / max(1e-6, left + right))
        else:
            head = None
        out[tag] = {"feet_skew": None if feet_skew is None else round(feet_skew, 4),
                    "head_thickness": None if head is None else round(head, 4),
                    "eye_offset": None if rgb_m is None else eye_cue(m, rgb_m)}
    return out


def declared_exceptions():
    """The declared exceptions to the stray-area gate, validated against the ceilings.

    A declaration names one frame and the reason it is not a defect. It buys the gate's
    credit for one detached component and nothing else; a malformed entry is dropped and
    reported as a problem instead of quietly disappearing.
    """
    if not os.path.isfile(DECLARATIONS):
        return {}, []
    raw = json.load(open(DECLARATIONS, encoding="utf-8"))
    out, problems = {}, []
    for entry in raw.get("stray_component", []):
        key = (str(entry.get("unit")), str(entry.get("cycle")), str(entry.get("frame")))
        missing = [k for k in ("unit", "cycle", "frame", "kind", "reason", "max_share", "max_gap_px")
                   if not entry.get(k)]
        if missing:
            problems.append(f"{'/'.join(key)} declares no {', '.join(missing)}")
            continue
        share, gap = float(entry["max_share"]), float(entry["max_gap_px"])
        if share > MAX_EXCEPTION_SHARE or gap > MAX_EXCEPTION_GAP_PX:
            problems.append(f"{'/'.join(key)} declares {share} / {gap:g} px, above the "
                            f"{MAX_EXCEPTION_SHARE} / {MAX_EXCEPTION_GAP_PX} px ceiling")
            continue
        out[key] = {"kind": entry["kind"], "max_share": share,
                    "max_gap_px": int(gap), "reason": entry["reason"]}
    return out, problems


def stray_mass(m, lab, sizes, declared=None):
    """Detached area as a share of the frame, and the part a declaration credits.

    The gate is for a silhouette that came apart - a club head drawn detached from the
    hand (D70). A declared exception (D72) credits exactly one component, and only while
    it is the frame's only detached piece, no larger than the declared share and no
    further from the body than the declared gap. Anything else is measured as before.
    """
    from scipy import ndimage
    total = float(m.sum())
    measured = float(1.0 - sizes.max() / total)
    order = np.argsort(sizes)[::-1]
    rest = [int(i) + 1 for i in order[1:]]
    if not declared or not rest:
        return measured, None
    main = lab == int(order[0]) + 1
    reach = 2 * declared["max_gap_px"] + 1
    near = ndimage.binary_dilation(main, np.ones((reach, reach), bool))
    credited = [i for i in rest
                if sizes[i - 1] / total <= declared["max_share"] and (near & (lab == i)).any()]
    if len(rest) != 1 or len(credited) != 1:
        return measured, None
    return 0.0, {"kind": declared["kind"],
                 "share_of_frame": round(float(sizes[credited[0] - 1] / total), 4),
                 "max_gap_px": declared["max_gap_px"],
                 "reason": declared["reason"]}


def frame_report(png, declared=None):
    a = M.load_rgba(png)
    m = M.mask_of(a)
    if not m.any():
        return None
    fm = M.frame_metrics(a)
    val = a[..., :3].max(axis=2)
    ink = float(((val < 80) & m).sum() / m.sum())
    from scipy import ndimage
    lab, n = ndimage.label(m)
    sizes = ndimage.sum(m, lab, range(1, n + 1)) if n else np.array([0.0])
    total = float(m.sum())
    islands = int(sum(1 for s in sizes if s / total >= 0.01)) - 1
    components = int(sum(1 for s in sizes if s / total >= 0.01))
    stray_share, stray_declared = stray_mass(m, lab, sizes, declared)
    if stray_declared:
        stray_declared = dict(stray_declared, frame=os.path.basename(png))
    # the 2 px band just inside the silhouette: is the contour still a dark line?
    outline_band = m & ~ndimage.binary_erosion(m, np.ones((5, 5)))
    luma = 0.299 * a[..., 0].astype(np.float64) + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    dark_boundary = float((luma[outline_band] < 95).mean()) if outline_band.any() else 0.0
    colours = len({tuple(c) for c in a[m][:, :3].tolist()})
    ys = np.nonzero(m)[0]
    band = m[int(ys.max() - 0.10 * (ys.max() - ys.min())):]
    bottom_share = float(band.sum() / m.sum())
    return {
        "file": os.path.relpath(png, ROOT), "mask": m,
        "height": fm["height"], "width": fm["width"],
        "aspect": round(fm["width"] / float(fm["height"]), 4),
        "area": int(total), "ink_fraction": round(ink, 4),
        "dominant": round(float(sizes.max() / total), 4), "islands": max(0, islands),
        "components": components, "stray_share": round(stray_share, 4),
        "stray_share_measured": round(float(1.0 - sizes.max() / total), 4),
        "stray_declared": stray_declared,
        "dark_boundary": round(dark_boundary, 4),
        "ground": fm["ground"], "colours": colours, "bottom_share": round(bottom_share, 4),
        "core_height": (M.body_core(m) or {}).get("height"),
        "core_aspect": (M.body_core(m) or {}).get("aspect"),
        "facing": facing_probe(m, a[..., :3]),
    }


def ingame_report(img, height):
    """What survives at the size the game actually draws the character."""
    scale = 64.0 / float(height)
    im = img.resize((max(1, int(round(img.width * scale))), max(1, int(round(img.height * scale)))),
                    Image.LANCZOS)
    a = np.asarray(im, np.uint8)
    m = a[..., 3] > 100
    if not m.any():
        return None
    luma = (0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2])
    ink = float(((luma < 70) & m).sum() / m.sum())
    levels = len(np.unique((luma[m] // 24).astype(int)))
    # edge contrast: silhouette pixels adjacent to transparent pixels vs the body interior
    from scipy import ndimage
    edge = m & ~ndimage.binary_erosion(m, np.ones((3, 3)))
    contrast = float(luma[m & ~edge].mean() - luma[edge].mean()) if (m & ~edge).any() and edge.any() else 0.0
    return {"silhouette_px": int(m.sum()), "ink_fraction": round(ink, 4),
            "luma_levels": int(levels), "edge_contrast": round(contrast, 1)}


def lower_third(mask):
    """Bottom third of the cell - fixed rows, so frames stay comparable.

    Cropping at each frame's own bounding box would give a different slice per
    frame and every IoU between them would be meaningless.
    """
    return mask[int(0.66 * mask.shape[0]):]


def relative_spread(values):
    vals = [v for v in values if v]
    if not vals:
        return None
    med = float(np.median(vals))
    return round(float((max(vals) - min(vals)) / med), 4) if med else None


def flattened(a):
    """Frame composited over white, so two frames can be subtracted as pixels."""
    alpha = a[..., 3:4].astype(np.float32) / 255.0
    return a[..., :3].astype(np.float32) * alpha + 255.0 * (1.0 - alpha)


def jump(a, b):
    """Mean absolute RGB difference of two composited frames - the jump metric."""
    return round(float(np.abs(flattened(a) - flattened(b)).mean()), 2)


def cycle_qa(unit, cycle, declarations=None):
    files = sorted(glob.glob(os.path.join(BASE, unit, cycle, f"{cycle}_[0-9][0-9].png")))
    if not files:
        return None
    reports = [frame_report(f, (declarations or {}).get((unit, cycle, os.path.basename(f))))
               for f in files]
    reports = [r for r in reports if r]
    masks = [r["mask"] for r in reports]
    prof = PROFILES[cycle]
    ious = [M.iou(masks[i], masks[i + 1]) for i in range(len(masks) - 1)]
    if len(masks) > 2:  # loop closure counts as a transition too
        ious.append(M.iou(masks[-1], masks[0]))
    jumps = [jump(M.load_rgba(f), M.load_rgba(g)) for f, g in zip(files, files[1:])]
    if len(files) > 2:
        jumps.append(jump(M.load_rgba(files[-1]), M.load_rgba(files[0])))
    lower_masks = [lower_third(m) for m in masks]
    lower_ious = [M.iou(lower_masks[i], lower_masks[i + 1]) for i in range(len(lower_masks) - 1)]
    hists = [M.hist_similarity(M.load_rgba(a), M.load_rgba(b)) for a, b in zip(files, files[1:])]
    heights = [r["height"] for r in reports]
    aspects = [r["aspect"] for r in reports]
    grounds = [r["ground"] for r in reports]
    height = float(np.median(heights))
    ingame = [ingame_report(Image.open(f).convert("RGBA"), r["height"]) for f, r in zip(files, reports)]

    facing_frames = [r["facing"] for r in reports if r["facing"]]
    sens = {"feet_skew": True, "head_thickness": True, "eye_offset": True}
    signs = {"feet_skew": set(), "head_thickness": set(), "eye_offset": set()}
    eye_available = 0
    for f in facing_frames:
        for key in sens:
            a, b = f["frame"][key], f["mirror"][key]
            if a is None or b is None:
                continue
            if abs(a) < 1e-6 or abs(a + b) > 1e-6:
                sens[key] = False
            if key == "eye_offset":
                eye_available += 1
            if abs(a) >= 0.02:
                signs[key].add(np.sign(a))

    gates = {
        "ground_alignment": {
            "value": {"ground_rows": grounds, "spread_px": max(grounds) - min(grounds)},
            "limit": MAX_GROUND_SPREAD,
            "status": "PASS" if max(grounds) - min(grounds) <= MAX_GROUND_SPREAD else "FAIL"},
        "proportion_stability": {
            "value": {"height_median_px": height, "relative_spread": relative_spread(heights)},
            "limit": prof["height"],
            "status": ("PASS" if (relative_spread(heights) or 0) <= prof["height"] else "FAIL")
                      if prof["height"] else "NOT APPLICABLE",
            "note": None if prof["height"] else "a death animation changes the character height on purpose"},
        "weapon_persistence": {
            "value": {"aspect_relative_spread": relative_spread(aspects), "aspects": aspects,
                      "note": "width/height spread: a vanished, duplicated or rescaled weapon changes it first"},
            "limit": prof["aspect"],
            "status": ("PASS" if (relative_spread(aspects) or 9) <= prof["aspect"] else "FAIL")
                      if prof["aspect"] else "NOT APPLICABLE",
            "note_limit": None if prof["aspect"] else "a body collapsing sideways changes the silhouette width on purpose"},
        "silhouette_cohesion": {
            "value": {"island_frames": sum(1 for r in reports if r["islands"] > 0),
                      "share": round(sum(1 for r in reports if r["islands"] > 0) / len(reports), 3),
                      "min_dominant": min(r["dominant"] for r in reports)},
            "limit": {"share": MAX_ISLAND_FRAMES, "dominant": MIN_DOMINANT},
            "status": "PASS" if (sum(1 for r in reports if r["islands"] > 0) / len(reports) <= MAX_ISLAND_FRAMES
                                 and min(r["dominant"] for r in reports) >= MIN_DOMINANT) else "FAIL"},
        "outline_no_stray_islands": {
            "value": {"max_stray_share": max(r["stray_share"] for r in reports),
                      "stray_share_per_frame": [r["stray_share"] for r in reports],
                      "max_stray_share_measured": max(r["stray_share_measured"] for r in reports),
                      "declared": [d for d in (r["stray_declared"] for r in reports) if d],
                      "note": "area of every component except the largest, as a share of the frame: "
                              "a club head that detaches from the hand is a stray island. A frame "
                              "named in pipelines/phase03_declared_exceptions.json has its one "
                              "declared component credited and the credited mass reported under "
                              "'declared' (D72); every other frame is measured as delivered"},
            "limit": MAX_STRAY_SHARE,
            "status": "PASS" if max(r["stray_share"] for r in reports) <= MAX_STRAY_SHARE else "FAIL"},
        "outline_component_count": {
            "value": {"max_components": max(r["components"] for r in reports),
                      "components_per_frame": [r["components"] for r in reports],
                      "note": "components carrying at least 1 % of the silhouette"},
            "limit": MAX_SIGNIFICANT_COMPONENTS,
            "status": "PASS" if max(r["components"] for r in reports) <= MAX_SIGNIFICANT_COMPONENTS else "FAIL"},
        "temporal_continuity": {
            "value": {"mean_iou": round(float(np.mean(ious)), 4) if ious else None,
                      "min_iou": round(float(np.min(ious)), 4) if ious else None,
                      "max_iou": round(float(np.max(ious)), 4) if ious else None},
            "limit": list(prof["mean_iou"]),
            "status": "PASS" if ious and prof["mean_iou"][0] <= float(np.mean(ious)) <= prof["mean_iou"][1] else "FAIL"},
        "continuity_overlap": {
            "value": {"min_iou": round(float(np.min(ious)), 4) if ious else None,
                      "iou_sequence": [round(float(i), 4) for i in ious]},
            "limit": MIN_CONSECUTIVE_IOU,
            "status": ("NOT APPLICABLE" if cycle == "death"
                       else "PASS" if ious and float(np.min(ious)) >= MIN_CONSECUTIVE_IOU else "FAIL"),
            "note": "the worst transition on its own: a mean over a cycle can hide one jump, and "
                    "a death animation is exempt because the collapse is the animation" if cycle == "death"
                    else "the worst transition on its own: a mean over a cycle can hide one jump"},
        "continuity_no_jump": {
            "value": {"max_mean_abs_diff": max(jumps) if jumps else None, "diffs": jumps,
                      "method": "consecutive frames composited over white, mean absolute RGB difference"},
            "limit": MAX_JUMP,
            "status": "PASS" if jumps and max(jumps) <= MAX_JUMP else "FAIL"},
        "outline_quality": {
            "value": {"ink_fraction_min": min(r["ink_fraction"] for r in reports),
                      "ink_fraction_spread": relative_spread([r["ink_fraction"] for r in reports])},
            "limit": "ink >= 0.008 in every frame",
            "status": "PASS" if min(r["ink_fraction"] for r in reports) >= 0.008 else "FAIL"},
        "outline_dark_boundary": {
            "value": {"mean_dark_share": round(float(np.mean([r["dark_boundary"] for r in reports])), 4),
                      "min_dark_share": min(r["dark_boundary"] for r in reports),
                      "note": "share of pixels darker than luminance 95 inside the 2 px band just "
                              "within the silhouette - the ink contour, not just its colour count"},
            "limit": MIN_DARK_BOUNDARY,
            "status": "PASS" if float(np.mean([r["dark_boundary"] for r in reports])) >= MIN_DARK_BOUNDARY else "FAIL"},
        "ingame_readability_64px": {
            "value": {"min_silhouette_px": min(i["silhouette_px"] for i in ingame),
                      "min_ink_fraction": min(i["ink_fraction"] for i in ingame),
                      "min_luma_levels": min(i["luma_levels"] for i in ingame),
                      "mean_edge_contrast": round(float(np.mean([i["edge_contrast"] for i in ingame])), 1)},
            "limit": {"area": MIN_INGAME_AREA, "ink": MIN_INGAME_INK, "levels": MIN_INGAME_LEVELS},
            "status": "PASS" if (min(i["silhouette_px"] for i in ingame) >= MIN_INGAME_AREA
                                 and min(i["ink_fraction"] for i in ingame) >= MIN_INGAME_INK
                                 and min(i["luma_levels"] for i in ingame) >= MIN_INGAME_LEVELS) else "FAIL"},
        "palette_lock": {
            "value": {"max_colours_per_frame": max(r["colours"] for r in reports),
                      "palette_size_limit": PALETTE_SIZE,
                      "retired_histogram_metric": {
                          "mean_hist_similarity": round(float(np.mean(hists)), 4) if hists else None,
                          "min_hist_similarity": round(float(np.min(hists)), 4) if hists else None,
                          "why_retired": "measured material share, not paint drift: a different "
                                         "surface facing the camera legitimately removes a shading "
                                         "tone, so the metric failed three cycles whose palette is "
                                         "verified identical to the passing ones"}},
            "limit": f"no frame carries more than {PALETTE_SIZE} colours",
            "status": "PASS" if max(r["colours"] for r in reports) <= PALETTE_SIZE else "FAIL"},
        "leg_motion": {
            "value": {"mean_lower_iou": round(float(np.mean(lower_ious)), 4) if lower_ious else None,
                      "note": "lower-third silhouette overlap between consecutive frames"},
            "limit": {"idle": ">= 0.90 (feet planted)", "other": "<= 0.97 (legs move)"}[
                "idle" if prof["lower"] == "min" else "other"],
            "status": ("PASS" if lower_ious and float(np.mean(lower_ious)) >= 0.90 else "FAIL")
                      if prof["lower"] == "min" else
                      ("PASS" if lower_ious and float(np.mean(lower_ious)) <= 0.97 else "FAIL")},
        "facing_direction": {
            "value": {"sensitive_to_mirroring": sens,
                      "signs_on_known_right_facing_frames": {k: sorted(int(s) for s in v) for k, v in signs.items()},
                      "frames_measured": len(facing_frames),
                      "eye_cue_frames": eye_available},
            "limit": "one sign, |score| >= 0.02, over every frame of the cycle, for a cue that "
                     "is available on the whole roster",
            "status": "NOT VERIFIED",
            "reason": ("eyeless: the face cue is unavailable on this cycle, so it cannot certify it"
                       if eye_available == 0 else
                       "face cue consistent on this cycle, but it only exists on unhelmeted units, "
                       "so it cannot cover the roster") if len(signs["eye_offset"]) <= 1 else
                      "the face cue is inconsistent on this cycle as well",
            "note": "three cues measured: foot-band skew, head-edge thickness, eye offset relative "
                    "to the head box. The eye cue is the only one that is specific - it holds one "
                    "sign across walk frames on unhelmeted units (prehistoric_melee, "
                    "medieval_armored) - but it simply does not exist on helmets and visors."},
    }
    if cycle == "death":
        tol = 0.08
        rising = [i for i in range(len(heights) - 1) if heights[i + 1] > heights[i] * (1 + tol)]
        cores = [r["core_height"] for r in reports]
        aspects = [r["core_aspect"] for r in reports]
        core_growth = [i for i in range(len(cores) - 1)
                       if cores[i] and cores[i + 1] and cores[i + 1] > cores[i] * 1.08]
        ratio = (cores[-1] / float(cores[0])) if cores[0] and cores[-1] else None
        down = ratio is not None and ratio <= 0.65 and (aspects[-1] or 0) >= 1.4
        gates["death_collapse"] = {
            "value": {"body_core_heights": cores, "body_core_aspects": aspects,
                      "core_height_ratio": round(ratio, 3) if ratio else None,
                      "frames_that_grow": core_growth},
            "limit": "body core (silhouette opened with a 4 px disc, so a long weapon does not "
                     "count) shrinks to <= 65 % of the standing frame and ends wider than tall, "
                     "with no frame growing",
            "status": "PASS" if not core_growth and down else "FAIL",
        }
    return {
        "unit": unit, "cycle": cycle, "frames": len(reports),
        "gate_profile": cycle,
        "identity": {"colours_median": int(np.median([r["colours"] for r in reports])),
                     "height_median_px": height,
                     "ink_median": round(float(np.median([r["ink_fraction"] for r in reports])), 4)},
        "gates": gates,
        "frames_detail": [{k: v for k, v in r.items() if k != "mask"} for r in reports],
    }


def rosters():
    """unit id -> which roster its spec declares (phase03 core, extension, ...)."""
    out = {}
    for d in (os.path.join(ROOT, "units", "specs"), os.path.join(ROOT, "units", "specs_ext")):
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if fn.endswith(".json"):
                spec = json.load(open(os.path.join(d, fn), encoding="utf-8"))
                out[spec["id"]] = spec.get("roster", "phase03")
    return out


def cost_report(defaults):
    state = json.load(open(STATE, encoding="utf-8"))
    roster = rosters()
    jobs = [j for j in state["jobs"].values() if j.get("wall_s")]
    jobs_core = [j for j in jobs if roster.get(j.get("unit")) != "extension"]
    jobs_ext = [j for j in jobs if roster.get(j.get("unit")) == "extension"]
    gen = [(j.get("timings") or {}).get("generation_s", 0) or 0 for j in jobs]
    peak = [(j.get("gpu") or {}).get("peak_vram_mb", 0) or 0 for j in jobs]
    wall = sum(j["wall_s"] for j in jobs)
    select = json.load(open(os.path.join(ROOT, "reports", "_p03_select_all.json"), encoding="utf-8")) \
        if os.path.isfile(os.path.join(ROOT, "reports", "_p03_select_all.json")) else []
    evaluated = sum(s["candidates_evaluated"] for s in select)
    rejected = sum(s["candidates_rejected"] for s in select)
    accepted_frames = sum(s["frames_selected"] for s in select)
    select_core = [s for s in select if roster.get(s["unit"]) != "extension"]
    units = sorted({s["unit"] for s in select})
    storage = 0
    for root in (os.path.join(ROOT, "assets", "phase03"),
                 os.path.join(ROOT, "assets", "generated", "phase03")):
        for dirpath, _, files in os.walk(root):
            storage += sum(os.path.getsize(os.path.join(dirpath, f)) for f in files)
    gpu_hours = wall / 3600.0
    return {
        "jobs": len(jobs),
        "generations": len(jobs),
        "wall_seconds": round(wall, 1),
        "generation_seconds": round(sum(gen), 1),
        "peak_vram_mb": max(peak) if peak else None,
        "median_vram_mb": int(np.median(peak)) if peak else None,
        "candidates_evaluated": evaluated,
        "candidates_rejected": rejected,
        "rejection_rate": round(rejected / evaluated, 4) if evaluated else None,
        "accepted_frames": accepted_frames,
        "units": len(units),
        "frames_per_unit": round(accepted_frames / len(units), 2) if units else None,
        "gpu_hours": round(gpu_hours, 3),
        "accepted_frames_per_gpu_hour": round(accepted_frames / gpu_hours, 1) if gpu_hours else None,
        "storage_mb": round(storage / 1048576.0, 1),
        "per_unit_seconds": round(wall / len(units), 1) if units else None,
        "per_unit_storage_mb": round(storage / 1048576.0 / len(units), 1) if units else None,
        "by_roster": {
            "phase03": {"jobs": len(jobs_core),
                        "wall_seconds": round(sum(j["wall_s"] for j in jobs_core), 1),
                        "units": len({s["unit"] for s in select_core}),
                        "accepted_frames": sum(s["frames_selected"] for s in select_core),
                        "rejection_rate": (round(sum(s["candidates_rejected"] for s in select_core)
                                                 / max(1, sum(s["candidates_evaluated"] for s in select_core)), 4))},
            "extension": {"jobs": len(jobs_ext),
                          "wall_seconds": round(sum(j["wall_s"] for j in jobs_ext), 1),
                          "units": len({s["unit"] for s in select} - {s["unit"] for s in select_core})},
        },
    }


def forecast(cost, fps_frames=24):
    per_unit_s = cost["per_unit_seconds"] or 0
    rows = []
    for n in (50, 100, 200):
        secs = per_unit_s * n
        rows.append({
            "units": n,
            "gpu_hours": round(secs / 3600.0, 2),
            "wall_clock_hours": round(secs / 3600.0, 2),
            "storage_gb": round(cost["per_unit_storage_mb"] * n / 1024.0, 2),
            "jobs": int(round((cost["jobs"] or 0) / max(1, cost["units"]) * n)),
            "candidates_evaluated": int(round((cost["candidates_evaluated"] or 0) / max(1, cost["units"]) * n)),
            "useful_frames_per_gpu_hour": cost["accepted_frames_per_gpu_hour"],
        })
    return {"basis": {"per_unit_wall_seconds": per_unit_s, "per_unit_storage_mb": cost["per_unit_storage_mb"],
                      "frames_per_unit": cost["frames_per_unit"], "note":
                      "straight extrapolation of the six measured units; a real production run adds "
                      "rework for rejected units, which the rejection rate in this report bounds"},
            "rows": rows}


def main():
    defaults = json.load(open(DEFAULTS, encoding="utf-8"))
    declarations, problems = declared_exceptions()
    units = sorted(d for d in os.listdir(BASE) if os.path.isdir(os.path.join(BASE, d)))
    result = {"units": {}, "cost": {}, "forecast": {}, "summary": {}}
    for unit in units:
        result["units"][unit] = {}
        for cycle in defaults["cycle_order"]:
            qa = cycle_qa(unit, cycle, declarations)
            if qa:
                result["units"][unit][cycle] = qa

    cost = cost_report(defaults)
    result["cost"] = cost
    result["forecast"] = forecast(cost)

    # cross-archetype style consistency: the same style has to hold for all six
    style = {}
    for unit, cycles in result["units"].items():
        inks, heights, colours, grounds = [], [], [], []
        for qa in cycles.values():
            inks.append(qa["identity"]["ink_median"])
            heights.append(qa["identity"]["height_median_px"])
            colours.append(qa["identity"]["colours_median"])
            grounds.append(qa["gates"]["ground_alignment"]["value"]["spread_px"])
        style[unit] = {
            "ink_median": round(float(np.median(inks)), 4) if inks else None,
            "height_median_px": float(np.median(heights)) if heights else None,
            "palette_colours": int(np.median(colours)) if colours else None,
            "max_ground_spread_px": max(grounds) if grounds else None,
        }
    ink_vals = [v["ink_median"] for v in style.values() if v["ink_median"]]
    height_vals = [v["height_median_px"] for v in style.values() if v["height_median_px"]]
    pal_vals = [v["palette_colours"] for v in style.values() if v["palette_colours"]]
    style_consistent = bool(ink_vals and max(ink_vals) / max(1e-6, min(ink_vals)) <= 2.0
                            and max(height_vals) - min(height_vals) <= 0.10 * float(np.median(height_vals))
                            and max(pal_vals) - min(pal_vals) <= 12)
    result["style_consistency"] = {
        "per_unit": style,
        "ink_ratio_max_over_min": round(max(ink_vals) / max(1e-6, min(ink_vals)), 3) if ink_vals else None,
        "height_spread_px": round(max(height_vals) - min(height_vals), 1) if height_vals else None,
        "palette_spread": (max(pal_vals) - min(pal_vals)) if pal_vals else None,
        "status": "PASS" if style_consistent else "FAIL",
    }

    counts = {}
    for cycles in result["units"].values():
        for qa in cycles.values():
            for name, gate in qa["gates"].items():
                counts.setdefault(name, {"PASS": 0, "FAIL": 0, "NOT VERIFIED": 0, "NOT APPLICABLE": 0})
                counts[name][gate["status"]] += 1
    result["summary"] = {
        "gate_totals": counts,
        "units_measured": len(result["units"]),
        "cycles_measured": sum(len(c) for c in result["units"].values()),
        "any_fail": any(g["FAIL"] for g in counts.values()),
        "failures": {k: v["FAIL"] for k, v in counts.items() if v["FAIL"]},
        "unverified": [k for k, v in counts.items() if v["NOT VERIFIED"]],
    }
    # A declaration that bought nothing is a stale sentence in a data file, so it is
    # named here rather than left to look like a decision that is still in force.
    applied = {"/".join((unit, cycle, declared["frame"]))
               for unit, cycles in result["units"].items()
               for cycle, qa in cycles.items()
               for declared in qa["gates"]["outline_no_stray_islands"]["value"]["declared"]}
    result["summary"]["declared_exceptions"] = {
        "file": os.path.relpath(DECLARATIONS, ROOT),
        "applied": sorted(applied),
        "unmatched": sorted("/".join(key) for key in declarations if "/".join(key) not in applied),
        "problems": problems,
    }
    json.dump(result, open(REPORT, "w", encoding="utf-8"), indent=1, default=str)

    print(json.dumps(result["summary"], indent=1))
    print(json.dumps({k: v for k, v in result["style_consistency"].items() if k != "per_unit"}, indent=1))
    print(json.dumps(cost, indent=1))
    print(json.dumps(result["forecast"]["rows"], indent=1))
    print(f"\nreport: {os.path.relpath(REPORT, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
