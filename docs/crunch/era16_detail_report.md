# Crunch detail pass - unit pixel art and animation, eras 1-6

Date: 2026-12-16. Generator: `pipelines/crunch_era16_detail.py` (deterministic Pillow pass over the staged `assets/phase11_units/` frames; shipped copies enter `game/assets/units/` only via `scripts/sync_game_assets.py --skip-packs --no-import`).

Scope decision: eras 1-6 = first six eras in owner order (`era_index` 0-5: stone_age, mythic_dawn, iron_empire, arcane_empire, gunpowder_age, industrial_age). No fourth unit per era exists in `units.json` on this base, so the existing three units per era are covered; the generator and the verify check both derive sheets from the data, so a fourth unit joins automatically. Orbital sheets (later eras) are untouched.

Detail applied: idle breathing cycle (legs pixel-identical, no sliding), attack windup/strike offsets with a steel weapon streak (added after shading so it stays light steel, not ink), cell-edge clip cleanup (ground-line-preserving top-row tip trim, sideways whole-cycle shift, walk ground-line trim, death re-seating), vertical luminance band shading plus a lit top row, and a strengthened dark ink outline. Shading is luminance-only and team pixels are preserved exactly, so blue/orange marking stays colourblind-safe (never red/green).

| sheet | frames | bytes before | bytes after |
| --- | ---: | ---: | ---: |
| arcane_melee | 48 | 41250 | 51149 |
| arcane_ranged | 48 | 40365 | 50722 |
| arcane_siege | 48 | 40736 | 51888 |
| mythic_melee | 48 | 41785 | 48434 |
| mythic_ranged | 48 | 46676 | 56828 |
| mythic_siege | 48 | 40009 | 47736 |
| **total (staged = shipped)** | **288** | **250821** | **306757** |

Total asset size delta: +55936 bytes (250821 -> 306757).

Portraits regenerated from the new blue idle frames: arcane_alchemist, arcane_automaton, arcane_paladin, mythic_hoplite, mythic_minotaur, mythic_sun_archer.

Evidence: `era16_contact_sheet.png` (blue takes, 2x nearest, rows are sheet/cycle) and `era16_animation_preview.gif` (all cycles of all six sheets in order).

Verify:

    python3 tests/crunch_era16_asset_check.py
    python3 pipelines/crunch_era16_detail.py --check
    python3 scripts/sync_game_assets.py --check --skip-packs
