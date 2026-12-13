#!/usr/bin/env python3
"""Self-contained smoke test for one default match (issue #10, pass/fail half).

Asserts the four smoke properties of a default match and prints the run output
(duration and log summary) as release evidence:

  1. the match starts without crashing (engine exit code 0, start recorded),
  2. every played match reaches a configurable minimum duration
     (--min-duration SECONDS or SMOKE_MIN_DURATION_SECONDS, default 60 s),
  3. the log carries no ERROR/FATAL entries,
  4. the match ends cleanly (a base-fall result, not the clock).

Match evidence comes from, in order:
  1. a live headless run of game/tests/match_duration.gd when a Godot binary is
     available (pinned tools/godot console exe, GODOT env var, or godot/godot4 on
     PATH) - exact timings per seed;
  2. otherwise the committed replay tests/fixtures/smoke_default_match_replay.json
     (or --replay FILE), the recorded default matches - same convention as
     tests/default_match_pacing_check.py: the engine run is the documented
     Windows step, never a CI blocker, and the replay is recorded evidence.

The deep error-log triage harness is a separate queued task; this file only
asserts "no ERROR/FATAL entries" and counts them for the evidence summary.

Run (from the repository root):
    python -m pytest tests/test_match_smoke.py        # pytest entry point
    python tests/test_match_smoke.py                  # standalone, same checks
    python tests/test_match_smoke.py --min-duration 120 --replay FILE
    python tests/test_match_smoke.py --mode replay --replay FILE   # force the replay

--mode {auto,live,replay} selects the evidence source explicitly (default auto:
live when a Godot binary is found, replay otherwise). Passing --replay FILE
implies --mode replay, so the negative tests exercise the replay on every host,
with or without a Godot binary.

Exit code 0: all four smoke properties hold.
Exit code 1: at least one smoke check failed (non-zero, CI-blocking).
Exit code 2: the run itself could not be produced.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "game" / "tests" / "match_duration.gd"
PINNED = ROOT / "tools" / "godot" / "Godot_v4.7.2-stable_win64_console.exe"
DEFAULT_REPLAY = ROOT / "tests" / "fixtures" / "smoke_default_match_replay.json"

# Recorded default matches run ~5 minutes; 60 s is a smoke floor, not a pacing gate
# (pacing is measured by tests/default_match_pacing_check.py against the 600-900 s target).
DEFAULT_MIN_DURATION = 60.0
MIN_DURATION_ENV = "SMOKE_MIN_DURATION_SECONDS"

# Godot prints engine errors as lines starting with "ERROR:", script failures as
# "SCRIPT ERROR:" and parse failures as "Parse Error:" (same markers as
# tests/release_smoke.py); FATAL covers the engine's own fatal prefix. WARNING lines
# are not error-log entries.
ERROR_PREFIXES = ("ERROR:", "FATAL:")
ERROR_MARKERS = ("SCRIPT ERROR", "Parse Error")

# A cleanly ended match is decided by a base falling, never by the clock.
CLEAN_RESULTS = ("victory", "defeat")


def find_engine(override: str | None) -> str | None:
    if override:
        return override if Path(override).is_file() else None
    env = os.environ.get("GODOT")
    if env and Path(env).is_file():
        return env
    if PINNED.is_file():
        return str(PINNED)
    for name in ("godot", "godot4"):
        found = shutil.which(name)
        if found:
            return found
    return None


def run_godot(engine: str, *args: str, timeout: int) -> subprocess.CompletedProcess:
    return subprocess.run(
        [engine, "--path", "game", *args], cwd=ROOT, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def scan_log(output: str) -> tuple[list[str], dict]:
    """ERROR/FATAL entries in a log plus the summary counts printed as evidence."""
    lines = output.splitlines()
    entries = [
        line.strip() for line in lines
        if line.startswith(ERROR_PREFIXES) or any(marker in line for marker in ERROR_MARKERS)
    ]
    summary = {
        "lines_scanned": len(lines),
        "error_entries": len(entries),
        "fatal_entries": sum(1 for line in lines if line.startswith("FATAL:")),
        "first_entries": entries[:5],
    }
    return entries, summary


class SmokeRunner:
    """One smoke run: the four checks per match, collecting failures."""

    def __init__(self, min_duration: float) -> None:
        self.min_duration = min_duration
        self.checks = 0
        self.failures: list[str] = []

    def check(self, condition: bool, label: str, detail: str = "") -> None:
        self.checks += 1
        if condition:
            print(f"ok    {label}")
        else:
            self.failures.append(label if not detail else f"{label} ({detail})")
            print(f"FAIL  {label}  {detail}")


def check_match_row(runner: SmokeRunner, label: str, result: object, total: object,
                    ended: object, decided_by_clock: object = None) -> float:
    """The four smoke properties for one played/recorded match; returns its duration."""
    duration = float(total) if isinstance(total, (int, float)) else -1.0
    runner.check(duration > 0.0, f"{label} the match started (a start and end were recorded)",
                 f"total_seconds={total}")
    runner.check(duration >= runner.min_duration,
                 f"{label} duration {duration:.2f}s reaches the minimum "
                 f"{runner.min_duration:.2f}s",
                 f"{duration:.2f}s < {runner.min_duration:.2f}s")
    runner.check(result in CLEAN_RESULTS, f"{label} the match ended cleanly (base-fall result)",
                 str(result))
    if decided_by_clock is not None:
        runner.check(decided_by_clock is False, f"{label} the match was not decided by the clock")
    else:
        runner.check(bool(ended), f"{label} the match reached its own ending")
    return duration


def live_match(engine: str, runner: SmokeRunner) -> tuple[list[dict], dict]:
    """Play the default matches headless via the existing harness; return (rows, log summary)."""
    runner.check(HARNESS.is_file(), "the default-match harness game/tests/match_duration.gd exists")
    output = ""
    for label, args in (("import", ("--headless", "--import")),
                        ("default match", ("--headless", "--script", "res://tests/match_duration.gd"))):
        run = run_godot(engine, *args, timeout=600)
        combined = (run.stdout or "") + (run.stderr or "")
        runner.check(run.returncode == 0, f"{label} exits 0 (no crash)",
                     f"exit code {run.returncode}")
        if label == "default match":
            output = combined
    for event in output.splitlines():
        if event.startswith("ERA_CHECK "):
            print(event)
    entries, summary = scan_log(output)
    runner.check(not entries, "the live run log carries no ERROR/FATAL entries",
                 "; ".join(entries[:5]))
    line = next((s for s in reversed(output.splitlines()) if s.lstrip().startswith("{")), "")
    report = json.loads(line) if line else {}
    if not isinstance(report, dict):
        report = {}
    runner.check(report.get("suite") == "match_duration" and report.get("status") == "PASS",
                 "the default match harness reports PASS",
                 line[:200] if line else "no JSON report line in the output")
    rows = [r for r in report.get("durations", {}).get("rows", []) if isinstance(r, dict)]
    runner.check(bool(rows), "the live run played at least one default match")
    return rows, summary


def replay_match(path: Path, runner: SmokeRunner) -> tuple[list[dict], dict]:
    """The recorded default matches (no engine on this host): same smoke checks on record."""
    fixture = json.loads(path.read_text(encoding="utf-8"))
    runner.check(fixture.get("engine_exit_code") == 0,
                 "the recorded engine run exited 0 (the match started without crashing)",
                 str(fixture.get("engine_exit_code")))
    matches = [m for m in fixture.get("matches", []) if isinstance(m, dict)]
    runner.check(bool(matches), f"the replay {path.name} carries recorded default matches")
    entries, summary = scan_log("\n".join(str(line) for line in fixture.get("log_lines", [])))
    runner.check(not entries, "the recorded log carries no ERROR/FATAL entries",
                 "; ".join(entries[:5]))
    for match in matches:
        if "player_era" in match:
            runner.check(match["player_era"] >= 1,
                         f"seed {match.get('seed')} reached era 1, final era {match['player_era']}")
    return matches, summary


def run_smoke(min_duration: float, replay: Path | None, godot: str | None,
              mode: str = "auto") -> dict:
    """One full smoke run. Returns the report dict (status PASS/FAIL).

    mode: "auto" plays live when a Godot binary is found and replays otherwise;
    "live" forces the engine run (fails if no binary is found); "replay" forces
    the recorded replay even when a binary is available.
    """
    if mode not in ("auto", "live", "replay"):
        raise ValueError(f"unknown mode {mode!r} (expected auto, live or replay)")
    requested_mode = mode
    runner = SmokeRunner(min_duration)
    engine = None if mode == "replay" else find_engine(godot)
    if mode == "live" and engine is None:
        raise ValueError("mode 'live' requested but no Godot binary found (pinned "
                         "tools/godot console exe, GODOT env var or godot/godot4 on PATH)")
    if engine is not None:
        mode = "live"
        rows, log_summary = live_match(engine, runner)
        matches = [
            {"label": f"live seed {r.get('seed')}", "result": r.get("result"),
             "total": (r.get("durations") or {}).get("total_seconds"),
             "ended": (r.get("durations") or {}).get("ended"),
             "decided_by_clock": None,
             "started_at": (r.get("durations") or {}).get("started_at_seconds")}
            for r in rows
        ]
        for m in matches:
            runner.check(m["started_at"] == 0.0,
                         f"{m['label']} the match start timestamp was recorded",
                         f"started_at_seconds={m['started_at']}")
    else:
        mode = "replay"
        if requested_mode == "replay":
            print("skip  live engine run  replay mode forced (--mode replay or --replay FILE)")
        else:
            print("skip  live engine run  no Godot binary found (pinned tools/godot console exe, "
                  "GODOT env var or godot/godot4 on PATH); the recorded replay is used, same "
                  "convention as tests/default_match_pacing_check.py --replay")
        matches_raw, log_summary = replay_match(replay or DEFAULT_REPLAY, runner)
        matches = [
            {"label": f"replay seed {m.get('seed')}", "result": m.get("result"),
             "total": m.get("total_seconds"), "ended": m.get("ended"),
             "decided_by_clock": m.get("decided_by_clock")}
            for m in matches_raw
        ]

    durations = []
    for m in matches:
        duration = check_match_row(runner, m["label"], m["result"], m["total"],
                                   m["ended"], m["decided_by_clock"])
        durations.append({"label": m["label"], "result": m["result"],
                          "total_seconds": round(duration, 2)})
        print(f"match {m['label']}: result {m['result']}, duration {duration:.2f}s "
              f"(minimum {min_duration:.2f}s)")

    print(f"log summary: {log_summary['lines_scanned']} lines scanned, "
          f"{log_summary['error_entries']} ERROR and {log_summary['fatal_entries']} FATAL entries")
    status = "FAIL" if runner.failures else "PASS"
    report = {
        "suite": "match_smoke",
        "issue": 10,
        "mode": mode,
        "engine": engine,
        "min_duration_seconds": min_duration,
        "checks": runner.checks,
        "failures": len(runner.failures),
        "failed": runner.failures,
        "matches": durations,
        "log_summary": log_summary,
        "status": status,
    }
    print(json.dumps(report))
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--min-duration", type=float,
                        default=float(os.environ.get(MIN_DURATION_ENV, DEFAULT_MIN_DURATION)),
                        help=f"minimum match duration in seconds (default: the "
                             f"{MIN_DURATION_ENV} env var or {DEFAULT_MIN_DURATION})")
    parser.add_argument("--replay", type=Path, default=None,
                        help="recorded default-match replay JSON (default: the committed "
                             "tests/fixtures/smoke_default_match_replay.json)")
    parser.add_argument("--godot", default=None,
                        help="Godot executable; default is the pinned tools/godot console "
                             "exe, the GODOT env var, or godot/godot4 on PATH")
    parser.add_argument("--mode", choices=("auto", "live", "replay"), default="auto",
                        help="run mode: auto plays live when a Godot binary is found and "
                             "replays otherwise (default); live forces the engine run; "
                             "replay forces the recorded replay even when a binary is "
                             "available (passing --replay FILE implies replay)")
    args = parser.parse_args(argv)
    mode = args.mode
    if mode == "auto" and args.replay is not None:
        mode = "replay"
    report = run_smoke(args.min_duration, args.replay, args.godot, mode)
    return 0 if report["status"] == "PASS" else 1


# --- pytest entry point: `python -m pytest tests/test_match_smoke.py` --------------------------

def test_match_smoke_default_match() -> None:
    """Smoke: the default match starts, reaches the minimum duration, logs no
    ERROR/FATAL entries and ends cleanly."""
    report = run_smoke(min_duration=DEFAULT_MIN_DURATION, replay=None, godot=None)
    assert report["status"] == "PASS", report["failed"]
    assert report["matches"], "the run output carries the per-match durations"
    assert report["log_summary"]["error_entries"] == 0
    assert report["log_summary"]["fatal_entries"] == 0


def test_match_smoke_rejects_stalled_era(tmp_path) -> None:
    replay = tmp_path / "stalled.json"
    replay.write_text(json.dumps({
        "engine_exit_code": 0,
        "matches": [{"seed": 37, "result": "defeat", "total_seconds": 300,
                     "player_era": 0, "decided_by_clock": False}],
    }), encoding="utf-8")
    report = run_smoke(DEFAULT_MIN_DURATION, replay, None, mode="replay")
    assert report["status"] == "FAIL"
    assert any("reached era 1" in failure for failure in report["failed"])


def test_match_smoke_fails_below_minimum_duration(tmp_path) -> None:
    """A match shorter than the configured minimum must FAIL and exit non-zero."""
    broken = tmp_path / "short_replay.json"
    broken.write_text(json.dumps({
        "suite": "smoke_default_match_replay",
        "engine_exit_code": 0,
        "matches": [{"seed": 99, "result": "victory", "total_seconds": 5.0,
                     "ended": True}],
    }), encoding="utf-8")
    exit_code = main(["--mode", "replay", "--replay", str(broken), "--min-duration", "60"])
    assert exit_code == 1, "the harness must exit non-zero when a smoke check fails"


def test_match_smoke_fails_on_error_log_entry(tmp_path) -> None:
    """A recorded log with an ERROR entry must FAIL and exit non-zero."""
    broken = tmp_path / "error_replay.json"
    broken.write_text(json.dumps({
        "suite": "smoke_default_match_replay",
        "engine_exit_code": 0,
        "log_lines": ["ERROR: something failed"],
        "matches": [{"seed": 99, "result": "victory", "total_seconds": 300.0,
                     "ended": True}],
    }), encoding="utf-8")
    exit_code = main(["--mode", "replay", "--replay", str(broken), "--min-duration", "60"])
    assert exit_code == 1, "an ERROR log entry must fail the smoke run"


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError,
            subprocess.SubprocessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
