# Stage 02 — Gameplay, AI, Controls and Combat Feel

Read this file when you fix a bug, mount turrets, tune combat juice, add settings or change
balance. The locked owner rules live in `docs/factory/BETA_DECISIONS.md`.

## Scope

| Task | Surface | Primary files |
| --- | --- | --- |
| `T-006` | Turrets on stacked base slots, era bases, damage states | `game/scripts/battle.gd`, `game/data/balance.json`, `game/data/structures.json` |
| `T-007` | `QA-01` queue order-ID cancel, `QA-02` era double-press lock, `QA-04` pause freeze, `QA-05` `step()` return on end, `QA-08` responsive HUD anchors | `game/scripts/`, `tests/` |
| `T-008` | AoW1 mechanics: era-clear on advance, XP-only advance, gold-only units, 20–30% counters, era power jumps, specials hit units only, double gold past 900 s, default Tier 3 | `game/data/balance.json`, `game/data/ages.json`, `game/data/specials.json`, `game/data/units.json` |
| `T-009` | Mouse edge-pan and drag, `A/D`/Arrows, `1/2/3`, `Q/E`, `Space`, `R`, `Esc` | `game/scripts/` input layer |
| `T-010` | Combat juice: hit flash, tapered trails, enemy special telegraph, gold/XP popups, base shake, death animation | `game/scripts/battle_fx.gd`, `game/scripts/` |
| `T-011` | Settings (volume, mute, fullscreen, local save) and End Screen stats | `game/scenes/`, `game/scripts/` |

## Gate

- The task's suites pass, read from real output, and the existing tests are never weakened.
- Gameplay determinism does not change: the golden match still matches.
- Balance numbers live in `game/data/*.json` only. Never duplicate a number in Markdown.
- A turret task is `DONE` only when a screenshot proves a mounted turret firing a projectile.

## Rules

- Read a file before you edit it. Match the existing GDScript style.
- One atomic Conventional Commit per task via `elc`. Never `git add .`, never push.
