# Independent Asset Quality Audit — Age Evolution

Scope: the **committed** Phase 03 frames under `assets/phase03/` and the copies the game
loads under `game/assets/units/` (the clone's HEAD). Method: a dependency-free Python PNG
decoder and a set of pixel measurements (`research/opencode/tools/png_probe.py`), plus a
read of the committed gate report (`reports/phase03_qa.json`) and the art bible. No asset
was modified, moved or re-generated. No GPU was used.

Evidence file: `research/opencode/evidence/asset_probe.json` (~90k lines; 12 units, 60
cycles, 864 base/team frames). The probe is reproducible with the command in
`research/opencode/README.md`.

**What this audit is not.** It is not a human visual acceptance. It cannot say whether a
frame "looks good", whether the face reads as a face, or whether the animation feels
right. Those remain human calls. It measures properties the existing gates do not measure
and reports them as evidence, with explicit confounds. Where the evidence is insufficient,
the finding is `NOT VERIFIED`, not a defect.

---

## 1. Summary

| Verdict | Finding |
|---|---|
| **FAIL (documented target)** | `prehistoric_melee attack` frame 02 has a detached 599 px component (3.94 % of the silhouette) at bbox `(191,177)-(219,207)`. The art bible target is ≤ 2 %; the implemented `silhouette_cohesion` gate allows a dominant component down to 0.9 and 20 % island frames, so the cycle passes. |
| **GATE WEAKER THAN DOC** | `ART_BIBLE.md` requires **min** consecutive IoU ≥ 0.40 for walk; `tests/phase03_qa.py` checks **mean** IoU ≥ 0.40. `prehistoric_melee walk` has min 0.3638 (project) / 0.383 (independent) and mean 0.5606, so it passes the implemented gate and fails the documented target. |
| **GATE WEAKER THAN DOC** | `outline_quality` checks only `ink_fraction >= 0.008`. It does not measure the 3–4 px contour, the 55 % dark-boundary band, or double lines. A frame with one dark speck passes. |
| **PASS (strong)** | Team identity is real and redundant: blue **disc** fill 0.782, orange **diamond** fill 0.501, 23 px badge at 32 % width / 21.5 % height, 100 % own-hue mass, 0 % cross-hue. CVD ΔE 96–141. |
| **PASS** | Palette ≤ 48 colours (41–48 measured), ground row spread 0 px in every cycle, idle IoU 0.98–0.99, walk height spread ≤ 0.058. |
| **ADVISORY** | `classical_spearman` head/foot mean colour distance is 9.1 (walk), the lowest on the roster; `medieval_crossbow` 6.0–6.4, `futuristic_heavy` 6.5. This is the "head reads as a boot" risk cue, not proof of a swap. |
| **ADVISORY** | `futuristic_heavy` head-band width is 1.19–1.20× the shoulder band; `prehistoric_ranged` 1.04–1.06. The band may contain the shoulder cannon/javelin fan. A human must look. |
| **ADVISORY** | Attack pose order cannot be certified by bbox width: 5 of 12 units peak outside frames 2–3. This is a method limit, not a failure. |
| **NOT VERIFIED** | Facing direction. The committed record is `NOT VERIFIED` and this audit does not invent a verdict. |
| **PASS/EDGE** | At 64 px, silhouette area 1299–1671 px (limit 350), ink 0.43–0.49, 9–10 luma levels. The body fill alone has only 1.9–2.8:1 contrast against the battlefield; the dark contour carries the edge (project edge contrast 56–67). The contour is load-bearing for readability. |

---

## 2. Method and measured properties

The probe decodes PNG (zlib + unfilter, 8-bit, non-interlaced), builds an alpha mask,
finds connected components (4-connectivity), and measures:

| Property | Why it matters | Confound |
|---|---|---|
| bbox, aspect, area, area fraction | framing, scale, silhouette mass | a raised weapon changes the bbox |
| ground row and spread | feet planted, no floating frames | none for this property |
| height / width sequence | cycle stability and death collapse | a bow/spear keeps height when the body is down |
| consecutive IoU (mean, min) | temporal continuity | a legitimate stride lowers it |
| connected components and detached area | weapon attachment, stray islands | anti-aliasing specks count as components |
| palette colours (alpha > 8) | palette lock | a team ring adds a colour |
| ink fraction (luma < 60) | contour weight, readability | includes dark cloth, not only contour |
| head-band / shoulder-band width | head-as-object risk | the band may include a cannon or javelin fan |
| head/foot mean colour distance | head/foot confusion risk | colour similarity is not a swap detector |
| leg-gap columns | legs readable separately | a long coat/skirt legitimately closes the gap |
| team-colour mass and badge geometry | team identity, CVD, shape | the ring is also team-coloured; separated by y |
| CVD simulation + ΔE + WCAG contrast | colour-vision accessibility | shape is the primary channel; colour is secondary |

All thresholds quoted from the project are from `docs/ART_BIBLE.md` and
`tests/phase03_qa.py`; they are not invented here.

---

## 3. Findings in detail

### 3.1 A detached weapon component that the gate passes

`assets/phase03/prehistoric_melee/attack/attack_02.png`:

| Component | Area | Share | BBox |
|---|---:|---:|---|
| body | 14,575 px | 95.99 % | (56,61)-(231,249) |
| **detached part** | **599 px** | **3.94 %** | **(191,177)-(219,207)** |
| specks | 7 + 1×4 px | 0.07 % | scattered |

The team variants in `game/assets/units/` carry the same defect: blue frame 02 measures
3.76 % detached (6 components), orange 3.78 % (6 components). It is not an artefact of the
untinted source frame; it is what the game loads.

The detached part is a 29×31 px mass at the lower right of the body, exactly where the
oversized club head sits during the impact pose. The most likely cause is a club head that
is not connected to the hand by a readable wrist/contour at this pose. This is the
`prehistoric_melee` club, the unit's one silhouette rule ("oversized club head breaks the
head line"). A detached head at the impact frame undermines precisely the rule.

The project's own gate records this frame as `islands: 1`, `dominant: 0.9622`,
`share: 0.2`, and **PASS**, because the implemented limit is `dominant >= 0.9` and
`share <= 0.2`. The art bible's target is `<= 2 %` detached area; 3.94 % is almost double.
The discrepancy is in the gate, not in the measurement.

**Recommendation:** re-roll or substitute the frame (the project's own repair rule,
D22/D34), or shorten the attack cycle. Do not hand-edit pixels. If the frame ships as
provisional, record this specific exception rather than claiming zero gate failures.

### 3.2 Mean IoU is not the documented min IoU

`docs/ART_BIBLE.md` section 2: "consecutive silhouette overlap | **min IoU** >= 0.40".
`tests/phase03_qa.py` line 46: `MIN_MEAN_IOU = 0.40`; the gate compares `mean_iou`. The
project report's `prehistoric_melee walk` entry is mean 0.5606, min 0.3638. The independent
probe measures mean 0.569, min 0.383 on its own alignment. Either number is below 0.40 at
the minimum.

This does not mean the walk is broken. It means the gate is weaker than the document, and
"zero FAIL" is a statement about the implemented threshold. The honest fix is one of:

1. change the document to "mean IoU >= 0.40" and record that as the decision; or
2. add a minimum-IoU gate with a per-cycle threshold, and re-roll the frames that fail.

Do not silently keep both statements.

### 3.3 The outline gate measures "some ink", not contour weight

`outline_quality` passes if `ink_fraction_min >= 0.008` (0.8 % of the silhouette). The art
bible's contour rule is much stronger: one constant 3–4 px contour at 192 px, a 55 % dark
boundary band, no double lines, no coloured outline. A frame with a single dark speck
passes the implemented gate.

The independent ink fraction (luma < 60) is 0.38–0.63, which is healthy, but it includes
all dark cloth and shadow. A boundary-band measurement (the share of the outer 2 px that is
contour-coloured) is the missing gate. The current `pipelines/phase021_refine.py` repaints
the outer 3 px, so the property is probably true; the gate just does not measure it.

### 3.4 Component fragmentation

The following frames have more than 10 connected components. Most are antialiasing or
weapon detail specks, and the detached area is below 2 %:

| Unit | Cycle | Frame | Components | Detached area |
|---|---|---:|---:|---:|
| medieval_archer | attack | 0 | 24 | 1.85 % |
| medieval_archer | attack | 4 | 15 | 0.50 % |
| medieval_crossbow | attack | 2 | 24 | 1.34 % |
| medieval_crossbow | walk | 0 | 17 | 0.50 % |
| medieval_crossbow | walk | 5 | 20 | 0.70 % |
| industrial_rifle | attack | 3 | 11 | 0.39 % |
| prehistoric_melee | walk | 2/3/5/7 | 11–17 | 0.06–0.10 % |

At 64 px most specks disappear. The risk is a weapon (bow, crossbow bolt, rifle) that is
visually attached but numerically fragmented, and a future frame with a larger fragment
that still passes the 10 % dominant limit. A component-count gate (e.g., ≤ 8 components
above 4 px) is cheap and would catch the next regression.

### 3.5 Head/foot colour similarity

The owner flagged `medieval_knight` and `classical_spearman` as "the head reads as a boot".
The independent mean-colour distance between the top 18 % and bottom 18 % of the silhouette
is:

| Unit | Walk | Idle | Interpretation |
|---|---:|---:|---|
| classical_spearman | 9.1 | 10.1 | lowest on the roster; still a risk |
| medieval_crossbow | 6.0 | 7.0 | low, but not previously flagged |
| futuristic_heavy | 6.5 | 5.6 | low; the exo-frame is monochrome |
| medieval_armored | 46.6 | 53.3 | good separation |
| medieval_knight | 57.8 | 74.6 | good separation after the revision |
| prehistoric_melee | 35.9 | 41.9 | moderate |

`medieval_knight` was repaired successfully by this cue. `classical_spearman` is still low:
the bronze helmet/crest and the leather boots are both warm brown at the ends of the
silhouette. The committed revision may not have changed the frames enough, or the colour
cue is confounded by the shield. This is `ADVISORY`: a low colour distance is not proof of
a swap, but it is exactly the property the owner saw. A human should look at the 64 px GIF
before calling the revision complete.

`medieval_crossbow` is also low and was not flagged; the same check should be applied.

### 3.6 Head-band width greater than shoulders

`futuristic_heavy` (walk) has a head-band width 1.20× the shoulder band; `prehistoric_ranged`
1.04–1.06. The probe's head band is the top 28 % of the bbox, which on these units contains
the shoulder cannon (heavy) and the javelin fan (ranged). The ratio is therefore **not** a
head-width measurement on those units. It is a warning that the top band is dominated by
equipment, which is a silhouette risk in itself: if the cannon or the javelin fan reads as
the head, the unit's silhouette rule is lost. A human look at the 64 px frame is required.
No machine verdict is claimed.

### 3.7 Attack pose order

Bbox width is a weak proxy for pose order; the impact is not always the widest frame
because a weapon can extend during recovery. The measured peak positions:

| Unit | Width sequence | Peak frame |
|---|---|---:|
| prehistoric_ranged | 177,159,176,169,168 | 0 |
| industrial_rifle | 157,185,182,173,178 | 1 |
| prehistoric_hunter | 120,132,123,116,92 | 1 |
| classical_spearman | 146,161,161,146,145 | 1 |
| futuristic_heavy | 150,156,171,169,132 | 2 |
| futuristic_scout | 143,157,165,152,141 | 2 |
| medieval_knight | 119,121,122,109,106 | 2 |
| industrial_grenadier | 135,133,142,143,130 | 3 |
| medieval_armored | 119,141,127,152,142 | 3 |
| medieval_archer | 126,133,124,129,136 | 4 |
| medieval_crossbow | 161,150,147,158,173 | 4 |
| prehistoric_melee | 143,176,176,174,196 | 4 |

Five of twelve peak outside frames 2–3. That is not a failure; it is evidence that the
existing gates cannot certify "the strike is the impact frame". A pose classifier or a
human flip-book is needed. The project's `reports/phase03_animation_attack.gif` is the right
review surface.

### 3.8 Team identity and colour-vision accessibility (positive)

The badge is deterministic and consistent across every unit and cycle:

| Team variant | Badge shape | Fill ratio (area / bbox) | Size | Position |
|---|---|---:|---:|---|
| blue | disc | 0.782 (min 0.781, max 0.791) | 23 px | 32 % width, 21.5 % height |
| orange | diamond | 0.501 (all 0.501) | 23 px | 32 % width, 21.5 % height |

The fill ratio is the geometric signature: a disc fills π/4 ≈ 0.785 of its bbox, a diamond
0.5. The shapes are not a colour-only cue. Every team frame measured 100 % own-hue mass and
0 % cross-hue mass (strict 38 RGB distance to the exact pipeline colours). The ground ring
is present as 1–2 px team-coloured rows at the feet.

Colour-vision simulation (Viénot matrices, sRGB→linear→sRGB, CIE76 ΔE):

| Palette | Normal | Protanopia | Deuteranopia | Tritanopia |
|---|---:|---:|---:|---:|
| Pipeline blue `#2460D6` / orange `#EE7A0E` | 136.5 | 124.8 | 140.6 | 96.1 |
| Godot `#2E6CD6` / `#E27422` | 122.6 | 114.4 | 126.9 | 96.3 |

All ΔE values are far above the "clearly different" threshold; the shapes survive even if
the hues collapse. This is the strongest accessibility result in the audit.

Contrast against the battlefield:

| Colour | vs sky `#1A1F2B` | vs ground `#2B2621` |
|---|---:|---:|
| pipeline blue | 2.92:1 | 2.65:1 |
| pipeline orange | 5.82:1 | 5.30:1 |
| Godot blue | 3.32:1 | 3.02:1 |
| Godot orange | 5.30:1 | 4.82:1 |

The pipeline blue badge is just below the 3:1 UI-shape target against the sky. The disc
shape and the ground ring carry the meaning, so this is not a failure, but a slightly
lighter blue or a dark outline on the badge would remove the edge case. The Godot palette
already clears 3:1.

### 3.9 In-game readability

The project's own 64 px gate passes every cycle: area 1299–1671 px (limit 350), ink
0.433–0.490, 9–10 luma levels (limit 4), mean edge contrast 56–67. The actual game renders
units at 108 px height (balance `unit_display_height`), which is less demanding than 64 px.
The independent body-fill contrast is only 1.9–2.8:1 against the sky/ground, so the **dark
contour** is what makes the unit read, not the fill colour. That is consistent with AE Heavy
Ink, but it means a high-contrast mode that thins or removes the contour would break
readability. Any accessibility option must preserve the contour.

### 3.10 Death cycles

All 12 end with a silhouette height at 0.60–0.77 of the standing frame, i.e. a visible
collapse. Four units have a first-frame rise of 1–5 px (≤ 2.6 %): `futuristic_scout`,
`medieval_knight`, `prehistoric_melee`, `prehistoric_ranged`. That is a pose anticipation,
not a reversal. `medieval_archer` ends at 0.77 because the longbow stays upright while the
body is down; the project's core-based gate is the right measurement for that unit. The
independent probe agrees with the reason for the gate, and does not claim a failure.

### 3.11 Facing direction

The committed `reports/phase03_qa.json` records `facing_direction: NOT VERIFIED` for all 27
measured cycles, with three attempted cues. The independent probe did not attempt a fourth;
the honest state is `NOT VERIFIED`, constrained at generation time and by a human look at
the 64 px GIF. No automated verdict is claimed here.

---

## 4. Per-unit worst values

`min IoU` is the minimum consecutive-frame IoU in the base cycle; `detached` is the maximum
detached area fraction in any frame; `head/foot` is the mean colour distance; `head/shoulder`
is the advisory band ratio.

| Unit | Walk mean / min IoU | Max detached | Head/foot (walk) | Head/shoulder (walk) |
|---|---:|---:|---:|---:|
| classical_spearman | 0.771 / 0.715 | 0.04 % | 9.1 | 0.64 |
| futuristic_heavy | 0.836 / 0.751 | 0.04 % | 6.5 | 1.20 |
| futuristic_scout | 0.625 / 0.425 | 0.04 % | 14.8 | 0.68 |
| industrial_grenadier | 0.702 / 0.509 | 0.04 % | 42.1 | 0.70 |
| industrial_rifle | 0.740 / 0.658 | 0.06 % | 51.5 | 0.48 |
| medieval_archer | 0.723 / 0.595 | 0.09 % | 34.9 | 0.76 |
| medieval_armored | 0.669 / 0.470 | 0.04 % | 46.6 | 0.60 |
| medieval_crossbow | 0.685 / 0.532 | 0.70 % | 6.0 | 0.73 |
| medieval_knight | 0.708 / 0.589 | 0.05 % | 57.8 | 0.77 |
| prehistoric_hunter | 0.829 / 0.679 | 0.03 % | 16.8 | 0.83 |
| prehistoric_melee | **0.569 / 0.383** | **4.01 % (attack)** | 35.9 | 0.73 |
| prehistoric_ranged | 0.785 / 0.719 | 0.03 % | 32.2 | 1.06 |

The table is not a ranking of quality. It is a map of where a human should look first:
`prehistoric_melee attack`, `prehistoric_melee walk`, `futuristic_scout walk`,
`medieval_crossbow` head/foot and fragments, `classical_spearman` head/foot.

---

## 5. What the existing gates miss

| Existing gate | What it measures | What it misses |
|---|---|---|
| `silhouette_cohesion` | dominant component ≥ 0.9, island frames ≤ 20 % | a 3.9 % detached club head passes; component count is not bounded |
| `temporal_continuity` | mean IoU ≥ 0.40 | documented min IoU ≥ 0.40; one bad pair is averaged away |
| `outline_quality` | any ink ≥ 0.8 % | contour width, dark-boundary share, double lines, colour fringe |
| `proportion_stability` | height spread | head/shoulder width, head/foot colour similarity, leg separation |
| `weapon_persistence` | bbox aspect/height/area spread | weapon identity; a differently shaped but similarly sized club passes |
| `ingame_readability_64px` | area, ink, luma levels, edge contrast | body-fill contrast, CVD simulation, grayscale legibility |
| `facing_direction` | three cues, NOT VERIFIED | any certificate; the record is honest about it |
| `palette_lock` | ≤ 48 colours | where the colours are; material segmentation |
| `leg_motion` | lower-third IoU | whether the legs read as two legs, not a skirt |

These are not arguments to weaken the gates. They are arguments to add the measurements
that the art bible already declares: min IoU, a 2 % detached-area limit, a contour
boundary band, a component count, a head/shoulder width check, and a CVD/contrast report.

---

## 6. CPU-only experiments recommended next

1. **Boundary-band contour share.** For each frame, take the outer 2 px of the alpha mask
   and compute the share of contour-coloured pixels (luma < 60, hue within the ink range).
   Target: ≥ 55 % (art bible). Effort: 1 hour; no new dependency.
2. **Component count gate.** Count connected components with area ≥ 4 px; target ≤ 8.
   Report the largest non-dominant component and its bbox. Effort: 1 hour.
3. **Head/foot confusion probe.** Segment the head band and the foot band by palette
   cluster, not mean colour; report the nearest-cluster distance and the shared-colour
   share. This is stronger than the mean and still CPU-only. Effort: 2 hours.
4. **Grayscale legibility.** Convert each 64 px frame to luminance and compute the contour
   contrast and the silhouette area at 3 luminance thresholds. This tests the "no colour"
   channel directly. Effort: 1 hour.
5. **Badge shape classifier.** The fill-ratio test already works (0.782 vs 0.501); add a
   Hu-moment check to catch a malformed diamond. Effort: 1 hour.
6. **Pose-order classifier.** A tiny nearest-neighbour on the 5 attack frames' silhouette
   centroids/limb bands, trained on the 12 accepted cycles, can flag a recovery frame that
   looks like a wind-up. This is a classifier, not a gate; report as advisory. Effort: 4–6
   hours.
7. **Frame-set diff.** Compare `assets/phase03` with `game/assets/units` by SHA-256 to
   prove the sync boundary was not bypassed. The manifest already samples hashes; a full
   diff is cheap. Effort: 30 minutes.

---

## 7. Limitations of this audit

- No human visual judgment; no claim that a frame looks good or bad.
- The head/shoulder band is confounded by tall weapons and shoulder cannons.
- Head/foot colour distance is a risk cue, not a swap detector.
- Bbox width is not a pose-order oracle.
- The probe supports 8-bit non-interlaced PNG only; every committed frame measured is
  8-bit, but a future 16-bit asset would be skipped, not silently measured.
- The probe counts anti-aliasing specks as components; the area fraction is the meaningful
  part, and the component count should be read with a minimum-area filter (recommended
  above).
- The audit does not verify animation timing, sound, UI or gameplay readability. Those are
  in `ACCEPTANCE_TESTS.md` and remain human/playtest work.
