# tests/ — what runs where

The Python checks in this directory are the automated, platform-independent gates. They must
stay green on **Linux CI** (the night run), e.g.:

```bash
python tests/balance_check.py
python tests/controller_check.py
# plus the other deterministic checkers in this directory; `ruff check` covers all of
# pipelines/, scripts/ and tests/ with the rule set in pyproject.toml
```

`run_suites.ps1` wraps the same checks (plus the headless Godot suites) for a Windows host:
`powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite all`.

`release_smoke.py` is the issue #10 release-evidence run: `python tests/release_smoke.py`
plays the default match headless and fails on any crash or error-log entry; with
`-Interactive` on a Windows desktop it also captures the start / mid-match era 1 / end
frames as timestamped PNGs under `reports/_release_smoke/<UTC timestamp>/` (git-ignored).
In a headless run the screenshots are reported PENDING, never taken.

`test_smoke_evidence.py` is the pass/fail smoke half of the issue #10 release evidence:
`pytest tests/ -k smoke` (or `python tests/test_smoke_evidence.py`) drives one default match
from era 0 to era 1 (XP-only era advance, PR #29) and to the match end, asserts the run
completes without fatal errors, and writes one evidence screenshot per era plus one at
match end and a `summary.json` with the timings to `reports/_smoke_evidence/<UTC timestamp>/`
(git-ignored). With a Godot binary on the host it plays `game/tests/match_duration.gd`
live headless; without one it asserts the committed replay
`tests/fixtures/smoke_default_match_replay.json` (same convention as
`default_match_pacing_check.py --replay`). The harness exits non-zero when a check fails.
Because a headless run has no rasteriser, its PNGs are labelled scripted evidence frames,
not rendered screenshots; the real windowed captures stay the Windows-only manual step
(`release_smoke.py -Interactive` / `release_screenshots.py -Interactive`, verify visually
on the Windows desktop and record hashes in the PR).

`test_match_smoke.py` is the self-contained pass/fail smoke gate (issue #10):
`python -m pytest tests/test_match_smoke.py` (or `python tests/test_match_smoke.py`) plays the
default match headless when a Godot binary is on the host and otherwise asserts the
committed replay `tests/fixtures/smoke_default_match_replay.json`. It asserts the match
starts without crash, reaches a configurable minimum duration (`--min-duration SECONDS` or
`SMOKE_MIN_DURATION_SECONDS`, default 60 s), produces no ERROR/FATAL entries in the log,
and ends cleanly on a base-fall result; the per-match durations and the log summary are
printed as evidence and the harness exits non-zero on failure.

`smoke_boot.py` (with unit tests in `test_smoke_boot.py`) is the headless boot-and-play
smoke runner for issue #10: `python3 tests/smoke_boot.py` launches the game through the
shipped entry point (`main_menu.tscn`) with `--smoke` (`game/scripts/selftest.gd`), starts a
default match, simulates a bounded window (`--seconds`, default 30 s), advances through
available player commands (camera pan, train, queue cancel, turret buy/sell, pause/resume,
era special, base upgrade, era-advance check/advance, restart), asserts zero crashes or
error-log entries, and writes `smoke_boot.log` + `report.json` under
`reports/_smoke_boot/<UTC timestamp>/` (git-ignored). On Linux CI without Godot it verifies
the static boot/command/data surface, records `engine_boot_status: "NOT VERIFIED"`, writes
the log artifact with Windows manual-verification pointers (`docs/windows-verification.md`),
and exits 0; use `--mode live` to require a Godot binary or `--replay FILE` to verify a
captured `--smoke` log.

**Windows-only verification is manual QA and never blocks CI.** The steps that need a
Windows desktop — local Windows build (`scripts/package_windows_zip.ps1`), itch.io butler
push dry-run, in-game visual playtest, gamepad/keyboard input pass — are listed in
`docs/windows-verification.md` and are each marked non-blocking manual QA. If such an item is
unrun or red at release time, record `BLOCKED` / `NOT VERIFIED`, never `PASS`.

`run_log_check.py` is the issue #25 instrumentation evidence: `python tests/run_log_check.py`
plays one default match headless through `game/tests/run_log.gd` with the battle's opt-in run
log on (`{"run_log": true}` in `setup()`, or `--run-log` on the command line), which prints one
`RUNLOG {json}` line per event — match start/end, every unit spawn, every era advance
attempt/success, and a `resources` sample every 30 s of sim time. The check folds those lines
into a run log under `reports/_run_log/<UTC timestamp>/run_log.jsonl` (git-ignored) and prints
the duration breakdown: time to the first era-advance attempt/success, match duration, event
counts and the resource samples. With a Godot binary on the host it runs live (or `--replay FILE`
a saved run_log stdout); without one the live capture is reported SKIP — the engine run is the
documented Windows step, never a CI blocker — and the recorded totals from
`tests/fixtures/smoke_default_match_replay.json` are summarized instead. It asserts the log's
shape (one match_start first, one match_end last, monotonic timestamps, agreement with the
battle's own era-1 timestamp), never a pacing band.
