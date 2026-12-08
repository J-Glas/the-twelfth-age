# PHASE 01 REPORT — Environment & Asset Pipeline

Date: 2026-12-08. Status: COMPLETE (all completion criteria met, git checkpoint committed).

## 1. Environment inspection (verified)
- OS: Windows 11 Pro 10.0.26300 · CPU: AMD Ryzen 5 5600X (6C/12T) · RAM: 32 GB
- GPU: NVIDIA GeForce RTX 4060 Ti, 8188 MiB VRAM, driver 621.47
- Disk: C: 590 GB free · Git 2.56.1 · Python 3.15.2 (system)

## 2. Isolated environment (all under tools/, nothing system-wide)
- Godot 4.7.2-stable portable → tools/godot — starts; opens game/ headless, exit 0
- ComfyUI v0.47.5 (tag pinned) → tools/comfyui — venv on project-local CPython 3.12.16
  (installed via project-local uv into tools/python312), torch 2.9.1+cu128,
  torchvision 0.24.1+cu128, torchaudio, full requirements minus native-only extras
  (kornia installed with prebuilt wheels; spandrel/PyOpenGL/comfy-angle skipped — unused)
- Sprite Forge @ 3a398aa (MIT) → tools/sprite-forge — CLI + project-local MCP config
  (.vibe/mcp.json → forge.py mcp)
- Project venv tools/venv (Python 3.15.2): Pillow 13.0.0, scipy, numpy, requests
- ComfyUI bound to 127.0.0.1:8188 only (start: scripts/start_comfyui.sh, stop: scripts/stop_all.sh)

## 3. GPU smoke test (tests/smoke_gpu.py — PASS)
cuda_available=true, RTX 4060 Ti, 8188 MB total VRAM, CUDA 12.8 runtime, 20× 2048² matmul in 0.078 s.

## 4. Image-generation smoke test (PASS)
`forge.py sprite setup_test "glowing blue mana potion..."` → status ok, no problems,
512×512 transparent PNG in 18.1 s generation / 19.1 s total, peak VRAM 7448 MB, peak power 145 W.

## 5. Licenses (docs/LICENSES.md — verified against upstream metadata)
All models Apache-2.0 or MIT: FLUX.2 Klein 4B fp8 (Apache-2.0, HF tag license:apache-2.0),
Qwen3 4B fp8 encoder (Apache-2.0), FLUX.2 VAE (Apache-2.0), pixel LoRA (Apache-2.0),
BiRefNet (MIT), CLIP ViT-B/32 (MIT). Godot MIT, ComfyUI GPL-3.0 (local run),
Sprite Forge MIT, PyTorch BSD-3. Commercial use of generated outputs: allowed.
Non-commercial models (FLUX.1-dev, FLUX.2 9B, Qwen-Image, RMBG-2.0) deliberately not used.

## 6. Generated assets (originals, locally produced)
- assets/generated/characters/stone_warrior.png — 768×768 transparent character reference,
  status ok, 14.0 s generation, 2 candidates, chosen: first clean take
- assets/generated/stone_warrior_walk/ — 4 walk frames facing right (256×256 each)
  + sheet + atlas + GIF, status ok; animation run peak VRAM 7657 MB, peak power 149 W
- Post-processed to assets/approved/ (defringe, crop, bottom ground-align, scale to 256 px,
  uniform-cell sheet assembly): stone_warrior.png (153×256), walk_right_0..3.png,
  stone_warrior_walk_sheet.png, stone_warrior_walk.atlas.json, stone_warrior_walk.gif

## 7. QA results (tests/validate_assets.py — PASS, exit 0)
6/6 images RGBA with real transparency (alpha 0–255); animation: 4 frames, uniform cells,
frame mean-abs-diff [42.8, 50.7, 37.8, 23.5] after bottom-centre normalisation
(raw generated frames: [21.2, 24.6, 17.5, 10.8]) — smooth cycle, lowest diff on the
wrap-around frame as expected for a loop. Report: reports/validate_approved.json

## 8. Previews (working)
- pipelines/preview.html — HTML preview (static reference + animated sheet via atlas JSON)
- game/scenes/preview.tscn — Godot scene, verified: runs, plays 4-frame walk @ 8 fps, exit 0;
  rendered screenshot reports/preview_screenshot.png (1280×720, sprites visible)
- Sprites imported into game/assets/sprites/

## 9. Known limitations
- Human visual review still required: open pipelines/preview.html or the Godot preview scene.
- torch 2.14.x+cu130 on Python 3.15 crashed ComfyUI with a Windows access violation in the
  FLUX text encoder; fixed by project-local CPython 3.12.16 + torch 2.9.1+cu128 (see DECISIONS D11).
- Budget: Vibe included-usage not programmatically measurable here; kept minimal
  (local models only, no paid APIs, no extra services).

## 10. Git checkpoint
Committed on master — see `git log` (checkpoint "Phase 01 complete").
