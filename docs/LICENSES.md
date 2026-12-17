# LICENSES — The Twelfth Age

Every dependency and model weight is free for commercial use. Verified against
upstream license files / HuggingFace metadata on 2026-12-08.

## First Fire — original score for issues #132 and #169

Project's own work, all rights reserved for The Twelfth Age, including commercial distribution
with the game. The score and instruments were recomposed and programmed for this project in
[regenerate_audio.py](../pipelines/regenerate_audio.py). Run
`python3 pipelines/regenerate_audio.py` to render the listening masters; `first_fire.py`
remains as a compatibility entry point. All voices use mathematical oscillators and seeded
filtered noise. No recordings, samples, external melodies, soundfonts or third-party music
were used. Age of War informed only the rhythmic mood and Blade Runner the spacious synth
texture. Owner listening approval is required before merge.

### Listening guide for owner review (issue #248)

The opening ember-call rises through a minor third and fifth, reaches the octave, then settles
back through a minor seventh. Follow that contour through each change of register and across
the loop boundary. Each playable era has its own master and a faded short preview under
`assets/audio_review/eras/`; measured peaks and clipping are in its `report.json`. The owner
must approve every arrangement before music acceptance. The older `dawn.wav`, `empire.wav` and
`orbit.wav` files are compatibility copies, not additional arrangements.

| Master | Arrangement |
| --- | --- |
| [menu.wav](../game/score/menu.wav) | Rain-noir pads and a sparse expressive call, without drums |
| [stone_age.wav](../game/score/stone_age.wav) | Primal skin pulse, breathy lead and open fifths |
| [mythic_dawn.wav](../game/score/mythic_dawn.wav) | Call-and-response drums with a warm bronze reed |
| [iron_empire.wav](../game/score/iron_empire.wav) | Marching low brass and disciplined martial drums |
| [arcane_empire.wav](../game/score/arcane_empire.wav) | Dark horn riff, glass arpeggio and occult minor colour |
| [gunpowder_age.wav](../game/score/gunpowder_age.wav) | Syncopated field drums and a roughened brass pulse |
| [industrial_age.wav](../game/score/industrial_age.wav) | Steam-driven sequence, distorted bass and iron percussion |
| [world_war.wav](../game/score/world_war.wav) | Relentless snare march, low brass and trench-dark harmony |
| [modern_age.wav](../game/score/modern_age.wav) | Tight electronic kick, bass sequence and cold lead |
| [near_future.wav](../game/score/near_future.wav) | Drone-like arpeggio engine under wide detuned pads |
| [cyberpunk.wav](../game/score/cyberpunk.wav) | Neon sixteenth-note sequence, sub-bass and noir synth lead |
| [orbital.wav](../game/score/orbital.wav) | Wide analog pads, soaring lead and orbital pulse |
| [cosmic_age.wav](../game/score/cosmic_age.wav) | The leitmotif at its darkest: dissonant pads, deep sub and relentless arpeggio |
| [victory.wav](../game/score/victory.wav) | The call rises to the octave over a major chord |
| [defeat.wav](../game/score/defeat.wav) | The same call slows and drops an octave into minor |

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
| **The Twelfth Age source code and design** | `game/`, `pipelines/`, `scripts/`, `tests/`, `units/`, `docs/` | proprietary, all rights reserved by the project owner. **No open-source licence is applied.** |
| **Third-party code** | Godot (MIT), ComfyUI (GPL-3.0), Sprite Forge (MIT), Python libraries (PSF/BSD/HPND/Apache-2.0) | used as tools, not redistributed with the game; see the table above and `docs/DEPENDENCIES.md` |
| **AI model weights** | FLUX.2 Klein 4B, Qwen3 4B encoder, FLUX.2 VAE, pixel-art LoRA, BiRefNet | Apache-2.0 / MIT per the pinned catalogue; never committed or redistributed. `docs/MODEL_MANIFEST.md` records each file |
| **Generated game assets** | every file in `assets/phase02`, `assets/phase03`, `assets/phase04`, `assets/approved` | original output of the models above plus human curation. Treated as project property |
| **Third-party artwork and audio** | none | no third-party art, music, sound or UI is used. Any future addition must be cleared in writing before it ships. The Phase 07 audio pack is regenerated inside this repository, declares no third-party copyright and is project property, recorded file by file under "Audio (Phase 07)" below |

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
`game/export/windows/TheTwelfthAge.exe`, so its MIT notice must accompany the copy.

Decision, recorded here as the wording record:

