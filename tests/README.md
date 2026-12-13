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

**Windows-only verification is manual QA and never blocks CI.** The steps that need a
Windows desktop — local Windows build (`scripts/package_windows_zip.ps1`), itch.io butler
push dry-run, in-game visual playtest, gamepad/keyboard input pass — are listed in
`docs/windows-verification.md` and are each marked non-blocking manual QA. If such an item is
unrun or red at release time, record `BLOCKED` / `NOT VERIFIED`, never `PASS`.
