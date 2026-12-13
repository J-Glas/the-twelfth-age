# LICENSES — The Twelfth Age

Every dependency and model weight is free for commercial use. Verified against
upstream license files / HuggingFace metadata on 2026-12-08.

## First Fire — original score for issue #132

Project's own work, all rights reserved for The Twelfth Age, including commercial distribution
with the game. The score and instruments were composed and programmed for this project
in [first_fire.py](../pipelines/first_fire.py). Run `python3 pipelines/first_fire.py` to
render the listening masters. All voices use mathematical oscillators and seeded noise.
No recordings, samples, external melodies, soundfonts or third-party music were used.
Age of War informed the rhythmic mood and Blade Runner the spacious synth texture.

### Listening guide for owner review

The opening phrase leaps up a fifth, reaches a minor seventh and falls back in two steps.
Listen for that contour through each change of register and across the loop boundary.

| Master | Arrangement |
| --- | --- |
| [menu.wav](../game/score/menu.wav) | Slow plucked call over sustained open fifths, without drums |
| [dawn.wav](../game/score/dawn.wav) | Mythic Dawn brings in breathy reed, pitched skin drums and a shifting shaker accent |
| [empire.wav](../game/score/empire.wav) | Arcane Empire drops the call an octave, quickens the beat and adds low horn pulses and a second deep drum |
| [orbit.wav](../game/score/orbit.wav) | Orbital accelerates again with a heavier bass, detuned pads, alternating stereo arpeggios, longer reflections and a flat second above the tonic |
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
| **Third-party artwork and audio** | none | no third-party art, music, sound or UI is used. Any future addition must be cleared in writing before it ships. The Phase 07 audio pack was produced outside this repository but **for** this project and declares no third-party copyright; it is project property, recorded file by file under "Audio (Phase 07)" below |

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

## Audio (Phase 07)

<!-- BEGIN phase07-audio-licences: generated, do not edit by hand -->

### The Phase 07 pack: `the-twelfth-age-original-audio` 1.0.0

A second body of audio arrived after the Phase 05 cues: 190 takes, 25 events, five eras,
516 s. Its own `SOUND_MANIFEST.json` ships beside it in `assets/phase07/audio/` and is
the authority for every number below; `pipelines/phase07_audio_prepare.py` reads it,
verifies each file against its recorded SHA-256, channel count and duration, and derives
`game/data/audio_cues.json` from it.

What it is: original work produced for this project by a CPU-only, standard-library
synthesis pipeline in the studio's own checkout. No recording, no sample library, no
model weights, no network. What it is not: output of *this* repository's pipelines. The
generator did not travel with the pack, so the pack is committed as received and cannot
be regenerated here. That is the honest limit of this record, and it is why each file is
pinned by hash below rather than described.

Terms: the pack's own `LICENSES.md` declares it original work, project property, all
rights reserved by the project owner, with no third-party copyright embedded
(`assets/phase07/audio/LICENSES.md`). Nothing here is third-party audio.

