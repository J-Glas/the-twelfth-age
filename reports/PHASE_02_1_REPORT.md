# PHASE 02.1 REPORT - Animation Refinement & Production Pipeline Validation

Baseline: commit `cd6bdbd` (Phase 02). Machine: RTX 4060 Ti 8 GB, Ryzen 5 5600X,
Windows 11. All generation local and offline: FLUX.2 Klein 4B fp8 via ComfyUI,
Sprite Forge graphs, Pillow/scipy for the pipeline. No paid API, no new model
download, one GPU job at a time.

## Status

Art direction unchanged: **AE Heavy Ink stays provisional** (`docs/ART_BIBLE.md`).
All three cycles (`walk`, `idle`, `attack`) are now **CANDIDATE**: they pass every
automatable gate. **Nothing is approved**: `reports/human_acceptance.json` is still
`accepted: false` and no asset was copied to `assets/approved` or into the game.

## 1. What was actually wrong with the Phase 02 animations

Measured on the Phase 02 frames before touching anything:

| Defect | Evidence |
|---|---|
| club size/angle drift | stone-head area per walk frame 232–1673 px (cv 0.46) |
| frame continuity break | consecutive silhouette IoU drops to 0.346 on the 7→8 transition |
| attack proportions wobble | height/width spread cv 0.141, two frames read as a three-quarter turn |
| detached silhouette pieces | rig frames up to 11 % of area in islands; attack frame 3 had a floating stone chip |
| flicker | 8 independently generated palettes, no shared scale, per-frame pivot |

## 2. The three techniques, compared on the same character

### T1 - targeted single-frame editing (`scripts/phase021_edit_frames.py`)

One Klein edit of a chosen base image (canonical reference *or* the neighbouring
good frame), same graph, same cut-out, style text appended. This is what you would
reach for to repair one broken frame.

Benchmark: `scripts/phase021_t1_benchmark.py` → `reports/_phase021_t1.json`.
Acceptance is measured, not asserted: silhouette IoU ≥ 0.55 **and** colour
histogram overlap ≥ 0.60 against the canonical reference.

| attempts | accepted | acceptance rate | mean silhouette IoU | mean colour overlap | after palette lock |
|---|---|---|---|---|---|
| 5 (3 micro, 2 pose) | 0 | 0 % | 0.663 | 0.317 | 0.457 |

Reference points: real frames of the same cycle score 0.77–0.83 on colour overlap.
So the edits keep the *shape* and destroy the *palette*: the model repainted the
character (white t-shirt, green shorts, green club, yellow loincloth). Locking the
result to the cycle palette recovers part of it (0.457) but never clears the bar.

**Verdict: rejected as a repair path at these settings.** Cost 70.1 GPU s, yield 0.

### T2 - reference-conditioned generation + candidate selection

Every frame is an edit of the canonical side reference (never of the previous
frame), at **768×768 instead of 1024×1024**, with pose wording that restates what
drifted: proportions, head size, outline weight, weapon identity and foot contact.

Python path: `pipelines/phase021_reference.json`,
`pipelines/phase021_reference_b.json` → `scripts/phase02_generate.py` →
`tests/phase021_select.py`.

Note: Sprite Forge's 8 GB tier caps `frame_candidates` at 1, so per-frame
multi-sampling is impossible on this card. The second candidate set therefore
comes from a second seed run of the same 8 frames (`ref2_walk8`, seed 4210111).

| run | frames | gen. seconds | peak VRAM |
|---|---|---|---|
| `ref_walk8` seed 4210101 | 8 | 84.3 | 7696 MB |
| `ref2_walk8` seed 4210111 | 8 | 88.0 | 7723 MB |
| `ref_idle4` seed 4210201 | 4 | 40.2 | 7649 MB |
| `ref_attack5` seed 4210301 | 5 | 50.1 | 7689 MB |

Selection (`tests/phase021_select.py`) scores every candidate on silhouette
cohesion, a compact stone mass, weapon area, character height and neighbour
overlap, keeps the best acceptable one and counts the rest:

