# ROADMAP — The Twelfth Age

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

## Alpha 0.1 — from "it works" to "there is a game in it"

The prototype proved the loop closes. Alpha 0.1 makes the loop worth playing, and it does so
only through properties that can be measured: deterministic replay, a full unit-vs-unit
matrix, dominance and counter checks read from that matrix, attack animation timing matched
to the attack rate, depth ordering, a performance budget at the population cap, and an era
roster that offers a real choice. Requirements `REQ-G01`-`REQ-G10`, tasks `T-G01`-`T-G09`.

Explicitly out of Alpha 0.1: new eras, campaign, endless mode, meta progression, audio and
the technology tree. Alpha is depth on what exists, not breadth on what does not.

## Milestone H - independent verification and defect repair (in progress)

An independent track (OpenCode, separate clone, commit `7544bea`) produced a rules simulator, a defect probe, an acceptance suite and a balance study. Milestone H reproduces its P0 findings against this tree, repairs the ones that still reproduce (pause purchases, turret slot reuse, dead turret entities, splash experience, coupled visual RNG), makes the build legally shipable (MIT notice, credits surface) and complete as metadata, reconciles the asset gates with the art bible, and evaluates the measured balance candidate in the game. Requirements `REQ-H01`-`REQ-H08`, tasks `T-H01`-`T-H10`.

**Design target, not current scope:** the research's canonical ten-era, 32-unit roster, its six AI personalities and its upkeep/catch-up economy (D64). The five-era prototype keeps its acceptance suite until a migration milestone defines its own.


## Milestone I - presentation (done 2026-12-09)

The battlefield is a layered composition with a per-era palette (`game/data/palette.json`)
instead of three flat rectangles; contact is legible (impact dust, death debris, launch flash,
all self-freeing and unable to touch the simulation); recruitment cards state cost, role,
shortcut and why they are unavailable; a match ends with a presented result and an era advance
announces itself. Requirements `REQ-I01`-`REQ-I04`, tasks `T-I01`-`T-I04`.

## Milestone J - follow-ups (queued)

The findings that are real, measured and were deliberately not fixed in the 2026-12-09 window:
the controller's own invariant suite and the ledger persistence it exposed (`T-J01`), the walk
template's temporal continuity still red on the pixel gate (`T-J02`), the grenadier's detached
fragment, now a bounded declared exception with its evidence in the report (`T-J03`, D72), the AI
mirror that ends in a draw (`T-J04`), and the researched mechanics adopted one at a time behind a
measurement (`T-J05`).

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
