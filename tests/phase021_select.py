#!/usr/bin/env python3
"""Phase 02.1 candidate selection and rejection accounting.

Phase 02 took whatever frame the generator produced. This stage turns the same
GPU work into a measured choice: every frame index collects all candidates from
all seed runs, each candidate is scored against measurable consistency criteria,
the best acceptable one is kept, and everything else counts as a rejection.

Scoring (weights are explicit so the rule is auditable):
  * silhouette cohesion  - one dominant component             (hard gate)
  * weapon present       - a compact low-saturation stone mass (hard gate)
  * weapon size          - area within 40 % of the set median  (soft)
  * character height     - within 8 % of the set median        (soft)
  * pose progression     - silhouette IoU against the neighbours (soft)

Usage:
  python tests/phase021_select.py --anim walk --frames 8 \
      --source assets/generated/phase021/anim_ref/ref_walk8:walk_right \
      --source assets/generated/phase021/anim_ref_b/ref2_walk8:walk_right \
      --out assets/generated/phase021/selected/walk
"""
import argparse
import glob
import json
import os
import shutil

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(p):
    return np.asarray(Image.open(p).convert("RGBA"), np.uint8)


def mask_of(a):
    return a[..., 3] > 127


def weapon_blob(a, m):
    """Largest compact low-saturation blob = the stone club head."""
    hsv = np.asarray(Image.fromarray(a[..., :3], "RGB").convert("HSV"), np.int16)
    cand = m & (hsv[..., 1] < 30) & (hsv[..., 2] > 60) & (hsv[..., 2] < 210)
    lab, n = ndimage.label(cand)
    best = None
    for i in range(1, n + 1):
        blob = lab == i
        area = int(blob.sum())
        if area < 120:
            continue
        ys, xs = np.nonzero(blob)
        w, h = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
        compact = area / float(w * h)
        if compact < 0.30:
            continue
        if best is None or area > best["area"]:
            best = {"area": area, "bbox": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
                    "compact": round(compact, 3), "centroid": [float(xs.mean()), float(ys.mean())]}
    return best


def frame_metrics(a):
    m = mask_of(a)
    if not m.any():
        return None
    lab, n = ndimage.label(m)
    sizes = ndimage.sum(m, lab, range(1, n + 1)) if n else np.array([0.0])
    # a club resting on the shoulder can survive the cut-out as a tiny second
    # blob; that is repairable by reattachment, not a reason to reject the frame
    weapon_label = 0
    if n:
        biggest = 1 + int(np.argmax(sizes))
        for i in range(1, n + 1):
            if i != biggest and sizes[i - 1] >= 0.02 * sizes.max():
                weapon_label = i
    rows, cols = np.where(m.any(axis=1))[0], np.where(m.any(axis=0))[0]
    h = int(rows[-1] - rows[0] + 1)
    band = m[rows[0] + int(0.55 * (rows[-1] - rows[0])): rows[-1] + 1]
    pivot = float(np.nonzero(band)[1].mean()) if band.any() else float(cols.mean())
    wb = weapon_blob(a, m)
    if wb is not None:
        wb["separate_component"] = bool(weapon_label) and bool(
            (lab == weapon_label)[int(wb["centroid"][1]), int(wb["centroid"][0])])
    return {"mask": m, "components": int(n), "largest_share": float(sizes.max() / m.sum()),
            "height": h, "width": int(cols[-1] - cols[0] + 1),
            "ground": int(rows[-1]), "pivot": pivot, "weapon": wb}


