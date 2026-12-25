# The Twelfth Age

An original spiritual successor to classic early-2000s browser-based 2D strategy
games, built with Godot 4. Fully offline, single-player, data-driven, with locally
generated pixel art.

Licensed under the MIT License (see `LICENSE`), including the project's own
code and assets. Third-party components keep their own licences; see
`THIRD_PARTY_NOTICES.md` and `docs/LICENSES.md`.

## Upgrade compatibility

The Twelfth Age keeps the original Windows Godot user directory for
`presentation_settings.json` and `guide_mastery.json`. Both files load in place
without conversion. Keep the custom directory in `game/project.godot` when
changing the display name. Build hosts using environment overrides should set
`THE_TWELFTH_AGE_GODOT` and `THE_TWELFTH_AGE_EXPORT_TEMPLATES`.

Historical reports, archived plans, screenshots and verified build records
retain the names used when they were produced. Repository identifiers and
existing backup locations also stay unchanged. A future repository rename
would require updating Git remotes, AgentOps registration and queue routing,
checkout paths, hooks, backup and recovery commands, and repository links.

## Art pipeline history

| Phase | What it did | Outcome |
|---|---|---|
| 01 | isolated toolchain, first asset | art failed review |
| 02 | art direction and animation R&D | AE Heavy Ink direction, candidate art |
| 02.1 | animation refinement | walk/idle/attack pass every automatable gate |
| 03 | 12 archetypes x 5 cycles from declarative specs | gates green, cost model measured |
| 03-rev | owner review: two units repaired, era-scaled beard rule | revised candidates pending re-review |

The art direction is owner-accepted (`reports/human_acceptance.json`), and the
beta pixel package is integrated in `game/`. Asset review status, provenance and
remaining provisional material are tracked in `reports/` rather than duplicated
here.

Reports: `reports/PHASE_01_REPORT.md`, `PHASE_02_REPORT.md`, `PHASE_02_1_REPORT.md`,
`PHASE_03_REPORT.md`, `PHASE03_REVISION_REPORT.md`, `OVERNIGHT_REPORT.md`.

Review surfaces: `reports/acceptance_phase03.html` (sign-off form),
`reports/gallery.html` (everything, with the numbers).

## Layout

    game/       Godot 4 project (data-driven)
    units/      declarative unit specifications and shared cycle/beard templates
    pipelines/  asset pipeline: refine, idle, teams, evidence, props, gates
    scripts/    production drivers, bootstrap, start/stop/cleanup
    tests/      QA gates, anatomy probe, stress and benchmark harnesses
    assets/     phase02, phase03, phase04 refined candidates + approved/
    docs/       design, art bible, architecture, decisions, reproducibility, licences
    reports/    gate reports, review figures, acceptance records, phase reports

Everything under `tools/` (ComfyUI, Sprite Forge, Godot, uv, CPython, venvs, model
weights - about 26 GB) and `assets/generated/` (raw candidates) is deliberately not
in Git. Both are rebuildable; see `docs/REPRODUCIBILITY.md`.

The game is playable now:

```powershell
tools/godot/Godot_v4.7.2-stable_win64_console.exe --path game
```

The three eras are Mythic Dawn, Arcane Empire, and Orbital Sci-Fi. Each offers
exactly three units (Melee, Ranged, Heavy), three turret choices, and a special.
Advancing clears earlier-era units on both sides, fully refunds their queued
orders, and immediately unlocks the new roster. Built turrets stay in place.

Choose Easy, Normal, Harder (default), Nightmare, or Impossible. Music and
sound effects (SFX) are on by default.

Player-facing install,
controls, objective, known-issue and bug-report documentation lives in
`docs/PLAYER_GUIDE.md`; the short itch.io announcement copy is in
`docs/release/BETA_ANNOUNCEMENT.md`. Game art is synced from the pipeline by
`scripts/sync_game_assets.py`.

## Autonomous development

