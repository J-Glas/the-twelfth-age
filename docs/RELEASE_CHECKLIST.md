# RELEASE CHECKLIST — The Twelfth Age Open Beta v0.2 (0.4.0) → itch.io

Release moment: **2026-12-14 21:00 Europe/Berlin**. Target: free Windows x64 `.zip`
plus standalone `.exe`, ready to download; itch.io upload stays an owner step.
Version: `0.4.0` in `game/project.godot` **and** `game/export_presets.cfg` (packaging
fails if they differ), store label Open Beta v0.2.

## Tonight: one-command build (Linux VM or Windows)

From the repository root, after all lanes are merged into the build tree:

```sh
python3 scripts/build_itch_bundle.py \
  --output-dir ~/workspace/goals/age-evolution-final-sprint-runner-start/files \
  --build-name the-twelfth-age-openbeta-v02-20261214 \
  --release-label OpenBeta-v0.2 \
  --include-beta-docs \
  --standalone-exe-name TheTwelfthAge-windows-20261214.exe
```

This imports the project headless, exports the `Windows Desktop` preset with Godot
4.7.2 (found via `THE_TWELFTH_AGE_GODOT`, `~/workspace/tools/godot-4.7.2/`, or PATH;
PowerShell fallback on Windows), packages that exact executable, and verifies the ZIP
against its manifest including the `.itch.toml` play action. The Windows ZIP and the
itch.io bundle are the same build; nothing is uploaded.

Expected outputs in the output directory:
`the-twelfth-age-openbeta-v02-20261214.zip` (+ `.zip.sha256`, `.manifest.json`,
`.itch.md`, `.files.log`, build folder with `.itch.toml`) and
`TheTwelfthAge-windows-20261214.exe`. ZIP contents: `TheTwelfthAge.exe`, `README.txt`,
`THIRD_PARTY_NOTICES.txt`, `VERSION.txt`, `CHANGELOG.md`, `docs/PLAYER_GUIDE.md`,
`docs/KNOWN_ISSUES.md`, `.itch.toml` — nothing else.

Before building: run the test suites on the final tree and record PASS counts; after
building: record ZIP SHA256/size from the manifest, extract to a fresh folder, and
smoke-test menu + one battle. Publish/upload only on owner instruction.

---

## Step 0 — Preconditions on master (owner: agent, verify: Jens)

1. Checkout is clean and on the intended commit:
   ```powershell
   git status --porcelain   # must print nothing
   git rev-parse --short HEAD
   git branch --show-current   # master
   ```
2. All P0 items in `docs/release/RELEASE_BLOCKERS.md` (`P0-1` … `P0-7`) are closed/merged on `master`. Do not start the release with an open P0.
3. Open P1 items are either resolved or explicitly documented as known limits in the store page copy (notably `P1-1` version label vs. binary stamp `0.3.0`, `P1-8` feedback form URL).

Verification: `git status` clean, blocker table shows no open P0, commit hash recorded for the release notes (`CHANGELOG.md`, created if absent per `docs/RELEASE_PROCESS.md` section 2).

## Step 1 — Tooling on the build host (owner: agent or Jens on the Windows host)

