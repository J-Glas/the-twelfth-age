# Ages 7-12 ambient detail/animation crunch evidence

Order in both evidence images: world_war, modern_age, near_future, cyberpunk, orbital, cosmic_age; effects follow `game/data/ambient.json` within each era.

- Contact sheet: `bgfx_ages7-12_contact_sheet.png`
- Animation GIF: `bgfx_ages7-12_animation.gif`
- Machine-readable size delta: `bgfx_ages7-12_size_delta.json`

| Sheet | Before bytes | After bytes | Delta |
|---|---:|---:|---:|
| `world_war/flak` | 8761 | 11527 | +2766 |
| `world_war/searchlight` | 7654 | 10369 | +2715 |
| `world_war/tracer` | 2847 | 3686 | +839 |
| `modern_age/jet` | 4578 | 5378 | +800 |
| `modern_age/flare` | 8610 | 11110 | +2500 |
| `near_future/drone` | 5114 | 6715 | +1601 |
| `near_future/holo_ring` | 9424 | 12147 | +2723 |
| `cyberpunk/neon_rain` | 24356 | 28288 | +3932 |
| `cyberpunk/drone` | 8155 | 10428 | +2273 |
| `cyberpunk/neon_flicker` | 5089 | 6853 | +1764 |
| `orbital/orbital_laser` | 16664 | 21734 | +5070 |
| `orbital/meteor` | 15154 | 23794 | +8640 |
| `orbital/satellite` | 5704 | 6962 | +1258 |
| `cosmic_age/singularity` | 57168 | 63447 | +6279 |
| `cosmic_age/rift` | 20216 | 22179 | +1963 |
| `cosmic_age/shooting_stars` | 13143 | 15728 | +2585 |
| **Total** | **212637** | **260345** | **+47708** |

Ages 1-6 are guarded bit-exactly by `tests/test_bgfx_crunch_detail.py` against `bgfx_baseline_hashes.json`.

## Validation

- Test-first repro against the pre-pass assets from `76a4b33`: `test_detail_and_animation_floors` and `test_scifi_energy_accents_never_use_red_or_green_coding` failed; the ages 1-6 hash guard passed.
- `python3 -m unittest tests.test_bgfx_crunch_detail -v`: 3 tests, OK (Pillow supplied through a temporary local `PYTHONPATH` in the runner environment).
- `python3 tools/verify_bgfx.py`: 29 PNGs, 399353 bytes, PASS.
- `python3 tools/generate_bgfx.py`: regenerated all sheets; before/after SHA-256 lists were identical.
- `python3 pipelines/crunch_bgfx_evidence.py`: regenerated contact sheet, GIF and size report; before/after SHA-256 lists were identical.
- `git diff --check`: PASS.
