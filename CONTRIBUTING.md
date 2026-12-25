# Contributing to The Twelfth Age

Thanks for helping improve The Twelfth Age. This repository is private and the
owner controls every merge and release.

## Before you start

1. Read [`AGENTS.md`](AGENTS.md), [`README.md`](README.md), and the relevant
   document under `docs/stages/`.
2. Open or reference an issue before starting gameplay, mechanics, balance, art,
   or content work. Small documentation and defect fixes should identify the
   problem they solve.
3. Discuss larger changes in the issue before implementing them. Do not expand
   scope or add a new dependency without agreement.

## Development setup

- Install Godot **4.7.2-stable** and Python **3.12 or newer**.
- Clone the repository and open `game/project.godot`, or run
  `godot --path game` from the repository root.
- Install `pytest>=8,<10` in your own Python environment if you run the pytest
  suite. Do not commit a virtual environment.
- Install export templates only when you need to build an executable.

The asset-generation stack under `tools/` is optional. Its pinned components,
hardware expectations, and reconstruction commands are documented in
[`docs/DEPENDENCIES.md`](docs/DEPENDENCIES.md) and
[`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md).

## Checks

Run the focused checks for your change, then the broader relevant suite:

```bash
python3 tests/controller_check.py
python3 tests/player_docs_check.py
python3 scripts/generate_third_party_notices.py --check
python3 -m pytest -s tests/
```

The complete pytest command requires Godot 4.7.2-stable. Without an engine, use
the README's platform-independent selection, which ignores the two live-engine
modules rather than pretending they passed.

On Windows, the full wrapper is:

```powershell
powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite all
```

If Godot is unavailable, say so explicitly. A skipped live-engine or rendering
check is not a pass. Keep tuning values in `game/data/*.json`; update the
canonical ledgers only when the project process requires it.

## Pull requests

- Create one branch per issue and keep the change minimal and atomic.
- Use a descriptive title and explain the problem, solution, and validation in
  the pull request body.
- Link the issue with `Refs #N`; do not use a closing keyword unless the owner
  has approved automatic closure.
- Include exact commands and results, including skipped or failed checks.
- Do not include secrets, local toolchains, generated caches, or unrelated
  changes. Never use `git add .`.
- Do not merge, push tags, publish releases, or change repository visibility.
  Those actions require the owner's explicit GO.

## Asset contributions

All external assets need a verified licence and provenance before they enter a
pack. Record them in `assets/packs/LICENSES.json`, keep the source licence text,
and regenerate `THIRD_PARTY_NOTICES.md`. Follow `assets/packs/README.md` and
`docs/ART_BIBLE.md`. State AI generation and human edits honestly; do not
describe derived third-party art as wholly original.

## Conduct and security

Follow [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md). Report vulnerabilities
privately to the repository owner rather than opening a public issue with
exploit details or credentials.
