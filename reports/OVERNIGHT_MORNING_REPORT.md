# Overnight run — morning report

**Repository:** `age-evolution` (private), branch `master`
**Run range:** `1f1ade0` → HEAD, ten commits, 0 EUR spent, nothing pushed
**Machine state:** no Godot or exported-build process running, working tree clean

## Result in one paragraph

All eight open tasks are complete. The game now draws nine pixel-art units from a
licence-verified CC0 pack, the simulation is unchanged, the ease ladder has five tiers that
differ in what the AI decides, the HUD survives every name the data can put in it, the era
special has its own visible effect, the tree is lint-clean, and the Windows build plays a full
match on its own. The one open item is human art review: all 45 animation cycles are
`PROVISIONAL`, because no person has looked at them yet.

## Status

| Task | State | Evidence |
| --- | --- | --- |
| Unify names | done, `13e912b` | `Melee/Ranged/Heavy`, `Orbital Sci-Fi` |
| Fix the REQ-L02 ledger error | done, `13e912b` | `controller_check.py` 44/44 |
| Refactoring and zero lint | done, `95cb01a` | FX layer extracted, `TestHarness` shared, ruff 39→0, gdlint 49→0 |
| Five difficulty tiers | done, `0bf58c7` | suite `difficulty`, 45 checks, whole matches per tier |
| Nine unit sets from a free CC0 pack | done, `134559b`, `3c2d264` | 324 frames, gate PASS, self-test blocks 9/9 mirrors |
| HUD and audio polish | done, `29a906b` | four visual defects found in renders and fixed |
| QA screenshots | done, `6c068bb` + re-rendered | six 1280x720 engine renders |
| `AgeEvolution.exe` | done, this commit | 124.3 MB, export suite 20 checks PASS |

## Commits this run

```
13e912b refactor(vocab): the roster says Melee/Ranged/Heavy and era 3 says Orbital Sci-Fi
95cb01a refactor: the field stops drawing, the suites stop repeating themselves...
0bf58c7 feat(difficulty): five tiers that differ in what the AI decides
29a906b polish(ui): the corner stops clipping, the footer stops hiding...
6c068bb qa(screens): six engine renders, inspected one by one
903acde docs(plan): WP4 is blocked on 432 frames no free pack ships
f5f54a2 build(export): a Windows build that plays itself to victory
7ef7237 docs(plan): name the two commit hashes the tables still owed
134559b feat(art): a licence-verified CC0 unit pack, and the pipeline that translates it
3c2d264 feat(units): nine pixel-art units, an unchanged simulation, and stricter asset checks
```

## Numbers

| Measure | Value |
| --- | --- |
| GDScript | 47 files, 20,734 lines |
| Python | 59 files, 14,814 lines |
| Test suites | **12**, all PASS: balance 281, assets 594, smoke 946, sim 85, guide 519, guide_playtest 316, duel 41, perf 14, probe 12, acceptance 45, difficulty 45, export 20 |
| `controller_check.py` | PASS, 44 checks |
| `ruff` | 0 findings |
| `gdlint` | 0 problems |
| Pack gate | PASS, 339 frames, 0 blocking; self-test blocks 9 of 9 mirrored sheets |
| `sim` golden match | unchanged hash: the art changed, the rules did not |

## The art, and what it is

| Item | Fact |
| --- | --- |
| Source | *Cryptkin Free* by callmenath, CC0 1.0, from OpenGameArt |
| Content used | a knight and a slime, 16x16, idle, walk, attack, hurt, death, all facing right |
| Frames shipped | 324 = 9 sets x 5 cycles x 2 teams, 256x256, feet on row 254, body centred |
| Role mapping | melee and ranged: the knight at 11x and 10x; siege (Heavy): the slime at 16x |
| Team palettes | 62% colourisation toward blue or orange, luminance preserving |
| Era palettes | warm, golden and cold multipliers on the drawing |
| Portraits | 64 px per unit, from the pack's idle frame at 4x |
| Facing measurement | +0.088 mean face bias over 312 readable frames |

## Licence summary

`assets/packs/LICENSES.json`, all cleared for a commercial Steam release, no royalties:

| Entry | Kind | Licence |
| --- | --- | --- |
| `cryptkin-free` | assets (the nine unit sets) | CC0-1.0 |
| `comfyui-flux2-klein-era-art` | generated art (12 era plates) | Apache-2.0 |
| `comfyui` | tool | GPL-3.0, tool use only |
| `sprite-forge` | tool | MIT |

