# itch.io Release Checklist — Age Evolution Open Beta v0.1

This document prepares the Windows Open Beta v0.1 release on itch.io.
The agent does not upload files to itch.io.
Jens completes the upload after all P0 blockers close.

## 1. Release Metadata

| Field | Value | Notes |
| --- | --- | --- |
| Release Title | `Age Evolution - Open Beta v0.1` | Locked beta name in `docs/factory/BETA_DECISIONS.md` |
| Version Label | `v0.1` (Open Beta) | Binary stamps `0.3.0` (`project.godot` + `export_presets.cfg`); align before upload |
| Platform | Windows x64 (`.zip`) | No macOS, Linux, Web, or Steam build in beta scope |
| Price | Free (`0 EUR`) | No paid tiers or microtransactions |
| Engine | Godot `4.7.2-stable` | Compatibility renderer (`gl_compatibility`) |
| Archive File | `AgeEvolution-OpenBeta-v0.1-win64.zip` | Built by `python scripts/package_release.py` after `scripts/export_windows.ps1` |
| Archive Contents | `.itch.toml`, `AgeEvolution.exe`, `README.txt`, `THIRD_PARTY_NOTICES.txt`, `VERSION.txt` | Only these 5 player files at the ZIP root; `.itch.toml` stays at the top level for itch.io |

## 2. Ready-to-Paste Store Page Copy

### Short Tagline

Command three eras of war in one lane. Build your army, mount turrets, advance your age, and break the enemy base.

### Full Description

**Age Evolution** is an offline single-player 2D lane-war game.
Two bases face each other across one battlefield.
Supplies trickle in over time.
Train soldiers, defend your tower with turrets, unlock stronger eras, and destroy the enemy base before yours falls.

**Open Beta v0.1 includes three eras and nine units:**

- **Mythic Dawn:** Melee, Ranged, Heavy
- **Arcane Empire:** Melee, Ranged, Heavy
- **Orbital Sci-Fi:** Melee, Ranged, Heavy

**Features in this beta:**

- Offline single-player skirmishes against five AI difficulty tiers.
- Automatic lane combat with unit roles, counters, and cross-era power jumps.
- Base turrets and era special abilities.
- Mouse-first play with keyboard shortcuts.

**Beta Scope and Hard Cuts:**

This build is an early Open Beta slice.
It does not include Endless Mode, a 4th era, mid-match save or load, achievements, multiplayer, extra languages, or an in-game survey.

**Send Feedback:**

Play two or three matches and share your notes here: `[INSERT GOOGLE FORM URL]`

### Controls (Verify Against Final Merged Build Before Publishing)

| Input | Action |
| --- | --- |
| Left-click a unit card | Pay for that unit and place it in the training queue |
| `1`, `2`, `3` | Train the first three visible unit cards; later cards print their own shortcut |
| Left-click a filled queue slot | Cancel that order for a full refund |
| `A` / `D` or Left / Right arrows | Pan the camera along the lane |
| Mouse at the left or right window edge | Pan the camera |
| Drag the battlefield with a mouse button | Pan the camera |
| Click or drag the overview strip | Move the view along the whole lane |
| `Q` | Mount a defensive turret on your base tower |
| `E` | Sell a mounted turret for a partial refund |
| `B` | Reinforce the base |
| `R` | Advance to the next era when you have enough experience |
| `Space` | Fire the era special when it is charged and affordable |
| `V` | Toggle combat effects and damage numbers |
| `Esc` | Pause or resume during a match; after the match, return to the main menu |
| Pause button | Pause or resume during a match |
| `F11` | Toggle fullscreen |
| Restart button | Restart the match |
| `Enter` | Start a match from the main menu |

The speed button beside the clock switches between normal and double playback speed.

### Install and SmartScreen Note for Players

1. Download `AgeEvolution-OpenBeta-v0.1-win64.zip`.
2. Extract the full archive into a new folder.
3. Run `AgeEvolution.exe`.
4. This beta build does not carry a paid Windows code-signing certificate. If Windows Defender SmartScreen shows a warning, click **More info**, then click **Run anyway**.
5. Read `THIRD_PARTY_NOTICES.txt` in the game folder or open **Credits & Licences** in the main menu.

## 3. Screenshot and Store Art Checklist

Capture final itch.io screenshots only after `#3` (pixel-art integration) merges.
Do not publish provisional placeholder screenshots on the live store page.

