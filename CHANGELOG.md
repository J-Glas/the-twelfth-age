# Changelog

All notable changes to **Age Evolution** are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Canonical balance and tuning numbers live only in `game/data/*.json` and are not duplicated here.

## [0.1.0-beta] - 2026-12-13 (Age Evolution - Open Beta v0.1)

Open Beta v0.1. Distributed as a free Windows x64 `.zip` on itch.io
(`Age Evolution - Open Beta v0.1`). Offline, single-player only.

### Added

- Offline single-player 2D lane-war game built on Godot `4.7.2-stable` (Compatibility renderer) for Windows x64 (`.zip` distribution on itch.io, free / 0 EUR).
- Locked Open Beta roster: three eras (`Mythic Dawn`, `Arcane Empire`, `Orbital Sci-Fi`) across three roles (`Melee`, `Ranged`, `Heavy`) for nine playable units total, plus era turrets and era specials.
  - Mythic Dawn: Temple Guard, Sun Archer, Minotaur, with the Olympus Ballista turret and the Wrath of the Sky era special.
  - Arcane Empire: Aegis Paladin, Arcane Alchemist, War Automaton, with the Sunfire Obelisk turret and the Solar Cataclysm era special.
  - Orbital Sci-Fi: Plasma Blade Trooper, Railgun Marksman, Cyber-Colossus, with the Ion Defense Pod turret and the Orbital Strike era special.
- One mountable turret per era on base tower slots; turrets can be sold for a partial refund. Base reinforcement raises the base health pool.
- One era special per era, fired with `Space`.
- Experience-only era advancement (`R`); gold does not buy era-ups.
- Enemy AI with five difficulty tiers (Initiate, Soldier, Veteran, Tactician, Grandmaster); new matches default to `Veteran`.
- Supplies economy with trickle income, kill bounties, a production queue, and a population cap; long matches end by base destruction through symmetric attrition, not by the clock.
- Pixel-art visual pass (`NEAREST` filtering, mipmaps off): unit sprite sheets, era backdrops, tower-mounted turrets, base damage states, pixel era-special VFX, and 9-slice pixel HUD.
- Main menu with a first-battle briefing, a field guide, settings (volume, mute, fullscreen, effects, screen shake, trails, reduced motion), and a credits & licences screen. Settings persist locally; a match in progress is not saved.
- End-of-match panel with result, match time, era reached, difficulty, units killed, and units trained.
- Keyboard and mouse controls for every battle action, plus `1x` / `2x` playback speed and `F11` fullscreen.
- Player documentation (`docs/PLAYER_GUIDE.md`, `docs/KNOWN_ISSUES.md`, `docs/release/PLAYER_README.txt`) and third-party notices (`game/THIRD_PARTY_NOTICES.txt`).
- Reproducible release packaging (`scripts/package_release.py`) producing a version-stamped distributable folder, deterministic ZIP archive, `.sha256` checksum, JSON manifest, `.itch.toml`, channel notes, and file inclusion/exclusion log, with Linux `--dry-run` support and `docs/release-checklist.md`.

### Known Limits & Unverified Release Items

- Binary version metadata in `game/project.godot` and `game/export_presets.cfg` currently stamps `0.3.0` while the store label is `Open Beta v0.1` (`P1-1` in `docs/release/RELEASE_BLOCKERS.md`).
- Open beta scope excludes Endless Mode, a fourth era, mid-match save/load, achievements, multiplayer, Steam builds, and non-Windows platforms.
- Windows x64 is the only beta target. The executable is not code-signed, so Windows SmartScreen may warn.
- Windows release build (`AgeEvolution.exe`), fresh-folder verification (`scripts/verify_export.ps1`), 15-minute desktop playtest (`docs/qa/HUMAN_PLAYTEST_SCRIPT.md`), release screenshots, itch.io AI-asset disclosure policy check, and itch.io/butler upload are **NOT VERIFIED** until executed on the Windows release host (see `docs/release-checklist.md`).
- The 15-minute desktop playtest (`docs/qa/HUMAN_PLAYTEST_SCRIPT.md`), the release screenshots, the itch.io AI-asset disclosure policy check, and the itch.io upload are **NOT VERIFIED**. The windowed render check of the packaged build reports `PENDING` because the automated check runs headless.
- Player-facing known issues, rough edges, and the FAQ are listed in `docs/KNOWN_ISSUES.md`.
- See `docs/release-checklist.md` for the full owner sign-off list.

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