| Item | Decision |
|---|---|
| File | `game/THIRD_PARTY_NOTICES.txt` — plain text, inside the Godot project, therefore inside the exported PCK |
| Packaging | `game/export_presets.cfg` → `include_filter="THIRD_PARTY_NOTICES.txt"` (a `.txt` is not a resource, so `export_filter="all_resources"` alone would not carry it) |
| In-game surface | `game/scenes/credits.tscn`, reachable from the main menu ("Credits & Licences"). It **reads the packaged file** with `FileAccess`; the text is not copied into GDScript, so the screen cannot drift from the file the release ships |
| Engine notice | Reproduced verbatim from `Engine.get_license_text()` in a build of the same engine version (4.7.2-stable, build `ed1daf0bf`), not retyped from memory |
| Project line | `The Twelfth Age / Copyright (c) 2026 Jens Glasbrenner. All rights reserved.` — the same identity the repository's own commits carry. The project still offers no open-source licence for its own code, design, data or art |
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

The fallback soundscape is **original work generated inside this repository**, not a download
and not a third-party asset. Every cue is copied from the rebuilt pack by
`pipelines/regenerate_audio.py` and written as 16-bit mono WAV at 44.1 kHz. There is no sample,
no sample library, no purchased sound pack and no generation service involved.
`pipelines/phase05_audio.py` remains as a compatibility entry point.

The cues therefore carry the project's own terms rather than a third-party licence: original
work, `Copyright (c) 2026 Jens Glasbrenner. All rights reserved.`, distributed only inside this
private repository and its builds.

| File | Source | Terms |
|---|---|---|
| `audio/ui_click.wav` | `pipelines/regenerate_audio.py`, original synthesis | project's own work |
| `audio/melee_impact.wav` | `pipelines/regenerate_audio.py`, original synthesis | project's own work |
| `audio/ranged_shot.wav` | `pipelines/regenerate_audio.py`, original synthesis | project's own work |
| `audio/structure_impact.wav` | `pipelines/regenerate_audio.py`, original synthesis | project's own work |
| `audio/recruit.wav` | `pipelines/regenerate_audio.py`, original synthesis | project's own work |
| `audio/era_advance.wav` | `pipelines/regenerate_audio.py`, original synthesis | project's own work |
| `audio/victory.wav` | `pipelines/regenerate_audio.py`, original synthesis | project's own work |
| `audio/defeat.wav` | `pipelines/regenerate_audio.py`, original synthesis | project's own work |
| `audio/ambience.wav` | `pipelines/regenerate_audio.py`, original synthesis | project's own work |

Re-running the script regenerates the same files byte for byte: the noise source is seeded.

## Audio (Phase 07)

<!-- BEGIN phase07-audio-licences: generated, do not edit by hand -->

### The rebuilt Phase 07 pack: `the-twelfth-age-original-audio` 2.0.0
Every take is regenerated in this repository by `pipelines/regenerate_audio.py` from
seeded oscillators, envelopes and filtered noise. No recording, sample library, soundfont,
model weight, network or paid service is involved. `SOUND_MANIFEST.json` ships beside the
audio and is the authority for file hashes, durations, levels and cue metadata;
`pipelines/phase07_audio_prepare.py` validates it and derives `game/data/audio_cues.json`.
Terms: original work produced for this project, project property, all rights reserved by
the project owner, with no third-party copyright embedded. Nothing here is third-party
audio. Owner listening approval is still required before merge.

