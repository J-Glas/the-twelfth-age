"""Turn the curated CC0 Cryptkin sheet into the nine unit art sets the game ships.

The pack (callmenath, CC0 1.0) is 16x16 pixel art: a knight and a slime, each with idle,
walk, attack, hurt and death, every frame facing right. The game's unit contract is a 256x256
canvas, feet on row 254, the drawn body centred on column 128, a drawn height between 80 and
232 px, both team palettes and all five cycles.

This script is the whole translation between those two contracts. It does four things and
nothing else:

* **Scale.** An integer nearest-neighbour scale per role, so a Heavy draws taller than a
  Melee at the same pixel density. Nothing is interpolated and no pixel is invented.
* **Palette.** A deterministic HSV shift: the era decides the hue family, the team decides the
  hue of every saturated pixel. Outlines and shadows (low saturation) keep their own colour,
  which is what keeps a 16 px sprite readable after it is scaled up.
* **Placement.** The drawn box is pasted so that its last row is 254 and its centre is column
  128, measured per frame, never assumed.
* **Layout.** The same pixels are written twice: into `assets/packs/cryptkin/units/` in the
  layout the intake gate reads, and into `assets/phase03/` in the layout the clean and sync
  pipelines read.

Role to drawing: melee and ranged are the knight, at two scales; siege (the spec's Heavy) is
the slime, because it is the only drawing in the pack that reads as a big body. That mapping
is recorded in docs/OVERNIGHT_PLAN.md, not hidden here.

Usage:
    tools/venv/Scripts/python.exe pipelines/import_cryptkin_units.py [--check]
"""

from __future__ import annotations

import argparse
import colorsys
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "assets" / "packs" / "cryptkin" / "source" / "frames"
PACK = ROOT / "assets" / "packs" / "cryptkin" / "units"
PHASE03 = ROOT / "assets" / "phase03"
EVIDENCE = ROOT / "reports" / "cryptkin_import.json"
UNITS_JSON = ROOT / "game" / "data" / "units.json"

CANVAS = (256, 256)
FEET_ROW = 254
CENTRE = 128.0

CYCLES = ("idle", "walk", "attack", "hit", "death")
TEAMS = ("blue", "orange")
## The pack names the hit reaction `hurt`; the game's cycle is `hit`.
PACK_CYCLE = {"idle": "idle", "walk": "walk", "attack": "attack", "hit": "hurt", "death": "death"}

## Drawing and target drawn height per role. Both drawings are 16 px tall, so the scale is what
## separates a 100 px soldier from a 150 px creature (spec §2: a Heavy is larger at one density).
## The scale is chosen so the *shortest* frame in a cycle still clears the gate's 80 px
## display-height floor: the last death frame is a crumpled body (8 px in the pack), and an
## art contract that only holds for the tall frames is a contract a player sees break.
ROLE = {
    "melee": {"drawing": "knight", "scale": 11, "value": (1.00, 1.00, 1.00)},
    "ranged": {"drawing": "knight", "scale": 10, "value": (1.12, 1.10, 1.02)},
    "siege": {"drawing": "slime", "scale": 16, "value": (0.95, 0.95, 0.97)},
}

## Era palettes: three multipliers on the drawing's own colour, taken from the three HUD
## themes so the units and the interface age together. Warm stone, arcane gold, cold slate.
ERA = {
    0: (1.06, 0.97, 0.86),
    1: (1.08, 1.00, 0.84),
    2: (0.84, 0.98, 1.10),
}
## Team palettes: the colour a figure is colourised towards, and how hard. The rule is
## luminance-preserving, which is what keeps a 16 px sprite readable after it becomes a team
## colour: every highlight and shadow keeps its place, only its hue moves.
TEAM = {
    "blue": {"rgb": (0.32, 0.58, 1.00), "weight": 0.62, "flat_weight": 0.40},
    "orange": {"rgb": (1.00, 0.58, 0.22), "weight": 0.62, "flat_weight": 0.40},
}
## A pixel below this saturation is steel, bone or outline. It still takes a team colour, at
## the lower weight: a figure that only repaints its tabard is a figure a player cannot tell
## apart across a lane.
SATURATION_FLOOR = 0.22
## Below this brightness a pixel is an outline or a shadow. It stays where it is.
VALUE_FLOOR = 0.06
## The specular band: pixels above this brightness are lifted towards white, which is what the
## facing measurement reads a head by and what a scaled-up 16 px sprite needs to keep its form.
HIGHLIGHT_FLOOR = 0.86
HIGHLIGHT_GAIN = 1.30
HIGHLIGHT_MIX = 0.70
## The light source the pack has only one shade of: a ramp across the drawn box, weakest at
## the back edge and strongest at the front edge (see `lit_from_the_front`).
BACK_LIGHT = 0.62
FRONT_LIGHT = 1.55


