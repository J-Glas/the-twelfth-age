# Windows-only verification — manual QA, non-blocking for the night run

Release target: Windows x64 `.zip` on itch.io (`The Twelfth Age - Open Beta v0.1`, see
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

Scope of this runbook (W1–W6, all non-blocking manual QA): W1 local Windows build of the
itch.io package, W2 itch.io butler upload dry-run, W3 manual default-match playtest
(including era 1 and the 10–15 minute pacing feel), W4 input/controller check, W5 animation
visual check for the key units, W6 release-evidence screenshots and where to attach them.
Every automated counterpart lives in `tests/` and is cross-referenced per step so nothing is
double-owned (see the ownership table at the end).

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
output `game/export/windows/TheTwelfthAge.exe`) and then `scripts/verify_export.ps1`
(`--selftest` plays a full match inside the shipped binary). If Godot lives outside
`tools/godot/`, pass `-GodotPath` / `-TemplatesDir` (see `docs/RELEASE_CHECKLIST.md` step 1
for the manual-download fallback, blocker `P1-5`).

Expected evidence:

- JSON line `"suite": "package_windows_zip", "status": "PASS"` with `freshFolderStatus: PASS`.
- Artefacts `game/export/release/TheTwelfthAge-OpenBeta-v0.1-win64.zip`,
  `.zip.sha256`, `.manifest.json`; the ZIP contains exactly `TheTwelfthAge.exe`, `README.txt`,
  `THIRD_PARTY_NOTICES.txt`.

## W2 — itch.io butler push dry-run (non-blocking manual QA)

Preview the upload with the itch.io CLI **without uploading anything** (requires `butler`
installed and an itch.io API key configured for the owner account on the Windows host;
0 EUR, no paid service):

```powershell
butler push --dry-run game/export/release/TheTwelfthAge-OpenBeta-v0.1-win64.zip <itch-user>/the-twelfth-age:windows
```

`--dry-run` lists the files butler would upload and creates no version on itch.io. Verify the
dry-run lists exactly the ZIP (file name and byte size match
`game/export/release/TheTwelfthAge-OpenBeta-v0.1-win64.zip.sha256` and `.manifest.json`), and
that the target channel is `windows`. The real `butler push` (no `--dry-run`) is an owner-only
step at the release moment (`docs/RELEASE_CHECKLIST.md` steps 9–10); this dry-run never
publishes anything.

## W3 — In-game visual pass on a real Windows desktop (non-blocking manual QA, owner: Jens)

1. Copy `TheTwelfthAge-OpenBeta-v0.1-win64.zip` to the Windows desktop, extract into a **new,
   empty folder**, run `TheTwelfthAge.exe` (SmartScreen: **More info** → **Run anyway**).
2. Complete the full 15-minute playtest in `docs/qa/HUMAN_PLAYTEST_SCRIPT.md`, recording
   `PASS` / `FAIL` / `BLOCKED` per timed step — menu, difficulty select, battle load, queue
   and gold, turrets, pause, era special, advance era, window resize, end screen, restart,
   settings persistence.
3. Default-match pacing feel: play one full match on the default difficulty (Veteran, see
   `game/data/balance.json` `difficulty.default`). Record wall-clock start and end, confirm
   the match reaches **era 1** mid-match, and confirm it ends inside the **10–15 minute
   (600–900 s)** band configured in `game/data/balance.json` `match`. This is the human
   feel check on real hardware; the automated band assertion is owned on Linux CI by
   `tests/default_match_pacing_check.py` (with `tests/pacing_check.py` and
   `tests/duration_check.py` as the measurement suites) and `tests/test_playtest.py` for
   the queue/era-advance/pause guards — do not re-run those here.
4. Optional windowed-render check of the shipped binary:
   `powershell -ExecutionPolicy Bypass -File scripts/verify_export.ps1 -Interactive`
   (the only windowed pass; background runs are headless by policy, `AGENTS.md`).
5. Confirm the desktop copy hash matches the manifest:
   `Get-FileHash TheTwelfthAge-OpenBeta-v0.1-win64.zip -Algorithm SHA256`.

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

## W5 — Animation visual check for the key units (non-blocking manual QA, owner: Jens)

Scope: the nine shipped units (3 eras × Melee/Ranged/Heavy from `game/data/units.json`:
`mythic_hoplite`, `mythic_sun_archer`, `mythic_minotaur`, `arcane_paladin`,
`arcane_alchemist`, `arcane_automaton`, `orbital_blade`, `orbital_railgun`,
`orbital_colossus`) and the five cycles the game actually plays (`Battle.CYCLES` in
`game/scripts/battle.gd`: `idle`, `walk`, `attack`, `hit`, `death`).

