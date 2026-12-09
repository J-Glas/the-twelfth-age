# Phase 06 — the delivered battlefield batch

What the external studio delivered, what had to be measured before it could ship, and what
the record now says. Every number here was produced by a script in this repository; none of it
is a claim about rendering, because no run in this project touches the renderer.

## 1. What arrived

`age-evolution-art/manifests/batch01_battlefields_READY.json`, ten files, validated against its
own promises before anything was staged:

| Check | Result |
|---|---|
| Ten assets named by the manifest, all present | PASS |
| Dimensions exactly 1280x720, as promised | PASS (10/10) |
| `field_<era>.png` opaque RGB, `mid_<era>.png` RGBA | PASS (10/10) |
| Declared ground line `ground_y = 580` | PASS — identical to `balance.json -> battlefield.ground_y` |

The last row is the one that mattered most: the brief asked for the combat lane on the same line
the rules use, and it is. A plate that had baked in a different ground line would have moved
every body off the floor, or forced the collision line to move to suit a picture.

## 2. Readability: the batch did not ship as delivered

A background is not judged by how it looks alone but by how a body reads against it. Measured as
mean luma separation between the era's own unit sprite (its opaque pixels) and the band of plate a
body stands in, the delivery was camouflage:

| Era | Unit luma | Plate band, as delivered | Separation | After the pass |
|---|---|---|---|---|
| stone | 90.5 | 73.0 | 17.6 | 29.4 (pull 0.31) |
| classical | 83.0 | 75.1 | **8.0** | 28.9 (pull 0.54) |
| medieval | 82.6 | 61.1 | 21.5 | 28.9 (pull 0.26) |
| industrial | 84.3 | 64.1 | 20.1 | 28.4 (pull 0.28) |
| futuristic | 69.4 | 54.9 | 14.6 | 28.6 (pull 0.62) |

`pipelines/phase06_prepare.py` pulls the stage toward one dark tone by the smallest weight that
reaches 28, per era, easing out from row 430 and reaching full strength where the ground band
starts. The sky and the midground above the stage are untouched: that is the picture, and the
units do not stand in it. An earlier attempt at a uniform heavy pull reached 34 but crushed the
lower third of every plate — the target was lowered to the smallest separation that reads rather
than paying for contrast with the art.

## 3. The ground is the plate's own material

Each era's ground band is cut from that plate's band below the ground line and mirror-halved, so
the tile's left column and right column are the same column of the source. Measured seam energy
`0.00` on all five; the previous pass needed a tone-match factor because its tile was unrelated
to its plate. The band is taken *before* the readability pass, because the floor is not what
stands behind a body.

## 4. The midground layers, repaired

The delivery keyed a white sky and left what the key did not reach — near-white pixels fully
enclosed by drawn content (inside arches, between buildings). Left in, they read as blown-out
holes against a dusk plate. Keyed out here: **87,220 px** across the set, 7.3% of the futuristic
layer and 3.3% of the industrial one. A gap now shows the plate behind it, which is what a
midground layer means.

They are then cropped to the 224 rows that are actually drawn (`MID_CROP_TOP = 340` to just past
the ground line; everything below is under the ground band anyway):

| | Before | After |
|---|---|---|
| Texture per era | 1280x720 RGBA (3.5 MB) | 1280x224 RGBA (1.1 MB) |
| Five layers | 17.7 MB | 5.5 MB |

12.2 MB of texture memory recovered, and the game asserts the crop
(`scene_smoke`: "the midground layer is the crop the renderer places") so a re-crop cannot slide
out of alignment silently.

## 5. The third depth

`battlefield_background.gd` gained one sprite between the plate and the ground band, placed with
the plate's own scale so the two stay registered at any window size, and sliding at `0.45` of the
shake between the plate's `0.25` and the ground's `0.6`. Two checks hold the layering: the child
order (plate, midground, ground) and the measured slide distances under one shake.

Nothing here is a rule: no hit box, radius, spawn or health pool reads any of it, and turning the
art off still leaves exactly the drawn field from before.

## 6. Provenance, and the one thing that is not mine to decide

The originals are committed under `assets/source/phase06/` because this delivery **cannot be
regenerated here** — its generator is a hosted service. `assets/phase06/phase06_manifest.json`
carries the studio, the generator as the delivery declares it, and every source hash;
`game/assets/art_manifest.json` records `phase` and `origin` per file.

That leaves an open owner decision, recorded as **OA-3** and **D73** rather than edited away:
`README.md` and `AGENTS.md` state that all art is original and generated locally with
Apache-2.0/MIT models. These five plates were not generated locally, so that sentence no longer
covers the battlefield. Rewriting it is a positioning and licensing statement, not a pipeline
detail, so it was left for the owner.

Every plate, ground band and midground layer remains **PROVISIONAL**. Nothing in this pass
approves art.

## 7. Verification

| Suite | Result |
|---|---|
| smoke | PASS — 662 checks (8 of them new for this batch) |
| assets | PASS — 476 checks |
| sim | PASS — 85 checks |
| balance | PASS — 328 checks |
| duel | PASS — 40 checks |
| perf | PASS — 14 checks |
| probe | PASS — 12 checks |
| acceptance | PASS — 44 checks |
| `sync_game_assets.py --check` | clean over 60 art files |
| `phase06_prepare.py` re-run | byte-identical output (idempotent) |

**Not verified, and not claimed:** the renderer. Every Godot run is headless (D67), so nothing
here is evidence that a window draws the field. `reports/phase06/*.png` are composites of the
shipped assets at the numbers the scripts draw with, and each sheet says so on itself. A windowed
playtest by the owner is still the only way to judge the futuristic field's readability.

## 8. Commit hygiene — what happened to this package's commit

Recorded because the history is misleading and rewriting it is not permitted:

This package was staged for its own commit. Before that commit landed, a second agent working in
the same working tree committed the shared index under its own message, so the phase 06 package
(the staged art, the prepare and evidence pipelines, the renderer changes, the sync rework, and
the `docs/` updates) is inside commit `9f3b248 feat(feel): a base that is losing smokes…`, whose
message describes only the base-smoke effect. That same commit legitimately contains that agent's
`battle.gd` and `balance.json` work.

No history rewrite, no amend of another agent's commit and no force-push was performed, because
all three are excluded by the workspace rules. The content is intact and the tree is green; only
the commit message does not describe everything it carries. A reader looking for this batch
should read this file and `9f3b248`, not the commit subject.
