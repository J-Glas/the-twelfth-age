# ROADMAP — Age Evolution

## Phase 01 — Environment & asset pipeline (done; art rejected)
Isolated toolchain, Godot, ComfyUI + FLUX.2 Klein 4B, Sprite Forge, first original
stone-age warrior + walk animation, working preview, smoke tests, git checkpoint.

## Phase 02 — Art direction & animation R&D (done, awaiting human acceptance)
Three art-direction candidates, an 8-frame AI walk plus idle/attack, a reusable
Godot Skeleton2D rig, a comparison viewer, quality gates and the two report
artefacts. Output is candidate art: no asset is approved yet.
See `reports/PHASE_02_REPORT.md` and `reports/human_acceptance.json`.

## Phase 02.1 — Animation refinement & pipeline validation (done, awaiting human acceptance)
768 px reference-conditioned cycles, candidate selection across seeds, a mandatory
deterministic refinement pass, a technique benchmark (targeted editing vs
reference-conditioned generation vs post-processing) and before/after evidence.
All three cycles pass the automatable gates; nothing is approved.

## Phase 03 — Multi-archetype asset production & scalability (done, candidates only)
Six archetypes x five cycles from a declarative unit specification, deterministic
refinement, team variants, automated gates, cost model and forecast. Facing has no
automated verdict. Nothing is approved: `reports/PHASE_03_REPORT.md` and
`reports/human_acceptance_phase03.json`.

## Phase 03b — Core battle prototype
Battlefield scene, bases, unit spawning, movement, auto-combat, projectiles,
resources, win/lose. Stone age only, 3-5 units.

## Phase 04 — Data-driven content & ages 1-3
JSON data for units/structures/tech; ages 1-3 fully playable; campaign skeleton.

## Phase 05 — Full content (10 ages, 40+ units, 30+ structures)
All ages, tech trees, endless mode.

## Phase 06 — Enemy AI & polish
Strategic AI (economy, age timing, counters), animations polish, sound, UI polish.

## Phase 07 — Persistence, campaign, meta progression
Local saves, unlocks, campaign map.

## Phase 08 — Ports & release prep
Windows/Linux/macOS builds + web export; packaging; final QA.
