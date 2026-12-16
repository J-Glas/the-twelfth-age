"""Crunch detail-pass verify for unit pixel art and animation, eras 1-6.

Test-first gate for the 2026-12-16 crunch detail pass. Scope decision (documented
in the crunch report): "eras 1-6" is the first six eras in owner order
(`era_index` 0-5 in `game/data/ages.json`: stone_age .. industrial_age). This
check derives the in-scope art sheets from `game/data/units.json` instead of
hard-coding names, so a fourth unit per era joins the gate automatically when its
data lands; on the current base every era fields the existing three units and the
sheets in scope are the mythic_* and arcane_* sets those eras borrow. Orbital
sheets belong to a later era and are out of scope here.

For every in-scope sheet, cycle and team it asserts:
  * the declared frame count from the manifest, every frame a non-empty 64x64 RGBA;
  * every frame hash-unique within its cycle (no duplicated idle/attack frames);
  * a minimum changed-pixel count between consecutive frames (secondary motion);
  * no silhouette pixel clipped at the left/top/right cell edge (bottom edge is
    allowed only for death, whose corpse rests on the canvas floor);
  * idle/walk ground contact: bounding-box bottom spread within a cycle <= 1 px;
  * attack/hit ground contact: per sheet+team, every attack and hit frame's
    bounding-box bottom equals the idle bounding-box bottom (death exempt);
  * a dark ink contour: >= 85% of non-team edge pixels darker than luma 95;
  * palette detail: >= 7 opaque colours per frame (flat silhouette fails);
  * colourblind-safe team marking: saturated blue pixels in blue takes and
    saturated orange pixels in orange takes (luminance shading only, the team
    hues themselves are never recoloured by the detail generator);
  * the staged source (`assets/phase11_units`) and the shipped copy
    (`game/assets/units`) are byte-identical;
  * a size budget so detail cannot silently bloat the pack.

Run:
    python3 tests/crunch_era16_asset_check.py
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from PIL import Image

from checklib import check, finish

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
AGES = GAME / "data" / "ages.json"
UNITS = GAME / "data" / "units.json"
GAME_UNITS = GAME / "assets" / "units"
STAGED_UNITS = ROOT / "assets" / "phase11_units"
MANIFEST = GAME_UNITS / "units_manifest.json"

CELL = 64
CYCLES = ("idle", "walk", "attack", "hit", "death")
TEAMS = ("blue", "orange")
# Changed pixels between consecutive frames: idle breathing is a small motion by
# design, the other cycles must visibly move. The pre-pass arcane_ranged attack
# sat at 70 px and the idle cycles repeated a frame verbatim (0 px).
MIN_CONSECUTIVE_DIFF = {"idle": 20, "walk": 100, "attack": 100, "hit": 100, "death": 100}
MIN_EDGE_DARK_SHARE = 0.85
MIN_COLOURS = 7
ERA_COUNT = 6
# Budget guardrail over the baseline (250,821 bytes / 288 frames before the pass):
# detail shading may grow the set, it may not balloon it.
TOTAL_BUDGET_BYTES = 320_000
PER_FILE_BUDGET_BYTES = 2_048


def luma(rgb: tuple[int, int, int]) -> float:
    return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]


def is_team_pixel(rgb: tuple[int, int, int]) -> bool:
    """Saturated blue/orange team marking (the only saturated hues in the sheets)."""
    red, green, blue = rgb
    return max(rgb) - min(rgb) > 80 and (blue > red + 50 or red > blue + 50)


def frame_stats(image: Image.Image) -> dict:
    pixels = image.load()
    bbox = image.getchannel("A").getbbox()
    colours = set()
    edge_total = 0
    edge_dark = 0
    blue_team = 0
    orange_team = 0
    for y in range(CELL):
        for x in range(CELL):
            red, green, blue, alpha = pixels[x, y]
            if alpha <= 30:
                continue
            colours.add((red, green, blue))
            rgb = (red, green, blue)
            if blue > red + 50 and max(rgb) - min(rgb) > 80:
                blue_team += 1
            if red > blue + 50 and max(rgb) - min(rgb) > 80:
                orange_team += 1
            if is_team_pixel(rgb):
                continue
            neighbours = (
                pixels[x - 1, y] if x > 0 else (0, 0, 0, 0),
                pixels[x + 1, y] if x < CELL - 1 else (0, 0, 0, 0),
                pixels[x, y - 1] if y > 0 else (0, 0, 0, 0),
                pixels[x, y + 1] if y < CELL - 1 else (0, 0, 0, 0),
            )
            if any(neighbour[3] <= 30 for neighbour in neighbours):
                edge_total += 1
                if luma(rgb) < 95:
                    edge_dark += 1
    return {
        "bbox": bbox,
        "colours": len(colours),
        "edge_dark_share": (edge_dark / edge_total) if edge_total else 0.0,
        "blue_team": blue_team,
        "orange_team": orange_team,
    }


def in_scope_sheets() -> list[str]:
    eras = json.loads(AGES.read_text(encoding="utf-8")).get("eras", [])
    first_ids = {str(era["id"]) for era in eras if int(era.get("index", 99)) < ERA_COUNT}
    units = json.loads(UNITS.read_text(encoding="utf-8")).get("units", [])
    rows = [row for row in units if int(row.get("era_index", 99)) < ERA_COUNT]
    check(bool(first_ids) and len(first_ids) == ERA_COUNT,
          "eras 1-6 are the first six eras in owner order", ", ".join(sorted(first_ids)))
    check(bool(rows), "eras 1-6 field units in units.json", str(len(rows)))
    return sorted({str(row.get("art", "")) for row in rows if row.get("art")})


def main() -> int:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest_units = manifest.get("units", {})
    sheets = in_scope_sheets()
    check(len(sheets) >= 1, "in-scope art sheets derived from era data", ", ".join(sheets))

    total_bytes = 0
    frame_total = 0
    idle_bottoms: dict[tuple[str, str], list[int]] = {}
    for art in sheets:
        entry = manifest_units.get(art)
        check(entry is not None, f"{art} is in the shipped units manifest")
        if entry is None:
            continue
        cycles = entry.get("cycles", {})
        for cycle in CYCLES:
            declared = int(cycles.get(cycle, {}).get("frames", 0))
            check(declared >= 3, f"{art}/{cycle} declares at least 3 frames", str(declared))
            for team in TEAMS:
                frames: list[Image.Image] = []
                hashes: list[str] = []
                stats: list[dict] = []
                problems: list[str] = []
                for index in range(declared):
                    shipped = GAME_UNITS / art / cycle / team / f"{cycle}_{index:02d}.png"
                    staged = (STAGED_UNITS / art / cycle / "teams" / team
                              / f"{cycle}_{index:02d}.png")
                    if not shipped.is_file():
                        problems.append(f"missing shipped frame {index:02d}")
                        continue
                    if not staged.is_file() or staged.read_bytes() != shipped.read_bytes():
                        problems.append(f"staged/shipped mismatch at frame {index:02d}")
                    total_bytes += shipped.stat().st_size
                    frame_total += 1
                    if shipped.stat().st_size > PER_FILE_BUDGET_BYTES:
                        problems.append(
                            f"frame {index:02d} is {shipped.stat().st_size} bytes "
                            f"> budget {PER_FILE_BUDGET_BYTES}")
                    with Image.open(shipped) as opened:
                        image = opened.convert("RGBA")
                    if image.size != (CELL, CELL):
                        problems.append(f"frame {index:02d} is {image.size}, not 64x64")
                        continue
                    frames.append(image)
                    hashes.append(hashlib.sha256(image.tobytes()).hexdigest()[:12])
                    stats.append(frame_stats(image))
                check(not problems, f"{art}/{cycle}/{team} frames present, in budget, "
                                    f"and identical in staged and shipped trees",
                      "; ".join(problems[:3]))
                if len(frames) != declared or declared == 0:
                    continue
                check(len(set(hashes)) == declared,
                      f"{art}/{cycle}/{team} every frame is distinct",
                      f"{len(set(hashes))}/{declared} unique hashes")
                diffs = []
                for index in range(1, declared):
                    before = list(frames[index - 1].getdata())
                    after = list(frames[index].getdata())
                    diffs.append(sum(1 for a, b in zip(before, after) if a != b))
                floor = MIN_CONSECUTIVE_DIFF[cycle]
                check(min(diffs) >= floor,
                      f"{art}/{cycle}/{team} consecutive frames move by >= {floor} px",
                      f"min diff {min(diffs)} px (diffs {diffs})")
                clipped = [i for i, row in enumerate(stats)
                           if row["bbox"][0] < 1 or row["bbox"][1] < 1
                           or row["bbox"][2] > CELL - 1
                           or (cycle != "death" and row["bbox"][3] > CELL - 1)]
                check(not clipped, f"{art}/{cycle}/{team} no silhouette clipped at the cell edge",
                      f"frames {clipped} touch the edge")
                if cycle in ("idle", "walk"):
                    bottoms = [row["bbox"][3] for row in stats]
                    check(max(bottoms) - min(bottoms) <= 1,
                          f"{art}/{cycle}/{team} feet stay planted (bottom spread <= 1 px)",
                          f"bottoms {bottoms}")
                if cycle == "idle":
                    idle_bottoms[(art, team)] = [row["bbox"][3] for row in stats]
                if cycle in ("attack", "hit"):
                    bottoms = [row["bbox"][3] for row in stats]
                    reference = idle_bottoms.get((art, team), [])
                    check(bool(reference) and len(set(reference)) == 1
                          and all(bottom == reference[0] for bottom in bottoms),
                          f"{art}/{cycle}/{team} bbox bottom equals the idle bottom",
                          f"bottoms {bottoms}, idle bottoms {reference}")
                weakest_edge = min(row["edge_dark_share"] for row in stats)
                check(weakest_edge >= MIN_EDGE_DARK_SHARE,
                      f"{art}/{cycle}/{team} dark ink contour on the silhouette edge",
                      f"weakest frame {weakest_edge:.2f} < {MIN_EDGE_DARK_SHARE}")
                fewest = min(row["colours"] for row in stats)
                check(fewest >= MIN_COLOURS,
                      f"{art}/{cycle}/{team} palette detail survives in every frame",
                      f"fewest frame has {fewest} colours < {MIN_COLOURS}")
                if team == "blue":
                    marking = min(row["blue_team"] for row in stats)
                    hue = "blue"
                else:
                    marking = min(row["orange_team"] for row in stats)
                    hue = "orange"
                check(marking >= 5, f"{art}/{cycle}/{team} keeps its {hue} team marking",
                      f"fewest frame has {marking} {hue} team pixels")

    check(total_bytes <= TOTAL_BUDGET_BYTES,
          "in-scope unit art stays inside the size budget",
          f"{total_bytes} bytes <= {TOTAL_BUDGET_BYTES} over {frame_total} frames")
    print(f"      in-scope sheets: {', '.join(sheets)}")
    print(f"      in-scope shipped bytes: {total_bytes} over {frame_total} frames")
    return finish("crunch_era16_assets")


if __name__ == "__main__":
    raise SystemExit(main())
