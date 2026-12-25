# ART_BIBLE - The Twelfth Age

Source of truth for every visual decision. Phase 01 art failed review; this
revision replaces the vague "early-2000s cartoon" instruction with measurable
rules. Nothing in this document is approved art yet - the chosen direction is a
**candidate** awaiting the owner's visual acceptance
(`reports/human_acceptance.json`).

**Update 2026-12-12 (owner decision):** the art direction is now **pixel art**
built on the AE Heavy Ink rules below. This replaces the former "no pixel art"
rule; see `docs/decisions/2026-12-12-pixel-art.md`. The Heavy Ink rules
(contour, cel shading, proportions, side elevation, ground line, beard rule,
team colours and badges) remain in force unchanged - they are now executed on
a pixel grid instead of in 256 px cartoon cells.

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

## 2. The direction (pixel art on the AE Heavy Ink rules)

Originally chosen from three candidates (section 3) as "AE Heavy Ink" because
it is the only one that holds all of these at 64 px. Since the owner decision
of 2026-12-12 these rules are executed as pixel art (see "Pixel rules" below
and `docs/decisions/2026-12-12-pixel-art.md`):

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

No anime faces or eyes, no manga hatching, no blush, no photorealism, no
gradients, no drop shadows, no smoothed or anti-aliased upscaling of pixel
sprites, no outlines thinner than 1 px at the 64 px reference grid, no copied
characters, costumes, weapons or UI from existing games.

### Pixel rules (owner decision 2026-12-12)

- **Reference grid 64x64 px per frame.** Sprites are authored and reviewed at
  target size; readability is checked directly on the 64 px frame, not on a
  downsample of a larger cell.
- **Integer upscale only** (2x, 3x, ...). In Godot: texture filter **Nearest**,
  mipmaps off, so pixels stay square and the contour stays one colour.
- **Deterministic generation.** Unit sprites come from a versioned generator
  script (Python + Pillow), reproducible byte for byte; ComfyUI / Sprite Forge
  remain available for concept art, not as the mandatory unit pipeline.
- **Limited palette per unit** plus the ink contour `#2a2018`; flat two-step
  cel shading as above, no gradients, no anti-aliased edges against
  transparency.
- Everything else in this document still applies: head 1/4-1/3 of total
  height, true side elevation facing right (enemy mirrored at runtime),
  shared ground line, era-scaled beards (section 7b), team blue `#2460d6`
  with disc badge / orange `#ee7a0e` with diamond badge (section 8) -
  colour is never the only channel, so teams stay readable with
  colour-vision deficiency.

### The gates in force (Phase 03, `tests/phase03_qa.py`)

These are the numbers the checker enforces on the delivered candidates. The
right-hand column names the constant that holds the number, and the `assets`
suite (`tests/asset_integrity.py`) reads this table back: a number written here
that is not the number in the code is a failing check, not a stale sentence.
Rows marked *literal* have their number inline in the checker and are verified
against the source text instead.

| Gate key | Limit | Constant |
|---|---|---|
| `ground_alignment` | ground row spread <= 1 px | `MAX_GROUND_SPREAD` |
| `proportion_stability` | height relative spread <= profile | `PROFILES` |
| `weapon_persistence` | width/height relative spread <= profile | `PROFILES` |
| `silhouette_cohesion` | island frames <= 0.20; largest component >= 0.90 | `MAX_ISLAND_FRAMES`, `MIN_DOMINANT` |
| `temporal_continuity` | mean IoU inside the profile band | `PROFILES` |
| `continuity_overlap` | min consecutive IoU >= 0.40 | `MIN_CONSECUTIVE_IOU` |
| `continuity_no_jump` | max mean absolute frame difference <= 55 | `MAX_JUMP` |
| `outline_quality` | ink >= 0.008 of the silhouette in every frame | literal `0.008` |
| `outline_dark_boundary` | mean dark share in a 2 px boundary band >= 0.55 | `MIN_DARK_BOUNDARY` |
| `outline_no_stray_islands` | detached area <= 0.02 of the frame | `MAX_STRAY_SHARE` |
| `outline_component_count` | components >= 1 % of the silhouette <= 2 | `MAX_SIGNIFICANT_COMPONENTS` |
| `ingame_readability_64px` | area >= 350 px; ink >= 0.03; luma levels >= 4 | `MIN_INGAME_AREA`, `MIN_INGAME_INK`, `MIN_INGAME_LEVELS` |
| `palette_lock` | colours per frame <= 48 | `PALETTE_SIZE` |
| `leg_motion` | idle >= 0.90 (feet planted); other cycles <= 0.97 (legs move) | literal `0.90` `0.97` |
| `death_collapse` | body core <= 0.65 of the standing frame, ends wider than tall | literal `0.65` |
| `facing_direction` | NOT VERIFIED - three cues measured, none is specific (D33) | - |

