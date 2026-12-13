"""Draw the pixel-art 9-slice interface chrome, one plate per era (BETA_DECISIONS, T-005).

The battle HUD used to be styled with `StyleBoxFlat`: smooth flat rectangles with a corner
radius, which is the one thing a pixel-art interface must not be. This module draws the
replacement: small, hand-placed pixel plates that the interface stretches as a 9-slice, so an
era's plate is a drawing rather than four colours.

What is drawn, per era:

    panel_<era>_9slice.png        the plate the HUD panels, the pause sheet and the end panel
    well_<era>_9slice.png         the inset a health bar and a value sit in
    slot_<era>_9slice.png         the frame around a unit's face on a recruitment card
    band_<era>_9slice.png         the one-line era announcement across the top edge
    btn_{normal,hover,pressed,disabled}_<era>_9slice.png
                                  the four states of every button in the interface

and twice, for all eras:

    bar_fill_9slice.png           a white bar fill, tinted per team at draw time
    focus_ring_9slice.png         an outline with a hollow centre, for keyboard focus

Every picture is integer rectangles on an integer grid: no ellipse, no gradient, no
resampling. The plate styles differ in shape and not only in hue - a blocked sandstone wall, an
iron frame with a gold hairline, a slate panel cut by a cyan spine - because three tints of one
box is not three eras (BETA_DECISIONS, "Pixel HUD & Cards").

Staging, not direct writes: the plates are written to `assets/phase10/ui/chrome/` and enter
`game/assets/` through `scripts/sync_game_assets.py` like every other picture (AGENTS.md).

    tools/venv/Scripts/python.exe pipelines/phase10_hud_pixel.py
    tools/venv/Scripts/python.exe pipelines/phase10_hud_pixel.py --check

`expected_assets()` returns the bytes this file would write, so `tests/asset_integrity.py` can
prove the packaged chrome is the generator's own output instead of trusting a stored hash.
"""

from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "assets" / "phase10"
CHROME = "ui/chrome"

## The three eras, in the order `game/data/ages.json` climbs them.
ERAS = ("mythic_dawn", "arcane_empire", "orbital")

## A plate is 56 px square with a 16 px frame: the frame is what the 9-slice repeats, and the
## band the drawing puts it in is 6 px of stone, iron or slate - thick enough to read as drawn at
## the scale the interface is displayed at. A well, a face frame and the era band are smaller
## because they carry a smaller frame.
PANEL_PX = 56
PANEL_MARGIN = 16
WELL_PX = 24
WELL_MARGIN = 8
SLOT_PX = 20
SLOT_MARGIN = 6
BAND_PX = 20
BAND_MARGIN = 6
BUTTON_PX = 32
BUTTON_MARGIN = 8
FILL_PX = 12
FILL_MARGIN = 4
RING_PX = 16
RING_MARGIN = 6

INK = (14, 12, 10, 255)
CLEAR = (0, 0, 0, 0)

## One table per era, and the only place these numbers live: the interface reads the plates
## from the packaged PNGs and keeps no second copy of their colours (BETA_DECISIONS,
## "Canonical Data"). `accent` is repeated in `game/scripts/ui_theme.gd` for text, which
## cannot be drawn out of a picture.
PLATES = {
    "mythic_dawn": {
        "plate": (58, 46, 34, 255),
        "plate_hi": (72, 58, 42, 255),
        "plate_lo": (40, 32, 24, 255),
        "frame": (120, 96, 62, 255),
        "frame_hi": (162, 132, 86, 255),
        "frame_lo": (84, 64, 40, 255),
        "mortar": (30, 24, 18, 255),
        "accent": (196, 140, 74, 255),
        "accent_dim": (112, 80, 44, 255),
    },
    "arcane_empire": {
        "plate": (26, 28, 40, 255),
        "plate_hi": (34, 36, 52, 255),
        "plate_lo": (18, 20, 30, 255),
        "frame": (74, 82, 104, 255),
        "frame_hi": (108, 118, 144, 255),
        "frame_lo": (48, 54, 72, 255),
        "mortar": (12, 13, 20, 255),
        "accent": (222, 184, 78, 255),
        "accent_dim": (128, 104, 44, 255),
    },
    "orbital": {
        "plate": (16, 24, 30, 255),
        "plate_hi": (22, 34, 42, 255),
        "plate_lo": (10, 16, 21, 255),
        "frame": (52, 66, 78, 255),
        "frame_hi": (78, 98, 112, 255),
        "frame_lo": (34, 44, 52, 255),
        "mortar": (6, 10, 13, 255),
        "accent": (72, 216, 234, 255),
        "accent_dim": (30, 96, 104, 255),
    },
}

