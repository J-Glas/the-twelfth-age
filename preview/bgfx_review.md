# Ambient sky overlays

The twelve sheets approved in `f131224` are byte-identical. The seventeen additions await visual approval. The brief names sixteen effects. The extra sheet is Mythic Dawn `motes`, faint gold dust in the light shafts.

![Seventeen additions](bgfx_contact_ages_1_9.png)

[Approved contact sheet](bgfx_contact_sheet.png)

## Battlefield stills

Pillow composites use the field, midground and ground plates at camera home with hand-picked positions and frames. These indexed images show independent events together for inspection.

![stone_age](bgfx_stone_age.png)

![mythic_dawn](bgfx_mythic_dawn.png)

![iron_empire](bgfx_iron_empire.png)

![arcane_empire](bgfx_arcane_empire.png)

![gunpowder_age](bgfx_gunpowder_age.png)

![industrial_age](bgfx_industrial_age.png)

![world_war](bgfx_world_war.png)

![modern_age](bgfx_modern_age.png)

![near_future](bgfx_near_future.png)

![cyberpunk](bgfx_cyberpunk.png)

![orbital](bgfx_orbital.png)

![cosmic_age](bgfx_cosmic_age.png)

## Integration

See [game/data/ambient.json](../game/data/ambient.json) for per-effect settings.

The background places the AnimatedSprite2D layer between the field plate and the midground. The battle clock drives SpriteFrames and pauses with the match. Reduced motion removes the layer. The visual RNG is separate from the simulation. One-shots reserve space around both bases. Rain uses repeating tiles plus a partial edge column during camera movement and a cropped lower row.

Embers and forge sparks use the same tiling code with a shorter sky band. The last row is cropped to the configured height.

## Sheet verification

The first seventeen rows are new. Seam measures the difference between the first and last frames.

| Sheet | Frames | px/frame | kB | RGBA colors | Seam % | Result |
|---|---:|---:|---:|---:|---:|---|
| bgfx_stone_age_ember_sheet.png | 12 | 512 | 20.56 | 13 | 0.138 | PASS |
| bgfx_stone_age_meteor_sheet.png | 12 | 384 | 14.06 | 10 | 0.000 | PASS |
| bgfx_mythic_dawn_rays_sheet.png | 12 | 256 | 11.82 | 15 | 0.392 | PASS |
| bgfx_mythic_dawn_motes_sheet.png | 12 | 256 | 4.90 | 4 | 0.333 | PASS |
| bgfx_iron_empire_smoke_sheet.png | 12 | 256 | 12.27 | 9 | 1.270 | PASS |
| bgfx_iron_empire_sparks_sheet.png | 10 | 512 | 17.69 | 9 | 0.184 | PASS |
| bgfx_arcane_empire_arcane_bolt_sheet.png | 8 | 256 | 6.88 | 5 | 0.000 | PASS |
| bgfx_gunpowder_age_cannon_flash_sheet.png | 10 | 256 | 4.94 | 5 | 0.000 | PASS |
| bgfx_gunpowder_age_smoke_sheet.png | 12 | 256 | 9.37 | 9 | 0.940 | PASS |
| bgfx_industrial_age_smoke_stack_sheet.png | 12 | 256 | 12.93 | 9 | 0.993 | PASS |
| bgfx_industrial_age_sparks_sheet.png | 8 | 256 | 4.43 | 5 | 0.000 | PASS |
| bgfx_world_war_searchlight_sheet.png | 12 | 256 | 7.65 | 10 | 1.747 | PASS |
| bgfx_world_war_tracer_sheet.png | 8 | 256 | 2.85 | 3 | 0.000 | PASS |
| bgfx_modern_age_jet_sheet.png | 12 | 256 | 4.58 | 6 | 0.000 | PASS |
| bgfx_modern_age_flare_sheet.png | 12 | 256 | 8.61 | 7 | 0.000 | PASS |
| bgfx_near_future_drone_sheet.png | 12 | 256 | 5.11 | 6 | 1.032 | PASS |
| bgfx_near_future_holo_ring_sheet.png | 12 | 256 | 9.42 | 6 | 4.329 | PASS |
| bgfx_cyberpunk_neon_rain_sheet.png | 8 | 512 | 24.36 | 5 | 1.897 | PASS |
| bgfx_cyberpunk_drone_sheet.png | 12 | 256 | 8.15 | 9 | 2.528 | PASS |
| bgfx_cyberpunk_neon_flicker_sheet.png | 10 | 256 | 5.09 | 5 | 0.000 | PASS |
| bgfx_orbital_orbital_laser_sheet.png | 12 | 384 | 16.66 | 5 | 0.000 | PASS |
| bgfx_orbital_meteor_sheet.png | 12 | 384 | 15.15 | 5 | 0.000 | PASS |
| bgfx_orbital_satellite_sheet.png | 12 | 256 | 5.70 | 7 | 3.497 | PASS |
| bgfx_cosmic_age_singularity_sheet.png | 16 | 384 | 57.17 | 8 | 5.319 | PASS |
| bgfx_cosmic_age_rift_sheet.png | 12 | 256 | 20.22 | 6 | 4.815 | PASS |
| bgfx_cosmic_age_shooting_stars_sheet.png | 12 | 256 | 13.14 | 6 | 0.000 | PASS |
| bgfx_mythic_dawn_lightning_sheet.png | 8 | 256 | 7.87 | 4 | 0.000 | PASS |
| bgfx_arcane_empire_runes_sheet.png | 12 | 256 | 11.30 | 5 | 4.401 | PASS |
| bgfx_world_war_flak_sheet.png | 10 | 256 | 8.76 | 5 | 0.000 | PASS |

