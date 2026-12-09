# PHASE 03 REVISION REPORT — anatomy repair and the era-scaled beard rule

Run: 2026-12-09 08:30–11:00 (local), unattended. Baseline commit: `a15274f`.
Scope: the two units the owner sent back, plus the new beard art-direction rule
across every prehistoric and medieval unit.

`assets/approved/` and `game/` are untouched. Nothing in this run is approved: the
two repaired units are `REVISED_PENDING_REVIEW` and their cycles are `PENDING` in
`reports/human_acceptance_phase03.json`.

## 1. The two defects: cause, not symptom

Both were reported as "head and legs are swapped / structurally incorrect". Neither
was a frame-ordering, atlas or refiner bug — the frames were upright and in the
right order, and every atlas pivot was correct. The drawings were wrong, and every
cycle inherited them because **all five cycles are conditioned on one reference
drawing**.

| | `medieval_knight` | `classical_spearman` |
|---|---|---|
| What the owner saw | the head read as a boot, the legs vanished | the crest read as horns, the legs as arms |
| What was actually drawn | a bascinet with a "pointed snout" plus two tan jaw flaps at the sides of the head, and a tassets skirt over the thighs. The sabatons used the same tan as the flaps, so at 64–128 px head and feet became the same object | a crest that split into two spikes above the helmet while the shield hung over the hips, hiding the legs |
| Diagnosis | **bad source generation at the reference stage** | same |
| Why no gate caught it | every Phase 03 gate measures consistency *within* a cycle: height spread, aspect spread, ink, cohesion, palette, ground line, 64 px survival. None of them looks at what the head carries | same |
| Fix | reference regenerated from a narrow open-faced bascinet with the visor raised, a visible bearded profile face, tassets ending above the knee and dark leather boots | reference regenerated with exactly one unbroken crest, a visible beard and a shield held at chest height clear of the knees |
| Cost | 2 reference jobs + 11 cycle jobs | 2 reference jobs + 11 cycle jobs |

Repairing the reference regenerates every cycle at once. Per-frame repair stays out
of the pipeline: Phase 02.1 measured 0/5 acceptance for targeted edits (D22/D34).

The structural rules are now restated in the specs, so they are in every frame
prompt rather than hoped for: *head narrower than the shoulders*, *no horn, no ear
flap and no snout sticking out sideways from the head*, *the skirt ends above the
knee and both legs stay visible*, *the shield never covers the legs*, *one single
unbroken crest*.

## 2. The beard rule

Declared once in `units/templates/beards.json` and restated by the driver
(`beard_clause`) in the reference prompt **and** in every frame instruction, the same
way the weapon-hold and offhand clauses work:

| Era | Wording | Rank |
|---|---|---|
| stone age / prehistoric | very long, thick, shaggy, ears to chest, bushy and unkempt | 3 (longest) |
| classical | short cropped beard along the jawline, clearly shorter than prehistoric | 2 |
| medieval | short, neatly trimmed, square-cut, groomed, close to the face | 1 (shortest) |
| industrial / futuristic | none | — |

Eight units opted in: `prehistoric_melee`, `prehistoric_ranged`,
`prehistoric_hunter` (stone age), `classical_spearman` (classical — extended to
classical because it improves continuity and it was being regenerated anyway) and
`medieval_archer`, `medieval_armored`, `medieval_crossbow`, `medieval_knight`.

A beard needs an open face, so two medieval specs changed their helmet:
`medieval_armored` from a great helm with an eye slit to a round helmet with a nasal
guard, `medieval_knight` from a closed visored bascinet to the same helmet with the
visor raised. The hoods of `medieval_archer` and `prehistoric_hunter` are now worn
back off the face.

Industrial and futuristic units were deliberately left alone: the rule asks for
prehistoric and medieval at minimum, and a beard on a sealed exo-suit helmet would
be a defect, not a style.

## 3. Two further defects found in the audit, and repaired

Both are outside the two units the owner named, and both were found by measurement.

| Defect | Evidence | Fix |
|---|---|---|
| **Cross-cycle scale drift.** The refiner normalises each cycle's *median* frame to 192 px. A death cycle's median frame is not a standing frame, so its standing frames came out up to **1.31× too large** against the other four cycles of the same unit (`futuristic_scout`: death median 176 px vs idle 230 px). The character visibly grew as it died | measured medians per cycle for all 12 units | `pipelines/phase021_refine.py --scale-from DIR`; death cycles are now refined with the walk cycle's scale. `scripts/run_phase03.sh` passes it automatically |
| **The review sheet inflated the collapse.** `reports/phase03_cycles_<unit>.png` normalised *every frame* of a cycle to a fixed display height, so the shortest silhouette in a death sequence was blown up — the review surface invented a defect of its own and hid the real collapse | side-by-side sheets before/after | one scale per cycle, pasted on a shared ground line; header now says "one scale per cycle" |

The second one matters for trust: the sheet is what a reviewer judges the asset on,
so the sheet may not distort scale.

## 4. Two gate failures found on the regenerated cycles, and how they were fixed

The first pass of the beard regeneration produced two `weapon_persistence`
failures. The gate was right in both cases, and neither was fixed by loosening it.

