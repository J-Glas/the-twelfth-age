# Stage 03 — QA, Screenshots and Windows Export

Read this file when you run a suite, capture a screenshot or build the Windows `.zip`.

## Scope

| Task | Surface | Primary files |
| --- | --- | --- |
| `T-012` | Update the itch.io kit, build `The Twelfth Age - Open Beta v0.1`, run the full suite and the interactive visual QA | `docs/release/ITCH_BETA_KIT.md`, `docs/release/PACKAGING.md`, `scripts/export_windows.ps1`, `scripts/package_release.py`, `tests/run_suites.ps1` |

## Gates

Every code commit passes all of these, and you read the output of each:

- `powershell -File tests/run_suites.ps1 -Suite all`
- `python tests/controller_check.py`
- `python tests/player_docs_check.py`
- `ruff check`
- `gdlint game`
- `Godot --headless --check-only`
- `jscpd`
- `gitleaks`
- `python scripts/generate_third_party_notices.py --check`

## Background execution

- Every Godot run is `--headless`. Child processes are windowless: `CreateNoWindow` in
  PowerShell, `CREATE_NO_WINDOW` in Python.
- Screenshots are taken only in an explicit `-Interactive` pass. In background mode a
  screenshot is reported as pending, never as taken.
- A headless pass is never evidence that windowed rendering works.
- Never open the editor, a browser preview, an image viewer or a game window automatically.

## Evidence rules

- Status is only `PASS`, `FAIL`, `BLOCKED` or `NOT VERIFIED`. Work that did not run is never
  `PASS`.
- Record the commit hash and the command with every piece of evidence.
- Never weaken or skip a test to reach a green result.

## Release screenshots (issue #10)

From the repository root in an interactive Windows PowerShell desktop session, with
Python 3 and the pinned Godot console executable under `tools/godot/`, run

```powershell
git rev-parse HEAD
python tests/release_screenshots.py -Interactive
python tests/release_screenshots.py --check
```

The first Python command replaces the five captures, imports headlessly, then opens
a game window for each render. Use `--godot PATH` to select another installation of
the pinned engine. The second command checks existing files without starting Godot.
It fails on missing, undersized, corrupt or incorrectly sized PNGs.

Inspect the ignored `reports/_release_screenshots/` directory. Expect `menu.png`,
`mythic_dawn.png`, `arcane_empire.png`, `orbital.png` and `victory.png` at 1280×720.
Check the menu and victory overlay for clipping. Each centered gameplay view should
show both teams walking toward each other in that era's pixel art. The harness uses
seed 4, a fixed timestep and reduced motion to suppress HUD pulsing. It checks the
active walk cycles and holds their middle frames. Victory uses the enemy-base view.
Repeat on the same desktop and compare hashes with
`Get-FileHash reports/_release_screenshots/*.png` before and after the repeat.
Record the commit, commands, artifact names and visual verification status in the PR.

### Continuous default match for itch.io

On the same Windows desktop, run the following from the repository root.

```powershell
git rev-parse HEAD
python tests/release_screenshots.py -Interactive --match
python tests/release_screenshots.py --check --match
```

The interactive command replaces only these files in `reports/_release_screenshots/`.

| File | Moment |
| --- | --- |
| `match_start.png` | Opening view of the player base in era 0 |
| `first_advance.png` | Lane center on the tick the player enters era 1 |
| `late_match.png` | Threatened base at or below half health after the player reaches era 1 |

One default-tier battle uses the pacing suite's scripted player, seed 37 and effects
disabled. Keep the game window untouched. Both commands check for distinct, intact
1280×720 PNGs of at least 16 KiB each. Inspect the HUD and lane before packaging.
Godot's headless display has no rasterizer. Only import and validation can run
without a desktop. Record the printed simulation times and visual review in the PR.

## Soak test (measurement side)

`docs/qa/SOAK_TEST.md` owns the 15-minute soak measurement: the in-game FPS/frame-time
counter (`--fps-counter`), the structured `SOAK` log lines (`--soak`), the headless Linux CI
command that produces a soak log, and the beta thresholds. The Python gate is
`tests/soak_check.py` (suite `soak` in `tests/run_suites.ps1`), which parses the recorded
log `tests/fixtures/soak_default_match.txt` with `scripts/soak_test.py`. Windowed Windows soak
steps are documented there as manual and non-blocking.
