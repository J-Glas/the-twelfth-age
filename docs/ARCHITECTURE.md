# ARCHITECTURE — The Twelfth Age

## Engine
- Godot 4 (pinned: 4.7.2-stable), GDScript only
- Renderer: Compatibility (works on web export and low-end hardware)
- Target resolution 1280x720, canvas_items stretch

## Data-driven design
All game data lives in `game/data/` as JSON/CSV loaded at boot:
- ages.json — the 10 ages and their unlocks
- units.json — 40+ units: cost, stats, attack, hp, range, age, counters
- structures.json — 30+ defensive structures
- techs.json — technology tree nodes, prerequisites, effects
- balance constants in one file

Code reads data; data is editable without touching code. This enables fast
iteration, modding and automated balance tests.

## Implemented layout (prototype)

    game/scenes/main_menu.tscn + main_menu.gd   entry scene: title, Play, Quit, art status
    game/scenes/battle.tscn + scripts/battle.gd the whole match
    game/scripts/game_data.gd                   loads data/*.json + the art manifest
    game/scripts/hud.gd                         CanvasLayer: labels, roster, overlays
    game/data/{balance,ages,units,structures}.json
    game/assets/units/<unit>/<cycle>/<team>/    synced frames (never hand-copied)
    game/tests/*.gd                             headless suites (SceneTree MainLoop)
    game/export_presets.cfg                     the one export preset

Scene files hold one root node and one script; the node tree is built in GDScript (D47).
Two scenes is enough for a prototype: a menu and a battle. Modes, a campaign map and a tech
tree are roadmap items, not empty folders.

## Systems (implemented)

- **Fighter**: one shape for units, turrets and bases - health, damage, gap-based
  `attack_range`, attack interval, side, state, optional movement. One targeting function
  serves all three.
- **Battle director** (`battle.gd`): `step(delta)` advances economy, AI, fighters,
  projectiles, separation and end conditions. `_process` only calls it, so the headless
  suites run the same code the player runs (D48).
- **Economy**: per-era trickle, a supply cap, per-unit costs, kill bounties, a population
  cap. Every number is in `balance.json` / `units.json` (REQ-B09).
- **Progression**: era advancement gated by supplies *and* experience; each era raises base
  health and the supply rate and adds to the roster.
- **Structures**: one turret per era, placed in front of the base, firing on the nearest
  enemy in range; turrets count toward population.
- **Enemy AI**: one policy (era > turret > best affordable unit) with a savings reserve so
  it can actually reach a later era, plus a seeded hesitation so two identical AIs diverge
  instead of freezing the lane. It calls the same public purchase functions as the player.

## Not implemented (deliberately)

Campaign map, endless mode, meta progression and save files, technology tree, the remaining
five ages, audio (absent by design, recorded in `docs/LICENSES.md`).

## Asset flow
assets/source (prompts) → assets/generated (raw AI output) → pipelines/postprocess.py
→ assets/approved → imported into game/assets

## Production architecture (asset pipeline)

The game is the product; the pipeline is the factory. They are deliberately
separate so that a release can ship the former and never the latter.

    units/specs*/<id>.json        declarative unit: era, role, prompt, tokens, keep clause, cycles
    units/templates/cycles.json   shared cycle poses and hold sentences
    units/templates/beards.json   era -> beard wording (stone age > classical > medieval)
    scripts/phase03_produce.py    expands a spec into Sprite Forge jobs (seed-fixed, resumable)
            |
            v  ComfyUI + FLUX.2 Klein 4B, localhost only, one job at a time
    assets/generated/             raw candidates (NOT committed, reproducible)
            |
            v  tests/phase03_select.py     candidate selection within a cycle
            v  pipelines/phase021_refine.py deterministic pass: scale, ground line,
            |                              contour repaint, palette lock, sheet + atlas + GIFs
            v  pipelines/phase03_idle.py    idle from one drawing + <=0.7% breath
            v  pipelines/phase03_teams.py   team badge (disc/diamond) + ground ring
    assets/phase03/<unit>/<cycle>/ committed, reviewable frames and atlases
            |
            v  tests/phase03_qa.py, tests/phase03_anatomy.py   gates, recomputed from pixels
            v  pipelines/phase03_evidence.py                   review sheets, acceptance page
    reports/                      gate reports, figures, acceptance records
            |
            v  human verdict in reports/human_acceptance_phase03.json   (nothing else approves)
    assets/approved/ -> game/     the only path by which an asset may reach the game

Two boundaries are load-bearing:

- **Nothing is approved by a script.** A script can only produce `CANDIDATE`; the
  verdict is a human edit in the acceptance JSON. This is why the acceptance file is
  versioned and diffable.
- **Generated output never enters Git.** `assets/generated/` is excluded and
  reproduced from declarations: prompt, preset, seed, parameters and the job's
  parameter hash are committed. What is committed is the refined result a reviewer
  actually judges.

## Repository boundaries

| Path | In Git | Ships in a release | Reconstructed by |
|---|---|---|---|
| `game/` | yes | yes | - |
| `assets/approved/` | yes | yes | - |
| `assets/phase0x/` | yes | no (candidates) | pipeline re-run |
| `units/`, `pipelines/`, `scripts/`, `tests/` | yes | no | - |
| `docs/`, `reports/` | yes | no | - |
| `assets/generated/` | no | no | GPU re-run from declarations |
| `tools/` (toolchain, venvs, weights) | no | no | `scripts/bootstrap.ps1` |

The release boundary is enforced by `docs/RELEASE_PROCESS.md`, not by hope.