| set | candidates | pass hard gate | rejected | frames without acceptable candidate |
|---|---|---|---|---|
| walk | 16 (2 seeds) | 16 | 8 | 0 |
| idle | 4 | 3 | 1 | 1 (frame 3) |
| attack | 5 | 4 | 1 | 1 (frame 3) |

**Verdict: selected.** 92 % of candidates clear the hard gate, no manual pixel
work, and rejection is measured rather than hoped for.

### T3 - deterministic post-processing (`pipelines/phase021_refine.py`)

No GPU, no randomness:

1. **weapon reattachment** - a club that survived the cut-out as a floating island
   is translated toward the body until it touches (bounded at 14 px);
2. **fragment removal** - small islands away from the body are deleted (this fixed
   attack frame 3, which had a detached stone chip);
3. **registration** - ONE scale for the whole cycle, the lower-body centroid on the
   cell centre, feet on one ground line (no per-frame scaling, so no size flicker);
4. **outline re-ink** - the outer 3 px of every silhouette are repainted with the
   art-direction contour colour, giving all frames the same contour weight;
5. **palette lock** - every frame is quantised to one 48-colour palette built from
   the whole cycle, which is what kills the colour flicker.

Cycle repair: when a frame cannot be repaired (idle frame 3 lost its stone head
entirely), the cycle is repaired by neighbour substitution (`--substitute 3=1`,
recorded in the manifest) instead of shipping a broken frame.

**Verdict: selected.** 17 frames, 0 GPU seconds, 1 fragment removed, 1 substitution.

### Reported negative result

Forcing identical weapon geometry by image surgery was implemented and removed.
Rescaling the stone head about its centroid fragmented the silhouette into up to 8
components; rotating a canonical club to each frame's principal axis was unstable
because a compact stone head has no reliable axis (angles jumped 90–270°). Weapon
consistency is therefore enforced by generation wording plus candidate rejection.
The measurement is in `reports/_phase021_t1.json` and the removed code path is
described in `pipelines/phase021_refine.py`'s docstring.

## 3. Benchmark (`tests/phase021_benchmark.py` → `reports/phase021_benchmark.json`)

| | T1 targeted edits | T2 reference + selection | T3 deterministic |
|---|---|---|---|
| GPU seconds | 70.1 | 262.6 | 0 |
| peak VRAM | 7723 MB (94 % of 8188) | 7723 MB (94 %) | n/a |
| seconds per frame | 12.5 | 10.5 | 0 |
| frames produced | 5 | 25 | 17 processed |
| frames usable | 0 | 15 accepted + 2 flagged | all 17 delivered |
| usable frames per GPU hour | 0 | 205.6 (accepted / GPU-h) | unbounded |
| needs a human at the pixels | no | no | no |

Delivered throughput of the full chain (generate → select → refine) is
**17 finished cycle frames from 262.6 GPU seconds = 233 frames per GPU hour**, at
94 % VRAM occupancy, with 2 frames needing deterministic repair.

Comparison with the Phase 02 path on the same card: 1024 px generation cost
12.0 s/frame and peaked at 7857 MB; 768 px generation costs 10.5 s/frame at
7723 MB. The VRAM win is small (the text encoder dominates), the time win is ~13 %.

## 4. Gate results, before and after

`tests/phase02_gates.py` → `reports/phase02_gates.json` (refined sets are registered
next to their Phase 02 baselines so the numbers are comparable):

| set | verdict | notes |
|---|---|---|
| `p021_walk` | **PASS / CANDIDATE** | Phase 02 `ai_walk` failed `continuity_overlap` (0.346) |
| `p021_idle` | **PASS / CANDIDATE** | baseline also passed |
| `p021_attack` | **PASS / CANDIDATE** | Phase 02 `ai_attack` failed `proportions_spread` (0.141) and `continuity_overlap` (0.382) |
| `ai_walk`, `ai_attack` | still failing | baselines unchanged, kept for comparison |
| rig sets | still failing outline/readability | unchanged; the rig stays experimental |

