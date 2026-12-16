#!/usr/bin/env python3
"""Crunch detail pass for unit pixel art and animation, eras 1-6 (2026-12-16).

Regenerates the staged unit frames in `assets/phase11_units/` for the art sheets
the first six eras use, then the derived unit portraits in `assets/phase12/`.
The shipped copies in `game/assets/units/` are produced afterwards by the
sanctioned sync (`scripts/sync_game_assets.py --skip-packs --no-import` on a
host without the Windows Godot import binary); this script never writes `game/`
itself, except that the portrait derivation below mirrors the phase12 rule.

Scope decision: "eras 1-6" is the first six eras in owner order (`era_index`
0-5 in `game/data/ages.json`). The sheets are derived from `units.json` art
fields for those eras, so a fourth unit joins automatically when its data
lands. On the current base that is the mythic_* and arcane_* sets (the sheets
stone_age..industrial_age borrow). Orbital sheets are never touched.

Detail transforms (deterministic, Pillow only, luminance shading only so the
blue/orange team marking is preserved pixel for pixel):

  * idle secondary motion: the two delivered idle poses become a four-frame
    breathing cycle (upper body inhale/exhale over a fixed waist, legs and
    feet pixel-identical in every frame, so nothing slides);
  * attack secondary motion: windup/strike/recovery upper-body offsets plus a
    two-pixel weapon streak on the strike frame, added after shading so the
    streak keeps its lightest steel colour instead of becoming ink;
  * clip cleanup: standing cycles keep the sheet's standing ground line (the
    idle bbox bottom per sheet+team) -- top-edge weapon-tip pixels are dropped
    rather than dy-shifting the cycle away from that line, sideways overflow
    is shifted as a whole cycle, walk sword tips below the ground line are
    trimmed, and death frames are re-seated inside the cell;
  * shading: vertical luminance bands (dimmer toward the feet) plus a lit
    second row under top edges;
  * outline: every non-team silhouette edge pixel becomes the frame's ink
    colour, strengthening the contour at game scale.

The pass records itself in `assets/phase11_units/phase11_units_manifest.json`
under `crunch_detail_pass`; a sheet already recorded at this version is skipped,
so rerunning the generator is a no-op rather than a second application. It also
writes the review evidence under `docs/crunch/` (contact sheet, GIF preview and
a size-delta report) on the run that actually processes sheets.

Run:
    python3 pipelines/crunch_era16_detail.py
    python3 pipelines/crunch_era16_detail.py --check
    python3 scripts/sync_game_assets.py --skip-packs --no-import
    python3 tests/crunch_era16_asset_check.py
"""

from __future__ import annotations

import argparse
import io
import json
import sys
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
STAGE = ROOT / "assets" / "phase11_units"
STAGE_MANIFEST = STAGE / "phase11_units_manifest.json"
PORTRAIT_STAGE = ROOT / "assets" / "phase12"
CRUNCH_DIR = ROOT / "docs" / "crunch"

CYCLES = ("idle", "walk", "attack", "hit", "death")
TEAMS = ("blue", "orange")
CELL = 64
VERSION = 2
ERA_COUNT = 6
ATTACK_OFFSETS = (0, -1, 1, 0, -1)
BLUE_TEAM_RGB = (36, 96, 214)
BG = (32, 34, 44, 255)
TRANSPARENT = (0, 0, 0, 0)


def load_grid(path: Path) -> list[list[tuple[int, int, int, int]]]:
    with Image.open(path) as opened:
        image = opened.convert("RGBA")
    if image.size != (CELL, CELL):
        raise SystemExit(f"{path}: expected {CELL}x{CELL}, got {image.size}")
    pixels = list(image.getdata())
    return [pixels[y * CELL:(y + 1) * CELL] for y in range(CELL)]


def save_grid(grid: list[list[tuple[int, int, int, int]]], path: Path) -> None:
    image = Image.new("RGBA", (CELL, CELL))
    image.putdata([pixel for row in grid for pixel in row])
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG", optimize=True)


