#!/usr/bin/env python3
"""Phase 04 prop candidates - collect generated props into a committed tree.

Sprite Forge already cuts out, defringes, crops and centres a `sprite` profile
result, and a `tile` profile result is a full square. What is missing is the same
treatment the units get: one deterministic copy into a committed directory, a
scale strip at the sizes the game will draw them, and a manifest of what came from
which seed.

Usage:
  tools/venv/Scripts/python.exe pipelines/phase04_props.py
"""
import glob
import json
import os
import shutil
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = os.path.join(ROOT, "assets", "generated", "phase04", "props")
OUT = os.path.join(ROOT, "assets", "phase04")
MANIFEST = os.path.join(ROOT, "reports", "_p04_props.json")


def kind_of(name):
    if name.startswith("bld_"):
        return "building"
    if name.startswith("turret_"):
        return "turret"
    if name.startswith("tile_"):
        return "tile"
    return "prop"


def height_for(kind):
    """The size the game will draw it at, in pixels."""
    return {"building": 128, "turret": 96, "prop": 72, "tile": 192}[kind]


def scale_to(img, target_h):
    s = target_h / float(img.height)
    return img.resize((max(1, int(round(img.width * s))), target_h), Image.LANCZOS)


def main():
    if not os.path.isdir(GEN):
        print("no generated props yet")
        return 1
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for png in sorted(glob.glob(os.path.join(GEN, "*.png"))):
        name = os.path.splitext(os.path.basename(png))[0]
        if name.startswith("_") or name.endswith("_tiled_preview"):
            continue  # opened previews are for seam checking, not game assets
        kind = kind_of(name)
        img = Image.open(png).convert("RGBA")
        a = np.asarray(img, np.uint8)
        mask = a[..., 3] > 127
        if not mask.any():
            print(f"{name}: empty, skipped")
            continue
        ys, xs = np.nonzero(mask)
        cropped = img.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
        target = height_for(kind)
        small = cropped if cropped.height <= target else scale_to(cropped, target)
        dst = os.path.join(OUT, kind, name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        cropped.save(os.path.join(dst + "_source.png"))
        small.save(os.path.join(dst + f"_{target}px.png"))
        rows.append({"name": name, "kind": kind,
                     "source_px": [cropped.width, cropped.height],
                     "game_px": [small.width, small.height],
                     "target_height": target,
                     "files": [os.path.relpath(os.path.join(dst + "_source.png"), ROOT),
                               os.path.relpath(os.path.join(dst + f"_{target}px.png"), ROOT)]})
        print(f"{name:28s} {kind:9s} {cropped.width}x{cropped.height} -> {small.width}x{small.height}")
    json.dump({"note": "candidates only; nothing here is approved or loaded by the game",
               "count": len(rows), "props": rows},
              open(MANIFEST, "w", encoding="utf-8"), indent=1)
    print(f"{len(rows)} props -> {os.path.relpath(OUT, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
