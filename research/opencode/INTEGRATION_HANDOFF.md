# Integration Handoff — Age Evolution

Baseline: `bea50b0`. This handoff is written for the main implementation agent
(Mistral Vibe). It is prioritised, testable and safe to consume as data:
`INTEGRATION_TASKS.json` has the same tasks in machine-readable form.

The main branch advanced to `d144b0f` while this track ran. The export blocker is
closed there; the P0 pause/turret/splash/RNG defects and the missing licence/credits
remain in the diff. Re-run the probe and static audit after the merge; task
obsolescence is noted per card.

## How to use it

1. Run the independent suites first (`ACCEPTANCE_TESTS.md`): core acceptance should be
   green; the defect probe is expected red on the baseline.
2. Do the P0 tasks in order. They are small, local and remove measured defects.
3. Do the P1 package only with a simulator run and a game-side acceptance run. The
   balance report gives the measured bands; do not ship a number without both.
4. Do not start the canonical 10-era migration (T-021) while the prototype acceptance
   suite is still being used. It changes every `era_index` and every test that assumes
   five eras.

## Priority summary

| ID | Priority | Area | Task | Effort |
|---|---|---|---|---|
| T-001 | P0 | correctness | Make pause block purchases | 0.5 h |
| T-002 | P0 | correctness | Reuse the lowest free turret slot | 0.5 h |
| T-003 | P0 | correctness | Remove dead turrets from the entity list | 0.5 h |
| T-004 | P0 | correctness | Count splash XP on actual damage | 0.25 h |
| T-005 | P0 | determinism | Separate visual jitter from the AI RNG | 1 h |
| T-006 | P0 | legal/release | Ship the Godot MIT notice and a credits/licences surface | 0.5–1 d |
| T-007 | P0 | evidence/process | Make TEST_VERIFIED traceable for the controller and the asset gates | 1–2 d |
| T-008 | P0 | robustness | Fail closed on missing or malformed game data | 0.5 d |
| T-009 | P0 | release | Complete the release metadata | 0.5 d |
| T-010 | P1 | balance | Apply the measured base-defence package | 1 d |
| T-011 | P1 | balance/architecture | Add a recruit queue with build time | 2–3 d |
| T-012 | P1 | content | Add one siege unit (data + placeholder art) | 0.5 d data + art |
| T-013 | P1 | balance/data | Apply the club/spearman data pass | 0.5 h |
| T-014 | P1 | AI | Add threat response and save-for-power to the AI | 2 d |
| T-015 | P1 | balance/verification | Run and record the candidate balance package in the game | 1 d |
| T-016 | P1 | accessibility | Add settings, UI scale, pause menu and full keyboard coverage | 2–3 d |
| T-017 | P1 | balance/data | Add attack_type/armor_class fields with neutral defaults | 0.5 d |
| T-018 | P1 | balance/mechanics | Add upkeep and catch-up | 1 d |
| T-026 | P1 | balance/pacing | Add a no-draw overtime | 0.5 d |
| T-019 | P2 | content | Add the first active ability (Rally) | 1–2 d |
| T-020 | P2 | AI | Ship the six personality resources | 2–3 d |
| T-021 | P2 | content/migration | Plan the canonical 10-era migration (do not apply during prototype acceptance) | 2–3 d planning + content |
| T-022 | P2 | engineering | Add CI, a Python lock and a clean-machine release check | 1–2 d |
| T-023 | P2 | performance | Add a performance and soak benchmark | 1 d |
| T-024 | P2 | asset quality | Harden the asset gates to the art bible | 1–2 d |
| T-025 | P2 | security | Constrain the autonomous controller | 2–3 d |

## Task cards

### T-001 — Make pause block purchases (P0, 0.5 h)

**Rationale.** Battle.step() returns on paused, but train_unit/advance_era/buy_turret/upgrade_base do not check paused and the HUD keeps handling input. A paused player can fill the population cap, buy a turret, upgrade and era-up with the simulation frozen.

**Benefit.** Removes a gameplay/accessibility exploit and makes pause mean one thing.

**Dependencies.** none

**Files.** `game/scripts/battle.gd`, `game/scripts/hud.gd`

**Acceptance criteria.**
- While paused, train/era/turret/upgrade all return false and change no state.
- HUD keys and buttons do not call the battle while paused.
- research/opencode/acceptance/opencode_probe.gd PAUSE-01..04 pass.

