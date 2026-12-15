# Ambient sky overlays

Review material for `sprint/openbeta-v02-source-unify-20261215`. Visual approval is pending.

![All twelve strips, one sample per effect](bgfx_contact_sheet.png)

## Battlefield stills

Pillow composites use the field, midground and ground plates at camera home with hand-picked positions and frames. The review PNGs use indexed colour. They show all effect types together for inspection, including events that fire independently in play. The sky receives no combat events.

![cyberpunk](bgfx_cyberpunk.png)

![orbital](bgfx_orbital.png)

![cosmic_age](bgfx_cosmic_age.png)

![mythic_dawn](bgfx_mythic_dawn.png)

![arcane_empire](bgfx_arcane_empire.png)

![world_war](bgfx_world_war.png)

## Integration

Snapshot of [ambient.json](../game/data/ambient.json). The background places the AnimatedSprite2D layer between the field plate and the midground. The battle clock drives SpriteFrames and pauses with the match. Reduced motion removes the layer. The visual RNG is separate from the simulation. One-shots reserve space around both bases. Rain uses three tiles plus a partial edge column during camera movement and a cropped lower row.

| Era | Effect | Loop copies or random interval | Sky y | Parallax | Alpha | FPS |
|---|---|---|---|---:|---:|---:|
| cyberpunk | neon_rain | 3 loops | 0–580 | 0.55 | 0.55 | 12 |
| cyberpunk | drone | 2 loops | 60–360 | 0.5 | 0.8 | 10 |
| cyberpunk | neon_flicker | 3 loops | 140–440 | 0.6 | 0.65 | 11 |
| orbital | orbital_laser | 6–12 s | 0–520 | 0.4 | 0.68 | 12 |
| orbital | meteor | 10–18 s | 0–440 | 0.5 | 0.72 | 11 |
| orbital | satellite | 2 loops | 30–200 | 0.3 | 0.8 | 10 |
| cosmic_age | singularity | 1 loops | 40–420 | 0.3 | 0.8 | 10 |
| cosmic_age | rift | 2 loops | 80–460 | 0.52 | 0.72 | 11 |
| cosmic_age | shooting_stars | 4–9 s | 0–400 | 0.4 | 0.76 | 12 |
| mythic_dawn | lightning | 12–25 s | 0–380 | 0.45 | 0.75 | 12 |
| arcane_empire | runes | 3 loops | 120–460 | 0.4 | 0.75 | 10 |
| world_war | flak | 5–10 s | 40–340 | 0.55 | 0.78 | 11 |

## Sheet verification

| Sheet | Frames | px/frame | kB | RGBA colors | Seam % | Result |
|---|---:|---:|---:|---:|---:|---|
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

12 PNGs, 193576 bytes, PASS

The seam metric is the mean absolute difference of premultiplied RGBA channels across the first and last frame, as a percentage of full scale. Loops must stay within twice the average adjacent change and below or equal to 8%. One-shot endpoints allow up to 0.1% mean opacity.

## Reproduction and checks

Run from the repository root with Python 3.13, Pillow 13.0.0 and Godot 4.7.2. A second generation matched SHA-256 for all 19 PNGs.

| Command | Passed | Failed |
|---|---:|---:|
| `python3 tools/generate_bgfx.py` | 12 | 0 |
| `python3 tools/preview_bgfx.py` | 7 | 0 |
| `python3 tools/verify_bgfx.py` | 12 | 0 |
| `godot --headless --path game --script res://tests/ambient_sky.gd` | 96 | 0 |
| `godot --headless --path game --script res://tests/era_roster.gd` | 539 | 0 |
| `godot --headless --path game --script res://tests/animation_playback_runner.gd` | 773 | 0 |
| `godot --headless --path game --script res://tests/scene_smoke.gd` | 3885 | 1 |
| `python3 tests/controller_check.py` | 44 | 0 |
| `python3 tests/player_docs_check.py` | 1772 | 0 |
| `python3 scripts/generate_third_party_notices.py --check` | 1 | 0 |
| `ruff check --exclude .bgtest` | 1 | 0 |

The standalone runner calls the same RefCounted playback module as scene_smoke. Godot reported resource cleanup warnings on exit. The smoke failure also reproduced on an isolated archive of `7b745aa` with the same command and counts. The reduced-motion unit position was (-64, 4) with expected y of 0. The sprite offset is outside this change.

```bash
godot --headless --path game --import
for script in scripts/battle scripts/ambient_sky scripts/battlefield_background tests/ambient_sky tests/animation_playback_runner; do
    godot --headless --path game --check-only --script res://$script.gd
done
```

All five script checks passed. Headless import logged sandbox socket errors. The resources loaded in the ambient test. `gdlint game` reported 12 findings, also present on the base revision. The executables for `powershell -File tests/run_suites.ps1 -Suite all`, `jscpd` and `gitleaks` were unavailable.

## Owner review

- Check rain seams during a pan and drone visibility against the futuristic skyline.
- Judge the brightness of the singularity and rift during combat.
- Confirm that the laser, lightning and flak read as distant scenery at both ends of the lane.
- Check timing and contrast in a running match with HUD and units. The stills cannot establish motion quality.
