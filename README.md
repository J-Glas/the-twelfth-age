# Age Evolution

An original spiritual successor to classic early-2000s browser-based 2D strategy
games (Age-of-War style), built with Godot 4. Fully offline, single-player,
data-driven, with locally generated original cartoon art.

## Status

Phase 01 (Environment & Asset Pipeline) — see `reports/PHASE_01_REPORT.md`.

## Quick start

All tooling is project-local under `tools/` — nothing is installed system-wide.

```bash
# Godot editor (already downloaded, pinned 4.7.2)
tools/godot/Godot_v4.7.2-stable_win64.exe --path game

# ComfyUI (asset generation backend, localhost only)
scripts/start_comfyui.sh        # starts ComfyUI on 127.0.0.1:8188

# Sprite Forge CLI (generation front-end)
tools/venv/Scripts/python.exe tools/sprite-forge/forge.py doctor
tools/venv/Scripts/python.exe tools/sprite-forge/forge.py character stone_warrior "<prompt>" --project .
```

Stop/cleanup: `scripts/stop_all.sh`, `scripts/cleanup.sh`.
See `docs/ASSET_PIPELINE.md` for the full pipeline and `docs/DEPENDENCIES.md` for
pinned versions and licenses.
