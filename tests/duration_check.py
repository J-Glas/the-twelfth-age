"""Run the default match headless and report its duration timestamps.

Measurement only: the default match is measured at ~5.1 minutes today and the brief's target is
reaching era 1 and lasting 10-15 minutes (docs/factory/BETA_DECISIONS.md, "Match Pace"). This
script plays the default tier with the naive script through game/tests/match_duration.gd - the
battle records match start, first era-1 reach and match end on its own simulation clock - and
prints the three timestamps plus the two durations derived from them (era-1 time, total time).
No pacing band is asserted, so a tuning task can move the numbers without this check going
red; what is asserted is that the instrumented run produced a well-formed, coherent report.

Run python tests/duration_check.py or replay a saved JSON line with --replay FILE.
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PINNED = ROOT / "tools/godot/Godot_v4.7.2-stable_win64_console.exe"
# The seed tests/pacing_check.py measures, reported as the headline row.
SEED = 37


def simulate() -> str:
    engine = PINNED if PINNED.is_file() else shutil.which("godot") or shutil.which("godot4")
    if not engine:
        raise FileNotFoundError(f"Godot missing at {PINNED} and on PATH (godot, godot4)")
    for args in (["--import"], ["--script", "res://tests/match_duration.gd"]):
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
    data = json.loads(line)
    if data["suite"] != "match_duration" or data["status"] != "PASS":
        raise ValueError("expected a passing match_duration report")
    block = data["durations"]
    rows = block["rows"]
    print(f"tier={block['tier']} seeds={block['seeds']} "
          f"pacing target={block['pacing_target_seconds']}s (published, not asserted)")
    for row in rows:
        d = row["durations"]
        era = d["era_one_seconds"]
        total = d["total_seconds"]
        era_text = f"{era:.2f}s ({era / 60:.2f} min)" if era >= 0 else "never reached"
        print(f"  seed={row['seed']} result={row['result']} start={d['started_at_seconds']:.2f}s "
              f"era1={era_text} end={d['ended_at_seconds']:.2f}s "
              f"total={total:.2f}s ({total / 60:.2f} min)")
        coherent = d["ended"] and total > 0 and (era < 0 or 0.0 <= era <= total)
        if not coherent:
            raise ValueError(f"seed {row['seed']} has an incoherent duration report: {d}")
    headline = next((r for r in rows if r["seed"] == SEED), None)
    if headline is not None:
        d = headline["durations"]
        era = d["era_one_seconds"]
        era_text = f"{era:.2f}s ({era / 60:.2f} min)" if era >= 0 else "never reached"
        print(f"seed={SEED} time_to_era_1={era_text} "
              f"match_duration={d['total_seconds']:.2f}s ({d['total_seconds'] / 60:.2f} min)")
    print(f"mean over seeds: era_1={block['era_one_seconds_mean']:.2f}s "
          f"total={block['total_seconds_mean']:.2f}s "
          f"(min {block['total_seconds_min']:.2f}s, max {block['total_seconds_max']:.2f}s)")
    print("PASS duration report produced (measurement only, no pacing band asserted)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, help="saved match_duration suite stdout")
    args = parser.parse_args()
    try:
        return check(args.replay.read_text(encoding="utf-8-sig") if args.replay else simulate())
    except (OSError, RuntimeError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
