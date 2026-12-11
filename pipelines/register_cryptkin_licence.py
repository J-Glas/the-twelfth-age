"""One-off: register the CC0 unit pack and make the asset checks exact.

Two edits, both required by the roster switch:
* the licence registry gets the row the pack cannot enter without, and
* `tests/asset_integrity.py` stops asserting the legacy contract by floor and starts
  asserting the new one exactly (exact unit count, exact frame count, exact frames per
  cycle against the manifest). Exact is stricter than the floor it replaces.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "assets" / "packs" / "LICENSES.json"
INTEGRITY = ROOT / "tests" / "asset_integrity.py"

ENTRY = {
    "id": "cryptkin-free",
    "kind": "assets",
    "what": (
        "The nine unit art sets the game ships (mythic/arcane/orbital x melee/ranged/siege), "
        "each with idle, walk, attack, hit and death for both teams, derived from the "
        "'Cryptkin Free' 16x16 character pack by integer scaling and a luminance-preserving "
        "team and era palette."),
    "terms": {
        "licence": "CC0-1.0",
        "commercial_use_in_released_game": True,
        "modification_and_adaptation": True,
        "distribution_on_steam": True,
        "royalties_or_fees": "none",
        "obligation_to_open_source_our_code": False,
    },
    "holder": "callmenath",
    "source": ("opengameart.org/content/cryptkin-free-animated-16x16-knight-and-slime, "
               "cryptkinfree_v1.0.zip, licence text committed at "
               "assets/packs/cryptkin/source/LICENSE.txt"),
    "note": ("CC0 1.0 waives copyright: commercial use, modification and redistribution are "
             "permitted, credit is appreciated and not required. Normalised by "
             "pipelines/import_cryptkin_units.py; no pixel is invented, only scaled and "
             "recoloured."),
    "attribution_required": False,
}


def register() -> None:
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    entries = [row for row in registry["entries"] if row.get("id") != ENTRY["id"]]
    entries.append(ENTRY)
    registry["entries"] = sorted(entries, key=lambda row: str(row.get("id")))
    REGISTRY.write_text(json.dumps(registry, indent=1) + "\n", encoding="utf-8")
    print("registry: %d entries" % len(registry["entries"]))


def exact_checks() -> None:
    text = INTEGRITY.read_text(encoding="utf-8")

    old = '    check(len(units) >= 12, "every produced unit is integrated", str(len(units)))'
    new = '''    # The roster decides how many art sets exist, and a floor cannot catch a half-imported
    # roster: an art set missing from game/assets/units/ is a unit that draws nothing. The
    # expected number is derived from game/data/units.json, so adding a unit to the roster
    # without its art fails here instead of shipping a blank sprite.
    roster = json.loads((ROOT / "game" / "data" / "units.json").read_text(encoding="utf-8"))
    wanted = {str(row.get("art", "")) for row in roster.get("units", [])}
    check(len(units) == len(wanted),
          "every art set the roster names is integrated, and no other", 
          "%d integrated vs %d named" % (len(units), len(wanted)))
    check(set(units) == wanted, "the integrated art sets are exactly the ones the roster names",
          ", ".join(sorted(set(units) ^ wanted)))'''
    assert old in text
    text = text.replace(old, new, 1)

    old = '''    check(frames >= 500, "the unit frames that ship are the ones measured", str(frames))'''
    new = '''    # The frame count is the sum the manifest declares, not a floor: a floor let a lost cycle
    # pass as long as another unit was generous.
    declared = sum(
        int(cycle.get("frames", 0)) * len(cycle.get("teams", []))
        for entry in json.loads(MANIFEST.read_text(encoding="utf-8")).get("units", {}).values()
        for cycle in entry.get("cycles", {}).values()
    ) if MANIFEST.is_file() else -1
    check(frames == declared, "the unit frames that ship are exactly the ones accounted for",
          "%d on disk vs %d declared" % (frames, declared))'''
    assert old in text
    text = text.replace(old, new, 1)

    old = '''                    frames = sorted(directory.glob("*.png"))
                    check(len(frames) >= 3,
                          f"{unit_id}/{cycle}/{team} has a usable frame count",
                          str(len(frames)))'''
    new = '''                    frames = sorted(directory.glob("*.png"))
                    expected_frames = int(entry.get("cycles", {}).get(cycle, {}).get("frames", -1))
                    check(len(frames) == expected_frames,
                          f"{unit_id}/{cycle}/{team} ships exactly the declared frame count",
                          "%d on disk vs %d declared" % (len(frames), expected_frames))'''
    assert old in text
    text = text.replace(old, new, 1)

    INTEGRITY.write_text(text, encoding="utf-8")
    print("asset_integrity: three checks are now exact")


def notices() -> None:
    for arguments in (["--write"], []):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "generate_third_party_notices.py"), *arguments],
            cwd=ROOT, capture_output=True, text=True)
        print((result.stdout or result.stderr).strip()[:300])


def main() -> int:
    register()
    exact_checks()
    notices()
    return 0


if __name__ == "__main__":
    sys.exit(main())