The asset-level and wiring checks are **already owned by Linux CI** and must not be
duplicated here: `tests/animation_audit_check.py` (valid PNGs, frame counts, non-static
cycles, both teams, `art_library.gd`/`battle.gd` wiring) and `tests/animation_data_check.py`
(every unit declares all five states with positive frame counts in
`game/assets/units/units_manifest.json`). What CI cannot do is *see* the animation, so on
the Windows desktop:

1. In a real match on the shipped `.exe`, field at least one unit of each role in each era
   (advance eras with the XP-only advance, PR #29) and watch all five cycles for both the
   blue and the orange team.
2. Record `PASS` / `FAIL` per unit and cycle; note any frozen, missing, looping-wrong, or
   mis-timed cycle. A cycle you did not observe is `NOT VERIFIED`, never `PASS`.
3. Optional: capture one screenshot per era showing units mid-`attack` (attach per W6).

## W6 — Release-evidence screenshots and where to attach them (non-blocking, owner: Jens)

The queued **issue #10 smoke-test automation owns the headless evidence** on Linux CI — do
not duplicate it:

```bash
python tests/release_smoke.py                  # pass/fail; headless screenshots are PENDING, never taken
pytest tests/ -k smoke                         # == python tests/test_smoke_evidence.py
python tests/release_screenshots.py --check    # validates the 1280x720 evidence PNGs
```

That automation writes `reports/_smoke_evidence/<UTC timestamp>/` (one PNG per driven era
plus match end, and `summary.json` with timings). Those headless PNGs are labelled scripted
evidence frames, not rendered screenshots.

The **real windowed captures are Windows-only** and belong to this runbook:

```powershell
python tests/release_smoke.py -Interactive       # start / mid-match era 1 / end frames -> reports/_release_smoke/<UTC timestamp>/
python tests/release_screenshots.py -Interactive # menu, mythic_dawn, arcane_empire, orbital, victory -> reports/_release_screenshots/
python tests/era_animation_screenshots.py -Interactive # 3 animation frames per era -> artifacts/screenshots/
```

`era_animation_screenshots.py` is the capture automation for the pixel-art animation audit:
one burst of 3 frames per working era (stone/era 0, era 1, era 2) of a walking unit, written
to `artifacts/screenshots/era<N>_<name>_frame<i>.png`; `--check` validates the PNGs and that
the frames differ (motion evident). It needs a windowed Godot (headless has no rasteriser):
on display-less Linux it wraps itself in `xvfb-run -a`, on Windows it uses the pinned console
exe directly. `artifacts/` is git-ignored — attach or mention the paths in the PR, never
commit the PNGs.

Attach the evidence as follows: `reports/_*` is git-ignored (`.gitignore`), so **never
commit the PNGs** — attach the windowed captures from `reports/_release_smoke/` and
`reports/_release_screenshots/` plus their SHA256 hashes (`Get-FileHash <png> -Algorithm
SHA256`) to the release PR description, and reference them from the release notes
(`CHANGELOG.md` per `docs/RELEASE_PROCESS.md` §2). Visually inspect each frame on the
Windows desktop before attaching; record the hashes in the PR.

## What gates the night run (Linux CI) — ownership cross-reference

Only the automated, platform-independent checks gate the pipeline. They must stay green on
Linux CI (see `tests/README.md`):

```bash
python tests/balance_check.py
python tests/controller_check.py
# plus the other deterministic checks in tests/ and `ruff check` (pyproject.toml rule set)
```

Ownership map — each concern has exactly one owner, nothing is double-owned:

| Concern | Automated owner (Linux CI gates, `tests/`) | Windows-only manual owner (this runbook) |
| --- | --- | --- |
| itch bundle shape / release packaging rules | `tests/test_itch_bundle.py`, `tests/package_release_check.py` | W1 (actual Windows build + ZIP + fresh-folder verify) |
| itch.io upload dry-run | none — owner-only at the release moment (`docs/RELEASE_CHECKLIST.md` steps 9–10) | W2 (butler `--dry-run` only, never a real push) |
| Default-match playtest, era 1, 10–15 min pacing | `tests/default_match_pacing_check.py`, `tests/pacing_check.py`, `tests/duration_check.py`, `tests/test_playtest.py`, `tests/balance_check.py` | W3 (human playtest + pacing feel on the shipped `.exe`) |
| Input | `tests/controller_check.py` (headless agent-controller check, **not** a gamepad test) | W4 (physical gamepad/keyboard pass) |
| Unit animations | `tests/animation_audit_check.py`, `tests/animation_data_check.py` (assets, data, wiring) | W5 (visual cycle check in a real match) |
| Release evidence / screenshots | `tests/release_smoke.py`, `tests/test_smoke_evidence.py` (`pytest tests/ -k smoke`), `tests/release_screenshots.py --check` — the issue #10 automation | W6 (`-Interactive` windowed captures, attached to the PR) |

If any Windows-only item above is red or unrun at the release moment, record `BLOCKED` /
`NOT VERIFIED` in the release notes — never `PASS` — and proceed; the night run does not wait
on W1–W6.