Per-cycle profiles (`PROFILES`). One set of thresholds across five cycles
measures the cycle type rather than the quality: an idle is supposed to have
near-identical frames, a death is supposed to collapse.

| cycle | height relative spread <= | aspect relative spread <= | mean IoU band |
|---|---|---|---|
| idle | 0.10 | 0.30 | 0.90 - 0.995 |
| walk | 0.10 | 0.30 | 0.45 - 0.97 |
| attack | 0.10 | 0.35 | 0.45 - 0.97 |
| hit | 0.12 | 0.45 | 0.45 - 0.97 |
| death | n/a | n/a | 0.20 - 0.97 |

### The Phase 02.1 numbers these replaced

Section 2 was written for the Phase 02 sprite family (`tests/phase02_gates.py`,
one 96 px character carrying a stone club). Phase 03 measures twelve units and
five cycle types, so several of those numbers are now a different rule and one is
stricter. Every difference is a recorded decision, not a drift.

| Phase 02.1 rule | Phase 03 rule | Why |
|---|---|---|
| height spread `cv <= 0.10` | relative spread `(max-min)/median <= profile` | the relative spread measures the worst frame pair a viewer sees; `cv` averages a single outlier away. On the delivered set `cv` is <= 0.0468 on every non-death cycle, so the stricter reading still holds (D70) |
| mean IoU >= 0.45 | mean IoU inside a per-cycle band, floor 0.45 | unchanged floor wherever the silhouette must hold; the band adds the upper bound that keeps a cycle from being a still image (D70) |
| height/width ratio spread `cv <= 0.12` | aspect relative spread <= profile | a hit reaction changes the silhouette width on purpose, so the profile carries the tolerance instead of one global number (D70) |
| weapon pixels >= 120 px per frame, weapon mass `cv <= 0.45` | width/height relative spread (weapon persistence) | the stone-colour mask only ever worked for a club: a javelin bundle, a longbow, a rifle and a shoulder cannon are not low-saturation stone, so the weapon is measured structurally and without recognising it (D30) |
| ground line within 2 px | within 1 px | stricter, not looser |
| jump <= 55, min IoU >= 0.40, boundary band >= 55 %, 48 colours, stray area <= 2 % | unchanged | now implemented as gates; the min-IoU and stray-area gates were the two the report was missing |
| 64 px downsample: "one shape, contour still dark" | area >= 350 px, ink >= 0.03, luma levels >= 4 | the same property stated as three numbers a script can fail |

A gate is never loosened so that a cycle passes. Two cycles failed these gates for
two runs - `prehistoric_melee/walk` and `prehistoric_melee/attack` on the minimum
transition overlap - and the repair was not a re-roll: measured, the frames were
stable in size, area and ground row and moved sideways in their cell by up to
31 px, because the generator centres each frame on its own bounding box and the
club is part of that box. `pipelines/phase03_register.py` gives a cycle one
horizontal anchor, no drawn pixel is changed, no constant below moves, and the
registration refuses any shift that would push part of a silhouette out of the
cell (D74). `reports/phase03_qa.json` reports 0 FAIL across all 60 cycles.

### Frame registration (D74)

Every frame of a cycle is placed in the cell by one integer horizontal offset,
chosen so the cycle's own silhouettes overlap as well as they can (iterative
alignment to the cycle's median silhouette, offsets centred on their median so
the cycle stays in the middle of the cell). The rule that keeps it honest:

- the offset is admissible only while the whole silhouette stays inside the
  cell, so registration can never crop a detached part out of the picture and
  quietly change what `outline_no_stray_islands` measures;
- vertical position is untouched - the ground line has its own gate;
- the death cycle is excluded: a collapse is not a walk in place, and its
  continuity is exempt;
- a second run measures 0 px on every cycle, so the stage is idempotent and
  safe to repeat.

This is a placement correction, not image surgery (D22/D34) and not a relaxed
gate: `tests/phase03_qa.py` is unchanged.

### Declared exception: the charge leaving the muzzle (D72)

An attack cycle is specified to draw something leaving the barrel - for the
`industrial_grenadier` the attack pose 03 is *"a short muzzle flash leaving the
wide barrel"* - and a charge drawn leaving a barrel is detached by construction,
which is exactly what `outline_no_stray_islands` counts. One frame may therefore
be named in `pipelines/phase03_declared_exceptions.json`, and the checker credits
that one component. It is a named exception, not a looser number:

