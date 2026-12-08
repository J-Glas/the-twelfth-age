#!/usr/bin/env python3
"""Phase 02 report artefacts.

Builds the two deliverables that a human actually judges:

  reports/art_direction_comparison.png   three art directions + the Phase 01
                                         asset, each at native size and at
                                         96 / 64 / 48 px gameplay height
  reports/animation_comparison.gif       AI frame animation beside the
                                         Skeleton2D rig, frame by frame, at
                                         original resolution

Everything is composed from files that already exist, so the report images can
be rebuilt without touching the GPU.

Usage: python pipelines/phase02_report.py
"""
import glob
import json
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BG = (238, 234, 226)
INK = (32, 28, 24)
MUTED = (120, 112, 104)

STYLES = [
    ("A - AE Heavy Ink", "assets/generated/phase02/turnaround_fix/warrior2_A_turnfix_s2/right.png",
     "chosen direction for the walk/attack work"),
    ("B - AE Chibi Soft", "assets/generated/phase02/turnaround/warrior2_B_chibisoft_turn/right.png",
     "rejected: anime eyes, blush, thin tapered line"),
    ("C - AE Papercut", "assets/generated/phase02/turnaround/warrior2_C_papercut_turn/right.png",
     "runner-up: clean silhouette, flatter render, generic read"),
    ("Phase 01 (rejected)", "assets/approved/stone_warrior.png",
     "front-facing, thin contour, inconsistent weapon"),
]

SIZES = [None, 96, 64, 48]