1. Run the bootstrap with `-Step godot` (without it, `bootstrap.ps1` defaults to `-Step status` and installs nothing). `bootstrap.ps1 -Step godot` installs the Godot 4.7.2-stable console binary into `tools/godot/`; `fetch_export_templates.ps1` then installs the matching Windows export templates into `tools/godot/export_templates/4.7.2/`:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -Step godot
   powershell -ExecutionPolicy Bypass -File scripts/fetch_export_templates.ps1
   ```
2. Confirm the binary:
   ```powershell
   powershell -ExecutionPolicy Bypass -Command "& 'tools/godot/Godot_v4.7.2-stable_win64_console.exe' --version"
   ```

Manual alternative if bootstrap cannot run (e.g. no network or fail-open download concern `P1-5`): download `Godot_v4.7.2-stable_win64_console.exe` and the matching `4.7.2-stable` Windows export templates from godotengine.org manually, and place them under `tools/godot/` and `tools/godot/export_templates/4.7.2/` (the 3-part version folder that `scripts/export_windows.ps1`, `scripts/verify_export.ps1`, and `scripts/fetch_export_templates.ps1` all resolve as `tools/godot/export_templates/$version/` with `$version = 4.7.2`). The `-GodotPath` / `-TemplatesDir` flags of the export and verify scripts are only needed when the binaries or templates are stored outside those default locations:
```powershell
-GodotPath "C:\path\to\Godot_v4.7.2-stable_win64_console.exe" -TemplatesDir "C:\path\to\templates"
```

Verification: `--version` output starts with `4.7.2.stable`, and `tools/godot/export_templates/4.7.2/windows_release_x86_64.exe` exists. (Step 1 does not run `export_windows.ps1`; that exit-0 check belongs to Step 3, and `export_windows.ps1` exits 3 `BLOCKED` with the exact command to run if templates are missing — never download templates from anywhere else.)

## Step 2 — Full quality gates on the release commit (owner: agent)

Ordering note: on a clean checkout `game/export/windows/TheTwelfthAge.exe` does not exist yet, and `-Suite all` includes the `export` suite (`scripts/verify_export.ps1`), which exits 1 (`FAIL`) once the templates are present but no `.exe` has been built. So build first — run `scripts/export_windows.ps1` (or `scripts/package_windows_zip.ps1`, which also runs the fresh-folder verify of Step 3) before `-Suite all` — so every command in this quality gate exits 0 on a clean checkout. If `P1-6` is still open (`base_defence` not yet in `-Suite all`), also run `tests/run_suites.ps1 -Suite base_defence` explicitly.

Run from the repo root, all must be green (`docs/stages/03_qa_and_export/CONTEXT.md`):

```powershell
powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite all
python tests/controller_check.py
python tests/player_docs_check.py
ruff check
gdlint game
jscpd scripts/export_windows.ps1 scripts/verify_export.ps1 scripts/package_windows_zip.ps1 --silent
python scripts/generate_third_party_notices.py --check
```

Godot script check (headless, windowless):
```powershell
powershell -ExecutionPolicy Bypass -Command "& 'tools/godot/Godot_v4.7.2-stable_win64_console.exe' --headless --path game --check-only --quit"
```

Secret scan:
```powershell
gitleaks detect --source .
```
Manual alternative for `gitleaks` (`P1-7`): the binary is not installed on every host — run it on any host where it is installed, or install it once at 0 EUR; record the host and date. Do not skip: mark `NOT VERIFIED` in the release notes (`CHANGELOG.md`) if it truly cannot run.

Verification: every command exits 0 / prints `status: PASS`. Record each command, exit code, and commit hash as evidence.

## Step 3 — Build and package the Windows ZIP (owner: agent or Jens on the Windows host)

One command builds the export, stages exactly the three player files, writes the deterministic ZIP plus SHA256 and manifest, and verifies the extracted build in a fresh temp folder:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/package_windows_zip.ps1
```

If Godot lives outside `tools/godot/`, add `-GodotPath` / `-TemplatesDir` as in step 1. Under the hood this runs `scripts/export_windows.ps1` (preset `Windows Desktop` in `game/export_presets.cfg`, output `game/export/windows/TheTwelfthAge.exe`, embedded PCK, x86_64) and then `scripts/verify_export.ps1` on the extracted copy.

Verification:
- Script prints a JSON line with `"suite": "package_windows_zip", "status": "PASS"` and `freshFolderStatus: PASS` (20 checks, `--selftest` plays a full match).
- Artefacts exist:
  - `game/export/release/TheTwelfthAge-OpenBeta-v0.1-win64.zip`
  - `game/export/release/TheTwelfthAge-OpenBeta-v0.1-win64.zip.sha256`
  - `game/export/release/TheTwelfthAge-OpenBeta-v0.1-win64.manifest.json`
- Archive contains only `TheTwelfthAge-OpenBeta-v0.1/TheTwelfthAge.exe`, `.../README.txt`, `.../THIRD_PARTY_NOTICES.txt` (the script itself fails on any other entry).

## Step 4 — Record the artefact hashes (owner: agent)

```powershell
Get-Content game/export/release/TheTwelfthAge-OpenBeta-v0.1-win64.zip.sha256
Get-Content game/export/release/TheTwelfthAge-OpenBeta-v0.1-win64.manifest.json
```

