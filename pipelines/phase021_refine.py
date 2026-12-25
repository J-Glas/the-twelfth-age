#!/usr/bin/env python3
"""Phase 02.1 track T3 - deterministic post-processing.

No GPU, no randomness: given the accepted frames of one cycle, this stage makes
them behave like a single animation instead of eight separate pictures.

Reported negative result (see reports/PHASE_02_1_REPORT.md): rescaling or rotating
the club blob to force identical weapon geometry was implemented and then removed -
scaling about the centroid fragmented the silhouette into up to 8 pieces, and the
club's principal axis is unstable for a compact stone head. Weapon consistency is
therefore enforced by generation wording plus candidate rejection, not by image
surgery.

  1. weapon reattachment  - a stone club that survived the cut-out as a floating
                            island is translated toward the body until it touches
                            (max `--max-shift` px), so the silhouette is one piece
  2. fragment removal     - small islands far from the body are dropped
  3. registration         - ONE scale for the whole cycle (no per-frame scaling,
                            so no size flicker), pivot at the set-median
                            lower-body centroid, feet on one ground line
  4. outline re-ink       - the outermost `--outline` px of the silhouette are
                            repainted with the art-direction contour colour, so
                            every frame carries the same contour weight
  5. palette locking      - every frame is quantised to one palette built from
                            the whole cycle, which removes colour flicker

Outputs frames, a sheet, an atlas, GIFs at in-game scale and at 4x, and a JSON
manifest of every repair that was applied.

Usage:
  python pipelines/phase021_refine.py <frame_dir> --name walk \
      [--glob '*.png'] [--cell 256] [--height 192] [--fps 10] \
      [--out assets/phase021/refined] [--palette 48] [--outline 3]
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
sys.path.insert(0, os.path.join(ROOT, "pipelines"))
import ae_metrics as M  # noqa: E402

GROUND_MARGIN = 6


def shift_patch(a, m, dx, dy):
    """Translate the given mask's pixels by (dx, dy), leaving the rest alone."""
    out = np.zeros_like(a)
    ys, xs = np.nonzero(m)
    ys2, xs2 = ys + dy, xs + dx
    ok = (ys2 >= 0) & (ys2 < a.shape[0]) & (xs2 >= 0) & (xs2 < a.shape[1])
    out[ys2[ok], xs2[ok]] = a[ys[ok], xs[ok]]
    keep = ~m
    out[keep] = a[keep]
    return out


def reattach_weapon(a, met, max_shift=14):
    """Move a floating club toward the body until the silhouettes touch."""
    wb = met["weapon"]
    if wb is None or not wb.get("separate_component"):
        return a, 0, None
    m = met["mask"]
    lab = met["labels"]
    body = lab == met["biggest"]
    weapon = lab == wb["label"]
    best = None
    for shift in range(0, max_shift + 1):
        for dx, dy in ((shift, 0), (-shift, 0), (0, shift), (0, -shift),
                       (shift, shift), (-shift, shift), (shift, -shift), (-shift, -shift)):
            moved = ndimage.shift(weapon.astype(np.uint8), (dy, dx), order=0, mode="constant") > 0
            if moved.sum() < 0.6 * weapon.sum():
                continue
            if (ndimage.binary_dilation(moved, np.ones((3, 3))) & body).any():
                cost = abs(dx) + abs(dy)
                if best is None or cost < best[0]:
                    best = (cost, dx, dy, moved)
        if best:
            break
    if best is None:
        return a, 0, "no touching shift found within %d px" % max_shift
    _, dx, dy, moved = best
    out = np.zeros_like(a)
    out[moved] = a[weapon]
    rest = m & ~weapon
    out[rest] = a[rest]
    return out, abs(dx) + abs(dy), None


def drop_fragments(a, met, min_share=0.015, min_gap=4):
    """Remove small islands that are not the club and not the body."""
    lab, n = met["labels"], met["components"]
    if n <= 1:
        return a, 0
    m = met["mask"]
    body = lab == met["biggest"]
    wb = met["weapon"]
    keep_labels = {met["biggest"]}
    removed = 0
    for i in range(1, n + 1):
        if i in keep_labels:
            continue
        blob = lab == i
        share = blob.sum() / m.sum()
        if wb is not None and i == wb["label"]:
            continue
        if share < min_share and not (ndimage.binary_dilation(blob, np.ones((3, 3))) & body).any():
            a = a.copy()
            a[blob] = 0
            removed += 1
    return a, removed


def reink_outline(a, width):
    if width <= 0:
        return a
    m = M.mask_of(a)
    if not m.any():
        return a
    inner = ndimage.binary_erosion(m, np.ones((2 * width + 1, 2 * width + 1)))
    band = m & ~inner
    out = a.copy()
    out[band, 0] = M.OUTLINE_RGB[0]
    out[band, 1] = M.OUTLINE_RGB[1]
    out[band, 2] = M.OUTLINE_RGB[2]
    out[band, 3] = 255
    return out


