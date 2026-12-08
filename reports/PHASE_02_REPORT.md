# PHASE 02 REPORT - Art Direction & Animation R&D

Date: 2026-12-08/09. Hardware: RTX 4060 Ti 8 GB, Ryzen 5 5600X, Windows 11.
Everything local and offline: FLUX.2 Klein 4B fp8 via ComfyUI, Sprite Forge CLI,
Pillow/scipy for the pipeline, Godot 4.7.2 for the rig and the viewer. No paid
API, no new subscription, no new model download.

## Status

**Art direction: CANDIDATE, not approved.** **AI frame animation: candidate.**
**Skeletal rig: prototype, visually inferior, kept for variants.**
No Phase 02 asset was moved to `assets/approved` or into the game. The human
decision is an open item in `reports/human_acceptance.json`.

## 1. What Phase 01 actually got wrong

The Phase 01 pipeline was technically sound and artistically unverified: the test
suite checked alpha channels, sizes and frame differences - never the picture.
The concrete causes:

- the `character` profile's default `view` parameter is *"front view, facing the
  viewer"*, and nothing overrode it, so the "side-facing reference" was front-on;
- no style preset excluded anime conventions, so "cartoon" produced anime eyes;
- animation frames were edits with no weapon/outfit restatement, so props drifted
  or detached (the sprite checker did flag one case as "2 separate shapes");
- no common scale and no pivot rule, so proportions and body position drifted;
- nothing measured facing direction, which is how `walk_right` ended up facing left.

Each of these now has a rule or a gate (see `docs/ART_BIBLE.md` section 1).

## 2. Task A - three art directions

Same warrior, same model (`flux-2-klein-4b-fp8.safetensors`, 4 steps, cfg 1.0,
1024x1024, 2 candidates), same description and view; only the style preset
differs. Presets are versioned in `spriteforge_styles/ae_*.json`.

Round 1 (seeds 4200101 / 4200201 / 4200301) still produced three-quarter views
and anime faces, so a second round tightened the view to *"true side elevation,
camera exactly 90 degrees, nose and toes to the right, near limbs overlapping the
far ones"* and added explicit western-cartoon eye wording
(seeds 4200111 / 4200211 / 4200311).

| round | A heavy ink | B chibi soft | C papercut |
|---|---|---|---|
| r1 1024², 2 takes | 14.1 s | 18.1 s | 18.1 s |
| r2 1024², 2 takes | 18.1 s | 18.1 s | 18.1 s |
| side view (turnaround, 2 directions x 2 takes) | 26.1 s (one frame split: club detached) | 24.0 s | 24.1 s |
| direction recovered (3 seeds) | 24.0 / 24.0 / 24.1 s | - | - |

Result and verdict per direction (full evidence:
`reports/art_direction_comparison.png`):

- **A - AE Heavy Ink: chosen.** One heavy constant contour, two flat cel steps,
  chunky silhouette, holds at 64 px. Needed three seeds to get a side view where
  the club stayed in the hand; the winning run (`warrior2_A_turnfix_s2`, seed
  4200131) is the reference for all animation work.
- **B - AE Chibi Soft: rejected.** Clear anime signature (glossy eyes, blush,
  tapered line) - exactly the failure Phase 02 was meant to remove.
- **C - AE Papercut: runner-up.** Cleanest silhouette and it kept the club, but the
  render flattened into a generic cartoon and lost the paper-cut character.

Text-to-image alone does not deliver a dependable side view. The `turnaround`
profile (an edit of the saved reference, `directions=4, mirror=true`) does, at two
edits per candidate - that is now the documented route.

## 3. Task B - approach 1, AI-generated frames

8-frame walk from the chosen side reference, one Klein edit per key pose, 2
candidates per frame, weapon restated in every instruction:

| run | frames | generation | status |
|---|---|---|---|
| `warrior_side_A_walk8` | 8 | 96.3 s | ok |
| `warrior_side_A_idle4` | 4 | 48.1 s | ok |
| `warrior_side_A_attack5` | 5 | 60.4 s | ok |

`pipelines/phase02_anim.py` then applies one common scale, ground alignment,
pivot normalisation (lower-body centroid, not bbox), sheet/atlas/GIF and the
blue/orange team variants.