**Verification.** `opencode_probe.gd`, `opencode_acceptance.gd`

**Obsolescence risk.** high — battle.gd/hud.gd are being edited by the main agent

### T-002 — Reuse the lowest free turret slot (P0, 0.5 h)

**Rationale.** buy_turret uses the count of living turrets as the slot index. If a middle turret dies, the next turret is placed on top of a living one (measured: x positions 184, 252, 252).

**Benefit.** No stacked turrets, no doubled fire in one spot, predictable defence.

**Dependencies.** none

**Files.** `game/scripts/battle.gd`

**Acceptance criteria.**
- Three turrets occupy three distinct x positions.
- Kill the middle, buy a fourth: the lowest free slot is reused and no x duplicates.
- opencode_probe.gd TURRET-01..04 pass.

**Verification.** `opencode_probe.gd`

**Obsolescence risk.** high

### T-003 — Remove dead turrets from the entity list (P0, 0.5 h)

**Rationale.** _kill frees the turret node but leaves the Fighter in entities forever; only dead units are removed after the death timer. The list grows with every turret death.

**Benefit.** Bounded entity list and target scans in long matches.

**Dependencies.** none

**Files.** `game/scripts/battle.gd`

**Acceptance criteria.**
- After _kill(turret), entities.has(turret) is false.
- A 10-minute match with repeated turret purchases keeps entities bounded.
- opencode_probe.gd TURRET-05 passes; opencode_acceptance.gd INV-03/PERF-02 stay green.

**Verification.** `opencode_probe.gd`, `opencode_acceptance.gd`

**Obsolescence risk.** high

### T-004 — Count splash XP on actual damage (P0, 0.25 h)

**Rationale.** _apply_damage uses min(secondary, secondary), a no-op, so a splash that overkills a 10 HP unit awards XP for the full splash. Measured: 82.9 XP where 63.4 is the correct upper bound.

**Benefit.** Era timing is not accelerated by overkill; the XP economy is honest.

**Dependencies.** none

**Files.** `game/scripts/battle.gd`

**Acceptance criteria.**
- Secondary XP <= actual secondary damage x xp_per_point + kill bounties.
- opencode_probe.gd XP-01 passes.
- A regression test with a 10 HP secondary and a 60 splash asserts the exact bound.

**Verification.** `opencode_probe.gd`

**Obsolescence risk.** high

### T-005 — Separate visual jitter from the AI RNG (P0, 1 h)

**Rationale.** _spawn_damage_number uses the same RandomNumberGenerator as _ai_decide. Turning damage numbers off, or changing their count, changes AI decisions and the match result.

**Benefit.** Visual settings cannot change balance; replays are reproducible.

**Dependencies.** none

**Files.** `game/scripts/battle.gd`

**Acceptance criteria.**
- A dedicated _fx_rng drives damage-number jitter; _rng is simulation-only.
- Same seed with and without damage numbers produces the same result and AI action sequence.
- opencode_acceptance.gd DET-01 remains green.

**Verification.** `opencode_acceptance.gd`

**Obsolescence risk.** high

### T-006 — Ship the Godot MIT notice and a credits/licences surface (P0, 0.5–1 d)

**Rationale.** The Windows build embeds Godot under the MIT licence. The game has no credits/licence screen, no root LICENSE/NOTICE, and docs/LICENSES.md is outside game/ so it does not ship. The MIT notice must accompany copies.

**Benefit.** A release blocker is removed without guessing at legal advice.

**Dependencies.** none

**Files.** `game/`, `game/export_presets.cfg`, `docs/LICENSES.md`, `LICENSE`, `THIRD_PARTY_NOTICES.txt`

**Acceptance criteria.**
- A Credits/Licences screen (or a shipped THIRD_PARTY_NOTICES.txt) contains the Godot copyright and MIT text and the project copyright line.
- The notice is inside game/ and therefore inside the export.
- docs/LICENSES.md records the decision; the owner has reviewed the wording.

**Verification.** `manual review`, `export file listing`

**Obsolescence risk.** low

### T-007 — Make TEST_VERIFIED traceable for the controller and the asset gates (P0, 1–2 d)

