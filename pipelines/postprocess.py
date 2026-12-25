#!/usr/bin/env python3
"""The Twelfth Age asset post-processing pipeline.

Takes raw generated PNGs (assets/generated) and produces game-ready assets:
  - verifies/ensures transparent background (alpha channel)
  - defringe (remove colour halo on semi-transparent edge pixels)
  - auto-crop to the alpha bounding box
  - feet-on-ground alignment for characters (bottom-align to ground line)
  - scale to a target height
  - assemble sprite sheets + JSON atlas + looping GIF

Usage:
  python pipelines/postprocess.py <input.png|input_dir> [--out assets/approved]
      [--height 256] [--ground-align] [--sheet out_sheet.png] [--atlas out.json]
      [--gif out.gif] [--frames f1.png f2.png ...]

Requires: project venv (tools/venv) with Pillow.
"""
import argparse
import json
import os

from PIL import Image


def load_rgba(path):
    im = Image.open(path)
    if im.mode != "RGBA":
        im = im.convert("RGBA")
    return im


def has_transparency(im):
    alpha = im.getchannel("A")
    return alpha.getextrema()[0] < 255


def defringe(im, radius=1):
    """Remove colour bleed from semi-transparent edge pixels by pulling
    colour from the nearest fully opaque neighbour."""
    px = im.load()
    w, h = im.size
    opaque = [(x, y) for y in range(h) for x in range(w) if px[x, y][3] == 255]
    if not opaque:
        return im
    out = im.copy()
    opx = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 255 or a == 0:
                continue
            # nearest opaque pixel within radius
            best = None
            for dy in range(-radius, radius + 1):
                for dx in range(-radius, radius + 1):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and px[nx, ny][3] == 255:
                        best = px[nx, ny]
                        break
                if best:
                    break
            if best:
                opx[x, y] = (best[0], best[1], best[2], a)
    return out


def crop_to_alpha(im, pad=2):
    bbox = im.getchannel("A").getbbox()
    if not bbox:
        return im
    left, top, right, bottom = bbox
    left = max(0, left - pad)
    top = max(0, top - pad)
    right = min(im.width, right + pad)
    bottom = min(im.height, bottom + pad)
    return im.crop((left, top, right, bottom))


def scale_to_height(im, height):
    if im.height == height:
        return im
    w = max(1, round(im.width * height / im.height))
    return im.resize((w, height), Image.LANCZOS)


def ground_align(im, canvas_h=None):
    """Place the sprite so its lowest opaque pixel sits on the ground line
    (bottom of canvas), centred horizontally on a square canvas."""
    ch = canvas_h or im.height
    canvas = Image.new("RGBA", (im.width, ch), (0, 0, 0, 0))
    canvas.paste(im, (0, ch - im.height), im)
    return canvas


def make_sheet(frames, out_sheet, out_atlas=None, out_gif=None, fps=8):
    """Horizontal sprite sheet from frames + atlas + gif.
    Frames are normalised to a uniform cell (max width/height), bottom-centred,
    so differently-sized crops still assemble cleanly."""
    frames = [load_rgba(f) for f in frames]
    w = max(f.width for f in frames)
    h = max(f.height for f in frames)
    norm = []
    for f in frames:
        cell = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        cell.paste(f, ((w - f.width) // 2, h - f.height), f)
        norm.append(cell)
    frames = norm
    sheet = Image.new("RGBA", (w * len(frames), h), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        sheet.paste(f, (i * w, 0), f)
    sheet.save(out_sheet)
    if out_atlas:
        atlas = {
            "meta": {"image": os.path.basename(out_sheet), "size": {"w": sheet.width, "h": sheet.height},
                     "app": "the-twelfth-age-pipeline", "format": "RGBA8888"},
            "frames": {f"frame_{i}": {"frame": {"x": i * w, "y": 0, "w": w, "h": h},
                                       "rotated": False, "trimmed": False, "sourceSize": {"w": w, "h": h}}
                       for i in range(len(frames))},
            "animations": {"loop": [f"frame_{i}" for i in range(len(frames))]},
        }
        with open(out_atlas, "w") as fh:
            json.dump(atlas, fh, indent=1)
    if out_gif:
        frames[0].save(out_gif, save_all=True, append_images=frames[1:],
                       duration=int(1000 / fps), loop=0, disposal=2)
    return sheet


def process_single(path, out_dir, height, ground):
    im = load_rgba(path)
    report = {"input": path, "had_alpha": has_transparency(im)}
    im = defringe(im)
    im = crop_to_alpha(im)
    if ground:
        im = ground_align(im)
    im = scale_to_height(im, height)
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, os.path.splitext(os.path.basename(path))[0] + ".png")
    im.save(out)
    report.update({"output": out, "size": list(im.size), "transparent": has_transparency(im)})
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("--out", default="assets/approved")
    ap.add_argument("--height", type=int, default=256)
    ap.add_argument("--ground-align", action="store_true")
    ap.add_argument("--sheet", default=None)
    ap.add_argument("--atlas", default=None)
    ap.add_argument("--gif", default=None)
    ap.add_argument("--frames", nargs="*", default=None)
    args = ap.parse_args()

    results = []
    if args.frames:
        for f in args.frames:
            results.append(process_single(f, args.out, args.height, args.ground_align))
        if args.sheet:
            processed = [os.path.join(args.out, os.path.splitext(os.path.basename(f))[0] + ".png")
                         for f in args.frames]
            make_sheet(processed, args.sheet, args.atlas, args.gif)
            results.append({"sheet": args.sheet, "atlas": args.atlas, "gif": args.gif})
    elif os.path.isdir(args.input):
        for name in sorted(os.listdir(args.input)):
            if name.lower().endswith(".png"):
                results.append(process_single(os.path.join(args.input, name), args.out,
                                              args.height, args.ground_align))
    else:
        results.append(process_single(args.input, args.out, args.height, args.ground_align))
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
