# Windows-only verification — manual QA, non-blocking for the night run

Release target: Windows x64 `.zip` on itch.io (`Age Evolution - Open Beta v0.1`, see
`docs/RELEASE_CHECKLIST.md`). The night run executes on Linux CI, where the Windows-only
checks below **cannot run** (they need a Windows desktop, the Windows Godot console binary
and export templates under `tools/godot/`, and a human at the keyboard). None of them blocks
the automated pipeline: every item in this document is **non-blocking manual QA** to be done by
a human on a Windows machine before or at the release moment. The automated checks that **do**
gate the night run are the Python checks in `tests/` plus `ruff`, which must stay green on Linux
CI (see `tests/README.md`).

Owner legend: **agent** = can be run by an agent on a Windows host with the repo tooling;
**Jens** = owner-only (Windows desktop, itch.io account). The agent never uploads to itch.io
and never publishes.

Status vocabulary follows `docs/stages/03_qa_and_export/CONTEXT.md`: `PASS`, `FAIL`,
`BLOCKED`, `NOT VERIFIED`. Work that did not run is never marked `PASS`.

## W1 — Local Windows build (non-blocking manual QA)

Build the release binary and ZIP on a Windows host, from a clean checkout of the release
commit:

```powershell
# one-time tooling (installs Godot 4.7.2-stable console exe + Windows export templates)
powershell -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -Step godot
powershell -ExecutionPolicy Bypass -File scripts/fetch_export_templates.ps1

# build + package + fresh-folder verify in one command
powershell -ExecutionPolicy Bypass -File scripts/package_windows_zip.ps1
```

`package_windows_zip.ps1` runs `scripts/export_windows.ps1` (preset `Windows Desktop`,
output `game/export/windows/AgeEvolution.exe`) and then `scripts/verify_export.ps1`
(`--selftest` plays a full match inside the shipped binary). If Godot lives outside
`tools/godot/`, pass `-GodotPath` / `-TemplatesDir` (see `docs/RELEASE_CHECKLIST.md` step 1
for the manual-download fallback, blocker `P1-5`).

Expected evidence:

- JSON line `"suite": "package_windows_zip", "status": "PASS"` with `freshFolderStatus: PASS`.
- Artefacts `game/export/release/AgeEvolution-OpenBeta-v0.1-win64.zip`,
  `.zip.sha256`, `.manifest.json`; the ZIP contains exactly `AgeEvolution.exe`, `README.txt`,
  `THIRD_PARTY_NOTICES.txt`.

## W2 — itch.io butler push dry-run (non-blocking manual QA)

Preview the upload with the itch.io CLI **without uploading anything** (requires `butler`
installed and an itch.io API key configured for the owner account on the Windows host;
0 EUR, no paid service):

```powershell
butler push --dry-run game/export/release/AgeEvolution-OpenBeta-v0.1-win64.zip <itch-user>/age-evolution:windows
```

`--dry-run` lists the files butler would upload and creates no version on itch.io. Verify the
dry-run lists exactly the ZIP (file name and byte size match
`game/export/release/AgeEvolution-OpenBeta-v0.1-win64.zip.sha256` and `.manifest.json`), and
that the target channel is `windows`. The real `butler push` (no `--dry-run`) is an owner-only
step at the release moment (`docs/RELEASE_CHECKLIST.md` steps 9–10); this dry-run never
publishes anything.

## W3 — In-game visual pass on a real Windows desktop (non-blocking manual QA, owner: Jens)

1. Copy `AgeEvolution-OpenBeta-v0.1-win64.zip` to the Windows desktop, extract into a **new,
   empty folder**, run `AgeEvolution.exe` (SmartScreen: **More info** → **Run anyway**).
2. Complete the full 15-minute playtest in `docs/qa/HUMAN_PLAYTEST_SCRIPT.md`, recording
   `PASS` / `FAIL` / `BLOCKED` per timed step — menu, difficulty select, battle load, queue
   and gold, turrets, pause, era special, advance era, window resize, end screen, restart,
   settings persistence.
3. Optional windowed-render check of the shipped binary:
   `powershell -ExecutionPolicy Bypass -File scripts/verify_export.ps1 -Interactive`
   (the only windowed pass; background runs are headless by policy, `AGENTS.md`).
4. Confirm the desktop copy hash matches the manifest:
   `Get-FileHash AgeEvolution-OpenBeta-v0.1-win64.zip -Algorithm SHA256`.

A headless CI pass is never evidence that windowed rendering looks right
(`docs/stages/03_qa_and_export/CONTEXT.md`), which is why this step exists and is manual.

## W4 — Controller / gamepad input pass (non-blocking manual QA, owner: Jens)

The shipped build is mouse-first with keyboard shortcuts (`docs/release/ITCH_IO_RELEASE_CHECKLIST.md`
§2 controls table); there are no gamepad bindings in `game/project.godot`. Still, verify on the
Windows desktop that:

1. With an Xbox-style gamepad connected, the game starts and the menu is reachable without
   the mouse being required (Godot maps generic gamepad buttons); record what actually happens.
2. In battle, confirm no gamepad input causes an unintended action (stray unit order, pause,
   era advance). If the gamepad is inert, record that as the expected `PASS` for a mouse-first
   build.
3. Keyboard-only play of one full match using the shipped bindings, cross-checked against the
   controls table in `docs/release/ITCH_IO_RELEASE_CHECKLIST.md` §2.

Note the distinction: `tests/controller_check.py` is an **automated, headless** check of the
autonomous agent controller (`scripts/develop.py`) and runs on Linux CI; it is not a gamepad
test. This W4 step is the physical-input manual check and does not gate the night run.

## What gates the night run (Linux CI) — for contrast

Only the automated, platform-independent checks gate the pipeline. They must stay green on
Linux CI (see `tests/README.md`):

```bash
python tests/balance_check.py
python tests/controller_check.py
# plus the other deterministic checks in tests/ and `ruff check` (pyproject.toml rule set)
```

If any Windows-only item above is red or unrun at the release moment, record `BLOCKED` /
`NOT VERIFIED` in the release notes — never `PASS` — and proceed; the night run does not wait
on W1–W4.