**Rationale.** DEV_STATE marks REQ-F01..F06 TEST_VERIFIED but no committed suite references them. The Phase 03 report claims zero gate failures while the art bible declares stricter limits than tests/phase03_qa.py implements.

**Benefit.** The evidence ladder means what it says; a green status is reproducible.

**Dependencies.** T-006

**Files.** `tests/`, `docs/DEV_STATE.json`, `docs/ART_BIBLE.md`, `tests/phase03_qa.py`, `DECISIONS.md`

**Acceptance criteria.**
- A controller smoke suite covers lock/second-run, stop flag, status output, state persistence and --max-price 0; one check per REQ-F.
- A traceability file maps every TEST_VERIFIED requirement to a suite and an assertion label.
- The art bible and phase03_qa.py agree on min/mean IoU and detached-area limits, or the decision is recorded.

**Verification.** `controller smoke suite`, `traceability checker`

**Obsolescence risk.** medium

### T-008 — Fail closed on missing or malformed game data (P0, 0.5 d)

**Rationale.** GameData.load_all() collects errors, but shared() ignores the return value. A missing ages.json leaves eras empty and the game continues into a null/zero path.

**Benefit.** A data error is a named failure, not a mysterious battle crash.

**Dependencies.** none

**Files.** `game/scripts/game_data.gd`, `game/scenes/main_menu.gd`, `game/tests/scene_smoke.gd`

**Acceptance criteria.**
- A missing balance/ages/units file produces a visible fatal data screen and no battle starts.
- A test asserts the failure is named and reproducible.
- A valid data set still boots and the smoke suite stays green.

**Verification.** `scene_smoke.gd`, `new data-failure test`

**Obsolescence risk.** high

### T-009 — Complete the release metadata (P0, 0.5 d)

**Rationale.** The export preset has an empty icon, copyright and company, a misleading 'Mobile' feature string, and unencrypted PCK. These are release decisions, not defaults.

**Benefit.** A build that looks and identifies itself as a product.

**Dependencies.** T-006

**Files.** `game/export_presets.cfg`, `game/project.godot`, `game/assets/icon.png`

**Acceptance criteria.**
- Icon, copyright, company and product version are set.
- The feature string matches the Windows target.
- The PCK encryption decision is recorded in docs/RELEASE_PROCESS.md.

**Verification.** `export preset review`, `exported file properties`

**Obsolescence risk.** low

### T-010 — Apply the measured base-defence package (P1, 1 d)

**Rationale.** The baseline rush wins 100 % of decided matches in 97 s. Base guard 100 px / 14 dmg / 1.2 s, base health x0.6, and no era-up full heal (heal 50 % of the gained max) take the rush to 0 % in the simulator and make a push convert.

**Benefit.** The first dominant strategy is removed without a 150 px fortress.

**Dependencies.** T-001

**Files.** `game/data/balance.json`, `game/scripts/battle.gd`

**Acceptance criteria.**
- Base guard values load from balance.json; advance_era does not full-heal.
- The simulator scenario defense_v7 reproduces the measured band.
- A full game match no longer ends at 100 s to a cheap rush in the headless reference.

**Verification.** `simulator defense_v7`, `opencode_acceptance.gd`

**Obsolescence risk.** high — coordinate with the main agent's balance work

### T-011 — Add a recruit queue with build time (P1, 2–3 d)

**Rationale.** Instant spawning lets a defender replace five losses immediately, which is why equal armies stall. A queue of 1.0 s + 0.015 s per supply of cost, max 5, gives a surviving push a window to convert.

**Benefit.** A local win converts; a lost army is a real loss; composition planning matters.

**Dependencies.** T-010

**Files.** `game/scripts/battle.gd`, `game/scripts/hud.gd`, `game/data/units.json`

**Acceptance criteria.**
- train_unit deducts cost and queues; the unit spawns after its build time.
- Population includes queued units; the cap cannot be exceeded.
- The queue is visible in the HUD with a text label.
- The simulator defense_v6/v7 build-time results are reproduced in the game.

**Verification.** `opencode_acceptance.gd`, `simulator defense_v7`

**Obsolescence risk.** high

### T-012 — Add one siege unit (data + placeholder art) (P1, 0.5 d data + art)

**Rationale.** The roster has no structure-damage specialist. A lane with equal production and a defender's spawn advantage can lock permanently. A long-range, fragile, tunnel-visioned siege unit is the pressure valve.

