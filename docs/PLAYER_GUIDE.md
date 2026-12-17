# The Twelfth Age — Open Beta Player Guide

The Twelfth Age is an offline single-player 2D lane-war game for Windows x64.
You command the blue base on the left. The orange enemy holds the right. Your
units march and fight on their own; your job is to spend supplies, time the era
advance, and turn one push into the destruction of the enemy base.

## Install and run the open beta

Publication on itch.io is pending owner decision.

1. Obtain the Windows `.zip` from your beta testing channel.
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
- **Network and accounts:** none. There is no installer, launcher, or account,
  and the game never asks for a network connection.

## Starting a match

The main menu offers five difficulty tiers: Easy, Normal, Harder, Nightmare,
and Impossible. Harder is the default. Choose a tier, then press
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
| `1`, `2`, `3`, `4` | Train the current era's four unit cards, weakest/cheapest to strongest/dearest |
| Left-click a filled queue slot | Cancel that order for a full refund |
| `A` / `D` or Left / Right arrows | Pan the camera along the lane |
| Mouse at the left or right window edge | Pan the camera |
| Drag the battlefield with a mouse button | Pan the camera |
| Click or drag the overview strip | Move the view along the whole lane |
| `Q`, `W`, `T` | Buy the current era's three turret choices |
| `E` or Click/tap Sell | Open the turret sell-choice sheet |
| `B` | Reinforce the base |
| `-` / `+` | Decrease / increase playback speed in 0.25 steps (1.00x–4.00x) |
| `Space` | Pause or resume |
| `Enter` | Advance to the next era when you have enough experience |
| Click or tap the era special | Fire the era special when it is charged and affordable |
| `V` | Toggle combat effects and damage numbers |
| `Esc` | After the match, return to the main menu |
| `F11` | Toggle fullscreen |

The speed button beside the clock cycles playback speed; `-` and `+` move in
0.25 steps from 1.00x to 4.00x, and the button wraps from 4.00x back to 1.00x.
Speed does not change the simulation rules.
Turret selling and the era special are mouse/touch actions, leaving `E` for the
third turret and `Space` for pause.

## Supplies, units, and turrets

Supplies, shown as **GOLD** in the HUD, trickle in over time, and enemy kills
add a bounty. Units, turrets, base reinforcement, and era specials are paid for
with supplies. Unit orders are built one at a time in the queue; the queue is
limited, and cancelling an order refunds it completely. Your army and mounted
turrets share a population cap.

Each unit belongs to one of four roles:

- **Melee** units hold the front line.
- **Skirmisher** units are cheap, fast, fragile bodies that fight at contact reach; their attack type counters the era's shooters, but they cannot hold the front line.
- **Ranged** units attack from behind it and are fragile when reached.
- **Heavy** units are slow, expensive lane-breakers.

Unit cards run weakest/cheapest to strongest/dearest from left to right; their
shortcut keys follow that same position, so `1` is the weakest card and `3` is
the strongest. Turret choices are listed by role (primary, rapid, heavy), with
the heavy turret last.

Turrets mount in stacked slots on your base tower and fire at enemies in range.
Their reach is long — a mounted turret covers a large stretch of the lane in
front of your base, not just your own doorstep, so a turret also punishes an
enemy push long before it arrives.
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
- **Defend a pushed-in base.** Mount a turret (`Q`/`W`/`T`) and reinforce (`B`) when
  the enemy reaches your tower; your base also shoots back on its own.
- **Advance on XP, not on gold.** Era advance is experience-only and the
  experience is not deducted, but the roster reset clears earlier-era units.
  Press `Enter` when you are ready to rebuild with the new era, not automatically
  in the middle of a push.
- **Save the era special for a clump.** Specials cost supplies and recharge
  after use; they are strongest against a grouped enemy push, not a single
  unit.
- **Watch the whole lane.** Use the overview strip to jump between your base
  and the fighting, so a counter-push does not surprise you.
- **Pick a tier that teaches.** Harder is the default; drop to Easy or
  Normal for a gentler first match, then climb.

## Eras and era advance

The beta ladder has twelve eras. Every match starts in the Stone Age, and
fighting your way up the ladder is the long arc of the game: each era offers
one Melee, one Skirmisher, one Ranged, and one Heavy unit, plus three turret choices and an
era special.

