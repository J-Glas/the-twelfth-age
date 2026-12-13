# Beta-Readiness Checklist — Open Beta v0.1 (polish run, 18:00 exit)

Date: 2026-12-14. Single checklist tying together the in-flight polish-run items and the
remaining known issues for the open-beta release decision. Status vocabulary:
`PASS`, `FAIL`, `BLOCKED`, `NOT VERIFIED` — work that did not run is never `PASS`.
This document references existing artifacts; it does not duplicate them. Companion
documents: `docs/release-readiness-18-00.md` (go/no-go criteria), `docs/beta-triage.md`
(issue classification), `docs/KNOWN_ISSUES.md` (player-facing gaps),
`docs/windows-verification.md` (W1–W6 manual runbook).

## 1. Linked items — status and evidence

| # | Item (PR / issue) | Status on this branch | Evidence (links) | Python check in `tests/` | Windows-only |
| --- | --- | --- | --- | --- | --- |
| 1 | **PR #29 — XP-only era advance** (mechanic half of issue #25 / `T-008`) | Implemented. `game/data/ages.json` prices the ladder in `advance_experience` only (0 / 90 / 320 XP; verified statically on this branch); gold pays only for units/turrets/reinforcement/specials. Player-facing feedback (banner, sound cue, event-log line on `era_advanced`) is the `task-41` layer on top. | `docs/decisions/2026-12-14-xp-only-era-advance-and-pacing.md`; `game/data/ages.json`; `game/scripts/battle.gd` (`can_advance_era`, `advance_era`) | `tests/era_feedback_check.py` (static wiring of the PR #29 feedback); `tests/test_smoke_evidence.py` docstring names "the XP-only rule of PR #29 / issue #25" | none (W5 uses it in-match) |
| 2 | **Issue #25 — pacing result (measured match length)** | Mechanic DONE, pace **NOT VERIFIED against the 10–15 min target**: default-tier (Veteran) matches measured **295–312 s (≈4.6–5.2 min)**, both sides reach era 2, every match ends on a destroyed base (`decided_by_the_time_limit 0`). Band asserted is 600–900 s. Recorded in the replay fixture and the decision doc; see Known Issues K1. | `docs/decisions/2026-12-14-xp-only-era-advance-and-pacing.md` ("Measured after the change" + "Re-measured after the rebase"); `tests/fixtures/smoke_default_match_replay.json` (seeds 11/23/37: 304.32 / 309.43 / 312.47 s, eras 2/2, not clock-decided); `game/data/balance.json` `match` (`double_gold` 900 s ×2, `time_limit_seconds`, `attrition`) | `tests/pacing_check.py` (band 600–900 s, seed 37); `tests/duration_check.py` (measurement only); `tests/default_match_pacing_check.py` (band read from config); `tests/test_pacing.py`, `tests/test_pacing_regression.py` | W3 human pacing-feel check on the shipped `.exe`; windowed soak per `docs/qa/SOAK_TEST.md` |
| 3 | **Issue #10 — smoke-test evidence artifact location** | Automation owned by `tests/test_smoke_evidence.py` / `tests/release_smoke.py`. Headless evidence lands in **`reports/_smoke_evidence/<UTC timestamp>/`** (one PNG per driven era + match end, plus `summary.json` with timings); windowed captures land in **`reports/_release_smoke/<UTC>/`** and **`reports/_release_screenshots/`**. `reports/_*` is git-ignored: never commit the PNGs — attach them with SHA256 hashes to the release PR description. **Absent in this checkout → `NOT VERIFIED`.** Recorded replay fallback: `tests/fixtures/smoke_default_match_replay.json`. | `tests/test_smoke_evidence.py`, `tests/release_smoke.py`, `tests/release_screenshots.py --check`; `docs/windows-verification.md` W6; fixture `tests/fixtures/smoke_default_match_replay.json` | `pytest tests/ -k smoke` (== `tests/test_smoke_evidence.py`); `tests/release_smoke.py` (headless pass/fail; screenshots PENDING without `-Interactive`) | W6 `-Interactive` captures are Windows-only; attach to the PR |
| 4 | **Issue #9 — itch.io package + player docs** | Package: `scripts/build_itch_bundle.py` + `scripts/package_release.py`; acceptance = version stamp from `game/project.godot`, no dev/test files, single-top-folder ZIP, byte-reproducible. Player docs on this branch are reconciled to the 3-era build and current keys (`R` era, `Q`/`E` turrets, `Space` special, `Esc` pause — verified in `README.md`, `docs/release/PLAYER_README.txt`, `docs/release/ITCH_BETA_KIT.md`, `docs/PLAYER_GUIDE.md`). Remaining gap: public feedback form URL still a placeholder (Known Issues K7). | `docs/release/ITCH_BETA_KIT.md`, `docs/release/PLAYER_README.txt`, `docs/release/BETA_ANNOUNCEMENT.md`, `docs/PLAYER_GUIDE.md`, `README.md`, `CHANGELOG.md` (`0.1.0-beta` entry); blockers `P1-1`/`P1-4`/`P1-8` in `docs/release/RELEASE_BLOCKERS.md` | `tests/test_itch_bundle.py`, `tests/package_release_check.py`, `tests/player_docs_check.py`, `tests/test_package_release.py` | W1 local Windows build + ZIP + fresh-folder verify; W2 `butler push --dry-run` (never a real push) |
| 5 | **Issue #17 — UX fixes (first-60-seconds beta UX polish)** | Implemented: first-run hint band (12 s, remembered per profile), era button state + plain-words refusal feedback, era-advance banner/sound/log, full key line on the pause sheet. Source of truth is shipped code (`game/scripts/hud.gd`, `game/scripts/battle.gd`); notes in `docs/qa/PLAYTEST_NOTES_FIRST_60S.md`. Manual feel check still owed (Known Issues K6). | `docs/qa/PLAYTEST_NOTES_FIRST_60S.md`; `game/tests/ux_polish_check.gd` (smoke suite); `docs/qa/HUMAN_PLAYTEST_SCRIPT.md` | `tests/test_playtest.py` (queue order-ID, era repeat guard, pause, terminal state); `tests/era_feedback_check.py` | W3 15-min `.exe` playtest; returning-profile and reduced-motion checks per `docs/qa/PLAYTEST_NOTES_FIRST_60S.md` |
| 6 | **Issue #24 — Sun Archer role** | Answered as a role, not a stat line (stat line unchanged): `preferred_target: "cloth"` + `kite_radius: 70` on `mythic_sun_archer` in `game/data/units.json` (verified statically on this branch); `_acquire_target` / `_unit_think` in `game/scripts/battle.gd` read both. Fire beats cloth, wasted on plate/shielded in `combat.multipliers`. | `docs/decisions/2026-12-13-sun-archer-lane-role.md`, `docs/decisions/2026-12-13-default-tier-and-fun-check.md` (rejected stat bump), `reports/duel_matrix.json` (0/16 before), `game/data/units.json`, `game/data/balance.json` | `tests/sun_archer_role_check.py`, `tests/test_sun_archer.py` | W5 visual pass in a real match |