- the limit stays `MAX_STRAY_SHARE` = 0.02 for every frame;
- a declaration buys at most `MAX_EXCEPTION_SHARE` = 0.03 of the frame and
  `MAX_EXCEPTION_GAP_PX` = 8 px of distance from the body, and the file's own
  values are checked against those ceilings;
- the frame must carry *exactly one* detached component, so a second fragment is
  never covered;
- the credited mass is still reported (`max_stray_share_measured`), so the
  measurement stays visible next to the verdict, and a declaration that credits
  nothing is reported as unmatched.

In force: `industrial_grenadier/attack_00.png`, one component of 258 px, 2.33 % of
the frame, 22 x 19 px, nearest pixel 2 px from the muzzle end of the body, in the
weapon's own contour and palette. A fragment that is not next to the barrel, or
larger than the declared share, still fails.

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
| Decision | chosen 2026, superseded 2026-12-12 by pixel art on these rules (section 2) | rejected | runner-up |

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
  (see `docs/ASSET_PIPELINE.md`): never ship raw generator output, and never
  fix a single frame by hand-editing pixels - fixes go into the generator or
  the unit spec so the result stays reproducible.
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

For the Phase 03 candidates the two surfaces are:

- `reports/acceptance_phase03.html` - the sign-off form: one verdict per unit and
  cycle, nothing else. Its result goes into `reports/human_acceptance_phase03.json`,
  which the pipeline writes as all-`PENDING` and never edits.
- `reports/gallery.html` - the review surface: every unit, cycle, team variant and
  prop candidate plus the gate table, for context.

`tests/phase03_qa.py` produces the numbers both pages link to; a cycle that fails a
gate should not be reviewed as shippable even if it looks fine.

## 7. Archetype identities (Phase 03, all candidates)

The direction is only worth keeping if it survives a ranged unit, an armoured
unit and a futuristic unit. Each archetype therefore gets one silhouette rule
that must be readable at 64 px without colour, and one equipment rule that must
hold in every frame of every cycle.

| Archetype | Silhouette rule (must read at 64 px) | Equipment that never moves | Failure seen when the rule is not enforced |
|---|---|---|---|
| `prehistoric_melee` | oversized club head breaks the head line | club, stone head above the fist | club doubles into a second club lying on the ground |
| `prehistoric_ranged` | fan of three javelins behind the shoulder | javelin bundle, fur cloak edge | bundle thins to one javelin, then to none |
| `medieval_armored` | kite shield plus a tall, flat-topped helm | shield on the far arm, sword in the near hand | shield flips to the near side between frames |
| `medieval_archer` | bow taller than the character, vertical | longbow, quiver on the back | bow shrinks to a hand-crossbow, then to a stick |
| `industrial_rifle` | long horizontal rifle plus bayonet, greatcoat hem | rifle with bayonet | rifle becomes a musket, a plank, or a second rifle |
| `futuristic_heavy` | shoulder cannon plus two huge pauldrons | cannon on the near shoulder | cannon duplicates: one on the shoulder, one on the ground |

### The weapon-hold rule

Every cycle carries a hold sentence that is prepended to *every* frame
instruction and states what the weapon does **not** do: its size, its shape, its
angle, that there is exactly one of it, and that neither the hand nor the ground
holds a second copy. The pose text only describes the body. Two measured rules
come out of Phase 03:

1. Do not describe a weapon position in the pose text and a different one in the
   hold text. The model renders both (`futuristic_heavy` idle, first attempt:
   two cannons).
2. The hold sentence must name the archetype's own carry position. One generic
   idle hold for all six units produced a cannon lying on the ground next to a
   cannon on the shoulder.

### What must stay identical across all six archetypes

- contour: one colour, one width, outer 3 px repainted by the refiner;
- head between a quarter and a third of total height;
- cel shading: two values per material, flat;
- side elevation, facing right, one visible eye;
- shared ground line, one ground row for the whole cycle;
- ≤ 48 colours per cycle after the palette lock;
- feet planted, no floating frames, no frame cropped at the cell edge.

## 7b. The beard rule (Phase 03 revision)

Beards are an age marker, not a decoration: they are the one facial feature that
survives the 64 px downscale in the same way the silhouette rules do, and they
make the three early ages distinguishable without reading colour.

| Era | Beard | Length rank |
|---|---|---|
| stone age / prehistoric | very long, thick, shaggy, ears to chest, bushy and unkempt | 3 (longest, most primitive) |
| classical | short cropped beard along the jawline, clearly shorter than prehistoric | 2 |
| medieval | short, neatly trimmed, square-cut, groomed and close to the face | 1 (shortest) |
| industrial / futuristic | none | - |

