# CONTEXT HANDOVER - Age Evolution

Read this first in a new session, then `docs/ART_BIBLE.md` (visual law) and
`reports/PHASE_02_REPORT.md` (what Phase 02 concluded).

## Where the project stands

Phase 01 built the isolated toolchain and a first asset. Its art failed review.
Phase 02 ran art-direction and animation R&D and produced **candidates**, not
approved art. **Do not produce more assets or gameplay until the owner decides**
`reports/human_acceptance.json`.

Open decision: which art direction (A heavy ink recommended) and whether the
AI frame animation is good enough, or whether the attack/idle cycles need a
retouch pass first.

## Verified environment (2026-12-08)

- Windows 11 Pro 10.0.26300, Ryzen 5 5600X, 32 GB RAM
- NVIDIA RTX 4060 Ti 8 GB, driver 621.47, ~590 GB free on C:
- Git 2.56.1, system Python 3.15.2
- Peak measured VRAM during Phase 02: 7857 MB of 8188 MB (96 %)
- One GPU job at a time; every run in this phase was sequential

## What is installed (all under tools/, pinned in docs/DEPENDENCIES.md)

- `tools/godot/Godot_v4.7.2-stable_win64.exe` (+ `_console.exe` for headless output)
- `tools/comfyui` - ComfyUI v0.47.5, venv on project CPython 3.12.16, torch 2.9.1+cu128
- `tools/sprite-forge` - commit 3a398aa, MIT
- `tools/venv` - Pillow, numpy, scipy, requests

## Key commands

```bash
bash scripts/start_comfyui.sh                      # ComfyUI on 127.0.0.1:8188
tools/venv/Scripts/python.exe tools/sprite-forge/forge.py doctor

# rebuild every Phase 02 artefact (~6 min GPU, sequential)
bash scripts/run_phase02.sh

# single stages
tools/venv/Scripts/python.exe scripts/phase02_generate.py pipelines/phase02_walk8.json
tools/venv/Scripts/python.exe pipelines/phase02_anim.py <frame_dir> --name walk8 --target-height 192 --fps 10
tools/venv/Scripts/python.exe pipelines/phase02_rig.py
tools/venv/Scripts/python.exe pipelines/phase02_report.py
tools/venv/Scripts/python.exe tests/phase02_gates.py

# previews
start pipelines/preview_phase02.html
tools/godot/Godot_v4.7.2-stable_win64.exe --path game res://scenes/phase02_preview.tscn
```

Godot must import new PNGs before a headless run can load them:
`godot --path game --headless --import`.

## Project config

- `spriteforge.json` - project style string, output dirs, profile params
- `spriteforge_styles/ae_*.json` - the three Phase 02 style presets (win over
  Sprite Forge's own presets)
- `pipelines/phase02_*.json` - complete job records (prompt, preset, seed, params)
- `game/data/rigs/` - rig definition, presets, part metadata

## Hard-won facts

- The `character` profile defaults to `view: "front view, facing the viewer"`.
  Override it or you get a front-facing "side" reference.
- Text-to-image will not reliably produce a true side elevation. Use the
  `turnaround` profile (`directions=4, mirror=true`) as an edit of the reference.
- Prompting "muscular warrior arm" gets you an arm with an eye. Describe limbs as
  anatomy, not as characters: "a body part only, no head, no face, no eyes".
- The pixel-art LoRA only engages for sheet profiles with `pixel_grid` set; the
  character/animation runs in this project never touch it.
- `Bone2D.rest` must be assigned after position/rotation, and Godot warns
  "No Bone2D children" for leaf bones - harmless.
- Godot logs `Cannot instantiate RenderingDevice-based renderer ... 'compatibility'`
  and silently runs Forward+ here. Capture output is unaffected.

## Rules

Strict isolation: nothing outside the project directory, no admin rights,
localhost only, no paid APIs. Docs are the source of truth. Never commit
`tools/`, venvs, weights, `assets/generated/` or `assets/approved/`.
