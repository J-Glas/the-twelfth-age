# Changelog

All notable changes to **The Twelfth Age** are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Canonical balance and tuning numbers live only in `game/data/*.json` and are not duplicated here.

## [0.1.0] - Unreleased (The Twelfth Age - Open Beta v0.1)

The SemVer product version is `0.1.0`; `Open Beta v0.1` remains the display and
packaging label.

### Security and privacy

- Added `SECURITY.md` with private vulnerability reporting and coordinated-disclosure guidance.
- Removed tracked scratch/probe files, hardened local-state ignores, and redacted workstation-specific paths and internal infrastructure references from active project files.
- Bounded guide-profile reads to 64 KiB, handled read failures safely, and removed local storage paths from write-error messages.
- Completed the active-name rebrand cleanup while preserving explicitly allowed historical records and deterministic identifiers.

### CI and release tooling

- Added Linux quality, Godot, test-suite, and Gitleaks gates with pinned actions and a read-only workflow token.
- Fixed the Gitleaks checkout to include full history so merge-commit ranges can be scanned.
- Pinned Python development tools and enforced SHA512 verification for Godot and export-template downloads.
- Aligned Godot project and Windows export metadata with the changelog on version `0.1.0`; final binary verification remains pending.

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

### Fixed

- Deferred `--selftest` until scene setup completed, isolated headless audio during soak/smoke runs, and made smoke-test teardown more robust.
- Measured soak memory after warm-up while retaining the existing growth and absolute-memory limits.

### Known Limits & Unverified Release Items

- Open beta scope excludes Endless Mode, a fourth era, mid-match save/load, achievements, multiplayer, Steam builds, and non-Windows platforms.
- Windows release build (`TheTwelfthAge.exe`), fresh-folder verification (`scripts/verify_export.ps1`), 15-minute desktop playtest (`docs/qa/HUMAN_PLAYTEST_SCRIPT.md`), release screenshots, itch.io AI-asset disclosure policy check, and itch.io/butler upload are **NOT VERIFIED** until executed on the Windows release host (see `docs/release-checklist.md`).
- itch.io publication and the public feedback channel are pending owner decision.
