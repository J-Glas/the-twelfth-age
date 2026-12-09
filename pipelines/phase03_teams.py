#!/usr/bin/env python3
"""Phase 03 team variants - deterministic, colour-vision-accessible.

Team identity is deliberately NOT a hue wash over the character. A blue-versus-
orange sprite sheet alone fails the deuteranopia/protanopia test as soon as the
two teams stand next to each other, and a palette remap also destroys the art
direction's palette lock. So the variant is built from two things that survive a
colour-vision deficiency:

  * shape - blue team wears a round disc badge, orange team a diamond badge
  * position - a team-coloured ring on the ground under the feet

Both are drawn deterministically from the frame's own silhouette bounding box, so
the badge sits on the shoulder of every frame regardless of the pose, and no
frame pair can disagree about the team.

Usage:
  tools/venv/Scripts/python.exe pipelines/phase03_teams.py [--units a b]
"""
import argparse
import glob
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipelines"))
import ae_metrics as M  # noqa: E402

TEAMS = {
    "blue": {"rgb": (36, 96, 214), "shape": "disc", "mark": "circle"},
    "orange": {"rgb": (238, 122, 14), "shape": "diamond", "mark": "diamond"},
}
INK = M.OUTLINE_RGB
BASE = os.path.join(ROOT, "assets", "phase03")


def gif_resampled(frames, path, fps, height, target):
    scale = target / float(height)
    ims = []
    for f in frames:
        im = Image.fromarray(f, "RGBA")
        w = max(1, int(round(im.width * scale)))
        h = max(1, int(round(im.height * scale)))
        ims.append(im.resize((w, h), Image.LANCZOS))
    ims[0].save(path, save_all=True, append_images=ims[1:], duration=int(1000 / fps),
                loop=0, disposal=2, format="GIF")


def decorate(frame, team, body_height):
    """Draw the badge and the ground ring for one team onto one frame."""
    a = frame.copy()
    mask = M.mask_of(a)
    if not mask.any():
        return a
    ys, xs = np.nonzero(mask)
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    w = x1 - x0 + 1
    h = y1 - y0 + 1
    rgb = TEAMS[team]["rgb"]
    im = Image.fromarray(a, "RGBA")
    d = ImageDraw.Draw(im)

    # shoulder badge: relative to the frame's own silhouette, so it tracks the pose
    r = max(3, int(round(h * 0.055)))
    cx = int(round(x0 + 0.30 * w))
    cy = int(round(y0 + 0.22 * h))
    if TEAMS[team]["shape"] == "disc":
        d.ellipse([cx - r - 1, cy - r - 1, cx + r + 1, cy + r + 1], fill=INK + (255,))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=rgb + (255,))
    else:
        pts = [(cx, cy - r - 1), (cx + r + 1, cy), (cx, cy + r + 1), (cx - r - 1, cy)]
        d.polygon(pts, fill=INK + (255,))
        pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
        d.polygon(pts, fill=rgb + (255,))

    # ground ring under the feet, drawn behind the sprite where it intersects the body
    ring_y = y1 + 2
    rw = max(6, int(round(w * 0.55)))
    ring = Image.new("RGBA", im.size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.ellipse([int(x0 + w / 2) - rw, ring_y - 2, int(x0 + w / 2) + rw, ring_y + 3],
               outline=INK + (255,), width=2)
    rd.ellipse([int(x0 + w / 2) - rw + 1, ring_y - 1, int(x0 + w / 2) + rw - 1, ring_y + 2],
               outline=rgb + (255,), width=1)
    im = Image.alpha_composite(ring, im)
    return np.asarray(im, np.uint8)


def sheet(frames):
    if not frames:
        return None
    h, w = frames[0].shape[:2]
    out = Image.new("RGBA", (w * len(frames), h), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        out.paste(Image.fromarray(f, "RGBA"), (i * w, 0))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--units", nargs="*", default=None)
    a = ap.parse_args()

    units = a.units or sorted(d for d in os.listdir(BASE)
                              if os.path.isdir(os.path.join(BASE, d)) and d != "teams")
    report = []
    for unit in units:
        for cycle_dir in sorted(glob.glob(os.path.join(BASE, unit, "*"))):
            cycle = os.path.basename(cycle_dir)
            if not os.path.isdir(cycle_dir) or cycle == "teams":
                continue
            files = sorted(glob.glob(os.path.join(cycle_dir, f"{cycle}_[0-9][0-9].png")))
            if not files:
                continue
            raw = [M.load_rgba(f) for f in files]
            height = float(np.median([M.frame_metrics(f)["height"] for f in raw]))
            fps = 10.0
            atlas = os.path.join(cycle_dir, f"{cycle}_atlas.json")
            if os.path.isfile(atlas):
                fps = float(json.load(open(atlas, encoding="utf-8"))["animations"]["loop"]["fps"])
            for team in TEAMS:
                outdir = os.path.join(cycle_dir, "teams", team)
                os.makedirs(outdir, exist_ok=True)
                frames = [decorate(f, team, height) for f in raw]
                for i, f in enumerate(frames):
                    Image.fromarray(f, "RGBA").save(os.path.join(outdir, f"{cycle}_{i:02d}.png"))
                sheet(frames).save(os.path.join(outdir, f"{cycle}_sheet.png"))
                gif_resampled(frames, os.path.join(outdir, f"{cycle}_ingame_64px.gif"), fps, height, 64)
                gif_resampled(frames, os.path.join(outdir, f"{cycle}_4x_256px.gif"), fps, height, 256)
                report.append({"unit": unit, "cycle": cycle, "team": team, "frames": len(frames),
                               "shape": TEAMS[team]["shape"], "rgb": list(TEAMS[team]["rgb"]),
                               "badge_radius_px": max(3, int(round(height * 0.055))),
                               "out": os.path.relpath(outdir, ROOT)})
                print(f"{unit:20s} {cycle:7s} {team:6s} -> {os.path.relpath(outdir, ROOT)}")
    json.dump(report, open(os.path.join(ROOT, "reports", "_p03_teams.json"), "w", encoding="utf-8"),
              indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
