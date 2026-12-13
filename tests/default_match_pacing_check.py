"""Assert the default match reaches era 1 and completes inside the configured pace window.

Release-readiness evidence for the pacing PR (issue #25): the brief's "Match Pace" decision
(docs/factory/BETA_DECISIONS.md, 10-15 minutes on default difficulty) is expressed in config
as the two anti-stalemate constants in game/data/balance.json `match`: the attrition phase
starts at the bottom of the window (`attrition.starts_after_seconds`) and double gold starts
past the top of it (`double_gold.starts_after_seconds`). This suite reads the band from that
config instead of hard-coding 600-900, so retuning those constants moves the assertion with
them automatically. It also asserts the window is coherent against `time_limit_seconds`.

The match numbers come from the deterministic headless simulation
(game/tests/match_duration.gd, the same default-tier naive-player matches the difficulty suite
measures). Per seed the suite asserts: the match ended, it ended on a base falling (result
victory/defeat, before the clock), era 1 was reached at a time inside the match, and the total
match time lies in the configured window.

Sources of the simulation output, in order:
  1. --replay FILE: a saved match_duration suite stdout (deterministic, CI-friendly);
  2. a live headless run when a Godot binary is available (pinned tools/godot console exe or
     godot/godot4 on PATH);
  3. otherwise the simulation half is reported SKIP with a note - the engine run is the
     documented Windows step (`powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1
     -Suite all`), never a CI blocker - while the config-band checks below still run.

Note for landing order: on a master without issue #25 (pre-halving gather rates in
ages.json) the measured matches land below the window and the band check fails - that
failure is the signal the pacing PR is meant to fix, not a defect of this suite.

Run:
    python tests/default_match_pacing_check.py [--replay FILE]
Exit code 0: all hard checks passed (a SKIP note is printed and recorded, not failed).
Exit code 1: at least one hard check failed. Exit code 2: the report could not be produced.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "game" / "data"
HARNESS = ROOT / "game" / "tests" / "match_duration.gd"
PINNED = ROOT / "tools" / "godot" / "Godot_v4.7.2-stable_win64_console.exe"
# The seed tests/pacing_check.py and tests/duration_check.py measure as the headline row.
HEADLINE_SEED = 37

failures: list[str] = []
notes: list[str] = []
checks = 0


def check(condition: bool, label: str, detail: str = "") -> None:
    global checks
    checks += 1
    if condition:
        print(f"ok    {label}")
    else:
        failures.append(label if not detail else f"{label} ({detail})")
        print(f"FAIL  {label}  {detail}")


def load_balance() -> dict:
    return json.loads((DATA / "balance.json").read_text(encoding="utf-8"))


def pacing_window(balance: dict) -> tuple[float, float, float]:
    """(low, high, time_limit) in seconds, read from config so tuning moves the band."""
    match = balance.get("match", {})
    low = float(match.get("attrition", {}).get("starts_after_seconds", 0.0))
    high = float(match.get("double_gold", {}).get("starts_after_seconds", 0.0))
    limit = float(match.get("time_limit_seconds", 0.0))
    return low, high, limit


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


def check_report(output: str, low: float, high: float, limit: float) -> dict:
    line = next((s for s in reversed(output.splitlines()) if s.lstrip().startswith("{")), "")
    report = json.loads(line)
    if report.get("suite") != "match_duration" or report.get("status") != "PASS":
        raise ValueError("expected a passing match_duration report")
    block = report["durations"]
    rows = block["rows"]
    check(bool(rows), "the simulation played at least one default match")
    for row in rows:
        seed = row["seed"]
        d = row["durations"]
        era = float(d["era_one_seconds"])
        total = float(d["total_seconds"])
        check(bool(d.get("ended", False)), f"seed {seed} the default match completes")
        check(row.get("result") in ("victory", "defeat"),
              f"seed {seed} the match is decided by a base falling, not the clock",
              str(row.get("result")))
        check(math.isfinite(total) and 0 < total < limit,
              f"seed {seed} total {total:.2f}s is finite and inside the time limit {limit:.0f}s")
        check(0 <= era <= total,
              f"seed {seed} reaches era 1 at {era:.2f}s inside the match")
        check(low <= total <= high,
              f"seed {seed} completes in the configured pace window "
              f"[{low:.0f}, {high:.0f}]s ({low / 60:.0f}-{high / 60:.0f} min)",
              f"{total:.2f}s ({total / 60:.2f} min)")
        if seed == HEADLINE_SEED:
            print(f"headline seed={seed} time_to_era_1={era:.2f}s ({era / 60:.2f} min) "
                  f"match_duration={total:.2f}s ({total / 60:.2f} min)")
    return block


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, help="saved match_duration suite stdout")
    args = parser.parse_args()

    balance = load_balance()
    low, high, limit = pacing_window(balance)
    check(0 < low < high <= limit,
          "the pace window read from config is coherent: "
          "0 < attrition start < double-gold start <= time limit",
          f"window [{low:.0f}, {high:.0f}]s, limit {limit:.0f}s")
    check(HARNESS.is_file(), "the simulation harness game/tests/match_duration.gd exists")

    skipped = False
    try:
        output = args.replay.read_text(encoding="utf-8-sig") if args.replay else simulate()
        block = check_report(output, low, high, limit)
        source = str(args.replay) if args.replay else "live headless run"
    except FileNotFoundError as exc:
        skipped = True
        notes.append(f"simulation skipped: {exc}; run on Windows via "
                     "`powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite all` "
                     "or replay a saved report with --replay FILE")
        print(f"skip  default-match simulation  {exc}")
        block = {}
        source = "skipped (no engine on this host)"
    except (OSError, RuntimeError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print(json.dumps({
        "suite": "default_match_pacing",
        "checks": checks,
        "failures": len(failures),
        "failed": failures,
        "pace_window_seconds": [low, high],
        "time_limit_seconds": limit,
        "window_source": "game/data/balance.json match.attrition/double_gold.starts_after_seconds",
        "simulation_source": source,
        "tier": block.get("tier", ""),
        "depends_on": ["issue #25 pacing (ages.json gather rates land the match inside the window)"],
        "notes": notes,
        "status": "SKIP" if skipped and not failures else ("PASS" if not failures else "FAIL"),
    }))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
