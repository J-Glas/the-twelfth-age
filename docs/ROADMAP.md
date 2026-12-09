# ROADMAP — Age Evolution

Status vocabulary is the evidence ladder from `docs/DEFINITION_OF_DONE.md`: a phase moves
only when its verification actually ran. The machine-readable plan is `docs/BACKLOG.json`;
current position is `docs/DEV_STATE.json`.

## Completed

| Phase | What it did | Outcome |
|---|---|---|
| 01 | Isolated toolchain, Godot, ComfyUI + FLUX.2 Klein 4B, Sprite Forge, first original warrior | environment verified, art rejected by review |
| 02 | Three art directions, 8-frame AI walk plus idle/attack, Skeleton2D rig, quality gates | AE Heavy Ink accepted as the direction; candidate art only |
| 02.1 | 768 px reference-conditioned cycles, cross-seed selection, mandatory deterministic refinement, technique benchmark | all automatable gates pass; nothing approved |
| 03 | Six archetypes x five cycles from declarative specs, team variants, gates, cost model | five units human-accepted, seven pending review |
| 03-rev | Owner review of two units, era-scaled beard rule, anatomy probe | revised candidates pending re-review |

## Phase 03b — Core battle prototype (Milestone A)

Side-view battlefield, two bases, unit spawning, movement, melee and ranged combat, health
and death, enemy AI, victory/defeat, restart, main menu. Requirements `REQ-A01`–`REQ-A12`.

## Phase 03c — Economy and progression (Milestone B)

Supply trickle and cap, unit costs, recruitment UI, experience, era advancement, era-specific
units, base upgrades, turrets, balance in data. Requirements `REQ-B01`–`REQ-B10`.

## Phase 03d — Visual integration (Milestone C)

Accepted art integrated through one repeatable sync script, provisional art labelled,
graceful placeholder fallback, accessible team identity. Requirements `REQ-C01`–`REQ-C05`.

## Phase 03e — Content and polish (Milestone D)

Strategic unit differences, AI behaviour, combat feedback, UI readability, menus, balance
tuning, performance. Requirements `REQ-D01`–`REQ-D05`.

## Phase 03f — Playable build (Milestone E)

Windows export, cold-start validation, headless match simulation, reproducible export.
Requirements `REQ-E01`–`REQ-E04`.

## Phase 03g — Autonomous development controller (cross-cutting)

`develop.ps1` / `develop.py`: repository inspection, task selection, bounded headless Vibe
sessions, deterministic validation, review gate, backlog update, commit, continuation.
Requirements `REQ-F01`–`REQ-F06`.

## Later (not in prototype scope)

| Phase | What it will do |
|---|---|
| 04 | Data-driven content breadth: JSON for structures and tech, ages 1–3 fully dressed |
| 05 | Full content: the remaining five of ten ages, 40+ units, 30+ structures |
| 06 | Technology tree, counter-unit design, deeper strategic AI |
| 07 | Persistence: local saves, campaign map, meta progression, endless mode |
| 08 | Ports and release: Linux/macOS builds, web export, packaging, final QA |

## Known owner actions (do not block development)

- Kopia backup password entry and repository lifecycle registration.
- Recording the human visual verdict for the seven pending unit cycles in
  `reports/human_acceptance_phase03.json`.
- The pending full Kopia backup and the clean-machine bootstrap validation are **not**
  performed; do not claim otherwise.
