"""Summarize the default-match timeline from the battle's run log (issue #25 instrumentation).

The battle gained a lightweight, opt-in run log (game/scripts/battle.gd: a match started
with {"run_log": true} or with --run-log prints one `RUNLOG {json}` line per event -
match start/end, every unit spawn, every era advance attempt/success, and a `resources`
sample every 30 s of sim time). This check plays one default-tier match headless through
game/tests/run_log.gd (the headline seed 37, the same naive-player script the pacing suite
uses), folds the RUNLOG lines into a run log under reports/_run_log/<UTC timestamp>/
(git-ignored), and prints the duration breakdown: time to the first era-advance attempt and
success, match duration, event counts and the resource samples - i.e. where the ~5.1 minutes
of a default match actually go while era 1 is never reached.

Match evidence comes from, in order:
  1. --replay FILE: a saved run_log suite stdout that carries its RUNLOG lines (deterministic,
     CI-friendly);
  2. a live headless run when a Godot binary is available (pinned tools/godot console exe or
     godot/godot4 on PATH);
  3. otherwise the committed replay tests/fixtures/smoke_default_match_replay.json, and the
     event-level capture is reported SKIP - the engine run is the documented Windows step
     (`powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite all`), never a CI
     blocker - while the recorded totals are still summarized and the static checks below
     still run.

What is asserted (hard checks): the instrumentation is wired into battle.gd, and a produced
run log is well-formed - one match_start first, one match_end last, monotonic sequence numbers
and timestamps, at least one unit_spawn/era_advance/resources event, and a first era-advance
success timestamp that agrees with the battle's own era-1 timestamp. No pacing band is
asserted: this is instrumentation evidence for issue #25, not a tuning gate.

Run:
    python tests/run_log_check.py [--replay FILE]
Exit code 0: all hard checks passed (a SKIP note is printed and recorded, not failed).
Exit code 1: at least one hard check failed. Exit code 2: the report could not be produced.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from checklib import check, failures, finish, run_godot

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "game" / "scripts"
HARNESS = ROOT / "game" / "tests" / "run_log.gd"
REPLAY = ROOT / "tests" / "fixtures" / "smoke_default_match_replay.json"
RUNLOG_ROOT = ROOT / "reports" / "_run_log"
# The headline seed of tests/default_match_pacing_check.py, played by game/tests/run_log.gd.
HEADLINE_SEED = 37
RUNLOG_TAG = "RUNLOG"

notes: list[str] = []


def check_instrumentation() -> None:
    """The run log exists in the battle and is switched on the documented ways."""
    battle = (SCRIPTS / "battle.gd").read_text(encoding="utf-8")
    check(HARNESS.is_file(), "the run-log harness game/tests/run_log.gd exists")
    for marker, label in [
        ('RUN_LOG_TAG := "RUNLOG"', "the RUNLOG log tag is declared"),
        ("func _run_log_event(", "the run-log emitter exists"),
        ('options.get("run_log", false)', "setup() accepts the run_log option"),
        ('"--run-log"', "the --run-log command-line flag is honoured"),
        ('"match_start"', "match start is logged"),
        ('"match_end"', "match end is logged"),
        ('"unit_spawn"', "unit spawns are logged"),
        ('"era_advance"', "era advance attempts/successes are logged"),
        ('"resources"', "resource totals are logged"),
    ]:
        check(marker in battle, f"battle.gd wires {label}", marker)


def parse_runlog(output: str) -> list[dict]:
    events = []
    for line in output.splitlines():
        line = line.strip()
        if line.startswith(RUNLOG_TAG + " "):
            events.append(json.loads(line[len(RUNLOG_TAG) + 1:]))
    return events


def last_json_line(output: str) -> dict:
    line = next((s for s in reversed(output.splitlines()) if s.lstrip().startswith("{")), "")
    return json.loads(line)


def write_run_log(events: list[dict]) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = RUNLOG_ROOT / stamp
    target.mkdir(parents=True, exist_ok=True)
    path = target / "run_log.jsonl"
    path.write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
    return path


def check_log_shape(events: list[dict], report: dict) -> dict:
    """Hard checks on the captured log; returns the timeline summary for printing."""
    check(events, "the run log recorded events")
    if not events:
        return {}
    check(events[0].get("event") == "match_start", "the first event is match_start",
          str(events[0]))
    check(events[-1].get("event") == "match_end", "the last event is match_end",
          str(events[-1]))
    monotonic = all(
        int(events[i]["seq"]) > int(events[i - 1]["seq"])
        and float(events[i]["t"]) >= float(events[i - 1]["t"])
        for i in range(1, len(events))
    )
    check(monotonic, "sequence numbers and sim timestamps are monotonic")
    counts: dict[str, int] = {}
    for e in events:
        counts[e["event"]] = counts.get(e["event"], 0) + 1
    check(counts.get("match_start", 0) == 1 and counts.get("match_end", 0) == 1,
          "exactly one match_start and one match_end", str(counts))
    durations = report.get("runlog", {}).get("durations", {})
    era_one = float(durations.get("era_one_seconds", -1.0))
    check(counts.get("unit_spawn", 0) > 0, "unit spawns were logged", str(counts))
    # The naive player only calls advance_era() when can_advance_era() allows it (same script
    # as match_duration.gd), so a match that never reaches era 1 logs no era_advance event.
    check(era_one < 0.0 or counts.get("era_advance", 0) > 0,
          "era advance attempts were logged", str(counts))
    check(counts.get("resources", 0) > 0, "resource samples were logged", str(counts))
    check(all("ok" in e and "reason" in e for e in events if e["event"] == "era_advance"),
          "every era_advance event carries its outcome and reason")

    check(report.get("suite") == "run_log" and report.get("status") == "PASS",
          "the run_log harness itself passed", str(report.get("status")))
    check(bool(durations.get("ended", False)), "the default match completed", str(durations))
    total = float(durations.get("total_seconds", -1.0))
    check(total > 0.0, "the match end timestamp was recorded", str(durations))
    check(era_one < 0.0 or 0.0 <= era_one <= total, "the era-1 time lies inside the match",
          str(durations))
    successes = [e for e in events if e["event"] == "era_advance" and e.get("ok")]
    first_success = float(successes[0]["t"]) if successes else -1.0
    era_one_at = float(durations.get("era_one_at_seconds", -1.0))
    check((era_one < 0.0 and not successes)
          or (era_one >= 0.0 and successes and abs(first_success - era_one_at) < 0.02),
          "the log's first era-advance success agrees with the battle's era-1 timestamp",
          f"log={first_success} durations={era_one_at}")
    return {
        "counts": counts,
        "total": total,
        "era_one": era_one,
        "first_attempt": next((float(e["t"]) for e in events if e["event"] == "era_advance"), -1.0),
        "first_success": first_success,
        "first_attempt_event": next((e for e in events if e["event"] == "era_advance"), {}),
        "end": events[-1],
        "resources": [e for e in events if e["event"] == "resources"],
        "spawns": counts.get("unit_spawn", 0),
        "attempts": counts.get("era_advance", 0),
        "successes": len(successes),
    }


def fmt(seconds: float) -> str:
    if seconds < 0:
        return "never"
    return f"{seconds:.2f}s ({seconds / 60:.2f} min)"


def print_breakdown(summary: dict, source: str, result: str) -> None:
    """The duration breakdown: where the match's time went, and what it was waiting on."""
    print(f"duration breakdown ({source}, result={result}):")
    print("  match start               t=0.00s")
    if summary["attempts"] == 0:
        print("  first era-advance attempt never (advance_era() is only called when "
              "can_advance_era() allows it, so no attempt - refused or not - was logged)")
    else:
        attempt = summary["first_attempt_event"]
        print(f"  first era-advance attempt t={summary['first_attempt']:.2f}s "
              f"(ok={attempt.get('ok')} reason='{attempt.get('reason')}' "
              f"xp={attempt.get('experience')} required={attempt.get('required')})")
    print(f"  first era-advance success t={fmt(summary['first_success'])}")
    end = summary["end"]
    print(f"  match end                 t={float(end['t']):.2f}s cause={end.get('cause')}")
    print(f"  time to first era advance {fmt(summary['era_one'])}")
    print(f"  match duration            {fmt(summary['total'])}")
    print("  event counts              " + " ".join(f"{k}={v}" for k, v in
          sorted(summary['counts'].items())))
    if summary["era_one"] < 0:
        if summary["attempts"] == 0:
            print(f"  time lost: the whole {summary['total']:.1f}s match went by without era 1 - "
                  "no era-advance attempt was ever logged (xp never reached the required "
                  "threshold; see the resources samples below)")
        else:
            print(f"  time lost: the whole {summary['total']:.1f}s match went by without era 1 - "
                  f"all {summary['attempts']} era-advance attempts were refused "
                  "(xp never reached the required threshold; see the resources samples below)")
    print("  resource samples (sim clock, per side):")
    for e in summary["resources"]:
        sides = " | ".join(
            f"{name}: era={s['era']} xp={s['experience']:.1f} supplies={s['supplies']:.0f} "
            f"units={s['units']} trained={s['trained']}"
            for name, s in e["sides"].items())
        print(f"    t={float(e['t']):6.1f}s  {sides}")


