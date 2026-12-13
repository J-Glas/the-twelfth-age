# Release Checklist — The Twelfth Age Open Beta v0.1 (itch.io)

Concise release and packaging checklist for **The Twelfth Age - Open Beta v0.1** (issue `#9`).
This file clearly separates **Linux-verifiable packaging steps** from **Windows-only** and
**itch.io-only** steps so automated Linux runs never block on Windows tooling or manual store uploads.

Related canonical runbooks:

- Full timed release runbook: `docs/RELEASE_CHECKLIST.md`
- Packaging runbook and contract: `docs/release/PACKAGING.md`
- Store page copy and metadata: `docs/release/ITCH_IO_RELEASE_CHECKLIST.md`
- Windows-only manual QA (`W1`–`W6`): `docs/windows-verification.md`
- Release boundaries and versioning policy: `docs/RELEASE_PROCESS.md`
- Release notes ledger: `CHANGELOG.md`

Status vocabulary (`docs/stages/03_qa_and_export/CONTEXT.md`): `PASS`, `FAIL`, `BLOCKED`,
`NOT VERIFIED`. Work that did not run is never marked `PASS`.

---

## 1. Linux-Verifiable Packaging & Dry-Run (Automated / Cross-Platform)

These steps run cleanly on Linux with only Python 3 standard library (0 EUR, no Windows binary or
itch.io credentials required).

- [ ] Verify third-party notices and player docs are in sync:
  ```bash
  python3 scripts/generate_third_party_notices.py --check
  python3 tests/player_docs_check.py
  ```
- [ ] Run packaging regression checks:
  ```bash
  python3 tests/package_release_check.py
  python3 tests/test_itch_bundle.py
  python3 -m unittest tests/test_package_release.py
  ```
- [ ] Dry-run the version-stamped beta packager locally on Linux (produces a deterministic,
      non-shippable bundle using a placeholder `TheTwelfthAge.exe`, player docs from `docs/`,
      and `CHANGELOG.md`):
  ```bash
  python3 scripts/package_release.py \
    --dry-run \
    --date-stamp YYYYMMDD \
    --include-beta-docs \
    --output-dir game/export/release
  ```
- [ ] Confirm reproducibility: run the same command into a second output directory and confirm
      identical archive SHA256 and byte-identical `.zip` contents.
- [ ] Inspect `<build-name>.manifest.json` and `<build-name>.files.log` to verify no development,
      test, tool, cache, or secret files enter the bundle.

Expected bundle layout for `--date-stamp YYYYMMDD --include-beta-docs`:

```text
the-twelfth-age-beta-YYYYMMDD/
  .itch.toml
  TheTwelfthAge.exe
  CHANGELOG.md
  README.txt
  THIRD_PARTY_NOTICES.txt
  VERSION.txt
  docs/
    KNOWN_ISSUES.md
    PLAYER_GUIDE.md
the-twelfth-age-beta-YYYYMMDD.zip
the-twelfth-age-beta-YYYYMMDD.zip.sha256
the-twelfth-age-beta-YYYYMMDD.manifest.json
the-twelfth-age-beta-YYYYMMDD.itch.md
the-twelfth-age-beta-YYYYMMDD.files.log
```

> **Dry-run safety rule:** A `--dry-run` archive stamps `dry_run=true` in `VERSION.txt`, sets
> `"dryRun": true` in `*.manifest.json`, and places a `DO NOT UPLOAD` warning in `*.itch.md`.
> Never upload a dry-run bundle to itch.io.

---

## 2. Windows-Only Steps (Manual on Windows Release Host — Do NOT Run on Linux)

Status on Linux CI: **`NOT VERIFIED`** (non-blocking; requires Windows x64, Godot `4.7.2-stable`,
and Windows export templates).

- [ ] **[Windows-only]** Install pinned Godot `4.7.2-stable` console executable and matching
      Windows export templates under `tools/godot/`:
      ```powershell
      powershell -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -Step godot
      powershell -ExecutionPolicy Bypass -File scripts/fetch_export_templates.ps1
      ```
- [ ] **[Windows-only]** Confirm all P0 blockers in `docs/release/RELEASE_BLOCKERS.md` are closed
      and resolve or document open P1 metadata items (`P1-1` version stamp `0.3.0` vs `Open Beta v0.1`,
      `P1-8` Google Form feedback URL).
