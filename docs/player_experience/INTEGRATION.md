# Player experience package — integration notes

Lane: `devin-pilot/player-experience` (charter: `DEVIN_PLAYER_EXPERIENCE.md`).
Ancestry:
- `origin/main` merge-base: `be23aa5`
- Branch charter commit: `08272d1`
- Initial package commits: `319bbd8`, `d2f6523`, `88c98f2`
- Phases A–G commits:
  - Phase A (`9d50234`): Real-scene functional playtesting suite (`guide_playtest`) & 3 defect fixes
  - Phase B (`3216a80`): Intelligent read-only guided practice coach (`PracticeCoach`)
  - Phase C (`55abb10`): Standalone educational mastery system (`GuideMastery`, `page_mastery.gd`)
  - Phase D (`b92bf59`): Isolated post-battle educational analysis (`PostBattleAnalyzer`, `post_battle_analysis.{gd,tscn}`)
  - Phase E (`23fc98f`): Complete EN/DE localization for units, eras, turrets, blurbs, coach, analysis & localized search
  - Phase F (`c10027e`): Live `Battle` strategy audit & altered-balance fixture verification
  - Phase G (`2cff8a7`): Visual polish (`page_mastery.gd` scroll, `practice.gd` panel placement) & rendered evidence at `1024x768`, `1366x768`, `2560x1440`

The package is strictly additive. No existing production gameplay file under `game/` is modified (rules, balance, AI, HUD, animation, export, controller, and shared test runners are untouched; `docs/GOLDEN_MATCH.json` and the `sim` fingerprint are unchanged).

## What the player gets

| Surface | Scene | What it does |
|---|---|---|
| First-battle briefing | `res://scenes/guide/onboarding.tscn` | 11 short steps with live recruiting demo, "Tell me more", skip at any step (`Esc`), replay from final step, EN/DE toggle. |
| Guided practice | `res://scenes/guide/practice.tscn` | Runs real `battle.tscn` against standard AI with a read-only `PracticeCoach`: 6 non-blocking goals, progressive hints, beginner mistake detection (supply hoarding, idle field under attack, unprotected ranged units, pop cap, era gap, reinforce-before-advance caution, low base HP), recovery hints, anti-repetition, hide (`F1`), dismiss/restore, restart (`R`), and post-battle analysis launch on match end. |
| Field guide — Units | `res://scenes/guide/field_guide.tscn`, tab 1 | All 12 units with localized EN/DE names & blurbs, localized search, era/role filters, bidirectional sorting, derived stats/traits/situations, and side-by-side comparison. |
| Field guide — Eras | tab 2 | All 5 eras with localized names/blurbs, income, base health, turret, advance cost, payback math, and clickable unit links. |
| Field guide — Strategy | tab 3 | 8 lessons with live calculators/tables and explicit "limits of this advice" boxes. |
| Field guide — Mastery | tab 4 | Standalone educational progress tracker: milestones, practice checklist, read lessons, studied eras, recommended lessons, replay briefing/practice triggers, and confirmed reset. Strictly educational — no rewards, currencies, unlocks, or combat modifiers. |
| Field guide — Glossary | tab 5 | 22 terms, searchable in EN or DE. |
| Post-Battle Analysis | `res://scenes/guide/post_battle_analysis.tscn` | Isolated educational debrief using only `Battle.snapshot()` and optional `PracticeCoach` observations. Clearly separates **Measured** facts, **Inferred** takeaways with clickable Field Guide lesson links, and **Not Measured** telemetry limits. |

