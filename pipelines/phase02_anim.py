#!/usr/bin/env python3
"""Phase 02 animation normalisation, assembly and team variants.

Turns a directory of raw generated frames into a consistent, game-ready set:

  * one common scale for the whole cycle (target character height), so the
    natural vertical bob of a walk survives while proportions stay comparable
  * automatic ground alignment: the lowest opaque pixel of every frame lands
    on one shared ground line
  * pivot normalisation: the lower-body centroid (hips + legs) is placed on the
    cell's horizontal centre, so a weapon sticking out to one side cannot drag
    the character off the pivot
  * sprite sheet + JSON atlas + looping GIF
  * blue and orange team variants (loincloth/strap recoloured) plus a team
    symbol badge, so colour is never the only channel
  * PNG comparison sheets at gameplay resolutions

Usage:
  python pipelines/phase02_anim.py <frame_dir> --name walk \
      [--out assets/phase02] [--cell 256] [--target-height 192] [--fps 10]
"""
import argparse
import glob
import json
import os
import shutil

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GROUND_MARGIN = 6          # px between the ground line and the cell bottom
TEAM_COLOURS = {"blue": (46, 108, 214), "orange": (226, 116, 34)}


def load(path):
    im = Image.open(path)
    return np.asarray(im.convert("RGBA"), dtype=np.uint8)


def to_pil(arr):
    return Image.fromarray(arr, "RGBA")


def alpha_mask(arr, thr=127):
    return arr[..., 3] > thr


def body_pivot_x(mask):
    """Horizontal centroid of the lower body (hips + legs), used as the pivot."""
    rows = np.where(mask.any(axis=1))[0]
    if rows.size == 0:
        return mask.shape[1] / 2.0
    top, bottom = rows[0], rows[-1]
    h = max(1, bottom - top)
    band = mask[top + int(0.55 * h): bottom + 1]
    ys, xs = np.nonzero(band)
    if xs.size == 0:
        return mask.shape[1] / 2.0
    return float(xs.mean())


def resize_rgba(arr, w, h):
    im = to_pil(arr).resize((max(1, w), max(1, h)), Image.LANCZOS)
    return np.asarray(im, dtype=np.uint8)


def normalise(frames, cell=256, target_height=192):
    """Common scale + ground alignment + pivot normalisation. Returns arrays."""
    heights = []
    for f in frames:
        rows = np.where(alpha_mask(f).any(axis=1))[0]
        heights.append(rows[-1] - rows[0] + 1 if rows.size else 1)
    ref_h = float(np.median(heights))
    scale = target_height / ref_h
    out = []
    for f in frames:
        m = alpha_mask(f)
        rows = np.where(m.any(axis=1))[0]
        cols = np.where(m.any(axis=0))[0]
        if rows.size == 0:
            out.append(np.zeros((cell, cell, 4), np.uint8))
            continue
        top, bottom, left, right = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
        crop = f[top:bottom, left:right]
        pivot = body_pivot_x(m[:, left:right])
        nw, nh = max(1, round(crop.shape[1] * scale)), max(1, round(crop.shape[0] * scale))
        small = resize_rgba(crop, nw, nh)
        if small.shape[0] > cell - GROUND_MARGIN or small.shape[1] > cell:
            k = min((cell - GROUND_MARGIN) / small.shape[0], cell / small.shape[1])
            nw, nh = max(1, int(small.shape[1] * k)), max(1, int(small.shape[0] * k))
            small = resize_rgba(small, nw, nh)
        canvas = np.zeros((cell, cell, 4), np.uint8)
        px = int(round(pivot * scale))
        x = int(round(cell / 2 - px))
        y = cell - GROUND_MARGIN - small.shape[0]
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(cell, x + small.shape[1]), min(cell, y + small.shape[0])
        if x1 <= x0 or y1 <= y0:
            out.append(canvas)
            continue
        canvas[y0:y1, x0:x1] = small[y0 - y:y1 - y, x0 - x:x1 - x]
        out.append(canvas)
    return out, scale


