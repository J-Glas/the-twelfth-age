#!/usr/bin/env python3
"""Phase 02 Task B approach 2 - rig texture preparation.

Takes the hand-picked generated body parts, trims them, scales them into the
rig's canonical proportions, crops the hip cloth, removes small stray
internal dark dots (the model likes painting a pupil on props - see the Phase 02
report, "generated parts" section), and writes:

  assets/phase02/rig/parts/<name>.png    (trimmed, canonical height, RGBA)
  assets/phase02/rig/parts.json          (size + pivot of every part)

The pivot is the joint the part hangs from, so the Godot rig can attach each
sprite to its bone without per-part magic numbers in the scene.

Usage: python pipelines/phase02_rig.py
"""
import json
import os
import shutil

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARTS = "assets/generated/phase02"
OUT = os.path.join("assets", "phase02", "rig")

# part -> (source file, target bbox height in rig pixels, pivot as a share of w/h, crop, repair)
# repair=True fills small stray dark dots inside the part: the model paints a
# pupil-like dot on props (see the club). It is off for every body part because
# eyes and brows are dark and interior too.
SPEC = {
    "head":      (f"{PARTS}/parts/part_head.png", 48, (0.50, 0.96), None, False),
    "torso":     (f"{PARTS}/parts_retry/.spriteforge/part_torso_v2/take_1.png", 60, (0.50, 0.97), None, False),
    "upper_arm": (f"{PARTS}/parts_retry2/.spriteforge/limb_upper_arm/take_0.png", 30, (0.50, 0.10), None, False),
    "forearm":   (f"{PARTS}/parts/part_forearm_fist.png", 30, (0.07, 0.50), None, False),
    "thigh":     (f"{PARTS}/parts_retry2/.spriteforge/limb_thigh/take_1.png", 36, (0.50, 0.10), None, False),
    "shin_foot": (f"{PARTS}/parts/part_shin_foot.png", 42, (0.50, 0.07), None, False),
    "club":      (f"{PARTS}/parts_retry/.spriteforge/part_club_v2/take_0.png", 54, (0.10, 0.50), None, True),
    # hip cloth: the skirt part, cropped above its built-in leg stubs
    "hip_cloth": (f"{PARTS}/parts_retry/.spriteforge/part_thigh_v2/take_0.png", 34, (0.50, 0.12), (0.0, 0.62), False),
}


def load_rgba(path):
    return np.asarray(Image.open(path).convert("RGBA"), np.uint8)


def trim(a):
    m = a[..., 3] > 127
    rows, cols = np.where(m.any(axis=1))[0], np.where(m.any(axis=0))[0]
    if rows.size == 0:
        return a
    return a[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]


def remove_internal_dots(a, max_share=0.02, dark=80):
    """Fill small dark blobs that sit inside the part (not on its outline).
    These are what a face-looking artifact on a prop looks like."""
    from scipy import ndimage

    rgb = a[..., :3].astype(np.float32)
    lum = rgb @ np.array([0.299, 0.587, 0.114], np.float32)
    body = a[..., 3] > 127
    dark_mask = body & (lum < dark)
    # erode the body so the part's own outline is excluded
    interior = ndimage.binary_erosion(body, np.ones((5, 5)))
    cand = dark_mask & interior
    lab, n = ndimage.label(cand)
    filled = 0
    for i in range(1, n + 1):
        blob = lab == i
        area = int(blob.sum())
        if area == 0 or area > max_share * body.sum():
            continue
        ys, xs = np.nonzero(blob)
        ring = ndimage.binary_dilation(blob, np.ones((7, 7))) & ~blob & interior
        if ring.sum() < area:
            continue
        a[blob, :3] = np.median(a[ring][:, :3], axis=0).astype(np.uint8)
        filled += 1
    return a, filled