`THIRD_PARTY_NOTICES.txt` ships inside the build, and the export suite verifies that the build
reads it. Budget: 0 EUR, enforced by the registry.

## Screenshots

`reports/screenshots/`, 1280x720, rendered off-screen, never taking focus:

| File | Shows |
| --- | --- |
| `overnight_menu.png` | the five-tier selector and the chosen tier in words |
| `overnight_era0_mythic.png` | stone and bronze HUD, the new units in the lane |
| `overnight_era1_arcane.png` | iron and gold HUD, same field aged |
| `overnight_era2_orbital.png` | slate and cyan HUD, nine cards in two rows |
| `overnight_unit_lineup.png` | all nine units on one field, right-facing, feet on the ground |
| `overnight_special_vfx.png` | Solar Cataclysm's strike columns in combat |

## Windows build

- `game/export/windows/AgeEvolution.exe` — 124.3 MB, PCK embedded, release template
- `scripts/verify_export.ps1` → `export` suite PASS (20 checks): started without the editor,
  played 509 s, result `victory`, restarted cleanly, notices present, version resource and
  packed settings both name "Age Evolution" 0.3.0
- Windowed rendering is PENDING by design; `scripts/verify_export.ps1 -Interactive` exercises it

## Open items, stated plainly

1. **Art review.** All 45 cycles are `PROVISIONAL`. A person must look at the nine sets and
   record the verdict in `reports/human_acceptance_phase03.json`. No script may write
   `ACCEPTED`.
2. **Role readability.** Melee and ranged share one drawing at two scales. A player reads the
   role from the HUD card and from the projectile, not from the silhouette. A second CC0
   character in the same style would fix it; that is a style decision for the owner.
3. **Era strength.** Era tints on a unit are subtle. The era reads loudly in the HUD and in the
   plates, and quietly on the units.

## Nothing was cheated

No assertion was skipped, deleted or weakened without an owner decision recorded in
`docs/OVERNIGHT_PLAN.md`. The three count limits that moved with the roster became exact
equality checks against the data, which is stricter than the floors they replaced. The commit
hooks (identity, secrets, duplication, ruff, gdlint, test-integrity) ran on every commit and
passed every time. Nothing was downloaded that was not a static image file; no third-party
script or binary was executed.

## Re-verification, 2026-12-11 at `0dd37b0`

The stack was re-run at the current HEAD in a later pass. No repair was needed and no code
changed: 12/12 suites PASS with the same check counts, `controller_check.py` 44 PASS,
`gates check` 5/5 (duplication 0.14 %, ruff 59 files, gdlint 47 files), `Godot --check-only`
clean on 47 scripts, asset-pack gate 7 packs / 339 frames / 0 blocking, notices regeneration
byte-identical, `gitleaks git` no leaks in 142 commits, `verify_export.ps1` 20 checks with a
509.32 s match played to `victory`. `ae security` reports one medium finding: the repository
has no root `LICENSE` file, which is an owner decision and not a gap this run may close.
Details are in `docs/OVERNIGHT_PLAN.md`, section "Re-verification pass 2".

## Polish closure, 2026-12-11 at `bbebaf8`

A later pass closed the two remaining plan items that were code defects instead of owner
decisions. Both are play-visible, and both were listed in the plan as observation 4 and 5:

- A floating damage number on a unit at the screen's right edge was cut by it. The label is now
  clamped to the camera's span, not the lane's width, and `_test_damage_number_border` holds it
  with four checks. The check was run against the unclamped code first and failed 4 of 4, so it is
  a check that can fail.
- The menu footer ended with "Provisional cycles are flagged in units_manifest.json", which is
  pipeline prose on a screen a player reads. The sentence is gone, and a new `REQ-L05` check fails
  the smoke suite if any menu label names `units_manifest` or a `.json` file.

The stack was re-run at this HEAD: 12/12 suites PASS with 2,926 checks (smoke 949 → 954, five
added, none removed), `controller_check.py` 44 PASS, `ruff` 0, `gdlint` 0, `gates check` 5/5
(`gitleaks` no leaks in 146 commits), `Godot --check-only` clean on 47 scripts, notice
regeneration byte-identical.

The six committed frames still show the previous tree on these two cosmetics, because a fresh
capture needs a window and this pass measured that the headless build has no rasteriser. The
re-render is pending, not claimed.