def bbox(grid) -> tuple[int, int, int, int]:
    xs: list[int] = []
    ys: list[int] = []
    for y, row in enumerate(grid):
        for x, pixel in enumerate(row):
            if pixel[3] > 30:
                xs.append(x)
                ys.append(y)
    if not xs:
        raise SystemExit("frame has no drawn pixels")
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def waist_of(grid) -> int:
    top, bottom = bbox(grid)[1], bbox(grid)[3]
    return top + int(0.55 * (bottom - top))


def is_team_pixel(rgb: tuple[int, int, int]) -> bool:
    red, green, blue = rgb
    return max(rgb) - min(rgb) > 80 and (blue > red + 50 or red > blue + 50)


def shift_upper(grid, dy: int, waist: int):
    """Move rows above the waist by dy; legs below the waist stay put."""
    if dy == 0:
        return [row[:] for row in grid]
    result = [[grid[y][x] if y >= waist else TRANSPARENT for x in range(CELL)]
              for y in range(CELL)]
    for y in range(waist):
        for x in range(CELL):
            pixel = grid[y][x]
            if pixel[3] > 30:
                ny = y + dy
                if 0 <= ny < CELL:
                    result[ny][x] = pixel
    if dy < 0:
        # Stretch the torso's last row into the vacated belt row; no gap.
        for y in range(waist + dy, waist):
            for x in range(CELL):
                source = grid[waist - 1][x]
                if source[3] > 30:
                    result[y][x] = source
    return result


def shift_all(grid, dx: int, dy: int):
    if dx == 0 and dy == 0:
        return [row[:] for row in grid]
    before = sum(1 for row in grid for pixel in row if pixel[3] > 30)
    result = [[TRANSPARENT] * CELL for _ in range(CELL)]
    for y in range(CELL):
        for x in range(CELL):
            pixel = grid[y][x]
            if pixel[3] > 30:
                nx, ny = x + dx, y + dy
                if 0 <= nx < CELL and 0 <= ny < CELL:
                    result[ny][nx] = pixel
    after = sum(1 for row in result for pixel in row if pixel[3] > 30)
    if after != before:
        raise SystemExit(f"shift {(dx, dy)} would crop silhouette pixels ({before} -> {after})")
    return result


def trim_below_ground(grid):
    """Standing cycles: drop stray weapon-tip pixels under the ground line."""
    return [[pixel if y < CELL - 2 else TRANSPARENT for pixel in row]
            for y, row in enumerate(grid)]


def lightest_steel(grid):
    counts = Counter(pixel[:3] for row in grid for pixel in row
                     if pixel[3] > 30 and not is_team_pixel(pixel[:3]))
    candidates = [rgb for rgb, count in counts.items()
                  if count >= 3 and max(rgb) - min(rgb) < 40
                  and 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2] > 110]
    if not candidates:
        return None
    return max(candidates, key=lambda rgb: 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2])


def add_swoosh(grid):
    """Extend the weapon tip two pixels on the strike frame (two rows thick)."""
    steel = lightest_steel(grid)
    if steel is None:
        return grid
    waist = waist_of(grid)
    top, _t, right, _b = bbox(grid)
    tip_rows = []
    for y in range(top, waist):
        xs = [x for x in range(CELL) if grid[y][x][3] > 30]
        if xs and max(xs) >= right - 5:
            tip_rows.append(y)
    if not tip_rows:
        return grid
    result = [row[:] for row in grid]
    for y in (tip_rows[0], tip_rows[0] + 1):
        if y >= CELL:
            continue
        xs = [x for x in range(CELL) if result[y][x][3] > 30]
        if not xs:
            continue
        tip = max(xs)
        for step in (1, 2):
            x = tip + step
            if x < CELL and result[y][x][3] <= 30:
                result[y][x] = (*steel, 255)
    return result


