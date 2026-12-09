#!/usr/bin/env python3
"""Phase 05 midground props and interface portraits - staging.

Props stand on the ground line behind the lane and give the field a third depth; portraits and
icons give the recruitment bar a face and the resource line a mark. All of them come from the
same local generation batch as everything else in this pass and are staged into
`assets/phase05/`, which `scripts/sync_game_assets.py` then copies into the project.

Sizes are the sizes the game draws at, so the sprite in the pack is final for its size:

  prop     130 px tall for a tree-sized piece, 84 px for a ground piece
  portrait 64 px square, fitted inside it
  icon     22 px tall

Usage:
  tools/venv/Scripts/python.exe pipelines/phase05_props_prepare.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "assets" / "generated" / "phase05"
OUT = ROOT / "assets" / "phase05"
ERAS = ["stone", "classical", "medieval", "industrial", "futuristic"]
TALL = ("pine", "cypress", "oak", "telegraph", "pylon")


def trim(img: Image.Image) -> Image.Image:
    alpha = np.asarray(img)[..., 3]
    mask = alpha > 16
    if not mask.any():
        raise ValueError("empty cutout")
    ys, xs = np.nonzero(mask)
    return img.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))


def fit(img: Image.Image, height: int, width: int | None = None) -> Image.Image:
    scale = height / float(img.height)
    if width is not None:
        scale = min(scale, width / float(img.width))
    return img.resize((max(1, int(round(img.width * scale))),
                       max(1, int(round(img.height * scale)))), Image.LANCZOS)


def main() -> int:
    rows = {"props": {}, "portraits": {}, "icons": {}}
    (OUT / "props").mkdir(parents=True, exist_ok=True)
    (OUT / "ui" / "portraits").mkdir(parents=True, exist_ok=True)
    (OUT / "ui" / "icons").mkdir(parents=True, exist_ok=True)

    for source in sorted((GEN / "props").glob("prop_*.png")):
        if source.name.startswith("_"):
            continue
        name = source.stem
        tall = any(word in name for word in TALL)
        target_h = 130 if tall else 84
        sprite = fit(trim(Image.open(source).convert("RGBA")), target_h)
        dest = OUT / "props" / f"{name}.png"
        sprite.save(dest, optimize=True)
        rows["props"][name] = {"file": str(dest.relative_to(ROOT)), "px": list(sprite.size),
                               "tall": tall}
        print(f"prop      {name:28s} -> {sprite.width}x{sprite.height}")

    for source in sorted((GEN / "portraits").glob("portrait_*.png")):
        unit_id = source.stem[len("portrait_"):]
        sprite = fit(trim(Image.open(source).convert("RGBA")), 64, 64)
        dest = OUT / "ui" / "portraits" / f"{unit_id}.png"
        sprite.save(dest, optimize=True)
        rows["portraits"][unit_id] = {"file": str(dest.relative_to(ROOT)),
                                      "px": list(sprite.size)}
        print(f"portrait  {unit_id:28s} -> {sprite.width}x{sprite.height}")

    for source in sorted((GEN / "portraits").glob("icon_*.png")):
        name = source.stem
        sprite = fit(trim(Image.open(source).convert("RGBA")), 22)
        dest = OUT / "ui" / "icons" / f"{name}.png"
        sprite.save(dest, optimize=True)
        rows["icons"][name] = {"file": str(dest.relative_to(ROOT)), "px": list(sprite.size)}
        print(f"icon      {name:28s} -> {sprite.width}x{sprite.height}")

    manifest = {
        "_about": "Midground props, unit portraits and resource icons staged for the game. "
                  "CANDIDATE only: the prototype uses them as PROVISIONAL art and nothing "
                  "here is claimed as human-accepted.",
        "counts": {key: len(value) for key, value in rows.items()},
        **rows,
    }
    (OUT / "props_manifest.json").write_text(json.dumps(manifest, indent=1) + "\n",
                                             encoding="utf-8")
    print(f"\nstaged: {manifest['counts']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