def place(a, met, scale, cell, target_ground, pivot_x):
    crop = a[met["top"]:met["ground"] + 1]
    nw = max(1, round(crop.shape[1] * scale))
    nh = max(1, round(crop.shape[0] * scale))
    small = np.asarray(Image.fromarray(crop, "RGBA").resize((nw, nh), Image.LANCZOS), np.uint8)
    canvas = np.zeros((cell, cell, 4), np.uint8)
    px = met["pivot"] * scale
    x = int(round(cell / 2 - px))
    y = int(round(target_ground - nh))
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(cell, x + nw), min(cell, y + nh)
    if x1 <= x0 or y1 <= y0:
        return canvas
    canvas[y0:y1, x0:x1] = small[y0 - y:y1 - y, x0 - x:x1 - x]
    return canvas


def build_palette(frames, colors):
    mosaic = Image.new("RGB", (len(frames) * frames[0].shape[1], frames[0].shape[0]), (0, 0, 0))
    for i, f in enumerate(frames):
        flat = Image.fromarray(M.flatten(f), "RGB")
        mosaic.paste(flat, (i * f.shape[1], 0))
    pal = mosaic.quantize(colors=colors, method=Image.MEDIANCUT, dither=Image.NONE)
    return pal


def lock_palette(a, pal):
    clean = a.copy()
    m = M.mask_of(a)
    clean[~m, :3] = (238, 234, 226)  # keep the palette from spending colours on transparent pixels
    rgb = Image.fromarray(clean[..., :3], "RGB")
    q = rgb.quantize(palette=pal, dither=Image.NONE).convert("RGB")
    out = np.asarray(q, np.uint8)
    return np.dstack([out, a[..., 3]])


