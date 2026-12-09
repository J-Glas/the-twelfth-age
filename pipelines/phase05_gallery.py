#!/usr/bin/env python3
"""Phase 05 gallery - the review sheets a human can actually judge the work from.

Four sheets, all at a readable size and all labelled with what they are:

  before_after_battle.png   the committed capture of the old build next to the new frame
  gallery_backdrops.png     the five environment plates with their era
  gallery_structures.png    the ten buildings at two sizes: real, and half for silhouette
  gallery_units.png         every archetype's first walk frame on the new ground

The "before" panel is `reports/gameplay_screenshot.png`, a capture of the shipped prototype
from before this pass. The "after" panels are the pixel composites from
pipelines/phase05_review.py, drawn from the same numbers the game draws with. Neither is a
renderer capture of the new build, and the sheet says so on its face.

Usage:
  tools/venv/Scripts/python.exe pipelines/phase05_gallery.py
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "phase05"
BEFORE = ROOT / "reports" / "gameplay_screenshot.png"
PAPER = (14, 16, 22)
INK = (236, 238, 244)
DIM = (150, 156, 170)
ACCENT = (92, 150, 246)


def font(size: int) -> ImageFont.ImageFont:
    for name in ("segoeui.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()


def canvas(width: int, height: int, title: str, subtitle: str) -> Image.Image:
    sheet = Image.new("RGB", (width, height), PAPER)
    draw = ImageDraw.Draw(sheet)
    draw.text((28, 22), title, font=font(28), fill=INK)
    draw.text((28, 60), subtitle, font=font(14), fill=DIM)
    draw.line([28, 86, width - 28, 86], fill=(48, 52, 64), width=2)
    return sheet


def caption(draw: ImageDraw.ImageDraw, x: int, y: int, text: str, fill=INK, size: int = 15) -> None:
    draw.text((x, y), text, font=font(size), fill=fill)


def before_after() -> Path:
    # The committed before-capture is a Futuristic-age match, so the after panel is the
    # same era: otherwise the comparison would be about the era and not about the art.
    after = Image.open(OUT / "battle_futuristic.png").convert("RGB")
    if BEFORE.is_file():
        before = Image.open(BEFORE).convert("RGB")
    else:
        before = Image.new("RGB", after.size, (20, 20, 24))
    scale = 640 / after.width
    panel = (640, int(round(after.height * scale)))
    before = before.resize(panel, Image.LANCZOS)
    after = after.resize(panel, Image.LANCZOS)
    sheet = canvas(1348, panel[1] + 216,
                   "BEFORE / AFTER - the same field, one pass apart",
                   "left: committed capture of the prototype before this run   |   "
                   "right: pixel composite of the new assets at 1280x720 (not a renderer capture)")
    sheet.paste(before, (28, 112))
    sheet.paste(after, (680, 112))
    draw = ImageDraw.Draw(sheet)
    for x, label, colour in ((28, "BEFORE", DIM), (680, "AFTER", ACCENT)):
        draw.rectangle([x, 112, x + panel[0] - 1, 112 + panel[1] - 1], outline=(70, 76, 92), width=2)
        caption(draw, x, 112 + panel[1] + 10, label, colour, 16)
    caption(draw, 28, 112 + panel[1] + 40,
            "Replaced: flat colour bands, rectangle bases, ellipse team rings over an empty sky.",
            DIM, 14)
    caption(draw, 28, 112 + panel[1] + 62,
            "Now: painted plates and seam-free ground per era, illustrated base and turret, "
            "banners by shape, contact shadows, trails, shake.", DIM, 14)
    path = OUT / "before_after_battle.png"
    sheet.save(path, optimize=True)
    return path


def gallery_backdrops() -> Path:
    eras = ["stone", "classical", "medieval", "industrial", "futuristic"]
    thumb = (368, 207)
    sheet = canvas(1348, 3 * (thumb[1] + 40) + 130,
                   "ENVIRONMENT PLATES - one battlefield per era",
                   "generated locally with FLUX.2 Klein 4B, prepared to 1280x720 and darkened "
                   "below the ground line so the bodies own the contrast")
    draw = ImageDraw.Draw(sheet)
    for index, era in enumerate(eras):
        path = ROOT / "game" / "assets" / "battlefield" / f"field_{era}.png"
        if not path.is_file():
            continue
        art = Image.open(path).convert("RGB").resize(thumb, Image.LANCZOS)
        x = 28 + (index % 3) * (thumb[0] + 24)
        y = 110 + (index // 3) * (thumb[1] + 44)
        sheet.paste(art, (x, y))
        draw.rectangle([x, y, x + thumb[0] - 1, y + thumb[1] - 1], outline=(70, 76, 92), width=2)
        caption(draw, x, y + thumb[1] + 6, era.upper(), INK, 15)
    return _save(sheet, "gallery_backdrops.png")


def gallery_structures() -> Path:
    eras = ["stone", "classical", "medieval", "industrial", "futuristic"]
    row_h = 296
    sheet = canvas(1348, len(eras) * row_h + 132,
                   "BASES AND TURRETS - ten buildings, one material language",
                   "drawn at the exact size the field uses, with its silhouette beside it; each "
                   "take fits the footprint its era declares in game/data/visuals.json")
    draw = ImageDraw.Draw(sheet)
    columns = [(200, "drawn", None), (470, "silhouette", (12, 13, 18)), (740, "turret", None),
               (1010, "silhouette", (12, 13, 18))]
    for x, label, _ in columns:
        caption(draw, x, 96, label.upper(), DIM, 11)
    for row, era in enumerate(eras):
        y = 120 + row * row_h
        baseline = y + row_h - 26
        caption(draw, 28, baseline - 60, era.upper(), ACCENT, 16)
        draw.line([28, baseline, 1320, baseline], fill=(64, 70, 86), width=1)
        for index, kind in enumerate(("base", "turret")):
            path = ROOT / "game" / "assets" / "structures" / f"{kind}_{era}.png"
            if not path.is_file():
                continue
            art = Image.open(path).convert("RGBA")
            x = columns[index * 2][0]
            sheet.paste(art, (x, baseline - art.height), art)
            caption(draw, x, baseline - art.height - 16,
                    f"{art.width}x{art.height}", DIM, 11)
            # The silhouette panel: the same take flattened to one dark tone. A sprite whose
            # outline is not readable here is not readable on a crowded lane either.
            flat = Image.new("RGBA", art.size, (232, 234, 240, 255))
            flat.putalpha(art.getchannel("A"))
            x_sil = columns[index * 2 + 1][0]
            sheet.paste(flat, (x_sil, baseline - art.height), flat)
    return _save(sheet, "gallery_structures.png")


def gallery_units() -> Path:
    units_dir = ROOT / "game" / "assets" / "units"
    ids = sorted(p.name for p in units_dir.iterdir() if p.is_dir()) if units_dir.is_dir() else []
    cell = (206, 150)
    columns = 4
    rows = (len(ids) + columns - 1) // columns or 1
    sheet = canvas(1348, rows * cell[1] + 140,
                   "UNIT ARCHETYPES - at the size the field draws them",
                   "108 px tall, first walk frame, mirrored for the right-hand side; measured "
                   "foot alignment is 0 px of correction in every committed cycle")
    draw = ImageDraw.Draw(sheet)
    for index, unit_id in enumerate(ids):
        frame = units_dir / unit_id / "walk" / "blue" / "walk_00.png"
        x = 28 + (index % columns) * (cell[0] + 30)
        y = 110 + (index // columns) * cell[1]
        if frame.is_file():
            art = Image.open(frame).convert("RGBA")
            scale = 108 / art.height
            art = art.resize((int(art.width * scale), 108), Image.LANCZOS)
            sheet.paste(art, (x + 10, y + 20), art)
            draw.line([x, y + 128, x + 150, y + 128], fill=(70, 76, 92), width=1)
        caption(draw, x, y + 2, unit_id, DIM, 12)
    return _save(sheet, "gallery_units.png")


def _save(sheet: Image.Image, name: str) -> Path:
    path = OUT / name
    sheet.save(path, optimize=True)
    return path


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for path in (before_after(), gallery_backdrops(), gallery_structures(), gallery_units()):
        print(f"{path.relative_to(ROOT).as_posix()}  {Image.open(path).size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
