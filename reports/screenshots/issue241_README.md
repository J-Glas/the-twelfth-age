# Issue #241 turret-mount visual evidence

- `issue241_turret_mounts_all_ages.png`: all twelve player-side ages, each with the era's three turret choices.
- `issue241_turret_mounts_enemy_spotcheck.png`: enemy-side mirror spot-checks for Stone, Industrial and Cosmic.

These are 1:1 art composites, not engine screenshots. Godot's headless display has no
rasterizer, so `tests/capture.gd` cannot produce a viewport image in this environment.
`tools/capture_turret_mounts.py` uses only the Python standard library and the shipped PNGs.
It mirrors `battle.gd` base fitting, first-frame turret module cropping, per-era draw
width/scale, heavy scale, mount plate/outline and enemy mirroring from `game/data/ages.json`.
The engine test separately verifies that the visible projectile starts at the mount while
its simulation position stays on the unchanged gameplay lane coordinate.

The merged art commits for PRs #221 and #225 were checked: neither changes the base or
turret PNGs used here. Owner visual acceptance remains pending; a green suite is not a
substitute for that review.
