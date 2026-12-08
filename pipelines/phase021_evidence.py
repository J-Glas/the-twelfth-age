#!/usr/bin/env python3
"""Phase 02.1 evidence artefacts.

Builds the pictures the decision is made on:

  reports/phase021_before_after.png    Phase 02 baseline vs Phase 02.1 refined,
                                       every cycle, at a readable size on one
                                       ground line
  reports/phase021_techniques.png      the technique comparison: as generated,
                                       after selection, after refinement
  reports/phase021_<anim>_ingame.gif   the cycle at real game scale (64 px)
  reports/phase021_<anim>_4x.gif       the same cycle at 4x (256 px)
  reports/phase021_walk_before_after.gif  baseline beside refined, same height

Usage: python pipelines/phase021_evidence.py
"""
import glob
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipelines"))
import ae_metrics as M  # noqa: E402

BG = (238, 234, 226)
INK = (32, 28, 22)
MUTED = (122, 114, 104)
LINE = (198, 190, 180)

CYCLES = [
    ("walk", "walk8", 8, 10),
    ("idle", "idle4", 4, 6),
    ("attack", "attack5", 5, 8),
]


def font(size):
    for name in ("seguisb.ttf", "segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def frames(directory, pattern="*.png"):
    files = sorted(p for p in glob.glob(os.path.join(ROOT, directory, pattern))
                   if not any(t in os.path.basename(p) for t in ("sheet", "sizes", "atlas")))
    return [M.load_rgba(f) for f in files]


def baseline_frames(anim):
    name = {"walk": "walk8", "idle": "idle4", "attack": "attack5"}[anim]
    return frames(f"assets/phase02/ai_anim/{name}", f"{name}_*.png")


def raw_frames(anim):
    name = {"walk": "ref_walk8", "idle": "ref_idle4", "attack": "ref_attack5"}[anim]
    action = {"walk": "walk", "idle": "idle", "attack": "attack"}[anim]
    return frames(f"assets/generated/phase021/anim_ref/{name}", f"{action}_right_*.png")


def refined_frames(anim):
    return frames(f"assets/phase021/refined/{anim}", f"{anim}_0*.png")


def to_size(frame, height):
    """Scale a frame so the character is `height` px tall (same rule as the game)."""
    met = M.frame_metrics(frame)
    if met is None:
        return Image.new("RGBA", (1, 1))
    factor = height / float(met["height"])
    im = Image.fromarray(frame, "RGBA")
    return im.resize((max(1, round(im.width * factor)), max(1, round(im.height * factor))),
                     Image.LANCZOS if factor < 1 else Image.NEAREST)


def paste_ground(canvas, im, x, ground_y):
    canvas.paste(im, (x, ground_y - im.height), im)


def before_after(display_h=124):
    f_title, f_row, f_note = font(24), font(15), font(13)
    pad, label_w, gap = 16, 78, 24
    cell_w = int(display_h * 2.6)
    header = 78
    block_h = 22 + 2 * (display_h + 26) + 16
    W = label_w + pad * 2 + cell_w * 8
    H = header + block_h * len(CYCLES) + 20
    sheet = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(sheet)
    d.text((pad, 14), "Phase 02.1 - before / after, one character height on one ground line", font=f_title, fill=INK)
    d.text((pad, 46), "Each pair of rows is one cycle: Phase 02 above (1024 px generation, no selection, no refinement), "
                      "Phase 02.1 below (768 px reference-conditioned, candidates selected, deterministically refined).",
           font=f_note, fill=MUTED)

    y = header
    for anim, _, count, _ in CYCLES:
        before = [to_size(f, display_h) for f in baseline_frames(anim)]
        after = [to_size(f, display_h) for f in refined_frames(anim)]
        d.text((pad, y + 2), anim.upper(), font=f_row, fill=INK)
        y += 22
        for label, ims in (("Phase 02", before), ("Phase 02.1", after)):
            ground = y + display_h
            d.line([(label_w, ground), (W - pad, ground)], fill=LINE, width=1)
            d.text((pad, ground - display_h + 2), label, font=f_note, fill=MUTED)
            for i in range(count):
                if i >= len(ims):
                    break
                im = ims[i]
                x = label_w + pad + i * cell_w + (cell_w - im.width) // 2
                paste_ground(sheet, im, x, ground)
            y = ground + 26
        y += 16
    sheet.save(os.path.join(ROOT, "reports", "phase021_before_after.png"))


def techniques(display_h=112, picks=(0, 2, 4, 6)):
    f_title, f_row, f_note = font(24), font(15), font(13)
    stages = [
        ("as generated (T2)", raw_frames("walk")),
        ("+ candidate selection", frames("assets/generated/phase021/selected/walk", "walk_*.png")),
        ("+ deterministic refinement (T3)", refined_frames("walk")),
    ]
    cell_w = int(display_h * 2.6)
    pad, label_w = 16, 210
    W = label_w + pad * 2 + cell_w * len(picks)
    H = 96 + (display_h + 56) * len(stages) + 8
    sheet = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(sheet)
    d.text((pad, 14), "Phase 02.1 - what each stage actually changes (walk cycle)", font=f_title, fill=INK)
    d.text((pad, 46), "Same four key poses through the pipeline. Selected frames come from two seed runs; refinement enforces one scale, "
                      "one ground line, one contour weight and one palette.", font=f_note, fill=MUTED)
    y = 96
    for label, fs in stages:
        d.text((pad, y + display_h // 2 - 8), label, font=f_row, fill=INK)
        ground = y + display_h
        d.line([(label_w, ground), (W - pad, ground)], fill=LINE, width=1)
        for i, idx in enumerate(picks):
            if idx >= len(fs):
                continue
            im = to_size(fs[idx], display_h)
            x = label_w + pad + i * cell_w + (cell_w - im.width) // 2
            paste_ground(sheet, im, x, ground)
            d.text((label_w + pad + i * cell_w + 4, y + display_h + 8), f"frame {idx}", font=f_note, fill=MUTED)
        y += display_h + 56
    sheet.save(os.path.join(ROOT, "reports", "phase021_techniques.png"))


def gif_from(frames_list, path, height, fps):
    ims = []
    for f in frames_list:
        im = to_size(f, height)
        bg = Image.new("RGB", im.size, BG)
        bg.paste(im, (0, 0), im)
        ims.append(bg.quantize(colors=128, method=Image.MEDIANCUT, dither=Image.NONE))
    ims[0].save(path, save_all=True, append_images=ims[1:], duration=int(1000 / fps), loop=0, optimize=True)


def sized_gifs():
    for anim, _, _, fps in CYCLES:
        fs = refined_frames(anim)
        if not fs:
            continue
        gif_from(fs, os.path.join(ROOT, "reports", f"phase021_{anim}_ingame.gif"), 64, fps)
        gif_from(fs, os.path.join(ROOT, "reports", f"phase021_{anim}_4x.gif"), 256, fps)


def before_after_gif(height=192, fps=10):
    before = baseline_frames("walk")
    after = refined_frames("walk")
    n = min(len(before), len(after))
    pad, label_h = 12, 26
    f_label = font(15)
    frames_out = []
    for i in range(n):
        b = to_size(before[i], height)
        a = to_size(after[i], height)
        W = b.width + a.width + pad * 3
        H = label_h + height + 16
        c = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(c)
        d.text((pad + 2, 4), "Phase 02", font=f_label, fill=MUTED)
        d.text((pad * 2 + b.width + 2, 4), "Phase 02.1", font=f_label, fill=INK)
        ground = label_h + height
        d.line([(pad, ground), (W - pad, ground)], fill=LINE, width=1)
        c.paste(b, (pad + (b.width - b.width) // 2, ground - b.height), b)
        c.paste(a, (pad * 2 + b.width, ground - a.height), a)
        frames_out.append(c.quantize(colors=128, method=Image.MEDIANCUT, dither=Image.NONE))
    frames_out[0].save(os.path.join(ROOT, "reports", "phase021_walk_before_after.gif"),
                       save_all=True, append_images=frames_out[1:],
                       duration=int(1000 / fps), loop=0, optimize=True)


def main():
    os.makedirs(os.path.join(ROOT, "reports"), exist_ok=True)
    before_after()
    techniques()
    sized_gifs()
    before_after_gif()
    out = sorted(os.path.basename(p) for p in glob.glob(os.path.join(ROOT, "reports", "phase021_*")))
    print(json.dumps({"built": out}, indent=1))


if __name__ == "__main__":
    main()