What improved compared with Phase 01: the club is present in all 8 walk frames,
the character keeps its identity, the facing is consistent, feet stay on one
ground line, and the cycle reads at 64 px.

What still fails the gates on the walk set:

- `weapon_mass_stable` cv 0.464 (limit 0.45) - the club changes size and angle
  between frames, most visibly in the last pose;
- `continuity_overlap` min IoU 0.346 (limit 0.40) on the 7->8 transition.

Idle passes all technical gates but is visually near-static. Attack fails
`proportions_spread` (0.141), `facing_consistent` and `continuity_overlap`
(0.382): two frames read as a three-quarter turn with both arms visible.

## 4. Task B - approach 2, Skeleton2D rig

Body parts generated separately in the same style, then prepared by
`pipelines/phase02_rig.py` (trim, scale to canonical heights, pivots, hip-cloth
crop, tiny eye-dot repair on the prop only).

Finding worth keeping: the model paints faces on objects. "An isolated cartoon
upper arm of a muscular prehistoric warrior" reliably produced an arm with an eye
and a brow; only purely anatomical wording ("one simple cartoon human upper arm,
a body part only, no head, no face") produced clean parts. Retries:
seeds 4200902-907 (torso/thigh/club) and 4201003/1005 (limbs).

The rig: 13 bones in `game/data/rigs/humanoid_side.json`, part-to-bone mapping
data-driven, presets `walk` / `idle` / `attack` in
`game/data/rigs/presets/*.json`, sampled with smoothstep interpolation by
`game/scripts/skeletal_rig.gd`. The club is a child of `hand_near`, so it can
never detach. Presets are reusable for any future rig with the same bone names.

Verdict: **the rig is not visually superior to frame animation.** Gates:

| set | failing gates |
|---|---|
| rig walk | `facing_consistent`, `readable64_single_shape`, `outline_dark_boundary` 0.42/0.55, `outline_no_stray_islands` 11 % |
| rig idle | `readable64_single_shape`, `outline_dark_boundary`, `outline_no_stray_islands` |
| rig attack | `readable64_single_shape`, `outline_dark_boundary`, `outline_no_stray_islands` |

Reasons, visible in `reports/animation_comparison.gif`: parts are rigid, so joints
show as seams and the silhouette breaks into separate pieces (the far forearm and
the club float free of the body mass); the parts' contours are thinner than the
frame animation's, which is a direct art-bible violation at 64 px. Positive: cost
zeros (no GPU), instant team recolours, trivially new poses, weapon always
attached.

## 5. Task C - evaluation environment

- `pipelines/preview_phase02.html` - standalone, no build: three style candidates
  at native and 64 px, AI versus rig animation, 48/64/96/128 px, four speeds,
  blue/orange teams, frame stepping with a scrubber, side-by-side/stacked.
- `game/scenes/phase02_preview.tscn` - the same comparison in Godot, keyboard
  driven (1-4 size, Q/W/E animation, B/O team, [ ] speed, SPACE, arrows to step,
  C layout, S screenshot) plus capture modes (`--capture=rig|screen`).
- `reports/art_direction_comparison.png` - four characters (A/B/C and Phase 01)
  at native and at 96/64/48 px, on a shared ground line.
- `reports/animation_comparison.gif` - 8 AI frames beside the 8 rig frames, both
  normalised to the same height, looping at 10 fps.
- `reports/phase02_preview_godot.png` - screenshot of the working Godot viewer.

## 6. Task D - quality gates

`tests/phase02_gates.py` -> `reports/phase02_gates.json`. Verdicts:

| set | verdict |
|---|---|
| ai_walk | GATES FAILED - retouch: `weapon_mass_stable` 0.464, `continuity_overlap` 0.346 |
| ai_idle | CANDIDATE - all technical gates pass, human acceptance pending |
| ai_attack | GATES FAILED - retouch: `proportions_spread` 0.141, `facing_consistent`, `continuity_overlap` 0.382 |
| rig_walk / rig_walk_blue | GATES FAILED - retouch: outline, detached islands, readability |
| rig_idle / rig_attack | GATES FAILED - retouch: outline, detached islands, readability |
| phase01_walk_leftfacing (control) | control: the facing-consistency gate flags it (feet cue flips sign), which is the defect Phase 01 shipped |

Per criterion:

| criterion | result |
|---|---|
| consistent identity | AI walk: height cv 0.012, mean silhouette IoU 0.61 PASS. Attack FAIL (0.141 proportion spread). |
| weapon persistence | present in every frame of every set; mass stability PASS for idle/attack/rig, FAIL for walk (0.464). |
| facing direction | consistent across frames for walk/idle; attack FAIL. Direction itself: NOT VERIFIED by design - human eyes. |
| stable proportions | PASS except attack (0.141 vs 0.12). |
| foot placement / ground | PASS everywhere, 0 px spread. |
| animation continuity | PASS on jumps; overlap FAIL for walk (0.346) and attack (0.382). |
| silhouette readability at 64 px | AI PASS; rig FAIL (silhouette splits into pieces after downsample). |
| outline quality | AI 0.999 dark boundary band, 0 stray islands; rig 0.42 and up to 11 % detached mass - a real, measurable regression versus the frame animation. |
| VRAM | peak 7857 MB of 8188 MB (96 %), instrumented on 13 runs. |
| generation duration | 96.3 s for 8 walk frames = 12.0 s/frame; 16.3 s/frame across all instrumented runs. |
| degree of automation | style candidates and parts: 1 command per batch, no manual retouch of pixels. Rig: needs hand-picked parts and a hand-tuned rig JSON. Approval: manual by design. |
| commercial-use permissions | all models Apache-2.0 or MIT, all tools permissive or GPL-3.0 run locally, output is original; no paid API touched. |

## 7. Cost and budget

`reports/phase02_gates.json -> cost`: 28 recorded runs, 666.8 s of generation in
total, 13 of them with peak-VRAM instrumentation. All of it ran on the local GPU;
no billed service was called. The Vibe included-usage target (EUR 5) cannot be
measured programmatically from this repository - the work was kept to local
generation plus CPU-side Python/Godot scripting, with no external API calls.

## 8. Known limitations

- The club still drifts in size and angle across the AI walk; a manual retouch or
  a club-replacement pass is the obvious next step.
- The attack cycle has two structurally wrong frames (both arms visible).
- The rig's contour weight is below the art-bible minimum; parts would need to be
  regenerated at a higher outline weight, or the rig would need a post-pass that
  re-inks the composed silhouette.
- The `facing_direction` gate is deliberately NOT VERIFIED: silhouette heuristics
  can be outvoted by a club held in front. Direction stays a human check.
- Idle is technically clean but visually almost a still image; the breathing
  amplitude probably needs doubling after human review.
- Godot reports `Cannot instantiate RenderingDevice-based renderer with renderer
  type 'compatibility'` on this machine and falls back to Forward+ for the viewer;
  capture output is unaffected, but the web-export implication is unresolved.

## 9. Artefacts

```
docs/ART_BIBLE.md                     revised, measurable direction
docs/ASSET_PIPELINE.md                Phase 02 pipeline
reports/PHASE_02_REPORT.md            this file
reports/art_direction_comparison.png  A/B/C + Phase 01 at native/96/64/48
reports/animation_comparison.gif      AI frames vs rig frames, 8 frames, looping
reports/phase02_preview_godot.png     Godot viewer screenshot
reports/phase02_gates.json            Task D measurements
reports/human_acceptance.json         open decision
assets/phase02/                       normalised frames, team variants, rig parts, styles
game/data/rigs/                       rig definition, presets, part metadata
game/scripts/skeletal_rig.gd          runtime rig builder and player
game/scenes/phase02_preview.*         Godot comparison viewer + capture modes
pipelines/phase02_*.py, phase02_*.json, preview_phase02.html
scripts/phase02_generate.py, run_phase02.sh
tests/phase02_gates.py
spriteforge_styles/ae_*.json          versioned style presets
```

## 10. Git checkpoint

`feat(art): phase 02 art direction and animation R&D` on master. Phase 02 stops
here: no further asset production and no gameplay work until the direction in
`reports/human_acceptance.json` is decided.