def font(size):
    for name in ("seguisb.ttf", "segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def trim_alpha(path):
    im = Image.open(path).convert("RGBA")
    m = np.asarray(im)[..., 3] > 8
    rows, cols = np.where(m.any(axis=1))[0], np.where(m.any(axis=0))[0]
    if rows.size == 0:
        return im
    return im.crop((cols[0], rows[0], cols[-1] + 1, rows[-1] + 1))


def scale_to_height(im, h):
    return im.resize((max(1, round(im.width * h / im.height)), h), Image.LANCZOS)


def art_direction_sheet(out_path):
    """Grid: one row per gameplay size, one column per art direction."""
    f_title = font(26)
    f_row = font(17)
    f_small = font(14)
    row_label_w = 96
    col_w = 300
    native_h = 300
    row_h = {"native": native_h + 14, 96: 110, 64: 78, 48: 62}

    cols = []
    for label, path, note in STYLES:
        full = os.path.join(ROOT, path)
        if not os.path.isfile(full):
            continue
        sprite = trim_alpha(full)
        cells = {}
        for s in SIZES:
            key = "native" if s is None else s
            cells[key] = scale_to_height(sprite, native_h if s is None else s)
        cols.append((label, note, cells))

    header_h = 122
    rows = ["native", 96, 64, 48]
    body_h = sum(row_h[r] for r in rows)
    total_w = row_label_w + col_w * len(cols)
    total_h = header_h + body_h + 16
    sheet = Image.new("RGB", (total_w, total_h), BG)
    d = ImageDraw.Draw(sheet)
    d.text((20, 14), "Age Evolution - Phase 02 art direction comparison", font=f_title, fill=INK)
    d.text((20, 46), "Same prehistoric melee warrior, same model (FLUX.2 Klein 4B fp8, 4 steps, cfg 1.0, no pixel-art LoRA);",
           font=f_small, fill=MUTED)
    d.text((20, 64), "only the style prompt differs. Rows are the character height in game pixels.",
           font=f_small, fill=MUTED)

    for c, (label, note, cells) in enumerate(cols):
        x = row_label_w + c * col_w
        d.text((x + 6, 80), label, font=f_row, fill=INK)
        d.text((x + 6, 100), note, font=f_small, fill=MUTED)

    y = header_h
    for r in rows:
        d.text((12, y + 6), f"{r}px" if r != "native" else "native", font=f_row, fill=MUTED)
        baseline = y + row_h[r] - 8
        d.line([(row_label_w - 6, baseline + 2), (total_w - 8, baseline + 2)], fill=(206, 198, 188), width=1)
        for c, (label, note, cells) in enumerate(cols):
            im = cells[r]
            x = row_label_w + c * col_w + (col_w - im.width) // 2
            sheet.paste(im, (x, baseline - im.height), im)
        y += row_h[r]
    sheet.save(out_path)
    return out_path


def load_rig_frames(pattern):
    files = sorted(glob.glob(os.path.join(ROOT, pattern)))
    out = []
    for f in files:
        im = Image.open(f).convert("RGB")
        # capture layout: character at x=640, ground line at y=600
        out.append(im.crop((640 - 128, 600 - 262, 640 + 128, 600 + 12)))
    return out


def content_bbox_rgb(im, bg=BG, tol=12):
    """Bounding box of pixels that differ from the flat background."""
    a = np.asarray(im.convert("RGB"), np.int16)
    diff = np.abs(a - np.array(bg, np.int16)).sum(axis=2) > tol
    rows, cols = np.where(diff.any(axis=1))[0], np.where(diff.any(axis=0))[0]
    if rows.size == 0:
        return None
    return cols[0], rows[0], cols[-1] + 1, rows[-1] + 1


def normalise_frames(frames, target_h):
    """Crop every frame to its content and scale the whole set by one factor so
    the two approaches are compared at the same height (bbox incl. weapon)."""
    bboxes = [content_bbox_rgb(f) for f in frames]
    heights = [(b[3] - b[1]) for b in bboxes if b]
    if not heights:
        return frames
    scale = target_h / float(max(heights))
    out = []
    for f, b in zip(frames, bboxes):
        if b is None:
            out.append(f)
            continue
        crop = f.crop(b)
        out.append(crop.resize((max(1, round(crop.width * scale)), max(1, round(crop.height * scale))), Image.LANCZOS))
    return out


def animation_gif(out_path, fps=10, target_h=220):
    ai_dir = os.path.join(ROOT, "assets", "phase02", "ai_anim", "walk8")
    ai_files = sorted(glob.glob(os.path.join(ai_dir, "walk8_*.png")))
    ai_files = [f for f in ai_files if "sheet" not in os.path.basename(f) and "sizes" not in f]
    ai = []
    for f in ai_files:
        rgba = Image.open(f).convert("RGBA")
        flat = Image.new("RGB", rgba.size, BG)
        flat.paste(rgba, (0, 0), rgba)
        ai.append(flat)
    rig = load_rig_frames("reports/_rigcap_neutral/rig_walk_*.png")
    n = min(len(ai), len(rig))
    if n == 0:
        raise SystemExit("missing frames for the animation comparison")

    ai = normalise_frames(ai[:n], target_h)
    rig = normalise_frames(rig[:n], target_h)

    panel_w = max(max(f.width for f in ai), max(f.width for f in rig)) + 24
    pad = 12
    label_h = 30
    W = panel_w * 2 + pad * 3
    H = label_h + target_h + 70
    f_label = font(18)
    f_note = font(14)
    frames = []
    for i in range(n):
        canvas = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(canvas)
        ground_y = label_h + 12 + target_h
        d.line([(pad, ground_y), (pad + panel_w - 24, ground_y)], fill=(160, 150, 138), width=2)
        d.line([(pad * 2 + panel_w - 24, ground_y), (pad * 2 + panel_w * 2 - 48, ground_y)], fill=(160, 150, 138), width=2)
        d.text((pad + 4, 6), f"AI sprite frames - {i + 1}/{n}", font=f_label, fill=INK)
        d.text((pad * 2 + panel_w - 20, 6), f"Skeleton2D rig - {i + 1}/{n}", font=f_label, fill=INK)
        d.text((pad + 4, ground_y + 8), "8 generated frames, weapon baked in", font=f_note, fill=MUTED)
        d.text((pad * 2 + panel_w - 20, ground_y + 8), "8 keys, one rig, weapon parented to the hand", font=f_note, fill=MUTED)
        a = ai[i]
        canvas.paste(a, (pad + (panel_w - 24 - a.width) // 2, ground_y - a.height))
        r = rig[i]
        canvas.paste(r, (pad * 2 + panel_w - 20 + (panel_w - 24 - r.width) // 2, ground_y - r.height))
        frames.append(canvas)

    frames[0].save(out_path, save_all=True, append_images=frames[1:],
                   duration=int(1000 / fps), loop=0, optimize=True)
    return out_path


def export_rig_sequences():
    """Copy the Godot-captured rig frames into committed, cropped assets so the
    HTML preview and the docs work from a clean checkout."""
    import shutil
    jobs = []
    for team in ("blue", "orange"):
        for anim in ("walk", "idle", "attack"):
            jobs.append((f"reports/_rigcap_{team}_{anim}", f"assets/phase02/rig_anim/{team}/{anim}"))
    jobs.append(("reports/_rigcap_neutral", "assets/phase02/rig_anim/neutral/walk"))
    out = {}
    for src, dst in jobs:
        src_dir = os.path.join(ROOT, src)
        if not os.path.isdir(src_dir):
            continue
        dst_dir = os.path.join(ROOT, dst)
        os.makedirs(dst_dir, exist_ok=True)
        files = sorted(glob.glob(os.path.join(src_dir, "rig_*.png")))
        anim_name = os.path.basename(dst)
        n = 0
        for f in files:
            im = Image.open(f).convert("RGB")
            # the capture has a full-width ground line: cut to the character
            # panel and above the ground before looking for content
            im = im.crop((380, 300, 900, 599))
            box = content_bbox_rgb(im)
            if box is None:
                continue
            crop = im.crop((max(0, box[0] - 8), max(0, box[1] - 8),
                            min(im.width, box[2] + 8), min(im.height, box[3] + 8)))
            idx = int(os.path.splitext(os.path.basename(f))[0].rsplit("_", 1)[1])
            crop.save(os.path.join(dst_dir, f"{anim_name}_{idx:02d}.png"))
            n += 1
        out[dst] = n
    return out


STYLE_EXPORTS = {
    "style_A_heavyink.png": "assets/generated/phase02/turnaround_fix/warrior2_A_turnfix_s2/right.png",
    "style_B_chibisoft.png": "assets/generated/phase02/turnaround/warrior2_B_chibisoft_turn/right.png",
    "style_C_papercut.png": "assets/generated/phase02/turnaround/warrior2_C_papercut_turn/right.png",
    "phase01_reference.png": "assets/approved/stone_warrior.png",
}


def export_styles():
    """Committed copies of the four compared characters for the HTML preview
    and the docs (assets/generated and assets/approved are git-ignored)."""
    dst_dir = os.path.join(ROOT, "assets", "phase02", "styles")
    os.makedirs(dst_dir, exist_ok=True)
    made = []
    for name, src in STYLE_EXPORTS.items():
        full = os.path.join(ROOT, src)
        if not os.path.isfile(full):
            continue
        trim_alpha(full).save(os.path.join(dst_dir, name))
        made.append(name)
    return made


def main():
    os.makedirs(os.path.join(ROOT, "reports"), exist_ok=True)
    seq = export_rig_sequences()
    styles = export_styles()
    a = art_direction_sheet(os.path.join(ROOT, "reports", "art_direction_comparison.png"))
    b = animation_gif(os.path.join(ROOT, "reports", "animation_comparison.gif"))
    print(json.dumps({"art_direction": os.path.relpath(a, ROOT),
                      "animation": os.path.relpath(b, ROOT),
                      "rig_sequences": seq, "styles": styles}, indent=1))


if __name__ == "__main__":
    main()
