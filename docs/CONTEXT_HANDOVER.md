# CONTEXT HANDOVER - Age Evolution

Read this first in a new session, then `docs/ART_BIBLE.md` (visual law),
`reports/PHASE_03_REPORT.md` (what Phase 03 concluded) and
`docs/ASSET_PIPELINE.md` section 8 (how a unit is produced).

## Where the project stands

Phase 01 built the isolated toolchain and a first asset; its art failed review.
Phase 02 ran art-direction and animation R&D. Phase 02.1 made the three original
cycles pass every automatable gate. Phase 03 proved the direction scales: six
archetypes x five cycles, produced from a declarative unit specification, with
automated gates and a measured cost model. **Nothing is approved art.** The
art direction itself is owner-accepted (`reports/human_acceptance.json`), the
Phase 03 candidates were reviewed by the owner and accepted, with two exceptions:
`medieval_knight` and `classical_spearman` came back for a structural repair
(`reports/human_acceptance_phase03.json` -> `revisions`, status
`REVISED_PENDING_REVIEW`). The repaired units plus the era-scaled beard rule are
described in `reports/PHASE03_REVISION_REPORT.md`; `assets/approved/` and the game
are still untouched.

What that means in practice:

- The direction (AE Heavy Ink) and the frame-animation technique are decided.
- Which of the 30 Phase 03 cycles a human will ship is not decided.
- `facing_direction` has no automated verdict and will not get one from outline
  statistics; a human must look at the 64 px GIF in
  `reports/acceptance_phase03.html`.
- Do not wire any Phase 03 asset into `game/` before that file says ACCEPTED, and
  not before the two `REVISED_PENDING_REVIEW` units are looked at again.
- A beard is an age marker and lives in `units/templates/beards.json` (stone age >
  classical > medieval); a unit opts in with `"beard": true`. A bearded unit needs
  an open face, so a closed visor and a beard are mutually exclusive.
- The head is the fragile part of a silhouette: tan jaw flaps on both sides of the
  helmet and a skirt over the thighs is what made `medieval_knight` read as a
  boot-and-legs swap. Head narrower than the shoulders, nothing sideways on the
  helmet, skirt above the knee, shield above the knee.

Current default pipeline for a unit: declare it in `units/specs/<id>.json`, run
`scripts/phase03_produce.py`, then `bash scripts/run_phase03.sh`
(select -> refine -> deterministic idle -> team variants -> QA -> evidence).

## Verified environment (2026-12-08)

- Windows 11 Pro 10.0.26300, Ryzen 5 5600X, 32 GB RAM
- NVIDIA RTX 4060 Ti 8 GB, driver 621.47, ~590 GB free on C:
- Git 2.56.1, system Python 3.15.2
- Peak measured VRAM during Phase 02: 7857 MB of 8188 MB (96 %)
- One GPU job at a time; every run in this phase was sequential

## What is installed (all under tools/, pinned in docs/DEPENDENCIES.md)

- `tools/godot/Godot_v4.7.2-stable_win64.exe` (+ `_console.exe` for headless output)
- `tools/comfyui` - ComfyUI v0.47.5, venv on project CPython 3.12.16, torch 2.9.1+cu128
- `tools/sprite-forge` - commit 3a398aa, MIT
- `tools/venv` - Pillow, numpy, scipy, requests

## Key commands

```bash
bash scripts/start_comfyui.sh                      # ComfyUI on 127.0.0.1:8188
tools/venv/Scripts/python.exe tools/sprite-forge/forge.py doctor

# rebuild every Phase 02 artefact (~6 min GPU, sequential)
bash scripts/run_phase02.sh
# rebuild every Phase 02.1 artefact (~5 min GPU, sequential)
bash scripts/run_phase021.sh

# Phase 03: generate one unit / all units, then post-process + gate + evidence
tools/venv/Scripts/python.exe scripts/phase03_produce.py --only medieval_archer/walk
tools/venv/Scripts/python.exe scripts/phase03_produce.py --specs-dir units/specs_ext
bash scripts/run_phase03.sh
tools/venv/Scripts/python.exe tests/phase03_stress.py     # resume/cache proof (uses the GPU)
tools/venv/Scripts/python.exe tests/phase03_perf.py       # cell/steps benchmark (uses the GPU)

# single stages
tools/venv/Scripts/python.exe scripts/phase02_generate.py pipelines/phase02_walk8.json
tools/venv/Scripts/python.exe pipelines/phase02_anim.py <frame_dir> --name walk8 --target-height 192 --fps 10
tools/venv/Scripts/python.exe pipelines/phase02_rig.py
tools/venv/Scripts/python.exe pipelines/phase02_report.py
tools/venv/Scripts/python.exe tests/phase02_gates.py

# previews
start pipelines/preview_phase02.html
tools/godot/Godot_v4.7.2-stable_win64.exe --path game res://scenes/phase02_preview.tscn
```