**Benefit.** A locked lane can be broken; the siege role exists for WP1.

**Dependencies.** T-010

**Files.** `game/data/units.json`, `game/data/balance.json`, `assets/placeholder/`

**Acceptance criteria.**
- A trebuchet/field-gun row with attack_type blast, structure_multiplier, prefer_structure and population_cost 3 exists.
- The unit advances to a structure, ignores units in range, and dies to a fast dive.
- A placeholder sprite is used; the match does not depend on new art.
- The AI can buy it and the HUD shows it.

**Verification.** `opencode_acceptance.gd`, `simulator defense_v7`

**Obsolescence risk.** medium

### T-013 — Apply the club/spearman data pass (P1, 0.5 h)

**Rationale.** The club is a blunt weapon but is typed cut; the spearman is the strongest mono unit (90-100 % when spammed). Club->impact and spearman cost 52/damage 16 remove the measured mono dominance in the simulator.

**Benefit.** The first armour unit has an early answer; no single-unit spam beats Balanced.

**Dependencies.** T-010

**Files.** `game/data/units.json`, `game/data/balance.json`, `tests/balance_check.py`

**Acceptance criteria.**
- prehistoric_melee.attack_type = impact; classical_spearman cost 52, damage 16.
- balance_check still passes; no test hardcodes the old values.
- The simulator mono gate stays at 0 of 16 above 60 %.

**Verification.** `balance_check.py`, `simulator mono defense_v7`

**Obsolescence risk.** high

### T-014 — Add threat response and save-for-power to the AI (P1, 2 d)

**Rationale.** The shipped AI saves for an era while the lane is lost and never repairs/upgrades. A visible army deficit or base below 75 % must override the reserve; a nearly-full army should wait for the better unit instead of buying filler.

**Benefit.** The builder AI actually defends; measured rush dominance falls without changing the game rules.

**Dependencies.** none

**Files.** `game/scripts/battle.gd`, `game/data/balance.json`

**Acceptance criteria.**
- With enemy army >= own + 2, the reserve is reduced and a defender is bought.
- With the population near the cap, a cheap filler is not bought when a better unit is close.
- The AI never writes state directly; it uses the public purchase API.
- The simulator threat-response scenario reproduces the measured effect.

**Verification.** `opencode_acceptance.gd AI-01..04`, `simulator defense_v7`

**Obsolescence risk.** high

### T-015 — Run and record the candidate balance package in the game (P1, 1 d)

**Rationale.** The simulator candidate (defense_v7) is the best measured package but the game has not run it. The gap between model and game must be measured, not assumed.

**Benefit.** A balance decision backed by both a model and the real build.

**Dependencies.** T-010, T-011, T-012, T-013, T-014

**Files.** `game/data/`, `reports/`

**Acceptance criteria.**
- 20 headless game matches per policy pair with a fixed seed.
- The game's median duration, draw rate and base-end rate are recorded.
- The game and simulator differ by less than the stated tolerance, or the difference is documented.
- No policy exceeds 65 % decided wins in the game sample.

**Verification.** `game headless matrix`, `simulator defense_v7`

**Obsolescence risk.** high

### T-016 — Add settings, UI scale, pause menu and full keyboard coverage (P1, 2–3 d)

**Rationale.** The baseline has no settings, no UI scale, no pause menu, Esc discards the match, and keys 1-6 cover only 6 of 8 roster slots at era 3.

**Benefit.** The game is playable without a mouse and readable at a distance; accessibility is a default, not a retrofit.

**Dependencies.** T-001

**Files.** `game/scripts/hud.gd`, `game/scenes/main_menu.gd`, `game/data/`

**Acceptance criteria.**
- Settings screen with UI scale 100/125/150 %, reduced motion, high contrast and game speed.
- Pause menu offers resume/restart/settings; Esc asks before leaving a match.
- Keyboard reaches every roster slot (paging or 1-9/0).
- A11Y-05 warning is gone; all text labels remain.

**Verification.** `opencode_acceptance.gd A11Y-01..05`, `manual`

**Obsolescence risk.** medium

### T-017 — Add attack_type/armor_class fields with neutral defaults (P1, 0.5 d)

**Rationale.** The counter web is the core depth layer. Adding the fields with neutral defaults changes no behaviour and makes the data contract explicit; the combat formula can land separately.