def summarize_replay() -> None:
    """No engine on this host: summarize the recorded default-match totals instead."""
    check(REPLAY.is_file(), "the committed replay fixture exists", str(REPLAY))
    if not REPLAY.is_file():
        return
    fixture = json.loads(REPLAY.read_text(encoding="utf-8"))
    matches = [m for m in fixture.get("matches", []) if not m.get("from_soak_log")]
    check(bool(matches), "the replay fixture records default-tier matches")
    if not matches:
        return
    totals = [float(m["total_seconds"]) for m in matches]
    limit = float(fixture.get("time_limit_seconds", 0.0))
    check(all(0.0 < t < limit for t in totals),
          "every recorded match ended inside the time limit",
          f"totals={totals} limit={limit}")
    print("no Godot binary on this host; the live RUNLOG capture is skipped "
          "(Windows step: `powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 "
          "-Suite all`, or --replay a saved run_log stdout)")
    print(f"recorded replay evidence ({REPLAY.name}), default-tier matches:")
    for m in matches:
        print(f"  seed={m['seed']} result={m['result']} "
              f"total={float(m['total_seconds']):.2f}s ({float(m['total_seconds']) / 60:.2f} min) "
              f"decided_by_clock={m.get('decided_by_clock')}")
    print(f"  totals: min={min(totals):.2f}s mean={sum(totals) / len(totals):.2f}s "
          f"max={max(totals):.2f}s - the ~5.1 min default match of issue #25; the event-level "
          "timeline (first era-advance attempt/success, resource samples) needs the engine run")


