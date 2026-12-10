# Overnight plan — Age Evolution polished prototype (WP0 → WP7)

Persistent state for the unattended run. **Re-read this after every context compaction.**
The conversation is not the record; this file is.

- Repository: `C:\Users\jensg\agentic-coding\age-evolution` (`master`)
- Safety tag: `backup/pre-phase3-20261210` → `18e662f` (the commit before this run's changes)
- Budget: 0 EUR. Private repos only. No paid APIs. `netcup-vps` is out of bounds.
- Gate for every WP: **all 11 suites green** (`balance, assets, smoke, sim, guide,
  guide_playtest, duel, perf, probe, acceptance, export`), plus `ruff`, `gdlint`, `jscpd`,
  `gitleaks`, `Godot --check-only`.

## Continuation run (from `1f1ade0`, owner-resolved scope)

The owner resolved the Phase-3 scope conflict: Phase 3 Items 1–3 (`edc0b87`, `597a04b`,
`0a74a10`, `1f1ade0`) stay as they are, and the rest of this plan runs to WP7 without
stopping for approval. Guardrails unchanged: 0 EUR, private repos, `netcup-vps` and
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
| WP4 9 pixel-art units + portraits | `[B]` blocked — see `## BLOCKERS` | — | no licence-verifiable pack ships 5 cycles x 2 team palettes for 3 roles x 3 eras |
| WP5 visual/HUD/audio polish | `[x]` | `29a906b` | 12/12 suites PASS (balance 281, assets 697, smoke 901, sim 85, guide 519, guide_playtest 316, duel 41, perf 14, probe 12, acceptance 45, difficulty 45, export 20); `ruff` 0, `gdlint` 0, `controller_check.py` 44 PASS |
| WP6 end-to-end QA + screenshots | `[x]` | next commit (the six renders) | full stack re-run green; six fresh 1280x720 engine renders inspected one by one |
| WP7 Windows build + morning report | `[x]` | this commit | `AgeEvolution.exe` 128.2 MB, `verify_export.ps1` PASS 20 checks (played 509 s, victory, restarted cleanly, notices packed); `reports/OVERNIGHT_MORNING_REPORT.md` written |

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
- **Still honest:** the units in those frames are the inherited legacy sheets. `overnight_era2`
  shows bronze-age soldiers in an Orbital Sci-Fi scene, because WP4 is blocked (see below).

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
  six commits, the counts, the licence table, the screenshot index, the build path and the three
  honest blockers - including the one that matters, that the units in the frames are still the
  inherited sheets because WP4 is blocked.
- **Left clean:** no Godot or exported-build process still running, no untracked work in the
  tree apart from the lifecycle tool's own `.elc.json`, and the `.uid` files Godot generated for
  this run's new scripts committed alongside them.

## Status at the end of the Phase-3 session

| WP | State | Commit(s) |
| --- | --- | --- |
| WP0 safety tag + this runbook | `[x]` | tag `backup/pre-phase3-20261210` |
| WP1 spec/doc alignment + dead-code purge | `[x]` (with documented exceptions) | `edc0b87`, `597a04b` |
| WP2 error channel + decoupling + gates | `[~]` partial — error channel and gate config done, god-file splitting **not** done | `0a74a10` |
| WP3 5-tier difficulty ladder | `[ ]` not started | — |
| WP4 T-N08 pixel-art units + portraits | `[ ]` not started | — |
| WP5 visual/HUD/audio polish | `[ ]` not started | — |
| WP6 end-to-end verification + QA screenshots | `[ ]` not started | — |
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


6. **WP4 — nine curated pixel-art sheets: blocked on the art, not on the will.** The runbook
   allows autonomous downloading, and the network was verified live (`api.github.com` 200,
   `opengameart.org` 200). What blocks it is the contract, measured against what free packs
   actually contain. Per `game/assets/units/units_manifest.json`, one unit is **24 frames x 2
   team palettes = 48 drawings** (idle 4, walk 8, attack 5, hit 3, death 4); nine units are
   **432 hand-drawn frames**, each with feet locked to row 254, strict right-facing base
   frames, binary alpha and an era-harmonised palette. The strongest candidate,
   Pixel Frog's *Tiny Swords* (CC0), ships colour-coded factions rather than blue/orange team
   palettes, has no attack/hit/death cycle set per role, and is distributed through an itch.io
   JavaScript download rather than a file URL - and the runbook forbids running third-party
   scripts. Second tier (0x72 *DungeonTileset II*, CC0; Kenney's *Tower Defense* / *Medieval
   RTS*, CC0) are idle+run only, or isometric, or 4-directional - none of them right-facing
   side-view with five cycles. Generating the missing cycles means either manual art surgery on
   each of 432 frames or procedural drawing, and the runbook explicitly forbids the procedural
   route ("NO procedural Pillow rectangles, NO Flux-generated flickering animations").
   **Nothing was faked**: the twelve inherited sheets are untouched, the manifest still lists
   twelve units, `tests/asset_integrity.py` still asserts `len(units) >= 12` and was not
   lowered (that would be weakening an assertion to go green), and the WP6 screenshots say in
   words that the units in them are the legacy sheets. The owner's decision is what unblocks it:
   (a) authorise one curated commercial-safe pack purchase (needs budget, so out of scope for a
   0 EUR run), (b) authorise an artist or a paid generator for 432 frames, or (c) re-scope the
   spec from 5 cycles x 2 teams to the 2-3 cycles the free packs actually ship
   (idle/walk/attack) and accept a smaller animation contract in `units_manifest.json`.

## Remaining work, in order

1. **WP7** — the Windows export (`AgeEvolution.exe` + `.pck`), its smoke launch and
   `reports/OVERNIGHT_MORNING_REPORT.md`. The last open package of this run.
2. **WP4** — see blocker 6. Unblocked by an owner decision, not by more downloading.
3. **The 12 `assets/units/` legacy sheets** stay until WP4 lands; `assets/phase03` /
   `assets/phase03_clean` stay for the same reason (the runbook only allows removing them once
   the nine curated sheets are synced and verified, which is what WP4 was going to produce).
