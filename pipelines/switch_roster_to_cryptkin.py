"""One-off: switch the roster to the curated CC0 art and drop the legacy unit tree.

Run once, before pipelines/clean_unit_frames.py and scripts/sync_game_assets.py.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipelines"))

from import_cryptkin_units import (  # noqa: E402
    CYCLES, ROLE, SOURCE, TEAMS, art_ids, build_frame, frames_for,
)

from PIL import Image  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
UNITS_JSON = ROOT / "game" / "data" / "units.json"
PACK = ROOT / "assets" / "packs" / "cryptkin"
PORTRAITS = ROOT / "assets" / "generated" / "phase05" / "portraits"
LEGACY = [
    "classical_spearman", "futuristic_heavy", "futuristic_scout", "industrial_grenadier",
    "industrial_rifle", "medieval_archer", "medieval_armored", "medieval_crossbow",
    "medieval_knight", "prehistoric_hunter", "prehistoric_melee", "prehistoric_ranged",
]


def rewrite_roster() -> None:
    """Point every unit at the art set its era and role now own."""
    payload = json.loads(UNITS_JSON.read_text(encoding="utf-8"))
    by_unit = {entry["unit"]: entry for entry in art_ids()}
    for row in payload["units"]:
        entry = by_unit[row["id"]]
        row["art"] = entry["art"]
    UNITS_JSON.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    print("roster: %d units now use %d art sets" % (
        len(payload["units"]), len({row["art"] for row in payload["units"]})))


def write_pack() -> None:
    """The intake gate's manifest for this pack."""
    manifest = {
        "id": "cryptkin",
        "kind": "units",
        "source": (
            "callmenath, 'Cryptkin Free' 16x16 character pack (idle, walk, attack, hurt, "
            "death; every frame faces right), https://opengameart.org/content/"
            "cryptkin-free-animated-16x16-knight-and-slime; normalised by "
            "pipelines/import_cryptkin_units.py"),
        "licence": "CC0-1.0",
        "facing": "right",
        "canvas": [256, 256],
        "anchor": {"x": "centre", "y": "bottom"},
        "author": "callmenath",
        "attribution": "Cryptkin Free by callmenath (CC0 1.0). Credit appreciated, not required.",
        "notes": (
            "Integer nearest-neighbour scaling, binary alpha, luminance-preserving team "
            "colourising, feet anchored on row 254, body centred on column 128. Role to "
            "drawing: melee and ranged are the knight at two scales, siege (Heavy) is the "
            "slime."),
    }
    (PACK / "pack.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print("pack.json written")


def write_portraits() -> None:
    """One 64 px portrait per unit, drawn from the pack's own idle frame at 4x."""
    PORTRAITS.mkdir(parents=True, exist_ok=True)
    removed = 0
    for stale in sorted(PORTRAITS.glob("portrait_*.png")):
        if stale.stem[len("portrait_"):] in LEGACY:
            stale.unlink()
            removed += 1
    for entry in art_ids():
        role = ROLE[entry["role"]]
        source = frames_for(role["drawing"], "idle")[0]
        frame = build_frame(source, entry["era"], "blue", 4, entry["role"])
        box = frame.getbbox()
        crop = frame.crop(box)
        canvas = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        offset_x = int(round(32 - crop.width / 2.0))
        offset_y = 64 - crop.height
        canvas.paste(crop, (offset_x, offset_y))
        canvas.save(PORTRAITS / ("portrait_%s.png" % entry["unit"]), optimize=True)
    print("portraits: 9 written, %d legacy removed" % removed)


def drop_legacy() -> None:
    """Remove the legacy unit tree from the raw and the cleaned deliveries."""
    for base in ("assets/phase03", "assets/phase03_clean"):
        for name in LEGACY:
            directory = ROOT / base / name
            if directory.is_dir():
                subprocess.run(["git", "rm", "-r", "-q", "--cached", str(directory.relative_to(ROOT))],
                               cwd=ROOT, check=False)
                shutil.rmtree(directory, ignore_errors=True)
                print("removed %s/%s" % (base, name))
    backup = ROOT / "reports" / "_wp4" / "legacy_untracked_units"
    backup.mkdir(parents=True, exist_ok=True)
    for name in ("mythic_archer", "mythic_guard", "mythic_minotaur"):
        source = ROOT / "game" / "assets" / "units" / name
        if source.is_dir() and not (backup / name).is_dir():
            shutil.copytree(source, backup / name)
            print("backed up untracked game/assets/units/%s to %s"
                  % (name, backup.relative_to(ROOT)))


def main() -> int:
    rewrite_roster()
    write_pack()
    write_portraits()
    drop_legacy()
    print("cycles per team:", CYCLES, "teams:", TEAMS, "source:", SOURCE.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
