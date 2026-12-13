# Changelog

All notable changes to **Age Evolution** are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Canonical balance and tuning numbers live only in `game/data/*.json` and are not duplicated here.

## [0.1.0-beta] - 2026-12-13 (Age Evolution - Open Beta v0.1)

### Added

- Offline single-player 2D lane-war game built on Godot `4.7.2-stable` (Compatibility renderer) for Windows x64 (`.zip` distribution on itch.io, free / 0 EUR).
- Locked Open Beta roster: three eras (`Mythic Dawn`, `Arcane Empire`, `Orbital Sci-Fi`) across three roles (`Melee`, `Ranged`, `Heavy`) for nine playable units total, plus era turrets and era specials.
- XP-only era advancement (`R`, per PR #29): era advance is gated by an experience threshold that is not deducted; gold is never spent on era advancement. Advancing does not yet clear previous-era units (see Known Limits).
- Sun Archer role (issue #24): Mythic Dawn's Sun Archer is a cloth-armour counter (`preferred_target: cloth`) that hunts unarmoured enemies from behind the melee front and kites at `kite_radius` 70 while firing; its stat line is unchanged.
- Pacing target (issue #25): a default-tier (`Veteran`) match is designed to last 10-15 minutes (600-900 s, asserted by `tests/pacing_check.py`); matches always end on a destroyed base, never on the 1200 s clock.
- Pixel-art visual pass (`NEAREST` filtering, mipmaps off): unit sprite sheets, era backdrops, tower-mounted turrets, base damage states, pixel era-special VFX, and 9-slice pixel HUD.
- Gold economy for units/turrets/reinforcement/specials, five AI difficulty tiers defaulting to `Veteran`, mouse-first controls with keyboard shortcuts, local presentation settings, and end-of-match summary stats.
- Player documentation (`docs/PLAYER_GUIDE.md`, `docs/KNOWN_ISSUES.md`, `docs/release/PLAYER_README.txt`) and third-party notices (`game/THIRD_PARTY_NOTICES.txt`).
- Reproducible release packaging (`scripts/package_release.py`) producing a version-stamped distributable folder, deterministic ZIP archive, `.sha256` checksum, JSON manifest, `.itch.toml`, channel notes, and file inclusion/exclusion log, with Linux `--dry-run` support and `docs/release-checklist.md`.

### Known Limits & Unverified Release Items

- Match pacing is not yet at target: automated default-tier matches measured 4.6-5.2 minutes against the 10-15 minute target (issue #25; see `docs/KNOWN_ISSUES.md`).
- Binary version metadata in `game/project.godot` and `game/export_presets.cfg` currently stamps `0.3.0` while the store label is `Open Beta v0.1` (`P1-1` in `docs/release/RELEASE_BLOCKERS.md`).
- Open beta scope excludes Endless Mode, a fourth era, mid-match save/load, achievements, multiplayer, Steam builds, and non-Windows platforms.
- Windows release build (`AgeEvolution.exe`), fresh-folder verification (`scripts/verify_export.ps1`), 15-minute desktop playtest (`docs/qa/HUMAN_PLAYTEST_SCRIPT.md`), release screenshots, itch.io AI-asset disclosure policy check, and itch.io/butler upload are **NOT VERIFIED** until executed on the Windows release host (see `docs/release-checklist.md`).

### Release Record (Populate on Windows Release Host)

- Commit: `NOT VERIFIED`
- Engine: `Godot 4.7.2-stable`
- Archive: `NOT VERIFIED`
- Archive Size (bytes): `NOT VERIFIED`
- Archive SHA256: `NOT VERIFIED`
- Fresh-folder verification: `NOT VERIFIED`
- Desktop 15-minute playtest: `NOT VERIFIED`
- itch.io policy check date: `NOT VERIFIED`
- itch.io page URL: `NOT VERIFIED`