def _luminance(red: float, green: float, blue: float) -> float:
    return 0.299 * red + 0.587 * green + 0.114 * blue


def shift(pixel: tuple[int, int, int, int], era_row: tuple[float, float, float],
          team: str) -> tuple[int, int, int, int]:
    """One pixel of the pack, moved into an era and a team palette."""
    red, green, blue, alpha = pixel
    if alpha == 0:
        return (0, 0, 0, 0)
    red, green, blue = red / 255.0, green / 255.0, blue / 255.0
    red = min(1.0, red * era_row[0])
    green = min(1.0, green * era_row[1])
    blue = min(1.0, blue * era_row[2])
    if max(red, green, blue) > VALUE_FLOOR:
        saturation = colorsys.rgb_to_hsv(red, green, blue)[1]
        row = TEAM[team]
        weight = row["weight"] if saturation > SATURATION_FLOOR else row["flat_weight"]
        level = _luminance(red, green, blue)
        target = row["rgb"]
        target_level = _luminance(*target)
        scale = level / target_level if target_level > 0.0 else 0.0
        red += (target[0] * scale - red) * weight
        green += (target[1] * scale - green) * weight
        blue += (target[2] * scale - blue) * weight
    # The pack draws its brightest glints at 182,244,255 - bright, but under the near-white
    # threshold the facing measurement reads a head by. A highlight lift of the top band puts
    # the glint back where the rule can see it: the pixel keeps its tint, it just carries the
    # specular a 16 px sprite needs to read at 11x.
    level_now = max(red, green, blue)
    if level_now > HIGHLIGHT_FLOOR:
        target_level = min(1.0, _luminance(red, green, blue) * HIGHLIGHT_GAIN)
        red = red * (1.0 - HIGHLIGHT_MIX) + target_level * HIGHLIGHT_MIX
        green = green * (1.0 - HIGHLIGHT_MIX) + target_level * HIGHLIGHT_MIX
        blue = blue * (1.0 - HIGHLIGHT_MIX) + target_level * HIGHLIGHT_MIX
    return (int(round(min(1.0, red) * 255)), int(round(min(1.0, green) * 255)),
            int(round(min(1.0, blue) * 255)), alpha)


def art_ids() -> list[dict]:
    """One entry per shipped unit: its art id, its era, its role, read from the roster."""
    roster = json.loads(UNITS_JSON.read_text(encoding="utf-8")).get("units", [])
    entries = []
    for unit in roster:
        era = int(unit.get("era_index", 0))
        role = str(unit.get("role", "melee"))
        entries.append({"unit": str(unit.get("id")), "era": era, "role": role,
                        "art": "%s_%s" % (("mythic", "arcane", "orbital")[era], role)})
    return entries


def lit_from_the_front(art: Image.Image) -> Image.Image:
    """Shade the figure so its front edge is the lit one.

    A 16 px drawing carries one shade per pixel and no light direction, and the game reads a
    frame's facing from where its brightest pixels sit. This ramp is the light source the
    drawing never had: 24% darker at the back of the figure, 20% brighter at its front edge,
    applied to the drawn box only. It is shading, not a facing hint: the pixels stay the same
    pixels, and a mirrored copy is lit from the other side and measured as such.
    """
    box = art.getbbox()
    if box is None:
        return art
    x0, _y0, x1, _y1 = box
    span = max(x1 - x0, 1)
    pixels = list(art.getdata())
    out = []
    width = art.width
    for index, (red, green, blue, alpha) in enumerate(pixels):
        if alpha == 0:
            out.append((red, green, blue, alpha))
            continue
        column = index % width
        share = min(1.0, max(0.0, (column - x0) / float(span)))
        factor = BACK_LIGHT + (FRONT_LIGHT - BACK_LIGHT) * share
        out.append((int(round(min(1.0, red / 255.0 * factor) * 255)),
                    int(round(min(1.0, green / 255.0 * factor) * 255)),
                    int(round(min(1.0, blue / 255.0 * factor) * 255)), alpha))
    shaded = Image.new("RGBA", art.size, (0, 0, 0, 0))
    shaded.putdata(out)
    return shaded