| Era | Melee | Skirmisher | Ranged | Heavy | Turret choices | Era special |
| --- | --- | --- | --- | --- | --- | --- |
| Stone Age | Club Bearer | Bone Runner | Stone Slinger | Cave Brute | Stone Watch, Flint Post, Boulder Drop | Meteor Shower |
| Mythic Dawn | Temple Guard | Peltast Harrier | Sun Archer | Minotaur | Olympus Ballista, Bronze Spear Tower, Olympus Catapult | Wrath of the Sky |
| Iron Empire | Shield Legionary | Velite Scout | Iron Archer | War Elephant | Iron Ballista, Scorpion Tower, Onager | Arrow Storm |
| Arcane Empire | Aegis Paladin | Hex Duelist | Arcane Alchemist | War Automaton | Sunfire Obelisk, Arcane Mortar, Rune Bastion | Solar Cataclysm |
| Gunpowder Age | Pike Guard | Dragoon Raider | Arquebusier | Bombard Crew | Culverin Tower, Musket Redoubt, Bombard Bastion | Cannon Barrage |
| Industrial Age | Bayonet Trooper | Sapper Runner | Rifleman | Steam Tank | Gatling Tower, Rifle Bunker, Howitzer Battery | Artillery Strike |
| World War | Trench Raider | Recon Scout | Machine Gunner | Heavy Tank | MG Nest, Mortar Pit, Anti-Tank Gun | Creeping Barrage |
| Modern Age | Assault Trooper | Spec-Ops Infiltrator | Marksman | Battle Tank | Autocannon Turret, Missile Battery, Fortress Gun | Airstrike |
| Near Future | Exo Trooper | Jump Trooper | Drone Operator | Mech Walker | Sentry Array, Drone Hive, Coilgun Tower | Drone Swarm |
| Cyberpunk Age | Street Samurai | Chrome Stalker | Netrunner Gunner | Cyber Brute | Smartgun Turret, Hack Spire, Plasma Bastion | EMP Pulse |
| Orbital Sci-Fi | Plasma Blade Trooper | Orbital Interceptor | Railgun Marksman | Cyber-Colossus | Ion Defense Pod, Plasma Lance Pylon, Orbital Rail Turret | Orbital Strike |
| Cosmic Age | Void Knight | Astral Phantom | Star Lancer | Titan Walker | Void Lance, Starfall Battery, Singularity Spire | Singularity Strike |

The in-game field guide lists the same ladder with per-era detail. One honest
beta note: the newest eras do not all have their own finished artwork and
music yet. Their names, rosters, and stats are final for this beta, but some
pictures and tracks reuse (alias) the nearest finished era's art and loops
until era-specific assets ship.

Experience (XP in the HUD) is separate from supplies. You earn it by dealing
damage and by killing enemy units. Era advancement is an experience threshold
check, not a purchase: pressing `Enter` advances the era when the total shown in
the HUD reaches the next threshold. **The experience total is not deducted,
and the GOLD supply resource is not spent on era advancement.**

Advancing an era:

- unlocks that era's units, turrets, and special immediately;
- raises your base health pool without repairing damage already taken;
- increases your supply trickle;
- re-dresses your base, turrets, battlefield, and HUD for the new era.

Era advancement replaces the roster: each era offers exactly its
own 4 units (keys `1`-`4`) and 3 turret choices (keys `Q`/`W`/`T`). Advancing
clears earlier-era units still on the field on both sides and drops their
queued orders for a full refund; turrets already built stay standing with
their bought stats, but only the new era's turrets can be bought next.

Era specials cost supplies and recharge after use. Your strike resolves
immediately in target zones chosen around enemy forces; an enemy special is
marked on the lane shortly before it lands.

## After victory or defeat

The result panel reports match time, era reached, difficulty, units killed, and
units trained. Use **Restart** to play the same difficulty again or **Main
menu** to choose another tier.

## Settings and readability

Music and sound effects (SFX) are on by default. Your settings are saved locally.
The pause sheet and main-menu settings expose four volume sliders — Master,
SFX, Ambience, and Music — each covering the full 0-100% range, plus mute and
fullscreen. Fullscreen uses the whole screen without black side bars, including
on wider-than-usual displays. The pause sheet also offers switches for screen shake, hit flashes,
projectile trails, combat effects, and reduced motion. These presentation
settings do not change combat outcomes.

## Known beta issues and limits

- Era specials can currently damage bases. The beta design target is for them
  to be devastating to units only.
- Art, animation, audio, balance, and interface details are still under active
  beta revision.
- The newest eras reuse (alias) the nearest finished era's artwork and music
  loops; era-specific pictures and tracks are still to come.
- There is no multiplayer, campaign, endless mode, achievement system,
  mid-match save/load, or Steam build in this open beta.

## Reporting bugs

A public feedback or bug-report link is pending owner decision. Report bugs
through the channel where you received the build. Include the following details.

- `Open Beta v0.2` and your Windows version;
- the difficulty tier and what you were doing when the problem appeared;
- what you expected, what happened instead, and whether it repeats;
- a screenshot or short video when possible.

Please do not include passwords, account tokens, or other private information
in a bug report.
