# AGENTS.md — Age Evolution

Original spiritual successor to classic early-2000s browser 2D strategy games.

**Locked prototype scope: 3 eras × 3 roles = 9 units** — `mythic_dawn`, `arcane_empire`,
`orbital` (see `docs/GAME_DESIGN_SPEC.md` §2). Five eras remain the *post-prototype* plan,
not the current scope: no document, test or agent instruction may describe the prototype as
five or ten eras. Fully offline single-player, Windows/Linux/macOS/browser. All art is
original, generated locally with Apache-2.0/MIT models. No copyrighted assets.

## Start here, every session

Read these three before touching anything. They are the persistent state; the conversation
is not.

1. `docs/DEV_STATE.json` — where the project is, what is verified, what is next.
2. `docs/BACKLOG.json` — the task list, with dependencies and verification suites.
3. `docs/DEFINITION_OF_DONE.md` — what "done" means. It is stricter than "the edit landed".

Then: `docs/GAME_DESIGN_SPEC.md` (the locked prototype spec: eras, roster, difficulty
ladder, HUD) and `docs/CREATIVE_DECISIONS.md` (the owner's locked creative scope), then
`docs/PRODUCT_REQUIREMENTS.md` (the requirements and their verification methods),
`docs/ARCHITECTURE.md` (how it is built), `docs/DECISIONS.md` (why, with measurements),
`docs/ROADMAP.md` (the plan).

`docs/archive/GAME_DESIGN_DOCUMENT.md` is the superseded five-age design document. It is
kept for history only: where it disagrees with `GAME_DESIGN_SPEC.md`, the spec wins.

## Stack (mandatory)

- Godot 4 (pinned 4.7.2-stable, project-local at `tools/godot/`) — GDScript — Compatibility
  renderer (web-exportable)
- ComfyUI (pinned tag) + FLUX.2 Klein 4B fp8 (Apache-2.0) — local, offline, 8 GB VRAM
- Sprite Forge (pinned commit) — CLI `forge.py` (+ MCP where supported)
- Python + Pillow for the asset pipeline and the deterministic checkers
- Data-driven architecture: `game/data/*.json` drives eras, units, structures and balance

## Isolation rules (strict)

Everything lives inside this project directory. No admin rights, no global installs, no
PATH/registry changes, no Docker, no cloud, no paid APIs, no purchases. Local services bind
to localhost only. Dependencies are pinned (see `docs/DEPENDENCIES.md`).

## Layout

    game/       Godot project: scenes/, scripts/, data/, tests/, assets/units/
    units/      declarative unit specifications and shared cycle/beard templates
    pipelines/  asset pipeline: refine, idle, teams, evidence, props
    scripts/    production drivers, bootstrap, asset sync, export, controller
    tests/      QA gates, simulation launcher, deterministic checkers
    assets/     phase03 refined candidates (provisional), approved/ (human-accepted)
    docs/       the documents listed above
    reports/    phase reports, gate evidence, acceptance records, run reports

`tools/` (about 26 GB) and `assets/generated/` are not in Git; both are reproducible.

## Workflow for a work package

1. Pick the highest-priority unblocked task in `docs/BACKLOG.json`.
2. Implement it. Read a file before you edit it.
3. Run the task's verification suites: `powershell -File tests/run_suites.ps1 -Suite <name>`
   (or `-Suite all`). Read the output; do not infer it.
4. Update `docs/DEV_STATE.json` (requirement statuses, the suite result, the next task) and
   `docs/BACKLOG.json` (task status) in the same commit as the code.
5. Commit at the milestone, Conventional Commits, only the files this package owns, never
   `git add .`.

## Art rules (non-negotiable)

- Art enters `game/` only through `scripts/sync_game_assets.py`. Never copy a PNG by hand.
- Nothing is approved by a script. Approval is a human edit in
  `reports/human_acceptance_phase03.json`. Anything else is `CANDIDATE` or `PROVISIONAL`.
- `game/assets/units/units_manifest.json` is the single record of which cycle is approved and
  which is still provisional. Read the count from that file; never quote a number from prose.
- Visual acceptance never blocks a gameplay task. Missing or unsuitable art falls back to a
  placeholder and development continues.
- Preserve the art direction in `docs/ART_BIBLE.md`: crisp 16/32-bit pixel art, side view,
  right-facing source frames mirrored at runtime, and Blue-vs-Orange team coding.

## Autonomous development

- `.\develop.ps1 -Status` — milestone, task, requirements done, time, tokens, tests, commits,
  blockers, latest build.
- `.\develop.ps1 -Hours 4` — run autonomously for four wall-clock hours, then stop and write
  `AUTONOMOUS_RUN_REPORT.md`.
- `.\develop.ps1 -Resume` / `-Stop` / `-Hours 48 -UntilComplete`.
- Only one controller runs at a time (`rules/.controller.lock`). Never start a second one by
  hand, and never launch a controller from inside a controller session.

## Git

Conventional Commits, atomic commits at milestones. Never commit `tools/`, venvs, model
weights, `assets/generated/` or export binaries. Keep the remote private; no force-push, no
history rewrite. See `docs/DECISIONS.md` and `docs/RELEASE_PROCESS.md`.

## Background execution (mandatory)

The owner uses this desktop while development runs. An automated process that opens a
window, steals focus or flashes a console is a defect, not a cosmetic nuisance.

- Every Godot run is `--headless`. That covers the `smoke`, `sim`, `duel`, `perf`, `probe`
  and `acceptance` suites, the export, and any script that only reads or asserts state.
- Child processes are launched windowless: `CreateNoWindow` in PowerShell
  (`tests/run_suites.ps1`, `scripts/export_windows.ps1`) and `CREATE_NO_WINDOW` in Python
  (`scripts/develop.py`). Never `& $godot ...` or `& $exe ...` in a script an agent runs.
- `develop.ps1` is background by default (`AGEEVO_BACKGROUND=1`). `-Interactive` is the
  explicit opt-in for a manual playtest and is the only way a window may appear.
- The windowed-render stage of `scripts/verify_export.ps1` is deferred and reported as
  PENDING in background mode. Headless never touches the renderer, so a headless pass is
  **never** evidence that windowed rendering works. Run `-Interactive` to claim that.
- Screenshots are taken only in interactive mode (off-screen window, then a screen capture).
  In background mode a screenshot is reported as pending rather than taken.
- Never open the editor, a browser preview, an image viewer or a game window automatically,
  and never `Start-Sleep` a session open just to keep a window on screen.
- If a check genuinely needs a window, defer it and report it as pending. A deferred check
  is honest; an interrupted owner is not.
