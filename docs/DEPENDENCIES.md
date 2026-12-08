# DEPENDENCIES — Age Evolution (all pinned, all project-local)

Nothing is installed system-wide. No PATH/registry changes. All under `tools/`.

## Tools
| Component | Version / revision | Source | License |
|---|---|---|---|
| Godot editor | 4.7.2-stable (official build ed1daf0bf) | github.com/godotengine/godot/releases | MIT |
| ComfyUI | tag v0.47.5 | github.com/Comfy-Org/ComfyUI | GPL-3.0 |
| Sprite Forge | commit 3a398aa2da4fde1982061c9d9b5b5ac1aaf799e2 (main) | github.com/Noamcelermajer/comfyui-text-to-sprite-mcp | MIT |
| uv (standalone binary) | 0.13.13 | github.com/astral-sh/uv | Apache-2.0/MIT |
| CPython (ComfyUI) | 3.12.16 via uv, tools/python312 | python.org builds | PSF |
| Python (project venv) | 3.15.2 (system, venv only) | python.org | PSF |
| Pillow | 13.0.0 | PyPI | HPND (PIL) |
| scipy / numpy / requests | pinned in tools/venv | PyPI | BSD / BSD / Apache-2.0 |
| (Phase 02) no new dependency | - | - | scipy's `ndimage` (already present) covers island labelling and mask erosion in the gates and the rig prep |
| PyTorch | 2.9.1+cu128, torchvision 0.24.1+cu128, torchaudio | download.pytorch.org/whl/cu128 | BSD-3 |

Note: torch 2.14.x+cu130 on Python 3.15 caused a Windows access-violation crash inside
ComfyUI's FLUX text encoder on the RTX 4060 Ti (driver 621.47). The stable, verified combo
is CPython 3.12.16 + torch 2.9.1+cu128 (see docs/DECISIONS.md D11).

## ComfyUI Python requirements
Installed from `tools/comfyui/requirements.txt` at tag v0.47.5 (pinned upstream).
Key pins: comfyui-frontend-package==1.59.15, transformers>=4.50.3, safetensors>=0.4.2, einops, kornia, etc.

## Model weights (in tools/comfyui/models, not committed)
| File | Size | License | Source |
|---|---|---|---|
| flux-2-klein-4b-fp8.safetensors | 4.07 GB | Apache 2.0 | black-forest-labs FLUX.2 Klein 4B (via Sprite Forge catalog) |
| qwen_3_4b_fp8_mixed.safetensors | 5.63 GB | Apache 2.0 | Qwen3 4B fp8 text encoder |
| flux2-vae.safetensors | 0.34 GB | Apache 2.0 | FLUX.2 VAE |
| pixel_art_sprite_klein4b.safetensors | 0.33 GB | Apache 2.0 | pixel-art LoRA |
| birefnet.safetensors | 0.42 GB | MIT | BiRefNet background removal |
| openai/clip-vit-base-patch32 | 0.6 GB | MIT | HuggingFace |

Commercial use of all outputs: allowed (Apache-2.0 / MIT). See docs/LICENSES.md.

## Reinstall (reproducible)
```
# project venv (Pillow etc.)
python -m venv tools/venv && tools/venv/Scripts/pip install pillow==13.0.0 scipy numpy requests
# ComfyUI venv on project-local CPython 3.12
tools/uv/uv.exe python install 3.12 --install-dir tools/python312
cd tools/comfyui && ../uv/uv.exe venv --python ../python312/cpython-3.12.16-windows-x86_64-none/python.exe venv
VIRTUAL_ENV=$PWD/venv ../uv/uv.exe pip install torch==2.9.1+cu128 torchvision==0.24.1+cu128 torchaudio --index-url https://download.pytorch.org/whl/cu128
VIRTUAL_ENV=$PWD/venv ../uv/uv.exe pip install -r requirements.txt   # kornia ok on cp312; spandrel/PyOpenGL/comfy-angle optional
# models
SPRITEFORGE_COMFY=$PWD/../tools/comfyui ../../tools/venv/Scripts/python.exe ../sprite-forge/forge.py setup
```
