# The Twelfth Age

An original, offline single-player 2D lane-war game built with Godot 4. Command
units, build turrets, and advance through three eras before the enemy destroys
your base. The project includes the game source, deterministic asset pipelines,
tests, and release documentation.

![Mythic Dawn battlefield](reports/screenshots/m4a_mythic_action.png)

## Status and release boundary

This repository is **private**. Nothing is published, merged, or made public
without explicit approval from the owner, Jens. A pull request is a review
artifact, not permission to release.

The current playable roster is Mythic Dawn, Arcane Empire, and Orbital Sci-Fi,
with three units, three turret choices, and one era special per era. Canonical
names and tuning values live in `game/data/`; documentation must not duplicate
balance numbers.

## Prerequisites

- **Godot 4.7.2-stable** for running, importing, or exporting the game.
- **Python 3.12 or newer** for the standard-library checks and release tooling.
- **pytest 8 or 9** only when running the pytest-based tests.
- **Windows 10/11 x64 and PowerShell** for the supported Windows release export.
- Matching **4.7.2-stable export templates** when building an executable.

No Python packages are required for `controller_check.py`,
`player_docs_check.py`, the licence-notice generator, or the release packager.
The asset-generation toolchain is optional and substantially larger; see
[`docs/DEPENDENCIES.md`](docs/DEPENDENCIES.md) and
[`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md).

## Run the game

Clone the repository, then run the Godot project from its `game/` directory.

```bash
git clone https://github.com/J-Glas/the-twelfth-age.git
cd the-twelfth-age
godot --path game
```

On Windows, put Godot on `PATH` or give the executable path explicitly:

```powershell
& "C:\path\to\Godot_v4.7.2-stable_win64_console.exe" --path game
```

Opening `game/project.godot` in the Godot editor is equivalent. Godot creates
the ignored `game/.godot/` import cache on first run.

The game keeps its original custom Windows user-data directory (configured in
`game/project.godot`) so existing `presentation_settings.json` and
`guide_mastery.json` files continue to load without conversion. Historical
reports also retain the names used when they were written.

## Tests and checks

Run these platform-independent checks from the repository root:

```bash
python3 tests/controller_check.py
python3 tests/player_docs_check.py
python3 scripts/generate_third_party_notices.py --check
python3 scripts/package_release.py --help
```

Without Godot, run the platform-independent pytest selection in a local virtual
environment (the two ignored files require the live engine and otherwise fail):

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install 'pytest>=8,<10'
python -m pytest -s tests/ \
  --ignore=tests/test_ai_match_smoke.py \
  --ignore=tests/test_release_smoke.py
```

With Godot 4.7.2-stable available, run the complete suite instead:

```bash
python -m pytest -s tests/
```

Set `GODOT` to its path when it is not on `PATH`; otherwise live-engine checks
must report `NOT VERIFIED` or `SKIP`, never a false pass. A headless import/check
is:

```bash
godot --headless --path game --editor --import
godot --headless --path game --quit-after 5
```

On Windows, the full project wrapper is:

```powershell
powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite all
```

On Linux, the same deterministic suites run through the Python runner:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
GODOT=/path/to/Godot_v4.7.2-stable_linux.x86_64 .venv/bin/python tests/run_suites.py --suite all
```

The Windows export suite is reported as `BLOCKED` on Linux when PowerShell or the
Windows export artefacts are unavailable; the runner exits 3 in that case and never
reports the unrun export check as PASS.

See [`tests/README.md`](tests/README.md) for suite coverage and
[`docs/windows-verification.md`](docs/windows-verification.md) for manual
Windows rendering checks. Headless runs do not prove windowed rendering.

## Export and package a Windows build

On a Windows host with Godot and the matching export templates installed:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/export_windows.ps1
python scripts/package_release.py --include-beta-docs --output-dir game/export/release
```

The packager consumes an already exported `game/export/windows/TheTwelfthAge.exe`;
it does not build or upload the game. A Linux dry-run validates packaging without
claiming to produce a shippable Windows executable:

```bash
python3 scripts/package_release.py --dry-run --include-beta-docs \
  --output-dir game/export/release
```

The complete runbook is
[`docs/release/PACKAGING.md`](docs/release/PACKAGING.md). Uploading to itch.io and
creating a release remain owner-controlled actions.

## Repository layout

| Path | Contents |
|---|---|
| `game/` | Godot project, scripts, scenes, canonical data, and synced game assets |
| `assets/` | Source art/audio packs and the third-party licence registry |
| `units/` | Declarative unit specifications and shared templates |
| `pipelines/` | Deterministic asset-generation and validation pipelines |
| `scripts/` | Production drivers, packaging, and local development helpers |
| `tests/` | Python checks and Godot test scenes |
| `docs/` | Player guide, architecture, decisions, QA, and release documentation |
| `reports/` | Historical generated evidence and review surfaces |

`tools/` and `assets/generated/` are intentionally ignored: installed binaries,
model weights, virtual environments, and raw candidates are reproducible rather
than committed. Reports are historical evidence, not the current source of truth.

## Development

- Read [`AGENTS.md`](AGENTS.md) before changing project files.
- Use a task branch and open a pull request against `master`; do not merge it
  without the owner's explicit GO.
- Gameplay, mechanics, and balance changes need an issue first. Put tuning
  values in `game/data/`, not in documentation or scripts.
- Run focused checks before opening the pull request and report any checks that
  could not run.
- See [`CONTRIBUTING.md`](CONTRIBUTING.md) for setup and review expectations and
  [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) for community conduct.

## Assets, licences, and AI provenance

First-party source, design, original generated audio, and project-created art
are offered under the [MIT License](LICENSE). The full inventory is in
[`docs/LICENSES.md`](docs/LICENSES.md); generated third-party notices come from
[`assets/packs/LICENSES.json`](assets/packs/LICENSES.json) and must be regenerated
with `scripts/generate_third_party_notices.py` after registry changes.

Not all art is original or AI-generated:

- Unit sprites are derived from **Cryptkin Free** by callmenath, licensed
  **CC0-1.0**. The source licence is committed at
  `assets/packs/cryptkin/source/LICENSE.txt`.
- Era environment art is AI-generated locally with the pinned FLUX.2 Klein
  toolchain and then processed by project scripts.
- The rebuilt music and sound effects are original deterministic synthesis from
  oscillators and seeded noise, with no external recordings or samples.
- The Godot engine is MIT-licensed; its notice and other shipped notices are in
  [`game/THIRD_PARTY_NOTICES.txt`](game/THIRD_PARTY_NOTICES.txt).

## Documentation

| Document | Purpose |
|---|---|
| [`docs/PLAYER_GUIDE.md`](docs/PLAYER_GUIDE.md) | Installation, controls, rules, and troubleshooting |
+| [`docs/release/BETA_ANNOUNCEMENT.md`](docs/release/BETA_ANNOUNCEMENT.md) | Short player-facing open-beta announcement |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Runtime and data-flow overview |
| [`docs/ART_BIBLE.md`](docs/ART_BIBLE.md) | Visual direction and asset rules |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | Decision log |
| [`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md) | Rebuildable toolchain and asset workflow |
| [`docs/LICENSES.md`](docs/LICENSES.md) | Ownership, third-party terms, and AI provenance |
| [`docs/REPOSITORY_HYGIENE.md`](docs/REPOSITORY_HYGIENE.md) | Repository size and Git LFS decision |
| [`docs/RELEASE_PROCESS.md`](docs/RELEASE_PROCESS.md) | Owner-gated release process |
| [`docs/PUBLIC_READINESS.md`](docs/PUBLIC_READINESS.md) | Remaining checks before any public release |
