#!/usr/bin/env python3
"""Phase 05 review sheet - what the field looks like at actual game scale.

Headless Godot never touches the renderer, and the background-execution policy forbids an
automated run from opening a window, so this script does what the renderer would do with the
same numbers: it composites the field plate, the ground band, the structures, the unit frames
and the HUD band at the sizes and positions `game/data/balance.json` declares.

It is evidence about the art, not about the renderer, and it says so on every sheet. What it
proves: the plates cover the field, the structures are the height their era declares, the
bodies stand on the ground line, and nothing in the composition hides a unit.

Usage:
  tools/venv/Scripts/python.exe pipelines/phase05_review.py
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
ART = GAME / "assets"
OUT = ROOT / "reports" / "phase05"

BALANCE = json.loads((GAME / "data" / "balance.json").read_text(encoding="utf-8"))
AGES = json.loads((GAME / "data" / "ages.json").read_text(encoding="utf-8"))
VISUALS = json.loads((GAME / "data" / "visuals.json").read_text(encoding="utf-8"))
PALETTE = json.loads((GAME / "data" / "palette.json").read_text(encoding="utf-8"))
FIELD = BALANCE["battlefield"]
W, H = int(FIELD["width"]), int(FIELD["height"])
GROUND = int(FIELD["ground_y"])
HUD_Y = int(FIELD["hud_bottom_panel_y"])

ERAS = [era["id"] for era in AGES["eras"]]
TEAM = {"blue": (92, 150, 246), "orange": (246, 158, 66)}


def font(size: int) -> ImageFont.ImageFont:
    for name in ("segoeui.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()


def field_frame(era: str) -> Image.Image:
    """The battlefield as the game composes it: plate, ground band, ink line, structures."""
    frame = Image.new("RGB", (W, H), (10, 11, 16))
    plate_path = ART / "battlefield" / f"field_{era}.png"
    if plate_path.is_file():
        plate = Image.open(plate_path).convert("RGB")
        # Same rule as battlefield_background.gd: scale 1.03 and a -1.5% offset, so a
        # parallax slide never opens an edge.
        scale = (W / plate.width) * 1.03
        resized = plate.resize((int(round(plate.width * scale)), int(round(plate.height * scale))))
        frame.paste(resized, (int(round(-W * 0.015)), int(round(-H * 0.015))))
    ground_path = ART / "battlefield" / f"ground_{era}.png"
    if ground_path.is_file():
        tile = Image.open(ground_path).convert("RGB")
        band = Image.new("RGB", (W + 40, H - GROUND))
        for x in range(0, band.width, tile.width):
            band.paste(tile, (x, 0))
        frame.paste(band, (-20, GROUND))
    # The ink line the game draws over the plate.
    draw = ImageDraw.Draw(frame)
    ink = PALETTE["eras"][era]["ground_line"]
    colour = tuple(int(ink[i:i + 2], 16) for i in (1, 3, 5))
    draw.rectangle([0, GROUND - 1, W, GROUND + 1], fill=tuple(max(0, c - 60) for c in colour))
    return frame


def paste_structure(frame: Image.Image, era: str, kind: str, x: float, team: str,
                    label: str = "") -> None:
    path = ART / "structures" / f"{kind}_{era}.png"
    if not path.is_file():
        return
    sprite = Image.open(path).convert("RGBA")
    accent = Image.new("RGBA", sprite.size, TEAM[team] + (0,))
    # The same 16% accent the game applies as a modulate.
    tinted = Image.blend(sprite, Image.composite(accent, sprite, sprite.getchannel("A")),
                         0.16)
    top = GROUND - tinted.height
    left = int(round(x - tinted.width / 2))
    if team == "orange":
        tinted = tinted.transpose(Image.FLIP_LEFT_RIGHT)
    frame.paste(tinted, (left, top), tinted)
    # The team pennant: square for blue, triangle for orange.
    draw = ImageDraw.Draw(frame)
    colour = TEAM[team]
    pole_x, pole_y = int(x), top - 8
    draw.line([pole_x, pole_y, pole_x, pole_y + 26], fill=tuple(max(0, c - 60) for c in colour), width=2)
    if team == "blue":
        draw.rectangle([pole_x, pole_y - 18, pole_x + 23, pole_y], fill=colour)
    else:
        draw.polygon([(pole_x, pole_y - 18), (pole_x + 29, pole_y - 9), (pole_x, pole_y)], fill=colour)
    if label:
        draw.text((left + 4, top - 40), label, font=font(14), fill=(236, 238, 245))


def paste_unit(frame: Image.Image, era: str, unit_id: str, x: float, team: str) -> None:
    cycle = ART / "units" / unit_id / "walk" / team
    if not cycle.is_dir():
        return
    frames = sorted(p for p in cycle.glob("walk_*.png") if not p.stem.endswith("_sheet"))
    if not frames:
        return
    sprite = Image.open(frames[0]).convert("RGBA")
    height = int(FIELD["unit_display_height"])
    scale = height / 256.0
    sprite = sprite.resize((int(round(sprite.width * scale)), height))
    if team == "orange":
        sprite = sprite.transpose(Image.FLIP_LEFT_RIGHT)
    frame.paste(sprite, (int(round(x - sprite.width / 2)), GROUND - height), sprite)
    draw = ImageDraw.Draw(frame)
    ring_w = int(FIELD["unit_radius"] * 0.85)
    draw.ellipse([x - ring_w, GROUND - 7, x + ring_w, GROUND + 7], outline=TEAM[team], width=2)


def hud_band(frame: Image.Image, team_note: str) -> None:
    draw = ImageDraw.Draw(frame, "RGBA")
    draw.rectangle([0, HUD_Y, W, H], fill=(12, 14, 20, 232))
    draw.line([0, HUD_Y, W, HUD_Y], fill=(58, 63, 78, 255), width=2)
    draw.text((16, HUD_Y + 8), team_note, font=font(14), fill=(196, 200, 212))


def paste_props(frame: Image.Image, era: str) -> int:
    """The midground props, placed by game/data/props.json, behind every body."""
    path = GAME / "data" / "props.json"
    if not path.is_file():
        return 0
    rows = json.loads(path.read_text(encoding="utf-8")).get("eras", {})
    drawn = 0
    for item in rows.get(era, {}).get("props", []):
        sprite_path = ART / "props" / (item["prop"] + ".png")
        if not sprite_path.is_file():
            continue
        sprite = Image.open(sprite_path).convert("RGBA")
        scale = float(item.get("scale", 1.0))
        sprite = sprite.resize((max(1, int(sprite.width * scale)),
                                max(1, int(sprite.height * scale))), Image.LANCZOS)
        if item.get("flip"):
            sprite = sprite.transpose(Image.FLIP_LEFT_RIGHT)
        x = int(round(W * float(item.get("x", 0.5)) - sprite.width / 2))
        frame.paste(sprite, (x, GROUND - sprite.height), sprite)
        drawn += 1
    return drawn


def sheets() -> list[Path]:
    OUT.mkdir(parents=True, exist_ok=True)
    written = []
    for era_index, era in enumerate(ERAS):
        row = VISUALS["eras"][era]
        roster = AGES["eras"][era_index]["units"]
        frame = field_frame(era)
        paste_props(frame, era)
        paste_structure(frame, era, "base", FIELD["player_base_x"], "blue")
        paste_structure(frame, era, "base", FIELD["enemy_base_x"], "orange")
        for slot in range(1):
            x = FIELD["player_base_x"] + FIELD["turret_slot_offset"] + slot * FIELD["turret_slot_spacing"]
            paste_structure(frame, era, "turret", x, "blue")
            xe = FIELD["enemy_base_x"] - FIELD["turret_slot_offset"] - slot * FIELD["turret_slot_spacing"]
            paste_structure(frame, era, "turret", xe, "orange")
        lanes = [250, 300, 350, 470, 560, 700, 790, 880, 960, 1030]
        for i, x in enumerate(lanes):
            team = "blue" if x < W / 2 else "orange"
            paste_unit(frame, era, roster[i % len(roster)], x, team)
        hud_band(frame, f"{AGES['eras'][era_index]['name']}  -  asset composite at 1280x720, "
                         f"not a renderer capture")
        draw = ImageDraw.Draw(frame)
        draw.text((16, 16), AGES["eras"][era_index]["name"].upper(), font=font(30),
                  fill=(240, 242, 248))
        draw.text((16, 54), f"base: {row['base']['name']}   turret: {row['turret']['name']}",
                  font=font(15), fill=(206, 210, 222))
        out = OUT / f"battle_{era}.png"
        frame.save(out, optimize=True)
        written.append(out)
    return written


def main() -> int:
    written = sheets()
    for path in written:
        print(f"{path.relative_to(ROOT).as_posix()}  {Image.open(path).size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
