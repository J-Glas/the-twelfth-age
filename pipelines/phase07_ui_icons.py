"""Draw the application icon and the UI glyph set (REQ-K05).

Nothing here is downloaded, sampled or borrowed: every mark is a handful of integer
polygons and rounded rectangles composed by Pillow from a fixed table, so the bytes are a
pure function of this file. That is what lets `tests/asset_integrity.py` prove "original"
instead of asserting it - the suite re-runs `expected_assets()` and compares hashes, so a
hand-edited or borrowed PNG is a red suite rather than a sentence in a report.

The set is derived from the game's own data, not from a hard-coded wish list: the three
unit roles come from `game/data/balance.json -> recruitment.role_glyphs`, so a fourth role
cannot silently ship without a glyph.

Staging, not direct writes: the glyphs are produced into `assets/phase07/ui/` and enter
`game/` through `scripts/sync_game_assets.py` like every other picture (AGENTS.md).

    tools/venv/Scripts/python.exe pipelines/phase07_ui_icons.py
    tools/venv/Scripts/python.exe pipelines/phase07_ui_icons.py --check

The icon is 256x256 because Windows wants at least that for the shell; the glyphs are
32x32, which the HUD scales down to its 22 px button rows without a resample artefact.
"""

from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "assets" / "phase07"
BALANCE = ROOT / "game" / "data" / "balance.json"

GLYPH_PX = 32
ICON_PX = 256
# The four economy/era marks are named by REQ-K05 itself; the rest come from the data.
FIXED_GLYPHS = ("supplies", "experience", "population", "era")

INK = (18, 16, 14, 255)
PARCHMENT = (232, 220, 192, 255)
AMBER = (214, 158, 72, 255)
BLOOD = (168, 62, 52, 255)
STEEL = (176, 186, 196, 255)


def _canvas(size: int, background) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGBA", (size, size), background)
    return image, ImageDraw.Draw(image)


def _plate(draw: ImageDraw.ImageDraw, size: int) -> None:
    """The ink plate every glyph sits on: a rounded square, one pixel in from the edge."""
    draw.rounded_rectangle((1, 1, size - 2, size - 2), radius=size // 5, fill=INK,
                           outline=PARCHMENT, width=1)


