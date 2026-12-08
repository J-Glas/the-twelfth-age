# ART_BIBLE - Age Evolution

Source of truth for every visual decision. Phase 01 art failed review; this
revision replaces the vague "early-2000s cartoon" instruction with measurable
rules. Nothing in this document is approved art yet - the chosen direction is a
**candidate** awaiting the owner's visual acceptance
(`reports/human_acceptance.json`).

## 1. Why the Phase 01 look was rejected

Measured against the sprites in `reports/art_direction_comparison.png`:

| Problem | What actually happened | Cause |
|---|---|---|
| Anime look | large glossy eyes, blush, tapered "beauty" line | style prompt asked for "cartoon style, bright saturated colours"; nothing excluded the anime default |
| Wrong facing | the reference was generated front-on | the `character` profile's default `view` is "front view, facing the viewer" |
| `walk_right` that walks left | frames were mirrored from a side cache with no direction check | no automated facing or consistency gate existed |
| Weapon vanishes | the club was drawn detached, or replaced by a different one | the pose text never restated the weapon; nothing flagged split silhouettes |
| Proportions vary | head/body ratio drifted frame to frame | no proportion measurement, no common scale |
| Outline artifacts | thin, broken contour plus grey fringe | outline was never specified as a width, only as "clean" |
| "Validated" but ugly | the Phase 01 test only checked alpha, sizes and frame diffs | validation measured files, not appearance |

Every row above now has either a generation rule or an automated gate in
`tests/phase02_gates.py`.

## 2. The direction (candidate A - "AE Heavy Ink")

Chosen from three candidates (section 3) because it is the only one that holds
all of these at 64 px:

- **One ink contour, constant width.** Every shape is wrapped by a single dark
  contour (near-black brown `#2a2018`, luminance < 95). Measured on the delivered
  walk frames: ~3-4 px at a 192 px character, i.e. ~2 px at 96 px, and the
  boundary is 100 % dark at 192 px. No double lines, no coloured outlines.
  Since Phase 02.1 this is **enforced, not hoped for**: `pipelines/phase021_refine.py`
  repaints the outer 3 px of every frame with the contour colour, so all frames of
  a cycle carry the same contour weight even when the generator disagrees.
- **Flat two-step cel shading.** Exactly two values per material plus the
  contour. No gradients, no airbrush, no specular highlights.
- **Compact, exaggerated proportions.** Head between one quarter and one third of
  total height, hands and weapon oversized, short legs, one dominant silhouette
  mass. The ratio is kept constant across a whole unit's frames, not per frame.
- **True side elevation.** 90 degrees to the body, nose and toes to the right,
  the near arm and leg overlap the far ones, only one eye visible. The club is
  always gripped, never floating.
- **Warm earth palette** (ochre, sienna, umber, muted green) plus black contour.
  Deliberately desaturated compared with Phase 01: the team colour must be the
  loudest thing on the sprite.
- **Ground line shared by the whole cycle**, feet planted, no floating frames.

### Explicitly out

No anime faces or eyes, no manga hatching, no blush, no pixel art, no
photorealism, no gradients, no drop shadows, no outlines thinner than 1.5 px at
96 px, no copied characters, costumes, weapons or UI from existing games.

### Measurable acceptance targets (per character, at 96 px)

| Property | Target | Measured by |
|---|---|---|
| character height spread within a cycle | cv <= 0.10 | `identity_height_spread` |
| silhouette overlap between frames | mean IoU >= 0.45 | `identity_silhouette_iou` |
| height/width ratio spread | cv <= 0.12 | `proportions_spread` |
| weapon pixels present in every frame | >= 120 px at 256 cell | `weapon_present_every_frame` |
| weapon mass stability | cv <= 0.45 | `weapon_mass_stable` |
| ground line | all frames within 2 px | `ground_alignment` |
| frame-to-frame jump | mean abs diff <= 55 | `continuity_no_jump` |
| consecutive silhouette overlap | min IoU >= 0.40 | `continuity_overlap` |
| survival of a 64 px downsample | one shape, contour still dark | `readable64_*` |
| dark contour in a 2 px boundary band | >= 55 % of band pixels | `outline_dark_boundary` |
| palette drift inside one cycle | one shared palette (48 colours) | `pipelines/phase021_refine.py` palette lock |
| detached silhouette pieces | <= 2 % of area, weapon reattached | `outline_no_stray_islands` |
| detached silhouette islands | <= 2 % of area | `outline_no_stray_islands` |

Facing direction and "does it look good" stay human calls; the grounds are
advisory cues in the gate report.

## 3. The three candidates

| | A - AE Heavy Ink | B - AE Chibi Soft | C - AE Papercut |
|---|---|---|---|
| Style preset | `ae_heavy_ink` | `ae_chibi_soft` | `ae_papercut` |
| Line | one heavy constant contour | tapered thin-to-thick | one heavy contour, poster edges |
| Shading | two flat steps | soft shadow + hard highlight | two colours + one highlight |
| Proportions | chunky, head 1/4.3 | chibi, head 1/3 | stocky, simplified anatomy |
| Read at 64 px | best | weakest (face detail mush) | clean but generic |
| Anime risk | low | high (eyes, blush) | low |
| Decision | **chosen direction, candidate** | rejected | runner-up |

Style prompts live in `spriteforge_styles/ae_*.json` and are versioned with the
project, so a candidate can be reproduced byte for byte.

## 4. Teams

- Player **blue** `#2e6cd6`, enemy **orange** `#e27422`. Both are friendly to the
  common colour-vision deficiencies and differ strongly in luminance.
- Colour is never the only channel: blue carries a **triangle** badge, orange a
  **square** badge, drawn above the head by the rig and baked into the sprite
  variants (`pipelines/phase02_anim.py` -> `assets/phase02/team/`).
- The tint is applied to the leather (loincloth, strap) only, keeping hue
  replacement but preserving the source value, so the cel shading survives.

## 5. Animation rules

- Side view, facing right, one shared ground line, pivot at the lower-body
  centroid (not the bounding box - a raised club must not shift the body).
- Walk: 8 frames (contact / down / pass / up, mirrored). Idle: 4 frames with
  breathing amplitude small enough that it never reads as a walk. Attack: 5
  frames (ready, windup, pre-strike, strike, recover).
- The weapon restates itself in every pose instruction and is parented to the
  hand in the rig, because "the model forgets the club" is the observed failure.
- Prefer frame animation for the final game assets; the rig exists for variants
  (team recolours, cheap new units) and is not yet visually equivalent.
- A cycle is assembled from **selected candidates plus one deterministic pass**
  (see `docs/ASSET_PIPELINE.md`): never ship raw generator output, never fix a
  single frame by hand-editing pixels.
- Facing direction is a human check. The gates attach silhouette cues as evidence
  but no threshold there is authoritative; look at the 64 px GIF.

## 6. Review protocol

1. Rebuild artefacts: `bash scripts/run_phase02.sh` (or the individual scripts).
2. Look at `reports/art_direction_comparison.png`,
   `reports/animation_comparison.gif` and `pipelines/preview_phase02.html`.
3. Read `reports/phase02_gates.json` - a `CANDIDATE` verdict means the numbers
   pass but the look is undecided.
4. Record the decision in `reports/human_acceptance.json`. Only that file can
   make an asset `APPROVED`; no script can.