| File | Era | Event | Source | Terms |
|---|---|---|---|---|
| `audio/ambience/ambience_classical_loop.wav` | classical | ambience.bed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/ambience/ambience_futuristic_loop.wav` | futuristic | ambience.bed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/ambience/ambience_industrial_loop.wav` | industrial | ambience.bed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/ambience/ambience_medieval_loop.wav` | medieval | ambience.bed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/ambience/ambience_stone_loop.wav` | stone | ambience.bed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/music/music_classical_loop.wav` | classical | music.theme | `pipelines/regenerate_audio.py` | project's own work |
| `audio/music/music_futuristic_loop.wav` | futuristic | music.theme | `pipelines/regenerate_audio.py` | project's own work |
| `audio/music/music_industrial_loop.wav` | industrial | music.theme | `pipelines/regenerate_audio.py` | project's own work |
| `audio/music/music_medieval_loop.wav` | medieval | music.theme | `pipelines/regenerate_audio.py` | project's own work |
| `audio/music/music_stone_loop.wav` | stone | music.theme | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/basedeath/base_destroy_classical_01.wav` | classical | base.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/basedeath/base_destroy_classical_02.wav` | classical | base.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/basedeath/base_destroy_futuristic_01.wav` | futuristic | base.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/basedeath/base_destroy_futuristic_02.wav` | futuristic | base.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/basedeath/base_destroy_industrial_01.wav` | industrial | base.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/basedeath/base_destroy_industrial_02.wav` | industrial | base.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/basedeath/base_destroy_medieval_01.wav` | medieval | base.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/basedeath/base_destroy_medieval_02.wav` | medieval | base.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/basedeath/base_destroy_stone_01.wav` | stone | base.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/basedeath/base_destroy_stone_02.wav` | stone | base.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/base_damage_classical_01.wav` | classical | base.damage | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/base_damage_classical_02.wav` | classical | base.damage | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/base_damage_futuristic_01.wav` | futuristic | base.damage | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/base_damage_futuristic_02.wav` | futuristic | base.damage | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/base_damage_industrial_01.wav` | industrial | base.damage | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/base_damage_industrial_02.wav` | industrial | base.damage | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/base_damage_medieval_01.wav` | medieval | base.damage | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/base_damage_medieval_02.wav` | medieval | base.damage | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/base_damage_stone_01.wav` | stone | base.damage | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/base_damage_stone_02.wav` | stone | base.damage | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/structure_destroy_classical_01.wav` | classical | structure.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/structure_destroy_classical_02.wav` | classical | structure.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/structure_destroy_futuristic_01.wav` | futuristic | structure.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/structure_destroy_futuristic_02.wav` | futuristic | structure.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/structure_destroy_industrial_01.wav` | industrial | structure.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/structure_destroy_industrial_02.wav` | industrial | structure.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/structure_destroy_medieval_01.wav` | medieval | structure.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/structure_destroy_medieval_02.wav` | medieval | structure.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/structure_destroy_stone_01.wav` | stone | structure.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/structure_destroy_stone_02.wav` | stone | structure.destroyed | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/turret_fire_classical_01.wav` | classical | turret.fire | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/turret_fire_classical_02.wav` | classical | turret.fire | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/turret_fire_futuristic_01.wav` | futuristic | turret.fire | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/turret_fire_futuristic_02.wav` | futuristic | turret.fire | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/turret_fire_industrial_01.wav` | industrial | turret.fire | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/turret_fire_industrial_02.wav` | industrial | turret.fire | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/turret_fire_medieval_01.wav` | medieval | turret.fire | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/turret_fire_medieval_02.wav` | medieval | turret.fire | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/turret_fire_stone_01.wav` | stone | turret.fire | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/battle/turret_fire_stone_02.wav` | stone | turret.fire | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/build/structure_build_classical_01.wav` | classical | structure.built | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/build/structure_build_classical_02.wav` | classical | structure.built | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/build/structure_build_futuristic_01.wav` | futuristic | structure.built | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/build/structure_build_futuristic_02.wav` | futuristic | structure.built | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/build/structure_build_industrial_01.wav` | industrial | structure.built | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/build/structure_build_industrial_02.wav` | industrial | structure.built | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/build/structure_build_medieval_01.wav` | medieval | structure.built | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/build/structure_build_medieval_02.wav` | medieval | structure.built | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/build/structure_build_stone_01.wav` | stone | structure.built | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/build/structure_build_stone_02.wav` | stone | structure.built | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/death/unit_death_classical_01.wav` | classical | unit.died | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/death/unit_death_classical_02.wav` | classical | unit.died | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/death/unit_death_futuristic_01.wav` | futuristic | unit.died | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/death/unit_death_futuristic_02.wav` | futuristic | unit.died | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/death/unit_death_industrial_01.wav` | industrial | unit.died | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/death/unit_death_industrial_02.wav` | industrial | unit.died | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/death/unit_death_medieval_01.wav` | medieval | unit.died | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/death/unit_death_medieval_02.wav` | medieval | unit.died | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/death/unit_death_stone_01.wav` | stone | unit.died | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/death/unit_death_stone_02.wav` | stone | unit.died | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/economy/resource_collect_coin_classical_01.wav` | classical | economy.collect | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/economy/resource_collect_coin_classical_02.wav` | classical | economy.collect | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/economy/resource_collect_coin_medieval_01.wav` | medieval | economy.collect | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/economy/resource_collect_coin_medieval_02.wav` | medieval | economy.collect | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/economy/resource_collect_credit_futuristic_01.wav` | futuristic | economy.collect | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/economy/resource_collect_credit_futuristic_02.wav` | futuristic | economy.collect | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/economy/resource_collect_pebble_stone_01.wav` | stone | economy.collect | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/economy/resource_collect_pebble_stone_02.wav` | stone | economy.collect | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/economy/resource_collect_scrap_industrial_01.wav` | industrial | economy.collect | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/economy/resource_collect_scrap_industrial_02.wav` | industrial | economy.collect | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/footstep/footstep_classical_01.wav` | classical | unit.footstep | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/footstep/footstep_classical_02.wav` | classical | unit.footstep | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/footstep/footstep_classical_03.wav` | classical | unit.footstep | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/footstep/footstep_futuristic_01.wav` | futuristic | unit.footstep | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/footstep/footstep_futuristic_02.wav` | futuristic | unit.footstep | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/footstep/footstep_futuristic_03.wav` | futuristic | unit.footstep | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/footstep/footstep_industrial_01.wav` | industrial | unit.footstep | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/footstep/footstep_industrial_02.wav` | industrial | unit.footstep | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/footstep/footstep_industrial_03.wav` | industrial | unit.footstep | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/footstep/footstep_medieval_01.wav` | medieval | unit.footstep | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/footstep/footstep_medieval_02.wav` | medieval | unit.footstep | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/footstep/footstep_medieval_03.wav` | medieval | unit.footstep | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/footstep/footstep_stone_01.wav` | stone | unit.footstep | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/footstep/footstep_stone_02.wav` | stone | unit.footstep | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/footstep/footstep_stone_03.wav` | stone | unit.footstep | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/club_impact_classical_01.wav` | classical | combat.blunt_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/club_impact_classical_02.wav` | classical | combat.blunt_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/club_impact_classical_03.wav` | classical | combat.blunt_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/club_impact_futuristic_01.wav` | futuristic | combat.blunt_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/club_impact_futuristic_02.wav` | futuristic | combat.blunt_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/club_impact_futuristic_03.wav` | futuristic | combat.blunt_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/club_impact_industrial_01.wav` | industrial | combat.blunt_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/club_impact_industrial_02.wav` | industrial | combat.blunt_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/club_impact_industrial_03.wav` | industrial | combat.blunt_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/club_impact_medieval_01.wav` | medieval | combat.blunt_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/club_impact_medieval_02.wav` | medieval | combat.blunt_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/club_impact_medieval_03.wav` | medieval | combat.blunt_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/club_impact_stone_01.wav` | stone | combat.blunt_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/club_impact_stone_02.wav` | stone | combat.blunt_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/club_impact_stone_03.wav` | stone | combat.blunt_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/sword_impact_classical_01.wav` | classical | combat.melee_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/sword_impact_classical_02.wav` | classical | combat.melee_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/sword_impact_classical_03.wav` | classical | combat.melee_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/sword_impact_futuristic_01.wav` | futuristic | combat.melee_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/sword_impact_futuristic_02.wav` | futuristic | combat.melee_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/sword_impact_futuristic_03.wav` | futuristic | combat.melee_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/sword_impact_industrial_01.wav` | industrial | combat.melee_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/sword_impact_industrial_02.wav` | industrial | combat.melee_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/sword_impact_industrial_03.wav` | industrial | combat.melee_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/sword_impact_medieval_01.wav` | medieval | combat.melee_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/sword_impact_medieval_02.wav` | medieval | combat.melee_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/sword_impact_medieval_03.wav` | medieval | combat.melee_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/sword_impact_stone_01.wav` | stone | combat.melee_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/sword_impact_stone_02.wav` | stone | combat.melee_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/impact/sword_impact_stone_03.wav` | stone | combat.melee_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/progression/era_advance_classical_01.wav` | classical | progression.era_advanced | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/progression/era_advance_futuristic_01.wav` | futuristic | progression.era_advanced | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/progression/era_advance_industrial_01.wav` | industrial | progression.era_advanced | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/progression/era_advance_medieval_01.wav` | medieval | progression.era_advanced | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/progression/era_special_futuristic_01.wav` | futuristic | special.era_special | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/progression/era_special_medieval_01.wav` | medieval | special.era_special | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/progression/era_special_stone_01.wav` | stone | special.era_special | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/arrow_impact_classical_01.wav` | classical | combat.projectile_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/arrow_impact_classical_02.wav` | classical | combat.projectile_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/arrow_impact_classical_03.wav` | classical | combat.projectile_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/arrow_impact_industrial_01.wav` | industrial | combat.projectile_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/arrow_impact_industrial_02.wav` | industrial | combat.projectile_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/arrow_impact_industrial_03.wav` | industrial | combat.projectile_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/arrow_impact_medieval_01.wav` | medieval | combat.projectile_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/arrow_impact_medieval_02.wav` | medieval | combat.projectile_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/arrow_impact_medieval_03.wav` | medieval | combat.projectile_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/arrow_impact_stone_01.wav` | stone | combat.projectile_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/arrow_impact_stone_02.wav` | stone | combat.projectile_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/arrow_impact_stone_03.wav` | stone | combat.projectile_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/bow_release_medieval_01.wav` | medieval | combat.projectile_loose | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/bow_release_medieval_02.wav` | medieval | combat.projectile_loose | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/crossbow_release_medieval_01.wav` | medieval | combat.projectile_loose | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/crossbow_release_medieval_02.wav` | medieval | combat.projectile_loose | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/energy_bolt_release_futuristic_01.wav` | futuristic | combat.projectile_loose | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/energy_bolt_release_futuristic_02.wav` | futuristic | combat.projectile_loose | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/energy_impact_futuristic_01.wav` | futuristic | combat.projectile_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/energy_impact_futuristic_02.wav` | futuristic | combat.projectile_hit | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/grenade_release_industrial_01.wav` | industrial | combat.projectile_loose | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/grenade_release_industrial_02.wav` | industrial | combat.projectile_loose | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/sling_release_classical_01.wav` | classical | combat.projectile_loose | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/sling_release_classical_02.wav` | classical | combat.projectile_loose | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/sling_release_stone_01.wav` | stone | combat.projectile_loose | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/projectile/sling_release_stone_02.wav` | stone | combat.projectile_loose | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/recruit/recruit_classical_01.wav` | classical | unit.trained | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/recruit/recruit_classical_02.wav` | classical | unit.trained | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/recruit/recruit_futuristic_01.wav` | futuristic | unit.trained | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/recruit/recruit_futuristic_02.wav` | futuristic | unit.trained | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/recruit/recruit_industrial_01.wav` | industrial | unit.trained | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/recruit/recruit_industrial_02.wav` | industrial | unit.trained | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/recruit/recruit_medieval_01.wav` | medieval | unit.trained | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/recruit/recruit_medieval_02.wav` | medieval | unit.trained | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/recruit/recruit_stone_01.wav` | stone | unit.trained | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/recruit/recruit_stone_02.wav` | stone | unit.trained | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/result/defeat_01.wav` | any | result.defeat | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/result/defeat_02.wav` | any | result.defeat | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/result/victory_01.wav` | any | result.victory | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/result/victory_02.wav` | any | result.victory | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/ui/menu_back_01.wav` | any | ui.back | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/ui/menu_click_01.wav` | any | ui.click | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/ui/menu_click_02.wav` | any | ui.click | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/ui/menu_confirm_01.wav` | any | ui.confirm | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/ui/menu_denied_01.wav` | any | ui.denied | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/ui/menu_hover_01.wav` | any | ui.hover | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/ui/menu_hover_02.wav` | any | ui.hover | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/weapon/charge_01.wav` | futuristic | combat.energy_weapon | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/weapon/heavy_gun_shot_01.wav` | industrial | combat.gunshot | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/weapon/heavy_gun_shot_02.wav` | industrial | combat.gunshot | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/weapon/laser_01.wav` | futuristic | combat.energy_weapon | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/weapon/laser_02.wav` | futuristic | combat.energy_weapon | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/weapon/plasma_01.wav` | futuristic | combat.energy_weapon | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/weapon/plasma_02.wav` | futuristic | combat.energy_weapon | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/weapon/pulse_carbine_01.wav` | futuristic | combat.gunshot | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/weapon/pulse_carbine_02.wav` | futuristic | combat.gunshot | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/weapon/rifle_shot_01.wav` | industrial | combat.gunshot | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/weapon/rifle_shot_02.wav` | industrial | combat.gunshot | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/weapon/rifle_shot_03.wav` | industrial | combat.gunshot | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/weapon/shield_01.wav` | futuristic | combat.energy_weapon | `pipelines/regenerate_audio.py` | project's own work |
| `audio/sfx/weapon/shield_02.wav` | futuristic | combat.energy_weapon | `pipelines/regenerate_audio.py` | project's own work |

Measured levels, hashes and the owner-review status are recorded in
`assets/audio_review/report.json` and `assets/phase07/audio/SOUND_MANIFEST.json`.

<!-- END phase07-audio-licences -->