WHITE = (236, 239, 245, 255)
WHITE_HI = (255, 255, 255, 255)
WHITE_LO = (176, 184, 198, 255)
RING = (250, 250, 255, 200)


def _canvas(size: int, fill=CLEAR) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGBA", (size, size), fill)
    return image, ImageDraw.Draw(image)


def _rect(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], colour) -> None:
    """One integer rectangle. Inclusive corners, because that is how a pixel grid reads."""
    left, top, right, bottom = box
    draw.rectangle((left, top, right, bottom), fill=colour)


def _ring(draw: ImageDraw.ImageDraw, size: int, inset: int, colour, thickness: int = 1) -> None:
    """A frame `thickness` px thick, `inset` px in from the edge of a `size` px canvas."""
    for step in range(thickness):
        edge = inset + step
        _rect(draw, (edge, edge, size - 1 - edge, edge), colour)
        _rect(draw, (edge, size - 1 - edge, size - 1 - edge, size - 1 - edge), colour)
        _rect(draw, (edge, edge, edge, size - 1 - edge), colour)
        _rect(draw, (size - 1 - edge, edge, size - 1 - edge, size - 1 - edge), colour)


def _blocked_wall(draw: ImageDraw.ImageDraw, size: int) -> None:
    """Coursed stone: a six-pixel wall of blocks around a dark face.

    The mortar lines are what make the frame read as built rather than as a border, and they
    are 8 px apart so they survive a 9-slice repeat without a seam landing mid-block.
    """
    p = PLATES["mythic_dawn"]
    _ring(draw, size, 0, INK)
    _ring(draw, size, 1, p["frame"], thickness=5)
    # Light comes from the top left: the outer row is the highlight, the inner one the shade.
    _rect(draw, (1, 1, size - 2, 1), p["frame_hi"])
    _rect(draw, (1, 1, 1, size - 2), p["frame_hi"])
    _rect(draw, (2, 2, size - 3, 2), p["frame_hi"])
    _rect(draw, (2, 2, 2, size - 3), p["frame_hi"])
    _rect(draw, (1, size - 2, size - 2, size - 2), p["frame_lo"])
    _rect(draw, (size - 2, 1, size - 2, size - 2), p["frame_lo"])
    _rect(draw, (2, size - 3, size - 3, size - 3), p["frame_lo"])
    _rect(draw, (size - 3, 2, size - 3, size - 3), p["frame_lo"])
    # Mortar: vertical joints on the horizontal courses, horizontal joints on the two jambs.
    for x in range(1 + 8, size - 1, 8):
        _rect(draw, (x, 1, x, 5), p["mortar"])
        _rect(draw, (x, size - 6, x, size - 2), p["mortar"])
    for y in range(1 + 8, size - 1, 8):
        _rect(draw, (1, y, 5, y), p["mortar"])
        _rect(draw, (size - 6, y, size - 2, y), p["mortar"])
    # The shadow the wall casts on the face it surrounds.
    _ring(draw, size, 6, p["mortar"])


def _iron_and_gold(draw: ImageDraw.ImageDraw, size: int) -> None:
    """An iron frame with a gold hairline inside it: a band of metal, one bright line."""
    p = PLATES["arcane_empire"]
    _ring(draw, size, 0, INK)
    _ring(draw, size, 1, p["frame"], thickness=4)
    _rect(draw, (1, 1, size - 2, 1), p["frame_hi"])
    _rect(draw, (1, 1, 1, size - 2), p["frame_hi"])
    _rect(draw, (2, 2, size - 3, 2), p["frame_hi"])
    _rect(draw, (1, size - 2, size - 2, size - 2), p["frame_lo"])
    _rect(draw, (size - 2, 1, size - 2, size - 2), p["frame_lo"])
    # Rivets, one every 8 px, so the metal reads as joined plates and not as a tint.
    for x in range(4, size - 4, 8):
        _rect(draw, (x, 2, x, 3), p["mortar"])
        _rect(draw, (x, size - 4, x, size - 3), p["mortar"])
    _ring(draw, size, 5, p["accent"], thickness=1)
    _ring(draw, size, 6, p["mortar"], thickness=1)


