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

`test_era_advance_xp.py` is the Python regression suite for XP-only era advance (PR #29 /
issue #25): `python3 -m unittest tests/test_era_advance_xp.py` (or `pytest
tests/test_era_advance_xp.py`) locks in that era advance is gated on experience alone (no
gold/supplies or other resource gate), follows PR #29's cumulative-threshold XP contract
(strictly increasing `advance_experience` thresholds, no supply spend, experience not
deducted), and updates both simulation state and HUD presentation for the new era across
`game/data/`, `game/scripts/battle.gd`, `game/scripts/hud.gd`, and `soak_perf.SimBattle`.
Its final test runs `game/tests/opencode_acceptance.gd` headless when a Godot binary is
present and is skipped cleanly on hosts without Godot (Windows/engine-host step, non-blocking).

**Windows-only verification is manual QA and never blocks CI.** The steps that need a
Windows desktop — local Windows build (`scripts/package_windows_zip.ps1`), itch.io butler
push dry-run, in-game visual playtest, gamepad/keyboard input pass — are listed in
`docs/windows-verification.md` and are each marked non-blocking manual QA. If such an item is
unrun or red at release time, record `BLOCKED` / `NOT VERIFIED`, never `PASS`.
