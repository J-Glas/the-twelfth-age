# tests/ — what runs where

`test_animation_state_machine.py` is the headless animation gate for the three working eras:
`pytest tests/ -k animation` (or `python tests/test_animation_state_machine.py`) drives a
stdlib-only model of `battle.gd`'s animation state machine against the real data and manifest
and asserts the states/transitions for one representative unit per era plus the per-era turret
frame machine. The Windows-only manual visual checklist (watch each unit in the real build) is
non-blocking manual QA per `docs/windows-verification.md`, never a CI blocker.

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

`scripts/balance_sim.py` is the deterministic headless balance measurement added for the
2026-12-13 beta report. Run `python3 scripts/balance_sim.py` from the repository root; it writes
`reports/balance_sim_2026-12-13.json` and validates the duel matrix and match summaries. Its focused
regression tests are `python3 tests/test_balance_sim.py`.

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

`test_ai_match_smoke.py` is the AI-vs-AI half of the issue #10 smoke gate:
`python -m pytest tests/test_ai_match_smoke.py` (or `python tests/test_ai_match_smoke.py`)
runs `game/tests/ai_match_smoke.gd` headless with both sides AI-driven at the fixed seed 12345
on the default tier, stepping the real simulation in a tight loop (accelerated time scale, no
rendered frames). It asserts the engine exits 0, the log carries no ERROR/FATAL/SCRIPT ERROR
entries, the match reaches its end state or the 18-minute target with a reported result, at
least one era transition happened and combat happened (units trained and killed), all inside a
5-minute wall-clock budget, and it writes the engine log plus the JSON report to
`reports/_ai_match_smoke/<UTC timestamp>/` (git-ignored) as release-note evidence. A Godot
binary is required (pinned console exe, `GODOT` env var or godot/godot4 on PATH); running the
same smoke against the Windows `.exe` build is the documented manual Windows step, never a CI
blocker. The screenshot-capture half of issue #10 stays with `release_smoke.py -Interactive`.

**Windows-only verification is manual QA and never blocks CI.** The steps that need a
Windows desktop — local Windows build (`scripts/package_windows_zip.ps1`), itch.io butler
push dry-run, in-game visual playtest, gamepad/keyboard input pass — are listed in
`docs/windows-verification.md` and are each marked non-blocking manual QA. If such an item is
unrun or red at release time, record `BLOCKED` / `NOT VERIFIED`, never `PASS`.

`test_pacing_regression.py` is the durable regression gate for issue #25 pacing and the
PR #29 XP-only era advance: `python -m pytest tests/test_pacing_regression.py` (or
`python tests/test_pacing_regression.py`) plays one default match headless/simulated with
no GUI and no real-time wait - the fast-forward hooks are the engine harness's
`battle.step(1/60)` loop (live mode, when a Godot binary is on the host) and the
pure-Python whole-second simulation driven by `game/data/*.json` (always runs, no engine
needed) - and asserts (a) the match reaches era 1, (b) the match duration lands in the
10-15 minute (600-900 s) band of `docs/factory/BETA_DECISIONS.md`, and (c) an era advance
is still gated and paid by experience alone (behavioural checks on the advance predicate
plus static checks that `battle.gd`'s `can_advance_era`/`advance_era` never touch
`supplies` and `ages.json` prices the ladder in `advance_experience` only). With no Godot
binary the live half is reported SKIP with a note - the engine run is the documented
Windows step, never a CI blocker - and the simulation carries the hard checks. A negative
pytest case proves the gate is not vacuous: tampered pacing data (early attrition, an
unreachable era-1 threshold) must fail.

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
