# Age Evolution

An original spiritual successor to classic early-2000s browser-based 2D strategy
games (Age-of-War style), built with Godot 4. Fully offline, single-player,
data-driven, with locally generated original cartoon art.

## Status

Phase 01 (environment & asset pipeline) is complete but its art failed review.
Phase 02 (art direction & animation R&D) produced candidate art, an 8-frame AI
walk cycle, a reusable Godot Skeleton2D rig and automated quality gates — see
`reports/PHASE_02_REPORT.md`. Phase 02.1 (animation refinement & pipeline
validation) refined the walk/idle/attack cycles and benchmarked three techniques —
see `reports/PHASE_02_1_REPORT.md`.

Phase 03 (multi-archetype production & scalability) produced six candidate
archetypes x idle/walk/attack/hit/death from a declarative unit specification, with
automated gates, team variants and a measured cost model — see
`reports/PHASE_03_REPORT.md`. The art direction is owner-accepted
(`reports/human_acceptance.json`); no individual asset is approved. Review and sign
off in `reports/acceptance_phase03.html` ->
`reports/human_acceptance_phase03.json` (all verdicts start as PENDING).

## Quick start

All tooling is project-local under `tools/` — nothing is installed system-wide.

```bash
# Godot editor (already downloaded, pinned 4.7.2)
tools/godot/Godot_v4.7.2-stable_win64.exe --path game

# ComfyUI (asset generation backend, localhost only)
scripts/start_comfyui.sh        # starts ComfyUI on 127.0.0.1:8188

# Phase 02 comparison preview (standalone HTML, no build)
start pipelines/preview_phase02.html

# Phase 03 human acceptance interface (open from the repo, images are relative)
start reports/acceptance_phase03.html

# Phase 03 production: declare a unit, generate, then gate + evidence
tools/venv/Scripts/python.exe scripts/phase03_produce.py --only medieval_archer
bash scripts/run_phase03.sh

# Sprite Forge CLI (generation front-end)
tools/venv/Scripts/python.exe tools/sprite-forge/forge.py doctor
tools/venv/Scripts/python.exe tools/sprite-forge/forge.py character stone_warrior "<prompt>" --project .
```

Stop/cleanup: `scripts/stop_all.sh`, `scripts/cleanup.sh`.
See `docs/ASSET_PIPELINE.md` for the full pipeline and `docs/DEPENDENCIES.md` for
pinned versions and licenses.