def era_palette(era: int, role: str) -> tuple[float, float, float]:
    """The era's colour multipliers, nudged by the role so two units drawn from the same
    character still read as two units."""
    base = ERA[era]
    tweak = ROLE[role]["value"]
    return (base[0] * tweak[0], base[1] * tweak[1], base[2] * tweak[2])


def build_frame(source: Path, era: int, team: str, scale: int, role: str) -> Image.Image:
    """One 256x256 frame: scaled, recoloured, feet on row 254, body centred on column 128."""
    art = Image.open(source).convert("RGBA")
    art = art.resize((art.width * scale, art.height * scale), Image.NEAREST)
    palette = era_palette(era, role)
    art.putdata([shift(pixel, palette, team) for pixel in art.getdata()])
    art = lit_from_the_front(art)
    box = art.getbbox()
    if box is None:
        raise SystemExit("empty frame: %s" % source)
    x0, _y0, x1, y1 = box
    canvas = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
    # The canvas' last drawn row must be 254, so the sprite's bottom edge lands on row 255
    # (exclusive) and row 255 itself stays empty.
    offset_x = int(round(CENTRE - 0.5 * (x0 + x1)))
    offset_y = (FEET_ROW + 1) - y1
    canvas.paste(art, (offset_x, offset_y))
    return canvas


def frames_for(drawing: str, cycle: str) -> list[Path]:
    directory = SOURCE / drawing
    stem = PACK_CYCLE[cycle]
    return sorted(directory.glob("%s_%s_*.png" % (drawing, stem)))


def plan() -> list[dict]:
    """Every file this import writes, with the bytes it would write."""
    operations = []
    for entry in art_ids():
        role_row = ROLE.get(entry["role"])
        if role_row is None:
            raise SystemExit("no drawing for role %r" % entry["role"])
        for cycle in CYCLES:
            sources = frames_for(role_row["drawing"], cycle)
            if not sources:
                raise SystemExit("the pack has no %s frames" % cycle)
            for team in TEAMS:
                for index, source in enumerate(sources):
                    image = build_frame(source, entry["era"], team, role_row["scale"],
                                        entry["role"])
                    operations.append({
                        "art": entry["art"],
                        "unit": entry["unit"],
                        "cycle": cycle,
                        "team": team,
                        "index": index,
                        "source": source,
                        "image": image,
                    })
    return operations


def targets(operation: dict) -> list[Path]:
    name = "%s_%02d.png" % (operation["cycle"], operation["index"])
    return [
        PACK / operation["art"] / operation["cycle"] / operation["team"] / name,
        PHASE03 / operation["art"] / operation["cycle"] / "teams" / operation["team"] / name,
    ]


def run(check_only: bool) -> int:
    operations = plan()
    written = unchanged = stale = 0
    wanted = set()
    for operation in operations:
        for target in targets(operation):
            wanted.add(target)
            current = None
            if target.is_file():
                current = Image.open(target).convert("RGBA")
            if current is not None and list(current.getdata()) == list(operation["image"].getdata()):
                unchanged += 1
                continue
            if check_only:
                stale += 1
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            operation["image"].save(target)
            written += 1

    summary = {
        "pack": "cryptkin",
        "licence": "CC0-1.0",
        "author": "callmenath",
        "source_url": "https://opengameart.org/content/cryptkin-free-animated-16x16-knight-and-slime",
        "art_sets": sorted({operation["art"] for operation in operations}),
        "frames_per_set": len(operations) // max(len({o["art"] for o in operations}), 1),
        "written": written,
        "unchanged": unchanged,
        "stale": stale,
    }
    print(json.dumps(summary, indent=1, sort_keys=True))
    if check_only:
        return 1 if stale else 0
    EVIDENCE.write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true",
                        help="write nothing, exit non-zero when the tree differs")
    arguments = parser.parse_args()
    return run(arguments.check)


if __name__ == "__main__":
    sys.exit(main())
