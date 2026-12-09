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

## Ownership categories (what is ours, what is not)

| Category | Examples | Status |
|---|---|---|
| **Age Evolution source code and design** | `game/`, `pipelines/`, `scripts/`, `tests/`, `units/`, `docs/` | proprietary, all rights reserved by the project owner. **No open-source licence is applied.** |
| **Third-party code** | Godot (MIT), ComfyUI (GPL-3.0), Sprite Forge (MIT), Python libraries (PSF/BSD/HPND/Apache-2.0) | used as tools, not redistributed with the game; see the table above and `docs/DEPENDENCIES.md` |
| **AI model weights** | FLUX.2 Klein 4B, Qwen3 4B encoder, FLUX.2 VAE, pixel-art LoRA, BiRefNet | Apache-2.0 / MIT per the pinned catalogue; never committed or redistributed. `docs/MODEL_MANIFEST.md` records each file |
| **Generated game assets** | every file in `assets/phase02`, `assets/phase03`, `assets/phase04`, `assets/approved` | original output of the models above plus human curation. Treated as project property |
| **Third-party artwork and audio** | none | no third-party art, music, sound or UI is used. Any future addition must be cleared in writing before it ships |

Two honest limits on this document:

- It records licence *claims* taken from upstream licence files and the pinned
  catalogue. It is not legal advice, and it does not assert that a licence will
  survive a future change by its author. Where a licence question matters
  commercially, it is escalated to the owner for qualified review.
- The GPL-3.0 status of ComfyUI is not a problem for the shipped game because
  ComfyUI is tooling that runs locally and is not distributed. That reasoning holds
  only as long as no ComfyUI code is copied into `game/` and no ComfyUI build is
  bundled with a release. `docs/RELEASE_PROCESS.md` keeps that boundary explicit.

## What ships: the notice inside the build (REQ-H03)

The reasoning above separates tools from distributed code. Godot is the one component on
the wrong side of that line: the engine binary **is** distributed inside
`game/export/windows/AgeEvolution.exe`, so its MIT notice must accompany the copy.

Decision, recorded here as the wording record:

| Item | Decision |
|---|---|
| File | `game/THIRD_PARTY_NOTICES.txt` — plain text, inside the Godot project, therefore inside the exported PCK |
| Packaging | `game/export_presets.cfg` → `include_filter="THIRD_PARTY_NOTICES.txt"` (a `.txt` is not a resource, so `export_filter="all_resources"` alone would not carry it) |
| In-game surface | `game/scenes/credits.tscn`, reachable from the main menu ("Credits & Licences"). It **reads the packaged file** with `FileAccess`; the text is not copied into GDScript, so the screen cannot drift from the file the release ships |
| Engine notice | Reproduced verbatim from `Engine.get_license_text()` in a build of the same engine version (4.7.2-stable, build `ed1daf0bf`), not retyped from memory |
| Project line | `Age Evolution / Copyright (c) 2026 Jens Glasbrenner. All rights reserved.` — the same identity the repository's own commits carry. The project still offers no open-source licence for its own code, design, data or art |
| Not repeated | The copyright notices for the third-party libraries compiled into Godot (102 components, `Engine.get_copyright_info()`). They belong to the engine distribution and are listed in Godot's own `COPYRIGHT.txt`; the notice points there instead of guessing at a partial list |
| Verification | The `export` suite reports two independent facts: `scripts/verify_export.ps1` finds `THIRD_PARTY_NOTICES.txt` in the packaged file list inside the executable, and `game/scripts/selftest.gd` — running inside the shipped build — opens the file from `res://` and asserts the engine copyright, the MIT grant and the project line are in it |

Two limits, stated plainly:

- The owner has **not** reviewed this wording. Recording a decision here is not a legal
  review and is not a claim that one happened. The obligation being discharged (MIT: the
  notice accompanies copies) is quoted from the licence text itself.
- The copyright line names the repository's own git identity. If the legal owner of the
  project is a different entity, that line is the thing to correct — one line in
  `game/THIRD_PARTY_NOTICES.txt`, nothing else depends on it. The export preset's
  `application/copyright` field is separate release metadata and is handled by REQ-H08.

## Audio (Phase 05)

The soundscape is **original work generated inside this repository**, not a download and not a
third-party asset. Every cue is synthesised by `pipelines/phase05_audio.py` from oscillators,
shaped noise and envelopes, written as 16-bit mono WAV at 44.1 kHz. There is no sample, no
sample library, no purchased sound pack and no generation service involved, so the provenance
of each file is that script and nothing else.

The cues therefore carry the project's own terms rather than a third-party licence: original
work, `Copyright (c) 2026 Jens Glasbrenner. All rights reserved.`, distributed only inside this
private repository and its builds.

| File | Source | Terms |
|---|---|---|
| `audio/ui_click.wav` | `pipelines/phase05_audio.py`, original synthesis | project's own work |
| `audio/melee_impact.wav` | `pipelines/phase05_audio.py`, original synthesis | project's own work |
| `audio/ranged_shot.wav` | `pipelines/phase05_audio.py`, original synthesis | project's own work |
| `audio/structure_impact.wav` | `pipelines/phase05_audio.py`, original synthesis | project's own work |
| `audio/recruit.wav` | `pipelines/phase05_audio.py`, original synthesis | project's own work |
| `audio/era_advance.wav` | `pipelines/phase05_audio.py`, original synthesis | project's own work |
| `audio/victory.wav` | `pipelines/phase05_audio.py`, original synthesis | project's own work |
| `audio/defeat.wav` | `pipelines/phase05_audio.py`, original synthesis | project's own work |
| `audio/ambience.wav` | `pipelines/phase05_audio.py`, original synthesis | project's own work |

Re-running the script regenerates the same files byte for byte: the noise source is seeded.