def make_sheet(frames):
    h, w = frames[0].shape[:2]
    sheet = Image.new("RGBA", (w * len(frames), h), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        sheet.paste(to_pil(f), (i * w, 0), to_pil(f))
    return sheet


def make_atlas(sheet, n, cell, fps, name):
    return {
        "meta": {"image": f"{name}_sheet.png", "size": {"w": sheet.width, "h": sheet.height},
                 "app": "the-twelfth-age-phase02", "format": "RGBA8888", "ground_line": cell - GROUND_MARGIN},
        "frames": {f"frame_{i}": {"frame": {"x": i * cell, "y": 0, "w": cell, "h": cell},
                                  "rotated": False, "trimmed": False,
                                  "sourceSize": {"w": cell, "h": cell},
                                  "pivot": {"x": cell // 2, "y": cell - GROUND_MARGIN}}
                   for i in range(n)},
        "animations": {"loop": {"frames": [f"frame_{i}" for i in range(n)], "fps": fps,
                                "loop": True, "ground": cell - GROUND_MARGIN}},
    }


def make_gif(frames, path, fps=10, scale=2):
    ims = []
    for f in frames:
        im = to_pil(f).resize((f.shape[1] * scale, f.shape[0] * scale), Image.LANCZOS)
        bg = Image.new("RGB", im.size, (238, 234, 226))
        bg.paste(im, (0, 0), im)
        ims.append(bg.quantize(colors=128, method=Image.MEDIANCUT, dither=Image.NONE))
    ims[0].save(path, save_all=True, append_images=ims[1:], duration=int(1000 / fps), loop=0, optimize=True)


def tint_team(arr, team):
    """Recolour the brown leather (loincloth, strap) to the team colour, keeping
    shading: hue replaced, value and saturation kept close to the source."""
    im = to_pil(arr)
    hsv = np.asarray(im.convert("HSV"), np.int16)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    a = arr[..., 3]
    # brown leather: hue ~10-45 deg of 255 (=> 7-32), saturated, mid dark
    leather = (h >= 5) & (h <= 34) & (s >= 60) & (v >= 40) & (v <= 175) & (a > 127)
    r, g, b = TEAM_COLOURS[team]
    tgt = np.asarray(Image.new("RGB", (1, 1), (r, g, b)).convert("HSV"))[0, 0]
    hsv[..., 0] = np.where(leather, tgt[0], h)
    hsv[..., 1] = np.where(leather, np.clip((s.astype(np.float32) * 0.55 + tgt[1] * 0.45), 0, 255).astype(np.int16), s)
    hsv[..., 2] = np.where(leather, np.clip((v.astype(np.float32) * 0.85 + 20), 0, 255).astype(np.int16), v)
    out = np.asarray(Image.fromarray(hsv.astype(np.uint8), "HSV").convert("RGB"), np.uint8)
    rgba = np.dstack([out, arr[..., 3]])
    return rgba


def team_badge(arr, team):
    """Draw a team symbol above the head: triangle for blue, square for orange.
    Shape differs, so the marker survives greyscale and colour blindness."""
    im = to_pil(arr)
    d = ImageDraw.Draw(im)
    m = alpha_mask(arr)
    rows = np.where(m.any(axis=1))[0]
    cols = np.where(m.any(axis=0))[0]
    if rows.size == 0:
        return arr
    cx = int((cols[0] + cols[-1]) / 2)
    y = max(10, int(rows[0]) - 12)
    size = max(9, int(arr.shape[1] * 0.055))
    col = TEAM_COLOURS[team] + (255,)
    edge = (24, 20, 18, 255)
    if team == "blue":
        pts = [(cx, y - size), (cx - size, y + size // 2), (cx + size, y + size // 2)]
        d.polygon(pts, fill=col, outline=edge)
    else:
        d.rectangle([cx - size, y - size // 2, cx + size, y + size // 2], fill=col, outline=edge)
    return np.asarray(im, dtype=np.uint8)


def check_sheet(frames, bg=(238, 234, 226)):
    """Small labelled comparison strip: original resolution + 96/64/48 px."""
    sizes = [None, 96, 64, 48]
    pad, label_h = 8, 16
    max_h = frames[0].shape[0]
    cell_w = max_h + pad
    W = cell_w * len(frames) * len(sizes)
    H = max_h + label_h + pad * 2
    out = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(out)
    x0 = 0
    for s in sizes:
        for i, f in enumerate(frames):
            im = to_pil(f)
            if s:
                im = im.resize((max(1, round(im.width * s / im.height)), s), Image.LANCZOS)
            tile = Image.new("RGB", (cell_w, max_h), bg)
            tile.paste(im, ((cell_w - im.width) // 2, max_h - im.height), im)
            out.paste(tile, (x0, label_h + pad // 2))
            d.text((x0 + 4, 3), f"f{i}  {s or 'native'}px", fill=(40, 36, 32))
            x0 += cell_w
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("frame_dir")
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", default="assets/phase02")
    ap.add_argument("--cell", type=int, default=256)
    ap.add_argument("--target-height", type=int, default=192)
    ap.add_argument("--fps", type=float, default=10.0)
    ap.add_argument("--glob", default="*.png")
    a = ap.parse_args()

    files = sorted(p for p in glob.glob(os.path.join(a.frame_dir, a.glob)) if "sheet" not in os.path.basename(p))
    if not files:
        raise SystemExit(f"no frames in {a.frame_dir}")
    raw = [load(p) for p in files]
    frames, scale = normalise(raw, a.cell, a.target_height)

    outdir = os.path.join(a.out, "ai_anim", a.name)
    os.makedirs(outdir, exist_ok=True)
    paths = []
    for i, f in enumerate(frames):
        p = os.path.join(outdir, f"{a.name}_{i:02d}.png")
        to_pil(f).save(p)
        paths.append(p)

    sheet = make_sheet(frames)
    sheet_path = os.path.join(outdir, f"{a.name}_sheet.png")
    sheet.save(sheet_path)
    atlas = make_atlas(sheet, len(frames), a.cell, a.fps, a.name)
    json.dump(atlas, open(os.path.join(outdir, f"{a.name}_atlas.json"), "w", encoding="utf-8"), indent=1)
    make_gif(frames, os.path.join(outdir, f"{a.name}.gif"), fps=a.fps)

    teams = {}
    for team in ("blue", "orange"):
        tf = [team_badge(tint_team(f, team), team) for f in frames]
        td = os.path.join(a.out, "team", f"{a.name}_{team}")
        os.makedirs(td, exist_ok=True)
        tp = []
        for i, f in enumerate(tf):
            p = os.path.join(td, f"{a.name}_{team}_{i:02d}.png")
            to_pil(f).save(p)
            tp.append(p)
        make_sheet(tf).save(os.path.join(td, f"{a.name}_{team}_sheet.png"))
        teams[team] = tp

    check_sheet(frames).save(os.path.join(outdir, f"{a.name}_sizes.png"))
    # mirror into the Godot project: the preview scene loads res:// paths
    src_root = os.path.join(ROOT, a.out)
    dst_root = os.path.join(ROOT, "game", a.out)
    for sub in ("ai_anim",):
        s_dir = os.path.join(src_root, sub)
        d_dir = os.path.join(dst_root, sub)
        if os.path.isdir(s_dir):
            shutil.copytree(s_dir, d_dir, dirs_exist_ok=True)

    summary = {"name": a.name, "frames": len(frames), "cell": a.cell, "fps": a.fps,
               "common_scale": round(scale, 4), "target_height": a.target_height,
               "ground_line": a.cell - GROUND_MARGIN, "files": paths, "sheet": sheet_path,
               "teams": teams}
    json.dump(summary, open(os.path.join(outdir, f"{a.name}_manifest.json"), "w", encoding="utf-8"), indent=1)
    print(json.dumps({k: summary[k] for k in ("name", "frames", "cell", "common_scale", "ground_line")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