## Files (all additive to `main`)

    game/data/guide/guide_content.json          manifest of steps, lessons, terms, practice goals
    game/data/guide/guide_strings.json          EN + DE string table (including unit/era/turret names & blurbs)
    game/scripts/guide/guide_catalog.gd         read-only adapter over GameData / Battle
    game/scripts/guide/guide_text.gd            isolated EN/DE string table, localized helpers, number formatting
    game/scripts/guide/guide_ui.gd              Heavy-Ink widgets built on ui_theme.gd
    game/scripts/guide/practice_coach.gd        read-only intelligent guided practice coach
    game/scripts/guide/guide_mastery.gd         educational mastery state model & scoped persistence
    game/scripts/guide/post_battle_analyzer.gd  read-only Battle.snapshot() analyzer (measured/inferred/not-measured)
    game/scenes/guide/field_guide.{gd,tscn}, page_units.gd, page_eras.gd,
                      page_strategy.gd, page_mastery.gd, page_glossary.gd
    game/scenes/guide/onboarding.{gd,tscn}
    game/scenes/guide/practice.{gd,tscn}
    game/scenes/guide/post_battle_analysis.{gd,tscn}
    game/tests/guide_check.gd                   headless unit/data/UI suite ("guide")
    game/tests/guide_playtest.gd                real-scene interaction, coach, mastery, analysis, i18n & altered-balance suite ("guide_playtest")
    game/tests/guide_capture.gd                 rendered screenshot capture (Xvfb)
    docs/player_experience/main_menu_hook.patch NOT applied (verified clean)
    reports/player_experience/screens/{1024x768,1280x720,1366x768,1920x1080,2560x1440}/*.png

## Runtime & compatibility contracts

- **Read-only `GameData`**: `shared()`, `ok()`, `data_dir`, `load_all()`, `unit_rows`, `unit()`, `era()`, `era_count()`, `roster()`, `unit_role()`, `role_glyph()`, `is_provisional()`, `recruitment()`, `attack_multiplier()`, `balance`.
- **Read-only `Battle`**: `base_upgrade_cost(side)`, `snapshot()`, `economy`, `SIDE_PLAYER`, `SIDE_ENEMY`, `units_of()`, `turrets_of()`, `supplies()`, `experience()`, `era_index()`, `match_time`, `match_result`, `data_failed`, signal `match_ended`.
- **`RosterCard` & `ArtLibrary`**: optional image loading with text/glyph fallbacks.
- **No `TranslationServer` mutation**: `GuideText` is completely isolated.
- **Minimal optional telemetry contract (for future lanes)**: `PostBattleAnalyzer` explicitly discloses 4 currently unmeasured metrics (`pba.limit.per_unit`, `pba.limit.era_times`, `pba.limit.damage_split`, `pba.limit.supply_waste`). If a future gameplay lane wishes to expose them without breaking compatibility, it may optionally attach them under `Battle.snapshot()["telemetry"]`; until then, the analyzer never invents or estimates them.

## Localization behavior

- Complete EN/DE coverage across onboarding, Field Guide (all 5 tabs), Practice Coach, Post-Battle Analysis, and all 12 units / 5 eras / 5 turrets (names and blurbs) via `GuideText.unit_name()`, `unit_blurb()`, `era_name()`, `era_blurb()`, `turret_name()`, `turret_blurb()`.
- Authoritative `game/data/*.json` files remain untouched; unknown or future IDs automatically fall back to authoritative data strings.
- Unit encyclopedia search matches both authoritative and localized names/eras/roles.

## Persistence behavior

- Scoped strictly to `user://guide_mastery.json` (schema v2).
- Safe defaults when absent; automatic schema v1 -> v2 migration; graceful recovery on empty, corrupted, non-object, or unsupported future-schema JSON; user-confirmed reset in Mastery UI.
- Language selection is not persisted; defaults to OS locale.

## Integration hooks

- `docs/player_experience/main_menu_hook.patch` adds "How to play" and "Field guide" under Play in `game/scenes/main_menu.gd`. Verified clean with `git apply --check` on current branch tip; intentionally left un-applied for the integration owner.
- Embedded usage: set `embedded = true` on `field_guide.tscn`, `onboarding.tscn`, or `post_battle_analysis.tscn` before adding to a scene tree and connect to the `closed` signal.

## Verification commands & results

Dependencies: Godot `4.7.2-stable` (`tools/godot/Godot_v4.7.2-stable_linux.x86_64`), Python 3 + Pillow, `xvfb-run` (for rendered screenshots).

```bash
tools/godot/Godot_v4.7.2-stable_linux.x86_64 --headless --path game --script res://tests/guide_check.gd
tools/godot/Godot_v4.7.2-stable_linux.x86_64 --headless --path game --script res://tests/guide_playtest.gd
tools/godot/Godot_v4.7.2-stable_linux.x86_64 --headless --path game --script res://tests/scene_smoke.gd
tools/godot/Godot_v4.7.2-stable_linux.x86_64 --headless --path game --script res://tests/match_sim.gd -- --seed=12345
python3 tests/balance_check.py
python3 tests/asset_integrity.py
git apply --check docs/player_experience/main_menu_hook.patch
```

Latest verified results (Linux, Godot 4.7.2-stable, headless):

    {"checks":572,"failed":[],"failures":0,"status":"PASS","suite":"guide"}
    {"checks":326,"failed":[],"failures":0,"status":"PASS","suite":"guide_playtest"}
    {"checks":717,"failed":[],"failures":0,"status":"PASS","suite":"smoke"}
    {"checks":85,...,"status":"PASS","suite":"sim"}   (seed 12345, golden fingerprint unchanged)
    {"suite": "balance", "checks": 328, "failures": 0, "failed": [], "status": "PASS"}
    {"suite": "assets", "checks": 666, "failures": 0, "failed": [], "status": "PASS"}
    main_menu_hook.patch: git apply --check PASS

Rendered visual evidence (Xvfb, OpenGL 3 Compatibility):
- `reports/player_experience/screens/1024x768/` (23 PNGs)
- `reports/player_experience/screens/1280x720/` (20 PNGs, incl. `menu_with_hook.png`)
- `reports/player_experience/screens/1366x768/` (23 PNGs)
- `reports/player_experience/screens/1920x1080/` (19 PNGs)
- `reports/player_experience/screens/2560x1440/` (23 PNGs)

## Honest limitations & non-verified items

- **Automated interaction testing is NOT human playtesting**: `guide_playtest.gd` deterministically verifies real scenes, signals, inputs, and live `Battle.step()`, but human usability/comprehension playtesting remains pending (`T-P06`).
- **Virtual display only**: Screenshots were captured under Xvfb (`llvmpipe`); no Windows desktop or Web export render was run here.
- **Production HUD & battle refusal strings**: Remain English (outside player-experience lane ownership).
- **Headless ObjectDB/resource leak warnings**: Godot emits exit leak warnings in headless runs (also present in baseline `smoke` and `sim` suites); all suites return exit code 0 and `PASS`.
- **Findings for other lanes (not modified here)**:
  1. `Battle.advance_era()` currently resets `base.max_health` to the new era's `base_health`, discarding earlier reinforcements. Treated as observed current behavior (potentially unintended and subject to change) in guide lessons and coach hints.
  2. `Battle.upgrade_base()` restores partial current health, whereas the production HUD Reinforce tooltip states it does not repair.

## Rollback

Remove `game/data/guide/`, `game/scripts/guide/`, `game/scenes/guide/`, `game/tests/guide_check.gd*`, `game/tests/guide_playtest.gd*`, `game/tests/guide_capture.gd*`, `docs/player_experience/`, and `reports/player_experience/` (or revert the lane commits). If `main_menu_hook.patch` was applied, run `git apply -R docs/player_experience/main_menu_hook.patch` first. Optionally delete `user://guide_mastery.json`; no other persistent state is written.