- [ ] **[Windows-only]** Run full release quality gates on the clean release commit:
      ```powershell
      powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite all
      python tests/controller_check.py
      ruff check
      gdlint game
      tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game --check-only --quit
      gitleaks detect --source .
      ```
- [ ] **[Windows-only]** Export the real self-contained Windows x64 executable (embedded PCK):
      ```powershell
      powershell -ExecutionPolicy Bypass -File scripts/export_windows.ps1
      ```
- [ ] **[Windows-only]** Assemble the shippable Windows release package (NO `--dry-run`):
      ```powershell
      python scripts/package_release.py `
        --executable game/export/windows/TheTwelfthAge.exe `
        --date-stamp YYYYMMDD `
        --include-beta-docs `
        --output-dir game/export/release
      ```
      *(Or omit `--date-stamp` / `--include-beta-docs` if shipping the minimal 5-file canonical
      `TheTwelfthAge-OpenBeta-v0.1-win64.zip` layout documented in `docs/release/PACKAGING.md`.)*
- [ ] **[Windows-only]** Re-run the packaging command into a second directory and verify identical
      archive SHA256.
- [ ] **[Windows-only]** Extract the release `.zip` into a fresh empty folder and verify the
      extracted binary:
      ```powershell
      powershell -ExecutionPolicy Bypass -File scripts/verify_export.ps1 `
        -ExePath "<fresh-folder>\TheTwelfthAge.exe"
      powershell -ExecutionPolicy Bypass -File scripts/verify_export.ps1 `
        -ExePath "<fresh-folder>\TheTwelfthAge.exe" -Interactive
      ```
- [ ] **[Windows-only]** Complete the 15-minute desktop playtest in
      `docs/qa/HUMAN_PLAYTEST_SCRIPT.md` (including SmartScreen **More info -> Run anyway** check
      and SHA256 comparison).
- [ ] **[Windows-only]** Capture and visually inspect final release screenshots:
      ```powershell
      python tests/release_screenshots.py -Interactive
      python tests/release_screenshots.py --check
      ```

---

## 3. itch.io-Only Steps (Owner-Only / Manual — Do NOT Run in Automation)

Status on Linux CI: **`NOT VERIFIED`** (non-blocking; owner-only with itch.io account, 0 EUR).

- [ ] **[itch.io-only]** Check current itch.io storefront policy on locally generated / AI-assisted
      assets (`docs/RELEASE_PROCESS.md` section 4) and record the check date in `CHANGELOG.md`.
- [ ] **[itch.io-only]** Populate the final commit hash, archive filename, byte size, archive
      SHA256, fresh-folder verdict, and playtest result in `CHANGELOG.md`.
- [ ] **[itch.io-only]** *(Optional CLI preview — does NOT upload)* Run butler dry-run against the
      real Windows build directory or `.zip`:
      ```powershell
      butler push --dry-run game/export/release/<build-name> <itch-user>/the-twelfth-age:windows
      ```
- [ ] **[itch.io-only]** Upload the verified Windows build to itch.io (choose one):
      - **Dashboard upload (default):** upload `<build-name>.zip` in the itch.io creator dashboard
        and mark it as **Windows (x64)**.
      - **Butler CLI upload (owner-invoked only):**
        ```powershell
        butler push game/export/release/<build-name> <itch-user>/the-twelfth-age:windows
        ```
- [ ] **[itch.io-only]** Configure the itch.io page (`docs/release/ITCH_IO_RELEASE_CHECKLIST.md`):
      - Title: `The Twelfth Age - Open Beta v0.1`
      - Classification: `Game` / Kind: `Downloadable` / Pricing: `No payments (Free)` (0 EUR)
      - Paste verified store copy, controls table, SmartScreen note, screenshots, and feedback
        form URL.
- [ ] **[itch.io-only]** Keep visibility **Draft** or **Restricted**, download the `.zip` in a
      fresh browser session, verify the downloaded SHA256 matches `*.zip.sha256`, extract to a
      fresh folder, confirm launch to menu + battle, then switch visibility to **Public**.
