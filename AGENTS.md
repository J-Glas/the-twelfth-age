# AGENTS.md — Age Evolution

Original spiritual successor to classic early-2000s browser 2D strategy games.
10 ages, 40+ units, 30+ structures, tech trees, persistent progression, campaign
and endless mode, strategic AI, fully offline single-player, Windows/Linux/macOS/browser.
All art is original, generated locally with Apache-2.0/MIT models. No copyrighted assets.

## Stack (mandatory)

- Godot 4 (latest stable, pinned) — GDScript — Compatibility renderer (web-exportable)
- ComfyUI (pinned tag) + FLUX.2 Klein 4B fp8 (Apache-2.0) — local, offline, 8 GB VRAM
- Sprite Forge (pinned commit) — CLI `forge.py` (+ MCP where supported)
- Python + Pillow for the asset pipeline
- Data-driven architecture (JSON/CSV data drives units, ages, tech tree)

## Isolation rules (strict)

Everything lives inside this project directory. No admin rights, no global installs,
no PATH/registry changes, no Docker, no cloud, no paid APIs. Local services bind to
localhost only. Dependencies are pinned (see docs/DEPENDENCIES.md).

## Layout

    game/       Godot project (data-driven)
    tools/      godot/, comfyui/ (+venv), sprite-forge/, venv/, node/
    assets/     source/ (prompts), generated/ (raw AI output), approved/ (game-ready)
    pipelines/  asset pipeline configs
    scripts/    start/stop/cleanup + validation scripts
    tests/      smoke + validation tests
    docs/       design, art bible, architecture, decisions, licenses
    reports/    phase reports and logs

## Workflow

1. Generate art with Sprite Forge CLI into assets/generated (project config: spriteforge.json).
2. Post-process with pipelines/ scripts (bg removal, crop, align, scale, sheet assembly).
3. Approve by copying into assets/approved and importing into game/.
4. Docs are the source of truth — update docs/ in the same change, never rely on chat history.

## Git

Conventional Commits, atomic commits at milestones. Never commit tools/, venvs,
model weights or assets/generated. See docs/DECISIONS.md.