**29/29 passed, 351,645 bytes total.** Both runs produced identical SHA-256 hashes for all strips with Python 3.13.5 and Pillow 13.0.0.

## Reproduction and checks

```bash
python3 tools/generate_bgfx.py
sha256sum game/assets/battlefield/ambient/*.png > bgfx.sha256
python3 tools/generate_bgfx.py
sha256sum -c bgfx.sha256
python3 tools/verify_bgfx.py
python3 tools/preview_bgfx.py
godot --headless --path game --import
for script in scripts/ambient_sky tests/ambient_sky tests/era_roster tests/animation_playback_runner tests/scene_smoke; do
    godot --headless --path game --check-only --script res://$script.gd
done
```

Godot 4.7.2 stable passed all five script checks. The baseline smoke run followed headless import on the untouched worktree before generation.

| Revision | Command | Passed | Failed |
|---|---|---:|---:|
| f131224 | `godot --headless --path game --script res://tests/scene_smoke.gd` | 3885 | 1 |
| Updated | `timeout 100 godot --headless --path game --script res://tests/ambient_sky.gd` | 195 | 0 |
| Updated | `timeout 100 godot --headless --path game --script res://tests/era_roster.gd` | 539 | 0 |
| Updated | `timeout 100 godot --headless --path game --script res://tests/animation_playback_runner.gd` | 773 | 0 |
| Updated | `timeout 100 godot --headless --path game --script res://tests/scene_smoke.gd` | 3885 | 1 |

Both smoke runs failed only “reduced motion pins the sprite's bob and lean to zero (presentation only)” at position (-64, 4), rotation 0.000. Godot also logged socket errors during import and resource cleanup warnings on exit.

Controller (44 checks), player docs (1772), notices and Ruff passed. GDLint reported twelve findings in unchanged files. PowerShell, jscpd and gitleaks were unavailable.

## Owner review

- Confirm the extra Mythic Dawn dust and check the rays against the bright sky.
- Pan across both particle fields and judge smoke and drone visibility in motion.
- Check that the meteor, arcane bolt, flash and tracers read as distant scenery with bases, units and HUD visible.
