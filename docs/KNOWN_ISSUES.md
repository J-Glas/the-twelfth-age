# Known Issues and Player FAQ — The Twelfth Age Open Beta v0.2 (0.4.0)

Updated for the 2026-12-14 evening build (0.4.0, Open Beta v0.2): 12 eras, AoW1 HUD,
fullscreen, audio sliders, turret range x4, attack/damage sync, edge-scroll fix.

This file is a player-facing summary. It does not replace the internal release tracker
in `docs/release/RELEASE_BLOCKERS.md`.

## What works in Open Beta v0.2

- Offline single-player lane warfare against the AI: train units, fight down one lane,
  destroy the enemy base, and restart or return to the menu after victory or defeat.
- 12 eras, each shipping exactly three unit cards (Melee, Ranged, Heavy), three turret
  choices and an era special, listed in the menus and field guide. Key `4` is reserved
  by the shortcut map; no fourth unit card ships.
- Age-of-War-1-style HUD: full-width bottom bar, icon + gold-price unit cards with
  `1`/`2`/`3` hotkey badges, and the enemy's gold and experience shown at the top.
- True fullscreen without black side bars; Master/SFX/Ambience/Music volume sliders
  each go from 0 to 100% in the menu and pause settings.
- The pixel-art pass is integrated for the battlefield: unit sprite sheets, era
  backdrops, base damage states, tower-mounted turrets, pixel era-special effects, and
  a pixel 9-slice HUD. The project uses nearest-neighbour filtering and no mipmaps.
- Era advancement is gated by experience, not gold. Gold pays for units, turrets,
  base reinforcement, and era specials.
- Turrets mount in slots on the base tower and fight for their side.
- Five AI difficulty tiers are available: Easy, Normal, Harder, Nightmare, and
  Impossible. New matches default to Harder.
- Mouse-first play is supported, with keyboard shortcuts for every major battle action.
- Music and sound effects (SFX) are on by default.
- Settings for volume, mute, fullscreen, hit effects, screen shake, shot trails, and
  reduced motion are stored locally. No match state or telemetry is stored in that file.
- The end-of-match panel reports the result, match time, era reached, difficulty,
  units killed, and units trained.
- The current source build's main menu includes a first-battle briefing and a field guide.

## Current controls

| Input | Action |
| --- | --- |
| Left-click a unit card | Train that unit |
| `1`, `2`, `3` | Train the current era's three unit cards |
| `4` | Reserved by the shortcut map; no fourth unit card ships |
| Click a filled queue slot | Cancel the order for a full refund |
| `A` / `D` or Left / Right Arrow | Pan the camera |
| Mouse at the left/right screen edge | Pan the camera |
| Drag the battlefield with a mouse button | Pan the camera |
| Click or drag on the lane overview strip | Jump the camera along the lane |
| `Q`, `W`, `E` | Buy the current era's three turret choices |
| Click or tap Sell | Sell a turret for a partial refund |
| `Space` | Pause/resume |
| `-` / `+` | Decrease / increase playback speed in 0.25 steps (1.00x–4.00x) |
| `Enter` | Advance to the next era |
| `B` | Reinforce the base |
| `V` | Toggle dust, debris, and damage-number effects |
| Click or tap the era special | Fire the era special |
| `Esc` | After a match ends, open the main menu |
| `F11` | Toggle fullscreen |

## Known issues and rough edges

### Gameplay and balance

- **Sun Archer role (answered, not a stat line):** In the measured duel matrix the
  Mythic Dawn Sun Archer won 0 of 16 pairings, and stat-only fixes were measured
  and rejected because they broke higher-difficulty checks. The role is now a
  counter, not a bigger stat line: the Sun Archer declares `preferred_target: cloth`
  (`game/data/units.json`), so `_acquire_target` in `game/scripts/battle.gd` makes
  it hunt unarmoured bodies from behind the melee front, while its fire damage is
  wasted on plate and shields. It stays fragile in isolation - cloth armour means
  anything that reaches it deletes it - so it remains second-line support, never the
  front line. Its stat line is unchanged. As a movement trait it also declares
  `kite_radius: 70`: when an enemy closes inside that radius, `_unit_think` in
  `game/scripts/battle.gd` makes it back away at `move_speed` while still firing, so
  only faster melee (e.g. the era 2 Plasma Blade) actually reaches it.
  Source: issue `#24`; `docs/decisions/2026-12-13-default-tier-and-fun-check.md`;
  `docs/decisions/2026-12-13-sun-archer-lane-role.md`; `tests/sun_archer_role_check.py`.