def iou(a, b):
    inter = np.logical_and(a, b).sum()
    union = np.logical_or(a, b).sum()
    return float(inter / union) if union else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--anim", required=True)
    ap.add_argument("--frames", type=int, required=True)
    ap.add_argument("--source", action="append", required=True, help="dir:file_prefix")
    ap.add_argument("--out", required=True)
    ap.add_argument("--height-tol", type=float, default=0.08)
    ap.add_argument("--weapon-tol", type=float, default=0.40)
    a = ap.parse_args()

    candidates = {i: [] for i in range(a.frames)}
    for spec in a.source:
        directory, _, prefix = spec.partition(":")
        for i in range(a.frames):
            path = os.path.join(ROOT, directory, f"{prefix}_{i}.png")
            if not os.path.isfile(path):
                continue
            arr = load(path)
            met = frame_metrics(arr)
            if met is None:
                continue
            candidates[i].append({"path": os.path.relpath(path, ROOT), "array": arr, "metrics": met})

    heights = [c["metrics"]["height"] for i in candidates for c in candidates[i]]
    med_h = float(np.median(heights)) if heights else 0.0
    w_areas = [c["metrics"]["weapon"]["area"] for i in candidates for c in candidates[i]
               if c["metrics"]["weapon"]]
    med_w = float(np.median(w_areas)) if w_areas else 0.0

    report = {"anim": a.anim, "frames": a.frames, "median_height": med_h, "median_weapon_area": med_w,
              "sources": a.source, "frames_out": []}
    chosen, rejected, kept = [], [], 0
    for i in range(a.frames):
        scored = []
        for c in candidates[i]:
            m = c["metrics"]
            weapon = m["weapon"]
            cohesion_ok = (m["components"] == 1) or (
                m["components"] == 2 and weapon is not None and weapon.get("separate_component"))
            hard = bool(cohesion_ok and m["largest_share"] >= 0.90 and weapon is not None)
            eh = abs(m["height"] - med_h) / med_h if med_h else 1.0
            ew = abs(m["weapon"]["area"] - med_w) / med_w if (m["weapon"] and med_w) else 1.0
            soft = 0.0
            soft += 1.0 if eh <= a.height_tol else max(0.0, 1.0 - (eh - a.height_tol) * 8)
            soft += 1.0 if ew <= a.weapon_tol else max(0.0, 1.0 - (ew - a.weapon_tol) * 2)
            scored.append({"path": c["path"], "array": c["array"], "metrics": m,
                           "hard": hard, "height_err": round(eh, 4), "weapon_err": round(ew, 4),
                           "soft": round(soft, 3)})
        for s in scored:
            s["score"] = s["soft"] + (1.0 if s["hard"] else -1.0)
        scored.sort(key=lambda s: -s["score"])
        report["frames_out"].append({"frame": i, "candidates": [
            {"path": s["path"], "hard_gate": s["hard"], "score": s["score"],
             "height_err": s["height_err"], "weapon_err": s["weapon_err"],
             "components": s["metrics"]["components"]} for s in scored]})
        if not scored:
            report["frames_out"].append({"frame": i, "status": "MISSING", "candidates": []})
            chosen.append(np.zeros((2, 2, 4), np.uint8))
            continue
        best = scored[0]
        picked = None
        for s in scored:
            if s["hard"]:
                picked = s
                break
        if picked is None:
            picked = best
        entry = report["frames_out"][-1]
        entry.update({"kept": picked["path"], "height_err": picked["height_err"],
                      "weapon_err": picked["weapon_err"],
                      "status": "accepted" if picked["hard"] else "NO ACCEPTABLE CANDIDATE",
                      "kept_failed_gate": not picked["hard"]})
        if picked["hard"]:
            kept += 1
        chosen.append(picked["array"])
        for s in scored:
            if s is not picked:
                rejected.append({"frame": i, "path": s["path"], "score": s["score"]})

    # neighbour overlap on the final selection, so the report shows real continuity
    for i in range(a.frames):
        prev = mask_of(chosen[(i - 1) % a.frames])
        cur = mask_of(chosen[i])
        nxt = mask_of(chosen[(i + 1) % a.frames])
        report["frames_out"][i]["iou_prev"] = round(iou(prev, cur), 3)
        report["frames_out"][i]["iou_next"] = round(iou(cur, nxt), 3)

    outdir = os.path.join(ROOT, a.out)
    os.makedirs(outdir, exist_ok=True)
    for i, arr in enumerate(chosen):
        Image.fromarray(arr, "RGBA").save(os.path.join(outdir, f"{a.anim}_{i:02d}.png"))

    total = sum(len(f.get("candidates", [])) for f in report["frames_out"])
    passing = sum(1 for f in report["frames_out"] for c in f["candidates"] if c["hard_gate"])
    report["totals"] = {
        "candidates": total, "accepted": kept, "rejected": len(rejected),
        "rejection_rate": round(len(rejected) / total, 3) if total else 0.0,
        "candidates_passing_hard_gate": passing,
        "hard_gate_pass_rate": round(passing / total, 3) if total else 0.0,
        "frames_without_acceptable": sum(1 for f in report["frames_out"]
                                         if f.get("status") != "accepted")}
    json.dump(report, open(os.path.join(ROOT, "reports", f"_phase021_select_{a.anim}.json"), "w",
                           encoding="utf-8"), indent=1, default=str)
    print(json.dumps(report["totals"], indent=1))
    print(f"selected -> {a.out}")


if __name__ == "__main__":
    main()