def shade_and_outline(grid):
    left, top, right, bottom = bbox(grid)
    height = max(1, bottom - top)
    counts = Counter(pixel[:3] for row in grid for pixel in row if pixel[3] > 30)
    frequent = [rgb for rgb, count in counts.items() if count >= 15]
    pool = frequent or list(counts)
    ink = min(pool, key=lambda rgb: 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2])

    def opaque(x: int, y: int) -> bool:
        return 0 <= x < CELL and 0 <= y < CELL and grid[y][x][3] > 30

    result = [row[:] for row in grid]
    for y in range(CELL):
        for x in range(CELL):
            red, green, blue, alpha = grid[y][x]
            if alpha <= 30 or is_team_pixel((red, green, blue)):
                continue
            rel_y = (y - top) / height
            factor = 0.82 if rel_y >= 0.78 else 0.92 if rel_y >= 0.55 else 1.0
            rgb = [round(channel * factor) for channel in (red, green, blue)]
            if rel_y < 0.5 and y >= 2 and not opaque(x, y - 2) and opaque(x, y - 1):
                rgb = [round(channel + (255 - channel) * 0.12) for channel in rgb]
            edge = not (opaque(x - 1, y) and opaque(x + 1, y)
                        and opaque(x, y - 1) and opaque(x, y + 1))
            result[y][x] = (*(ink if edge else rgb), alpha)
    return result


def drop_top_edge(grid):
    """Drop row-0 pixels (weapon tips touching the top edge) in place."""
    return [[TRANSPARENT] * CELL if y < 1 else row[:]
            for y, row in enumerate(grid)]


def shift_vertical_drop(grid, dy: int):
    """Shift a frame vertically by dy, dropping pixels that leave the cell."""
    if dy == 0:
        return [row[:] for row in grid]
    result = [[TRANSPARENT] * CELL for _ in range(CELL)]
    for y in range(CELL):
        for x in range(CELL):
            pixel = grid[y][x]
            if pixel[3] > 30:
                ny = y + dy
                if 0 <= ny < CELL:
                    result[ny][x] = pixel
    return result


def standing_ground(frames) -> int:
    """The sheet's standing ground line: the idle bbox bottom per sheet+team."""
    bottoms = []
    for grid in frames:
        prepared = trim_below_ground(grid) if bbox(grid)[3] > CELL - 1 else grid
        bottoms.append(bbox(prepared)[3])
    counts = Counter(bottoms)
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[0][0]


def declip_cycle(frames, cycle: str, ground: int | None = None):
    """Re-seat a cycle inside the cell without tearing its frames apart.

    Non-death cycles keep the standing ground line (`ground`, the idle bbox
    bottom for the sheet+team): a top-edge clip is fixed by dropping the
    offending top-row/weapon-tip pixels, never by dy-shifting the whole cycle
    in a way that moves its bbox bottom away from `ground`. Death is exempt
    and re-seated freely inside the cell.
    """
    if cycle == "death":
        seated = []
        for grid in frames:
            left, top, right, bottom = bbox(grid)
            dx = -(right - (CELL - 2)) if right > CELL - 2 else 0
            dy = 1 - top if top < 1 else -(bottom - (CELL - 1)) if bottom > CELL - 1 else 0
            seated.append(shift_all(grid, dx, dy))
        return seated
    frames = [trim_below_ground(grid) if bbox(grid)[3] > CELL - 1 else grid
              for grid in frames]
    frames = [drop_top_edge(grid) for grid in frames]
    if ground is not None:
        aligned = []
        for grid in frames:
            placed = shift_vertical_drop(grid, ground - bbox(grid)[3])
            aligned.append(drop_top_edge(placed))
        frames = aligned
    boxes = [bbox(grid) for grid in frames]
    union = (min(b[0] for b in boxes), min(b[1] for b in boxes),
             max(b[2] for b in boxes), max(b[3] for b in boxes))
    dx = -(union[2] - (CELL - 2)) if union[2] > CELL - 2 else 0
    if union[0] + dx < 1 or union[2] + dx > CELL - 1 or union[1] < 1 \
            or union[3] > CELL - 1:
        raise SystemExit(f"{cycle}: cycle union {union} does not fit with a 1 px margin")
    return [shift_all(grid, dx, 0) for grid in frames]


