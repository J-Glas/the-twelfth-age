"""Run python tests/pacing_check.py or replay a difficulty JSON line with --replay FILE.

Seed 37 uses the difficulty suite's basic player on the game's default tier.
The December pacing decision measured 309.65 s to match end on this seed.
Issue #25 halved the per-era gather rates in game/data/ages.json (5.5/7.0/9.0 ->
2.75/3.5/4.5 supplies per second) to aim that measurement at the 10-15 minute band,
so BAND is now ("seconds", 600, 900).
"""

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

from checklib import run_godot

SEED = 37
BAND = ("seconds", 600, 900)


def simulate() -> str:
    return run_godot(["--script", "res://tests/difficulty.gd"])


def check(output: str) -> int:
    line = next((s for s in reversed(output.splitlines()) if s.lstrip().startswith("{")), "")
    report = json.loads(line)
    if report["suite"] != "difficulty" or report["status"] != "PASS":
        raise ValueError("expected a passing difficulty report")
    tier = report["default_tier"]
    row, = (r for r in tier["rows"] if r["seed"] == SEED)
    era = row["era_one_seconds"]
    total = row["seconds"]
    print(f"tier={tier['tier']} seed={SEED} time_to_era_1={era:.2f}s ({era/60:.2f} min) "
          f"match_duration={total:.2f}s ({total/60:.2f} min)")
    if not 0 < era <= total or not math.isfinite(total) or row["decided_by_the_time_limit"]:
        raise ValueError("expected player era 1 and a finite match decided by a base falling")
    metric, low, high = BAND
    passed = low <= row[metric] <= high
    print(f"{'PASS' if passed else 'FAIL'} {metric} expected in [{low}, {high}] seconds")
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