| Cycle | Measurement | What the frames showed | Resolution |
|---|---|---|---|
| `medieval_archer walk` | aspect spread 0.352 vs 0.30 limit | the longbow tilted from vertical to ~45° in frames 6–8 of the walk while the arm swung | seed count 2 → 4 (attempts 3 and 4); the fourth seed's frames hold the bow vertical — now PASS |
| `prehistoric_hunter attack` | aspect spread 0.382 vs 0.35 limit | the sling swung from behind the head to in front and then disappeared behind the body in the last frame | seed count 2 → 4; now PASS |

No threshold was touched. The seed counts are recorded in the specs, so a
reproduction uses four attempts, not two.

## 5. Result

| Gate | Result across 12 units / 60 cycles |
|---|---|
| ground_alignment, silhouette_cohesion, temporal_continuity, outline_quality, ingame_readability_64px, palette_lock, leg_motion, death_collapse | **PASS 60/60** (death_collapse 12/12) |
| proportion_stability | PASS 48, not applicable 12 (death) |
| weapon_persistence | **PASS 46, FAIL 0** (12 not applicable) |
| facing_direction | **NOT VERIFIED 60** — unchanged, D33; a human judges the 64 px GIF |
| `open_face` (new, `tests/phase03_anatomy.py`) | **PASS** for all 8 units that declare an open face, 288 frames |

Style consistency: character height 192 px everywhere (spread 0 px), palette
44–48 colours per cycle, ground-line spread 0 px, ink-fraction max/min 1.78.

Cost: the current roster is 142 jobs, 8266 s of wall time, 2.30 GPU hours, 598
candidates evaluated and 310 rejected (51.8 %), 288 accepted frames, peak VRAM
7902 MB of 8188 MB, median 7698 MB. This run regenerated 8 units' references and
cycles plus three re-rolls; the rest of the roster was only re-refined (CPU).

## 6. What was deliberately not done

- **No silhouette gate for "reads as anatomy".** It is not honestly measurable:
  the head/foot band width ratio swings 0.4–3.2 *within* cycles of units nobody
  complained about (a weapon or a stride moves the band edges), and the head/foot
  palette overlap ranks two accepted units above the two flagged ones. The numbers
  are recorded in `reports/phase03_anatomy.json` and the property stays
  **NOT VERIFIED**, with the reviewer as the judge.
- **Beard length is not gated.** The jaw-band hair share is recorded per era
  (classical 0.285, medieval 0.125, stone age 0.035) and the measured order is the
  *opposite* of the art direction — which is itself informative: a long beard puts
  its mass **below** the jaw band, in the chest band, so the narrow jaw measurement
  falls exactly where the beard is longest. The visual review (contact sheet and
  per-unit sheets) shows the intended ordering. Recorded as NOT VERIFIED rather than
  rounded up into a pass.
- **`assets/approved/` untouched, `game/` untouched.** Nothing was promoted.
- **No history rewrite, no force-push.** The two repaired units' old frames are
  still in Git history; the new ones are a new commit.

## 7. Files that changed

```
units/templates/beards.json                     new  era -> beard wording
units/specs*/…                                 8 specs: beard/face flags, knight + spearman re-specified, two seed bumps
scripts/phase03_produce.py                     beard clause, ref prompt, reference pin
pipelines/ae_metrics.py                        anatomy bands, band colour overlap, eye blobs
pipelines/phase021_refine.py                   --scale-from
pipelines/phase03_evidence.py                  one scale per cycle, revision badges and notes, acceptance merge
pipelines/phase03_revisions.json               new  the three revision runs
tests/phase03_anatomy.py                       new  anatomy probe (one gate, three reported measurements)
scripts/run_phase03.sh                          anatomy step, death scale
assets/phase03/**                              regenerated frames, atlases, sheets, GIFs, team variants
reports/phase03_qa.json                        re-derived from the committed PNGs
reports/phase03_anatomy.json                   new
reports/phase03_cycles_*.png, phase03_teams_*.gif, phase03_cross_archetype.png, acceptance_phase03.html, gallery.html
docs/ART_BIBLE.md, docs/DECISIONS.md (D42–D45), docs/CONTEXT_HANDOVER.md
```

## 8. Recommended next steps

1. Review the two repaired units in `reports/acceptance_phase03.html`
   (`medieval_knight`, `classical_spearman`) and set their verdicts.
2. Look at the beard rule at 64 px across the three early ages in
   `reports/phase03_cross_archetype.png` and decide whether the classical beard
   stays.
3. `facing_direction` still has no automated verdict and will not get one from
   silhouette statistics; the 64 px GIFs are the evidence.
4. The next production step is buildings and turrets at unit quality. The 14
   candidates in `assets/phase04/` are exploration, not height-normalised the way
   characters are; they need their own footprint and anchor rules before they can be
   used in a scene. A second declarative batch
   (`pipelines/phase04_props_b.json`: classical, industrial and futuristic structures,
   three more turrets, three more tiles, four scenery pieces) is written but was
   **not** generated in this run - the run switched to the repository setup task
   before it started. It runs with
   `scripts/phase02_generate.py pipelines/phase04_props_b.json` followed by
   `pipelines/phase04_props.py`.