**Benefit.** A safe, reviewable foundation for counters; no balance change until the formula is enabled.

**Dependencies.** T-013

**Files.** `game/data/units.json`, `game/data/structures.json`, `game/scripts/game_data.gd`, `tests/balance_check.py`

**Acceptance criteria.**
- Every unit/structure has attack_type and armor_class; defaults are neutral.
- balance_check validates the enum values.
- The game's behaviour is unchanged until the multiplier is enabled.

**Verification.** `balance_check.py`, `opencode_acceptance.gd`

**Obsolescence risk.** low

### T-018 — Add upkeep and catch-up (P1, 1 d)

**Rationale.** Upkeep makes army size a continuing cost and gives the side that lost an army a recovery; catch-up XP/era discount lowers lead conversion from 100 % to 77-83 % in the simulator.

**Benefit.** Anti-mass and anti-snowball in two small terms, both visible in the HUD.

**Dependencies.** T-017

**Files.** `game/data/balance.json`, `game/scripts/battle.gd`, `game/scripts/hud.gd`

**Acceptance criteria.**
- Net income = max(gross - upkeep, gross x floor); upkeep is visible in the HUD.
- Catch-up XP/discount applies symmetrically and is labelled in the HUD.
- The simulator depth_v1 lead conversion is reproduced within 10 points.

**Verification.** `simulator lead_depth_v1`, `opencode_acceptance.gd`

**Obsolescence risk.** medium

### T-026 — Add a no-draw overtime (P1, 0.5 d)

**Rationale.** The shipped time limit decides by base-health fraction and draws when the fractions are within 2 %. The game calibration produced 5/5 draws at 600 s with both bases full. A 90 s overtime with base decay 1.5 %/s and a kill-count tiebreak guarantees a result and gives the last push a window.

**Benefit.** No draw in a normal match; the final minutes have a win condition.

**Dependencies.** T-010

**Files.** `game/scripts/battle.gd`, `game/data/balance.json`, `game/scripts/hud.gd`

**Acceptance criteria.**
- At regulation with equal fractions, the match enters overtime and the HUD says so.
- Both bases lose 1.5 % max health/s; the first base to fall ends the match.
- At the hard cap, a kill-count difference decides; only an exact kill tie is a draw.
- The game calibration no longer reports 5/5 draws.

**Verification.** `opencode_calibration.gd`, `opencode_acceptance.gd END-03`

**Obsolescence risk.** high

### T-019 — Add the first active ability (Rally) (P2, 1–2 d)

**Rationale.** A single active decision breaks the pure auto-battler feel and tests the ability architecture without committing to three abilities.

**Benefit.** Player agency without a new resource bar; the ability API is proven.

**Dependencies.** T-014

**Files.** `game/data/balance.json`, `game/scripts/battle.gd`, `game/scripts/hud.gd`

**Acceptance criteria.**
- Rally costs supplies, has a cooldown, and applies +25 % damage / +10 % speed for 8 s.
- The HUD shows cost, cooldown and a text label; colour is not the only cue.
- The AI can use it through the same function.
- A test asserts the cost, cooldown and effect.

**Verification.** `opencode_acceptance.gd`, `new ability test`

**Obsolescence risk.** medium

### T-020 — Ship the six personality resources (P2, 2–3 d)

**Rationale.** Six opponent strategies are the replayability layer; one utility loop with weights is cheaper than six code paths.

**Benefit.** Distinct openings, compositions and era timings without cheating.

**Dependencies.** T-014, T-018

**Files.** `game/scripts/ai/`, `game/data/ai.json`, `game/scripts/battle.gd`

**Acceptance criteria.**
- All six personalities are selectable and distinguishable in a 20-seed matrix.
- No personality exceeds 65 % decided wins.
- Every AI action goes through the public API; no income multiplier.
- Cadet/Veteran/Commander change only reaction, mistakes and adaptation.

**Verification.** `simulator personality matrix`, `game headless matrix`

**Obsolescence risk.** medium

### T-021 — Plan the canonical 10-era migration (do not apply during prototype acceptance) (P2, 2–3 d planning + content)

**Rationale.** The full game is ten eras; the prototype is five. Inserting Gunpowder and shrinking Futuristic requires a coordinated era_index migration and test update.