def run_live_or_replay(replay: Path | None, replay_output: str | None = None) -> None:
    if replay is not None:
        # main() reads the file itself, so a missing --replay file is an ERROR (exit 2)
        # rather than a missing-Godot SKIP; this read only runs when main() did not.
        output = replay_output if replay_output is not None \
            else replay.read_text(encoding="utf-8-sig")
        source = str(replay)
    else:
        output = run_godot(["--script", "res://tests/run_log.gd"])
        source = "live headless run"
    report = last_json_line(output)
    events = parse_runlog(output)
    summary = check_log_shape(events, report)
    if summary:
        log_path = write_run_log(events)
        notes.append(f"run log written to {log_path.relative_to(ROOT)}")
        print_breakdown(summary, f"{source}, seed={report.get('runlog', {}).get('seed', HEADLINE_SEED)}",
                        str(report.get("runlog", {}).get("result", "")))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, help="saved run_log suite stdout with RUNLOG lines")
    args = parser.parse_args()

    check_instrumentation()

    # Read --replay outside the missing-Godot FileNotFoundError skip handler: a missing
    # replay file is a usage error (ERROR to stderr, exit 2), not a missing engine.
    replay_output: str | None = None
    if args.replay is not None:
        try:
            replay_output = args.replay.read_text(encoding="utf-8-sig")
        except OSError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2

    skipped = False
    try:
        run_live_or_replay(args.replay, replay_output)
    except FileNotFoundError as exc:
        skipped = True
        notes.append(f"live run-log capture skipped: {exc}; the engine run is the documented "
                     "Windows step (`powershell -ExecutionPolicy Bypass -File "
                     "tests/run_suites.ps1 -Suite all`), never a CI blocker")
        print(f"skip  live run-log capture  {exc}")
        summarize_replay()
    except (OSError, RuntimeError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    status = "SKIP" if skipped and not failures else ("PASS" if not failures else "FAIL")
    return finish("run_log_check", status=status, extra={
        "headline_seed": HEADLINE_SEED,
        "harness": "game/tests/run_log.gd",
        "instrumentation": "game/scripts/battle.gd RUNLOG stream (match start/end, unit spawns, "
                           "era advance attempts/successes, 30 s resource samples)",
        "depends_on": ["issue #25 pacing measurement; no gameplay tuning asserted here"],
        "notes": notes,
    })


if __name__ == "__main__":
    sys.exit(main())
