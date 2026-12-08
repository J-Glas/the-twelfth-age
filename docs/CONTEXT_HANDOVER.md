# CONTEXT_HANDOVER — Age Evolution

Read this first in a new session. Full details in the other docs/ files.

## What this project is
Original Godot 4 spiritual successor to early-2000s browser 2D strategy games.
Phase 01 only: environment + asset pipeline. No gameplay yet.

## Verified environment (2026-12-08)
- Windows 11 Pro 10.0.26300, Ryzen 5 5600X, 32 GB RAM
- NVIDIA RTX 4060 Ti 8 GB, driver 621.47, ~590 GB free on C:
- Git 2.56.1, Python 3.15.2

## What is installed (all under tools/, pinned in docs/DEPENDENCIES.md)
- tools/godot/Godot_v4.7.2-stable_win64.exe — runs, opens game/ headless OK
- tools/comfyui — ComfyUI v0.47.5, venv with torch 2.14.1+cu130 (CUDA works)
- tools/sprite-forge — commit 3a398aa, MIT
- tools/venv — Pillow 13.0.0, scipy, numpy, requests
- Models: downloaded by `forge.py setup` (FLUX.2 Klein 4B fp8 + Qwen3 4B encoder + VAE + BiRefNet + CLIP)

## Key commands
```
bash scripts/start_comfyui.sh                      # ComfyUI on 127.0.0.1:8188
tools/venv/Scripts/python.exe tools/sprite-forge/forge.py doctor
tools/venv/Scripts/python.exe tools/sprite-forge/forge.py character <id> "<prompt>" --project .
tools/venv/Scripts/python.exe tools/sprite-forge/forge.py sprite <name> -p animation --character <id> --set action=walk --set facing=right --project .
tools/venv/Scripts/python.exe pipelines/postprocess.py assets/generated --out assets/approved --height 256 --ground-align
tools/venv/Scripts/python.exe tests/validate_assets.py assets/approved
bash scripts/stop_all.sh
```

## Project config
- spriteforge.json at repo root: shared cartoon style, output to assets/generated
- pipelines/preview.html — visual preview of generated character + animation
- reports/PHASE_01_REPORT.md — phase results and metrics

## Rules
Strict isolation: nothing outside the project dir, no admin, localhost only,
no paid APIs. Docs are the source of truth. Don't commit tools/, venvs, weights
or assets/generated.
