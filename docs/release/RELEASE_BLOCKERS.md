# Release Blockers and Verification Report — Open Beta v0.1

Date: 2026-12-12  
Branch: `agy/issue-4` (based on `master` at `d508522`)  
Owner Scope: Issue `#4` (Windows export preset, reproducible ZIP packaging, fresh-folder check, itch.io checklist, blocker list).

## 1. Coordination Scope Notice

Per the owner coordination rule on issue `#4`:

- Full Godot test suite (`tests/run_suites.ps1 -Suite all`) and windowed runtime/render verification belong to issue `#7` (Codex).
- Pixel asset integration and final import settings belong to issue `#3` (Mistral Vibe).
- This report records only checks executed directly in this branch. Unexecuted items stay `NOT VERIFIED`.

## 2. Verification Results (Executed in This Branch)

| Check / Command | Status | Result / Evidence |
| --- | --- | --- |
| `scripts/package_windows_zip.ps1 -GodotPath "C:\Users\jensg\agentic-coding\age-evolution\tools\godot\Godot_v4.7.2-stable_win64_console.exe"` | `PASS` | Exported `AgeEvolution.exe` (`123.6 MB`), staged 3 files, built `AgeEvolution-OpenBeta-v0.1-win64.zip` (`56,645,413` bytes), extracted to temp folder, passed `verify_export.ps1` (`20` checks) |
| Reproducibility run (`scripts/package_windows_zip.ps1 -SkipBuild ...`) | `PASS` | Second build produced identical SHA256: `91dc6a3e051dc429f0166ac539544c35550fe2145beaafe31884551d8f829c77` |
| `python tests/controller_check.py` | `PASS` | `44` checks passed (`status: PASS`) |
| `python tests/balance_check.py` | `PASS` | `281` checks passed (`status: PASS`) |
| `python tests/asset_integrity.py` | `PASS` | `596` checks passed (`status: PASS`) |
| `python scripts/generate_third_party_notices.py --check` | `PASS` | `third-party notices are up to date with the registry` |
| `ruff check` | `PASS` | `All checks passed!` (exit `0`) |
| `gdlint game` | `PASS` | `Success: no problems found` (exit `0`) |
| `Godot --headless --path game --check-only --quit` | `PASS` | Exit `0` |
| `jscpd scripts/export_windows.ps1 scripts/verify_export.ps1 scripts/package_windows_zip.ps1 --silent` | `PASS` | Exit `0` (`2` small clones / `2.71%` in Godot path lookup) |
| `tests/run_suites.ps1 -Suite all` | `NOT VERIFIED` | Owned by issue `#7` (do not duplicate `#7` suite work) |
| Windowed Compatibility render (`verify_export.ps1 -Interactive`) | `NOT VERIFIED` | Background run only; interactive windowed pass belongs to `#7` and manual desktop playtest |
| `gitleaks` secret scan | `NOT VERIFIED` | `gitleaks` binary is not installed on this host |

### Verified ZIP Archive Contents

Archive: `game/export/release/AgeEvolution-OpenBeta-v0.1-win64.zip`  
Size: `56,645,413` bytes  
SHA256: `91dc6a3e051dc429f0166ac539544c35550fe2145beaafe31884551d8f829c77`

1. `AgeEvolution-OpenBeta-v0.1/AgeEvolution.exe` (`129,640,888` bytes, SHA256 `2437f9156f4e7948407564565e46fb1df1b3a886edd8072858aa3ce70981141b`)
2. `AgeEvolution-OpenBeta-v0.1/README.txt` (`1,946` bytes, SHA256 `5ff914a86a60128714dfbe4627b9c8d718d65cebe422dc70c866d4be994032f5`)
3. `AgeEvolution-OpenBeta-v0.1/THIRD_PARTY_NOTICES.txt` (`3,746` bytes, SHA256 `60186619f5eba22a9742c73ba50413f9e7be7950fb9a03e247ee2029648a9b35`)

Fresh-folder `--headless --selftest` verdict (`verify_export.ps1`):
- `status: PASS`, `checks: 20`
- Played `509.32s`, result `'victory'`, both sides reached era `0/0`, `70` units trained, restarted cleanly.
- Verified PE icon resource (`pe_icon_check.py --min-size 1024`), `THIRD_PARTY_NOTICES.txt` inside PCK, and PE/PCK metadata match (`Age Evolution`, `0.3.0`).
- Note: Godot printed one `add_child()` timing error and exit leak warnings (`1 Canvas RID`, `49 CanvasItem RIDs`, `361 ObjectDB instances`, `122 resources`) during `--selftest` exit; exit code was `0`.

## 3. Prioritized Blocker List

