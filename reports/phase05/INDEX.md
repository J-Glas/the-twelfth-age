# Phase 05 — visual alpha: what to open, and in what order

This folder is the review pack for the visual pass. Every image here was produced by a script
in `pipelines/`, from the assets that are actually in `game/`, and every sheet says on its face
what it is.

## 1. Start here

| Sheet | What it answers |
|---|---|
| `before_after_battle.png` | the committed capture of the prototype before this pass beside the same field now |
| `battle_stone.png` … `battle_futuristic.png` | one 1280x720 frame per era: plate, ground band, base, turret, props, ten units, HUD band |
| `gallery_backdrops.png` | the five environment plates, side by side |
| `gallery_structures.png` | the ten buildings at the exact size the field draws them, each beside its own silhouette |
| `gallery_units.png` | all twelve archetypes at 108 px on the new ground |
| `ui_layout_menu.png`, `ui_layout_battle_paused.png` | the interface's **measured** layout: every Control's real rect from the built scene, drawn on the key art |

## 2. Then the numbers

| File | What it holds |
|---|---|
| `BENCHMARKS.md` | generation cost per asset: seconds, VRAM peak, GPU temperature, and the one take that was a cache hit |
| `animation_measurements.json` | per unit, cycle and team: frames, foot-row spread, body-height spread, largest neighbour jump |
| `unit_foot_offsets.json` | the correction each frame *would* need — all zero, which is why the game does not apply one |

## 3. What these sheets are not

- **Not renderer captures.** Every Godot run in this pass was `--headless`, and headless never
  touches the renderer. `pipelines/phase05_review.py` composites the assets at the sizes and
  positions `game/data/balance.json` declares. That is honest evidence about the art and the
  composition; it is not evidence that the build draws.
- **The UI sheets are layout, not screenshots.** `ui_layout_*.png` draw the rects that
  `game/tests/ui_layout_dump.gd` measured in headless Godot. Positions and sizes are
  exact; interiors, fonts and colours are the sheet's own.
- **Not approved art.** Every file is `PROVISIONAL` in `game/assets/art_manifest.json`. Approval
  is a human edit in `reports/human_acceptance_phase03.json`, and no script may write one.

## 4. How to regenerate the pack

```
tools/venv/Scripts/python.exe pipelines/phase05_environment.py      # GPU, ~7 s per take
tools/venv/Scripts/python.exe scripts/phase02_generate.py pipelines/phase05_structures.json --stage p05_structures
tools/venv/Scripts/python.exe scripts/phase02_generate.py pipelines/phase05_props.json --stage p05_props
tools/venv/Scripts/python.exe scripts/phase02_generate.py pipelines/phase05_portraits.json --stage p05_portraits
tools/venv/Scripts/python.exe pipelines/phase05_audio.py            # CPU only
tools/venv/Scripts/python.exe pipelines/phase05_prepare.py
tools/venv/Scripts/python.exe pipelines/phase05_props_prepare.py
tools/venv/Scripts/python.exe scripts/sync_game_assets.py
tools/venv/Scripts/python.exe pipelines/phase05_review.py
tools/venv/Scripts/python.exe pipelines/phase05_gallery.py
tools/venv/Scripts/python.exe pipelines/phase05_benchmarks.py
tools/venv/Scripts/python.exe pipelines/phase05_animation.py
```

Existing takes are skipped, so re-running the generation steps costs nothing; set
`AE_REGEN=1` in the environment to force a new roll.
