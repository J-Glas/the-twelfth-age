# MODEL MANIFEST - The Twelfth Age

Weights are never committed and never redistributed. This is the inventory a fresh
machine needs in order to rebuild `tools/comfyui/models`, plus the fingerprint of the
copy the reviewed frames were actually generated with.

Installed by `tools/venv/Scripts/python.exe tools/sprite-forge/forge.py setup`, which
reads the pinned catalogue `tools/sprite-forge/models/catalog.json` (Sprite Forge
commit `3a398aa`). Sizes and SHA256 were computed from the local files on 2026-12-09;
folder, role and licence are transcribed from that catalogue, not guessed.

| File | Folder | Size | Licence | SHA256 | Role | Status |
|---|---|---|---|---|---|---|
| `flux-2-klein-4b-fp8.safetensors` | diffusion_models | 4.07 GB | Apache 2.0 | `97ed34fe0567e436200f2faee3939b88f2b5d99f8af2a4dc16532c4245c0ccb6` | main generator and reference editor (4B, 4 steps) | used |
| `qwen_3_4b_fp8_mixed.safetensors` | text_encoders | 5.63 GB | Apache 2.0 | `72450b19758172c5a7273cf7de729d1c17e7f434a104a00167624cba94f68f15` | text encoder for FLUX.2 Klein 4B and Z-Image Turbo (Qwen3 4B) | used |
| `flux2-vae.safetensors` | vae | 0.34 GB | Apache 2.0 | `d64f3a68e1cc4f9f4e29b6e0da38a0204fe9a49f2d4053f0ec1fa1ca02f9c4b5` | FLUX.2 VAE | used |
| `ae.safetensors` | vae | 0.34 GB | Apache 2.0 | `afc8e28272cd15db3919bacdb6918ce9c1ed22e96cb12c4d5ed0fba823529e38` | Z-Image VAE | **unused** |
| `pixel_art_sprite_klein4b.safetensors` | loras | 0.33 GB | Apache 2.0 | `24e938f510f5dd0c890ac8b1078f4abb87a50c9c053b2e85c44821c0f30011ad` | pixel-art sprite LoRA for FLUX.2 Klein 4B (Limbicnation, trained on CC0 data) | used |
| `birefnet.safetensors` | background_removal | 0.44 GB | MIT | `9ab37426bf4de0567af6b5d21b16151357149139362e6e8992021b8ce356a154` | background removal (BiRefNet) | used |
| `z_image_turbo_int8_convrot.safetensors` | diffusion_models | 6.20 GB | Apache 2.0 | `be517ebd47c912a5626a588e1aeea43e6be4a43c0cdcd2b48a2a780d9f358635` | detailed generator for portraits and the max presets (6B, 8 steps) | **unused** |

Total: 17.3 GB.

Upstream URLs, as pinned in the catalogue:

- `flux-2-klein-4b-fp8.safetensors`: https://huggingface.co/black-forest-labs/FLUX.2-klein-4b-fp8/resolve/main/flux-2-klein-4b-fp8.safetensors
- `qwen_3_4b_fp8_mixed.safetensors`: https://huggingface.co/Comfy-Org/z_image_turbo/resolve/main/split_files/text_encoders/qwen_3_4b_fp8_mixed.safetensors
- `flux2-vae.safetensors`: https://huggingface.co/Comfy-Org/flux2-dev/resolve/main/split_files/vae/flux2-vae.safetensors
- `ae.safetensors`: https://huggingface.co/Comfy-Org/z_image_turbo/resolve/main/split_files/vae/ae.safetensors
- `pixel_art_sprite_klein4b.safetensors`: https://huggingface.co/Limbicnation/pixel-art-lora/resolve/main/pytorch_lora_weights.comfyui.safetensors
- `birefnet.safetensors`: https://huggingface.co/Comfy-Org/BiRefNet/resolve/main/background_removal/birefnet.safetensors
- `z_image_turbo_int8_convrot.safetensors`: https://huggingface.co/Comfy-Org/z_image_turbo/resolve/main/split_files/diffusion_models/z_image_turbo_int8_convrot.safetensors

## Not verified here, and therefore not claimed

- The SHA256 values fingerprint the local copy. They match the upstream artefact only
  if it was not replaced after download; that is not asserted.
- `z_image_turbo_int8_convrot.safetensors` and the pixel-art LoRA are present because
  Sprite Forge's setup installs them. **Neither is used by any pipeline in this
  repository**: the pixel-art LoRA only engages for sheet profiles with `pixel_grid`
  set, which this project never uses, and Z-Image Turbo is an alternative generator
  that was never selected. They are listed so nobody mistakes them for part of the
  pinned toolchain; their licences are the catalogue's claim, not re-verified here.
- `vae/ae.safetensors` belongs to the Z-Image family; the FLUX pipeline uses
  `flux2-vae.safetensors`.
- CLIP ViT-B/32 (catalogue: ranking only) is downloaded into the **user-level**
  HuggingFace cache rather than into the project. It is therefore not covered by the
  project backup and can be re-fetched; see docs/REPRODUCIBILITY.md.
- No weight here is redistributed, and none is a dependency of the shipped game.
  They are production tooling.
