# Known Issues and Player FAQ — Age Evolution Open Beta v0.1

Last reviewed: 2026-12-13 after the open-beta polish run (branch `agentops/task-216-vibe`,
HEAD `3653e45`; player-facing baseline from `master` `6a4a7a7` after PR #29).

Sources reviewed: the 14 open GitHub issues `#5`, `#7`, `#8`, `#9`, `#10`, `#15`,
`#16`, `#17`, `#19`, `#20`, `#21`, `#24`, `#25`, and `#30`; the current game data and
battle/HUD code; `docs/qa/EDGE_CASE_AUDIT.md`; and the current task ledger. Issues
`#21`, `#24`, `#25`, and `#30` carry concrete player-visible findings. Most of the
other open issues are release coordination, verification, or broad polish work rather
than reproducible player bugs, so they are not presented below as defects.

## Open issue tracker (status after the 2026-12-13 polish run)

All 14 open issues, verified still open at the end of the polish run:

| Issue | Area | Status after polish run |
| --- | --- | --- |
| `#5` | Core AoW1 gameplay/balance alignment (`T-008`) | Open: targeted 20-30% soft role counters and larger cross-era power jumps still unclosed |
| `#7` | Full Godot suite + windowed runtime/render verification | Open / `NOT VERIFIED`: suite ownership and windowed pass belong to this issue (`P0-1`) |
| `#8` | Release coordination / polish backlog | Open: not a reproducible player bug |
| `#9` | Release copy reconciliation (`README.md`, `ITCH_BETA_KIT.md`, `PLAYER_README.txt`) | Open (`P1-4`): stale era/key copy still present in some release documents |
| `#10` | Release screenshots | Open: headless evidence automation owned here; windowed 1280x720 captures `NOT VERIFIED` (Windows-only, W6) |
| `#15` | Polish backlog | Open: not a reproducible player bug |
| `#16` | Polish backlog | Open: not a reproducible player bug |
| `#17` | Release coordination / verification | Open — items still queued: W1 local Windows build + ZIP, W2 butler `--dry-run`, W3 15-minute desktop playtest (`P0-7`), W4 input pass, W5 animation visual check, W6 windowed screenshots (all Windows-only per `docs/windows-verification.md`); smoke-test evidence task still queued |
| `#19` | Release coordination | Open: not a reproducible player bug |
| `#20` | Release coordination | Open: not a reproducible player bug |
| `#21` | Player-visible findings (era reset `S-3`, control copy `S-5`) | Open: era advance does not clear previous-era units; some guide strings still name old keys |
| `#24` | Sun Archer role | Role answered and merged (PR #74: `preferred_target: cloth` counter, unchanged stat line). Follow-ups still open: the wider counter tuning of `#5`/`T-008` (20-30% soft counters, cross-era power jumps) is not closed |
| `#25` | XP-only era advance + pacing | Advance rule merged (PR #73, XP-only per PR #29). Follow-up still open: measured default-tier pace 4.6-5.2 min vs the 10-15 min target |
| `#30` | Mechanic copy / tooltips | Open: era-button, reinforce-button, XP-wording, and time-limit copy still contradict the implementation |

See `CHANGELOG.md` for what this build contains and `docs/release/RELEASE_BLOCKERS.md`
for the internal release tracker.

This file is a player-facing summary. It does not replace the internal release tracker
in `docs/release/RELEASE_BLOCKERS.md`.

## What works in Open Beta v0.1

- Offline single-player lane warfare against the AI: train units, fight down one lane,
  destroy the enemy base, and restart or return to the menu after victory or defeat.
- The locked beta roster is present: three eras (`Mythic Dawn`, `Arcane Empire`,
  `Orbital Sci-Fi`) with three roles each (`Melee`, `Ranged`, `Heavy`), nine units in
  total.
- The pixel-art pass is integrated for the battlefield: unit sprite sheets, era
  backdrops, base damage states, tower-mounted turrets, pixel era-special effects, and
  a pixel 9-slice HUD. The project uses nearest-neighbour filtering and no mipmaps.
- Era advancement is gated by experience, not gold. Gold pays for units, turrets,
  base reinforcement, and era specials.
- Turrets mount in slots on the base tower and fight for their side.
- Five AI difficulty tiers are available: Initiate, Soldier, Veteran, Tactician, and
  Grandmaster. New matches default to Veteran.
- Mouse-first play is supported, with keyboard shortcuts for every major battle action.
- Settings for volume, mute, fullscreen, hit effects, screen shake, shot trails, and
  reduced motion are stored locally. No match state or telemetry is stored in that file.
- The end-of-match panel reports the result, match time, era reached, difficulty,
  units killed, and units trained.
- The current source build's main menu includes a first-battle briefing and a field guide.
  Their content is still rough in the places named below.

## Current controls

The control tables in some older release documents are stale. This table matches the
current `game/scripts/hud.gd` and `game/scripts/battle.gd` code.

| Input | Action |
| --- | --- |
| Left-click a unit card | Train that unit |
| Number on the card | Train that unit (`1`-`3` at first; cumulative roster can reach `1`-`9`) |
| `A` / `D` or Left / Right Arrow | Pan the camera |
| Mouse at the left/right screen edge | Pan the camera |
| Drag the battlefield with a mouse button | Pan the camera |
| Click or drag on the lane overview strip | Jump the camera along the lane |
| `Q` | Buy a turret |
| `E` | Sell a turret for a partial refund |
| `Space` | Fire the era special |
| `R` | Advance to the next era |
| `B` | Reinforce the base |
| `V` | Toggle dust, debris, and damage-number effects |
| Click `1x` / `2x` | Toggle normal or double playback speed |
| `Esc` or Pause button | Pause/resume; after a match ends, `Esc` opens the main menu |
| `F11` | Toggle fullscreen |

## Known issues and rough edges

### Gameplay and balance

- **Match pace:** Automated default-tier matches on the current rules ended after
  about 4.6-5.2 minutes, while the beta target is 10-15 minutes. Both sides reached
  the final era in those measurements, so this is a balance problem, not a broken era
  gate. Matches can feel like fast routs. Long-match rules such as double gold may
  never matter in normal play.
  Source: issue `#25`; `docs/decisions/2026-12-14-xp-only-era-advance-and-pacing.md`.

- **Era advancement:** Advancing does not clear units already on the field or in the
  queue. Older-era units also remain trainable because the recruitment roster is
  cumulative. The game does not yet follow the intended current-era-only reset. The
  HUD tooltip that says the advance clears previous-era units is wrong.
  Source: issue `#21` item `S-3`; issue `#30`; `T-008`; `game/scripts/game_data.gd`.

- **Sun Archer role (answered, not a stat line):** In the measured duel matrix the
  Mythic Dawn Sun Archer won 0 of 16 pairings, and stat-only fixes were measured
  and rejected because they broke higher-difficulty checks. The role is now a
  counter, not a bigger stat line: the Sun Archer declares `preferred_target: cloth`
  (`game/data/units.json`), so `_acquire_target` in `game/scripts/battle.gd` makes
  it hunt unarmoured bodies from behind the melee front, while its pierce damage is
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

- **Queue cancellation:** A queue slot is cancelled by its current slot index, not by
  a stable order ID. If one order is removed and the next order shifts into that slot,
  a fast second click can cancel the shifted order too. Gold is refunded, but the
  training plan can be lost.
  Source: `QA-01` in `docs/qa/EDGE_CASE_AUDIT.md`; `T-007`.

- **Era advance input:** There is no input lock or confirmation between two era
  advances. Because experience is a non-deducted threshold, two quick presses can
  advance two eras when the experience total is already past the second threshold. A
  player can skip through the middle era before seeing or playing it.
  Source: `QA-02` in `docs/qa/EDGE_CASE_AUDIT.md`; `T-007`; `game/scripts/battle.gd`.

### Interface, copy, and layout

- **Control copy:** Several guide and practice strings still say `E` advances the
  era. The current key is `R`; `E` sells a turret. The pause sheet itself says `1-3`
  train even though the current cumulative roster can bind `1`-`9`. Players can be
  taught the wrong keys; use the table above.
  Source: issue `#21` item `S-5`; `game/data/guide/guide_strings.json`;
  `docs/release/PLAYER_README.txt`.

- **Release copy:** `README.md` still describes five eras, twelve units, and the
  older provisional-art pipeline. `docs/release/ITCH_BETA_KIT.md` still describes
  Stone/Classical/Medieval beta copy and an old survey. `docs/release/PLAYER_README.txt`
  still describes `E` for era, `T` for turret, and `Space` for pause. Repository and
  package copy outside this file is not fully reconciled with the current three-era
  pixel-art build.
  Source: issue `#9`; issue `#21` item `S-5`; `P1-4` in `docs/release/RELEASE_BLOCKERS.md`.

- **Mechanic copy:** The era button says advancing clears previous-era units, but it
  does not. The reinforce button says reinforcement does not repair damage, but the
  implementation does restore some current health. Several strings call experience a
  cost or something to spend, while the implementation treats it as a non-deducted
  threshold. Guide text also describes a time-limit winner even though the current
  attrition rules make that time-limit ending unreachable. Some tooltips and guide
  lessons cannot be trusted literally yet.
  Source: issue `#30`; `game/scripts/battle.gd`; `game/scripts/hud.gd`.

- **Window layout:** The battle HUD is designed around a 1280x720 view and several
  sheets still use fixed positions. Very small, narrow, or unusual window sizes can
  crowd controls or move panels away from their intended positions. This has not been
  fully verified across window sizes.
  Source: `QA-08` in `docs/qa/EDGE_CASE_AUDIT.md`; `T-007`.

- **Release metadata:** The project metadata still stamps the executable as version
  `0.3.0`, while the itch.io release label is `Open Beta v0.1`. Version numbers in
  file properties or executable metadata may not match the beta label.
  Source: `P1-1` in `docs/release/RELEASE_BLOCKERS.md`.

- **Public feedback link:** The release checklist still contains the placeholder
  `[INSERT GOOGLE FORM URL]`. There is no confirmed public feedback-form URL in this
  repository yet. Do not treat any invented link as official.
  Source: `P1-8` in `docs/release/RELEASE_BLOCKERS.md`.

### Deliberate beta limits, not bugs

- Windows x64 is the only target for this beta package.
- The game is offline and single-player only.
- There is no multiplayer, Endless Mode, fourth era, mid-match save/load, achievements,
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

Fight to earn experience, then press `R` or click the era button when enough experience
is available. Gold is not the era price. Reaching the experience threshold unlocks the
advance; the current implementation does not subtract that XP.

### Why did my old units stay after I advanced?

That is a known unfinished rule, not a player mistake. The current implementation keeps
existing field and queue units and keeps older-era cards in the recruitment roster. The
intended reset rule is still open in the beta task ledger.

### How long should a match take?

The design target is 10-15 minutes on the default Veteran tier. Current automated
matches are much shorter, about 4.6-5.2 minutes in the latest measurement, so pacing is
one of the roughest parts of the beta.

### Does the game save my progress?

Only local presentation settings are saved: audio, fullscreen, effects, shake, trails,
and reduced motion. A battle in progress is not saved. Restarting or returning to the
menu abandons that match.

### Windows SmartScreen warned me. Is that expected?

It can happen with this unsigned beta build. Only use **More info** -> **Run anyway** for
the official `AgeEvolution.exe` downloaded or received through the beta channel. Do not
use that step for a file from an unknown source.

## How to report a bug

Use the official feedback channel shown on the beta's itch.io page once the release owner
adds it. If you received the build through a private test channel and no public form is
linked yet, report through that same channel. Testers with access to the private
`J-Glas/age-evolution` repository may open a GitHub issue instead.

A useful report contains:

1. The build label (`Open Beta v0.1`) and, if visible, the executable version metadata.
2. Windows version and whether the game was windowed or fullscreen.
3. Difficulty tier, era reached, and approximate match time.
4. What you did, what you expected, and what happened instead.
5. Whether the problem repeats, and the shortest steps that reproduce it.
6. A screenshot or short video when the problem is visual.
7. Whether you changed settings such as reduced motion, effects, volume, or fullscreen.

Please do not include account passwords, authentication tokens, or other secrets in a
report. The game does not need network access or online accounts, so a bug report never
needs login information.
