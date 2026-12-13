#!/usr/bin/env python3
"""Headless AI-vs-AI smoke test of one full default match (issue #10, smoke half).

Launches game/tests/ai_match_smoke.gd through a Godot binary in --headless mode: the harness
plays the whole default match with both sides AI-driven at the fixed seed 12345, stepping the
real simulation in a tight loop (accelerated time scale, no rendered frames), and asserts
the smoke properties itself - the match reaches its end state or the 18-minute target with a
reported result, at least one era transition happened and combat happened.

This wrapper asserts the process-level properties around that run:

  1. the engine exits 0 on import and on the match run (the process exits cleanly),
  2. the log carries no ERROR/FATAL lines and no SCRIPT ERROR/Parse Error markers
     (no unhandled exceptions),
  3. the harness prints its ai_match_smoke JSON line with status PASS,
  4. the evidence fields hold: end state or target game-minute, a reported result when ended,
     era transitions and combat counters, and a wall clock inside the 5-minute CI budget.

Evidence for the release notes: the full engine log and the parsed report are written to
reports/_ai_match_smoke/<UTC timestamp>/{engine.log,report.json} (git-ignored, same
convention as reports/_release_smoke/), and the folder path is printed.

Run (from the repository root):
    python -m pytest tests/test_ai_match_smoke.py        # pytest entry point
    python tests/test_ai_match_smoke.py                  # standalone, same checks

A Godot binary is required (pinned tools/godot console exe, GODOT env var, or godot/godot4
on PATH); without one the test fails with a clear message - running the same smoke against
the Windows .exe build is the documented manual Windows step, not a CI blocker (same
convention as tests/test_release_smoke.py). The screenshot-capture half of issue #10 is a
separate task (tests/release_smoke.py -Interactive) and is not covered here.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "game" / "tests" / "ai_match_smoke.gd"
PINNED = ROOT / "tools" / "godot" / "Godot_v4.7.2-stable_win64_console.exe"
EVIDENCE_ROOT = ROOT / "reports" / "_ai_match_smoke"

# Godot prints engine errors as lines starting with "ERROR:", script failures as
# "SCRIPT ERROR:" and parse failures as "Parse Error:" (same markers as
# tests/release_smoke.py); FATAL covers the engine's own fatal prefix. WARNING lines are
# not error-log entries.
ERROR_PREFIXES = ("ERROR:", "FATAL:")
ERROR_MARKERS = ("SCRIPT ERROR", "Parse Error")

# Wall-clock budget: the CI gate for this smoke is ~5 minutes; the headless simulation of one
# full match (at most the 18-minute ceiling) runs in a small fraction of that, so the
# subprocess timeout and the asserted wall clock both sit well under the budget.
MATCH_TIMEOUT_SECONDS = 300
WALL_BUDGET_MS = 5 * 60 * 1000

# Every decided match reports one of these results (battle.gd _end_match/_check_end).
CLEAN_RESULTS = ("victory", "defeat", "draw")


def find_engine() -> str:
    env = os.environ.get("GODOT")
    if env and Path(env).is_file():
        return env
    if PINNED.is_file():
        return str(PINNED)
    for name in ("godot", "godot4"):
        found = shutil.which(name)
        if found:
            return found
    raise RuntimeError(
        "Godot 4.7.2 missing. Set GODOT to the engine executable, put the pinned "
        "tools/godot/Godot_v4.7.2-stable_win64_console.exe in place, or have godot/godot4 "
        "on PATH. Running the smoke against the Windows .exe build is the documented manual "
        "Windows step for issue #10 (see tests/README.md), not a CI blocker."
    )


def run_godot(engine: str, *args: str, timeout: int) -> subprocess.CompletedProcess:
    return subprocess.run(
        [engine, "--path", "game", *args], cwd=ROOT, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def error_entries(output: str) -> list[str]:
    return [
        line.strip() for line in output.splitlines()
        if line.startswith(ERROR_PREFIXES) or any(marker in line for marker in ERROR_MARKERS)
    ]


def scan_run(label: str, run: subprocess.CompletedProcess) -> str:
    """A crash (non-zero exit) or an error-log entry fails the smoke; returns the full log."""
    combined = (run.stdout or "") + (run.stderr or "")
    assert run.returncode == 0, (
        f"{label} exits 0 (no crash); exit code {run.returncode}\n{combined[-2000:]}"
    )
    entries = error_entries(combined)
    assert not entries, (
        f"{label} log carries no ERROR/FATAL/unhandled-exception entries: "
        + "; ".join(entries[:5])
    )
    return combined


def parse_report(output: str) -> dict:
    line = next((s for s in reversed(output.splitlines()) if s.lstrip().startswith("{")), "")
    report = json.loads(line) if line else {}
    assert isinstance(report, dict), f"the harness printed no JSON report line: {line[:200]}"
    return report


def check_evidence(report: dict) -> dict:
    """The smoke properties the harness played through: end state, result, era, combat."""
    assert report.get("suite") == "ai_match_smoke", f"unexpected suite: {report.get('suite')}"
    assert report.get("status") == "PASS", f"the harness reported: {report.get('failed')}"
    evidence = report.get("evidence")
    assert isinstance(evidence, dict) and evidence, "the report carries an evidence block"

    ended = bool(evidence.get("ended"))
    match_time = float(evidence.get("match_time_seconds", -1.0))
    target = float(evidence.get("target_game_minutes", 18.0)) * 60.0
    assert ended or match_time >= target, (
        f"the match neither ended nor reached the target game-minute: "
        f"ended={ended} match_time={match_time:.2f}s target={target:.2f}s"
    )
    result = str(evidence.get("result", ""))
    if ended:
        assert result in CLEAN_RESULTS, f"an ended match reports a clean result: {result!r}"
    assert int(evidence.get("era_transitions", 0)) >= 1, (
        "the match ran through at least one era transition"
    )
    assert int(evidence.get("trained", 0)) > 0 and int(evidence.get("kills", 0)) > 0, (
        f"combat happened: trained={evidence.get('trained')} kills={evidence.get('kills')}"
    )
    wall_ms = int(evidence.get("wall_ms", -1))
    assert 0 <= wall_ms < WALL_BUDGET_MS, (
        f"the accelerated run stayed inside the 5-minute wall-clock budget: {wall_ms} ms"
    )
    return evidence


def write_evidence(engine: str, import_log: str, match_log: str, report: dict) -> Path:
    """Fold the run into the release-note evidence folder (git-ignored reports/_*)."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = EVIDENCE_ROOT / stamp
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "engine.log").write_text(
        f"# ai_match_smoke engine log, recorded {stamp} UTC, engine {engine}\n"
        f"# --- import run ---\n{import_log}\n# --- match run ---\n{match_log}",
        encoding="utf-8",
    )
    payload = {
        "suite": "ai_match_smoke",
        "issue": 10,
        "recorded_utc": stamp,
        "engine": engine,
        "harness": HARNESS.relative_to(ROOT).as_posix(),
        "wall_budget_ms": WALL_BUDGET_MS,
        "report": report,
    }
    (folder / "report.json").write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    return folder