def sheet(frames):
    h, w = frames[0].shape[:2]
    out = Image.new("RGBA", (w * len(frames), h), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        out.paste(Image.fromarray(f, "RGBA"), (i * w, 0), Image.fromarray(f, "RGBA"))
    return out


def gif_resampled(frames, path, fps, authored_height, display_height):
    """Render the cycle at a character height in pixels, using the same
    downscale for every frame so nothing jitters."""
    factor = display_height / float(authored_height)
    ims = []
    for f in frames:
        im = Image.fromarray(f, "RGBA")
        size = (max(1, round(im.width * factor)), max(1, round(im.height * factor)))
        im = im.resize(size, Image.LANCZOS if factor < 1 else Image.NEAREST)
        bg = Image.new("RGB", im.size, (238, 234, 226))
        bg.paste(im, (0, 0), im)
        ims.append(bg.quantize(colors=128, method=Image.MEDIANCUT, dither=Image.NONE))
    ims[0].save(path, save_all=True, append_images=ims[1:], duration=int(1000 / fps), loop=0, optimize=True)


def gif(frames, path, fps=10, scale=1):
    ims = []
    for f in frames:
        im = Image.fromarray(f, "RGBA")
        if scale != 1:
            im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
        bg = Image.new("RGB", im.size, (238, 234, 226))
        bg.paste(im, (0, 0), im)
        ims.append(bg.quantize(colors=128, method=Image.MEDIANCUT, dither=Image.NONE))
    ims[0].save(path, save_all=True, append_images=ims[1:], duration=int(1000 / fps), loop=0, optimize=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("frame_dir")
    ap.add_argument("--name", required=True)
    ap.add_argument("--glob", default="*.png")
    ap.add_argument("--cell", type=int, default=256)
    ap.add_argument("--height", type=int, default=192)
    ap.add_argument("--fps", type=float, default=10.0)
    ap.add_argument("--out", default="assets/phase021/refined")
    ap.add_argument("--palette", type=int, default=48)
    ap.add_argument("--outline", type=int, default=3)
    ap.add_argument("--max-shift", type=int, default=14)
    ap.add_argument("--scale-from", default=None, metavar="DIR",
                    help="take the common scale from this frame directory's median silhouette "
                         "height instead of this cycle's own. Needed wherever a cycle's median "
                         "frame is not a standing frame: a death cycle normalises its own median "
                         "to --height, which blows the standing frames up by up to 1.3x against "
                         "every other cycle of the same unit")
    ap.add_argument("--substitute", action="append", default=[],
                    help="IDX=SRC: replace frame IDX with a copy of frame SRC (cycle repair "
                         "when a frame cannot be repaired deterministically)")
    a = ap.parse_args()

    files = sorted(p for p in glob.glob(os.path.join(ROOT, a.frame_dir, a.glob))
                   if not any(t in os.path.basename(p) for t in ("sheet", "sizes", "atlas")))
    if not files:
        raise SystemExit(f"no frames in {a.frame_dir}")
    raw = [M.load_rgba(f) for f in files]
    substitutions = []
    for spec in a.substitute:
        dst_i, _, src_i = spec.partition("=")
        d_i, s_i = int(dst_i), int(src_i)
        if 0 <= d_i < len(raw) and 0 <= s_i < len(raw):
            raw[d_i] = raw[s_i].copy()
            substitutions.append({"frame": d_i, "copied_from": s_i})
    metrics = [M.frame_metrics(f) for f in raw]
    if any(m is None for m in metrics):
        raise SystemExit("a frame has no opaque pixels")

    heights = [m["height"] for m in metrics]
    pivots = [m["pivot"] for m in metrics]
    median_h = float(np.median(heights))
    median_pivot = float(np.median(pivots))
    areas = [m["weapon"]["area"] for m in metrics if m["weapon"]]
    median_area = float(np.median(areas)) if areas else 0.0
    scale_from_h = None
    if a.scale_from:
        ref = [M.frame_metrics(M.load_rgba(p)) for p in sorted(
            p for p in glob.glob(os.path.join(ROOT, a.scale_from, a.glob))
            if not any(t in os.path.basename(p) for t in ("sheet", "sizes", "atlas")))]
        ref = [m for m in ref if m]
        if not ref:
            raise SystemExit(f"no frames to take the scale from in {a.scale_from}")
        scale_from_h = float(np.median([m["height"] for m in ref]))
    scale = a.height / (scale_from_h or median_h)

    report = {"name": a.name, "frames": len(raw), "substitutions": substitutions,
              "median_height": median_h, "scale_from": a.scale_from,
              "scale_from_height": scale_from_h,
              "median_pivot": round(median_pivot, 1), "median_weapon_area": median_area,
              "common_scale": round(scale, 4), "outline_px": a.outline, "palette": a.palette,
              "per_frame": []}

    stage1 = []
    for f, met in zip(raw, metrics):
        f2, shift_cost, shift_note = reattach_weapon(f.copy(), met, a.max_shift)
        met2 = M.frame_metrics(f2)
        f3, dropped = drop_fragments(f2, met2)
        met3 = M.frame_metrics(f3)
        f4 = f3
        met4 = M.frame_metrics(f4)
        if met4["components"] > 1:
            f4, speck = drop_fragments(f4, met4, min_share=0.004, min_gap=2)
            met4 = M.frame_metrics(f4)
            dropped += speck
        if met4["components"] > 1:
            f5, shift2, _ = reattach_weapon(f4.copy(), met4, a.max_shift)
            if M.frame_metrics(f5)["components"] < met4["components"]:
                f4 = f5
                met4 = M.frame_metrics(f4)
                shift_cost += shift2
        report["per_frame"].append({
            "file": os.path.relpath(files[len(stage1)], ROOT),
            "weapon_reattach_px": shift_cost, "reattach_note": shift_note,
            "fragments_removed": dropped,
            "weapon_area": met3["weapon"]["area"] if met3["weapon"] else None,
            "components_before": met["components"], "components_after": met4["components"],
        })
        stage1.append((f4, met4))

    frames = []
    for f, met in stage1:
        placed = place(f, met, scale, a.cell, a.cell - GROUND_MARGIN, median_pivot)
        frames.append(reink_outline(placed, a.outline))

    pal = build_palette(frames, a.palette)
    frames = [lock_palette(f, pal) for f in frames]

    outdir = os.path.join(ROOT, a.out, a.name)
    os.makedirs(outdir, exist_ok=True)
    for i, f in enumerate(frames):
        Image.fromarray(f, "RGBA").save(os.path.join(outdir, f"{a.name}_{i:02d}.png"))

    sh = sheet(frames)
    sh.save(os.path.join(outdir, f"{a.name}_sheet.png"))
    atlas = {"meta": {"image": f"{a.name}_sheet.png", "size": {"w": sh.width, "h": sh.height},
                      "app": "the-twelfth-age-phase021", "ground_line": a.cell - GROUND_MARGIN},
             "frames": {f"frame_{i}": {"frame": {"x": i * a.cell, "y": 0, "w": a.cell, "h": a.cell},
                                       "pivot": {"x": a.cell // 2, "y": a.cell - GROUND_MARGIN}}
                        for i in range(len(frames))},
             "animations": {"loop": {"frames": [f"frame_{i}" for i in range(len(frames))],
                                     "fps": a.fps, "loop": True}}}
    json.dump(atlas, open(os.path.join(outdir, f"{a.name}_atlas.json"), "w", encoding="utf-8"), indent=1)
    # in-game scale (64 px character) and 4x magnification of it (256 px), the two
    # sizes at which the animation has to hold up
    gif_resampled(frames, os.path.join(outdir, f"{a.name}_ingame_64px.gif"), a.fps, a.height, 64)
    gif_resampled(frames, os.path.join(outdir, f"{a.name}_4x_256px.gif"), a.fps, a.height, 256)

    report["out"] = os.path.relpath(outdir, ROOT)
    json.dump(report, open(os.path.join(ROOT, "reports", f"_phase021_refine_{a.name}.json"), "w",
                           encoding="utf-8"), indent=1)
    print(json.dumps({k: report[k] for k in ("name", "frames", "common_scale", "median_weapon_area")}, indent=1))
    print(f"refined -> {report['out']}")


if __name__ == "__main__":
    main()
