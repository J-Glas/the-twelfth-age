# ASSET_PIPELINE - The Twelfth Age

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
bash scripts/run_phase02.sh      # Phase 02: candidates, first animation, rig
bash scripts/run_phase021.sh     # Phase 02.1: refined cycles, benchmark, evidence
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

## 4b. Phase 02.1 refinement chain (current default)

Phase 02 stopped at "generate frames and normalise". Phase 02.1 inserts two stages
that are now mandatory for animation work.

```
pipelines/phase021_reference.json     reference-conditioned cycles, 768 px,
pipelines/phase021_reference_b.json   second seed pass for the walk (candidates)
        |
tests/phase021_select.py              scores every candidate, keeps the best
        |                             acceptable one, counts rejections
        |                             -> assets/generated/phase021/selected/<anim>
pipelines/phase021_refine.py          reattach / defragment / register / re-ink /
        |                             palette lock (+ `--substitute i=j` cycle repair)
        v
assets/phase021/refined/<anim>/       frames, sheet, atlas, in-game and 4x GIFs
```

Why each refinement step exists (all CPU, all deterministic):

| step | fixes |
|---|---|
| weapon reattachment (max 14 px) | the club surviving cut-out as a floating island |
| fragment removal | detached chips that break the silhouette |
| one scale + body-centroid pivot + ground line | size flicker and vertical drift |
| outline re-ink (outer 3 px) | inconsistent contour weight between frames |
| palette lock (48 colours per cycle) | colour flicker |
| neighbour substitution | a frame that no candidate can rescue |

`spriteforge_styles/ae_*.json` still carries the style; the pose wording in the job
lists carries what drifts (proportions, outline weight, club identity, foot
contact). Note that the 8 GB tier caps `frame_candidates` at 1, which is why the
second candidate comes from a second seed run.

Measured throughput on the 4060 Ti: 10.5 s/frame at 768 px, 7723 MB peak,
~205 usable frames per GPU hour after selection, 17 finished frames per unit
(walk 8, idle 4, attack 5) in ~4.5 GPU minutes.

## 5. Quality gates

```
tools/venv/Scripts/python.exe tests/phase02_gates.py
```

Measures identity, weapon persistence, ground alignment, continuity, readability
at 64 px, outline quality, cost (VRAM, seconds/frame) and licence clearance, and
prints a verdict per set. Phase 02.1 registers `p021_walk/idle/attack` next to the
Phase 02 baselines so a before/after is readable from one file.

Two gates are deliberately not automated: `facing_direction` (a `NOT VERIFIED`
item whose cues are attached as evidence - the head cue is dominated by club
position) and the look of the thing (human acceptance). The best verdict is `CANDIDATE`: human acceptance is a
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

## 8. Phase 03 - declarative multi-unit production

Phase 02 hard-coded a job list per stage. Phase 03 has one file per unit and one
shared declaration, and a driver that turns the two into GPU jobs.

```
units/specs/<unit>.json        what is unique to a unit: character prompt, noun
                               tokens, the five attack poses, its own seed
units/templates/cycles.json    what every unit shares: walk/idle/hit/death pose
                               lists, frame counts, fps, and the weapon-hold
                               sentence per cycle
pipelines/phase03_defaults.json  view wording, model parameters, seed counts,
                               action names, output paths
        |
scripts/phase03_produce.py     expands the declaration into Sprite Forge CLI
        |                      calls and runs them one at a time
        v  assets/generated/phase03/cycles/<unit>/...   (raw, git-ignored)
tests/phase03_select.py        two seeds per cycle -> one frame per index,
        |                      every rejection booked
        v  assets/generated/phase03/selected/<unit>/<cycle>/
pipelines/phase021_refine.py   defragment / register / ground / re-ink / palette
        v  assets/phase03/<unit>/<cycle>/  (committed candidates)
pipelines/phase03_teams.py     blue disc / orange diamond badge + ground ring
tests/phase03_qa.py            measurements and gates -> reports/phase03_qa.json
pipelines/phase03_evidence.py  comparison sheets, previews, acceptance page
```

### The three files you edit to add a unit

1. `units/specs/<new_unit>.json` - copy an existing spec, change `id`, `seed`,
   `character_prompt`, `tokens` (including `carry`, the archetype's own weapon
   position), `distinctive_silhouette` and the five attack poses.
2. Nothing else. The driver picks the walk template from `cycles.walk.template`
   (`walk_swing` for melee, `walk_carry` for ranged and heavy).
3. Run `bash scripts/run_phase03.sh`; it stops at candidates.

### Resumability and failure isolation

`reports/_p03_state.json` holds one record per job: exit code, wall time, peak
VRAM, generation seconds, the parameters hash and the CLI that ran. The driver
skips a job when its output exists **and** its parameters hash matches, so

- an interrupted run resumes where it stopped (`--force` overrides);
- a changed prompt or parameter re-runs exactly the affected jobs, nothing else;
- `--only <unit>[/<cycle>]` regenerates one unit or one cycle;
- a failed job is recorded, printed and skipped - the queue continues, and a
  failed unit only blocks its own remaining cycles;
- changing `pipelines/phase03_defaults.json` invalidates the whole state file
  (the old one is kept as `.bak`), because every job's meaning changed.

### Measured throughput (RTX 4060 Ti 8 GB)

| | value |
|---|---|
| jobs per unit | 9 (2 reference seeds + idle, walk x2 seeds, attack x2 seeds, hit, death) |
| generations per unit | 41 (2 refs x 2 takes, 1 base turn, 24 cycle frames + 8 extra walk, 5 extra attack) |
| wall time per unit | ~9 min, sequential |
| peak VRAM | 7.7 GB of 8.2 GB |
| run artefacts per unit | 24 candidate frames, 24 blue + 24 orange frames, 10 GIFs, 5 atlases |

Exact numbers, the rejection rate and the accepted-frames-per-GPU-hour figure come
out of `tests/phase03_qa.py`; they are not duplicated here so they cannot drift.

### Facing direction, second attempt

Phase 02.1 dropped automated facing detection (D25). Phase 03 was required to try
a stronger method and to validate it against mirrored negative controls
(`tests/phase03_qa.py::facing_probe`). Two silhouette metrics are measured on
every frame and on its mirror:

- foot-band mass skew (the toes should sit on the facing side);
- head-edge thickness asymmetry (a nose is thinner than the back of a head).

Both flip their sign exactly under mirroring, which makes them *sensitive*. On
frames that are known to face right they take both signs within one cycle, so
they are not *specific*: a walk legitimately moves the foot cue and an attack
legitimately moves both. A third cue - the offset of the eye whites from the head
box centre - is specific where it exists (it holds one sign across the walk frames
of the unhelmeted units) but does not exist on helmets, and where a bright visor is
present it locks onto that instead and contradicts itself. The report therefore keeps `facing_direction` at
**NOT VERIFIED** with the measurements attached, and the direction is constrained
at generation time (view wording, the animation profile's own turn edit, a
"faces right" clause in every frame prompt) plus human review in
`reports/acceptance_phase03.html`. That is a measured result, not an omission.

### Cost forecast

`tests/phase03_qa.py` extrapolates the six measured units to 50, 100 and 200
units (GPU hours, wall-clock hours, storage, candidates generated, useful frames
per GPU hour) and writes the table into `reports/phase03_qa.json`.