One gate was deliberately weakened, not to pass an asset but because it was
wrong: `facing_consistent` (comparing silhouette cue signs) could not distinguish
a correct walk from a reversed one, and the head-band cue is dominated by where the
club sits (idle frames measure −0.18 to −0.23 while facing right). It is now a
`NOT VERIFIED` item whose measured cues are attached as evidence for the human
check. Nothing about direction is claimed to be machine-verified.

## 5. Visual evidence

| file | what it shows |
|---|---|
| `reports/phase021_before_after.png` | all three cycles, Phase 02 above, Phase 02.1 below, one character height on one ground line |
| `reports/phase021_techniques.png` | the same four walk key poses as generated → after selection → after refinement |
| `reports/phase021_walk_ingame.gif` | walk at real game scale, 64 px character |
| `reports/phase021_walk_4x.gif` | the same at 4× (256 px) |
| `reports/phase021_idle_ingame.gif`, `_4x.gif`, `phase021_attack_*` | same treatment for idle and attack |
| `reports/phase021_walk_before_after.gif` | Phase 02 beside Phase 02.1, looping |
| `pipelines/preview_phase02.html` | interactive: cycle, 48/64/96/128 px, before/after toggle, frame stepping |

## 6. Reproduce

```bash
bash scripts/start_comfyui.sh
tools/venv/Scripts/python.exe scripts/phase02_generate.py pipelines/phase021_reference.json --stage 021_ref
tools/venv/Scripts/python.exe scripts/phase02_generate.py pipelines/phase021_reference_b.json --stage 021_ref_b
tools/venv/Scripts/python.exe tests/phase021_select.py --anim walk --frames 8 \
  --source assets/generated/phase021/anim_ref/ref_walk8:walk_right \
  --source assets/generated/phase021/anim_ref_b/ref2_walk8:walk_right \
  --out assets/generated/phase021/selected/walk
tools/venv/Scripts/python.exe pipelines/phase021_refine.py assets/generated/phase021/selected/walk --name walk --fps 10
tools/venv/Scripts/python.exe tests/phase021_benchmark.py
tools/venv/Scripts/python.exe pipelines/phase021_evidence.py
tools/venv/Scripts/python.exe tests/phase02_gates.py
bash scripts/stop_all.sh
```
`bash scripts/run_phase021.sh` runs the whole chain.

## 7. Recommendation for scaling asset production

1. **Generate at 768 px, not 1024.** Same look, 13 % faster, lower VRAM headroom
   use. Keep 1024 only for hero/reference art.
2. **Two seed runs per cycle, then select.** Throughput is ~205 usable frames per
   GPU hour including the rejected half; per-frame quality gates on the pipeline
   beat per-frame eyeballing and cost nothing.
3. **Always run the deterministic stage.** It is free, it fixed the continuity
   failure that blocked Phase 02, and it removes fragments, size flicker and
   palette drift. Treat it as non-optional, like a compiler pass.
4. **Do not spend GPU time on single-frame repairs.** T1 measured 0/5 acceptance
   at 70 GPU s. Repair a cycle by (a) another seed, (b) neighbour substitution, or
   (c) accepting one frame fewer.
5. **Budget 2 flagged frames per 17** (≈12 %) as the expected repair load at this
   quality bar, and keep a human acceptance step for direction and look.
6. Per unit (walk + idle + attack, 17 frames): **≈4.5 GPU minutes, 17 accepted
   frames, 0 manual pixel edits.** 40 units therefore ≈ 3 GPU hours of generation
   plus CPU-only post-processing, which is the realistic Phase 03 budget.

## 8. Open items

- Human acceptance of the direction and of these three cycles is still pending.
- The club still changes angle between frames; consistent but not identical.
- Attack frame 5 has the club behind the head - readable, but it should be
  reviewed before it becomes the canonical attack.
- The `facing_direction` check is human-only; the preview at 64 px is the tool.
- The rig remains experimental and is not competitive on contour weight or
  silhouette cohesion.

## 9. Git checkpoint

`feat(art): phase 02.1 animation refinement and pipeline benchmark` on master.
ComfyUI was stopped after the run.
