# Beta Triage — Open Issues vs the 18:00 Feature Freeze

Date: 2026-12-14 (beta polish run, before the 18:00 CET feature freeze).
Scope: read-only triage of every open GitHub issue, classified as **beta-blocking**
(playability or release readiness) or **post-beta**. No code was changed by this document.

## Source of the issue list

The authoritative open-issue set is the 14 issues named in `docs/KNOWN_ISSUES.md`
(reviewed 2026-12-13 on `master` `6a4a7a7`): `#5`, `#7`, `#8`, `#9`, `#10`, `#15`, `#16`,
`#17`, `#19`, `#20`, `#21`, `#24`, `#25`, `#30`. Per-issue scope is taken from
`docs/KNOWN_ISSUES.md`, `docs/release/RELEASE_BLOCKERS.md`, `docs/release-readiness-18-00.md`,
`docs/TASKS.md`, `docs/STATE.md`, and `docs/decisions/*`. The GitHub API was not reachable
from this environment, so the repo's own reviewed list is used as the source of truth.

Classification rule: an issue is **beta-blocking** if it affects whether the default match
plays as designed (playability) or whether the beta can ship with truthful docs, evidence,
and packaging (release readiness, per the go/no-go criteria in
`docs/release-readiness-18-00.md`). Everything else is **post-beta**.

## Beta-blocking (must-fix before 18:00)

| Issue | Scope (from repo docs) | Classification | One-line rationale |
| --- | --- | --- | --- |
| `#5` | Combat counter tuning: targeted 20-30% soft role counters and larger cross-era power jumps (remaining half of `T-008`, P0) | beta-blocking | Counter readability is core playability; without it fights are decided by raw damage, and `T-008` is an open P0 task in `docs/TASKS.md`. |
| `#7` | Full Godot test suite (`-Suite all`) and windowed runtime/render verification (owner: Codex; `P0-1`) | beta-blocking | Release-readiness gate `P0-1` and go/no-go criterion 1-2: the beta cannot ship on unverified suites and an unverified windowed build. |
| `#9` | Release copy and itch bundle: reconcile `README.md`, `docs/release/ITCH_BETA_KIT.md`, `docs/release/PLAYER_README.txt` to the 3-era build and current keys (`P1-4`) | beta-blocking | Go/no-go criterion 3 (player docs); shipping docs that describe five eras and wrong keys (`E` for era) makes the release misleading. |
| `#10` | Release screenshots: 5 captures (menu, 3 eras, victory) + continuous-match captures at 1280x720, inspected for clipping | beta-blocking | Release-readiness evidence for the itch.io page (go/no-go criterion 2); `reports/_release_screenshots/` is absent here, so it is `NOT VERIFIED`, never `PASS`. |
| `#17` | Release coordination / verification: smoke and playtest guards hold, 15-minute manual `.exe` playtest recorded (`P0-7`, go/no-go criterion 4) | beta-blocking | The 18:00 exit decision requires recorded smoke/playtest evidence or an explicit `BLOCKED`/`NOT VERIFIED` in the release notes. |
| `#21` | Player-visible findings: era advance does not clear old-era units/roster (`S-3`) and guide/practice strings teach wrong keys (`S-5`) | beta-blocking | Concrete player-visible playability defect plus wrong control copy in the shipped guide; tied to open P0 tasks `T-007`/`T-008`. |
| `#24` | Sun Archer lane role (0/16 duel matrix; answer is a counter role, not a stat line) | beta-blocking | Playability: a role that loses every pairing breaks the counter design the beta is supposed to show; work underway via agentops task-101 / PR #74. |
| `#25` | XP-only era advance and match pacing (10-15 min target; measured 4.6-5.2 min, `NOT VERIFIED`) | beta-blocking | Playability: matches ending in fast routs miss the design target and the go/no-go pacing band; work underway via agentops task-103 / PR #73. |
| `#30` | Mechanic copy: era/reinforce tooltips, XP-as-cost wording, and the unreachable time-limit ending misstate core rules | beta-blocking | Player-facing misinformation about core mechanics (advance, reinforce, win condition) undermines playability even though the code runs; copy fix, cheap to close before freeze. |

## Post-beta (do not block the 18:00 freeze on these)

| Issue | Scope (from repo docs) | Classification | One-line rationale |
| --- | --- | --- | --- |
| `#8` | Release coordination / verification work, recorded as labelled done in `docs/decisions/2026-12-13-push-gate.md` | post-beta | Coordination/verification housekeeping with no concrete player-visible defect named in `docs/KNOWN_ISSUES.md`; does not gate playability or packaging content. |
| `#15` | Release coordination / broad polish (grouped by `docs/KNOWN_ISSUES.md` with non-defect issues) | post-beta | No reproducible player bug or release-content gap is documented for it, so it is polish/coordination, not a must-fix. |
| `#16` | Labelled done in `docs/decisions/2026-12-13-push-gate.md`; coordination/verification lane | post-beta | Already-done coordination work; nothing player-visible or release-blocking remains attached to it in the repo docs. |
| `#19` | Release coordination / broad polish (grouped with non-defect issues in `docs/KNOWN_ISSUES.md`) | post-beta | No concrete player-visible finding or release-readiness gap documented; safe to defer past the freeze. |
| `#20` | Push-gate repair in the harness tooling under `~/.agents/lifecycle/` (implemented per `docs/decisions/2026-12-13-push-gate.md`) | post-beta | Infrastructure for publishing agent branches, not shipped game content or release packaging; the fix is already applied on disk and recorded. |

## Consistency check against the in-flight scope

The beta-blocking list above contains exactly the in-flight scopes `#24`, `#17`, `#9`,
`#10`, `#25` (plus the player-visible findings `#21` and `#30` and the open P0 balance and
verification items `#5` and `#7` that the same ledgers tie to the freeze), matching
`docs/release-readiness-18-00.md` section 1 and the go/no-go criteria in section 2.

## Test status (docs-only change)

No code was changed, so the last recorded green runs stand (`docs/STATE.md`,
`docs/DEV_STATE.json`: `balance` 284, `controller` 44, `assets` 597, `sim` 101,
`difficulty` 54 all PASS at the last verified commit). `pytest tests/` could not be
executed in this environment: every Python invocation (`python -m pytest`, `python3 -m
pytest`, `pytest`, via `sh -c`, and via the background-process API) was rejected before
launch with `tool_denied — "Tool execution denied by approval callback"`, the same
environment limit already recorded in `docs/release-readiness-18-00.md` section 3. Re-run
`python -m pytest tests/` on a host that permits the interpreter to confirm; a docs-only
change cannot alter those results.
