# Changelog

All notable changes to **The Twelfth Age** are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Canonical balance and tuning numbers live only in `game/data/*.json` and are not duplicated here.

## [0.4.0] - 2026-12-14 (The Twelfth Age - Open Beta v0.2)

### Added

- **12 playable eras**, visible in the menus, field guide and HUD era counter (x/12),
  each with exactly three units (Melee, Ranged, Heavy), three turret choices and an era
  special. Advancing immediately unlocks the new roster, clears earlier-era units on
  both sides, fully refunds their queued orders, and keeps built turrets in place.
- **Age-of-War-1-style HUD**: bottom bar uses the full screen width, unit cards are big
  icon + gold price with clear `1`/`2`/`3` hotkey badges (turrets `Q`/`W`/`T`), and the
  top strip now shows the **enemy's gold and experience** next to your own.
- **True fullscreen** that uses the whole screen without black side bars, including
  wider-than-16:9 windows.
- **Audio sliders 0-100%** for Master, SFX, Ambience and Music in the main-menu and
  pause settings, applied live and saved between sessions. (Music previously stopped
  at 50% and ambience at 60% in the pause sheet.)

### Changed

- **Turret range roughly quadrupled** to Age-of-War-1 proportions, so a mounted turret
  covers a long stretch of the lane instead of only its own doorstep.
- **Sharper UI text**: interface fonts are properly antialiased/hinted again (pixel-art
  sprites stay nearest-neighbour), and small HUD labels are larger.
- Version stamps aligned: `game/project.godot` and the Windows export preset both carry
  `0.4.0`; the store label is Open Beta v0.2.
- One-command release build on Linux and Windows (`scripts/build_itch_bundle.py`):
  Godot import + Windows export + packaging, producing the Windows ZIP, the standalone
  `.exe`, SHA256, manifest and itch.io channel notes from the same build.

### Fixed

- Shooting animation and damage now land together: projectiles spawn and melee damage
  applies at the release/impact frame instead of at the first animation frame.
- Mouse edge-scrolling to the right works reliably, including at the extreme screen
  edge and in fullscreen.

### Known Limits

- Art and music for the newest eras reuse (alias) the nearest delivered era sheets and
  loops until era-specific assets ship; names, stats and rosters are final for this beta,
  some pictures and tracks are placeholders. See `docs/KNOWN_ISSUES.md`.
- Open beta scope excludes Endless Mode, mid-match save/load, achievements,
  multiplayer, Steam builds, and non-Windows platforms.
- The executable is not commercially code-signed; Windows SmartScreen may warn.
- itch.io publication is an owner step; this build is the downloadable Windows ZIP.

## [0.3.0] - 2026-12-14 (The Twelfth Age - Open Beta v0.1)

### Added

- Offline single-player 2D lane-war game built on Godot `4.7.2-stable` (Compatibility renderer) for Windows x64 (`.zip`).
- Mythic Dawn, Arcane Empire, and Orbital Sci-Fi each offer exactly three units (Melee, Ranged, Heavy), three turret choices, and an era special.
- Advancing immediately unlocks the new roster, clears earlier-era units on both sides, and fully refunds their queued orders. Built turrets remain in place.
- Difficulty tiers are Easy, Normal, Harder (default), Nightmare, and Impossible. Music and sound effects (SFX) are on by default.
- Pixel-art visual pass (`NEAREST` filtering, mipmaps off): unit sprite sheets, era backdrops, tower-mounted turrets, base damage states, pixel era-special VFX, and 9-slice pixel HUD.
- Experience-only era advancement (`R`), gold economy for units/turrets/reinforcement/specials, mouse-first controls with keyboard shortcuts, local presentation settings, and end-of-match summary stats.
- Player documentation (`docs/PLAYER_GUIDE.md`, `docs/KNOWN_ISSUES.md`, `docs/release/PLAYER_README.txt`) and third-party notices (`game/THIRD_PARTY_NOTICES.txt`).
- Reproducible release packaging (`scripts/package_release.py`) producing a version-stamped distributable folder, deterministic ZIP archive, `.sha256` checksum, JSON manifest, `.itch.toml`, channel notes, and file inclusion/exclusion log, with Linux `--dry-run` support and `docs/release-checklist.md`.