Verification: copy archive SHA256, archive byte size, and `gitCommit` from the manifest into the release notes (`CHANGELOG.md`, created if absent — per `docs/RELEASE_PROCESS.md` sections 2 and 3 step 7). Reproducibility check (optional, `RELEASE_BLOCKERS.md` precedent): rerun with `-SkipBuild` and confirm the identical SHA256.

## Step 5 — Fresh-folder smoke test on a real Windows desktop (owner: Jens)

1. Copy `TheTwelfthAge-OpenBeta-v0.1-win64.zip` to the Windows desktop.
2. Extract the full archive into a **new, empty folder** (right-click → **Extract All…** → new folder). Do not run from the ZIP preview.
3. Run `TheTwelfthAge.exe` from the extracted folder. If SmartScreen warns (no paid code-signing certificate): click **More info** → **Run anyway**.
4. Complete the full 15-minute playtest in `docs/qa/HUMAN_PLAYTEST_SCRIPT.md`, recording PASS/FAIL/BLOCKED per timed step.
5. Confirm the ZIP SHA256 on the desktop copy matches step 4 (`Get-FileHash`).

Verification: playtest report has no unexplained `FAIL`; every untested step is marked `BLOCKED`, never `PASS`. This closes `P0-7`.

## Step 6 — Capture final store screenshots (owner: agent, after pixel assets are merged)

```powershell
powershell -ExecutionPolicy Bypass -File scripts/shoot.ps1 -Scene menu -Out itch_menu.png -Reimport
powershell -ExecutionPolicy Bypass -File scripts/shoot.ps1 -Scene battle -Era 0 -Sim 45 -Out itch_era0.png
powershell -ExecutionPolicy Bypass -File scripts/shoot.ps1 -Scene battle -Era 1 -Sim 45 -Out itch_era1.png
powershell -ExecutionPolicy Bypass -File scripts/shoot.ps1 -Scene battle -Era 2 -Sim 45 -Out itch_era2.png
powershell -ExecutionPolicy Bypass -File scripts/shoot.ps1 -Scene battle -Era 0 -Special 1 -Out itch_special.png
powershell -ExecutionPolicy Bypass -File scripts/shoot.ps1 -Scene battle -Era 0 -Turrets 2 -Out itch_turrets.png
powershell -ExecutionPolicy Bypass -File scripts/shoot.ps1 -Scene battle -End victory -Out itch_end.png
```

The last command captures the End screen slot from `docs/release/ITCH_IO_RELEASE_CHECKLIST.md` section 3 (victory/defeat summary panel, currently `NOT VERIFIED` — depends on `T-011`). `shoot.ps1` has no `-Interactive` flag: it renders off-screen (`--position -4000,-4000 --windowed` with `CreateNoWindow`) and writes every capture into `reports/screenshots/`. The `-Interactive` switch exists only on `scripts/verify_export.ps1` and `scripts/package_windows_zip.ps1` for windowed Compatibility-render checks; visual/windowed capture runs only when explicitly requested, never silently in background passes. Crop the cover image to `630x500` px. Do not publish placeholder screenshots (`docs/release/ITCH_IO_RELEASE_CHECKLIST.md` section 3).

Verification: each PNG exists in `reports/screenshots/`, shows the final pixel build, and matches its slot in the store-art table (cover, menu, era 1/2/3 battles, special VFX, turrets, End screen).

## Step 7 — Create the beta feedback form (owner: Jens)

1. In Google Forms, create a new form titled `The Twelfth Age — Open Beta v0.1 Feedback`.
2. Add the ten questions from `docs/release/ITCH_BETA_KIT.md` ("Playtester survey"), keeping the labelled `1-5` endpoints as labelled scales — **except Question 2, do not copy it verbatim if the kit still drifts**: reconcile `P1-4` / `T-012` first, or align Question 2 with the five shipped tier names from `game/data/balance.json` and `docs/factory/BETA_DECISIONS.md` (`Easy / Normal / Harder / Nightmare / Impossible`) before publishing the form.
3. Copy the form's share link. This closes `P1-8`.

Verification: every question matches the reconciled kit text (Question 2 names the five shipped tiers); the link opens publicly without sign-in.

## Step 8 — Store-policy disclosure check (owner: Jens, before upload)

