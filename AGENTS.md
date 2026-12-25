# AGENTS.md — The Twelfth Age (Open Beta v0.1)

Offline 2D single-player lane-war game in Godot 4.7.2-stable (Compatibility renderer).
Target release: Windows `.zip` on itch.io (`The Twelfth Age - Open Beta v0.1`). Feature freeze: Sunday 18:00 CET.
Locked scope: 3 eras (`mythic_dawn`, `arcane_empire`, `orbital`) x 3 roles (`Melee`, `Ranged`, `Heavy`) = 9 units.

## ICM Routing Table

| Layer | Path | Read when |
| --- | --- | --- |
| L1 Rules | `AGENTS.md` | Always (this file) |
| L2 Stage 1 | `docs/stages/01_art_and_hud/CONTEXT.md` | Replacing unit sprites, backgrounds, bases, turrets, VFX, or pixel HUD |
| L2 Stage 2 | `docs/stages/02_gameplay_and_ai/CONTEXT.md` | Fixing bugs, turret mounting, combat juice, settings, or balance |
| L2 Stage 3 | `docs/stages/03_qa_and_export/CONTEXT.md` | Running suites, capturing screenshots, or building Windows `.zip` |
| L3 Decisions | `docs/factory/BETA_DECISIONS.md` | Checking locked owner rules and canonical data pointers |
| L4 State | `docs/STATE.md` | Checking current phase, blockers, and last verified commit |
| L4 Tasks | `docs/TASKS.md` | Selecting the next highest-priority unblocked task |

## Canonical Ledgers (Do Not Break)
- `docs/DEV_STATE.json`, `docs/BACKLOG.json`, and `tests/controller_check.py` remain active for `elc` hooks.
- Canonical data lives only in `game/data/*.json` and `assets/packs/LICENSES.json`. Never duplicate numbers in Markdown.

## Non-Negotiable Guardrails
- Budget: 0 EUR. Private repos only. Never touch private infrastructure or `~/.agents/`.
- Static assets only (`PNG`, `WAV`, `OGG`, `TTF`, `OTF`, `JSON`, `TXT`, `LICENSE`). Never run third-party scripts or binaries.
- Every Godot CLI run is `--headless` and windowless (`CreateNoWindow`). Capture interactive screenshots only in `-Interactive` passes.
- Never weaken or skip tests. Pass `run_suites.ps1 -Suite all`, `controller_check.py`, `ruff`, `gdlint`, `jscpd`, `gitleaks`, `Godot --check-only`, and `generate_third_party_notices.py --check`.
- Use English code comments only. Commit atomically per task via `elc`. Max 3 repair attempts per blocker.

## Agenten-Koordination

- Create follow-up tasks yourself. Do not wait for Jens or Muse.
- Open a GitHub issue with the matching runner label (`vibe-ready`, `agy-ready`, or `codex-ready`) or create a Devin task.
- Include the goal, scope, non-goals, and acceptance criteria in each issue or Devin task.
- Report each blocker immediately in a comment on the related GitHub issue. State what you need to continue.
- Use your own branch for each task. Open a pull request against `master`. Do not merge it.
- Keep costs at 0 EUR. Use a runner or Devin only if the task is free.

## Art Direction (owner decision 2026-12-12)

- Pixel art on the AE Heavy Ink rules (`docs/ART_BIBLE.md` section 2,
  decision `docs/decisions/2026-12-12-pixel-art.md`): 64x64 px reference
  grid, integer upscale only, Godot texture filter Nearest, mipmaps off,
  deterministic Python + Pillow generator script.
- ComfyUI and Sprite Forge are concept-art tools only, no longer the
  mandatory unit pipeline.
- Preserve the side view, right-facing source frames mirrored at runtime,
  the era-scaled beard rule, and human asset approval before sync.
