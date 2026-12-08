# ASSET_PIPELINE - Age Evolution

Fully local, offline, reproducible. Everything runs inside the project directory.
Phase 02 replaced the single style string with per-direction style presets and
added normalisation, team variants, a skeletal rig path and quality gates.

## Components (all pinned - see docs/DEPENDENCIES.md)

```
tools/godot/                 Godot 4.7.2-stable (portable)
tools/comfyui/               ComfyUI v0.47.5, venv on project CPython 3.12.16, torch 2.9.1+cu128
tools/sprite-forge/          Sprite Forge @ 3a398aa (MIT) - CLI + MCP server
tools/venv/                  project Python venv (Pillow, numpy, scipy, requests)
spriteforge_styles/ae_*.json project-local style presets (win over Sprite Forge's own)
```

## Stage map

```
pipelines/phase02_*.json     job lists: prompt, style preset, seed, parameters
scripts/phase02_generate.py  runs one Sprite Forge job at a time, samples VRAM,
                             writes reports/_phase02_<stage>.json
        |
        v  assets/generated/phase02/...   (raw, git-ignored)
pipelines/phase02_anim.py    normalise frames -> assets/phase02/ai_anim (committed)
                             + team variants + sheet/atlas/GIF + size strips
pipelines/phase02_rig.py     body parts -> rig textures (assets/phase02/rig)
        |
game/data/rigs/*.json        rig definition + reusable animation presets
game/scenes/phase02_preview  Godot viewer, capture modes for rig frames
        |
pipelines/phase02_report.py  builds reports/art_direction_comparison.png,
                             reports/animation_comparison.gif, exported rig frames
tests/phase02_gates.py       Task D gates -> reports/phase02_gates.json
```

One command rebuilds everything (~6 min GPU, sequential, local only):

```
bash scripts/run_phase02.sh
```

## 1. Art direction candidates

```
tools/venv/Scripts/python.exe scripts/phase02_generate.py pipelines/phase02_style_candidates_r2.json
```

Each job = same character description, same view wording, different
`--style-preset` (`ae_heavy_ink`, `ae_chibi_soft`, `ae_papercut`). The driver
adds `--seed`, `--out`, `--project .` and every `--set` parameter, so the JSON is
the complete record of a run. The full manifest (model, prompt, seed, timings,
VRAM) lands in `reports/_phase02_<stage>.json`.

### Getting a true side view

Text-to-image will happily answer "side view" with a three-quarter pose. The
reliable route is the `turnaround` profile, which is an edit of the saved
reference:

```
scripts/phase02_generate.py pipelines/phase02_turnaround.json        # directions=4, mirror=true
```

Only `front` and `right` are generated (left/back are mirrored) - two edits per
candidate instead of eight. The chosen `right.png` is copied to
`assets/generated/characters/<id>.png` together with a `<id>_right.png` cache, so
the animation stage skips its own turn edit.

## 2. Approach 1 - AI frame animation

```
scripts/phase02_generate.py pipelines/phase02_walk8.json       # 8 poses, 2 candidates per frame
scripts/phase02_generate.py pipelines/phase02_idle_attack.json  # idle 4, attack 5
pipelines/phase02_anim.py <frame_dir> --name walk8 --target-height 192 --fps 10
```

Rules that made the difference:

- every pose instruction restates the club, the outfit, the facing and the style;
- poses are key poses of a real walk cycle (contact / down / pass / up, then the
  mirrored half), not "walking" repeated eight times;
- the pixel-art LoRA is never active here - it only switches on for sheet
  profiles with `pixel_grid` set, and `character`/`animation` runs leave it unset.

`phase02_anim.py` then does the normalisation Phase 01 lacked:

1. **one common scale** for the whole cycle (target character height), so vertical
   bob survives instead of every frame being stretched to the same height;
2. **ground alignment** - lowest opaque pixel on a shared ground line;
3. **pivot normalisation** - the lower-body centroid goes to the cell centre, so a
   raised or outstretched club cannot drag the body sideways;
4. sheet + atlas + GIF, blue/orange team variants with triangle/square badges;
5. size strips (native / 96 / 64 / 48) for eyeballing readability.

## 3. Approach 2 - reusable Skeleton2D rig

```
scripts/phase02_generate.py pipelines/phase02_parts.json        # parts, first try (faces on props)
scripts/phase02_generate.py pipelines/phase02_parts_retry*.json # retries, see report
pipelines/phase02_rig.py                                        # trim, scale, pivots, team cloth
```

`pipelines/phase02_rig.py` writes `assets/phase02/rig/parts/*.png` plus
`game/data/rigs/humanoid_side_parts.json` (mirrored textures for Godot). Layout,
bones and part-to-bone mapping live in `game/data/rigs/humanoid_side.json`;
animation tracks live in `game/data/rigs/presets/{idle,walk,attack}.json` and are
**reusable for any rig with the same bone names** - that is the point of the
prototype. `game/scripts/skeletal_rig.gd` builds the skeleton at runtime, samples
the presets with smoothstep interpolation (no AnimationPlayer needed) and keeps
the club parented to the hand bone.

## 4. Viewers and captures

- `pipelines/preview_phase02.html` - standalone HTML, no build step: three style
  candidates, AI animation versus rig animation, 48/64/96/128 px, four speeds,
  blue/orange teams, frame stepping, side-by-side or stacked.
- `game/scenes/phase02_preview.tscn` - the same comparison inside Godot, with
  keyboard controls. It also has capture modes used to produce report artefacts:

```
# rig frames for the GIF and the HTML preview (one run per animation and team)
tools/godot/Godot_v4.7.2-stable_win64_console.exe --path game res://scenes/phase02_preview.tscn -- \
  --capture=rig --anim=walk --frames=8 --team=neutral --out=<abs path>
# full-window screenshot
... -- --capture=screen --anim=walk --out=<abs path>
```

New PNGs under `game/assets/` must be imported once before a headless run can
load them: `godot --path game --headless --import`.

## 5. Quality gates

```
tools/venv/Scripts/python.exe tests/phase02_gates.py
```

Measures identity, weapon persistence, ground alignment, continuity, readability
at 64 px, outline quality, cost (VRAM, seconds/frame) and licence clearance, and
prints a verdict per set. The best verdict is `CANDIDATE`: human acceptance is a
separate, manual step recorded in `reports/human_acceptance.json`.

## 6. Approval flow

```
assets/generated (raw, ignored) -> assets/phase02 (normalised, committed)
    -> candidate verdict from tests/phase02_gates.py
    -> human decision in reports/human_acceptance.json
    -> assets/approved + game/assets (game-ready, only after acceptance)
```

Phase 02 stops before the last arrow on purpose: no Phase 02 asset is approved.

## 7. Cleanup

`bash scripts/stop_all.sh` stops ComfyUI; `bash scripts/cleanup.sh` removes
transient outputs. `reports/_*` scratch files are git-ignored; the two report
artefacts, the gate report and `human_acceptance.json` are committed.
