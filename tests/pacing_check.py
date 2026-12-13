"""Run python tests/pacing_check.py or replay a difficulty JSON line with --replay FILE.

The difficulty suite's basic player plays the game's default tier on seeds 11, 23 and 37.
The December pacing decision measured 309.65 s to match end on seed 37.
Issue #25 halved the per-era gather rates in game/data/ages.json (5.5/7.0/9.0 ->
2.75/3.5/4.5 supplies per second) to aim that measurement at the 10-15 minute band,
so BAND is now ("seconds", 600, 900). This is the regression test for that band: every
default-tier seed must reach era 1 and end inside the window on a fallen base.
"""

import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PINNED = ROOT / "tools/godot/Godot_v4.7.2-stable_win64_console.exe"
SEED = 37
BAND = ("seconds", 600, 900)


def simulate() -> str:
    engine = PINNED if PINNED.is_file() else shutil.which("godot") or shutil.which("godot4")
    if not engine:
        raise FileNotFoundError(f"Godot missing at {PINNED} and on PATH (godot, godot4)")
    for args in (["--import"], ["--script", "res://tests/difficulty.gd"]):
        run = subprocess.run(
            [engine, "--headless", "--path", "game", *args],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=600,
        )
        if run.returncode or "SCRIPT ERROR:" in run.stderr:
            raise RuntimeError(f"{args[0]} failed\n{run.stdout}\n{run.stderr}")
    return run.stdout


def check(output: str) -> int:
    line = next((s for s in reversed(output.splitlines()) if s.lstrip().startswith("{")), "")
    report = json.loads(line)
    if report["suite"] != "difficulty" or report["status"] != "PASS":
        raise ValueError("expected a passing difficulty report")
    tier = report["default_tier"]
    metric, low, high = BAND
    passed = True
    for row in tier["rows"]:
        era = row["era_one_seconds"]
        total = row["seconds"]
        print(f"tier={tier['tier']} seed={row['seed']} time_to_era_1={era:.2f}s ({era/60:.2f} min) "
              f"match_duration={total:.2f}s ({total/60:.2f} min)")
        if not 0 < era <= total or not math.isfinite(total) or row["decided_by_the_time_limit"]:
            raise ValueError(f"seed {row['seed']}: expected era 1 reached and a finite match "
                             "decided by a base falling, not by the time limit")
        row_passed = low <= row[metric] <= high
        passed = passed and row_passed
        print(f"{'PASS' if row_passed else 'FAIL'} seed={row['seed']} {metric} "
              f"expected in [{low}, {high}] seconds")
    row, = (r for r in tier["rows"] if r["seed"] == SEED)
    print(f"headline seed={SEED} time_to_era_1={row['era_one_seconds']:.2f}s "
          f"match_duration={row['seconds']:.2f}s ({row['seconds'] / 60:.2f} min)")
    return 0 if passed else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, help="saved difficulty suite stdout")
    args = parser.parse_args()
    try:
        return check(args.replay.read_text(encoding="utf-8-sig") if args.replay else simulate())
    except (OSError, RuntimeError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
