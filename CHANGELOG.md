# Changelog

All notable changes to **The Twelfth Age** are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Canonical balance and tuning numbers live only in `game/data/*.json` and are not duplicated here.

## [0.1.0-beta] - Unreleased (The Twelfth Age - Open Beta v0.1)

### Documentation and repository hygiene

- Rewrote the README around the current three-era build with Linux/Windows setup,
  test, export, licence, AI-provenance, and owner-gated release instructions.
- Added contributor guidelines, a Contributor Covenant code of conduct, issue
  forms, a pull-request template, and shared editor settings.
- Archived historical root audit/run reports and removed scratch/probe files;
  updated references and ignore rules for local editor/controller state.
- Reconciled MIT and third-party notices, including the CC0 Cryptkin Free source
  for derived unit sprites and the original synthesized audio provenance.
- Documented repository size, largest blobs, and the decision not to migrate to
  Git LFS in this change.
- Completed the active-name rebrand cleanup and added an explicit allowance checker for historical records, deterministic seeds, external repositories, and the legacy Windows save directory.

### Added

- Offline single-player 2D lane-war game built on Godot `4.7.2-stable` (Compatibility renderer) for Windows x64 (`.zip`).
- Mythic Dawn, Arcane Empire, and Orbital Sci-Fi each offer exactly three units (Melee, Ranged, Heavy), three turret choices, and an era special.
- Advancing immediately unlocks the new roster, clears earlier-era units on both sides, and fully refunds their queued orders. Built turrets remain in place.
- Difficulty tiers are Easy, Normal, Harder (default), Nightmare, and Impossible. Music and sound effects (SFX) are on by default.
- Pixel-art visual pass (`NEAREST` filtering, mipmaps off): unit sprite sheets, era backdrops, tower-mounted turrets, base damage states, pixel era-special VFX, and 9-slice pixel HUD.
- Experience-only era advancement (`R`), gold economy for units/turrets/reinforcement/specials, mouse-first controls with keyboard shortcuts, local presentation settings, and end-of-match summary stats.
- Player documentation (`docs/PLAYER_GUIDE.md`, `docs/KNOWN_ISSUES.md`, `docs/release/PLAYER_README.txt`) and third-party notices (`game/THIRD_PARTY_NOTICES.txt`).
- Reproducible release packaging (`scripts/package_release.py`) producing a version-stamped distributable folder, deterministic ZIP archive, `.sha256` checksum, JSON manifest, `.itch.toml`, channel notes, and file inclusion/exclusion log, with Linux `--dry-run` support and `docs/release-checklist.md`.

### Known Limits & Unverified Release Items

- Binary version metadata in `game/project.godot` and `game/export_presets.cfg` currently stamps `0.3.0` while the store label is `Open Beta v0.1` (`P1-1` in `docs/release/RELEASE_BLOCKERS.md`).
- Open beta scope excludes Endless Mode, a fourth era, mid-match save/load, achievements, multiplayer, Steam builds, and non-Windows platforms.
- Windows release build (`TheTwelfthAge.exe`), fresh-folder verification (`scripts/verify_export.ps1`), 15-minute desktop playtest (`docs/qa/HUMAN_PLAYTEST_SCRIPT.md`), release screenshots, itch.io AI-asset disclosure policy check, and itch.io/butler upload are **NOT VERIFIED** until executed on the Windows release host (see `docs/release-checklist.md`).
- itch.io publication and the public feedback channel are pending owner decision.