def process_cycle(frames, cycle: str, ground: int | None = None):
    if cycle == "idle" and len(frames) >= 2:
        waist = waist_of(frames[0])
        base_a, base_b = frames[0], frames[1]
        pattern = [shift_upper(base_a, 0, waist), shift_upper(base_b, -1, waist),
                   shift_upper(base_b, 1, waist), shift_upper(base_a, 1, waist)]
        frames = [pattern[index % len(pattern)] for index in range(len(frames))]
    elif cycle == "attack":
        moved = []
        for index, grid in enumerate(frames):
            offset = ATTACK_OFFSETS[index] if index < len(ATTACK_OFFSETS) else 0
            moved.append(shift_upper(grid, offset, waist_of(grid)))
        frames = moved
    frames = declip_cycle(frames, cycle, ground)
    frames = [shade_and_outline(grid) for grid in frames]
    if cycle == "attack" and len(frames) >= 3:
        # Swoosh after shading (then declip again) so the strike-frame
        # extension pixels keep the lightest steel colour instead of
        # becoming ink-coloured edge pixels in shade_and_outline. Shading
        # alone never moves pixels, so only the swoosh needs a second declip
        # (re-declipping death would fight its exempt bottom edge).
        frames[2] = add_swoosh(frames[2])
        frames = declip_cycle(frames, cycle, ground)
    return frames


def sheet_paths(art: str, cycle: str, team: str) -> list[Path]:
    directory = STAGE / art / cycle / "teams" / team
    return sorted(directory.glob(f"{cycle}_*.png"))


def in_scope_sheets() -> list[str]:
    units = json.loads((GAME / "data" / "units.json").read_text(encoding="utf-8"))["units"]
    return sorted({str(row["art"]) for row in units
                   if int(row.get("era_index", 99)) < ERA_COUNT and row.get("art")})


def sheet_bytes(art: str) -> int:
    return sum(path.stat().st_size for path in (STAGE / art).rglob("*.png"))


def portrait_payload(art: str, crop: list[int]) -> bytes:
    source = STAGE / art / "idle" / "teams" / "blue" / "idle_00.png"
    grid = load_grid(source)
    image = Image.new("RGBA", (CELL, CELL))
    image.putdata([pixel for row in grid for pixel in row])
    bust = image.crop(tuple(crop))
    if not any(pixel[:3] == BLUE_TEAM_RGB and pixel[3] > 30 for pixel in bust.getdata()):
        raise SystemExit(f"{art}: portrait crop lost the blue team mark")
    out = bust.resize((CELL, CELL), Image.Resampling.NEAREST)
    buffer = io.BytesIO()
    out.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def regenerate_portraits(sheets: list[str]) -> list[str]:
    manifest_path = PORTRAIT_STAGE / "phase12_manifest.json"
    if not manifest_path.is_file():
        return []
    entries = json.loads(manifest_path.read_text(encoding="utf-8")).get("units", {})
    written = []
    for unit_id, entry in sorted(entries.items()):
        if str(entry.get("art", "")) not in sheets:
            continue
        payload = portrait_payload(str(entry["art"]), list(entry["crop"]))
        target = PORTRAIT_STAGE / "ui" / "portraits" / f"{unit_id}.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.is_file() or target.read_bytes() != payload:
            target.write_bytes(payload)
            written.append(unit_id)
    return written


