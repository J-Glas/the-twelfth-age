# LICENSES — Age Evolution

Every dependency and model weight is free for commercial use. Verified against
upstream license files / HuggingFace metadata on 2026-12-08.

## Code & tools
| Component | License | Commercial use of outputs |
|---|---|---|
| Godot 4.7.2 | MIT | yes |
| ComfyUI v0.47.5 | GPL-3.0 | yes (running it locally; no source distribution) |
| Sprite Forge @3a398aa | MIT | yes |
| PyTorch 2.14.1 | BSD-3 | yes |
| Pillow 13.0.0 | HPND | yes |
| scipy / numpy | BSD-3 | yes |
| requests | Apache-2.0 | yes |

## Model weights
| Model | License (verified) | Notes |
|---|---|---|
| FLUX.2 Klein 4B (fp8 build used by Sprite Forge) | Apache-2.0 | huggingface.co/black-forest-labs/FLUX.2-klein-4B tag `license:apache-2.0` |
| Qwen3 4B fp8 text encoder | Apache-2.0 | |
| FLUX.2 VAE | Apache-2.0 | |
| pixel-art LoRA (klein4b) | Apache-2.0 | |
| BiRefNet | MIT | background removal |
| CLIP ViT-B/32 | MIT | ranking only, no output content |

## Deliberately avoided (non-commercial or unclear)
- FLUX.1 [dev] / FLUX.2 Klein 9B (Black Forest Labs non-commercial license)
- Qwen-Image 2.1, RMBG-2.0 (per Sprite Forge THIRD_PARTY_NOTICES)
- Any copyrighted game assets, music or character designs — none used; all art is
  original AI-generated output from Apache-2.0/MIT models plus human curation.

Note: some storefronts require disclosure of AI-generated assets at publish time;
that is a store-policy matter, not a license restriction.
