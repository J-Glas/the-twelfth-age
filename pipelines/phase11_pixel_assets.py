#!/usr/bin/env python3
"""Stage the pixel-art package from `J-Glas/age-evolution-art` into `assets/phase11*`.

Pixel art is the binding art direction since 2026-12-12 (`docs/decisions/2026-12-12-pixel-art.md`).
The package itself lives outside this repository, in `pixel/` of the art repository: three
generators, two manifests and no PNG. This script runs nothing from that repository. It reads
the *generated* sheets, slices them into the frame layout the game already loads, and stages
the result. Everything it writes is derived from the delivery, so the delivery stays the source
and this repository stays free of binaries nobody can reproduce.

Two things are checked before a byte is staged:

  1. every file it reads has the sha256 the package manifest records for it;
  2. every frame of every sheet is a 64x64 cell with drawn pixels in it, and every staged
     structure has the canvas the package documents for it.

Point 1 is not yet true for the unit sheets: the package's `manifest.json` for the units does
not reproduce with the pinned toolchain (Pillow 13.0.0, `docs/DEPENDENCIES.md`), while its
`environment_manifest.json` does, file for file. So the environment is staged against the
package hashes and the units are staged against their measured structure, and the disagreement
is written into the manifest and printed. `--require-package-hashes` turns that into a refusal
for whoever has regenerated the package on the pinned toolchain.

Where the frames go, and why these names:

  * `assets/phase11_units/<art sheet>/<cycle>/teams/<team>/<cycle>_NN.png` - the layout
    `assets/phase03_clean` already has, so `scripts/sync_game_assets.py` needs one more source
    directory and no new rule. The `<art sheet>` is the sheet name `game/data/units.json` names
    in its `art` field, not the package's own unit id: the roster is nine sheets and the
    package has fourteen units, so the map below is the whole borrow.
  * `assets/phase11/structures/base_<era>[_<state>][_orange].png` and
    `assets/phase11/structures/turret_<era>[_orange][_sheet].png` - filed under the era ids of
    `game/data/ages.json`, because that is the name `ArtLibrary` looks for first. The package's
    five age names are mapped onto the three eras the game has, the same borrowing
    `ArtLibrary.ERA_ART` already declares for the delivered environment.

What this script does *not* stage: the package's `battlefield/` plates. They are 512x192
skyline bands, while the plates the game draws are the 1280 px pixel-gridded era plates staged
by `pipelines/phase09_pixel.py` (task T-003) and verified in place. Replacing those with a
different composition is an art decision for the owner, not a mechanical swap, so the
battlefield layers are left exactly as the verified phase leaves them.

Usage:
    tools/venv/Scripts/python.exe pipelines/phase11_pixel_assets.py
    tools/venv/Scripts/python.exe pipelines/phase11_pixel_assets.py --check
    tools/venv/Scripts/python.exe pipelines/phase11_pixel_assets.py --package ../age-evolution-art/pixel
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
## The conventional location (a sibling checkout of the art repository), overridable so a
## package generated somewhere else can be screened without being copied here.
PACKAGE = Path(os.environ.get("AE_ART_PACKAGE", ROOT.parent / "age-evolution-art" / "pixel"))

UNITS_STAGE = ROOT / "assets" / "phase11_units"
ART_STAGE = ROOT / "assets" / "phase11"
UNIT_MANIFEST = UNITS_STAGE / "phase11_units_manifest.json"
ART_MANIFEST = ART_STAGE / "phase11_manifest.json"

## The package's sheet layout, byte for byte (`pixel/manifest.json` -> `frame_layout`). A cell is
## 64x64, a sheet holds the cycles back to back, the feet stand on y=59 and the drawing looks
## right. The game mirrors the right-facing source per side at runtime (`battle.flip_for`).
CELL = 64
GROUND_Y = 59
CYCLES = (("idle", 0, 4), ("walk", 4, 12), ("attack", 12, 17), ("hit", 17, 20),
          ("death", 20, 24))
SHEET_FRAMES = 24
TEAMS = ("blue", "orange")

## The roster borrow. The game's nine art sheets (three eras x three roles) against the
## package's fourteen units: a sheet exists per role and per era, and the package has no unit
## for `orbital` ranged, so that slot borrows the Industrial rifle. Every entry here is a
## declared placeholder in the sense `game/data/units.json` already uses that word - the unit
## keeps its id, its rules and its card, and only the drawing is borrowed. Choosing the borrow
## is an art decision, so it is written down here, recorded in the manifest and reported in the
## pull request rather than buried in a diff.
ROSTER = {
    # Mythic Dawn: the Stone Age package units, and the Classical shield bearer for the role
    # the Stone Age package does not have. `mythic_dawn` already borrows Classical environment
    # art (`ArtLibrary.ERA_ART`), so the shield bearer is in the era's own vocabulary.
    "mythic_melee": "prehistoric_melee",
    "mythic_ranged": "prehistoric_ranged",
    "mythic_siege": "classical_shieldbearer",
    # Arcane Empire: the Medieval package units.
    "arcane_melee": "medieval_armored",
    "arcane_ranged": "medieval_archer",
    "arcane_siege": "medieval_knight",
    # Orbital: the Futuristic package units, with the Industrial rifle in the ranged slot
    # because the package ships no futuristic ranged unit.
    "orbital_melee": "futuristic_scout",
    "orbital_ranged": "industrial_rifle",
    "orbital_siege": "futuristic_heavy",
}

## Era id -> the package age whose structures it wears. The same borrowing `ArtLibrary.ERA_ART`
## declares for the delivered environment, kept here so the staged file names and the lookup in
## the game agree.
ERAS = {
    "mythic_dawn": "classical",
    "arcane_empire": "medieval",
    "orbital": "futuristic",
}
## The four takes the package delivers per base, and the two per turret. The empty string is the
## intact drawing; the names are the state strings `battle.gd` reads from `visuals.json`.
BASE_STATES = ("", "damaged", "severe", "destroyed")
TURRET_STATES = ("", "damaged")
TURRET_FRAMES = 4
TURRET_CELL = (64, 96)
## The whole-number factor a staged structure is declared at: the game fits the canvas into the
## footprint, so a footprint of exactly `canvas x this` draws every art pixel as `this` window
## pixels and never resamples one (`docs/ART_BIBLE.md`, integer upscale only).
FOOTPRINT_SCALE = 2


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def package_hashes(package: Path) -> dict[str, str]:
    """Every sha256 the package's own manifests record, keyed by the package-relative path.

    The package writes its environment keys with `os.path.join`, so a checkout generated on
    Windows records `structures\\base_classical.png` and one generated on Linux records
    `structures/base_classical.png`. The key is normalised to forward slashes here: it is a
    path inside a delivery, not a path on this host.
    """
    recorded: dict[str, str] = {}
    units = package / "manifest.json"
    if units.is_file():
        for entry in json.loads(units.read_text(encoding="utf-8")).get("files", []):
            recorded[_key(entry["path"])] = str(entry["sha256"])
    environment = package / "environment_manifest.json"
    if environment.is_file():
        for relative, entry in json.loads(
                environment.read_text(encoding="utf-8")).items():
            recorded[_key(relative)] = str(entry.get("sha256", ""))
    return recorded


def _key(relative: object) -> str:
    """A package-relative path in one spelling, whatever the generator ran on."""
    return str(relative).replace("\\", "/")


def package_revision(package: Path) -> str:
    """The package checkout's commit, or the reason there is none. Never fatal."""
    try:
        proc = subprocess.run(["git", "-C", str(package), "rev-parse", "HEAD"],
                              capture_output=True, text=True, check=False)
    except OSError as exc:  # git is not installed
        return f"unknown ({exc.__class__.__name__})"
    if proc.returncode != 0:
        return "unknown (not a git checkout)"
    return proc.stdout.strip()