1. Open the current itch.io policy on AI-assisted / locally generated content.
2. Record the check date in the release notes (`CHANGELOG.md`, created if absent — `docs/RELEASE_PROCESS.md` section 2; store-policy obligation per `docs/RELEASE_PROCESS.md` section 4: check current wording, do not assume last year's).
3. Verify the asset provenance before upload: `game/THIRD_PARTY_NOTICES.txt` and `assets/packs/LICENSES.json` must accurately reflect all shipped art under the 2026-12-12 pixel-art direction (`AGENTS.md`, `T-013`) — deterministic pixel scripts (Sprite Forge MIT), the CC0 and Apache-2.0 assets listed in `assets/packs/LICENSES.json`, and the Godot MIT notice shipping as `THIRD_PARTY_NOTICES.txt` inside the ZIP.

Verification: dated policy check recorded in `CHANGELOG.md`; provenance files match the shipped art; disclosure decision (if any) documented.

## Step 9 — Configure the itch.io project page (owner: Jens)

Click path in the itch.io creator dashboard for the project:

1. **Edit game** → **Title**: `The Twelfth Age - Open Beta v0.1`.
2. **Classification**: `Game`; **Kind of project**: `Downloadable`.
3. **Pricing**: `No payments (Free)` — 0 EUR, no paid tiers.
4. **Uploads** → **Upload files**: select `game/export/release/TheTwelfthAge-OpenBeta-v0.1-win64.zip`; mark the file **Windows** (x64). Verify the displayed file name and size against the step 4 manifest.
5. **Description**: paste the ready-to-paste copy from `docs/release/ITCH_IO_RELEASE_CHECKLIST.md` section 2 (short tagline, full description, install + SmartScreen note). Verify the controls table against the final merged build before pasting.
6. Replace `[INSERT GOOGLE FORM URL]` with the step 7 form link under **Send Feedback**.
7. **Screenshots**: upload the step 6 captures (cover `630x500`, menu, era 1/2/3 battles, special VFX, turrets, End screen).
8. **Visibility**: set **Draft** (or **Restricted** with a test key), save.

Verification: page preview shows title, free pricing, one Windows ZIP with the correct SHA256/size, description, form link, and screenshots.

## Step 10 — Private download test, then publish (owner: Jens)

1. While still Draft/Restricted, download the ZIP from the itch.io page with a fresh browser session (incognito).
2. Extract to a fresh folder, run `TheTwelfthAge.exe`, confirm the menu and one battle load (short smoke, not the full playtest).
3. Compare the downloaded file hash with step 4: `Get-FileHash TheTwelfthAge-OpenBeta-v0.1-win64.zip -Algorithm SHA256`.
4. Switch visibility to **Public** at the release moment (2026-12-13 18:00 CET).

Verification: downloaded hash equals the manifest hash; page is public; store copy live with the feedback form link.

## Step 11 — Post-release record (owner: agent)

1. Append the release entry to the release notes (`CHANGELOG.md`, created if absent per `docs/RELEASE_PROCESS.md` section 2): commit hash, Godot `4.7.2-stable`, archive name, byte size, SHA256, fresh-folder verdict, playtest result, policy-check date, itch.io page URL.
2. Update `docs/release/RELEASE_BLOCKERS.md` and `docs/STATE.md` statuses to their final values (`DONE` / `NOT VERIFIED` only — never mark unrun work as passed).

Verification: every recorded claim has a command, file, or dated evidence behind it.

## Known manual fallbacks (no step is blocked by missing tooling)

| Step | Automated path | Manual alternative |
| --- | --- | --- |
| 1 | `scripts/bootstrap.ps1` + `fetch_export_templates.ps1` | Manual download of Godot 4.7.2-stable + templates, `-GodotPath` / `-TemplatesDir` flags |
| 2 | `gitleaks detect` | Run on any host with `gitleaks` installed; otherwise record `NOT VERIFIED` (P1-7) |
| 3 | `package_windows_zip.ps1` (build + ZIP + fresh verify) | `export_windows.ps1` then `verify_export.ps1 -ExePath game/export/windows/TheTwelfthAge.exe`, stage the 3 files by hand into `TheTwelfthAge-OpenBeta-v0.1/` and zip |
| 5 | Fresh-folder extract + `HUMAN_PLAYTEST_SCRIPT.md` | Already manual by design — requires a human at a Windows desktop |
| 7 | Google Forms | Any public form tool with the same 10 questions; link goes on the page |
| 9–10 | itch.io dashboard | Browser-only; no API token or paid service needed |