| File | Era | Event | SHA-256 | Terms |
|---|---|---|---|---|
| `audio/ambience/ambience_classical_loop.wav` | classical | ambience.bed | `a7f5e765c3441b7e` | project's own work |
| `audio/ambience/ambience_futuristic_loop.wav` | futuristic | ambience.bed | `1305947c4dc2aa70` | project's own work |
| `audio/ambience/ambience_industrial_loop.wav` | industrial | ambience.bed | `5524e5674feb8a24` | project's own work |
| `audio/ambience/ambience_medieval_loop.wav` | medieval | ambience.bed | `0f222167ed1dbd09` | project's own work |
| `audio/ambience/ambience_stone_loop.wav` | stone | ambience.bed | `0a71909605dcffc8` | project's own work |
| `audio/music/music_classical_loop.wav` | classical | music.theme | `3486705a8eb62c76` | project's own work |
| `audio/music/music_futuristic_loop.wav` | futuristic | music.theme | `64eb2481ad439d2b` | project's own work |
| `audio/music/music_industrial_loop.wav` | industrial | music.theme | `f5c38f68ad23c4f0` | project's own work |
| `audio/music/music_medieval_loop.wav` | medieval | music.theme | `b8fb1149a063e0e0` | project's own work |
| `audio/music/music_stone_loop.wav` | stone | music.theme | `0d31778cf080ec49` | project's own work |
| `audio/sfx/basedeath/base_destroy_classical_01.wav` | classical | base.destroyed | `aef25fc706f04239` | project's own work |
| `audio/sfx/basedeath/base_destroy_classical_02.wav` | classical | base.destroyed | `6cf75f02f48f92e6` | project's own work |
| `audio/sfx/basedeath/base_destroy_futuristic_01.wav` | futuristic | base.destroyed | `fee7c6d4d0de7269` | project's own work |
| `audio/sfx/basedeath/base_destroy_futuristic_02.wav` | futuristic | base.destroyed | `88ae03d41f7e313d` | project's own work |
| `audio/sfx/basedeath/base_destroy_industrial_01.wav` | industrial | base.destroyed | `76f52fa6b2b08da6` | project's own work |
| `audio/sfx/basedeath/base_destroy_industrial_02.wav` | industrial | base.destroyed | `8e45498993517789` | project's own work |
| `audio/sfx/basedeath/base_destroy_medieval_01.wav` | medieval | base.destroyed | `545342b95153488c` | project's own work |
| `audio/sfx/basedeath/base_destroy_medieval_02.wav` | medieval | base.destroyed | `d8088a69eac9ea34` | project's own work |
| `audio/sfx/basedeath/base_destroy_stone_01.wav` | stone | base.destroyed | `64e182204f5fa711` | project's own work |
| `audio/sfx/basedeath/base_destroy_stone_02.wav` | stone | base.destroyed | `bfa24c9af205af72` | project's own work |
| `audio/sfx/battle/base_damage_classical_01.wav` | classical | base.damage | `a6a3bb10921afaa7` | project's own work |
| `audio/sfx/battle/base_damage_classical_02.wav` | classical | base.damage | `2185b11395a41b79` | project's own work |
| `audio/sfx/battle/base_damage_futuristic_01.wav` | futuristic | base.damage | `e7258c2bc8d3d3b7` | project's own work |
| `audio/sfx/battle/base_damage_futuristic_02.wav` | futuristic | base.damage | `409e777726f360ac` | project's own work |
| `audio/sfx/battle/base_damage_industrial_01.wav` | industrial | base.damage | `7663fa2daaf5f921` | project's own work |
| `audio/sfx/battle/base_damage_industrial_02.wav` | industrial | base.damage | `50d5cb7a03bbd4bc` | project's own work |
| `audio/sfx/battle/base_damage_medieval_01.wav` | medieval | base.damage | `baf104f4742f45d7` | project's own work |
| `audio/sfx/battle/base_damage_medieval_02.wav` | medieval | base.damage | `0840ead68ac42bcb` | project's own work |
| `audio/sfx/battle/base_damage_stone_01.wav` | stone | base.damage | `d9e2bb50b557c293` | project's own work |
| `audio/sfx/battle/base_damage_stone_02.wav` | stone | base.damage | `b06a60faceebe766` | project's own work |
| `audio/sfx/battle/structure_destroy_classical_01.wav` | classical | structure.destroyed | `e6d9e514428ff282` | project's own work |
| `audio/sfx/battle/structure_destroy_classical_02.wav` | classical | structure.destroyed | `68ec42a930eb12c3` | project's own work |
| `audio/sfx/battle/structure_destroy_futuristic_01.wav` | futuristic | structure.destroyed | `94cc0f5145a61339` | project's own work |
| `audio/sfx/battle/structure_destroy_futuristic_02.wav` | futuristic | structure.destroyed | `d2d26a91f113b6cf` | project's own work |
| `audio/sfx/battle/structure_destroy_industrial_01.wav` | industrial | structure.destroyed | `763907224774695f` | project's own work |
| `audio/sfx/battle/structure_destroy_industrial_02.wav` | industrial | structure.destroyed | `cd09f5a41610a431` | project's own work |
| `audio/sfx/battle/structure_destroy_medieval_01.wav` | medieval | structure.destroyed | `3c8676ecfa82051c` | project's own work |
| `audio/sfx/battle/structure_destroy_medieval_02.wav` | medieval | structure.destroyed | `e519d46b793859e7` | project's own work |
| `audio/sfx/battle/structure_destroy_stone_01.wav` | stone | structure.destroyed | `eac4d619b69e4acb` | project's own work |
| `audio/sfx/battle/structure_destroy_stone_02.wav` | stone | structure.destroyed | `080973e63b9b1e83` | project's own work |
| `audio/sfx/battle/turret_fire_classical_01.wav` | classical | turret.fire | `303fb096f1f9d3c8` | project's own work |
| `audio/sfx/battle/turret_fire_classical_02.wav` | classical | turret.fire | `afb178da23a927a5` | project's own work |
| `audio/sfx/battle/turret_fire_futuristic_01.wav` | futuristic | turret.fire | `29036ba53cba2ae3` | project's own work |
| `audio/sfx/battle/turret_fire_futuristic_02.wav` | futuristic | turret.fire | `94730226fe84f4c7` | project's own work |
| `audio/sfx/battle/turret_fire_industrial_01.wav` | industrial | turret.fire | `3a58bc45e0069f31` | project's own work |
| `audio/sfx/battle/turret_fire_industrial_02.wav` | industrial | turret.fire | `e03927741742fbd0` | project's own work |
| `audio/sfx/battle/turret_fire_medieval_01.wav` | medieval | turret.fire | `53b18af73837ea07` | project's own work |
| `audio/sfx/battle/turret_fire_medieval_02.wav` | medieval | turret.fire | `a6bfcc0671046882` | project's own work |
| `audio/sfx/battle/turret_fire_stone_01.wav` | stone | turret.fire | `a153e255b99d6750` | project's own work |
| `audio/sfx/battle/turret_fire_stone_02.wav` | stone | turret.fire | `2d124cb7a2e24742` | project's own work |
| `audio/sfx/build/structure_build_classical_01.wav` | classical | structure.built | `adde019b24fc5406` | project's own work |
| `audio/sfx/build/structure_build_classical_02.wav` | classical | structure.built | `a2d61b93333834cc` | project's own work |
| `audio/sfx/build/structure_build_futuristic_01.wav` | futuristic | structure.built | `6512b29854346c92` | project's own work |
| `audio/sfx/build/structure_build_futuristic_02.wav` | futuristic | structure.built | `6165a5839b97f926` | project's own work |
| `audio/sfx/build/structure_build_industrial_01.wav` | industrial | structure.built | `2c09c6a0695a2441` | project's own work |
| `audio/sfx/build/structure_build_industrial_02.wav` | industrial | structure.built | `f540e9f75da837d3` | project's own work |
| `audio/sfx/build/structure_build_medieval_01.wav` | medieval | structure.built | `6a482aa60993ede4` | project's own work |
| `audio/sfx/build/structure_build_medieval_02.wav` | medieval | structure.built | `f33b00029f61ea9c` | project's own work |
| `audio/sfx/build/structure_build_stone_01.wav` | stone | structure.built | `6bec85e5337da34e` | project's own work |
| `audio/sfx/build/structure_build_stone_02.wav` | stone | structure.built | `25734136d8ae47a9` | project's own work |
| `audio/sfx/death/unit_death_classical_01.wav` | classical | unit.died | `17d8108bf13da494` | project's own work |
| `audio/sfx/death/unit_death_classical_02.wav` | classical | unit.died | `2d18d7daefd6e12f` | project's own work |
| `audio/sfx/death/unit_death_futuristic_01.wav` | futuristic | unit.died | `618319b0abb977b8` | project's own work |
| `audio/sfx/death/unit_death_futuristic_02.wav` | futuristic | unit.died | `86837a828dd206f1` | project's own work |
| `audio/sfx/death/unit_death_industrial_01.wav` | industrial | unit.died | `551612c1ef170f64` | project's own work |
| `audio/sfx/death/unit_death_industrial_02.wav` | industrial | unit.died | `32a1b070e1628013` | project's own work |
| `audio/sfx/death/unit_death_medieval_01.wav` | medieval | unit.died | `1bfd73a6757deaed` | project's own work |
| `audio/sfx/death/unit_death_medieval_02.wav` | medieval | unit.died | `66b4482db8797401` | project's own work |
| `audio/sfx/death/unit_death_stone_01.wav` | stone | unit.died | `2158b8785003cde0` | project's own work |
| `audio/sfx/death/unit_death_stone_02.wav` | stone | unit.died | `1791cd956ea8075c` | project's own work |
| `audio/sfx/economy/resource_collect_coin_classical_01.wav` | classical | economy.collect | `3af5e808fa0fbf19` | project's own work |
| `audio/sfx/economy/resource_collect_coin_classical_02.wav` | classical | economy.collect | `99946443de571ea9` | project's own work |
| `audio/sfx/economy/resource_collect_coin_medieval_01.wav` | medieval | economy.collect | `03ce3e8b23998548` | project's own work |
| `audio/sfx/economy/resource_collect_coin_medieval_02.wav` | medieval | economy.collect | `a90aa3e2946df831` | project's own work |
| `audio/sfx/economy/resource_collect_credit_futuristic_01.wav` | futuristic | economy.collect | `b89ee1a48c9e9e82` | project's own work |
| `audio/sfx/economy/resource_collect_credit_futuristic_02.wav` | futuristic | economy.collect | `513526862b25c675` | project's own work |
| `audio/sfx/economy/resource_collect_pebble_stone_01.wav` | stone | economy.collect | `c83fe841a6d0fca5` | project's own work |
| `audio/sfx/economy/resource_collect_pebble_stone_02.wav` | stone | economy.collect | `db5583e7604c3aa1` | project's own work |
| `audio/sfx/economy/resource_collect_scrap_industrial_01.wav` | industrial | economy.collect | `9bf70bd797546d19` | project's own work |
| `audio/sfx/economy/resource_collect_scrap_industrial_02.wav` | industrial | economy.collect | `e50e64967af1ba01` | project's own work |
| `audio/sfx/footstep/footstep_classical_01.wav` | classical | unit.footstep | `417e81159976954e` | project's own work |
| `audio/sfx/footstep/footstep_classical_02.wav` | classical | unit.footstep | `1acfca24ee7bd036` | project's own work |
| `audio/sfx/footstep/footstep_classical_03.wav` | classical | unit.footstep | `a59f41e2c3a46521` | project's own work |
| `audio/sfx/footstep/footstep_futuristic_01.wav` | futuristic | unit.footstep | `cbf74d7cfdce2f9a` | project's own work |
| `audio/sfx/footstep/footstep_futuristic_02.wav` | futuristic | unit.footstep | `afc461369912c138` | project's own work |
| `audio/sfx/footstep/footstep_futuristic_03.wav` | futuristic | unit.footstep | `96f88e1a59c58338` | project's own work |
| `audio/sfx/footstep/footstep_industrial_01.wav` | industrial | unit.footstep | `3dc5a9245a7365aa` | project's own work |
| `audio/sfx/footstep/footstep_industrial_02.wav` | industrial | unit.footstep | `0150b350084c0667` | project's own work |
| `audio/sfx/footstep/footstep_industrial_03.wav` | industrial | unit.footstep | `7b3c63f780b5e0dc` | project's own work |
| `audio/sfx/footstep/footstep_medieval_01.wav` | medieval | unit.footstep | `ef2b614bc2a06cc0` | project's own work |
| `audio/sfx/footstep/footstep_medieval_02.wav` | medieval | unit.footstep | `cb3f139ba5cc1b56` | project's own work |
| `audio/sfx/footstep/footstep_medieval_03.wav` | medieval | unit.footstep | `bec5ea840ddd7a6c` | project's own work |
| `audio/sfx/footstep/footstep_stone_01.wav` | stone | unit.footstep | `5492d861f540e3c2` | project's own work |
| `audio/sfx/footstep/footstep_stone_02.wav` | stone | unit.footstep | `2347bb4d72ff9ad5` | project's own work |
| `audio/sfx/footstep/footstep_stone_03.wav` | stone | unit.footstep | `deb73d00af538555` | project's own work |
| `audio/sfx/impact/club_impact_classical_01.wav` | classical | combat.blunt_hit | `730835f188283b5b` | project's own work |
| `audio/sfx/impact/club_impact_classical_02.wav` | classical | combat.blunt_hit | `16987b3de5b09165` | project's own work |
| `audio/sfx/impact/club_impact_classical_03.wav` | classical | combat.blunt_hit | `30f6afead9363061` | project's own work |
| `audio/sfx/impact/club_impact_futuristic_01.wav` | futuristic | combat.blunt_hit | `73b8bae9a88b739e` | project's own work |
| `audio/sfx/impact/club_impact_futuristic_02.wav` | futuristic | combat.blunt_hit | `2bcff80a3268f60f` | project's own work |
| `audio/sfx/impact/club_impact_futuristic_03.wav` | futuristic | combat.blunt_hit | `914ab71a64f8a51d` | project's own work |
| `audio/sfx/impact/club_impact_industrial_01.wav` | industrial | combat.blunt_hit | `f05ee76b78fa9176` | project's own work |
| `audio/sfx/impact/club_impact_industrial_02.wav` | industrial | combat.blunt_hit | `1c60b302f3734749` | project's own work |
| `audio/sfx/impact/club_impact_industrial_03.wav` | industrial | combat.blunt_hit | `77d35a2be797d447` | project's own work |
| `audio/sfx/impact/club_impact_medieval_01.wav` | medieval | combat.blunt_hit | `e7191a5150c9e2c3` | project's own work |
| `audio/sfx/impact/club_impact_medieval_02.wav` | medieval | combat.blunt_hit | `c468bb01676163aa` | project's own work |
| `audio/sfx/impact/club_impact_medieval_03.wav` | medieval | combat.blunt_hit | `2beaaaaddaada6f2` | project's own work |
| `audio/sfx/impact/club_impact_stone_01.wav` | stone | combat.blunt_hit | `1178308081144f7b` | project's own work |
| `audio/sfx/impact/club_impact_stone_02.wav` | stone | combat.blunt_hit | `b75d9760bc0a8d2f` | project's own work |
| `audio/sfx/impact/club_impact_stone_03.wav` | stone | combat.blunt_hit | `bad97feca42052b9` | project's own work |
| `audio/sfx/impact/sword_impact_classical_01.wav` | classical | combat.melee_hit | `8607d25bb531f47e` | project's own work |
| `audio/sfx/impact/sword_impact_classical_02.wav` | classical | combat.melee_hit | `5bb3fd0f3dfc0384` | project's own work |
| `audio/sfx/impact/sword_impact_classical_03.wav` | classical | combat.melee_hit | `f24f98511d839a31` | project's own work |
| `audio/sfx/impact/sword_impact_futuristic_01.wav` | futuristic | combat.melee_hit | `d63382a9ca36c5c2` | project's own work |
| `audio/sfx/impact/sword_impact_futuristic_02.wav` | futuristic | combat.melee_hit | `f6dd0424cf8b626f` | project's own work |
| `audio/sfx/impact/sword_impact_futuristic_03.wav` | futuristic | combat.melee_hit | `01642cea0cbb9b83` | project's own work |
| `audio/sfx/impact/sword_impact_industrial_01.wav` | industrial | combat.melee_hit | `a96b76d3c50a5f14` | project's own work |
| `audio/sfx/impact/sword_impact_industrial_02.wav` | industrial | combat.melee_hit | `51bbb10971e27dd6` | project's own work |
| `audio/sfx/impact/sword_impact_industrial_03.wav` | industrial | combat.melee_hit | `e46e36c3ddb67696` | project's own work |
| `audio/sfx/impact/sword_impact_medieval_01.wav` | medieval | combat.melee_hit | `741a9939cf092e73` | project's own work |
| `audio/sfx/impact/sword_impact_medieval_02.wav` | medieval | combat.melee_hit | `676ed75e08d9558f` | project's own work |
| `audio/sfx/impact/sword_impact_medieval_03.wav` | medieval | combat.melee_hit | `f04e60ba65c7027d` | project's own work |
| `audio/sfx/impact/sword_impact_stone_01.wav` | stone | combat.melee_hit | `8096cce5cdc90669` | project's own work |
| `audio/sfx/impact/sword_impact_stone_02.wav` | stone | combat.melee_hit | `755b947ad9ad5d94` | project's own work |
| `audio/sfx/impact/sword_impact_stone_03.wav` | stone | combat.melee_hit | `2f8ee312537a7f53` | project's own work |
| `audio/sfx/progression/era_advance_classical_01.wav` | classical | progression.era_advanced | `9094ad1124a92c91` | project's own work |
| `audio/sfx/progression/era_advance_futuristic_01.wav` | futuristic | progression.era_advanced | `e08e5be00d6d75a4` | project's own work |
| `audio/sfx/progression/era_advance_industrial_01.wav` | industrial | progression.era_advanced | `dc5868fd70c6019a` | project's own work |
| `audio/sfx/progression/era_advance_medieval_01.wav` | medieval | progression.era_advanced | `cc0c2b582c8ba887` | project's own work |
| `audio/sfx/projectile/arrow_impact_classical_01.wav` | classical | combat.projectile_hit | `c68c25ef5add76f3` | project's own work |
| `audio/sfx/projectile/arrow_impact_classical_02.wav` | classical | combat.projectile_hit | `6b7efc05113669de` | project's own work |
| `audio/sfx/projectile/arrow_impact_classical_03.wav` | classical | combat.projectile_hit | `72c6431328dfc03c` | project's own work |
| `audio/sfx/projectile/arrow_impact_industrial_01.wav` | industrial | combat.projectile_hit | `d847e88579f9977e` | project's own work |
| `audio/sfx/projectile/arrow_impact_industrial_02.wav` | industrial | combat.projectile_hit | `fe4199f3d79335a5` | project's own work |
| `audio/sfx/projectile/arrow_impact_industrial_03.wav` | industrial | combat.projectile_hit | `9c5becefb388cb7e` | project's own work |
| `audio/sfx/projectile/arrow_impact_medieval_01.wav` | medieval | combat.projectile_hit | `82b525d9cf1246be` | project's own work |
| `audio/sfx/projectile/arrow_impact_medieval_02.wav` | medieval | combat.projectile_hit | `7e86c7c1d2ca99b8` | project's own work |
| `audio/sfx/projectile/arrow_impact_medieval_03.wav` | medieval | combat.projectile_hit | `4325abd831461681` | project's own work |
| `audio/sfx/projectile/arrow_impact_stone_01.wav` | stone | combat.projectile_hit | `a896751dfe8fa3db` | project's own work |
| `audio/sfx/projectile/arrow_impact_stone_02.wav` | stone | combat.projectile_hit | `9be48d4f6eaf1406` | project's own work |
| `audio/sfx/projectile/arrow_impact_stone_03.wav` | stone | combat.projectile_hit | `8d65ea6e6f873cf4` | project's own work |
| `audio/sfx/projectile/bow_release_medieval_01.wav` | medieval | combat.projectile_loose | `541617eec6343735` | project's own work |
| `audio/sfx/projectile/bow_release_medieval_02.wav` | medieval | combat.projectile_loose | `b32de04094029fef` | project's own work |
| `audio/sfx/projectile/crossbow_release_medieval_01.wav` | medieval | combat.projectile_loose | `1a617d272881f430` | project's own work |
| `audio/sfx/projectile/crossbow_release_medieval_02.wav` | medieval | combat.projectile_loose | `5db23b70d425db34` | project's own work |
| `audio/sfx/projectile/energy_bolt_release_futuristic_01.wav` | futuristic | combat.projectile_loose | `6f19d6391798e7b6` | project's own work |
| `audio/sfx/projectile/energy_bolt_release_futuristic_02.wav` | futuristic | combat.projectile_loose | `ee2d70ed77319dd6` | project's own work |
| `audio/sfx/projectile/energy_impact_futuristic_01.wav` | futuristic | combat.projectile_hit | `d573952a96ec3f83` | project's own work |
| `audio/sfx/projectile/energy_impact_futuristic_02.wav` | futuristic | combat.projectile_hit | `fbd40c01f9e3cd0d` | project's own work |
| `audio/sfx/projectile/grenade_release_industrial_01.wav` | industrial | combat.projectile_loose | `e5ce419b22d5d279` | project's own work |
| `audio/sfx/projectile/grenade_release_industrial_02.wav` | industrial | combat.projectile_loose | `240b6d7ca7c2214d` | project's own work |
| `audio/sfx/projectile/sling_release_classical_01.wav` | classical | combat.projectile_loose | `ce7c8e87fec099f8` | project's own work |
| `audio/sfx/projectile/sling_release_classical_02.wav` | classical | combat.projectile_loose | `324a71bf274865f0` | project's own work |
| `audio/sfx/projectile/sling_release_stone_01.wav` | stone | combat.projectile_loose | `c7ec963c1f4d3664` | project's own work |
| `audio/sfx/projectile/sling_release_stone_02.wav` | stone | combat.projectile_loose | `f82a726185abdd82` | project's own work |
| `audio/sfx/recruit/recruit_classical_01.wav` | classical | unit.trained | `bef67b1bb9b6ab96` | project's own work |
| `audio/sfx/recruit/recruit_classical_02.wav` | classical | unit.trained | `3ac1c74d2754ab78` | project's own work |
| `audio/sfx/recruit/recruit_futuristic_01.wav` | futuristic | unit.trained | `74068758552bd86e` | project's own work |
| `audio/sfx/recruit/recruit_futuristic_02.wav` | futuristic | unit.trained | `70821f234821b7a2` | project's own work |
| `audio/sfx/recruit/recruit_industrial_01.wav` | industrial | unit.trained | `5d6d7f6d7ef28fa9` | project's own work |
| `audio/sfx/recruit/recruit_industrial_02.wav` | industrial | unit.trained | `56b6758a8504b005` | project's own work |
| `audio/sfx/recruit/recruit_medieval_01.wav` | medieval | unit.trained | `8f998de23226caba` | project's own work |
| `audio/sfx/recruit/recruit_medieval_02.wav` | medieval | unit.trained | `9c524e8d6a353629` | project's own work |
| `audio/sfx/recruit/recruit_stone_01.wav` | stone | unit.trained | `d10b41d52d77d2f8` | project's own work |
| `audio/sfx/recruit/recruit_stone_02.wav` | stone | unit.trained | `10f1bfeccfc6cdb6` | project's own work |
| `audio/sfx/result/defeat_01.wav` | any | result.defeat | `ff681b4119b5a0ac` | project's own work |
| `audio/sfx/result/defeat_02.wav` | any | result.defeat | `418ff6386f7d6f16` | project's own work |
| `audio/sfx/result/victory_01.wav` | any | result.victory | `719f0fde0f119da0` | project's own work |
| `audio/sfx/result/victory_02.wav` | any | result.victory | `620637bdfce1450d` | project's own work |
| `audio/sfx/ui/menu_back_01.wav` | any | ui.back | `c0e810fc668e4af4` | project's own work |
| `audio/sfx/ui/menu_click_01.wav` | any | ui.click | `ffd933d68ba99802` | project's own work |
| `audio/sfx/ui/menu_click_02.wav` | any | ui.click | `d0eb1cee3c931cea` | project's own work |
| `audio/sfx/ui/menu_confirm_01.wav` | any | ui.confirm | `acf5f348666f2676` | project's own work |
| `audio/sfx/ui/menu_denied_01.wav` | any | ui.denied | `45497176d8f36de0` | project's own work |
| `audio/sfx/ui/menu_hover_01.wav` | any | ui.hover | `55ff3795c180ae4d` | project's own work |
| `audio/sfx/ui/menu_hover_02.wav` | any | ui.hover | `6f12b0fe44ad9d17` | project's own work |
| `audio/sfx/weapon/charge_01.wav` | futuristic | combat.energy_weapon | `94991b760ad2ce46` | project's own work |
| `audio/sfx/weapon/heavy_gun_shot_01.wav` | industrial | combat.gunshot | `c18499a5588c9d88` | project's own work |
| `audio/sfx/weapon/heavy_gun_shot_02.wav` | industrial | combat.gunshot | `064f308ee3da97c1` | project's own work |
| `audio/sfx/weapon/laser_01.wav` | futuristic | combat.energy_weapon | `8a36134467ea863a` | project's own work |
| `audio/sfx/weapon/laser_02.wav` | futuristic | combat.energy_weapon | `80fcc09b1e876ea0` | project's own work |
| `audio/sfx/weapon/plasma_01.wav` | futuristic | combat.energy_weapon | `e50c3b3b38990a0e` | project's own work |
| `audio/sfx/weapon/plasma_02.wav` | futuristic | combat.energy_weapon | `aa13ac60ccc71197` | project's own work |
| `audio/sfx/weapon/pulse_carbine_01.wav` | futuristic | combat.gunshot | `172ec030bcc43f76` | project's own work |
| `audio/sfx/weapon/pulse_carbine_02.wav` | futuristic | combat.gunshot | `ede0393d93b8265f` | project's own work |
| `audio/sfx/weapon/rifle_shot_01.wav` | industrial | combat.gunshot | `8d8d6ce301f3d60c` | project's own work |
| `audio/sfx/weapon/rifle_shot_02.wav` | industrial | combat.gunshot | `6ad0ec1ae5477877` | project's own work |
| `audio/sfx/weapon/rifle_shot_03.wav` | industrial | combat.gunshot | `7a59eb3e636cee7c` | project's own work |
| `audio/sfx/weapon/shield_01.wav` | futuristic | combat.energy_weapon | `0f67722729454510` | project's own work |
| `audio/sfx/weapon/shield_02.wav` | futuristic | combat.energy_weapon | `89f62b14212e5556` | project's own work |

190 files, 56.04 MB, content hash `074908c6dd6e442c` as delivered.

<!-- END phase07-audio-licences -->
