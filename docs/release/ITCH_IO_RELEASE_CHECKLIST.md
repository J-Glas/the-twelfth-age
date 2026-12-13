# Age Evolution — itch.io upload rehearsal

Use the [page copy and media list](ITCH_BETA_KIT.md). Start each command block
at the repository root on the same release commit. Stop on any failed check.
Keep the project in Draft or Restricted throughout. This rehearsal ends before
any upload or publication. Only Jens handles a later release after the
[release blockers](RELEASE_BLOCKERS.md) close.

1. **Linux-verifiable** — Record `git rev-parse HEAD` and confirm
   `git status --short` is clean. Run the packaging checks with Python 3.11+
   and retain their results. Fixtures exercise packaging without a Windows build.

   ```sh
   python3 tests/package_release_check.py
   python3 tests/test_package_release.py
   python3 tests/test_itch_bundle.py
   python3 scripts/generate_third_party_notices.py --check
   ```

2. **Windows-only/manual** — With the pinned Godot console and export templates
   installed under `tools/godot/`, build the issue #9 player bundle. Use this
   output throughout, keeping it separate from the W1 build in `game/export/release/`.

   ```powershell
   python scripts/build_itch_bundle.py --channel windows
   ```

3. **Linux-verifiable** — With the Windows artifacts present, verify the checksum
   and ZIP integrity. Compare the listing with the adjacent manifest. Expect only
   `.itch.toml`, `AgeEvolution.exe`, `README.txt`, `THIRD_PARTY_NOTICES.txt` and
   `VERSION.txt` at the root. Reject placeholders and any dry-run package.

   ```sh
   cd game/export/itch
   build=AgeEvolution-OpenBeta-v0.1-win64
   sha256sum -c "$build.zip.sha256"
   python3 -m zipfile -t "$build.zip"
   python3 -m zipfile -l "$build.zip"
   cat "$build.manifest.json" "$build/VERSION.txt"
   ```

4. **Linux-verifiable** — Compare the product version in `VERSION.txt` with
   `config/version` in `game/project.godot` and the Windows file/product stamps in
   `game/export_presets.cfg`. Record the internal stamp separately from the public
   `v0.1` label. Flag the current `0.3.0` discrepancy for resolution before release.
   Confirm `itch_channel=windows`. Keep the channel stable across updates and use
   [Butler's user version](https://itch.io/docs/butler/pushing.html) for the public label.

5. **Windows-only/manual** — Extract the checked ZIP to a fresh folder and run
   [fresh-folder verification](PACKAGING.md#windows-only-verification-after-packaging)
   and the [desktop playtest](../qa/HUMAN_PLAYTEST_SCRIPT.md). Keep this extraction
   for the preview. Follow the [screenshot procedure](../stages/03_qa_and_export/CONTEXT.md)
   and inspect the title crop, HUD and gallery frames before approval.

   ```powershell
   python tests/release_screenshots.py -Interactive
   ```

6. **Linux-verifiable** — With the captured files in `reports/_release_screenshots/`,
   run `python3 tests/release_screenshots.py --check`. Reject missing or invalid images.

7. **Windows-only/manual** — In the owner's itch.io dashboard, confirm the account
   can edit the intended draft. Copy the owner and project slug from its URL.
   Check the page fields, comments, Windows platform, cover and gallery against
   the kit locally. Record the current AI asset disclosure requirements and date.
   **P1-8 — BLOCKED** until the owner supplies the confirmed Google Form link.
   Before publication, open the link from “Feedback and bug reports” in a private
   browser window and verify that players can access the form without owner permissions.
   Confirm that comments are enabled as a fallback.
   Check any existing channel named `windows` belongs to this project and platform.
   Leave the dashboard unchanged.

8. **Windows-only/manual** — On the release host, check the installed Butler help
   for both flags before previewing. Enter the actual dashboard values and the
   extracted directory containing `.itch.toml`. Never enter credentials here.
   Ignore any live push example in the generated `.itch.md` notes.

   ```powershell
   butler version
   butler push --help
   $owner = Read-Host 'itch.io owner'
   $slug = Read-Host 'Project slug'
   $folder = Read-Host 'Fresh extraction directory'
   butler push --dry-run "$folder" "${owner}/${slug}:windows" --userversion v0.1
   ```

9. **Windows-only/manual** — Require exit code zero and the same five root files
   as step 3, including the hidden manifest. Confirm no new build appeared.
   The [dry run](https://github.com/itchio/butler/blob/master/cmd/push/push.go)
   returns before authentication, so server write access and downloads remain
   **NOT VERIFIED**. Record the commit, commands, ZIP hash, target, version,
   approved media names and PASS/FAIL/BLOCKED/NOT VERIFIED per step in the PR.
   Stop here.
