# Changelog

All notable changes to Age Evolution are documented in this file.
The format follows Keep a Changelog, and this project labels its beta releases
with `0.x` versions.

## [0.1.0] - 2026-12-13

Open Beta v0.1. Distributed as a free Windows x64 `.zip` on itch.io
(`Age Evolution - Open Beta v0.1`). Offline, single-player only.

### Added

- Three eras, each with a Melee / Ranged / Heavy roster of three units
  (9 units total): Mythic Dawn (Temple Guard, Sun Archer, Minotaur),
  Arcane Empire (Aegis Paladin, Arcane Alchemist, War Automaton),
  Orbital Sci-Fi (Plasma Blade Trooper, Railgun Marksman, Cyber-Colossus).
- One mountable turret per era on base tower slots: Olympus Ballista,
  Sunfire Obelisk, Ion Defense Pod. Turrets can be sold for a partial refund.
- Base reinforcement that raises the base health pool.
- One era special per era (Wrath of the Sky, Solar Cataclysm, Orbital Strike),
  fired with `Space`.
- Era advancement gated by experience only; gold does not buy era-ups.
- Enemy AI with five difficulty tiers (Initiate, Soldier, Veteran, Tactician,
  Grandmaster); new matches default to Veteran.
- Supplies economy with trickle income, kill bounties, a production queue,
  and a population cap; long matches end by base destruction through
  symmetric attrition, not by the clock.
- Original pixel-art presentation (AE Heavy Ink rules): unit sheets, era
  backdrops, base damage states, tower-mounted turret sprites, pixel era
  special effects, and a pixel 9-slice HUD.
- Main menu with a first-battle briefing, a field guide, settings (volume,
  mute, fullscreen, effects, screen shake, trails, reduced motion), and a
  credits & licences screen. Settings persist locally; a match in progress
  is not saved.
- End-of-match panel with result, match time, era reached, difficulty,
  units killed, and units trained.
- Keyboard and mouse controls for every battle action, plus `1x` / `2x`
  playback speed and `F11` fullscreen.

### Known limitations

- Windows x64 is the only beta target; the executable is not code-signed,
  so Windows SmartScreen may warn.
- No multiplayer, no mid-match save/load, no achievements, no further eras
  beyond the three shipped.
- Player-facing known issues, rough edges, and the FAQ are listed in
  `docs/KNOWN_ISSUES.md`.
