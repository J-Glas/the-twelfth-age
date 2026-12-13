# Age Evolution — Open Beta Player Guide

Age Evolution is an offline single-player 2D lane-war game for Windows x64.
You command the blue base on the left. The orange enemy holds the right. Your
units march and fight on their own; your job is to spend supplies, time the era
advance, and turn one push into the destruction of the enemy base.

## Install and run the open beta

1. Download the Windows `.zip` from the itch.io page.
2. Extract the whole archive into a new folder. Do not run the game from the
   ZIP preview window.
3. Open the extracted folder and start `AgeEvolution.exe`.

There is no installer and the game does not need a network connection. The beta
executable is not commercially code-signed, so Windows SmartScreen may warn
before the first launch; choose **More info** and then **Run anyway** if you
trust the download source.

A correct first launch opens the main menu without asking for a network
connection or an account. Pressing `Enter` there starts a battle on the
selected difficulty. If the executable does not reach that menu, use the
reporting steps below.

## Starting a match

The main menu offers five difficulty tiers: Initiate, Soldier, Veteran,
Tactician, and Grandmaster. Veteran is the default. Choose a tier, then press
**Play** or `Enter`. **How to play** opens the interactive briefing; **Field
guide** opens the unit and era reference.

A match ends immediately when either base is destroyed. You win if the enemy
base falls and lose if yours falls. In a long stalemate, symmetric attrition
starts on both bases, with a late increase to both economies if the fight lasts
that long. Attrition is tuned so that one base falls before the hard time
limit, so beta matches are decided by a destroyed base rather than the clock.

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
Bases also retaliate against enemies that come close. Reinforcing a base raises
its health ceiling; in the current beta it also restores some health, despite
the tooltip saying otherwise.

## Eras and era advance

The beta ladder has three eras. Each era adds a Melee, a Ranged, and a Heavy
unit, plus its own turret and era special.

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

- unlocks that era's units, turret, and special;
- raises your base health pool without repairing damage already taken;
- increases your supply trickle;
- re-dresses your base, turrets, battlefield, and HUD for the new era.

In the current beta, era advancement is additive: previous-era cards remain
trainable and units already on the field are not cleared. That is a known
difference from the beta design target, not a hidden feature.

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

- The in-game **How to play** control chart is stale. Use the table above: in a
  battle, `Q` buys a turret, `E` sells one, `Space` fires the special, `R`
  advances the era, and `Esc` pauses.
- The era button tooltip says previous-era units are cleared, but the current
  beta keeps them trainable and does not remove survivors.
- The reinforce button tooltip says it does not repair the base, but the
  purchase currently restores some health as well as raising the ceiling.
- Because era experience is a non-deducted threshold, a second quick era press
  can chain into the next era when the total already passes both thresholds.
- Queue cancellation uses the visible slot position. A very fast second click
  after one cancellation can cancel the order that shifted into that slot; it
  is still refunded.
- Era specials can currently damage bases. The beta design target is for them
  to be devastating to units only.
- Default-tier matches currently measure shorter than the target pace for the
  beta.
- Art, animation, audio, balance, and interface details are still under active
  beta revision.
- There is no multiplayer, campaign, endless mode, fourth era, achievement
  system, mid-match save/load, or Steam build in this open beta.

## Reporting bugs

Use the official feedback or bug-report link on the itch.io page when it is
present; otherwise use the page comments or the private testing channel through
which you received the build. Include:

- `Open Beta v0.1` and your Windows version;
- the difficulty tier and what you were doing when the problem appeared;
- what you expected, what happened instead, and whether it repeats;
- a screenshot or short video when possible.

Please do not include passwords, account tokens, or other private information
in a bug report.