### P0 Blockers (Must Close Before itch.io Release)

| ID | Blocker | Owner / Ref | Current State | Required Action |
| --- | --- | --- | --- | --- |
| `P0-1` | Full Godot test suite and windowed runtime/render verification | `#7` (Codex) | `NOT VERIFIED` in `#4` | Review and merge `#7` first; confirm green suite and Compatibility render check |
| `P0-2` | Placeholder unit sprites (`Cryptkin` recolors) and pixel asset integration | `#3` / `T-002` | `TODO` | Merge `#3`, integrate 9 era units, pass `asset_integrity.py`, recapture itch.io screenshots |
| `P0-3` | Turret mounting onto base stack slots and era damaged base sprites | `T-006` / `AUDIT.md` A-05 | `TODO` | Complete `T-006` so turrets mount on base slots and damaged base variants load |
| `P0-4` | Critical/High QA regression bugs (`QA-01`, `QA-02`, `QA-04`, `QA-05`, `QA-08`) | `T-007` / `AUDIT.md` A-02 | `TODO` | Fix queue order-ID cancel, era double-press lock, full pause freeze, `step()` end return, responsive HUD anchors |
| `P0-5` | Core AoW1 gameplay and balance rules | `T-008` / `AUDIT.md` A-03 | `TODO` (current issue #240 baseline: Tier 2 Normal (`soldier`) is the default on the Easy / Normal / Harder / Nightmare / Impossible ladder; Easy inherits old Normal, Normal inherits old Harder, Harder requires mixed play, upper rungs gain explicit resource advantages, and mega units are counterable. Role counters, era power jumps and units-only specials remain) | Align the rest of `T-008`; keep the issue #240 ladder and mega evidence in `reports/issue240_balance_evidence.json` current. Section 2 preserves historical pre-#240 build evidence and is not the current balance baseline |
| `P0-6` | Locked Beta control scheme mismatch | `T-009` / `AUDIT.md` A-01 | `TODO` | Map `Space` to Era Special, `R` to Era Advance, `1/2/3` units, `Q/E` turrets, `Esc` Pause, mouse drag/edge pan |
| `P0-7` | Manual 15-minute desktop `.exe` playtest | Owner (`HUMAN_PLAYTEST_SCRIPT.md`) | `NOT VERIFIED` | Extract final ZIP to a fresh folder and complete all steps in `docs/qa/HUMAN_PLAYTEST_SCRIPT.md` |

### P1 Blockers and Decisions (Resolve Before Freeze or Document as Known Limits)

| ID | Item | Owner / Ref | Current State | Required Action |
| --- | --- | --- | --- | --- |
| `P1-1` | Version mismatch: binary stamps `0.3.0` while release target is `Open Beta v0.1` | Owner / `AUDIT.md` A-18 | `OPEN` | Decide whether `project.godot` + `export_presets.cfg` stamp `0.1.0` or keep `0.3.0`; both files must match |
| `P1-2` | Guide-lane scenes ship inside PCK (`game/scenes/guide/*`) | Owner / `AUDIT.md` A-09 | `OPEN` | Decide whether to keep Guide/Practice in Open Beta v0.1 or add `scenes/guide/*,scripts/guide/*` to `exclude_filter` |
| `P1-3` | Combat juice, settings, and End Screen stats (`T-010`, `T-011`) | `#6` / `AUDIT.md` A-20 | `TODO` | Add Master volume slider, Mute, Fullscreen toggle, and End Screen stats (`Time`, `Era`, `Difficulty`, `Kills`) |
| `P1-4` | `README.md` and `ITCH_BETA_KIT.md` doc drift | `#9` / `AUDIT.md` A-12 | `OPEN` | Merge `#9` to update eras (`Mythic Dawn`, `Arcane Empire`, `Orbital Sci-Fi`), controls, and remove old 10-question survey |
| `P1-5` | Fail-open toolchain downloads (`bootstrap.ps1`, `fetch_export_templates.ps1`) | `AUDIT.md` A-06 | `OPEN` | Enforce SHA512 verification (fail closed on missing or mismatched hash) |
| `P1-6` | `base_defence` missing from `-Suite all` and no CI workflow | `AUDIT.md` A-07 | `OPEN` | Include `base_defence` in `-Suite all` and add CI runner workflow |
| `P1-7` | `gitleaks` full-history secret scan not verified on this host | `#4` env limit | `NOT VERIFIED` | Run `gitleaks` on a host with `gitleaks` installed before public release |
| `P1-8` | External feedback Google Form URL missing | Owner | `OPEN` | Create Google Form and replace `[INSERT GOOGLE FORM URL]` on itch.io page |