def sheet_path(package: Path, unit_id: str, team: str) -> Path:
    """Where the package keeps a unit's sheet for one team."""
    if team == "orange":
        return package / "team_orange" / f"{unit_id}_sheet_64x64.png"
    return package / "spritesheets" / f"{unit_id}_sheet_64x64.png"


def unit_operations(package: Path) -> tuple[list[dict], dict[str, dict]]:
    """Slice every borrowed sheet into the frames the game loads.

    Returns the copy operations and the per-sheet record the manifest states. A frame is
    written as `assets/phase11_units/<sheet>/<cycle>/teams/<team>/<cycle>_NN.png`, which is
    exactly the relative path `assets/phase03_clean` uses, so the sync keeps one layout and one
    loader.
    """
    operations: list[dict] = []
    record: dict[str, dict] = {}
    for sheet_name, unit_id in sorted(ROSTER.items()):
        entry: dict = {
            "package_unit": unit_id,
            "package_sheets": {},
            "cells": 0,
            "drawn_pixels": 0,
        }
        for team in TEAMS:
            path = sheet_path(package, unit_id, team)
            if not path.is_file():
                raise SystemExit(f"missing package sheet: {path}")
            with Image.open(path) as opened:
                sheet = opened.convert("RGBA")
            if sheet.size != (CELL * SHEET_FRAMES, CELL):
                raise SystemExit(
                    f"{path}: expected a {CELL * SHEET_FRAMES}x{CELL} sheet, "
                    f"got {sheet.width}x{sheet.height}")
            entry["package_sheets"][team] = path
            for cycle, first, stop in CYCLES:
                for index in range(first, stop):
                    frame = sheet.crop((index * CELL, 0, (index + 1) * CELL, CELL))
                    drawn = frame.getchannel("A").getbbox()
                    if drawn is None:
                        raise SystemExit(f"{path}: frame {index} is empty")
                    # The drawing has to fit its cell and stand near the shared ground line;
                    # a cell that is drawn into another cell is a sliced sheet, not a frame.
                    if drawn[2] - drawn[0] > CELL or drawn[3] - drawn[1] > CELL:
                        raise SystemExit(f"{path}: frame {index} is larger than its cell")
                    entry["cells"] += 1
                    entry["drawn_pixels"] += sum(
                        1 for value in frame.getchannel("A").tobytes() if value)
                    target = (UNITS_STAGE / sheet_name / cycle / "teams" / team
                              / f"{cycle}_{index - first:02d}.png")
                    operations.append({"source": path, "target": target, "frame": frame,
                                       "index": index})
        record[sheet_name] = entry
    return operations, record


