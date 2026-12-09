#!/usr/bin/env python3
"""Draw the interface's real layout, measured from the scene tree.

The renderer is unavailable to an automated run, so the interface cannot be photographed. What
it can be is *measured*: `game/tests/ui_layout_dump.gd` runs headless, builds the main menu and
the paused battle HUD, and prints every Control's global rect as the engine computed it. This
script draws those rects on the key art, so a reviewer can see the composition - where the
title sits, how much of the field the status strip covers, whether the recruitment bar is
readable at the bottom - without anyone opening a window.

What it is not: it is not a screenshot. Control interiors are not drawn, the default font is
substituted, and colours are the sheet's own. The boxes and their positions are exact.
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "phase05"
LAYOUT = OUT / "ui_layout.json"
W, H = 1280, 720

ROLE_COLOUR = {
    "PanelContainer": (44, 50, 68),
    "ColorRect": (30, 34, 46),
    "Button": (92, 150, 246),
    "Label": (196, 202, 216),
    "TextureRect": (70, 78, 96),
    "ProgressBar": (46, 190, 150),
    "VBoxContainer": (60, 66, 84),
    "HBoxContainer": (60, 66, 84),
    "ScrollContainer": (60, 66, 84),
    "RichTextLabel": (196, 202, 216),
}


def font(size: int) -> ImageFont.ImageFont:
    for name in ("segoeui.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()


def draw_screen(rows: list[dict], title: str, subtitle: str, keyart: bool) -> Image.Image:
    sheet = Image.new("RGB", (W, H), (12, 14, 20))
    if keyart:
        art = ROOT / "game" / "assets" / "ui" / "menu_keyart.png"
        if art.is_file():
            plate = Image.open(art).convert("RGB").resize((W, H))
            sheet.paste(Image.blend(sheet, plate, 0.42))
    draw = ImageDraw.Draw(sheet, "RGBA")
    for row in rows:
        if not row["visible"]:
            continue
        x, y, w, h = row["x"], row["y"], row["w"], row["h"]
        if w <= 0 or h <= 0:
            continue
        cls = row["class"]
        colour = ROLE_COLOUR.get(cls, (80, 80, 90))
        fill_alpha = 90 if cls in ("PanelContainer", "ColorRect") else 40
        draw.rectangle([x, y, x + w, y + h], fill=colour + (fill_alpha,),
                       outline=colour + (220,), width=1)
        text = str(row.get("text", ""))[:38]
        if text and h >= 12:
            draw.text((x + 5, y + max(2, (h - 12) / 2)), text, font=font(11),
                      fill=(240, 242, 248))
    draw.rectangle([0, 0, W - 1, H - 1], outline=(90, 96, 112), width=2)
    draw.text((16, 16), title, font=font(20), fill=(255, 255, 255))
    draw.text((16, 42), subtitle, font=font(12), fill=(214, 218, 228))
    return sheet


def main() -> int:
    if not LAYOUT.is_file():
        print(f"missing {LAYOUT.relative_to(ROOT)}; run the headless dump first")
        return 1
    data = json.loads(LAYOUT.read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    menu = draw_screen(data.get("menu", []),
                       "MAIN MENU - measured layout, not a screenshot",
                       "boxes and positions come from the built scene in headless Godot; "
                       "control interiors and fonts are the sheet's own", True)
    menu.save(OUT / "ui_layout_menu.png", optimize=True)
    battle = draw_screen(data.get("battle", []),
                         "BATTLE HUD, PAUSED - measured layout, not a screenshot",
                         "status strip, recruitment bar and the pause sheet at their real "
                         "rects on a 1280x720 field", False)
    battle.save(OUT / "ui_layout_battle_paused.png", optimize=True)
    for name in ("ui_layout_menu.png", "ui_layout_battle_paused.png"):
        print(f"reports/phase05/{name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
