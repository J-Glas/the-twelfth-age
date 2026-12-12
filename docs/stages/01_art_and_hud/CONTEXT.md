# Stage 01 — Art and Pixel HUD

Read this file when you replace unit sprites, backgrounds, bases, turrets, Era Special VFX
or the pixel HUD. The locked rules live in `docs/factory/BETA_DECISIONS.md`; this file only
names the surface and the gate.

## Scope

| Task | Surface | Primary files |
| --- | --- | --- |
| `T-002` | 9 unit silhouettes, 3 eras x 3 roles, Blue vs. Orange | `assets/packs/`, `assets/packs/LICENSES.json`, `THIRD_PARTY_NOTICES.md`, `game/assets/units/units_manifest.json` |
| `T-003` | 3 era backgrounds plus main menu, `NEAREST`, no ground line | `game/scripts/battlefield_background.gd` (`_art_line`), `game/assets/` |
| `T-004` | Era Special VFX, zero `Polygon2D` | `game/scripts/battle_fx.gd` |
| `T-005` | Pixel 9-slice HUD, per-era theme, icon + gold unit cards | `game/scenes/`, `game/scripts/` HUD nodes |

## Hard visual gate

A task in this stage is `DONE` only with fresh screenshots that prove all of these:

1. Nine distinct 32x32+ pixel-art unit silhouettes. No 16x16 slimes, no cloned knights.
   `Heavy` is visibly larger than `Melee` and `Ranged`. Blue and Orange are clearly distinct.
2. Zero full-width horizontal ground line.
3. Crisp `NEAREST` pixel-art backgrounds, a 9-slice pixel HUD, and unit cards that show an
   icon and a gold price only.
4. Turrets mounted directly on the stacked slots of the base tower, visibly firing
   projectiles, in a dedicated turret screenshot.
5. Zero `Polygon2D` in `game/scripts/battle_fx.gd`.

An inspected screenshot is the only accepted evidence. A green suite is not visual evidence.

## Rules

- Art enters `game/` only through the existing sync path. Never copy a PNG by hand.
- Nothing is approved by a script. Approval is a human edit.
- Static assets only. Never run a third-party script or binary from an asset pack.
- Every texture that reaches the screen uses `NEAREST` filtering.