## 2. Known issues and explicit gaps (carried into the release notes)

From `docs/KNOWN_ISSUES.md` (reviewed 2026-12-13 on `master` `6a4a7a7` after PR #29),
`docs/release/RELEASE_BLOCKERS.md`, and the decision docs — the gaps the checklist above
does not close:

- **K1 — Match pace misses the 10–15 min target** (issue #25): measured 4.6–5.2 min;
  `NOT VERIFIED` against the 600–900 s band; cause identified as lane-break speed
  (damage-vs-health balance, ties to #24/`T-002`), rejected levers recorded in the
  decision doc. `docs/decisions/2026-12-14-xp-only-era-advance-and-pacing.md`.
- **K2 — Era advance does not clear field/queue units and the roster stays
  cumulative**; the HUD tooltip claiming a clear is wrong (issue #21 S-3, #30, `T-008`).
- **K3 — No input lock between two era advances**: double-press can skip an era
  (QA-02, `T-007`).
- **K4 — Queue cancellation by slot index, not stable order ID** (QA-01, `T-007`);
  guarded by `tests/test_playtest.py`.
- **K5 — Era specials can damage bases** (design target: units only, `T-008`);
  counter-tuning half (20–30% soft counters, cross-era power jumps) still open
  (issue #5, `T-008`).
- **K6 — Windows-only verification not yet executed**: W1 build/ZIP, W2 butler
  dry-run, W3 15-min playtest + pacing feel, W4 gamepad/keyboard pass, W5 animation
  visual check, W6 windowed screenshots. `reports/_smoke_evidence/`,
  `reports/_release_smoke/`, `reports/_release_screenshots/` are absent in this
  checkout → `NOT VERIFIED`, never `PASS`. Runbook: `docs/windows-verification.md`.
- **K7 — Release metadata/copy placeholders**: binary stamps `0.3.0` while the release
  label is `Open Beta v0.1` (P1-1); public feedback form URL is still
  `[INSERT GOOGLE FORM URL]` (P1-8); `gitleaks` full-history scan not run on this
  host (P1-7). Window-layout crowding at unusual sizes unverified (QA-08).
- **K8 — Stale control copy in older guide/practice strings** (`E` for era): current
  table lives in `docs/KNOWN_ISSUES.md` ("Current controls"); issue #21 S-5.

## 3. Verification log (this branch, docs-only change)

- **Python checks could not be executed in this environment.** Every interpreter
  invocation relevant to the items above — `python3 tests/pacing_check.py`,
  `tests/default_match_pacing_check.py`, `tests/duration_check.py`,
  `tests/sun_archer_role_check.py`, `tests/era_feedback_check.py`, `tests/test_playtest.py`,
  `tests/test_itch_bundle.py`, `tests/package_release_check.py`, `tests/player_docs_check.py`,
  `tests/test_smoke_evidence.py` / `pytest tests/ -k smoke` — was attempted via direct
  `bash`, via the sandboxed `file_system.bash`, and via the background-process API
  (`tools.process.start`); each was rejected **before launch** with
  `tool_denied — "Tool execution denied by approval callback"`. No exit codes exist to
  report. Re-run on a host that permits the interpreter before the 18:00 decision.
- **Static confirmation instead** (read from this checkout): `game/data/units.json`
  `mythic_sun_archer` carries `preferred_target: "cloth"`, `kite_radius: 70`,
  `attack_type: "fire"` (item 6); `game/data/ages.json` prices the ladder in
  `advance_experience` 0/90/320 only (item 1); `game/data/balance.json` declares
  `difficulty.default = "veteran"`, `match.double_gold` 900 s ×2, `time_limit_seconds`
  1080, `attrition` 720 s onset (item 2); `tests/fixtures/smoke_default_match_replay.json`
  records default-tier matches of 295–312 s ending on a destroyed base (item 2/3);
  `README.md`, `docs/release/PLAYER_README.txt`, `docs/release/ITCH_BETA_KIT.md` describe
  three eras and the current keys `R`/`Q`/`E`/`Space`/`Esc` (item 4); `reports/` contains
  no `_smoke_evidence/`, `_release_smoke/` or `_release_screenshots/` directories
  (item 3, `NOT VERIFIED`).
- **Last recorded green runs** (from `docs/STATE.md` / `docs/decisions/2026-12-14-xp-only-era-advance-and-pacing.md`,
  `vibe/issue-25` rebase era): `balance` 284, `controller` 44, `assets` 597, `sim` 101
  (`decided_by_the_time_limit 0`), `difficulty` 54 (default tier 275.57–309.65 s, eras
  2/2), `smoke` 1050, `duel` 41, `export` 20 — all PASS at the last verified commit;
  the 10–15 min pace remained `NOT VERIFIED` (4.6–5.2 min) there as well.
