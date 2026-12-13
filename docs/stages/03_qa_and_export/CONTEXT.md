# Stage 03 — QA, Screenshots and Windows Export

Read this file when you run a suite, capture a screenshot or build the Windows `.zip`.

## Scope

| Task | Surface | Primary files |
| --- | --- | --- |
| `T-012` | Update the itch.io kit, build `Age Evolution - Open Beta v0.1`, run the full suite and the interactive visual QA | `docs/release/ITCH_BETA_KIT.md`, `docs/release/PACKAGING.md`, `scripts/export_windows.ps1`, `scripts/package_release.py`, `tests/run_suites.ps1` |

## Gates

Every code commit passes all of these, and you read the output of each:

- `powershell -File tests/run_suites.ps1 -Suite all`
- `python tests/controller_check.py`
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