def _slate_and_cyan(draw: ImageDraw.ImageDraw, size: int) -> None:
    """A flat slate panel cut by a cyan spine down the leading edge, and a cyan hairline."""
    p = PLATES["orbital"]
    _ring(draw, size, 0, INK)
    _ring(draw, size, 1, p["frame"], thickness=2)
    _rect(draw, (size - 4, 1, size - 2, size - 2), p["frame_lo"])
    # The spine: the era's own silhouette, five pixels wide, brighter at its outer edge.
    _rect(draw, (3, 1, 7, size - 2), p["accent_dim"])
    _rect(draw, (3, 1, 3, size - 2), p["accent"])
    _rect(draw, (8, 3, size - 5, 3), p["accent_dim"])
    _rect(draw, (8, size - 4, size - 5, size - 4), p["accent_dim"])
    _ring(draw, size, 8, p["mortar"])


def panel(era: str) -> Image.Image:
    """The plate the interface is built from, in one era's style."""
    image, draw = _canvas(PANEL_PX, PLATES[era]["plate"])
    if era == "mythic_dawn":
        _blocked_wall(draw, PANEL_PX)
    elif era == "arcane_empire":
        _iron_and_gold(draw, PANEL_PX)
    else:
        _slate_and_cyan(draw, PANEL_PX)
    # The inner face sits a pixel darker than the plate, so the frame has depth without a
    # gradient: the four pixels just inside the frame are the shadow it casts.
    return image


def well(era: str) -> Image.Image:
    """The inset a bar or a value sits in: darker than the plate, with a lit bottom edge."""
    p = PLATES[era]
    image, draw = _canvas(WELL_PX, p["plate_lo"])
    _ring(draw, WELL_PX, 0, p["mortar"], thickness=2)
    _rect(draw, (1, 1, WELL_PX - 2, 1), (0, 0, 0, 90))
    _rect(draw, (1, 1, 1, WELL_PX - 2), (0, 0, 0, 90))
    _rect(draw, (1, WELL_PX - 2, WELL_PX - 2, WELL_PX - 2), p["frame_lo"])
    return image


def slot(era: str) -> Image.Image:
    """The frame around a unit's face: the era's accent, two pixels thick."""
    p = PLATES[era]
    image, draw = _canvas(SLOT_PX, p["plate_lo"])
    _ring(draw, SLOT_PX, 0, INK)
    _ring(draw, SLOT_PX, 1, p["accent_dim"], thickness=1)
    _rect(draw, (2, 2, 2, SLOT_PX - 3), p["frame_lo"])
    return image


def band(era: str) -> Image.Image:
    """The one-line era announcement: a wash of the era's accent with a lit bottom edge."""
    p = PLATES[era]
    accent = p["accent"]
    image, draw = _canvas(BAND_PX, (accent[0], accent[1], accent[2], 56))
    _rect(draw, (0, 0, BAND_PX - 1, 0), (accent[0], accent[1], accent[2], 96))
    _rect(draw, (0, BAND_PX - 1, BAND_PX - 1, BAND_PX - 1), accent)
    return image


def _button(size: int, fill, frame, top_hi, state: str) -> Image.Image:
    """One button state: a filled plate, a two-pixel frame and a one-pixel lit top edge."""
    image, draw = _canvas(size, fill)
    _ring(draw, size, 0, INK)
    _ring(draw, size, 1, frame, thickness=3)
    if state == "pressed":
        # Pressed is inset: the light leaves the top edge and lands on the bottom one.
        _rect(draw, (1, size - 2, size - 2, size - 2), top_hi)
    else:
        _rect(draw, (1, 1, size - 2, 1), top_hi)
        _rect(draw, (1, 1, 1, size - 2), top_hi)
        _rect(draw, (2, 2, size - 3, 2), top_hi)
    return image


def _mix(a, b, share: float):
    """`share` of `b` blended into `a`, so a plate can sit between two table colours."""
    return tuple(int(round(a[i] * (1.0 - share) + b[i] * share)) for i in range(3)) + (255,)


