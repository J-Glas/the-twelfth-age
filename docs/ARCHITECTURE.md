# ARCHITECTURE — Age Evolution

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

## Scene structure (planned)
- scenes/main.tscn — entry
- scenes/battle.tscn — the battlefield (bases, units, projectiles, structures)
- scenes/campaign.tscn, scenes/endless.tscn — modes
- ui/ — HUD, build menus, age-up panel, tech tree UI

## Systems (planned)
- Unit component: state machine (idle/walk/attack/dead), data-driven stats
- Battle director: spawning, targeting, projectiles
- Economy: trickle + kill rewards
- Progression: local save (user://), unlocks, persistent meta
- Enemy AI: strategic layer (economy, age timing, counters) + tactical layer

## Asset flow
assets/source (prompts) → assets/generated (raw AI output) → pipelines/postprocess.py
→ assets/approved → imported into game/assets
