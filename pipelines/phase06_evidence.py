#!/usr/bin/env python3
"""Phase 06 evidence - the field as the game draws it, from the shipped numbers.

`reports/phase05_review.py` did this for the previous pass; this does it for the delivered
batch. Every sheet here is a pixel composite of the real assets at 1280x720, built from the
same numbers the scripts draw with (`balance.json` for the field, `visuals.json` for the
footprints), so a reviewer can judge the result without a renderer.

These are **composites, not renderer captures**. Every Godot run in this project is headless,
which never touches the renderer, so a sheet that looked good here is not evidence that the
window draws it. The sheets say so on themselves.

Usage:
  tools/venv/Scripts/python.exe pipelines/phase06_evidence.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "phase06"
STAGED = ROOT / "assets" / "phase06" / "battlefield"
## The previous pass, still staged: `game/assets/battlefield` already holds this
## batch, so comparing against it would compare the batch with itself.
PREVIOUS = ROOT / "assets" / "phase05" / "battlefield"

BALANCE = json.loads((ROOT / "game" / "data" / "balance.json").read_text(encoding="utf-8"))
VISUALS = json.loads((ROOT / "game" / "data" / "visuals.json").read_text(encoding="utf-8"))
FIELD = BALANCE["battlefield"]
W, H = int(FIELD["width"]), int(FIELD["height"])
GROUND_Y = int(FIELD["ground_y"])
UNIT_H = int(FIELD["unit_display_height"])

ERAS = ["stone", "classical", "medieval", "industrial", "futuristic"]
UNIT_FOR_ERA = {
    "stone": "prehistoric_melee", "classical": "classical_spearman",
    "medieval": "medieval_knight", "industrial": "industrial_rifle",
    "futuristic": "futuristic_scout",
}

## Copied from battlefield_background.gd: the plate is drawn a hair larger than the field so
## a parallax slide never opens an edge, and the midground layer is placed against that scale.
ART_SCALE = 1.03
ART_INSET = 0.015
GROUND_BAND_LIFT = 28.0
MID_CROP_TOP = 340.0


def composite(era: str, plates: Path) -> Image.Image:
    """One 1280x720 frame, back to front, the way the backdrop node draws it."""
    canvas = Image.new("RGB", (W, H), (0, 0, 0))
    step_x, step_y = int(W * ART_INSET), int(H * ART_INSET)

    plate = Image.open(plates / f"field_{era}.png").convert("RGB")
    canvas.paste(plate.resize((int(W * ART_SCALE), int(H * ART_SCALE)), Image.LANCZOS),
                 (-step_x, -step_y))

    mid_path = plates / f"mid_{era}.png"
    if mid_path.is_file():
        mid = Image.open(mid_path).convert("RGBA")
        scale_y = H / float(H) * ART_SCALE
        drawn = mid.resize((int(W * ART_SCALE), int(mid.height * scale_y)), Image.LANCZOS)
        canvas.paste(drawn, (-step_x, int(-step_y + MID_CROP_TOP * scale_y)), drawn)

    tile = Image.open(plates / f"ground_{era}.png").convert("RGB")
    canvas.paste(tile.resize((W + 40, H - int(GROUND_Y - GROUND_BAND_LIFT)), Image.LANCZOS),
                 (-20, int(GROUND_Y - GROUND_BAND_LIFT)))

    draw = ImageDraw.Draw(canvas)
    # The line the units stand on, as the game inks it over any plate.
    draw.line([(0, GROUND_Y), (W, GROUND_Y)], fill=(18, 16, 14), width=3)

    for kind, xs in (("base", (int(FIELD["player_base_x"]), int(FIELD["enemy_base_x"]))),):
        sprite_path = ROOT / "game" / "assets" / "structures" / f"{kind}_{era}.png"
        if sprite_path.is_file():
            sprite = Image.open(sprite_path).convert("RGBA")
            for side, x in enumerate(xs):
                art = sprite if side == 0 else sprite.transpose(Image.FLIP_LEFT_RIGHT)
                canvas.paste(art, (x - art.width // 2, GROUND_Y - art.height), art)

    for side, x in (("blue", int(FIELD["player_spawn_x"])), ("orange", int(FIELD["enemy_spawn_x"]))):
        frame = ROOT / "game" / "assets" / "units" / UNIT_FOR_ERA[era] / "idle" / side / "idle_00.png"
        if not frame.is_file():
            continue
        unit = Image.open(frame).convert("RGBA")
        scale = UNIT_H / float(unit.height)
        unit = unit.resize((max(1, int(unit.width * scale)), UNIT_H), Image.LANCZOS)
        if side == "orange":
            unit = unit.transpose(Image.FLIP_LEFT_RIGHT)
        canvas.paste(unit, (x - unit.width // 2, GROUND_Y - UNIT_H), unit)
    return canvas


def label(image: Image.Image, text: str) -> Image.Image:
    """Say on the sheet what it is: a composite, not a capture."""
    pad = 26
    sheet = Image.new("RGB", (image.width, image.height + pad), (12, 12, 14))
    sheet.paste(image, (0, pad))
    ImageDraw.Draw(sheet).text((6, 6), text, fill=(240, 236, 220))
    return sheet


def contact(images: list[Image.Image], note: str, scale: float = 0.5) -> Image.Image:
    w, h = int(W * scale), int(H * scale)
    sheet = Image.new("RGB", (w, (h + 8) * len(images) + 22), (10, 10, 12))
    ImageDraw.Draw(sheet).text((6, 4), note, fill=(240, 236, 220))
    for i, image in enumerate(images):
        sheet.paste(image.resize((w, h), Image.LANCZOS), (0, 22 + i * (h + 8)))
    return sheet


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    if not STAGED.is_dir():
        print(f"nothing staged at {STAGED.relative_to(ROOT)}", file=sys.stderr)
        return 1

    note = "composite of the shipped assets at 1280x720 - not a renderer capture"
    frames = []
    for era in ERAS:
        image = composite(era, STAGED)
        image.save(OUT / f"battle_{era}.png")
        frames.append(image)
        print(f"battle_{era}.png")
    contact(frames, note).save(OUT / "battle_all_eras.png")

    # Before and after, from the same compositing code: what the field looked like with the
    # previous pass's plates, and what it looks like now.
    if PREVIOUS.is_dir():
        pairs = []
        for era in ERAS:
            pairs.append(composite(era, PREVIOUS))
            pairs.append(composite(era, STAGED))
        contact(pairs, "pairs: previous pass, then this batch - "
                       "composite of the shipped assets, not a renderer capture", 0.4) \
            .save(OUT / "before_after.png")
        print("before_after.png")

    # The delivered plates side by side, at half scale, so the set can be judged as a set.
    plates = [Image.open(STAGED / f"field_{era}.png").convert("RGB") for era in ERAS]
    contact(plates, "the five delivered plates, in era order - composite, not a capture") \
        .save(OUT / "plates.png")

    # The midground layers on their own, over a checkerboard, so transparency is visible.
    mids = []
    for era in ERAS:
        checker = Image.new("RGB", (W, H))
        draw = ImageDraw.Draw(checker)
        for y in range(0, H, 48):
            for x in range(0, W, 48):
                if (x // 48 + y // 48) % 2:
                    draw.rectangle([x, y, x + 47, y + 47], fill=(96, 96, 96))
                else:
                    draw.rectangle([x, y, x + 47, y + 47], fill=(64, 64, 64))
        mid = Image.open(STAGED / f"mid_{era}.png").convert("RGBA")
        checker.paste(mid, (0, int(MID_CROP_TOP)), mid)
        mids.append(checker)
    contact(mids, "the five midground layers over a checkerboard, at the row they are drawn "
                  "from - composite, not a capture").save(OUT / "midgrounds.png")
    print(f"\nwrote {len(list(OUT.glob('*.png')))} sheets to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
