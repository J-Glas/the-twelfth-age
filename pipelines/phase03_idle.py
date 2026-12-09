#!/usr/bin/env python3
"""Phase 03 idle - deterministic, built from one frame instead of four.

Measured problem: four separately generated idle frames do not hold still. The
club changes angle by up to 90 degrees and occasionally doubles, because every
frame is a fresh edit of the base image and the model re-poses the whole arm no
matter what the instruction says. Silhouette overlap between idle frames measured
0.55-0.97 depending on the unit, i.e. an idle that visibly flickers.

An idle does not need new drawings: it needs the same drawing with a breath. So
this stage takes the single best idle frame, runs it through the same deterministic
refinement as every other cycle, and synthesises four frames by scaling that one
drawing about the ground anchor by at most 1 %. Nothing moves that was not in the
picture, so weapon persistence and identity are exact, not approximate.

Usage:
  tools/venv/Scripts/python.exe pipelines/phase03_idle.py [--units a b] [--frames 4]
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipelines"))
import ae_metrics as M  # noqa: E402

PY = os.path.join(ROOT, "tools", "venv", "Scripts", "python.exe")
REFINE = os.path.join(ROOT, "pipelines", "phase021_refine.py")
SELECTED = os.path.join(ROOT, "assets", "generated", "phase03", "selected")
BASE = os.path.join(ROOT, "assets", "phase03")
GROUND_MARGIN = 6
FPS = 6


def pick_frame(unit):
    """The frame closest to the cycle median: the most representative drawing."""
    files = sorted(glob.glob(os.path.join(SELECTED, unit, "idle", "*_right_*.png")))
    if not files:
        return None
    rows = []
    for f in files:
        a = M.load_rgba(f)
        m = M.mask_of(a)
        if not m.any():
            continue
        fm = M.frame_metrics(a)
        val = a[..., :3].max(axis=2)
        rows.append({"file": f, "height": fm["height"], "area": int(m.sum()),
                     "aspect": fm["width"] / float(fm["height"]),
                     "ink": float(((val < 80) & m).sum() / m.sum())})
    if not rows:
        return None
    med = {k: float(np.median([r[k] for r in rows])) for k in ("height", "area", "aspect", "ink")}
    for r in rows:
        r["score"] = (-abs(r["height"] - med["height"]) / med["height"]
                      - abs(r["area"] - med["area"]) / med["area"]
                      - abs(r["aspect"] - med["aspect"]) / med["aspect"])
    rows.sort(key=lambda r: -r["score"])
    return rows[0], med


def lock_to_palette(scaled, base):
    """Map a resampled frame back onto the source frame's own colours.

    Lanczos interpolation between two palette colours invents new ones (measured:
    an idle frame went from 48 to 1627 colours), which breaks the palette lock the
    refiner established and shows up as colour flicker in the cycle.
    """
    pal = Image.fromarray(base, "RGBA").convert("RGB").quantize(colors=48, method=Image.MEDIANCUT)
    rgb = Image.fromarray(scaled[..., :3], "RGB").quantize(palette=pal, dither=Image.NONE).convert("RGB")
    out = np.dstack([np.asarray(rgb, np.uint8), scaled[..., 3]])
    return out


def breathe(frame, n=4):
    """Four frames of one drawing: 0.0 / 0.4 / 0.7 / 0.4 % vertical scale about the ground."""
    img = Image.fromarray(frame, "RGBA")
    a = np.asarray(img, np.uint8)
    m = M.mask_of(a)
    ys = np.nonzero(m)[0]
    ground = int(ys.max())
    scales = [1.0, 1.004, 1.007, 1.004][:n]
    out = []
    for s in scales:
        h = int(round(img.height * s))
        im = img.resize((img.width, h), Image.LANCZOS)
        canvas = Image.new("RGBA", (img.width, img.height), (0, 0, 0, 0))
        # the ground row stays put: everything above it grows by at most 1.5 px
        canvas.paste(im, (0, int(round(ground - ground * s))), im)
        out.append(lock_to_palette(np.asarray(canvas, np.uint8), frame))
    return out


def sheet(frames):
    h, w = frames[0].shape[:2]
    out = Image.new("RGBA", (w * len(frames), h), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        out.paste(Image.fromarray(f, "RGBA"), (i * w, 0))
    return out


def gif_resampled(frames, path, fps, height, target):
    scale = target / float(height)
    ims = [Image.fromarray(f, "RGBA").resize((max(1, int(round(f.shape[1] * scale))),
                                              max(1, int(round(f.shape[0] * scale)))), Image.LANCZOS)
           for f in frames]
    ims[0].save(path, save_all=True, append_images=ims[1:], duration=int(1000 / fps), loop=0,
                disposal=2, format="GIF")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--units", nargs="*", default=None)
    ap.add_argument("--frames", type=int, default=4)
    a = ap.parse_args()

    units = a.units or sorted(d for d in os.listdir(SELECTED) if os.path.isdir(os.path.join(SELECTED, d)))
    report = []
    for unit in units:
        picked = pick_frame(unit)
        if not picked:
            print(f"{unit}: no idle candidates, skipped")
            continue
        best, med = picked
        tmp = tempfile.mkdtemp(prefix=f"p03idle_{unit}_")
        dst = os.path.join(tmp, "idle_00.png")
        shutil.copy(best["file"], dst)
        # same deterministic refinement as every other cycle, on a one-frame set
        p = subprocess.run([PY, REFINE, tmp, "--name", "idle", "--cell", "256", "--height", "192",
                            "--fps", str(FPS), "--out", os.path.join(BASE, unit, "idle_seed")],
                           cwd=ROOT, capture_output=True, text=True)
        shutil.rmtree(tmp, ignore_errors=True)
        seeded = os.path.join(BASE, unit, "idle_seed", "idle", "idle_00.png")
        if p.returncode != 0 or not os.path.isfile(seeded):
            print(f"{unit}: refinement failed {p.stderr[-300:]}")
            continue
        base = M.load_rgba(seeded)
        frames = breathe(base, a.frames)
        outdir = os.path.join(BASE, unit, "idle")
        os.makedirs(outdir, exist_ok=True)
        for f in glob.glob(os.path.join(outdir, "idle_*")):
            if os.path.basename(f).startswith(("idle_0", "idle_1")) and f.endswith(".png"):
                os.remove(f)
        for i, f in enumerate(frames):
            Image.fromarray(f, "RGBA").save(os.path.join(outdir, f"idle_{i:02d}.png"))
        sh = sheet(frames)
        sh.save(os.path.join(outdir, "idle_sheet.png"))
        cell = 256
        atlas = {"meta": {"image": "idle_sheet.png", "size": {"w": sh.width, "h": sh.height},
                          "app": "age-evolution-phase03-idle", "ground_line": cell - GROUND_MARGIN},
                 "frames": {f"frame_{i}": {"frame": {"x": i * cell, "y": 0, "w": cell, "h": cell},
                                           "pivot": {"x": cell // 2, "y": cell - GROUND_MARGIN}}
                            for i in range(len(frames))},
                 "animations": {"loop": {"frames": [f"frame_{i}" for i in range(len(frames))],
                                        "fps": FPS, "loop": True}}}
        json.dump(atlas, open(os.path.join(outdir, "idle_atlas.json"), "w", encoding="utf-8"), indent=1)
        height = float(M.frame_metrics(base)["height"])
        gif_resampled(frames, os.path.join(outdir, "idle_ingame_64px.gif"), FPS, height, 64)
        gif_resampled(frames, os.path.join(outdir, "idle_4x_256px.gif"), FPS, height, 256)
        shutil.rmtree(os.path.join(BASE, unit, "idle_seed"), ignore_errors=True)
        report.append({"unit": unit, "source": os.path.relpath(best["file"], ROOT),
                       "source_score": round(best["score"], 4), "cycle_medians": med,
                       "frames": len(frames), "method": "single frame + deterministic breath scale",
                       "scales": [1.0, 1.004, 1.007, 1.004][:a.frames],
                       "out": os.path.relpath(outdir, ROOT)})
        print(f"{unit:20s} idle <- {os.path.basename(best['file'])} score {best['score']:.3f}")
    json.dump({"method": "one accepted idle drawing plus a <= 0.7 % vertical scale about the ground anchor",
               "why": "generated idle frames flicker; see reports/PHASE_03_REPORT.md",
               "units": report},
              open(os.path.join(ROOT, "reports", "_p03_idle.json"), "w", encoding="utf-8"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