Godot must import new PNGs before a headless run can load them:
`godot --path game --headless --import`.

## Project config

- `spriteforge.json` - project style string, output dirs, profile params
- `spriteforge_styles/ae_*.json` - the three Phase 02 style presets (win over
  Sprite Forge's own presets)
- `pipelines/phase02_*.json` - complete job records (prompt, preset, seed, params)
- `game/data/rigs/` - rig definition, presets, part metadata

## Phase 03 facts worth not re-learning

- An idle cannot be generated frame by frame: four independent idle frames overlap
  0.55-0.97 depending on the unit, with the weapon changing angle and sometimes
  doubling. `pipelines/phase03_idle.py` takes one accepted drawing and scales it by
  at most 0.7 % about the ground anchor; overlap 0.98-0.99, no GPU cost.
- Every frame instruction needs a weapon-hold sentence; the pose text only
  describes the body. A hold that names the wrong carry position produces a second
  weapon (measured: two plasma cannons, one on the shoulder and one on the ground).
- Offhand equipment has to be restated too, or it appears in 3 of 8 walk frames
  (measured on `medieval_armored`, fixed by `offhand_clause`).
- A death is a sequence: select it per seed run, not per frame, and measure the
  **body core** (silhouette opened with a 4 px disc) - a longbow keeps the
  silhouette tall while the character is already lying down.
- `--force` only bypasses this project's state file; Sprite Forge has its own
  manifest cache, so a real regeneration needs `--regen` (which appends `--force`
  to the forge call). This matters when testing resumability.
- The state file is written atomically; before that fix a concurrent reader could
  parse a half-written JSON.
- The automatic reference score does not see the one-eye side-elevation rule: it
  picked a two-eyed three-quarter head over a true profile for `medieval_knight`
  and `medieval_crossbow`. Pin the candidate in the spec (`"reference": "a"`) when
  that happens; the state keeps both the pin and the automatic choice.
- What the owner sees as "head and legs swapped" is not detectable by silhouette
  statistics (measured: the head/foot band ratio swings 0.4-3.2 within cycles of
  accepted units). `tests/phase03_anatomy.py` gates only the declared open face
  and records the rest as NOT VERIFIED.

## Hard-won facts

- Sprite Forge's 8 GB tier caps `frame_candidates` at 1: extra candidates for one
  frame come from a second seed run, not from one run with more samples.
- Targeted single-frame editing repaints the character (measured 0/5 acceptance,
  colour overlap 0.317 vs 0.78 for real frames). Do not use it to repair a cycle.
- Rescaling or rotating the club blob to force identical weapon geometry fragments
  the silhouette. Enforce weapon consistency with wording and rejection instead.
- The deterministic pass is cheap and load-bearing: it is what fixed the frame
  continuity failure Phase 02 shipped.

- The `character` profile defaults to `view: "front view, facing the viewer"`.
  Override it or you get a front-facing "side" reference.
- Text-to-image will not reliably produce a true side elevation. Use the
  `turnaround` profile (`directions=4, mirror=true`) as an edit of the reference.
- Prompting "muscular warrior arm" gets you an arm with an eye. Describe limbs as
  anatomy, not as characters: "a body part only, no head, no face, no eyes".
- The pixel-art LoRA only engages for sheet profiles with `pixel_grid` set; the
  character/animation runs in this project never touch it.
- `Bone2D.rest` must be assigned after position/rotation, and Godot warns
  "No Bone2D children" for leaf bones - harmless.
- Godot logs `Cannot instantiate RenderingDevice-based renderer ... 'compatibility'`
  and silently runs Forward+ here. Capture output is unaffected.

## Rules

Strict isolation: nothing outside the project directory, no admin rights,
localhost only, no paid APIs. Docs are the source of truth. Never commit
`tools/`, venvs, weights, `assets/generated/` or `assets/approved/`.
