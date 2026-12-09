"""Deterministic checks on what art actually reached the game (REQ-C01, C02, C05, D05).

The pipeline has its own gates; this checks the integration boundary instead. Three things
matter and none of them is taste:

1. `game/assets/units/` is exactly what `scripts/sync_game_assets.py` would produce - no
   hand-copied PNG, no stale frame.
2. The review status in the manifest is derived from the human acceptance record, and
   nothing anywhere claims that provisional art is approved.
3. Any audio in the project has a recorded licence, or there is none.

Run:
    tools/venv/Scripts/python.exe tests/asset_integrity.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
UNITS = GAME / "assets" / "units"
MANIFEST = UNITS / "units_manifest.json"
ACCEPTANCE = ROOT / "reports" / "human_acceptance_phase03.json"
LICENCES = ROOT / "docs" / "LICENSES.md"
SYNC = ROOT / "scripts" / "sync_game_assets.py"

CYCLES = ("idle", "walk", "attack", "hit", "death")
TEAMS = ("blue", "orange")
AUDIO_SUFFIXES = {".wav", ".ogg", ".mp3", ".flac"}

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
    python = ROOT / "tools" / "venv" / "Scripts" / "python.exe"
    if not python.is_file():
        python = Path(sys.executable)

    # 1. The tree on disk is exactly what a sync produces.
    result = subprocess.run(
        [str(python), str(SYNC), "--check"], capture_output=True, text=True, cwd=ROOT
    )
    check(result.returncode == 0, "the synced art tree matches its source",
          (result.stderr or "").strip()[:300])

    # 2. The manifest exists and is well formed.
    check(MANIFEST.is_file(), "units_manifest.json exists")
    if not MANIFEST.is_file():
        return _report()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    units = manifest.get("units", {})
    acceptance = json.loads(ACCEPTANCE.read_text(encoding="utf-8"))
    check(len(units) >= 12, "every produced unit is integrated", str(len(units)))

    accepted_total = 0
    cycle_total = 0
    for unit_id, entry in units.items():
        statuses = entry.get("status", {})
        for cycle in CYCLES:
            check(cycle in statuses, f"{unit_id} records a status for {cycle}")
            status = statuses.get(cycle, "MISSING")
            check(status in {"ACCEPTED", "PROVISIONAL"},
                  f"{unit_id}/{cycle} has a legal status", status)
            # The record a human edits is the only source of ACCEPTED.
            reviewed = acceptance.get("units", {}).get(unit_id, {}).get(cycle)
            expected = "ACCEPTED" if reviewed == "ACCEPTED" else "PROVISIONAL"
            check(status == expected, f"{unit_id}/{cycle} status is derived, not authored",
                  f"{status} vs {expected}")
            cycle_total += 1
            if status == "ACCEPTED":
                accepted_total += 1
            for team in TEAMS:
                directory = UNITS / unit_id / cycle / team
                check(directory.is_dir(), f"{unit_id}/{cycle}/{team} frames are present")
                if directory.is_dir():
                    frames = sorted(directory.glob("*.png"))
                    check(len(frames) >= 3,
                          f"{unit_id}/{cycle}/{team} has a usable frame count",
                          str(len(frames)))

    accepted_record = sum(
        1
        for unit in acceptance.get("units", {}).values()
        for value in unit.values()
        if value == "ACCEPTED"
    )
    check(accepted_total == accepted_record,
          "the manifest agrees with the human acceptance record",
          f"{accepted_total} vs {accepted_record}")
    print(f"      {accepted_total} of {cycle_total} unit cycles are human-accepted; "
          f"the rest are provisional")

    # 3. Nothing claims approval that is not approval.
    text = MANIFEST.read_text(encoding="utf-8").lower()
    check('"approved"' not in text, "the manifest never uses the word approved as a status")
    check("provisional" in text,
          "the manifest states that provisional art exists and is not approved")
    for unit_id, entry in units.items():
        if entry.get("provisional"):
            check(any(s == "PROVISIONAL" for s in entry.get("status", {}).values()),
                  f"{unit_id} is marked provisional and says so")

    # 4. Audio, if any, is licensed.
    audio = [p for p in GAME.rglob("*") if p.suffix.lower() in AUDIO_SUFFIXES]
    if audio:
        licences = LICENCES.read_text(encoding="utf-8") if LICENCES.is_file() else ""
        for path in audio:
            check(path.name in licences,
                  f"audio {path.name} has a recorded licence entry")
    else:
        check(True, "no audio ships, which is an acceptable position (REQ-D05)")
    print("      audio position: " + ("present and checked" if audio else "absent by design"))

    return _report()


def _report() -> int:
    print(json.dumps({
        "suite": "assets",
        "checks": checks,
        "failures": len(failures),
        "failed": failures,
        "status": "PASS" if not failures else "FAIL",
    }))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