Declared once in `units/templates/beards.json`; a unit opts in with `"beard": true`
in its spec and the production driver restates the era's wording in the reference
prompt **and** in every frame instruction (`beard_clause` in
`scripts/phase03_produce.py`). Two consequences are binding:

- **A bearded face must be an open face.** A closed visor cannot show a beard, so
  the units that opt in describe an open or raised helm. `medieval_armored` moved
  from a great helm with a narrow eye slit to a round helmet with a nasal guard for
  exactly this reason, and `medieval_knight` from a closed visored bascinet to the
  same helmet with the visor raised.
- **The beard stays inside the head width.** Beard length is vertical, never
  lateral: a beard that widens the head eats the silhouette rule and reintroduces
  the "head reads as an object" defect this revision exists to remove.

Ordering is checked, not assumed: `tests/phase03_anatomy.py` records the warm dark
hair share of the jaw band per unit and per era. It is reported as evidence and
stays **NOT VERIFIED** as a gate, because a helmet, a hood and a beard occupy the
same band.

## 7c. Anatomy, the Phase 03 revision defect

Two candidates came back after the Phase 03 review with the same complaint: the
head and the legs read as swapped. Both were the same root cause, and it was not
in the frames.

| | `medieval_knight` | `classical_spearman` |
|---|---|---|
| Symptom | the head read as a boot, the legs disappeared | the crest read as horns, the legs as arms |
| Cause | reference drawing: bascinet with a "pointed snout" plus tan jaw flaps on both sides of the head, and a tassets skirt over the thighs. The boots used the same tan, so head and feet became the same object at game scale | reference drawing: crest unconstrained, so it split into two spikes; the shield had no height, so it sat over the hips |
| Why the gates missed it | every Phase 03 gate measures consistency *within* a cycle; none looked at what the head carries | as left |
| Fix | reference regenerated: narrow open bascinet, visible bearded profile face, tassets above the knee, dark leather boots | reference regenerated: one unbroken crest, visible bearded profile face, shield at chest height clear of the knees |

Both structural rules now live in the specs, so they are restated in every frame
prompt rather than hoped for: *the head stays narrower than the shoulders*, *no
horn, no ear flap and no snout sticks out sideways from the head*, *the skirt ends
above the knee and both legs stay visible*, *the shield never covers the legs*.

Reference selection also gained a pin (`"reference": "a"` in the spec). The
automatic score measures framing and ink, not the one-eye side-elevation rule; a
head turned towards the camera can outscore a true profile, which is what happened
to `medieval_knight` and `medieval_crossbow`. A pin records the choice as data
instead of repeating a manual step on every run.

## 8. Team variants, second revision

Phase 02 tinted the leather. Phase 03 replaces that with a construction that does
not depend on the character's palette at all, because a mail hauberk, a grey
greatcoat and an olive exo-suit have no leather to tint
(`pipelines/phase03_teams.py`):

- **badge**: blue team a filled **disc**, orange team a filled **diamond**, both
  inked, radius `0.055 x character height` (≈ 3-4 px at 64 px height), placed at
  30 % of the silhouette width and 22 % of its height, so it sits on the shoulder
  in every pose;
- **ground ring**: a team-coloured ellipse under the feet, so a crowd reads as two
  armies even when the badges are tiny;
- **shape first**: disc versus diamond is distinguishable without any colour
  channel; the hue is the second, redundant cue.

Team colour values: blue `#2460d6`, orange `#ee7a0e`. Contrast between the two
badge shapes survives deuteranopia, protanopia and tritanopia because it is a
shape difference.

## 9. Production rules proven in Phase 03

These rules describe the ComfyUI / Sprite Forge candidate pipeline. Since
2026-12-12 unit sprites are produced by the deterministic pixel generator
(section 2); the seed/candidate rules below remain the record for concept-art
generation and for the Phase 03 candidate set.

- Two seeds per cycle, one candidate each (the 8 GB tier caps `frame_candidates`
  at 1); the selector keeps one frame and books the other as a rejection.
- Cheap cycles (idle 4, hit 3, death 4) run one seed; walk (8) and attack (5) run
  two. Selection only pays where frames actually differ.
- The character reference gets two seeds and a deterministic score
  (`scripts/phase03_produce.py::reference_score`); the reference is the cheapest
  thing to get wrong and the most expensive to discover late.
- Targeted single-frame editing stays out of the default repair path (D22/D34):
  re-roll, substitute a neighbour, or shorten the cycle.
- Nothing is approved by a script. `reports/human_acceptance_phase03.json` starts
  as all-`PENDING` and only a human edits it.
