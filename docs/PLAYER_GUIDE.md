# The Twelfth Age — Open Beta Player Guide

The Twelfth Age is an offline single-player 2D lane-war game for Windows x64.
You command the blue base on the left. The orange enemy holds the right. Your
units march and fight on their own; your job is to spend supplies, time the era
advance, and turn one push into the destruction of the enemy base.

## Install and run the open beta

1. Download the Windows `.zip` from the itch.io page
   `[itch.io placeholder: download button on the "The Twelfth Age - Open Beta v0.1" page]`.
2. Extract the whole archive into a new folder. Do not run the game from the
   ZIP preview window.
3. Open the extracted folder and start `TheTwelfthAge.exe`.

There is no installer and the game does not need a network connection. The beta
executable is not commercially code-signed, so Windows SmartScreen may warn
before the first launch; choose **More info** and then **Run anyway** if you
trust the download source.

A correct first launch opens the main menu without asking for a network
connection or an account. Pressing `Enter` there starts a battle on the
selected difficulty. If the executable does not reach that menu, use the
reporting steps below.

## System requirements

- **OS:** Windows 10 or Windows 11 (x64). The open beta ships only as a
  Windows `.zip`; there is no macOS, Linux, or mobile build in this beta.
- **Display:** designed for a 1280x720 window or larger. Fullscreen (`F11`)
  works at any desktop resolution; very small or unusually shaped windows can
  crowd the HUD (see known issues below).
- **Graphics:** the game uses Godot's lightweight Compatibility renderer, so a
  dedicated graphics card is not required; integrated graphics are enough.
- **Storage:** a small download of static files only; the exact package size is
  shown next to the download button on the itch.io page.
- **Network and accounts:** none. There is no installer, launcher, or account,
  and the game never asks for a network connection.

## Starting a match

The main menu offers five difficulty tiers: Initiate, Soldier, Veteran,
Tactician, and Grandmaster. Veteran is the default. Choose a tier, then press
**Play** or `Enter`. **How to play** opens the interactive briefing; **Field
guide** opens the unit and era reference.

A match ends immediately when either base is destroyed. You win if the enemy
base falls and lose if yours falls. In a long stalemate, symmetric attrition
starts on both bases, with a late increase to both economies if the fight lasts
that long. Attrition pressures stalled matches toward base destruction, but
reinforcement can delay it. If both bases are still standing at the hard time
limit, the side with the larger share of its health wins; nearly equal shares
draw.

## Controls

Everything important can also be clicked in the HUD.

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
| `Esc` | Pause or resume; after the match, return to the main menu |
| `F11` | Toggle fullscreen |

The speed button beside the clock switches between normal and double playback
speed. It does not change the simulation rules.

## Supplies, units, and turrets

Supplies, shown as **GOLD** in the HUD, trickle in over time, and enemy kills
add a bounty. Units, turrets, base reinforcement, and era specials are paid for
with supplies. Unit orders are built one at a time in the queue; the queue is
limited, and cancelling an order refunds it completely. Your army and mounted
turrets share a population cap.

Each unit belongs to one of three roles:

- **Melee** units hold the front line.
- **Ranged** units attack from behind it and are fragile when reached.
- **Heavy** units are slow, expensive lane-breakers.

Turrets mount in stacked slots on your base tower and fire at enemies in range.
Each era offers 3 turret choices on the bar (a cheap fast one, a balanced one
on `Q`, and a heavy slow one); turrets built in an earlier era stay standing
after you advance.
Bases also retaliate against enemies that come close. Reinforcing a base raises
its health ceiling and restores some of its current health.

## Basic strategy

- **Spend as you earn.** Supplies trickle in and hoarding them buys nothing.
  Keep the training queue busy; an empty queue is wasted income.
- **Build a front line first.** Melee units hold the lane, Ranged units fire
  over them from behind, and Heavy units are your slow push tools. A
  ranged-only army collapses the moment something reaches it.
- **Match damage to armour.** Attack types counter armour classes: fire burns
  cloth and is wasted on plate and shields. Look at what the enemy fields
  before you commit supplies.
- **The Sun Archer is a hunter, not a soldier.** Mythic Dawn's Sun Archer is the
  roster's unarmoured-body specialist: it deliberately targets cloth-armoured
  enemies from behind your melee front. It picks wounded cloth targets before
  healthy ones, choosing the nearest within each group. Plate and shields
  waste its arrows. It is fragile — anything that reaches it deletes it — so keep it
  behind the front line. When an enemy closes in, it backs away while still
  firing, so only the fastest melee can actually catch it. Use it to pick off
  enemy light and ranged units, never as the front line.