- **Era specials:** The implementation treats a base inside the strike radius as a
  valid target. The beta rule says specials should be devastating to units only and
  not damage bases, so they are currently stronger against a pushed-in base than
  intended.
  Source: `T-008`; `game/scripts/battle.gd`.

- **Counter tuning:** The combat data already has attack/armour multipliers, but the
  task ledger still leaves the targeted 20-30% soft role counters and larger cross-era
  power jumps unclosed. Some fights may feel decided more by raw damage and lane
  collapse than by a clear counter choice.
  Source: issue `#5`; issue `#24`; `T-008`.

### Interface and layout

- **Window layout:** Fullscreen now fills the screen (no side bars) and the HUD adapts
  to wider windows, but very small or unusual window sizes can still crowd controls.
  Not every window size has been verified on real hardware.

- **Aliased art and music in the newest eras:** The 12-era ladder ships tonight, but
  era-specific sprite sheets, backdrops and music loops do not exist for every era yet.
  Those eras reuse (alias) the nearest delivered era's art and one of the five music /
  ambience loops. Rosters, names and stats are real; some pictures and tracks are
  placeholders until era-specific assets land.
- **Release metadata:** Executable and project both stamp `0.4.0`; the store label is
  Open Beta v0.2. The two numbers intentionally differ (product version vs beta label).

### Deliberate beta limits, not bugs

- Windows x64 is the only target for this beta package.
- The game is offline and single-player only.
- There is no multiplayer, Endless Mode, mid-match save/load, achievements,
  Steam build, or further language expansion beyond what is already present in the build.
- The beta executable is not commercially code-signed. Windows SmartScreen may warn;
  after checking that the file came from the official beta download, choose **More info**
  and then **Run anyway**.
- Settings persist locally, but a match in progress is not saved.

## Player FAQ

### What is the goal?

Destroy the enemy base before yours falls. Units march and fight on their own after you
train them, so the main decisions are when to spend gold, when to reinforce or mount a
turret, when to fire the era special, and when to advance the era.

### How do I advance to the next era?

Fight to earn experience, then press `Enter` or click the era button when enough experience
is available. Gold is not the era price. Reaching the experience threshold unlocks the
advance; the current implementation does not subtract that XP.

### Why did my old units disappear after I advanced?

Advancing clears earlier-era units on both sides and fully refunds their queued
orders. The advancing side immediately unlocks the new era's three units and
three turret choices. Built turrets stay standing with their original stats.

### Does the game save my progress?

Only local presentation settings are saved: audio, fullscreen, effects, shake, trails,
and reduced motion. A battle in progress is not saved. Restarting or returning to the
menu abandons that match.

### Windows SmartScreen warned me. Is that expected?

It can happen with this unsigned beta build. Only use **More info** -> **Run anyway** for
the official `TheTwelfthAge.exe` downloaded or received through the beta channel. Do not
use that step for a file from an unknown source.

## How to report a bug

itch.io publication and the public feedback channel are pending owner decision.
Report bugs through the channel where you received the build. Testers with access to the private
project repository may open a GitHub issue instead.

A useful report contains:

1. The build label (`Open Beta v0.2`, version `0.4.0`) and the era you reached.
2. Windows version and whether the game was windowed or fullscreen.
3. Difficulty tier, era reached, and approximate match time.
4. What you did, what you expected, and what happened instead.
5. Whether the problem repeats, and the shortest steps that reproduce it.
6. A screenshot or short video when the problem is visual.
7. Whether you changed settings such as reduced motion, effects, volume, or fullscreen.

Please do not include account passwords, authentication tokens, or other secrets in a
report. The game does not need network access or online accounts, so a bug report never
needs login information.