def button(era: str, state: str) -> Image.Image:
    p = PLATES[era]
    if state == "normal":
        # A card plate is lifted off the panel it sits on: an available card has to read as a
        # thing you can press at a glance across nine of them.
        return _button(BUTTON_PX, _mix(p["plate_hi"], p["frame"], 0.35), p["frame"],
                       p["frame_hi"], state)
    if state == "hover":
        return _button(BUTTON_PX, p["plate_hi"], p["accent"], p["accent"], state)
    if state == "pressed":
        return _button(BUTTON_PX, p["plate_lo"], p["accent"], p["accent"], state)
    # Disabled: the era's own plate drained to its shadow, so a card the player cannot afford
    # still belongs to the age on screen. The accent is gone - a plate that cannot be pressed
    # must not wear the colour of the ones that can - and the label says why it is refused.
    dark = p["plate_lo"]
    muted = (p["frame"][0] // 2 + dark[0] // 2, p["frame"][1] // 2 + dark[1] // 2,
             p["frame"][2] // 2 + dark[2] // 2, 255)
    return _button(BUTTON_PX, dark, muted, p["mortar"], state)


def bar_fill() -> Image.Image:
    """A white bar fill with a lit top edge. The caller tints it - blue for you, orange for
    the enemy - so the team colour stays a rule and not a second texture."""
    image, draw = _canvas(FILL_PX, WHITE)
    _rect(draw, (0, 0, FILL_PX - 1, 0), WHITE_HI)
    _rect(draw, (0, FILL_PX - 1, FILL_PX - 1, FILL_PX - 1), WHITE_LO)
    return image


def focus_ring() -> Image.Image:
    """A hollow frame: transparent in the middle, so focus is an outline and not a plate."""
    image, draw = _canvas(RING_PX, CLEAR)
    _ring(draw, RING_PX, 1, RING, thickness=2)
    return image


def _png(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def _same_png_pixels(path: Path, payload: bytes) -> bool:
    if not path.is_file():
        return False
    try:
        with Image.open(path) as actual, Image.open(io.BytesIO(payload)) as expected:
            return (actual.size == expected.size
                    and actual.convert("RGBA").tobytes() == expected.convert("RGBA").tobytes())
    except (OSError, ValueError):
        return False


def expected_assets() -> dict[str, bytes]:
    """Every file this module writes, as `{relative path: bytes}`.

    Derived, never stored: the checker recomputes these bytes, so a hand-edited or borrowed
    plate is red even though the file exists.
    """
    assets: dict[str, bytes] = {}
    for era in ERAS:
        assets[f"{CHROME}/panel_{era}_9slice.png"] = _png(panel(era))
        assets[f"{CHROME}/well_{era}_9slice.png"] = _png(well(era))
        assets[f"{CHROME}/slot_{era}_9slice.png"] = _png(slot(era))
        assets[f"{CHROME}/band_{era}_9slice.png"] = _png(band(era))
        for state in ("normal", "hover", "pressed", "disabled"):
            assets[f"{CHROME}/btn_{state}_{era}_9slice.png"] = _png(button(era, state))
    assets[f"{CHROME}/bar_fill_9slice.png"] = _png(bar_fill())
    assets[f"{CHROME}/focus_ring_9slice.png"] = _png(focus_ring())
    return assets


def manifest() -> dict:
    margins = {
        "panel": PANEL_MARGIN,
        "well": WELL_MARGIN,
        "slot": SLOT_MARGIN,
        "band": BAND_MARGIN,
        "btn": BUTTON_MARGIN,
        "bar_fill": FILL_MARGIN,
        "focus_ring": RING_MARGIN,
    }
    return {
        "_about": (
            "Generated by pipelines/phase10_hud_pixel.py. Do not edit by hand: these are the "
            "pixel-art 9-slice interface plates, one set per era. `margins` is the 9-slice "
            "texture margin in pixels for each plate family. Every entry is PROVISIONAL until "
            "a person accepts it."
        ),
        "provenance": {
            "origin": "local_generation",
            "generator": "pipelines/phase10_hud_pixel.py",
            "note": "Integer rectangles drawn by Pillow; no source image, no download.",
        },
        "eras": list(ERAS),
        "margins": margins,
        "files": sorted(expected_assets()),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify only; write nothing")
    args = parser.parse_args(argv)

    assets = expected_assets()
    problems: list[str] = []
    for relative, payload in sorted(assets.items()):
        target = STAGE / relative
        if args.check:
            if not target.is_file():
                problems.append(f"missing: {target.relative_to(ROOT).as_posix()}")
            elif not _same_png_pixels(target, payload):
                problems.append(f"stale: {target.relative_to(ROOT).as_posix()}")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.is_file() or not _same_png_pixels(target, payload):
            target.write_bytes(payload)
            print(f"wrote {target.relative_to(ROOT).as_posix()}")

    manifest_path = STAGE / "phase10_manifest.json"
    text = json.dumps(manifest(), indent=1, sort_keys=True) + "\n"
    if args.check:
        if not manifest_path.is_file():
            problems.append(f"missing: {manifest_path.relative_to(ROOT).as_posix()}")
        elif manifest_path.read_text(encoding="utf-8") != text:
            problems.append(f"stale: {manifest_path.relative_to(ROOT).as_posix()}")
    else:
        manifest_path.write_text(text, encoding="utf-8")
        print(f"wrote {manifest_path.relative_to(ROOT).as_posix()}")

    if problems:
        for problem in problems:
            print(problem, file=sys.stderr)
        return 1
    if args.check:
        print(f"the interface chrome is up to date: {len(assets)} plate(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
