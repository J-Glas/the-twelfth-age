# Structure import evaluation — Antigravity batch 02, 2026-12-10

**Verdict: nothing from batch 02 is integrated. One asset of ten passes this game's
structure contract, and shipping it alone would put a second art pass into one era.**
The batch is technically ready (`technical_validation: PASS`, all ten files exist, all
sha256 match, all are RGBA with a transparent background) and that claim is true and
insufficient — exactly the distinction `docs/DEFINITION_OF_DONE.md` makes between a green
checker and an accepted result.

Evidence: `reports/structure_import_batch02_structures.json` (the batch) and
`reports/structure_import_shipped.json` (what the tree ships today), both produced by
`tests/structure_import_check.py`.

## What the check measures

Every rule is one the game already relies on, from `game/scripts/battle.gd:
_add_structure_art`, which fits a texture into the era's declared footprint by the smaller
of the two ratios:

    scale = min(declared_height / texture_height, declared_width / texture_width)

A drawing wider than its box fills the width and comes out short. The check therefore
reports the drawn size, the share of the declared box height it fills, whether the
silhouette is bottom-flush on the last row, how many detached components it carries, and —
for the reviewer, not for a gate — the ink share at the size the building is really drawn
at.

## The batch, measured

| asset | texture | declared box | drawn | fills | components | verdict |
|---|---|---|---|---|---|---|
| turret_medieval | 118×218 | 66×118 | 63.9×118.0 | 100.0 % | 1 | **PASS** |
| base_medieval | 296×362 | 168×236 | 168.0×205.5 | 87.1 % | 1 | FAIL (box) |
| turret_stone | 188×218 | 62×104 | 62.0×71.9 | 69.1 % | 1 | FAIL (box) |
| turret_classical | 212×218 | 72×112 | 72.0×74.0 | 66.1 % | 1 | FAIL (box) |
| turret_futuristic | 220×153 | 92×122 | 92.0×64.0 | 52.4 % | 1 | FAIL (box) |
| base_classical | 364×247 | 160×224 | 160.0×108.6 | 48.5 % | 1 | FAIL (box) |
| base_industrial | 364×239 | 176×240 | 176.0×115.6 | 48.1 % | **5** | FAIL (box, detached parts) |
| base_stone | 364×220 | 150×210 | 150.0×90.7 | 43.2 % | 1 | FAIL (box) |
| turret_industrial | 220×101 | 96×110 | 96.0×**44.1** | 40.1 % | 1 | FAIL (box) |
| base_futuristic | 364×178 | 172×244 | 172.0×84.1 | 34.5 % | 1 | FAIL (box) |

The cause is in the artwork, not the footprint: nine of ten files were produced inside a
generic 360×360 (bases) or 216×216 (turrets) box, so a wide building was never reconciled
with a tall slot. The footprint the game uses is unchanged and is the same one the shipped
art fits.

## What the tree ships today, measured by the same rules

| asset | drawn | fills | verdict |
|---|---|---|---|
| base_medieval | 156.0×236.0 | 100.0 % | **PASS** |
| base_industrial | 176.0×187.0 | 77.9 % | FAIL |
| base_futuristic | 172.0×188.0 | 77.0 % | FAIL |
| turret_medieval | 66.0×105.0 | 89.0 % | FAIL |
| turret_classical | 72.0×75.0 | 67.0 % | FAIL |
| base_stone | 150.0×130.0 | 61.9 % | FAIL |
| turret_stone | 62.0×63.0 | 60.6 % | FAIL (one 1 px stray pixel) |
| base_classical | 160.0×131.0 | 58.5 % | FAIL |
| turret_industrial | 96.0×61.0 | 55.5 % | FAIL |
| turret_futuristic | 92.0×62.0 | 50.8 % | FAIL |

The shipped art has the same weakness, which is why this is recorded as a gap in the tree
rather than as a reason to reject a supplier: nine of ten eras have a building drawn well
short of the box the rules reserve for it. That is a production-art finding, not a code
defect — the code is doing exactly what it declares.

## Why the medieval pair is not shipped alone

It is the one candidate that measures well (`turret_medieval` fully, `base_medieval` at
87 %), and it is still the wrong move today:

- it is a **replacement**, not a fill: all ten batch files differ from the shipped
  provisional art by sha256, so the era's provisional art would change for a third
  provisional art;
- it changes the medieval base from 156×236 to 168×205.5 — **12.9 % shorter** — so it is a
  sidegrade in size and a change of art pass;
- measured on the delivered files, the medieval base carries 16 829 unique colours and a
  0.32 ink share against 5 147–9 388 colours and 0.45–0.84 ink for the four eras it would
  stand beside: it is a smoother, lighter drawing than the family around it;
- it would be the only era on batch 02 while the other four stay on phase05, and the two
  are different generators with different cutout paths.

The batch's own replacement spec (`batch02b_structures_orthographic_refinement_spec.json`,
priority 0) regenerates eight of the ten at a tall aspect and marks the medieval pair
`preserve_existing`. That is the right sequencing: **ship the refined batch and medieval
together, or neither.** Antigravity owns that production.

## Paperwork defects found in the batch (for Antigravity, not for this repository)

1. `target_gameplay_footprint` is 140×180 for bases and 76×108 for turrets, which matches
   no era (the real slots are 150×210 … 172×244 and 62×104 … 96×122), and it is never
   applied: the processor fits to 360/216 boxes.
2. The batch's own size screen is applied to bases only, so `turret_industrial` is
   `passed: true` at 0.41× unit height by construction.
3. `batch02b`'s acceptance criteria contradict its own targets: every item asks
   `min_vs_unit_height_ratio: 1.65` while its turret targets are 0.96–1.13, so all five
   turrets — including the preserved `turret_medieval` — would fail their own criterion;
   and `turret_industrial`'s target aspect 0.873 exceeds its own
   `max_aspect_ratio_w_over_h: 0.85`.
4. `luma_diff` and `contrast_ratio` are null in the READY manifest while the batch's own
   QA report holds real values, so the readability evidence is dropped from the artefact an
   integrator reads.
5. `base_industrial` carries five components (52 203 / 59 / 50 / 8 / 7 px). The batch calls
   the two largest "intentional detached smoke"; the art bible's declared-exception
   mechanism allows exactly one detached component and only for a muzzle flash (D72), and
   `batch02b` correctly tightens its own rule to `max_detached_fragments: 0`.

## What this pass changed in the game

Measuring where a shorter drawing leaves the overlay and the smoke exposed a real defect,
independent of which batch ships: the wear marks and the plume were anchored to the declared
box, and the wear was drawn behind the art. Both are fixed and held by six checks (D76,
`game/scripts/battle.gd: _structure_drawn_height`, `_damage_overlay`).

## Limits of this report

Every number here is a measurement of files. Nothing in it is a judgement of how a building
looks: `subjective_visual_approval` remains `PENDING_HUMAN_REVIEW` for the batch, and the
shipped art remains `PROVISIONAL`. No file from either batch was copied, and no footprint,
hit box, ground line or depth order was changed to make a drawing fit.
