#!/usr/bin/env python3
"""Phase 03 frame registration - one horizontal anchor per cycle, measured.

Measured problem (T-J02, 2026-12-09). `prehistoric_melee` walk and attack fail the
`continuity_overlap` gate at 0.311 and 0.3448 against the 0.40 floor, and four earlier
attempts changed the *selection* while a fifth changed the *pose declaration*; none of
them could move the number. The frames were measured instead: the heights (188-196 px)
and silhouette areas (14.7k-17.3k px) are stable, but the character's horizontal
position in its 256 px cell moves by up to 31 px between adjacent frames and the ground
row does not move at all (spread 0 px). Optimal-shift measurement - shifting one frame
of the pair by that many pixels and re-measuring:

    walk   01->02  0.3696 -> 0.5361 at dx +23     04->05  0.4888 -> 0.6259 at dx +15
    walk   03->04  0.3352 -> 0.6326 at dx -28     07->00  0.3110 -> 0.5036 at dx -31
    attack 01->02  0.3448 -> 0.5909 at dx +25     02->03  0.4323 -> 0.5367 at dx -14

So the overlap is not lost to the drawing: it is lost to the *placement*. The cause is
in the placement chain, not in the pose. Sprite Forge's `sprite.fit` crops each frame to
its own alpha bounding box and centres that box in the cell
(`x = (W - nw) // 2`, tools/sprite-forge/spriteforge/sprite.py:129), so a weapon that
swings outside the body moves the bounding box, and the body slides by half the change.
A club carried through a wide arc is the worst case on the roster, which is why this unit
trips the gate and a spear carried vertically does not. No prompt can control it: the
same mechanism would survive any re-roll, which is what five attempts at the other end of
the pipeline look like.

This stage fixes the placement instead, deterministically and without touching a single
drawn pixel:

  * one horizontal offset per frame, chosen so the cycle's silhouettes agree as well as
    they can (iterative alignment to the cycle's own median silhouette)
  * the offsets are centred on their median, so the cycle stays in the middle of the cell
    and no frame is pushed toward an edge
  * an offset is only admissible when the whole silhouette stays inside the cell, so
    registration can never crop a stray part out of the picture and quietly change what
    the `outline_no_stray_islands` gate measures
  * vertical position is untouched - the ground line is already stable and the gate that
    holds it is not this one

Nothing is invented and no gate is relaxed. A frame that has already been registered
measures zero offset, so the stage is idempotent and safe to re-run. The death cycle is
excluded by default: a collapse is not a walk in place, and its continuity is exempt
under D70.

Usage:
  tools/venv/Scripts/python.exe pipelines/phase03_register.py [--units a b]
      [--cycles walk attack hit] [--window 40] [--dry-run]
"""
import argparse
import glob
import json
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipelines"))
import ae_metrics as M  # noqa: E402

BASE = os.path.join(ROOT, "assets", "phase03")
REPORT = os.path.join(ROOT, "reports", "phase03_register.json")
DEFAULT_CYCLES = ("idle", "walk", "attack", "hit")


def frames_of(unit_dir, cycle):
    return sorted(glob.glob(os.path.join(unit_dir, cycle, f"{cycle}_[0-9][0-9].png")))


def shift_mask(mask, dx):
    h, w = mask.shape
    out = np.zeros_like(mask)
    if dx > 0:
        out[:, dx:] = mask[:, : w - dx]
    elif dx < 0:
        out[:, : w + dx] = mask[:, -dx:]
    else:
        out = mask.copy()
    return out


def fits(mask, dx):
    """True while the whole silhouette stays inside the cell at this offset."""
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return False
    return bool(xs.min() + dx >= 0 and xs.max() + dx < mask.shape[1])


def cycle_iou(masks):
    n = len(masks)
    ious = [M.iou(masks[i], masks[i + 1]) for i in range(n - 1)]
    if n > 2:
        ious.append(M.iou(masks[-1], masks[0]))
    return [round(float(v), 4) for v in ious]