def run_smoke() -> dict:
    """One full AI-vs-AI default match headless; returns the report plus the evidence path."""
    assert HARNESS.is_file(), f"the AI-match smoke harness {HARNESS} exists"
    engine = find_engine()
    import_log = scan_run("import", run_godot(engine, "--headless", "--import", timeout=300))
    match_log = scan_run(
        "ai match",
        run_godot(engine, "--headless", "--script", "res://tests/ai_match_smoke.gd",
                  timeout=MATCH_TIMEOUT_SECONDS),
    )
    report = parse_report(match_log)
    evidence = check_evidence(report)
    folder = write_evidence(engine, import_log, match_log, report)
    relative = folder.relative_to(ROOT).as_posix()
    print(f"ai_match_smoke: seed={report.get('seed')} result={evidence.get('result')} "
          f"match_time={evidence.get('match_time_seconds')}s "
          f"era_transitions={evidence.get('era_transitions')} "
          f"trained={evidence.get('trained')} kills={evidence.get('kills')} "
          f"wall={evidence.get('wall_ms')}ms")
    print(f"evidence: {relative}/engine.log + {relative}/report.json")
    return {"engine": engine, "evidence": relative, "report": report, "evidence_block": evidence}


# --- pytest entry point: `python -m pytest tests/test_ai_match_smoke.py` ---------------------

def test_ai_match_smoke_full_default_match() -> None:
    """Smoke: one full default match, AI vs AI at a fixed seed, headless and accelerated,
    exits cleanly, logs no unhandled exceptions, and reaches an end state (or the target
    game-minute) after era transitions and combat - inside a 5-minute wall clock."""
    run_smoke()


def main() -> int:
    run_smoke()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (AssertionError, RuntimeError, OSError, ValueError, KeyError, TypeError,
            json.JSONDecodeError, subprocess.SubprocessError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