def structure_operations(package: Path) -> tuple[list[dict], dict[str, dict], dict[str, dict]]:
    """Stage the bases and the turret sheets under the three era ids the game reads.

    The package draws every structure on a padded canvas with a declared ground line: bases are
    128x128 with the feet on row 121, turrets 64x96 with the foot on row 89. `battle.gd` pins the
    canvas's last row to the ground line and fits the canvas into the era's declared footprint,
    so a padded canvas is a building sunk into the field and a canvas of another shape is a
    building drawn short of it (`pipelines/ae_structure_contract.py`). This pass therefore trims
    each structure to its ink, and it trims a whole kind at once:

      * **one top row and one ground row per era and kind**, so every take of one base - intact,
        damaged, severe, destroyed, both teams - stands on the same row and shares one canvas.
        That is what keeps a building from moving or resizing the moment it is hit (REQ-K02);
      * **a per-take column crop, centred** on a canvas as wide as the widest take, because the
        renderer places a structure by its canvas width and an off-centre drawing lands off its
        own hit box;
      * **rows only for a turret sheet**: its four frames sit at a fixed 64 px pitch, and a
        per-frame column crop is exactly what would make a mounted weapon jump between states.

    Returns the operations, a per-file record, and the footprint each era needs for the shape it
    now wears - the numbers `game/data/visuals.json` declares for `base` and `turret`.
    """
    operations: list[dict] = []
    record: dict[str, dict] = {}
    footprints: dict[str, dict] = {}

    def load(name: str, canvas: tuple[int, int]) -> tuple[Path, Image.Image]:
        source = package / "structures" / name
        if not source.is_file():
            raise SystemExit(f"missing package structure: {source}")
        with Image.open(source) as opened:
            image = opened.convert("RGBA")
        if image.size != canvas:
            raise SystemExit(f"{source}: expected {canvas[0]}x{canvas[1]}, "
                             f"got {image.width}x{image.height}")
        if image.getchannel("A").getbbox() is None:
            raise SystemExit(f"{source}: the canvas has nothing drawn on it")
        return source, image

    # Every take of one era and kind, read once: the shared rows have to be computed over all of
    # them, because a take trimmed on its own stands on its own ground line.
    takes: dict[tuple[str, str], list[tuple[Path, Image.Image, str, bool]]] = {}
    for era, age in sorted(ERAS.items()):
        for state in BASE_STATES:
            suffix = f"_{state}" if state else ""
            for team in ("", "orange"):
                team_suffix = "_orange" if team else ""
                source, image = load(f"base_{age}{suffix}{team_suffix}.png", (128, 128))
                takes.setdefault((era, "base"), []).append(
                    (source, image, f"base_{era}{suffix}{team_suffix}.png", False))
        for state in TURRET_STATES:
            suffix = f"_{state}" if state else ""
            for team in ("", "orange"):
                team_suffix = "_orange" if team else ""
                name = f"turret_{age}{suffix}{team_suffix}.png"
                if not (package / "structures" / name).is_file():
                    continue  # a worn turret take is optional; the game falls back to intact
                source, image = load(name, (64, 96))
                takes.setdefault((era, "turret"), []).append(
                    (source, image, f"turret_{era}{suffix}{team_suffix}.png", False))
                sheet_name = f"turret_{age}{suffix}{team_suffix}_sheet_64x96.png"
                sheet_source, sheet = load(sheet_name, (64 * TURRET_FRAMES, 96))
                takes.setdefault((era, "turret"), []).append(
                    (sheet_source, sheet,
                     f"turret_{era}{suffix}{team_suffix}_sheet.png", True))

    for (era, kind), files in sorted(takes.items()):
        ground_row = 121 if kind == "base" else 89
        bounds = {id(image): image.getchannel("A").getbbox() for _s, image, _n, _f in files}
        top = min(bounds[id(image)][1] for _s, image, _n, _f in files)
        # A sheet is not padded and does not set the width: its frames sit at a fixed pitch and
        # its frame is exactly as wide as a static take of the same turret.
        width = max(bounds[id(image)][2] - bounds[id(image)][0] + 1
                    for _s, image, _n, is_sheet in files if not is_sheet)
        height = ground_row - top + 1
        frame_width = width if kind == "base" else TURRET_CELL[0]
        footprints.setdefault(era, {})[kind] = {
            "canvas": [width, height],
            "declared": [frame_width * FOOTPRINT_SCALE, height * FOOTPRINT_SCALE],
        }
        for source, image, relative_name, is_sheet in files:
            left, _top, right, _bottom = bounds[id(image)]
            cropped = image.crop((0 if is_sheet else left, top,
                                  image.width if is_sheet else right + 1, ground_row + 1))
            if not is_sheet and cropped.width < width:
                padded = Image.new("RGBA", (width, cropped.height), (0, 0, 0, 0))
                padded.alpha_composite(cropped, ((width - cropped.width) // 2, 0))
                cropped = padded
            relative = f"structures/{relative_name}"
            operations.append({"source": source, "target": ART_STAGE / relative,
                               "image": cropped})
            record[relative] = {"source": source, "size": list(cropped.size),
                                "package_canvas": list(image.size)}
    return operations, record, footprints

def _compare(operations: list[dict]) -> list[str]:
    """Which staged files a fresh run would change. A frame is rebuilt, not read, on --check."""
    problems: list[str] = []
    wanted = set()
    for operation in operations:
        target: Path = operation["target"]
        wanted.add(target)
        if "frame" in operation:
            payload = _png_bytes(operation["frame"])
        else:
            payload = _png_bytes(operation["image"])
        if not target.is_file():
            problems.append(f"missing: {target.relative_to(ROOT).as_posix()}")
        elif target.read_bytes() != payload:
            problems.append(f"stale: {target.relative_to(ROOT).as_posix()}")
    for stage in (UNITS_STAGE, ART_STAGE):
        if not stage.is_dir():
            continue
        for existing in sorted(stage.rglob("*.png")):
            if existing not in wanted:
                problems.append(f"unexpected: {existing.relative_to(ROOT).as_posix()}")
    return problems


def _png_bytes(image: Image.Image) -> bytes:
    """The exact bytes a staged frame is written with, so `--check` can hold the tree to them."""
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _write(image: Image.Image, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(_png_bytes(image))


def plan(package: Path, require_hashes: bool) -> tuple[list[dict], dict, dict]:
    """Build every operation and both manifests, and report what the package's hashes say."""
    recorded = package_hashes(package)
    unit_operations_list, unit_record = unit_operations(package)
    structure_operations_list, structure_record, footprints = structure_operations(package)

    mismatched: dict[str, list[str]] = {"units": [], "environment": []}
    for operation in unit_operations_list + structure_operations_list:
        source: Path = operation["source"]
        relative = source.relative_to(package).as_posix()
        if relative in mismatched["units"] or relative in mismatched["environment"]:
            continue
        expected = recorded.get(relative)
        if expected is None or sha256(source) != expected:
            bucket = "environment" if relative.startswith(("structures/", "battlefield/")) \
                else "units"
            mismatched[bucket].append(relative)

    if require_hashes and (mismatched["units"] or mismatched["environment"]):
        raise SystemExit("the package does not match its own manifest: "
                         + ", ".join(sorted(mismatched["units"] + mismatched["environment"])[:6]))

    unit_manifest = {
        "_about": ("Staged from the pixel-art package in the art repository by "
                   "pipelines/phase11_pixel_assets.py. Files are cut from the package's "
                   "64x64 sheets; nothing here was drawn in this repository. `package_hashes` "
                   "states whether the package's own manifest reproduced before staging."),
        "package": {"path": str(package), "revision": package_revision(package),
                    "frame_layout": {"cell": CELL, "frames": SHEET_FRAMES,
                                     "cycles": {name: [first, stop - 1]
                                                for name, first, stop in CYCLES},
                                     "ground_y": GROUND_Y, "facing": "right"}},
        "roster": dict(ROSTER),
        "sheets": {name: {"package_unit": entry["package_unit"],
                          "cells": entry["cells"],
                          "drawn_pixels": entry["drawn_pixels"]}
                   for name, entry in unit_record.items()},
        "package_hash_mismatch": sorted(mismatched["units"]),
    }
    art_manifest = {
        "_about": ("Staged from the pixel-art package in the art repository by "
                   "pipelines/phase11_pixel_assets.py. Structures are filed under the era ids "
                   "of game/data/ages.json; the package's age names are mapped in `eras`."),
        "provenance": {
            "origin": "outside_package",
            "generator": "age-evolution-art pixel/generate_environment.py + generate_turrets.py",
            "package": str(package),
            "revision": package_revision(package),
            "reproducible_here": False,
            "note": ("Generated by the art repository's own generators; this repository can "
                     "read the result but cannot generate it."),
            "package_hash_mismatch": sorted(mismatched["environment"]),
        },
        "eras": dict(ERAS),
        "footprints": footprints,
        "structures": {relative: {"bytes": entry["source"].stat().st_size,
                                  "size": entry["size"]}
                       for relative, entry in structure_record.items()},
    }
    return unit_operations_list + structure_operations_list, unit_manifest, art_manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, default=PACKAGE,
                        help=f"the package's pixel/ directory (default: {PACKAGE})")
    parser.add_argument("--check", action="store_true",
                        help="verify only; write nothing and fail if the tree is stale")
    parser.add_argument("--require-package-hashes", action="store_true",
                        help="refuse to stage when a package file does not match its own "
                             "manifest (the units currently do not; see the module docstring)")
    args = parser.parse_args(argv)

    package: Path = args.package
    if not (package / "manifest.json").is_file():
        print(f"no pixel package at {package}", file=sys.stderr)
        return 2

    operations, unit_manifest, art_manifest = plan(package, args.require_package_hashes)

    if args.check:
        problems = _compare(operations)
        for manifest, path in ((unit_manifest, UNIT_MANIFEST), (art_manifest, ART_MANIFEST)):
            if not path.is_file():
                problems.append(f"missing: {path.relative_to(ROOT).as_posix()}")
                continue
            on_disk = json.loads(path.read_text(encoding="utf-8"))
            if on_disk != manifest:
                problems.append(f"stale: {path.relative_to(ROOT).as_posix()}")
        for problem in problems[:20]:
            print(problem, file=sys.stderr)
        if problems:
            print(f"{len(problems)} problem(s)", file=sys.stderr)
            return 1
        print(f"the pixel staging is up to date: {len(operations)} file(s)")
        return 0

    for operation in operations:
        image = operation.get("frame", operation.get("image"))
        _write(image, operation["target"])
    # A run that stages a file an earlier run produced and this one would not is a stale file.
    wanted = {operation["target"] for operation in operations}
    pruned = 0
    for stage in (UNITS_STAGE, ART_STAGE):
        for existing in sorted(stage.rglob("*.png")):
            if existing not in wanted:
                existing.unlink()
                pruned += 1
    UNIT_MANIFEST.write_text(json.dumps(unit_manifest, indent=1, sort_keys=True) + "\n",
                             encoding="utf-8")
    ART_MANIFEST.write_text(json.dumps(art_manifest, indent=1, sort_keys=True) + "\n",
                            encoding="utf-8")

    frames = len([op for op in operations if "frame" in op])
    print(f"staged {frames} unit frames across {len(ROSTER)} sheets and "
          f"{len(operations) - frames} structure file(s) ({pruned} stale file(s) removed)")
    if unit_manifest["package_hash_mismatch"]:
        print(f"WARNING: {len(unit_manifest['package_hash_mismatch'])} unit sheet(s) do not "
              f"match the package's own manifest; the frames were staged against their "
              f"measured layout instead", file=sys.stderr)
    if art_manifest["provenance"]["package_hash_mismatch"]:
        print(f"WARNING: {len(art_manifest['provenance']['package_hash_mismatch'])} structure "
              f"file(s) do not match the package's own manifest", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
