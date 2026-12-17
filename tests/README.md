# tests/ — what runs where

`test_animation_state_machine.py` is the headless animation gate for the three working eras:
`pytest tests/ -k animation` (or `python tests/test_animation_state_machine.py`) drives a
stdlib-only model of `battle.gd`'s animation state machine against the real data and manifest
and asserts the states/transitions for all nine units (both teams) plus the per-era turret
frame machine, including a scripted walk -> hit -> idle -> attack -> death frame-sequence check.
That check records each phase separately, requires only the expected cycle in each phase, and
asserts exact frame sets for idle (4), walk (8), attack (5), hit (3), and death (4). The
Windows-only manual visual checklist (watch each unit in the real build) is non-blocking manual
QA per `docs/windows-verification.md`, never a CI blocker.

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

`smoke_boot.py` (with stdlib tests in `test_smoke_boot.py`) is the headless boot-and-play
smoke runner for issue #10 and cleanly supersedes PR #143:
`python3 tests/smoke_boot.py` boots the shipped `main_menu.tscn` entry point with `--smoke`,
starts a default-tier match, exercises camera pan, train, queue cancel, turret buy/sell,
pause/resume, era special, base upgrade, era-advance check/advance and restart, then writes
`smoke_boot.log` plus `report.json` under `reports/_smoke_boot/<UTC timestamp>/` (git-ignored).
Use `--mode live --godot PATH` to require an engine, `--replay FILE` to validate a captured
log, or `--mode static` for the boot/CLI/command/data checks without Godot. Auto mode records
`engine_boot_status: "NOT VERIFIED"` when no engine is present; it never reports a live boot
as PASS. Run its tests with `python3 -m unittest tests/test_smoke_boot.py`.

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

`crunch_contract_check.py` is the 2026-12-16 crunch contract gate (owner acceptance
2026-12-17): `python3 tests/crunch_contract_check.py` asserts, without Godot, the locked
contract against `game/data/*.json` and `game/scripts/*.gd` — 4 units per age over 12 ages,
`set_game_speed(float)` in battle.gd stepping 1.00–4.00 by 0.25 with `+`/`-` routed through
it, shortcuts `1`-`4` / `Q`/`W`/`E` / Space pause / Enter evolve, a distinct HUD cost badge
and shortcut keycap, and blue/orange-plus-labels colourblind identity. The base-branch
run and every remaining failure with its cause are tabulated in
`docs/qa/CRUNCH_CONTRACT_2026-12-16.md`; a clause stays red there until the game/data and
game/scripts scopes land it, and this suite is the evidence that names it.

`music_check.py` is the issue #248 score gate: it proves the twelve era keys resolve to twelve
distinct full-loop masters with sane seams and twelve 30-second listening previews.
`game/tests/music_crossfade.gd` proves `AudioDirector` crossfades every era change. Run both with
`powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite music`; the `all` sweep
includes the same gate.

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