def tint_hue(arr, rgb):
    """Replace the brown-leather hue with a team colour, keeping value/shading."""
    im = Image.fromarray(arr, "RGBA")
    hsv = np.asarray(im.convert("HSV"), np.int16)
    h, s, v = hsv[..., 0].copy(), hsv[..., 1], hsv[..., 2]
    a = arr[..., 3]
    cloth = (h >= 5) & (h <= 34) & (s >= 60) & (v >= 40) & (v <= 175) & (a > 127)
    tgt = np.asarray(Image.new("RGB", (1, 1), rgb).convert("HSV"))[0, 0]
    hsv[..., 0] = np.where(cloth, tgt[0], h)
    hsv[..., 1] = np.where(cloth, np.clip(s.astype(np.float32) * 0.55 + tgt[1] * 0.45, 0, 255).astype(np.int16), s)
    hsv[..., 2] = np.where(cloth, np.clip(v.astype(np.float32) * 0.85 + 20, 0, 255).astype(np.int16), v)
    out = np.asarray(Image.fromarray(hsv.astype(np.uint8), "HSV").convert("RGB"), np.uint8)
    return np.dstack([out, arr[..., 3]])


def main():
    outdir = os.path.join(ROOT, OUT, "parts")
    os.makedirs(outdir, exist_ok=True)
    meta = {}
    for name, (src, target_h, pivot, crop, repair) in SPEC.items():
        path = os.path.join(ROOT, src)
        if not os.path.isfile(path):
            raise SystemExit(f"missing part source: {src}")
        a = load_rgba(path)
        if crop:
            m = a[..., 3] > 127
            rows = np.where(m.any(axis=1))[0]
            top, bottom = rows[0], rows[-1] + 1
            y0 = int(top + crop[0] * (bottom - top))
            y1 = int(top + crop[1] * (bottom - top))
            a = a[y0:y1]
        a = trim(a)
        a = np.array(a, copy=True)
        if repair:
            a, filled = remove_internal_dots(a)
        else:
            filled = 0
        h = a.shape[0]
        s = target_h / h
        w = max(1, round(a.shape[1] * s))
        im = Image.fromarray(a, "RGBA").resize((w, target_h), Image.LANCZOS)
        im.save(os.path.join(outdir, f"{name}.png"))
        meta[name] = {"file": f"parts/{name}.png", "w": w, "h": target_h,
                      "pivot": [round(pivot[0] * w, 1), round(pivot[1] * target_h, 1)],
                      "dots_repaired": filled, "source": src}
        print(f"{name:10s} {w:3d}x{target_h:<3d} pivot={meta[name]['pivot']} dots={filled}")
    # Team-tinted variants of the one cloth part, so a rig switches teams
    # without a shader: the brown leather hue is replaced, shading kept.
    cloth = np.asarray(Image.open(os.path.join(outdir, "hip_cloth.png")).convert("RGBA"), np.uint8)
    for team, rgb in (("blue", (46, 108, 214)), ("orange", (226, 116, 34))):
        Image.fromarray(tint_hue(cloth, rgb), "RGBA").save(os.path.join(outdir, f"hip_cloth_{team}.png"))

    json.dump(meta, open(os.path.join(ROOT, OUT, "parts.json"), "w", encoding="utf-8"), indent=1)
    # Godot can only load res:// paths, so the rig textures and their metadata
    # are mirrored into the project (small PNGs, committed).
    godot_parts = os.path.join(ROOT, "game", "assets", "phase02", "rig", "parts")
    os.makedirs(godot_parts, exist_ok=True)
    for f in os.listdir(outdir):
        shutil.copyfile(os.path.join(outdir, f), os.path.join(godot_parts, f))
    godot_meta = {k: {kk: v[kk] for kk in ("file", "w", "h", "pivot")} for k, v in meta.items()}
    gpath = os.path.join(ROOT, "game", "data", "rigs", "humanoid_side_parts.json")
    json.dump(godot_meta, open(gpath, "w", encoding="utf-8"), indent=1)
    print(f"\nwrote {os.path.join(OUT, 'parts.json')} and {os.path.relpath(gpath, ROOT)}")


if __name__ == "__main__":
    main()
