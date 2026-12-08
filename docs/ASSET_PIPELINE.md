# ASSET_PIPELINE — Age Evolution

Fully local, offline, reproducible. Everything runs inside the project directory.

## Components (all pinned — see docs/DEPENDENCIES.md)

```
tools/godot/                 Godot 4.7.2-stable editor (portable exe)
tools/comfyui/               ComfyUI v0.47.5 + venv (torch 2.14.1+cu130)
tools/sprite-forge/          Sprite Forge @ 3a398aa (MIT) — CLI + MCP server
tools/venv/                  project Python 3.15 venv (Pillow 13.0.0, scipy, numpy, requests)
```

## Models (downloaded by `forge.py setup` into ComfyUI's models dir)

| File | Size | License | Role |
|---|---|---|---|
| flux-2-klein-4b-fp8.safetensors | 4.07 GB | Apache 2.0 | main image/edit model (8 GB VRAM tier) |
| qwen_3_4b_fp8_mixed.safetensors | 5.63 GB | Apache 2.0 | text encoder |
| flux2-vae.safetensors | 0.34 GB | Apache 2.0 | VAE |
| pixel_art_sprite_klein4b.safetensors | 0.33 GB | Apache 2.0 | pixel-art LoRA (optional) |
| birefnet.safetensors | 0.42 GB | MIT | background removal |
| clip-vit-base-patch32 | 0.6 GB | MIT | ranking / likeness |

## Flow

1. `bash scripts/start_comfyui.sh` — ComfyUI on http://127.0.0.1:8188 (localhost only)
2. `tools/venv/Scripts/python.exe tools/sprite-forge/forge.py character <id> "<prompt>" --project .`
   → transparent full-body reference in assets/generated/characters
3. `... forge.py sprite <name> -p animation --character <id> --set action=walk --set facing=right --project .`
   → frames + sheet + atlas + GIF in assets/generated
4. `tools/venv/Scripts/python.exe pipelines/postprocess.py <dir> --out assets/approved --height 256 --ground-align`
   → defringe, crop, align, scale, sheet assembly
5. `tools/venv/Scripts/python.exe tests/validate_assets.py assets/approved`
   → automated QA (transparency, sizes, animation continuity)
6. Preview: open pipelines/preview.html (or Godot scene) for human review
7. Human approves → asset is copied to assets/approved and imported into game/

## Project style
One shared style string in `spriteforge.json` keeps every asset consistent
(hand-drawn early-2000s cartoon, strong outlines, side view, transparent).

## MCP connection
Sprite Forge ships an MCP stdio server: `python tools/sprite-forge/forge.py mcp`.
Registered project-locally in `.vibe/mcp.json` (see docs/DECISIONS.md).
If the MCP client is unavailable, the CLI above is the supported path.

## Cleanup
`bash scripts/stop_all.sh` stops ComfyUI; `bash scripts/cleanup.sh` removes
transient outputs and caches without touching models or venvs.