def _supplies(draw: ImageDraw.ImageDraw, s: int) -> None:
    # Three stacked bars: a stock, not a coin.
    for index, half in enumerate((9, 7, 5)):
        y = 20 - index * 6
        draw.rounded_rectangle((s // 2 - half, y - 3, s // 2 + half, y + 1), radius=2,
                               fill=AMBER)


def _experience(draw: ImageDraw.ImageDraw, s: int) -> None:
    # A four-point star: what the XP pip in the HUD already is.
    cx = cy = s // 2
    draw.polygon([(cx, cy - 10), (cx + 3, cy - 3), (cx + 10, cy), (cx + 3, cy + 3),
                  (cx, cy + 10), (cx - 3, cy + 3), (cx - 10, cy), (cx - 3, cy - 3)],
                 fill=PARCHMENT)


def _population(draw: ImageDraw.ImageDraw, s: int) -> None:
    # Two heads and shoulders: a crowd, not a single figure.
    for dx, scale in ((-5, 1.0), (5, 0.85)):
        cx = s // 2 + dx
        r = int(5 * scale)
        draw.ellipse((cx - r, 7 - r + 2, cx + r, 7 + r + 2), fill=PARCHMENT)
        draw.rounded_rectangle((cx - r - 1, 14, cx + r + 1, 24), radius=3, fill=PARCHMENT)


def _era(draw: ImageDraw.ImageDraw, s: int) -> None:
    # Three ascending blocks with a horizon: the era ladder the game is named for.
    for index, height in enumerate((6, 10, 14)):
        x = 6 + index * 7
        draw.rectangle((x, 24 - height, x + 5, 24), fill=AMBER if index == 2 else PARCHMENT)
    draw.line((4, 25, s - 5, 25), fill=PARCHMENT, width=1)


def _melee(draw: ImageDraw.ImageDraw, s: int) -> None:
    draw.line((7, 9, 25, 23), fill=STEEL, width=3)
    draw.line((25, 9, 7, 23), fill=STEEL, width=3)
    draw.ellipse((5, 20, 9, 24), fill=BLOOD)


def _ranged(draw: ImageDraw.ImageDraw, s: int) -> None:
    # A bow limb with the arrow already leaving it.
    draw.arc((6, 5, 24, 27), start=300, end=60, fill=STEEL, width=2)
    draw.line((10, 16, 26, 16), fill=PARCHMENT, width=2)
    draw.polygon([(26, 16), (21, 13), (21, 19)], fill=PARCHMENT)


def _siege(draw: ImageDraw.ImageDraw, s: int) -> None:
    # A stone ball with a falling arc: heavy, and it damages an area.
    draw.ellipse((11, 14, 24, 27), fill=STEEL, outline=INK)
    for step in range(3):
        x = 6 + step * 4
        y = 11 - step
        draw.ellipse((x, y, x + 2, y + 2), fill=AMBER)


MARKS = {
    "supplies": _supplies,
    "experience": _experience,
    "population": _population,
    "era": _era,
    "melee": _melee,
    "ranged": _ranged,
    "siege": _siege,
}


def _app_icon(size: int) -> Image.Image:
    """The packaged icon: the era ladder on ink, legible at 16 px and at 256 px."""
    image, draw = _canvas(size, INK)
    unit = size / 32.0
    draw.rounded_rectangle((0, 0, size - 1, size - 1), radius=int(4 * unit), fill=INK,
                           outline=AMBER, width=max(1, int(unit)))
    for index, height in enumerate((7, 12, 17)):
        x = int((6 + index * 7) * unit)
        y = int((26 - height) * unit)
        draw.rectangle((x, y, x + int(5 * unit), int(26 * unit)),
                       fill=AMBER if index == 2 else PARCHMENT)
    draw.line((int(4 * unit), int(27 * unit), int(28 * unit), int(27 * unit)),
              fill=AMBER, width=max(1, int(unit)))
    return image


def required_glyphs() -> tuple[str, ...]:
    """The marks REQ-K05 names: the fixed four plus one per unit role in the data."""
    balance = json.loads(BALANCE.read_text(encoding="utf-8"))
    roles = balance["recruitment"]["role_glyphs"].keys()
    ordered = list(FIXED_GLYPHS) + [role for role in sorted(roles) if role not in FIXED_GLYPHS]
    missing = [name for name in ordered if name not in MARKS]
    if missing:
        raise SystemExit(
            "the data names glyphs this generator cannot draw: " + ", ".join(missing))
    return tuple(ordered)


def _png_bytes(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=False)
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
    """Every staged file, keyed by its path inside `assets/phase07/`."""
    files: dict[str, bytes] = {"ui/icon.png": _png_bytes(_app_icon(ICON_PX))}
    for name in required_glyphs():
        image, draw = _canvas(GLYPH_PX, (0, 0, 0, 0))
        _plate(draw, GLYPH_PX)
        MARKS[name](draw, GLYPH_PX)
        files[f"ui/icons/icon_{name}.png"] = _png_bytes(image)
    return files


def write() -> dict[str, int]:
    written = {}
    for relative, payload in expected_assets().items():
        target = STAGE / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        written[relative] = len(payload)
    return written


def check() -> int:
    """Compare the staged files with what this script draws. 0 means identical."""
    stale = []
    for relative, payload in expected_assets().items():
        target = STAGE / relative
        if not target.is_file():
            stale.append(f"missing: {relative}")
        elif not _same_png_pixels(target, payload):
            stale.append(f"differs: {relative}")
    for line in stale:
        print(line)
    if stale:
        return 1
    print(f"{len(expected_assets())} UI asset(s) match the generator")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="verify the staged files; write nothing")
    args = parser.parse_args()
    if args.check:
        return check()
    for relative, size in write().items():
        print(f"{relative}: {size} bytes")
    print(f"staged {len(expected_assets())} file(s) in {STAGE.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
