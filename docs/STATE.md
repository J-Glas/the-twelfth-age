# STATE — The Twelfth Age (Open Beta v0.1)

Persistent session state. Update this file, `docs/TASKS.md` and
`docs/factory/BETA_DECISIONS.md` in the commit of the task that changes them.
Never record a status other than `DONE`, `TODO`, `BLOCKED`, `PASS`, `FAIL`, `NOT VERIFIED`.

## Now

| Field | Value |
| --- | --- |
| Phase | Stage 01/02 — visual parity and gameplay alignment for Open Beta v0.1; the pixel package is in the game (`T-013`), a new match starts on Tier 2 Normal (`soldier`, issue #240) and the era ladder is climbed with experience only (issue #25) |
| Target release | Windows `.zip`, itch.io `The Twelfth Age - Open Beta v0.1` |
| Feature freeze | Sunday 18:00 CET |
| Open `P0` tasks | `T-002`, `T-006` .. `T-009` |
| Next task | `T-006` (mount turrets onto stacked slots on base towers with distinct era bases and damage states; `T-002` waits for owner CC0 packs in `assets/packs/`). `T-008` keeps its remaining half: role counters, era power jumps, specials hitting units only, and the 10-15 min pace its measurement does not reach (era-clear on advance landed with issue #170) |
| Budget | 0 EUR |
| Last verified commit | `ab48be8` (`agentops: TTA balance: mega counterable + difficulty restagger 2x/4x (#240)`); this working tree carries the current-state documentation update and its validation below |

## Verified evidence

| Gate | Status | Evidence |
| --- | --- | --- |
| Pixel package integrated (`T-013`) | `DONE` | `pipelines/phase11_pixel_assets.py` stages 432 unit frames (9 sheets) and 36 structure files from the art repository's pixel package; `scripts/sync_game_assets.py --check` reports the tree up to date; 4 base damage states and both team takes wired; turret sheets drawn idle/aim/fire/recoil; 5 screenshots `reports/screenshots/beta_pixel_*.png`; `run_suites.ps1 -Suite all` 11/12 PASS, `export` blocked because no build exists in this checkout |
| `python tests/controller_check.py` | `PASS` | 44 checks, `{"suite": "controller", "status": "PASS"}` |
| Static doc consolidation (`T-001`) | `DONE` | Byte-identical `cmp` against `origin/devin/release-kit`, `../age-evolution-qa-audit`, `../age-evolution-ux-polish` |
| Pixel backdrops & ground line (`T-003`) | `DONE` | `assets/phase09/` synced, `_art_line` removed, `TEXTURE_FILTER_NEAREST` verified, 12/12 Godot suites + `ruff` + `gdlint` + `jscpd` + `gitleaks` PASS |
| Era Special pixel VFX (`T-004`) | `DONE` | Zero `Polygon2D` in `battle_fx.gd`, pixel bolt/lance/plasma sprites verified in `beta_t004_era0..2_vfx.png`, 12/12 Godot suites + `controller_check` + `ruff` + `gdlint` + `jscpd` + `gitleaks` PASS |
| Pixel 9-slice HUD & AoW1 cards (`T-005`) | `DONE` | 26 pixel 9-slice plates generated (`pipelines/phase10_hud_pixel.py`) and synced; zero `StyleBoxFlat` in battle HUD; `TEXTURE_FILTER_NEAREST`; 3 era themes and icon/gold cards verified in `beta_t005_era0..2.png`; 12/12 Godot suites + `controller_check` + `ruff` + `gdlint` + `jscpd` + `gitleaks` + `--check-only` + `generate_third_party_notices.py --check` PASS |

| Documentation checks for issue #240 current-state update | `PASS` | `python3 tests/player_docs_check.py` 1992 checks and `python3 tests/controller_check.py` 44 checks, no failures |

| Issue #240 current difficulty ladder and mega balance | `DONE` | `game/data/balance.json` keeps the five stable ids while displaying Easy, Normal, Harder, Nightmare and Impossible; the current default is Tier 2 Normal (`soldier`). Easy inherits the former Normal policies, Normal inherits the former Harder policies at the measured resource scale, Harder requires mixed play, and Nightmare/Impossible receive explicit escalating resource advantages. Impossible's era-lead cap keeps its economy on armies. Mega cost, health, damage and population weight are tuned together so a prepared defence can answer one. Canonical evidence: `reports/issue240_balance_evidence.json`. Validation on the documentation worktree: `balance` PASS (2398 checks), `mega_balance` PASS (27 checks); `difficulty` `NOT VERIFIED` (headless run timed out after 600 s before its summary, after the ladder and tier-decision checks passed). Historical `T-014` evidence remains unchanged and describes the pre-#240 Tier 3 default |

| Default tier and Spass-Check (`T-014`, historical before issue #240) | `DONE` | `game/data/balance.json` declares `difficulty.default = "veteran"`, the tier `docs/factory/BETA_DECISIONS.md` locks; `game/tests/difficulty.gd` reads that locked rung out of the decision file (3 checks) and plays the default tier on seeds 11/23/37 (4 checks: the match ends, it ends on a fallen base, it lasts >= 120 s, and each side loses >= 10 units); `difficulty` 52 checks, `balance` 281, `sim` 90, `duel` 41 all PASS; measured findings and the rejected archer tuning in `docs/decisions/2026-12-13-default-tier-and-fun-check.md`; follow-ups #24 (Sun Archer) and #25 (era advance and pacing) carry the measurements |

| Era roster replacement (issue #170) | `DONE` | Each era offers exactly its 3 units (keys 1-3) and 3 turret choices (Q/W/T, primary key unchanged); advancing clears earlier-era field units on both sides, refunds their queued orders in full, leaves built turrets standing and unlocks the new era immediately; `era_roster` 133 checks PASS through all 3 eras plus the enemy-advance mirror; screenshots `reports/screenshots/issue170_era0.png`..`era2.png`; golden match re-recorded in the same change (scenario file unchanged); see `docs/decisions/2026-12-14-era-roster-replacement.md` |

| XP-only era advance and pacing (issue #25) | `DONE` | `game/data/ages.json` prices the ladder in `advance_experience` alone, `game/data/balance.json` declares `match.double_gold` (900 s, x2) and `time_limit_seconds` 1200 with `attrition` at 600 s / 0.25 %; `difficulty` 54 checks publish the default-tier rows (275.57-309.65 s, both sides at era 2, `decided_by_the_time_limit 0`), `sim` 101 checks (`decided_by_the_time_limit 0`, `ended_on_a_destroyed_base 5`), `balance` 284, `smoke` 1050, `guide` 519, `guide_playtest` 318, `duel` 41, `assets` 597, `perf` 14, `probe` 12, `acceptance` 45, `base_defence` 11, `controller` 44, `export` 20 (era 1/1 in the exported build) PASS, measured on the rebase onto master (issue #28); `ruff` + `gdlint` + `Godot --check-only` + `generate_third_party_notices.py --check` PASS; the 10-15 min pace is `NOT VERIFIED` (measured 4.6-5.2 min) and is recorded in `docs/decisions/2026-12-14-xp-only-era-advance-and-pacing.md` |

## Blockers

None on this branch. On `master` as of `ef89884` the project did **not** compile: the inner
`class TeamBadge` in `game/scripts/hud.gd` hid the global `class_name TeamBadge` in
`game/scripts/team_badge.gd`, and Godot refused the parse
(`Class "TeamBadge" hides a global script class`). Because `hud.gd` is loaded by `battle.gd`,
which is loaded by `main_menu.gd`, no scene could load and the game did not start. The fix
renames the inner class to `BadgeWidget` and adds the `class_names` gate, which fails when an
inner class name equals a global class name. The node the widget is added to keeps the name
`"TeamBadge"`, because the node name is what the geometry suites read.

The compile is the check that matters for the release:
`godot --headless --path game --quit` must print no `SCRIPT ERROR`. Run it before any
release build.

## Guardrails active in this phase

- Budget 0 EUR. Private repositories only. Never touch `netcup-vps` or `~/.agents/`.
- Static assets only (`PNG`, `WAV`, `OGG`, `TTF`, `OTF`, `JSON`, `TXT`, `LICENSE`).
  Never run a third-party script or binary.
- Every Godot CLI run is `--headless` and windowless.
- Never weaken or skip a test. Max 3 repair attempts per blocker, then set `BLOCKED`.
- `docs/DEV_STATE.json` and `docs/BACKLOG.json` stay the canonical machine ledgers.
  `docs/TASKS.md` is the beta working ledger and does not replace them.