def registration_offsets(masks, window=40, iters=6):
    """Integer horizontal offsets, one per frame, by iterative alignment to the median.

    Each pass rebuilds the cycle's median silhouette from the currently aligned frames and
    moves every frame to the offset that overlaps that median best. Two frames of a cycle
    are always more alike than two arbitrary poses, so the median converges in a few
    passes; the loop stops as soon as the offsets stop changing.
    """
    n = len(masks)
    offsets = [0] * n
    for _ in range(iters):
        aligned = [shift_mask(masks[i], offsets[i]) for i in range(n)]
        median = np.stack(aligned).sum(axis=0) >= (n / 2.0)
        moved = []
        for i in range(n):
            best_score, best_dx = -1.0, offsets[i]
            for dx in range(-window, window + 1):
                if not fits(masks[i], dx):
                    continue
                score = M.iou(shift_mask(masks[i], dx), median)
                if score > best_score:
                    best_score, best_dx = score, dx
            moved.append(best_dx)
        if moved == offsets:
            break
        offsets = moved
    # Keep the cycle where it is: a group shift of the median moves nothing relative to
    # the cell's centre and only spends headroom on one side.
    bias = int(np.median(offsets))
    offsets = [dx - bias for dx in offsets]
    if any(not fits(masks[i], offsets[i]) for i in range(n)):
        # Re-centring pushed one frame out of its cell. Fall back to the unbiassed
        # offsets, which are admissible by construction, and record it instead of
        # letting a silhouette be cropped.
        offsets = [dx + bias for dx in offsets]
        if any(not fits(masks[i], offsets[i]) for i in range(n)):
            offsets = [0] * n
    return offsets


def register_cycle(unit_dir, cycle, window, dry_run):
    files = frames_of(unit_dir, cycle)
    if len(files) < 2:
        return None
    images = [np.asarray(Image.open(f).convert("RGBA"), np.uint8) for f in files]
    masks = [M.mask_of(a) for a in images]
    if any(not m.any() for m in masks):
        return None
    before = cycle_iou(masks)
    offsets = registration_offsets(masks, window)
    after_masks = [shift_mask(masks[i], offsets[i]) for i in range(len(masks))]
    after = cycle_iou(after_masks)
    record = {
        "unit": os.path.basename(os.path.dirname(unit_dir)),
        "cycle": cycle,
        "frames": len(files),
        "offsets_px": offsets,
        "min_iou_before": min(before),
        "min_iou_after": min(after),
        "iou_before": before,
        "iou_after": after,
        "method": "iterative alignment to the cycle median silhouette, offsets centred on "
                  "their median, only shifts that keep the silhouette inside the cell",
    }
    if not dry_run and any(offsets):
        for f, a, dx in zip(files, images, offsets):
            if not dx:
                continue
            canvas = np.zeros_like(a)
            h, w = a.shape[:2]
            if dx > 0:
                canvas[:, dx:] = a[:, : w - dx]
            else:
                canvas[:, : w + dx] = a[:, -dx:]
            Image.fromarray(canvas, "RGBA").save(f)
    return record


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--units", nargs="*", default=None)
    ap.add_argument("--cycles", nargs="*", default=list(DEFAULT_CYCLES))
    ap.add_argument("--window", type=int, default=40,
                    help="largest horizontal correction considered, in pixels")
    ap.add_argument("--dry-run", action="store_true",
                    help="measure and report only; write no frame")
    a = ap.parse_args()

    units = a.units or sorted(os.path.basename(d) for d in glob.glob(os.path.join(BASE, "*"))
                              if os.path.isdir(d))
    report = {"_about": "Horizontal registration of the delivered phase 03 frames. "
                        "Reports before/after silhouette overlap per cycle; the shifts are in the "
                        "frames themselves, so a re-run measures ~0 and changes nothing.",
              "window_px": a.window, "dry_run": bool(a.dry_run), "units": {}}
    touched = []
    for unit in units:
        unit_dir = os.path.join(BASE, unit)
        if not os.path.isdir(unit_dir):
            continue
        for cycle in a.cycles:
            record = register_cycle(unit_dir, cycle, a.window, a.dry_run)
            if record is None:
                continue
            report["units"].setdefault(unit, {})[cycle] = record
            flag = "" if record["min_iou_after"] >= record["min_iou_before"] else "  (worse!)"
            print(f"{unit:22s} {cycle:7s} min IoU {record['min_iou_before']:.4f} -> "
                  f"{record['min_iou_after']:.4f}  offsets {record['offsets_px']}{flag}")
            if any(record["offsets_px"]):
                touched.append(f"{unit}/{cycle}")
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    tmp = REPORT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1)
    os.replace(tmp, REPORT)
    print(f"\n{len(touched)} cycle(s) shifted{'' if not a.dry_run else ' (dry run)'}: "
          f"{', '.join(touched) if touched else 'none'}")
    print(f"report: {os.path.relpath(REPORT, ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
