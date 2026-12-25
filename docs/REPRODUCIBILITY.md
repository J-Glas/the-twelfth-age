# REPRODUCIBILITY - The Twelfth Age

How to get from a fresh clone to the same frames, on another Windows machine, with
no undocumented steps. Everything here is project-local: no admin rights, no PATH
or registry changes, no global installs, no Docker, no cloud, no paid API.

Status of this document: written from the working installation on 2026-12-09.
`scripts/bootstrap.ps1 -Step status` was executed and reports every component
present. The install branches of the script are the commands the working
installation was built with and are recorded in `docs/DEPENDENCIES.md`; they have
**not** been executed end to end on a clean machine (that would mean reinstalling a
working toolchain). A first clean-machine run is the remaining verification step.

## 1. What the repository contains and what it does not

| Data | In Git | Reconstructed by | Notes |
|---|---|---|---|
| Godot project, scripts, scenes | yes | - | `game/` |
| Production pipelines, tests, specs, templates | yes | - | `pipelines/`, `scripts/`, `tests/`, `units/` |
| Style presets | yes | - | `spriteforge_styles/` |
| Refined candidate assets (phase02, phase03, phase04) | yes | pipeline re-run | the reviewable/committable results |
| Approved assets | yes | - | `assets/approved/` |
| Review evidence and gate reports | yes | pipeline re-run | `reports/` (selected files) |
| Raw generation output | no | GPU re-run, seed-identical | `assets/generated/` - ~475 MB of candidates |
| Toolchain: ComfyUI, Sprite Forge, Godot, uv, CPython, venvs | no | `scripts/bootstrap.ps1` | `tools/` - 26 GB |
| Model weights | no | `forge.py setup` | ~11 GB in `tools/comfyui/models` |
| Machine-local editor config | no | edit locally | `.vibe/mcp.json` |

Raw generation output is excluded because it is reproducible from the committed
declarations: seeds, prompts, parameters and keep-clauses all live in `units/` and
`pipelines/`, and `reports/_p03_state.json` records the parameter hash of every job.
Everything a human judges is in Git.

## 2. Hardware

Measured on the reference machine (docs/DEPENDENCIES.md records the pins):

- GPU: NVIDIA RTX 4060 Ti, 8188 MB VRAM - the binding constraint
- CPU/RAM: Ryzen 5 5600X, 32 GB
- Driver: 621.47 (CUDA 12.8 runtime via the torch cu128 wheels)
- Disk: ~26 GB for the toolchain and weights, ~500 MB for generated output

VRAM is the limit that shapes the pipeline: 8 GB forces one GPU job at a time and
caps `frame_candidates` at 1, which is why extra candidates come from a second seed
run rather than from more samples (docs/DECISIONS.md D26). Peak measured usage is
7908 MB of 8188 MB. A card with less than ~7 GB will fail on the animation profile.

## 3. Bootstrap

```
# report what is present, change nothing
powershell -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -Step status

# toolchain + weights (idempotent; skips whatever exists)
powershell -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -Step all

# individual stages
powershell -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -Step tools
powershell -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -Step models
powershell -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -Step godot
```

The pins live in one place at the top of `scripts/bootstrap.ps1` and are mirrored in
`docs/DEPENDENCIES.md`; `docs/MODEL_MANIFEST.md` records each weight file with size,
licence, source and SHA256.

Prerequisites the script does not install (they are system-level and out of scope
for a project-local setup): Git for Windows, and a Python 3.9+ interpreter to create
the project venv (`python -m venv`). Windows 11 with PowerShell 5.1+ is assumed.

### Editor / agent MCP configuration

The Sprite Forge MCP endpoint is configured per checkout in `.vibe/mcp.json`, which
holds absolute paths to *this* clone and is therefore not committed (`.vibe/` is
ignored). Recreate it by pointing the command at the local venv:

```json
{
  "mcpServers": {
    "sprite-forge": {
      "command": "<repo>/tools/venv/Scripts/python.exe",
      "args": ["<repo>/tools/sprite-forge/forge.py", "mcp"],
      "env": { "SPRITEFORGE_COMFY": "<repo>/tools/comfyui" }
    }
  }
}
```

The MCP endpoint is optional: every pipeline in this repository calls the Sprite
Forge CLI directly.

## 4. Reproduce an asset

```
bash scripts/start_comfyui.sh                      # 127.0.0.1:8188 only
tools/venv/Scripts/python.exe tools/sprite-forge/forge.py doctor
tools/venv/Scripts/python.exe tests/smoke_gpu.py

# one unit, from its declarative spec
tools/venv/Scripts/python.exe scripts/phase03_produce.py --specs-dir units/specs_ext --only medieval_knight
bash scripts/run_phase03.sh                        # select -> refine -> idle -> teams -> QA -> anatomy -> evidence
```

The screenshot-level detail of the pipeline is in `docs/ASSET_PIPELINE.md`. Two
properties matter for reproducibility and are easy to break:

- `--force` bypasses this project's job cache; Sprite Forge has its own manifest
  cache, so a true regeneration needs `--regen` (which also passes `--force`).
- A job is skipped only when its *parameter hash* matches, so editing a prompt,
  a beard clause or a parameter in `pipelines/phase03_defaults.json` invalidates
  exactly the jobs that changed. This is what makes an interrupted run resumable.

## 5. What is not reproducible, and why that is recorded

- **Sampling is deterministic per seed but not portable across GPU/driver
  generations.** The same seed on a different card or driver version can produce a
  different image. The seeds in `units/` reproduce the reviewed frames on the
  reference machine; elsewhere the *process* reproduces, not the exact pixels. The
  committed refined assets are the record of what was actually reviewed.
- **CLIP ViT-B/32 is fetched into the user-level HuggingFace cache**
  (`~/.cache/huggingface`), outside the project directory, so it is not covered by
  the project backup. It is used for ranking only and can be dropped without
  affecting a reproduction; `forge.py setup` re-downloads it.
- **`z_image_turbo_int8_convrot.safetensors` is present but unused** by any
  pipeline in this repository. It is listed in `docs/MODEL_MANIFEST.md` as unused so
  nobody mistakes it for part of the pinned toolchain.

## 6. Verification that this document is true

| Claim | How it was checked |
|---|---|
| every component present | `scripts/bootstrap.ps1 -Step status` on 2026-12-09 |
| weights are the pinned ones | SHA256 + size in `docs/MODEL_MANIFEST.md`, computed from the local files |
| the pipeline runs from committed declarations | `tests/phase03_stress.py` (interrupt, resume, cache hit) |
| gates pass on the committed frames | `reports/phase03_qa.json`, re-derived from the PNGs, not from logs |
| the repository can be rebuilt from the remote | fresh clone verification in `docs/archive/REPOSITORY_SETUP_REPORT.md` |
