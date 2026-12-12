# GAME DESIGN DOCUMENT — Age Evolution

This document is the authoritative description of what the game *is*. Requirements with
testable acceptance criteria live in `docs/PRODUCT_REQUIREMENTS.md`; the plan lives in
`docs/ROADMAP.md`; the reasoning behind each choice lives in `docs/DECISIONS.md`.

## Vision

An original spiritual successor to the classic early-2000s side-view browser warfare games:
two bases at opposite ends of a battlefield, an economy that trickles, an era ladder that
unlocks stronger units, and an escalating push toward the enemy base. Fully offline,
single-player, data-driven, with locally generated original cartoon art.

Nothing is copied from any existing game: no assets, characters, music, code or UI. The
genre conventions (side view, auto-attacking units, era advancement) are conventions, not
assets.

## Core loop (prototype)

    earn supplies  ->  buy a unit  ->  it walks right and fights  ->  kill or be killed
        ^                                                                   |
        |                                                                   v
    advance era (spend supplies + experience)  <-  experience from damage and kills

A match is a single battle on one battlefield. The player trains units; the enemy AI trains
units. Units advance toward the enemy, stop at their own attack range and fight. Units that
survive the enemy line reach the enemy base and damage it. The first base to reach zero
health loses.

## Match structure

- **Start**: both sides at era 1, both bases at full health, supplies at the starting amount.
- **Trickle**: each side gains supplies over time, plus a bonus per enemy unit killed.
- **Training**: selecting a unit costs supplies and places the unit at the owner's base.
  Units are gated by era and by a per-side population cap.
- **Era advancement**: costs supplies plus accumulated experience; raises the base health
  pool, the supply rate, and unlocks that era's units.
- **Structures**: turrets can be bought per era. A turret is static, fires at enemies in
  range, and is destroyed before the base it stands in front of.
- **End**: base health reaches zero -> victory or defeat. Restart returns to a fresh match
  without leaving the scene.

## Side view and readability

The battlefield is a single horizontal lane seen from the side. Player units face right,
enemy units face left (the art is mirrored at runtime; the source art is right-facing, per
the art bible). Everything a player must read at a glance uses three redundant channels:

- **Hue** — blue for the player, orange for the enemy (the team-tinted frames from the
  asset pipeline; see D18/D32).
- **Shape** — a ground ring under every unit, plus the badge baked into the art.
- **Position and motion** — the player's units always come from the left edge, the enemy's
  from the right, and their walk animation runs in their own direction.

Health is shown as a thin bar above the unit, and the base health as a bar plus a number.
Colour is never the only carrier of a meaning in the UI; every status also carries a text
label (see `-Status` in the controller and the HUD legend).

## Eras (prototype scope)

Five of the ten planned ages are playable in the prototype. The remaining five are a data
extension, not a code change: `game/data/ages.json` is an ordered list.

| # | Era | Units | Character |
|---|---|---|---|
| 1 | Stone Age | prehistoric melee, prehistoric hunter, prehistoric ranged | cheap, fragile, short range |
| 2 | Classical Age | classical spearman | long melee reach, disciplined |
| 3 | Medieval Age | knight, armored, archer, crossbow | the widest roster; armour vs reach |
| 4 | Industrial Age | rifleman, grenadier | ranged dominance, splash damage |
| 5 | Futuristic Age | scout, heavy | fast skirmisher vs slow heavy hitter |

Era advancement raises base health, supply rate and unlocks; it does not retroactively buff
existing units. A late-era unit is simply better than an early-era unit for its cost.

## Economy

- **Supplies** are the only currency. Two sources: a per-second trickle, and a bounty per
  enemy unit killed.
- **Supply cap** limits hoarding, so a player cannot bank an unbounded army.
- **Costs** rise within an era and across eras; every cost is a value in
  `game/data/units.json` and every global constant is in `game/data/balance.json`.
- **Population cap** limits simultaneous living units per side.

## Combat

- Each unit has health, damage, attack range, attack interval and movement speed.
- A unit advances while no enemy is inside its range; inside range it stops and attacks on
  its interval.
- Melee units must touch their target; ranged units fire a projectile that travels to the
  target and applies damage on arrival. A projectile that finds a dead target is discarded.
- Units prefer the nearest living enemy unit. When no enemy unit is in front of them and
  they have reached the enemy base, they attack the base. Turrets are targets like units.
- On death a unit plays its death cycle and is removed after it finishes.
- Damage dealt and units killed award experience to the attacker's side.

## Enemy AI

Deliberately simple and legible; it must be good enough to threaten a passive player and
lose to an active one.

1. Keep a standing army: train whenever supplies allow and the population cap permits.
2. Prefer the strongest unit its era unlocks that it can afford.
3. Advance era when it can afford the advance and its army is at least at a minimum size.
4. Hold a small supply reserve in the early game instead of emptying the bank every tick.

The AI uses the same economy, cost and era rules as the player. It does not cheat. Its
difficulty is a set of constants in `game/data/balance.json`, so it can be tuned without
touching code.

## Progression

Within a match, progression is era advancement plus the experience that gates it.
Across matches, meta progression (unlocks, saved campaign state) is out of prototype scope
and is listed in the roadmap; the prototype writes nothing to `user://`.

## Art and audio

- Art direction is AE Heavy Ink: thick black contour, flat two-step cel shading, side view,
  right-facing source, era-scaled beards, team identity by hue plus shape.
- The prototype integrates the human-accepted Phase 03 cycles. The seven cycles still
  awaiting human review are used as **provisional** assets inside the internal prototype and
  are recorded as provisional in `game/assets/units/units_manifest.json`. Provisional is not
  approved, and no asset in the prototype is described as approved.
- Any unit whose art is missing or unreadable falls back to a plain placeholder shape and the
  gameplay continues. Visual acceptance never blocks a gameplay task.
- Audio, if added, must be original or explicitly licensed for this use, with the licence
  recorded in `docs/LICENSES.md` before the file is committed.

## Controls

Mouse-first, in keeping with the genre.

| Input | Action |
|---|---|
| Left click on a unit button | train that unit |
| `1`–`6` | train the unit in that button slot |
| `E` | advance era |
| `T` | buy a turret |
| `Space` | pause / resume |
| `V` | damage numbers (effects) on / off |
| `R` | restart the match |
| `Esc` | back to the main menu |

## Non-goals for the prototype

Campaign maps, endless mode, meta progression and save files, multiplayer, mobile layouts,
the full ten-age roster, 30+ structures, and the technology tree. These are listed in
`docs/ROADMAP.md` and deliberately not implemented.

## Tone

Grounded, slightly mythic, era-before-era escalation: stone and bone, then bronze, mail,
gunpowder, and finally hard light. The humour is in the silhouette (oversized heads,
oversized hands), never in the text.