**Benefit.** The content ladder is ready when the prototype is stable.

**Dependencies.** T-015

**Files.** `docs/`, `game/data/ages.json`, `game/data/units.json`, `tests/balance_check.py`

**Acceptance criteria.**
- ROSTER_SPECIFICATIONS.json is the source; a migration script updates every era_index.
- balance_check is updated from 5/12 to 10/32 in the same commit.
- The simulator canonical roster is run before any number ships.
- No save compatibility is broken (there are no saves in the prototype).

**Verification.** `migration script`, `simulator canonical`

**Obsolescence risk.** low — future milestone

### T-022 — Add CI, a Python lock and a clean-machine release check (P2, 1–2 d)

**Rationale.** There is no CI; verification is local and tools/ is untracked. Python checker dependencies are not fully pinned.

**Benefit.** A green suite means something on a machine that is not the author's.

**Dependencies.** none

**Files.** `.github/workflows/`, `requirements.lock`, `docs/REPRODUCIBILITY.md`

**Acceptance criteria.**
- CI runs balance_check, asset_integrity, opencode_acceptance, opencode_probe, match_sim, scene_smoke.
- A Python lock with hashes reproduces the checker environment.
- A clean-machine run of the export suite is recorded (once EX-1 is resolved).

**Verification.** `CI run`, `clean-machine log`

**Obsolescence risk.** low

### T-023 — Add a performance and soak benchmark (P2, 1 d)

**Rationale.** The O(n^2) separation is fine at 24 bodies, but there is no measured frame-time or soak test; the dead-turret leak is the known growth.

**Benefit.** A regression in frame time or entity growth is caught before release.

**Dependencies.** T-003

**Files.** `game/tests/`, `reports/`

**Acceptance criteria.**
- 24 units at 60 Hz for 10 minutes: frame time p95 and entity/label/projectile counts recorded.
- A 10-minute soak with 30 turret deaths shows a bounded entity list.
- Thresholds are recorded and enforced in CI.

**Verification.** `benchmark suite`

**Obsolescence risk.** medium

### T-024 — Harden the asset gates to the art bible (P2, 1–2 d)

**Rationale.** Independent audit: min IoU 0.3638 vs a documented 0.40; a 3.94 % detached club head passes because the gate allows 10 % dominant; outline quality only checks 0.8 % ink.

**Benefit.** The gate catches the defects a human saw, not only within-cycle noise.

**Dependencies.** none

**Files.** `tests/phase03_qa.py`, `docs/ART_BIBLE.md`, `pipelines/phase021_refine.py`

**Acceptance criteria.**
- A min-IoU gate with a per-cycle threshold exists and is documented.
- A detached-area gate at 2 % and a component-count gate exist.
- A boundary-band contour share is measured.
- prehistoric_melee attack frame 02 is re-rolled or explicitly excepted.

**Verification.** `phase03_qa.py`, `png_probe.py`

**Obsolescence risk.** low

### T-025 — Constrain the autonomous controller (P2, 2–3 d)

**Rationale.** The controller runs a model with full repo/tool access and pushes every 5 commits. The lock, deadline and --max-price 0 are good; the sandbox, network restriction and pre-push CI gate are missing.

**Benefit.** A prompt-injection or runaway session cannot publish or exfiltrate.

**Dependencies.** T-022

**Files.** `scripts/develop.py`, `develop.ps1`, `docs/BACKUP_AND_RECOVERY.md`

**Acceptance criteria.**
- The session runs with network denied by default and a read-only toolchain.
- A pre-push suite must be green; push requires an explicit token.
- The secret scan covers the session transcript and run directory.

**Verification.** `controller security test`

**Obsolescence risk.** low

## Do not break

- Keep `step(delta)` as the simulation; `_process` only calls it. The headless suites
  depend on it.
- Keep the HUD, AI and tests on the same public purchase/era/turret API.
- Keep art entering `game/` only through `sync_game_assets.py`.
- Keep provisional art labelled PROVISIONAL; never call it approved.
- Never push, merge or publish from the independent track.

## Definition of done for this handoff

A task is done when its verification ran in the main checkout and its result is
recorded. A green simulator run is not a game run; a green game suite is not a human
playtest. The status vocabulary is PASS / FAIL / BLOCKED / NOT VERIFIED.
