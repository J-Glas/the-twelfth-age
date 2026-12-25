# Overnight plan — Age Evolution polished prototype (WP0 → WP7)

Persistent state for the unattended run. **Re-read this after every context compaction.**
The conversation is not the record; this file is.

- Repository: `<user-home>\agentic-coding\age-evolution` (`master`)
- Safety tag: `backup/pre-phase3-20261210` → `18e662f` (the commit before this run's changes)
- Budget: 0 EUR. Private repos only. No paid APIs. private infrastructure is out of bounds.
- Gate for every WP: **all 11 suites green** (`balance, assets, smoke, sim, guide,
  guide_playtest, duel, perf, probe, acceptance, export`), plus `ruff`, `gdlint`, `jscpd`,
  `gitleaks`, `Godot --check-only`.

## Continuation run (from `1f1ade0`, owner-resolved scope)

The owner resolved the Phase-3 scope conflict: Phase 3 Items 1–3 (`edc0b87`, `597a04b`,
`0a74a10`, `1f1ade0`) stay as they are, and the rest of this plan runs to WP7 without
stopping for approval. Guardrails unchanged: 0 EUR, private repos, private infrastructure and
`~/.agents` out of bounds, static asset files only from downloaded packs (never a
third-party script or binary), no test weakened to go green, max 3 repair attempts per
failing check before the blocker is written down and the next WP starts.

One naming decision is recorded rather than guessed: the runbook's WP3 bullet named the
tiers *Initiate, Adept, Commander, Warlord, Grandmaster* but also required "match exact spec
names". `docs/GAME_DESIGN_SPEC.md` §3 — the locked spec — names them **Initiate, Soldier,
Veteran, Tactician (Hard), Grandmaster**. The spec wins, so the ladder is built with the
spec's five names; the runbook's list is treated as a paraphrase.

| WP | State | Commit(s) | Gate evidence |
| --- | --- | --- | --- |
| WP1b vocabulary + ledger | `[x]` | `13e912b` | 11/11 suites PASS (balance 281, assets 697, smoke 899, sim 85, guide 519, guide_playtest 316, duel 41, perf 14, probe 12, acceptance 45, export 20); `controller_check.py` PASS 44 checks |
| WP2 refactor + zero-lint | `[x]` | this commit | 11/11 suites PASS (balance 281, assets 697, smoke 899, sim 85, guide 519, guide_playtest 316, duel 41, perf 14, probe 12, acceptance 45, export 20); `ruff` 0 findings, `gdlint` 0 problems, `controller_check.py` PASS 44 |
| WP3 difficulty ladder | `[x]` | this commit | 12/12 suites PASS (the 11 plus `difficulty` 45 checks); `ruff` 0, `gdlint` 0 |
| WP4 9 pixel-art units + portraits | `[x]` | `134559b`, `3c2d264` | all 12 suites PASS (balance 281, assets 594, smoke 946, sim 85, guide 519, guide_playtest 316, duel 41, perf 14, probe 12, acceptance 45, difficulty 45, export 20); pack gate PASS with 9/9 mirrored sheets caught; ruff 0, gdlint 0 |
| WP5 visual/HUD/audio polish | `[x]` | `29a906b` | 12/12 suites PASS (balance 281, assets 697, smoke 901, sim 85, guide 519, guide_playtest 316, duel 41, perf 14, probe 12, acceptance 45, difficulty 45, export 20); `ruff` 0, `gdlint` 0, `controller_check.py` 44 PASS |
| WP6 end-to-end QA + screenshots | `[x]` | `6c068bb`, this commit | 12/12 suites PASS (balance 281, assets 594, smoke 949, sim 85, guide 519, guide_playtest 316, duel 41, perf 14, probe 12, acceptance 45, difficulty 45, export 20); `controller_check.py` 44 PASS; `ruff` 0, `gdlint` 0, `gates check` 5/5, `Godot --check-only` clean on 47 scripts; six 1280x720 engine renders re-inspected |
| WP7 Windows build + morning report | `[x]` | `f5f54a2` | `AgeEvolution.exe` 128.2 MB, `verify_export.ps1` PASS 20 checks (played 509 s, victory, restarted cleanly, notices packed); `reports/OVERNIGHT_MORNING_REPORT.md` written |

### WP1b — vocabulary unification and ledger consistency (done)

- **Role labels** now read `Melee / Ranged / Heavy` everywhere a player sees them, matching
  `docs/GAME_DESIGN_SPEC.md` §2: `role.siege`, `role.desc.siege`, `glossary.siege.*` and the
  post-battle damage split in `game/data/guide/guide_strings.json` (EN and DE), plus the
  role vocabulary line in `docs/AOW1_FEATURE_GAP_AUDIT.md`. The **internal id stays
  `siege`**, because it is a data key that the battle, the balance matrix, the glyph table
  and the golden match fingerprint all read; renaming it would have been a simulation change
  disguised as a vocabulary change. Labels are display, ids are rules.
- **Era 3** is `Orbital Sci-Fi` in `game/data/ages.json`, `game/data/guide/guide_strings.json`
  (EN + DE), `game/scripts/ui_theme.gd`, `assets/packs/palettes.json` and the generator that
  writes the era table, `pipelines/rewrite_eras.py`. No suite reads the era *name* as a key
  (they read `orbital`), so determinism is untouched — the golden match still hashes the
  same scenario.
- **Ledger**: `tests/controller_check.py` failed on a pre-existing invariant — task T-N02 in
  `docs/BACKLOG.json` still listed `REQ-L02`, an id that had been removed from the ledger on
  2026-12-09 because `docs/PRODUCT_REQUIREMENTS.md` never defined it, so a done task's
  requirement read `NOT_STARTED`. The stale id is gone (not retro-fitted with a definition,
  which is what the numbering note in `PRODUCT_REQUIREMENTS.md` explicitly decided against),
  the task notes record the repair, and the numbering note now states that one reference
  survived the first cleanup. The checker passes 44/44 rather than being excused.

### WP2 — refactoring, decoupling and repo-wide zero-lint

- **Coupling closed.** `hud.gd` reached into the battlefield's private `_view_width()` and read
  `battle.data.balance.get("battlefield", …)` three times for its own geometry. The battlefield
  now answers those questions itself (`view_width()`, `lane_width()`, `hud_panel_y()`,
  `hud_panel_height()`, `ground_y()`), and the HUD reads no balance row at all. The public
  method count stayed inside `gdlintrc`'s 60 by privatising six methods that nothing outside
  `battle.gd` ever called (`camera_home`, `field_era`, `next_era_available`, `era_advance_cost`,
  `can_upgrade_base`, `sheet_for`). The budget was already exactly 60, so a new public accessor
  had to be paid for rather than borrowed.
- **FX layer extracted** into `game/scripts/battle_fx.gd` (`BattleFx`): the spawn budget, the
  live-effect ceiling, the delivered art or particle fallback, the fade, the self-freeing, the
  floating damage numbers and their generator. `battle.gd` keeps *when* an effect happens and
  delegates *how it lives*; `effects`, `floating` and `fx_spawns` stay readable on the battle so
  the HUD, the audio director and three suites are untouched. The smoke suite's 899 checks are
  the same 899 after the move — a check count that drops is how a refactor hides a lost
  assertion, and the first attempt did drop 22 of them (the suite still called `_tick_effects`),
  which is why `tick_effects()` is now public and the suite drives the real path.
- **Shared `TestHarness`** (`game/tests/test_harness.gd`): seven suites carried a byte-identical
  `check()` plus their own `checks`/`failures` counters. They now extend the harness and own only
  their scenario. The two `opencode_*` files are **copied deliverables** with a "do not edit in
  place" header and a different failure vocabulary (`DEFECT`), so they keep their own body — the
  harness supports that through `failure_prefix` rather than by rewriting someone else's file.
- **`scene_smoke.gd` oversized helpers split**: `_test_generated_art` was 321 lines and is now
  four calls into `_test_art_manifest` / `_test_backdrop_layers` (plus the two functions it
  already called); `_test_recruitment` (231) yielded `_test_card_press` and
  `_test_unavailable_reasons`. Pure extraction: same assertions, same order, one level down.
- **Zero lint, repo-wide.** `pyproject.toml` declares the rule set instead of leaving it to a
  flag: `E4,E7,E9,F` (the commit gate's set) plus `E722` (bare except), `BLE` (blind except) and
  `S110` (swallowed except) — the three shapes of "the failure that used to be silent" — with
  `E501` deliberately excluded because the pipelines' format strings are more readable unbroken.
  All 39 findings fixed rather than excused. `gdlint` went 49 → 0 *after* the two files it could
  not parse were made parseable: `selftest.gd` and `scene_smoke.gd` each held a string with a raw
  newline inside it, which Godot accepts and gdtoolkit does not, so both files had been invisible
  to the linter. Fixing them exposed 34 further findings, all fixed: 35 over-long lines wrapped,
  33 duplicated `load()`s replaced by one `preload` constant per path, nine shadowing parameter
  names renamed, three unused parameters removed from the call chain, one mixed tab/space line.
  The gate is now 0 and stays 0 on the next commit because the hook enforces it.

### WP3 — the five-tier difficulty ladder

- **Names.** The runbook's bullet asked for *Initiate, Adept, Commander, Warlord, Grandmaster*
  and, in the same sentence, to "match exact spec names". `docs/GAME_DESIGN_SPEC.md` §3 — the
  locked spec — names them **Initiate, Soldier, Veteran, Tactician (Hard), Grandmaster**. The
  spec wins; the runbook's list is treated as a paraphrase and recorded as such at the top of
  this file. `Tactician` keeps `hint: "Hard"` in the data, so the menu still shows the spec's
  parenthetical without the name being "Tactician (Hard)" in every table.
- **Data.** Five tiers in `game/data/balance.json` under `difficulty`: think interval,
  hesitation, income scale, the army floor and supply ratio for an advance, when turrets are
  placed (and when a *defensive* turret is placed), whether the policy counters, and what it
  does with an era special. A tier is a JSON row, not a branch in the battlefield.
- **The AI is the difference, not the numbers.** No unit's health, damage, cost or armour is
  scaled by a tier — a hard AI that hits harder is a slider. What a tier changes is what the
  policy *does*: `counter_aware` scores every affordable unit through the existing combat matrix
  (attack type against the armour the player actually fields, and how little the player's attack
  types do to it) plus a composition term that keeps shooters behind a front line and answers a
  one-role player with the role that reaches it; `special_policy` fires the era special never, at
  the first opportunity, or only into a cluster of two or more; a defensive branch places a
  turret early when the AI's own half is pushed; and the AI no longer climbs a rung while it is
  being pushed, which was costing it an era's supplies in the middle of the push it needed to
  answer. **Honest caveat:** the one number a tier does move is `income_scale` (0.75 → 1.60),
  and it applies only to a side the tier actually plays. Without it the top rungs are not
  winnable-to-lose: a scripted player who simply out-produces a politely-playing AI wins on any
  policy, because production is supply-bound and the roster's per-supply value is flat. That is
  a balance finding, recorded here rather than hidden inside a "tactics" claim.
- **Selection and display.** The main menu carries a row of five named buttons (not a slider:
  "Tactician (Hard)" says what you are choosing and "3" does not), the choice is held in
  `Battle.selected_difficulty` and read by the battlefield as its default; the HUD carries a dim
  badge naming the tier, with the blurb in its tooltip.
- **The suite** (`game/tests/difficulty.gd`, 45 checks, registered in `run_suites.ps1` so `-Suite
  all` now runs twelve): it reads the five names **out of the spec file** and compares them with
  the data; asserts the rungs get harder in one direction; asserts the same seed and tier replay
  exactly and that two tiers do not play the same match; asserts the ladder does not touch the
  player's income and does move the AI's; and then plays whole matches with two scripted players
  — one that plays "the obvious way", one that spams a single card — over three seeds. Results:
  the obvious player beats Initiate 3/3, loses to Grandmaster 3/3, and single-unit spam loses to
  both Tactician and Grandmaster 3/3.
- **A regression this WP caused and fixed:** the first version scaled income for *any* side, so
  the golden match (both sides scripted, no AI) changed its trajectory and `sim` went red with a
  different fingerprint. The scale now applies only to an AI-controlled side, the golden match
  is untouched, and that is the reason the check exists.

### WP5 — visual, HUD and audio polish

- **The role word is the label, not the id.** `balance.json` gained `recruitment.role_labels`
  (`melee -> Melee`, `ranged -> Ranged`, `siege -> Heavy`) and `GameData.role_label()` reads it;
  the roster card, the onboarding screen and the smoke assertion all print the label while the
  data key stays `siege`, because the combat matrix, the glyphs and the golden fingerprint are
  keyed on it. `scene_smoke` now asserts both that the card prints the label **and** that the
  label differs from the id, which is the stronger claim.
- **The corner row and the overview no longer collide.** The era special sits in the top-right
  row; "Solar Cataclysm" is wide enough to push the row leftwards, and the old floor of 940 px
  then drew "Pause" past the right edge - a defect this run's own screenshots caught twice.
  `_place_corner()` now measures the row and shortens the lane overview to end where the row
  begins, and the special button has a fixed width with `clip_text`, so a long ability name can
  no longer widen the row at all.
- **The menu's small print moved into the footer.** The column was already a screen tall; the
  prototype note and the team-identity line were being drawn *behind* the footer panel (visible
  as a clipped sliver at the bottom edge in the first render). Both now live wrapped inside the
  footer, measured from the bottom edge, and the left shade holds its full strength across the
  text column before it fades, so the key art's silhouettes stop reading through the sentences.
- **An era special has its own effect.** Until now the ability reused `debris` + `smoke` - the
  same marks an ordinary hit makes - and, because ambient footfalls had already spent the
  per-second effect budget, it was usually dropped entirely: the frame proved it, five damage
  numbers and no visual. There is now an `era_special` effect kind (bigger, brighter, `brighten`
  so it lightens instead of darkening against the ground), each ability declares its own
  `fx_colour` in `specials.json`, `_spawn_special_column()` raises a column of three of them at
  every strike, and `BattleFx.spawn()` takes `guaranteed` for the one effect that must never be
  crowded out - it still counts against `max_live`, so the ceiling on what is drawn holds.
- **Verified audio path:** `AudioDirector` reports no silent misses for the three eras, the
  three specials or the menu cues (`audio` assertions in `scene_smoke`); the specials' `sound`
  rows are unchanged.

### WP6 — end-to-end QA and screenshot verification

- Full stack re-run green: twelve suites (`balance 281, assets 697, smoke 901, sim 85, guide
  519, guide_playtest 316, duel 41, perf 14, probe 12, acceptance 45, difficulty 45, export 20`),
  `controller_check.py` 44 checks PASS, `ruff` 0, `gdlint` 0, `jscpd` clean, `gitleaks` clean,
  `Godot --check-only` clean on every script.
- Six fresh 1280x720 engine renders in `reports/screenshots/`, each inspected frame by frame and
  re-rendered until clean: `overnight_menu.png` (five-tier selector, footer entirely on screen),
  `overnight_era0_mythic.png`, `overnight_era1_arcane.png`, `overnight_era2_orbital.png` (three
  era skins, nine recruitment cards in two rows, difficulty badge, special charge),
  `overnight_unit_lineup.png` (nine units, all right-facing, on one field), and
  `overnight_special_vfx.png` (Solar Cataclysm's strike columns resolving in combat).
- **The renders drove four real fixes**, which is the reason this WP exists: the clipped "Pause"
  button, the overview strip running under the corner row, the footer-clipped small print, and
  the invisible special effect. Each was found by looking at a frame, not by a test.
- **Corrected by WP4:** those six frames were re-rendered after the art switch, so the units in
  them are now the curated CC0 pixel-art sets. The same frames before the switch showed
  bronze-age soldiers in an Orbital Sci-Fi scene; that is the defect WP4 removed.

#### Continuation pass (after `96b9a77`)

One defect survived the earlier WP6 sign-off, and this pass found it by counting units in a
frame instead of trusting the previous reading of that frame.

- **The lineup poster carried eight units, not nine.** `capture.gd` took one unit per role per
  era from `roster(era)`, which also returns everything unlocked before that era, and it ran
  the match's AI while posing the poster. Two consequences: `arcane_alchemist` has a splash
  radius above the siege threshold, so `unit_role()` calls it a melee/ranged role's competitor
  for the siege slot that `arcane_automaton` already held, leaving that era's ranged slot
  empty; and the AI fired an era special within the first ticks, putting a strike column and a
  damage number over the very silhouettes the frame exists to show. The fix filters the roster
  by `era_index`, fills an emptied slot from that era's leftovers, and holds the AI for a
  poster-size lineup. Re-rendered: nine units, no UI over them.
- **Fresh numbers, this pass:** twelve suites green (`balance 281, assets 594, smoke 949, sim 85,
  guide 519, guide_playtest 316, duel 41, perf 14, probe 12, acceptance 45, difficulty 45,
  export 20`), `controller_check.py` 44 PASS, `ruff` 0 findings, `gdlint` 0 problems,
  `gates check` PASS on all five gates (`secrets`, `duplication` 0.14 %, `ruff`, `gdlint`,
  `test-integrity`), `Godot --check-only` clean on all 47 scripts, asset-pack gate PASS
  (7 packs, 339 frames, 0 blocking), `THIRD_PARTY_NOTICES.md` regeneration byte-identical.
- **`reports/OVERNIGHT_ACCEPTANCE_VERDICT.txt`** now records the independent re-run that
  produced those numbers, so the next pass reads a verdict instead of re-deriving one.

#### Re-verification pass 2 (at `0dd37b0`, no code change)

`0dd37b0` landed after the verdict was written, so this pass re-ran the whole stack at HEAD
instead of trusting the table above. No repair was needed; every measured number matches the
verdict.

| Gate | Result this pass |
| --- | --- |
| 12 Godot suites (`-Suite all`) | PASS, exit 0: balance 281, assets 594, smoke 949, sim 85, guide 519, guide_playtest 316, duel 41, perf 14, probe 12, acceptance 45, difficulty 45, export 20 |
| `tests/controller_check.py` | PASS, 44 checks |
| `tests/asset_integrity.py`, `tests/balance_check.py` | PASS, 594 and 281 checks |
| `gates check` (gates.mjs, five gates) | PASS: secrets 303 files, duplication 0.14 % of 106 files, ruff 59 files clean, gdlint 47 files clean, test-integrity clean |
| `gdlint game/` | Success: no problems found |
| `Godot --check-only` | clean, 47 `.gd` scripts |
| asset-pack gate | PASS, 7 packs, 339 frames, 0 blocking (12 cryptkin frames carry no readable face region, declared) |
| `generate_third_party_notices.py` | no diff after the run |
| `gitleaks git` | no leaks in 142 commits |
| `ae security` | PASS; one medium finding, no `LICENSE` file at the repository root |
| `verify_export.ps1` | PASS, 20 checks: started headless, played 509.32 s to `victory`, restarted cleanly, notices packed, version resource and packed settings agree. Windowed render PENDING by design |
| six `overnight_*.png` | re-inspected one by one. They were rendered at 02:10-02:14 from this tree; `0dd37b0` only recorded them and the `capture.gd` fix behind the lineup |

Three notes, because a number without its setting is a claim:

- **Duplication depends on the threshold you pass.** The gate's own run reports 0.14 %. A
  manual `jscpd --min-lines 8 --min-tokens 60` over `py/py/gd/ps1` reports 17 clones and
  0.52 %: the same tree, a stricter window. Neither figure is zero, and neither was zero
  before this pass.
- **`ae check --gate` is red, and no WP asked it to be green.** It reports 50 advisory
  heuristic findings: approximate complexity of the `main()` functions in three test scripts,
  repeated import blocks, one licence note. It is a different tool from `gates check`, which
  is the five-gate veto the runbook names, and it was not in the WP6 list. Recorded as
  measured, not repaired.
- **No screenshot was re-rendered.** `AGENTS.md` allows a capture only in interactive mode, so
  a background pass may inspect the six frames but may not open a window to retake them.

`.elc.json`, the lifecycle tool's own gate configuration, stays untracked: it is tool state,
not project content. Two regenerated measurements (`reports/phase02_gates.json`,
`reports/phase03_anatomy.json`) were produced by running the old phase checkers and were
reverted, because both describe the twelve retired legacy sets and neither is a gate.

#### Re-verification pass 3 (at `122d4ee`, no code change)

A second continuation pass re-ran the whole stack at HEAD. Every measured number matches the
verdict and the pass-2 table, so no repair attempt was spent and nothing was weakened.

| Gate | Result this pass |
| --- | --- |
| 12 Godot suites (`-Suite all`) | PASS, exit 0: balance 281, assets 594, smoke 949, sim 85, guide 519, guide_playtest 316, duel 41, perf 14, probe 12, acceptance 45, difficulty 45, export 20 — 2,921 checks in total |
| `tests/controller_check.py` | PASS, 44 checks (`REQ-L02` ledger invariant holds) |
| `ruff check .` | All checks passed |
| `gdlint game/` | Success: no problems found |
| `gates check` | PASS 5/5: secrets 303 files, duplication 0.14 % of 106 files, ruff 59 files, gdlint 47 files, test-integrity |
| `gitleaks git` | no leaks in 143 commits |
| `Godot --check-only`, per file | 47 scripts checked, 0 failures |
| asset-pack gate | PASS, 7 packs, 339 frames, 0 blocking |
| `generate_third_party_notices.py` | no diff |
| sheet geometry, all files | 324 PNGs, every one 256x256, binary alpha, feet on row 254, body centred on column 128 |

The data the WPs assert was read from the files, not from prose: `units_manifest.json` holds 9
units (3 eras x 3 roles), each with the five cycles `idle/walk/attack/hit/death` in both `blue`
and `orange`; `balance.json` holds the spec's five tiers with `Tactician` carrying `hint:
"Hard"`; `ages.json` names era 3 `Orbital Sci-Fi`; `game/` contains 0 occurrences of `Legend:`.
The five tiers also earn their names in the data rather than in prose: `Initiate` never builds a
turret, `counter_aware` is `false` for the first two tiers and `true` from `Veteran` up, and
`Tactician`/`Grandmaster` place a *defensive* turret at 60 s and 45 s.

Frames: the four re-rendered `overnight_*` PNGs are post-`0dd37b0`, which touched only
`game/tests/capture.gd`, so they describe HEAD's `game/` code. Inspected directly: the menu shows
the five tier names and no era count it cannot keep; the lineup poster shows nine units, all
right-facing and unobstructed; era 0, era 1 and era 2 render three distinct HUD skins with their
own ability labels (`Wrath of the Sky`, `Solar Cataclysm`, `Orbital Strike`); no frame carries a
modal over the lane and none carries a `Legend:` line. No window was opened: `AGENTS.md` allows a
capture only in interactive mode, so this pass inspected the committed frames and re-rendered none.

Three observations came out of the frame inspection. None is a gate failure and none was
repaired, because each is either intended behaviour or an owner decision already recorded below:
`ENEMY ... GOLD -` hides the enemy economy on purpose (`hud.gd`, one literal), `XP n` without a
denominator is a unit at max level (the same line emits `XP n/max` otherwise), and `Effects` is a
player-facing `show_effects` toggle, not a debug switch. What is left is cosmetic and belongs to
the owner's art review, so it is listed under Remaining work rather than fixed unasked.

#### Continuation pass 4 (base `7beb9b9`, commit `bbebaf8`): two recorded polish defects closed

The plan held six remaining items. Items 1, 2, 3 and 6 are owner decisions, so this pass left
them. Items 4 and 5 were code defects on a player-facing screen. This pass closed both, and each
one now has a check that fails when the fix is removed.

| Gate | Result this pass |
| --- | --- |
| 12 Godot suites (`-Suite all`) | PASS, exit 0: balance 281, assets 594, smoke 954, sim 85, guide 519, guide_playtest 316, duel 41, perf 14, probe 12, acceptance 45, difficulty 45, export 20 — 2,926 checks |
| `tests/controller_check.py` | PASS, 44 checks |
| `ruff check .` / `gdlint game/` | All checks passed / no problems found |
| `gates check` | PASS 5/5: secrets 303 files, duplication 0.14 % of 106 files, ruff 59 files, gdlint 47 files, test-integrity |
| `gitleaks git` | no leaks in 146 commits |
| `Godot --check-only`, per file | 47 scripts, 0 failures |
| `generate_third_party_notices.py` | no diff after the run |

- **Defect 4, a damage number cut by the screen edge.** `BattleFx.spawn_damage_number()` put the
  label at the unit with no clamp, so the number on a unit at the right border lost its last
  digits (the `16` at x 1237 in `overnight_era0_mythic.png`). The label is now held inside the
  **camera's span**, not the lane's width: the lane is 2560 px and the view is 1280 px, so a clamp
  against the lane would still let the number leave the view once the camera pans. The width comes
  from the label's own minimum size, measured in the tree, so it follows the font that is drawn.
  The two jitter draws keep their order, so the effect generator's sequence and the simulation are
  untouched.
- **The check that holds it.** `_test_damage_number_border` (`game/tests/scene_smoke.gd`) hits a
  unit four times at the right edge, with the camera at home and away from it, and measures the
  number's left and right edge against the view. The unit is given a 5000 point health pool first,
  because a one-digit number sits inside the screen even without a clamp.
- **Falsified, not assumed.** With the clamp removed the suite reports
  `FAIL REQ-D02 a damage number at the screen edge stays inside the view  4 of 4 cut by it`; with
  the clamp in place it passes. The file was restored from a copy after that measurement.
- **Defect 5, the menu footer named an internal file.** The prototype note ended with "Provisional
  cycles are flagged in units_manifest.json" - pipeline prose on a screen a player reads. That
  sentence is gone; the note now states the art's status in words only ("0 of 45 unit cycles
  human-accepted, the rest provisional"). The new `REQ-L05` check scans every menu `Label` for
  `units_manifest` or `.json`, so the next such string fails the suite instead of waiting to be
  seen in a screenshot.
- **No assertion was removed to get here.** Smoke went 949 → 954 checks: one menu check and four
  border checks. The five-gate `test-integrity` check confirms that no test was disabled or
  removed.
- **Renders stay PENDING, and that is measured.** A re-render needs a rasteriser, and this pass
  proved the headless build has none: `capture.gd` under `--headless` fails at
  `root.get_texture().get_image()` with a null image. `AGENTS.md` forbids an automated window, so
  the six committed frames still show the pre-fix state of these two cosmetics - visible in them,
  not assumed: `overnight_menu.png` carries the `units_manifest.json` sentence and
  `overnight_era0_mythic.png` shows the number cut at the right edge. One `capture.gd` run with a
  window closes that.

### WP7 — the Windows build and the morning report

- **`game/export/windows/AgeEvolution.exe`** — 128.2 MB, PCK embedded, release template, built by
  `scripts/export_windows.ps1` from the committed preset with the templates inside the checkout
  (nothing installed into the user profile).
- **Verified, not assumed:** `scripts/verify_export.ps1` and therefore the `export` suite (20
  checks) start the built binary without the editor, play a 509-second match to a `victory`,
  restart it cleanly, and confirm the pack carries and reads `THIRD_PARTY_NOTICES.txt` plus the
  version resource and packed settings. Windowed rendering stays PENDING in background mode by
  design; `-Interactive` exercises it on request.
- **The night's only page-turn** is `reports/OVERNIGHT_MORNING_REPORT.md`: package status, the
  six commits, the counts, the licence table, the screenshot index, the build path and the
  honest blockers. It was written before WP4 landed and its blocker 1 now points at the WP4
  section of this file for the resolution.
- **Left clean:** no Godot or exported-build process still running, no untracked work in the
  tree apart from the lifecycle tool's own `.elc.json`, and the `.uid` files Godot generated for
  this run's new scripts committed alongside them.

### WP4 — nine unit art sets from a licence-verified CC0 pack

The owner resolved the blocker: use the free CC0 set, accept two drawings, and move the two
count limits with the roster. That is what was built.

- **The pack.** *Cryptkin Free* by callmenath (CC0 1.0, licence text committed at
  `assets/packs/cryptkin/source/LICENSE.txt`): 16x16 pixel art, a knight and a slime, each with
  idle, walk, attack, hurt and death, every frame drawn facing right. Downloaded from
  OpenGameArt over HTTP, static PNG files only, no script or binary executed. The registry row
  is `cryptkin-free` in `assets/packs/LICENSES.json` and `THIRD_PARTY_NOTICES.md` is rendered
  from it.
- **The translation.** `pipelines/import_cryptkin_units.py` turns the pack into the game's
  contract and does nothing else: integer nearest-neighbour scale, a luminance-preserving team
  colourising, an era colour multiplier, a front-lit shading ramp, then a paste so the drawn
  box ends on row 254 and its centre is column 128. No pixel is drawn or invented.
- **Role to drawing.** Melee and ranged are the knight at two scales (11x and 10x, with a
  brightness difference); siege, the spec's Heavy, is the slime at 16x, which is the only
  drawing in the pack that reads as a large body. The scale is chosen so the *shortest* frame of
  a cycle still clears the gate's 80 px display-height floor, not just the tallest.
- **Team and era.** Blue and orange are 62% colourisations toward (0.32,0.58,1.00) and
  (1.00,0.58,0.22); the eras multiply the drawing by a warm, a golden and a cold triplet. The
  team separation is strong; the era separation is real but subtle on a unit, and the era reads
  loudest in the HUD and the plates. That limitation is stated here rather than sold as parity.
- **Facing, measured.** The pack's brightest glint sat at 182,244,255 - under the near-white
  threshold the facing rule reads a head by - so the first import measured as "no readable face
  region" on all 324 frames. The fix is a specular lift plus the front-lit ramp; the roster now
  measures a mean face bias of +0.088 over 312 readable frames and the gate's own self-test
  mirrors all 9 sheets and blocks all 9.
- **The roster did not move.** `game/data/units.json` keeps its nine units, their stats, roles,
  costs and the golden match; only the `art` field of each points at its new set
  (`mythic_melee` ... `orbital_siege`). The simulation is untouched and `sim` still hashes the
  same match.
- **Portraits.** One 64 px portrait per unit, drawn from the pack's own idle frame at 4x, staged
  through `assets/generated/phase05/portraits` so the existing phase-05 generator owns the
  manifest and the sync stays the only path into `game/`.
- **The counts moved, the checks got stricter.** `len(units) >= 12` became "the integrated art
  sets are exactly the ones the roster names"; `frames >= 500` became "the frames on disk are
  exactly the frames the manifest accounts for" (324); each cycle is now held to its declared
  frame count instead of a floor of three. The hit cycle of this pack has two frames (a flash
  and a recoil), so `MIN_CYCLE_FRAMES` is 2 with a new assertion that the built animation ships
  exactly the frames the manifest declares - which catches a lost file that the old floor let
  pass as a one-frame placeholder.
- **One runner fix.** A freshly synced PNG is not loadable until Godot imports it, and the
  suites were reading placeholders: `tests/run_suites.ps1` now runs one import pass before the
  smoke and assets suites. Without it the roster measured as unreadable art.
- **Removed.** The twelve legacy studio sheets left `assets/phase03`, `assets/phase03_clean`,
  `game/assets/units` and the portrait tables. Three untracked legacy folders that the sync
  would have pruned were copied to `reports/_wp4/legacy_untracked_units/` first, and that
  backup was deleted with the scratch folder after the switch verified - the roster no longer
  names them.

## Status at the end of the Phase-3 session

**Historical snapshot.** This table describes the moment the Phase-3 session ended, before the
continuation run above. It is superseded by the WP table at the top of this file, which is the
one that counts: a `[ ]` or `[~]` here is not an open item, it is a record of what was open then.

| WP | State | Commit(s) |
| --- | --- | --- |
| WP0 safety tag + this runbook | `[x]` | tag `backup/pre-phase3-20261210` |
| WP1 spec/doc alignment + dead-code purge | `[x]` (with documented exceptions) | `edc0b87`, `597a04b` |
| WP2 error channel + decoupling + gates | `[~]` partial — error channel and gate config done, god-file splitting **not** done | `0a74a10` |
| WP3 5-tier difficulty ladder | `[x]` | `0bf58c7` |
| WP4 T-N08 pixel-art units + portraits | `[x]` (CC0 pack, two drawings, 45 cycles PROVISIONAL) | `feat(art)` commits |
| WP5 visual/HUD/audio polish | `[x]` | `29a906b` |
| WP6 end-to-end verification + QA screenshots | `[x]` | `6c068bb` |
| WP7 Windows build + morning report | `[ ]` not started | — |

Deliberately **not** attempted in this session: WP3's difficulty ladder, because the Phase-3
brief for this session said explicitly "do NOT … implement the 5-tier difficulty ladder in
this commit", and WP4–WP7, which need art acquisition, screenshot QA and a build that were
not part of that brief.

## Baseline (before any change)

All 11 suites PASS on `18e662f`: balance 281 checks, assets 697, smoke 899, guide 519,
guide_playtest, sim, duel, perf, probe 12, acceptance 45, export 20 (windowed render PENDING
in background mode, by design).

## BLOCKERS

Items the plan asked for that the tree does not allow as written. Each is a decision for the
owner, not something to be forced.

1. **Purging "7 orphan unit directories" conflicts with a live assertion.**
   `game/assets/units/units_manifest.json` lists exactly **12** units and
   `tests/asset_integrity.py` asserts `len(units) >= 12` ("every produced unit is
   integrated"). Removing any single manifest unit fails that check by construction, and
   lowering the threshold to 8 would be weakening an assertion to get green — forbidden.
   Of the 7 directories, only 3 (`mythic_archer`, `mythic_guard`, `mythic_minotaur`) are
   absent from the manifest, and those are **untracked** (288 files), so deleting them would
   destroy local data git cannot restore. The threshold itself encodes the retired
   "12 unit archetypes" premise and should be re-scoped as part of WP4, when the 9 new
   sheets replace the 12 inherited ones.

2. **The audio purge premise does not hold.** Measured, not assumed: `audio_cues.json`
   references **190** distinct WAV names; **199** are on disk; only **9** are unreferenced —
   and all 9 (`ambience`, `defeat`, `era_advance`, `melee_impact`, `ranged_shot`, `recruit`,
   `structure_impact`, `ui_click`, `victory`) are named in `audio_director.gd`'s
   `LEGACY_CUES` fallback table. The "65 unreachable stone/industrial WAVs" are all 65
   reachable. Deleting any of them removes working audio, so none were touched.

3. **`assets/phase02/` is still read by `tests/phase02_gates.py`.** Removing the asset root
   while keeping the checker would break it, and deleting the checker is an owner decision.
   Kept for now; it pairs with the WP4 decision in blocker 1.

4. **RESOLVED in WP1b. `tests/controller_check.py` failed on a pre-existing ledger invariant**:
   `REQ-L02` belongs to a done task but reads `NOT_STARTED` in `docs/DEV_STATE.json`. Not one
   of the 11 suites, so no gate is red, and `AGENTS.md` reserves `DEV_STATE.json` edits to
   the controller. Left untouched.

5. **RESOLVED in WP2. Repo-wide lint was not at zero.** `gdlint` reports **49** problems across `game/` and
   `ruff` reports **33** errors (`E4/E7/E9/F`) across `pipelines/`, `scripts/`, `tests/`.
   Most are `E702` (semicolon statements) and line-length in older pipeline scripts, plus
   gdlint style findings. Every file touched in this session is clean; the backlog is in
   files this work did not open. Driving the whole tree to zero is a separate remediation
   pass, not a cleanup that can ride along with a behaviour-free commit.


6. **RESOLVED in WP4. The nine unit art sets came from a curated CC0 pack.** The owner chose
   the free *Cryptkin Free* set (two drawings, five cycles, right-facing 16x16), authorised
   moving the two count limits with the roster, and WP4 landed on that decision. What remains
   open is not art but review: all 45 cycles are `PROVISIONAL` because no person has looked at
   them yet - `reports/human_acceptance_phase03.json` is the file that changes that, and no
   script may write an `ACCEPTED` value.

## Remaining work, in order

1. **Art review.** Look at the nine sets and record the verdict per cycle in
   `reports/human_acceptance_phase03.json`. Until then the manifest says `PROVISIONAL`, which
   is the honest state.
2. **Role readability.** Melee and ranged share one drawing at two scales, so a player reads
   the role from the HUD card and the projectile, not from the silhouette. A second CC0
   character in the same style would fix it and needs an owner decision about style mixing.
3. **Era strength.** Era tints on a unit are subtle; if the three ages must read apart in the
   lane as loudly as in the HUD, the era multipliers in
   `pipelines/import_cryptkin_units.py` are the one place to change.
4. **RESOLVED in pass 4. Floating damage numbers were not clamped to the viewport.** The number
   on a unit at the screen's right edge was cut by it (visible at x 1237 in
   `overnight_era0_mythic.png`). `battle_fx.gd` now clamps the label to the camera's span, and
   `_test_damage_number_border` proves it: the check fails with the clamp removed (4 of 4 cut)
   and passes with it. Only the re-render of that frame is still open, because a capture needs a
   window.

5. **RESOLVED in pass 4. The menu footer named an internal file.** `main_menu.gd` ended the
   prototype note with "Provisional cycles are flagged in units_manifest.json". The sentence is
   gone and `REQ-L05` now fails the smoke suite if any menu label names `units_manifest` or a
   `.json` file.
6. **Two drawings cover nine units.** Confirmed in the lineup frame: six blue armoured figures
   and three teal slimes. This is the same limitation as item 2, seen from the roster side, and
   it does not soften the WP4 result — nine distinct *sheets* exist and pass the pack gate; they
   are not nine distinct *characters*.