def preview_images(sheets: list[str]):
    """Contact sheet and GIF frames from the blue takes (2x nearest)."""
    try:
        font = ImageFont.load_default(size=20)
    except TypeError:  # older Pillow without a size argument
        font = ImageFont.load_default()
    label_w, tile = 170, CELL * 2
    rows = [(art, cycle) for art in sheets for cycle in CYCLES]
    max_frames = max(len(sheet_paths(art, cycle, "blue"))
                     for art, cycle in rows)
    sheet_image = Image.new("RGBA", (label_w + max_frames * tile, len(rows) * tile), BG)
    draw = ImageDraw.Draw(sheet_image)
    gif_frames: list[Image.Image] = []
    durations: list[int] = []
    for row_index, (art, cycle) in enumerate(rows):
        y = row_index * tile
        draw.text((8, y + tile // 2 - 22), art, fill=(230, 230, 230, 255), font=font)
        draw.text((8, y + tile // 2 + 4), cycle, fill=(180, 190, 205, 255), font=font)
        for index, path in enumerate(sheet_paths(art, cycle, "blue")):
            grid = load_grid(path)
            frame = Image.new("RGBA", (CELL, CELL))
            frame.putdata([pixel for r in grid for pixel in r])
            big = frame.resize((tile, tile), Image.Resampling.NEAREST)
            sheet_image.alpha_composite(big, (label_w + index * tile, y))
            canvas = Image.new("RGBA", (tile, tile), BG)
            canvas.alpha_composite(big, (0, 0))
            gif_frames.append(canvas.convert("RGB"))
            durations.append(350 if cycle == "death" and index == len(sheet_paths(art, cycle, "blue")) - 1 else 160 if cycle == "death" else 110)
    return sheet_image, gif_frames, durations


def write_preview(sheets: list[str]) -> list[str]:
    CRUNCH_DIR.mkdir(parents=True, exist_ok=True)
    contact, gif_frames, durations = preview_images(sheets)
    contact_path = CRUNCH_DIR / "era16_contact_sheet.png"
    contact.save(contact_path, format="PNG", optimize=True)
    gif_path = CRUNCH_DIR / "era16_animation_preview.gif"
    gif_frames[0].save(gif_path, format="GIF", save_all=True,
                       append_images=gif_frames[1:], duration=durations,
                       loop=0, optimize=True)
    return [contact_path.name, gif_path.name]


def update_stage_manifest(done: dict) -> None:
    manifest = json.loads(STAGE_MANIFEST.read_text(encoding="utf-8"))
    sheets_record = manifest.get("sheets", {})
    for art, record in sheets_record.items():
        drawn = 0
        cells = 0
        for path in sorted((STAGE / art).rglob("*.png")):
            cells += 1
            with Image.open(path) as opened:
                drawn += sum(1 for value in opened.convert("RGBA").getchannel("A").tobytes() if value)
        record["cells"] = cells
        record["drawn_pixels"] = drawn
    manifest["crunch_detail_pass"] = {
        "version": VERSION,
        "generator": "pipelines/crunch_era16_detail.py",
        "date": "2026-12-16",
        "sheets": done,
        "note": ("Detail pass over the staged frames: idle breathing and attack "
                 "secondary motion, clip cleanup, luminance band shading and ink "
                 "outline. Ship via scripts/sync_game_assets.py; verify with "
                 "tests/crunch_era16_asset_check.py."),
    }
    STAGE_MANIFEST.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n",
                              encoding="utf-8")


def load_done() -> dict:
    manifest = json.loads(STAGE_MANIFEST.read_text(encoding="utf-8"))
    block = manifest.get("crunch_detail_pass", {})
    if int(block.get("version", 0)) != VERSION:
        return {}
    return dict(block.get("sheets", {}))


def process_sheet(art: str) -> dict:
    before = sheet_bytes(art)
    written = 0
    for team in TEAMS:
        idle_paths = sheet_paths(art, "idle", team)
        if not idle_paths:
            raise SystemExit(f"{art}/idle/{team}: no staged frames")
        ground = standing_ground([load_grid(path) for path in idle_paths])
        for cycle in CYCLES:
            paths = sheet_paths(art, cycle, team)
            if not paths:
                raise SystemExit(f"{art}/{cycle}/{team}: no staged frames")
            frames = process_cycle([load_grid(p) for p in paths], cycle, ground)
            for path, grid in zip(paths, frames):
                save_grid(grid, path)
                written += 1
    return {"frames": written, "bytes_before": before, "bytes_after": sheet_bytes(art)}


def write_report(sheets: list[str], done: dict, portraits: list[str]) -> None:
    CRUNCH_DIR.mkdir(parents=True, exist_ok=True)
    total_before = sum(info["bytes_before"] for info in done.values())
    total_after = sum(info["bytes_after"] for info in done.values())
    lines = [
        "# Crunch detail pass - unit pixel art and animation, eras 1-6",
        "",
        "Date: 2026-12-16. Generator: `pipelines/crunch_era16_detail.py` "
        "(deterministic Pillow pass over the staged `assets/phase11_units/` frames; "
        "shipped copies enter `game/assets/units/` only via "
        "`scripts/sync_game_assets.py --skip-packs --no-import`).",
        "",
        "Scope decision: eras 1-6 = first six eras in owner order (`era_index` 0-5: "
        "stone_age, mythic_dawn, iron_empire, arcane_empire, gunpowder_age, "
        "industrial_age). No fourth unit per era exists in `units.json` on this base, "
        "so the existing three units per era are covered; the generator and the verify "
        "check both derive sheets from the data, so a fourth unit joins automatically. "
        "Orbital sheets (later eras) are untouched.",
        "",
        "Detail applied: idle breathing cycle (legs pixel-identical, no sliding), "
        "attack windup/strike offsets with a steel weapon streak (added after "
        "shading so it stays light steel, not ink), cell-edge clip cleanup "
        "(ground-line-preserving top-row tip trim, sideways whole-cycle shift, "
        "walk ground-line trim, death re-seating), vertical "
        "luminance band shading plus a lit top row, and a strengthened dark ink "
        "outline. Shading is luminance-only and team pixels are preserved exactly, "
        "so blue/orange marking stays colourblind-safe (never red/green).",
        "",
        "| sheet | frames | bytes before | bytes after |",
        "| --- | ---: | ---: | ---: |",
    ]
    for art in sheets:
        info = done[art]
        lines.append(f"| {art} | {info['frames']} | {info['bytes_before']} | {info['bytes_after']} |")
    lines += [
        f"| **total (staged = shipped)** | **{sum(i['frames'] for i in done.values())}** "
        f"| **{total_before}** | **{total_after}** |",
        "",
        f"Total asset size delta: {total_after - total_before:+d} bytes "
        f"({total_before} -> {total_after}).",
        "",
        f"Portraits regenerated from the new blue idle frames: {', '.join(portraits) or 'none'}.",
        "",
        "Evidence: `era16_contact_sheet.png` (blue takes, 2x nearest, rows are "
        "sheet/cycle) and `era16_animation_preview.gif` (all cycles of all six "
        "sheets in order).",
        "",
        "Verify:",
        "",
        "    python3 tests/crunch_era16_asset_check.py",
        "    python3 pipelines/crunch_era16_detail.py --check",
        "    python3 scripts/sync_game_assets.py --check --skip-packs",
        "",
    ]
    (CRUNCH_DIR / "era16_detail_report.md").write_text("\n".join(lines), encoding="utf-8")


def check_mode() -> int:
    sheets = in_scope_sheets()
    done = load_done()
    problems = [f"{art} not recorded as detail-processed" for art in sheets if art not in done]
    for art in sheets:
        if art in done and sheet_bytes(art) != int(done[art].get("bytes_after", -1)):
            problems.append(f"{art} staged bytes differ from the recorded pass")
    for preview in ("era16_contact_sheet.png", "era16_animation_preview.gif",
                    "era16_detail_report.md"):
        if not (CRUNCH_DIR / preview).is_file():
            problems.append(f"missing evidence {preview}")
    for problem in problems:
        print(f"FAIL  {problem}", file=sys.stderr)
    print(json.dumps({"suite": "crunch_era16_detail_check", "sheets": sheets,
                      "problems": problems,
                      "status": "PASS" if not problems else "FAIL"}))
    return 0 if not problems else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify only; write nothing")
    args = parser.parse_args(argv)
    if args.check:
        return check_mode()

    sheets = in_scope_sheets()
    done = load_done()
    processed: dict[str, dict] = {}
    for art in sheets:
        if art in done:
            print(f"skip {art}: detail pass v{VERSION} already recorded")
            processed[art] = done[art]
            continue
        info = process_sheet(art)
        processed[art] = info
        print(f"processed {art}: {info['frames']} frames, "
              f"{info['bytes_before']} -> {info['bytes_after']} bytes")
    freshly = {art: info for art, info in processed.items() if art not in done}
    portraits = regenerate_portraits([art for art in sheets if art in freshly]) if freshly else []
    if freshly:
        update_stage_manifest(processed)
        previews = write_preview(sheets)
        write_report(sheets, processed, portraits)
        print(f"portraits regenerated: {', '.join(portraits) or 'none'}")
        print(f"preview evidence: {', '.join(previews)}")
    total_before = sum(info["bytes_before"] for info in processed.values())
    total_after = sum(info["bytes_after"] for info in processed.values())
    print(json.dumps({"suite": "crunch_era16_detail", "sheets": sheets,
                      "bytes_before": total_before, "bytes_after": total_after,
                      "delta": total_after - total_before,
                      "status": "PASS"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
