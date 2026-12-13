"""Data-level animation check: every unit in the era data declares usable animations.

The era data (`game/data/ages.json`) names the roster per era; each unit row in
`game/data/units.json` names the delivered sheet it draws with (`art`), and
`game/assets/units/units_manifest.json` carries the animation state definitions
(`cycles.<state>`) for that sheet. The game plays exactly the states in STATES
(`Battle.CYCLES` in `game/scripts/battle.gd`): idle, walk, attack, hit, death.

This test asserts, for every unit of every era, that each of those states is
declared as a non-empty definition with a positive frame count and both team
takes, that the declared frames exist on disk, and that the manifest's global
playback rate is positive. It reads data and file names only - no PNG decoding -
so it runs on stdlib alone, like `tests/animation_audit_check.py`, which covers
the pixels and the game-loop wiring.

Run:
    python3 tests/animation_data_check.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
AGES = GAME / "data" / "ages.json"
UNITS = GAME / "data" / "units.json"
UNITS_DIR = GAME / "assets" / "units"
MANIFEST = UNITS_DIR / "units_manifest.json"

# The animation states the game plays (Battle.CYCLES), in the order battle.gd
# registers them. "build/train" has no sprite cycle of its own: training reads as
# the recruit effect, which is covered by tests/animation_audit_check.py.
STATES = ("idle", "walk", "attack", "hit", "death")
TEAMS = ("blue", "orange")

failures: list[str] = []
checks = 0


def check(condition: bool, label: str, detail: str = "") -> None:
    global checks
    checks += 1
    if condition:
        print(f"ok    {label}")
    else:
        failures.append(label if not detail else f"{label} ({detail})")
        print(f"FAIL  {label}  {detail}")


def main() -> int:
    eras = json.loads(AGES.read_text(encoding="utf-8")).get("eras", [])
    units = {str(row["id"]): row for row in
             json.loads(UNITS.read_text(encoding="utf-8")).get("units", [])}
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest_units = manifest.get("units", {})

    check(len(eras) == 3, "ages.json declares the three working eras", str(len(eras)))
    check(float(manifest.get("frames_per_second", 0.0)) > 0.0,
          "manifest declares a positive frames_per_second",
          str(manifest.get("frames_per_second", 0.0)))

    seen_units: set[str] = set()
    for era in eras:
        era_id = str(era["id"])
        era_index = int(era.get("index", -1))
        roster = era.get("units", [])
        check(len(roster) == 3, f"era {era_id} fields a roster of three units",
              str(len(roster)))
        for unit_id in roster:
            unit_id = str(unit_id)
            seen_units.add(unit_id)
            label = f"{era_id}/{unit_id}"
            row = units.get(unit_id)
            check(row is not None, f"{label} exists in units.json")
            if row is None:
                continue
            check(int(row.get("era_index", -1)) == era_index,
                  f"{label} declares its era index", f"{row.get('era_index')}")
            art = str(row.get("art", "") or unit_id)
            entry = manifest_units.get(art)
            check(entry is not None, f"{label} resolves sheet '{art}' in the manifest")
            if entry is None:
                continue
            cycles = entry.get("cycles", {})
            check(isinstance(cycles, dict) and len(cycles) > 0,
                  f"{label}/{art} has non-empty animation state definitions",
                  f"{len(cycles) if isinstance(cycles, dict) else 0} states")
            for state in STATES:
                definition = cycles.get(state)
                check(isinstance(definition, dict) and len(definition) > 0,
                      f"{label}/{state} state definition is non-empty")
                if not isinstance(definition, dict):
                    continue
                frames = definition.get("frames", 0)
                check(isinstance(frames, int) and not isinstance(frames, bool)
                      and frames > 0,
                      f"{label}/{state} declares a positive frame count",
                      str(frames))
                teams = definition.get("teams", [])
                check(all(team in teams for team in TEAMS),
                      f"{label}/{state} declares both team takes",
                      str(teams))
                for team in TEAMS:
                    for index in range(frames if isinstance(frames, int) else 0):
                        frame_path = UNITS_DIR / art / state / team / f"{state}_{index:02d}.png"
                        check(frame_path.is_file(),
                              f"{label}/{state}/{team} frame {index:02d} exists",
                              frame_path.name)

    check(len(seen_units) == 9,
          "the three eras cover all nine units of the roster", str(len(seen_units)))

    print(
        json.dumps(
            {
                "suite": "animation_data",
                "checks": checks,
                "failures": len(failures),
                "failed": failures,
                "status": "PASS" if not failures else "FAIL",
            }
        )
    )
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