```powershell
.\develop.ps1 -Status         # milestone, task, requirements, time, tokens, tests, blockers
.\develop.ps1 -Hours 4        # run autonomously until the wall-clock deadline
.\develop.ps1 -Hours 48 -UntilComplete
.\develop.ps1 -Resume         # continue from docs/DEV_STATE.json
.\develop.ps1 -Stop
```

Verification: `powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite all`.
The player, release and QA documentation drift check is `python3 tests/player_docs_check.py`.

On Linux, the same deterministic suites run through the Python runner:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
GODOT=/path/to/Godot_v4.7.2-stable_linux.x86_64 .venv/bin/python tests/run_suites.py --suite all
```

The Windows export suite is reported as `BLOCKED` on Linux when PowerShell or the
Windows export artefacts are unavailable; the runner exits 3 in that case and never
reports the unrun export check as PASS.

## Headless release smoke

Run `python3 tests/test_release_smoke.py` or `python3 -m pytest -s tests/` from the repository root.
Set `GODOT` to the Godot 4.7.2 console executable if it is outside `tools/godot` and PATH.
The test imports assets, lets AI play the default battle on both sides with a fixed seed,
and checks live walk and attack playback before advancing to player era index 1 or a match result.
Save the final JSON line with the commit, command and runtime for release evidence.
For a separate Windows rendering check, run `powershell -File tests/run_suites.ps1 -Suite export -Interactive`
and inspect the windowed result.

## Quick start

```bash
# what is installed, and what is missing
powershell -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -Step status

# rebuild the toolchain + model weights on a fresh machine (idempotent)
powershell -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -Step all

# Godot editor (pinned 4.7.2, project-local)
tools/godot/Godot_v4.7.2-stable_win64.exe --path game

# asset generation backend, localhost only
bash scripts/start_comfyui.sh
tools/venv/Scripts/python.exe tools/sprite-forge/forge.py doctor
tools/venv/Scripts/python.exe tests/smoke_gpu.py

# declare a unit, generate it, then select/refine/gate/evidence
tools/venv/Scripts/python.exe scripts/phase03_produce.py --specs-dir units/specs_ext --only medieval_knight
bash scripts/run_phase03.sh

# review
start reports/acceptance_phase03.html
```

Stop/cleanup: `scripts/stop_all.sh`, `scripts/cleanup.sh`.

## Documentation

| Document | What it answers |
|---|---|
| `docs/PLAYER_GUIDE.md` | player install/run steps, controls, objective, eras, known issues, bug reports |
| `docs/release/BETA_ANNOUNCEMENT.md` | short itch.io open-beta announcement copy |
| `docs/release/ITCH_BETA_KIT.md` | full itch.io store-page copy: title, blurb, feature bullets, controls, feedback |
| `docs/release/PLAYER_README.txt` | player readme shipped inside the Windows ZIP as README.txt |
| `docs/ART_BIBLE.md` | the visual law: direction, proportions, contour, palette, beard rule |
| `docs/ASSET_PIPELINE.md` | how an asset is produced, stage by stage |
| `docs/ARCHITECTURE.md` | game architecture and planned systems |
| `docs/DECISIONS.md` | the decision log, including the measured reasons for each |
| `docs/REPRODUCIBILITY.md` | how to rebuild this project on another machine |
| `docs/DEPENDENCIES.md` | pinned versions and revisions of every tool |
| `docs/MODEL_MANIFEST.md` | every model weight: size, licence, SHA256, used/unused |
| `docs/LICENSES.md` | ownership split, third-party licences, commercial-use status |
| `docs/BACKUP_AND_RECOVERY.md` | what is backed up, where, and how to restore |
| `docs/RELEASE_PROCESS.md` | what a release may contain and how it is produced |
| `docs/GAME_DESIGN_SPEC.md`, `docs/ROADMAP.md` | product design and phase plan |

## Ground rules

- Strict isolation: everything inside this directory, no admin rights, no global
  installs, no PATH or registry changes, localhost only, no paid APIs.
- Docs are the source of truth; a change updates them in the same commit.
- Conventional Commits, atomic commits at milestones. Never `git add .`.
- No open-source licence is applied to The Twelfth Age itself.
