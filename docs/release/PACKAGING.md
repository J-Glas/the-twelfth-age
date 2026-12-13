# Release Packaging — The Twelfth Age Open Beta v0.1

This document is the packaging runbook for the Windows itch.io bundle. It does not upload
anything to itch.io and it does not invoke butler.

## Canonical packaging command

For a single Windows build from a clean checkout, install the pinned Godot console and
matching Windows export templates as described in `scripts/export_windows.ps1`, then run

```powershell
python scripts/build_itch_bundle.py
```

This writes the outputs below under `game/export/itch/`. Use `--output-dir DIR` to relocate
them or `--channel windows-beta` to change the default Butler channel from `windows`.
On any platform, `--executable PATH` reuses a self-contained release export and bypasses
PowerShell. Verify the executable belongs to the checkout before using this option.

For the equivalent two-step workflow with outputs under `game/export/release/`, first run

```powershell
powershell -ExecutionPolicy Bypass -File scripts/export_windows.ps1
```

Then package the exported executable:

```powershell
python scripts/package_release.py
```

If the `python` launcher is not on `PATH`, use the project virtual environment's Python or
`py -3` on Windows. On Linux and macOS the equivalent command is `python3 scripts/package_release.py`,
but packaging the real release still requires the already exported `game/export/windows/TheTwelfthAge.exe`.

Useful explicit form:

```powershell
python scripts/package_release.py `
  --executable game/export/windows/TheTwelfthAge.exe `
  --release-label OpenBeta-v0.1 `
  --output-dir game/export/release
```

Version-stamped Open Beta bundle with `CHANGELOG.md` and player docs from `docs/`
(`docs/PLAYER_GUIDE.md`, `docs/KNOWN_ISSUES.md`):

```bash
python3 scripts/package_release.py \
  --date-stamp 20261213 \
  --include-beta-docs \
  --output-dir game/export/release
```

Linux dry-run without a built Windows `.exe` (stages a deterministic placeholder executable and
stamps `dry_run=true` so the output cannot be mistaken for a shippable release):

```bash
python3 scripts/package_release.py \
  --dry-run \
  --date-stamp 20261213 \
  --include-beta-docs \
  --output-dir game/export/release
```

See `docs/release-checklist.md` for the full Linux-verifiable vs. Windows-only and itch.io-only
release checklist.

`scripts/package_windows_zip.ps1` remains unchanged as the historical issue `#4` Windows
build/fresh-verification workflow. Do not mix the two packaging outputs in one release; new
release packages use the Python command documented here. Consolidating the old PowerShell wrapper
is outside this packaging task.

## Inputs

| Input | Purpose |
| --- | --- |
| `game/export/windows/TheTwelfthAge.exe` | Self-contained Windows game executable with the PCK embedded |
| `docs/release/PLAYER_README.txt` | Copied into the bundle as `README.txt` |
| `game/THIRD_PARTY_NOTICES.txt` | Copied into the bundle unchanged |
| `game/project.godot` | Supplies the product version written into `VERSION.txt` |
| `game/export_presets.cfg` | Must carry the same product and file version before packaging proceeds |
| current git commit | Written into `VERSION.txt` and the manifest for traceability |

## Outputs

The command writes everything under `game/export/release/`:

```text
TheTwelfthAge-OpenBeta-v0.1-win64/
  .itch.toml
  TheTwelfthAge.exe
  README.txt
  THIRD_PARTY_NOTICES.txt
  VERSION.txt
TheTwelfthAge-OpenBeta-v0.1-win64.zip
TheTwelfthAge-OpenBeta-v0.1-win64.zip.sha256
TheTwelfthAge-OpenBeta-v0.1-win64.manifest.json
TheTwelfthAge-OpenBeta-v0.1-win64.itch.md
TheTwelfthAge-OpenBeta-v0.1-win64.files.log
```

The ZIP contains exactly the five player files listed above at the archive root, so `.itch.toml`
remains a top-level itch.io manifest after installation. The executable embeds the game data, so
no source, `tests/`, `tools/`, reports, scratch files, or asset-generation files are copied.
`.itch.toml` marks `TheTwelfthAge.exe` as the itch.io `play` action. The generated `.itch.md` file
is packaging metadata for the uploader, not a player file.

The file log lists included ZIP paths and excluded siblings of the input executable.
A trailing slash covers an entire excluded directory. The log describes packaging decisions
and does not inspect the embedded PCK. Godot applies the preset exclusions during export.

The ZIP writer sorts entries and uses a fixed timestamp. No wall-clock time is written into the
bundle, so repeating the command at the same commit with unchanged inputs produces the same
archive bytes and SHA256.

## Automated structural check

Run the platform-independent packaging regression check:

```sh
python3 tests/package_release_check.py
python3 tests/test_itch_bundle.py
```

On Windows, use `python` instead of `python3` if needed. The same check is registered as
`tests/run_suites.ps1 -Suite package` and is part of `-Suite all`. The check uses a small fixture
executable, so it validates the packaging structure without pretending that a Windows export or
Windows runtime verification happened on Linux.

Expected result: one JSON line with `"suite": "package_release"`, `"status": "PASS"`, and an
empty `"failed"` array. The check count may grow when the structural contract grows.

## Windows-only verification after packaging

These steps require Windows, the exported PE executable, PowerShell, Godot, and the Windows
export templates. They are intentionally documented rather than performed on a Linux worker:

1. Extract `TheTwelfthAge-OpenBeta-v0.1-win64.zip` into a fresh empty folder.
2. Run the export verifier against the extracted executable:

   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts/verify_export.ps1 `
     -ExePath "<fresh-folder>\TheTwelfthAge.exe"
   ```

3. For renderer evidence, repeat with `-Interactive`; a headless run is not evidence that
   windowed rendering works.
4. Compare the fresh-folder files and hashes with
   `TheTwelfthAge-OpenBeta-v0.1-win64.manifest.json`.
5. Complete the manual playtest in `docs/qa/HUMAN_PLAYTEST_SCRIPT.md` before publication.

## itch.io upload boundary

Do not upload from this repository automation. Jens manually uploads
`TheTwelfthAge-OpenBeta-v0.1-win64.zip` in the itch.io dashboard and marks it as Windows.
Butler remains out of scope. If a later owner-approved process uses butler, the generated
`*.itch.md` notes explain that the versioned build directory—not the repository root—is the
push source for the `windows` channel.