- **Defend a pushed-in base.** Mount a turret (`Q`) and reinforce (`B`) when
  the enemy reaches your tower; your base also shoots back on its own.
- **Advance on XP, not on gold.** Era advance is experience-only and the
  experience is not deducted, so press `R` as soon as the threshold is met —
  waiting buys nothing. Beware the double-press chaining listed in the known
  issues.
- **Save the era special for a clump.** Specials cost supplies and recharge
  after use; they are strongest against a grouped enemy push, not a single
  unit.
- **Watch the whole lane.** Use the overview strip to jump between your base
  and the fighting, so a counter-push does not surprise you.
- **Pick a tier that teaches.** Veteran is the default; drop to Initiate or
  Soldier for a gentler first match, then climb.

## Eras and era advance

The beta ladder has three eras. Each era has its own Melee, Ranged, and Heavy
unit, plus 3 turret choices and an era special.

| Era | Melee | Ranged | Heavy | Era special |
| --- | --- | --- | --- | --- |
| Mythic Dawn | Temple Guard | Sun Archer | Minotaur | Wrath of the Sky |
| Arcane Empire | Aegis Paladin | Arcane Alchemist | War Automaton | Solar Cataclysm |
| Orbital Sci-Fi | Plasma Blade Trooper | Railgun Marksman | Cyber-Colossus | Orbital Strike |

Experience (XP in the HUD) is separate from supplies. You earn it by dealing
damage and by killing enemy units. Era advancement is an experience threshold
check, not a purchase: pressing `R` advances the era when the total shown in
the HUD reaches the next threshold. **The experience total is not deducted,
and the GOLD supply resource is not spent on era advancement.**

Advancing an era:

- replaces your roster with that era's 3 units (keys `1`-`3`) and offers that
  era's 3 turret choices, and unlocks that era's special;
- clears your previous era's units from the field and refunds any queued
  orders of that era in full; turrets you have already built stay standing;
- raises your base health pool without repairing damage already taken;
- increases your supply trickle;
- re-dresses your base, turrets, battlefield, and HUD for the new era.

The same rule holds for the enemy AI: when it advances, its previous era's
units leave its field too.

Era specials cost supplies and recharge after use. Your strike resolves
immediately in target zones chosen around enemy forces; an enemy special is
marked on the lane shortly before it lands.

## After victory or defeat

The result panel reports match time, era reached, difficulty, units killed, and
units trained. Use **Restart** to play the same difficulty again or **Main
menu** to choose another tier.

## Settings and readability

The pause sheet and main-menu settings expose master volume, mute, and
fullscreen. The pause sheet also offers switches for screen shake, hit flashes,
projectile trails, combat effects, and reduced motion. These presentation
settings do not change combat outcomes.

## Known beta issues and limits

- Because era experience is a non-deducted threshold, a second quick era press
  can chain into the next era when the total already passes both thresholds.
- Queue cancellation uses the visible slot position. A very fast second click
  after one cancellation can cancel the order that shifted into that slot; it
  is still refunded.
- Era specials can currently damage bases. The beta design target is for them
  to be devastating to units only.
- Art, animation, audio, balance, and interface details are still under active
  beta revision.
- There is no multiplayer, campaign, endless mode, fourth era, achievement
  system, mid-match save/load, or Steam build in this open beta.

## Reporting bugs

Use the official feedback or bug-report link on the itch.io page when it is
present `[itch.io placeholder: feedback form URL — not confirmed yet; do not
invent one]`; otherwise use the page comments `[itch.io placeholder: comments
section enabled on the itch.io page]` or the private testing channel through
which you received the build. Include:

- `Open Beta v0.1` and your Windows version;
- the difficulty tier and what you were doing when the problem appeared;
- what you expected, what happened instead, and whether it repeats;
- a screenshot or short video when possible.

Please do not include passwords, account tokens, or other private information
in a bug report.

## itch.io page placeholders

Markers for the release owner when assembling the itch.io page. The published
page replaces or removes them; this document is the source copy.

- `[itch.io placeholder: page title — "The Twelfth Age - Open Beta v0.1"]`
- `[itch.io placeholder: download link to the Windows .zip]`
- `[itch.io placeholder: short announcement blurb — copy in docs/release/BETA_ANNOUNCEMENT.md]`
- `[itch.io placeholder: feedback form URL — see Reporting bugs above]`
- `[itch.io placeholder: page comments enabled for bug reports]`
- `[itch.io placeholder: full player guide attached or linked — this file]`
