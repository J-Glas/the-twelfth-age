# Integration ledger — OpenCode track vs production

Updated 2026-12-10 by the OpenCode track. One row per artefact this track has
delivered or measured, with production's verdict where one exists. A fresh
session on either side reads this before deriving integration state from git
history: production's tree and this tree have diverged, and "clean tree" on
either side says nothing about what the other holds (a trap production's own
handover records).

Production baseline at last update: `efffda7` (their master). This checkout:
`89f3aec` (master, never pushed — the remote points into the production
working tree).

| Artefact | Production verdict | Evidence | Open item |
|---|---|---|---|
| `acceptance/opencode_acceptance.gd` | **ADOPTED** as the `acceptance` suite (commit `8385dc5`) | production `reports/OPENCODE_INTEGRATION_T-G09.md`; 44 checks green there | — |
| `acceptance/opencode_probe.gd` | **ADOPTED** as `probe` (commit `8385dc5`); the 7 defects it reproduced were repaired in production's T-H02..H05 | T-G09; production `probe` suite 12/12 green | — |
| `acceptance/opencode_calibration.gd` | **DECLINED** (no oracle; its dated baseline did not reproduce after production's changes — correctly, since the tree moved) | T-G09 §"The calibration probe" | superseded by `playtesting/tools/calibrate_mirror.py`, which prints and compares rather than gating |
| `simulator/` (incl. `reference_checks.py`, `scenarios.json`) | **VALIDATED, NOT ADOPTED** as a gate (D63: one source of balance truth) | T-G09; runs green against production's own data | stays a research instrument; production can run it via the READY checkpoint |
| `tools/png_probe.py` + `ASSET_AUDIT.md` | **FINDINGS ACCEPTED AS EVIDENCE, TOOL NOT ADOPTED** | T-G09; the detached-component and min-IoU findings became REQ-H04's tasks | the tool is now committed here (`9900ef5`) if production wants to rerun it |
| `tools/static_audit.py` | **DECLINED** (findings already consumed by milestone H tasks) | T-G09 | — |
| Design docs (`GAME_DESIGN.md`, `ROSTER_SPECIFICATIONS.json`, `AI_DESIGN.md`, 10-era plan) | **DEFERRED TO DESIGN TARGET** (D64) | T-G09 | the six personalities are the marathon's MB-03 package, measured against production data |
| `INTEGRATION_HANDOFF.md` / `INTEGRATION_TASKS.json` | **READ**; tasks consumed by production milestones G–J | production log (T-001..T-009, T-010/T-014/T-026 families) | remaining cards re-derivable from `REBASELINE_efffda7.md` |
| `BALANCING_REPORT.md`'s candidate `defense_v7` | **DATA HALF ADOPTED** (base guard 100/14/1.2 + spearman 52/16 via T-G08/T-H09; spearman change recorded unproven in-game); rules half superseded by production's own attrition design (D72) | production `reports/BASE_DEFENCE_T-H09.md` | none: the lab re-baseline closes the question honestly |
| `audio/` pack (190 WAVs + guides) | **ADOPTED** (production T-L05: "the delivered 190-file audio pack is the soundscape") | production DEV_STATE 2026-12-09 22:40 | — |
| `playtesting/` laboratory (4 commits) | **NOT RECEIVED** — production's T-M03 names three of four; the core `3570c5a` was never named | `git cat-file -t` in production: all four absent | **READY**: `READY/2026-12-10-playtesting-lab.md` (six-commit pick, acceptance numbers, rollback) |
| Playtesting tools (`verify_claims.py`, `calibrate_mirror.py`) + `research/opencode/tools/` + `audio/tools/sync_audio.ps1` | **WERE UNTRACKED HERE** — the root ignore pattern swallowed every nested `tools/`; reports referenced uncommitted files | `9900ef5` fixes it | included in the READY pick |
| Re-baselined findings (`89f3aec`) | **PENDING PICK** — measured against production's own `efffda7` | `REBASELINE_efffda7.md` | the four OPEN items: opening contest (PT-R01/R02), attrition lane tie (PT-R07), dead late roster (PT-R06), income-difficulty non-conversion |

Delivery convention, restated for the next session on either side: this
checkout never pushes (its `origin` is a path into the production working
tree); production consumes by cherry-pick under its own gates; a READY manifest
names the exact commits, the acceptance commands and the rollback; and the
verdicts above are production's to update when they consume.