| Slot | Target Size / Content | Current Placeholder in `reports/screenshots/` | Status |
| --- | --- | --- | --- |
| Cover image | `630x500` px clean title/battle shot | `beta_t003_menu.png` (needs crop to `630x500`) | `NOT VERIFIED` (wait for `#3`) |
| Main menu | Menu, title, difficulty select | `beta_t003_menu.png` | Placeholder only |
| Era 1 battle | `Mythic Dawn` clash + pixel HUD | `beta_t005_era0.png` | Placeholder only (needs `#3` units) |
| Era 2 battle | `Arcane Empire` clash + pixel HUD | `beta_t005_era1.png` | Placeholder only (needs `#3` units) |
| Era 3 battle | `Orbital Sci-Fi` clash + pixel HUD | `beta_t005_era2.png` | Placeholder only (needs `#3` units) |
| Era Special VFX | Active Era Special pixel effect | `beta_t004_era0_vfx.png` | Placeholder only |
| Turrets | Mounted turrets firing on base | `beta_t006_turret_era0.png` | Placeholder only (needs `T-006`) |
| End screen | Victory/Defeat summary panel | None captured yet | `NOT VERIFIED` (needs `T-011`) |

Capture commands after `#3` merges:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/shoot.ps1 -Scene menu -Out itch_menu.png -Reimport
powershell -ExecutionPolicy Bypass -File scripts/shoot.ps1 -Scene battle -Era 0 -Sim 45 -Out itch_era0.png
powershell -ExecutionPolicy Bypass -File scripts/shoot.ps1 -Scene battle -Era 1 -Sim 45 -Out itch_era1.png
powershell -ExecutionPolicy Bypass -File scripts/shoot.ps1 -Scene battle -Era 2 -Sim 45 -Out itch_era2.png
powershell -ExecutionPolicy Bypass -File scripts/shoot.ps1 -Scene battle -Era 0 -Special 1 -Out itch_special.png
powershell -ExecutionPolicy Bypass -File scripts/shoot.ps1 -Scene battle -Era 0 -Turrets 2 -Out itch_turrets.png
```

## 4. Build, Verification, and Upload Steps (Manual by Jens)

1. Merge PRs in order (`#7` -> `#3` -> `#4`, plus any approved follow-up PRs).
2. Confirm clean `master` checkout and close all P0 items in `docs/release/RELEASE_BLOCKERS.md`.
3. Build the executable and package the release ZIP from a clean state:

   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts/export_windows.ps1
   python scripts/package_release.py
   ```

   If Godot lives outside `tools/godot/`, pass `-GodotPath <path-to-Godot_v4.7.2-stable_win64_console.exe>` to `export_windows.ps1`. See `docs/release/PACKAGING.md` for exact outputs and Windows-only verification steps.
4. Read `game/export/release/AgeEvolution-OpenBeta-v0.1-win64.zip.sha256`, `game/export/release/AgeEvolution-OpenBeta-v0.1-win64.manifest.json`, and `game/export/release/AgeEvolution-OpenBeta-v0.1-win64.itch.md`.
5. Extract `AgeEvolution-OpenBeta-v0.1-win64.zip` into a fresh desktop folder, run `scripts/verify_export.ps1 -ExePath <extracted-exe>`, and complete the 15-minute playtest in `docs/qa/HUMAN_PLAYTEST_SCRIPT.md`.
6. Check the current itch.io policy for AI-assisted or locally generated asset disclosure (`docs/RELEASE_PROCESS.md` section 4) and record the check date.
7. Open the itch.io project dashboard:
   - Set **Title** to `Age Evolution - Open Beta v0.1`.
   - Set **Classification** to `Game` and **Kind of project** to `Downloadable`.
   - Set **Pricing** to `No payments (Free)`.
   - Upload `AgeEvolution-OpenBeta-v0.1-win64.zip` and mark the file as **Windows**.
   - Paste the store copy, upload final screenshots after `#3`, and insert the external Google Form URL.
   - Set visibility to **Restricted** or **Draft** first, test one fresh download from itch.io, then switch to **Public**.

### 4b. Windows itch.io build (issue #9)

From a clean Windows checkout with the pinned Godot console and matching export templates
installed under `tools/godot/`, run

```powershell
python scripts/build_itch_bundle.py
```

This runs the headless release export and stops on failure. The player ZIP is
`game/export/itch/AgeEvolution-OpenBeta-v0.1-win64.zip`. Its root contains the embedded-PCK
executable and itch play action. Check the adjacent checksum, file log and channel notes
before following [fresh extraction and launch verification](PACKAGING.md#windows-only-verification-after-packaging).
Upload is manual. The legacy Python `build_bundle` source snapshot is unsuitable for distribution.
