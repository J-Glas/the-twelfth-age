# itch.io Beta Kit — The Twelfth Age

Date: 2026-12-13. Scope: copy for the free public open-beta store page. This file is
the source copy for the itch.io page; every URL and form link is a clearly marked
placeholder until the release owner publishes the real page. Controls, eras, and the
era-advance rule below match the current build (`game/scripts/hud.gd`,
`game/scripts/battle.gd`, `game/data/*.json`, after PR #29). The full player guide
lives in `docs/PLAYER_GUIDE.md`; the in-package player readme is
`docs/release/PLAYER_README.txt`; the short announcement blurb is
`docs/release/BETA_ANNOUNCEMENT.md`.

---

## itch.io store page copy

### Page title

`[itch.io placeholder: page title — "The Twelfth Age - Open Beta v0.1"]`

### Short hook (store listing blurb)

**Command one lane through three ages of war. Train, advance on XP, and break the
enemy base before yours falls.**

### Full page draft

**The Twelfth Age** is a free, offline, single-player 2D lane-war game for Windows x64.
Two bases face each other across one battlefield: your blue base on the left, the
orange enemy on the right. Supplies trickle in, you choose which units to train, and
your soldiers march, fight, and die on their own. Victory belongs to the side that
reads the lane, times its era advance, and turns one push into a decisive rout.

This open beta contains the full first ladder — **Mythic Dawn**, **Arcane Empire**,
and **Orbital Sci-Fi**. Each era offers one Melee, one Ranged, and one Heavy unit,
plus three turret choices and an era special:

| Era | Melee | Ranged | Heavy | Era special |
|---|---|---|---|---|
| **Mythic Dawn** | Temple Guard | Sun Archer | Minotaur | Wrath of the Sky |
| **Arcane Empire** | Aegis Paladin | Arcane Alchemist | War Automaton | Solar Cataclysm |
| **Orbital Sci-Fi** | Plasma Blade Trooper | Railgun Marksman | Cyber-Colossus | Orbital Strike |

Five AI difficulty tiers are available — Easy, Normal, Harder, Nightmare, and
Impossible — and new matches default to Harder. The enemy plays by the same economy
and era rules as you: it is meant to threaten a passive player and lose to an active
one, not to win through hidden tricks.

#### Feature bullets (for the store page's bullet list)

- Free, offline, single-player 2D lane-war for Windows x64 — no installer, no account, no network connection
- Three eras — Mythic Dawn, Arcane Empire, Orbital Sci-Fi — with nine units, three turret choices in each era, base reinforcement, and era specials
- Era advance is XP-only: fighting earns experience, and `Enter` climbs when the threshold is met — gold is never spent on eras
- Five AI difficulty tiers, from Easy to Impossible; matches default to Harder
- Victory by base destruction; attrition pressures stalemates, reinforcement can delay it, and the hard limit compares health shares
- Original heavy-ink pixel art and a pixel HUD, with presentation settings for volume, fullscreen, effects, and reduced motion

#### How to run the beta (Windows)

1. Download the Windows `.zip` from the download button on this page:
   `[itch.io placeholder: download link to the Windows .zip]`.
2. Extract the whole archive into a new folder. Do not run the game from the ZIP
   preview window.
3. Open the extracted folder and run `TheTwelfthAge.exe`.

There is no installer and no network connection is needed at any point. The beta
executable is not commercially code-signed, so Windows SmartScreen may warn before
the first launch; if you trust the download source, choose **More info** and then
**Run anyway**. A correct first launch opens the main menu without asking for a
network connection or an account; pressing `Enter` starts a battle on the selected
difficulty. The open beta ships only as a Windows x64 `.zip` — there is no macOS,
Linux, or mobile build in this beta.

#### Goal of a match

Destroy the enemy base before yours falls. Units walk and fight on their own; you
decide what to train, when to defend, when to use the era special, and when to
advance the era. In a very long stalemate both bases suffer symmetric attrition.
That pressure pushes stalled matches toward base destruction, but reinforcement
can delay it. If both bases are still standing at the hard time limit, the side
with the larger share of its health wins; nearly equal shares draw.

#### Controls

Everything important can also be clicked in the HUD.

| Input | Action |
|---|---|
| Left-click a unit card | Pay for that unit and place it in the training queue |
| `1`, `2`, `3` | Train the current era's three unit cards |
| `4` | Reserved by the shortcut map; no fourth unit card ships |
| Left-click a filled queue slot | Cancel that order for a full refund |
| `A` / `D` or Left / Right arrows | Pan the camera along the lane |
| Mouse at the left or right window edge | Pan the camera |
| Drag the battlefield with a mouse button | Pan the camera |
| Click or drag the overview strip | Move the view along the whole lane |
| `Q`, `W`, `E` | Buy the current era's three turret choices |
| Click or tap Sell | Sell a mounted turret for a partial refund |
| `B` | Reinforce the base |
| `-` / `+` | Decrease / increase playback speed in 0.25 steps (1.00x–4.00x) |
| `Space` | Pause or resume |
| `Enter` | Advance to the next era when you have enough experience |
| Click or tap the era special | Fire the era special when it is charged and affordable |
| `V` | Toggle combat effects and damage numbers |
| `Esc` | After the match, return to the main menu |
| `F11` | Toggle fullscreen |
| `Enter` | Start a match from the main menu |

The speed button beside the clock cycles playback speed; `-` and `+` move in
0.25 steps from 1.00x to 4.00x, and the button wraps from 4.00x back to 1.00x.
Speed does not change the simulation rules.

#### Era advance: XP only

Experience (XP, shown in the HUD) is separate from supplies (GOLD). You earn it by
dealing damage and killing enemy units. Era advancement is an experience threshold
check, not a purchase: when your total reaches the next threshold, press `Enter`. **The
experience total is not deducted, and GOLD is not spent on era advancement** — save
gold for units, turrets, base reinforcement, and era specials. Advancing replaces the
roster with the new era's three shipped unit cards and 3 turret choices at once,
clears earlier-era field units on both sides, drops and fully refunds their queued
orders, and leaves already-built turrets standing. Key `4` is reserved by the
shortcut map; no fourth unit card ships. It raises your base health pool without repairing damage already taken
and increases your supply trickle.

#### Known beta issues and limits

- Advancing replaces the era roster: earlier-era field units are cleared on both
  sides and their queued orders dropped and fully refunded; built turrets stay standing.
- Era specials can currently damage bases; the beta design target is for them to be
  devastating to units only.
- Art, animation, audio, balance, and interface details are still under active beta
  revision.
- No multiplayer, campaign, endless mode, fourth era, achievement system, mid-match
  save/load, or Steam build in this open beta.

#### Feedback and bug reports

Play two or three battles, then tell us what you think. The most useful feedback is
specific: which unit felt useless, which fight felt unreadable, which tier felt
unfair, and whether you wanted one more match after the first result.

- Official feedback form: `[INSERT GOOGLE FORM URL — not confirmed yet; do not
  invent one]`
- Otherwise use the comments on this page:
  `[itch.io placeholder: comments section enabled on the itch.io page]`, or the
  private testing channel through which you received the build.

Please include `Open Beta v0.1`, your Windows version, the difficulty tier, what you
expected, what happened instead, and whether it repeats; a screenshot or short video
helps. Never include passwords, account tokens, or other private information in a
report.

#### What is in / not in this beta

Included: single-player battle against the AI; the three-era ladder above with nine
units, turrets, base reinforcement, era specials, and five difficulty tiers; victory
and defeat by base destruction; original heavy-ink pixel art with a pixel HUD; local
presentation settings (volume, fullscreen, effects, reduced motion).

Not included yet: multiplayer, campaign or story structure, endless or challenge
modes, meta progression or mid-match save/load, a fourth era, achievements, a Steam
build, and non-Windows builds.

---

## itch.io page placeholders (for the release owner)

The published page replaces or removes every marker below; this file is the source
copy.

- `[itch.io placeholder: page title — "The Twelfth Age - Open Beta v0.1"]`
- `[itch.io placeholder: download link to the Windows .zip]`
- `[itch.io placeholder: comments section enabled on the itch.io page]`
- `[INSERT GOOGLE FORM URL — not confirmed yet; do not invent one]`
- `[itch.io placeholder: attach or link the full player guide — docs/PLAYER_GUIDE.md,
  the in-repo guide, linked or attached on the itch.io page itself. Separately,
  docs/release/PLAYER_README.txt ships inside the Windows ZIP at the archive root as
  README.txt, not as docs/release/PLAYER_README.txt]`
