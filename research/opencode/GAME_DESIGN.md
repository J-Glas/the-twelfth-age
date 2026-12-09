# Age Evolution — Game Design Specification (Independent Track)

Status: **design proposal, implementation-independent**. The authoritative description of
the shipped game remains `docs/GAME_DESIGN_DOCUMENT.md`. This document does not overwrite
it. It extends it with the depth, counterplay, pacing and accessibility work requested for
the independent track, and it separates what the prototype must ship from what is a later
milestone. Where this document and the shipped document disagree, the shipped document
wins until an integration task is accepted and implemented.

Evidence: `BALANCING_REPORT.md`, `simulator/results/`, `AI_DESIGN.md`,
`ASSET_AUDIT.md`, `ACCEPTANCE_TESTS.md`.

---

## 1. Design pillars

1. **One lane, readable at a glance.** A side view, two bases, units that walk, stop at
   their range and fight. A player must understand a fight in under two seconds at 64 px.
2. **Every unit answers a question.** No unit is a strict upgrade of another for the same
   job. A roster slot is a decision, not a number.
3. **Every era changes the question.** An era is not "+20 % stats"; it changes what the
   opponent must build, where the danger is, and how a base is broken.
4. **Winning a fight must matter; losing one must be survivable.** A local victory has to
   convert into pressure. A local defeat must not end the match immediately. Those two
   requirements are in tension, and the whole anti-snowball section exists to hold both.
5. **No hidden bonuses.** The AI uses the same economy, costs, era gates and population
   cap as the player. Difficulty changes decisions, not income.
6. **Accessible by construction.** Colour is never the only carrier of a meaning. Every
   status has a text label, every team cue has a shape, and every animation has a
   reduced-motion path.

### Anti-goals

- No hero units with abilities that replace the army.
- No card collection, gacha, stamina or real-time monetisation.
- No multiplayer, cloud dependency or account requirement in this scope.
- No technology tree with 60 nodes; the prototype's depth comes from timing, composition
  and positioning, not from a spreadsheet.
- No second lane, no flanking map, no hero micro. One lane is the identity.

---

## 2. Core loop

The loop has three nested decision cadences. The player is never asked to make a
high-frequency mechanical input; the skill is in timing and composition.

```
        every 1–3 s                      every 15–60 s                 every 2–4 min
   ┌──────────────────┐            ┌──────────────────────┐        ┌──────────────────┐
   │ train / ability   │  ───────▶  │ composition, turret, │ ─────▶ │ era, base upgrade│
   │ react to the lane │            │ repair, save or push │        │ win condition    │
   └──────────────────┘            └──────────────────────┘        └──────────────────┘
            ▲                                │                              │
            └──────────── information from the lane ◀──────────────────────┘
```

**Tactical loop (seconds).** Supplies tick. The player trains a unit, uses an ability, or
does nothing. A trained unit walks to the front, stops at its range and fights. The
information the player reads is: army sizes, unit types, health bars, turret state, base
health, supply income and era.

**Operational loop (15–60 s).** The player decides whether the current composition beats
the enemy's, whether to buy a turret or repair, and whether to spend the bank on units or
protect it for an era. This is where most matches are decided.

**Strategic loop (2–4 min).** The player commits to an era. An era-up is a large,
irreversible supply and experience payment that raises the base health pool, the income
rate and the roster, and (candidate) adds one population slot. It does not retroactively
buff existing units. A late-era unit is better for its cost, but the opponent's late-era
unit is the answer to it.

**Match loop.** Destroy the enemy base before the enemy destroys yours. If regulation time
expires, sudden death decides; a draw is a failure of the design, not an outcome.

---

## 3. Match structure and pacing

Target for the **prototype** (5 eras, 12–14 units, one lane):

| Window | What the player should experience | Design target |
|---|---|---|
| 0:00–0:30 | Build the first army; see the enemy's first units | first contact 25–40 s |
| 0:30–2:00 | First skirmishes; choose composition; first turret decision | first era-up 90–150 s |
| 2:00–4:30 | First real push; first base damage; second era | 1st base damage 150–300 s |
| 4:30–7:00 | Decisive composition; siege or ability breaks the line | median match 5:00–7:00 |
| 7:00–9:00 | Sudden death if the lane is still locked | P90 ≤ 9:00, draws < 5 % |

The shipped build currently reaches the time limit in mirror matches and a rush wins
against a passive opponent in about 100 s. Both are measured in `BALANCING_REPORT.md`.
The pacing target is therefore a *change*, not a description of the current build.

**Pacing rules**

- A match may not end before 90 s except by a deliberate all-in that the opponent failed
  to answer. The first 90 s are the build-up.
- A match should not reach the time limit with both bases above 90 % health. If it does,
  the lane is locked and the design has failed; sudden death is the safety net, not the
  plan.
- Every 60 s after 3:00, the player should be able to name the next win condition ("break
  the turret", "hold for era 4", "siege the base"). If not, the match is drifting.

---

## 4. Economy

### 4.1 Resources

| Resource | Source | Sink | Cap |
|---|---|---|---|
| Supplies | per-era trickle, kill bounty | units, turrets, base upgrade, repair, abilities, era advance | supply cap |
| Experience | damage dealt, kills | era gate only | none |
| Population | free | one slot per living unit and turret | per-era cap |
| Time | match clock | — | regulation + sudden death |

Supplies are the only currency. There is no second "gold" or "energy" bar; adding one
would double the UI and the AI surface for little depth.

### 4.2 Formulas

```
gross_income(side)   = era.supply_per_second
upkeep(side)         = Σ living_units(unit.cost × upkeep_rate)
net_income(side)     = max(gross_income − upkeep, gross_income × upkeep_floor)
supplies             = min(supply_cap, supplies + net_income × dt)
bounty(kill)         = victim.bounty × kill_bounty_multiplier × comeback_multiplier
xp(damage)           = damage_dealt × damage_xp_per_point × catchup_xp_multiplier
xp(kill)             = victim.bounty × kill_experience_fraction × catchup_xp_multiplier
```

Candidate values: `upkeep_rate = 0.0025` (0.25 % of unit cost per second),
`upkeep_floor = 0.15`, `upkeep` applies to living units only. For the shipped 12 units this
is 0.05–0.39 supplies/s per unit, i.e. a full 12-unit army consumes roughly 15–35 % of a
mid-era income. The exact value is a balance lever and is simulated in
`simulator/results/`.

**Why upkeep at all?** Without it, the cheapest unit is always the best supply-to-power
purchase and a 12-unit cap is the only limit. Upkeep makes army size a continuing cost and
gives the losing side a real recovery: fewer living units means lower upkeep, so the side
that just lost an army earns more net income. That is anti-snowball by construction, not a
hidden bonus.

### 4.3 Supply cap and bank protection

The cap prevents an unbounded bank. It must be above the most expensive era cost plus one
army (the shipped 1800 vs 1100 does this). A cap that makes an era unreachable is a bug;
`tests/balance_check.py` already checks this. The cap is not a comeback mechanic.

### 4.4 Era advancement

An era-up is paid in supplies and experience, and it is **not** refundable. Candidate
effects:

- base max health rises to the era's value (see §7);
- supply rate rises;
- the era's roster unlocks;
- one population slot is added (candidate; makes the era-up a military-capacity upgrade,
  not only a stat upgrade);
- one ability unlocks (candidate).

The shipped build fully heals the base on era-up. That is a defensive reset and a stall
mechanic. **Candidate: increase max health but heal only the gained amount (or 50 % of it),
not to full.** This is the single cheapest anti-stalemate change in the package; the
simulator tests it.

### 4.5 Catch-up (transparent, symmetric)

Catch-up is applied to both sides by the same formula, so it is not a hidden AI bonus:

```
era_deficit   = max(0, enemy_era − own_era)
health_deficit= max(0, enemy_base_fraction − own_base_fraction)
xp_multiplier = min(1.50, 1 + 0.15 × era_deficit + 0.25 × health_deficit)
era_discount  = max(0.70, 1 − 0.10 × era_deficit)
```

The player can see "Catch-up: +20 % XP" in the HUD when it applies. The multiplier is
capped so a losing player cannot leap two eras from one fight.

---

## 5. Combat model

### 5.1 The shipped model (unchanged)

- Health, damage, attack interval, attack range, move speed, projectile speed, splash.
- `attack_range` is a **gap** between body edges, not centre-to-centre.
- A unit advances while no enemy is inside its range; inside range it stops and fires on
  its interval.
- Projectiles travel; a projectile whose target died is discarded (no retargeting).
- Splash applies 60 % of the direct damage to other enemies within the radius.
- Units prefer the nearest enemy; a base is preferred last at equal distance; turrets are
  targets like units.
- Bases retaliate at very short range (shipped: 24 px gap, 12 damage, 1.6 s).

### 5.2 Candidate counter web

Add two data fields to every unit and structure:

- `attack_type`: `cut`, `pierce`, `impact`, `ballistic`, `blast`, `energy`.
- `armor_class`: `light`, `medium`, `heavy`, `shield`, `structure`.

Damage multiplier table (candidate; values are inputs to be tested, not a claim):

| attack ↓ / armour → | light | medium | heavy | shield | structure |
|---|---|---|---|---|---|
| cut | 1.25 | 1.00 | 0.80 | 0.85 | 0.75 |
| pierce | 1.10 | 1.25 | 0.85 | 0.70 | 0.80 |
| impact | 0.80 | 1.00 | 1.30 | 1.30 | 1.10 |
| ballistic | 1.20 | 1.10 | 0.75 | 0.90 | 0.70 |
| blast | 1.20 | 1.15 | 0.95 | 1.00 | 1.60 |
| energy | 1.00 | 1.10 | 1.25 | 0.80 | 1.20 |

The table is deliberately **not** a pure rock-paper-scissors cycle. Every attack type has
a worst case and a best case, and the worst case is never zero: a counter should win
clearly, not make the countered unit useless. The simulator measures whether the web
actually produces counters or just a new dominant unit.

**Important measured caveat:** in the current roster the tier/cost gap is larger than the
counter gap. A tier-1 impact unit does not beat a tier-5 heavy even with a 1.3 multiplier.
Counters are a within-tier tool, and the design must not promise otherwise
(`BALANCING_REPORT.md` §duels).

### 5.3 Role taxonomy

| Role | Job | Must lose to | Must beat | Prototype status |
|---|---|---|---|---|
| Vanguard | close, tank, hold the line | impact/shield line, siege if reached | skirmishers it reaches | existing melee |
| Skirmisher | fast ranged, punish slow | vanguard that closes, blast | slow line, siege | existing ranged |
| Line | soak, shield, protect ranged | impact, siege | cut/pierce | existing armoured |
| Siege | break turrets and base | fast vanguard/skirmisher | structures, static defence | **missing** |
| Support | repair, buff, debuff | anything if unprotected | long fights | **missing** (future) |
| Garrison | turret / static defence | siege, blast | units without siege | existing turret |

The prototype has no siege unit. That is a design gap, not a nice-to-have: without a
structure-damage specialist, a lane with equal production and a defender's spawn advantage
can lock permanently. A siege unit is the intended pressure valve. Candidate:
`medieval_trebuchet` (long range, blast, structure multiplier, fragile, tunnel-visioned)
and `industrial_field_gun`. Placeholder art is acceptable for gameplay; the art pipeline
follows the existing declaration format.

### 5.3b Measured role failures (fix before shipping the counter web)

The simulator's duel matrix exposes four roles that do not do their job even when the
counter multiplier is correct. These are design problems, not tuning noise:

| Symptom | Measured | Why | Candidate fix |
|---|---|---|---|
| The ram wins its same-tier duels 100 % | `medieval_ram` 380 HP + shield armour | it is a tank with a structure bonus, not a fragile siege engine | 300 HP, light armour, or a 50 % damage penalty vs units |
| The field gun wins its same-tier duels 100 % | range 260 vs rifle 200 | it stops and shoots before the rifle can close | range 220, or a minimum range, or a unit-damage penalty |
| The scout loses 0–100 to the heavy | it stops at 165 px and the heavy closes | speed has no value without kiting or a slow | a back-off behaviour at minimum range, or a slow on hit |
| The shield bearer has no early answer | shield 210 HP vs club 95 HP | the counter table is right; the roster lacks a tier-2 impact platform | a classical maceman (impact), or move the shield to a later era |

A counter multiplier is not a licence to ignore the platform. A tier-1 club with a 1.3×
multiplier still loses to a tier-5 heavy; that is acceptable. A tier-2 shield with no
tier-2 answer is not.

### 5.4 Target priority and siege behaviour

- Normal units: nearest enemy, base last at equal distance.
- Siege units: **advance until a structure is in range, ignoring enemy units in range**.
  This is what lets artillery break a stalemate, and it is also its weakness: the units it
  ignores are killing it. When no structure is in range, it walks toward the nearest
  structure.
- Turrets: nearest enemy in range, units before the base.
- Bases: nearest enemy in range (last-ditch retaliation only).

### 5.5 Base retaliation

The base is a **last-ditch** defender, not a third army. Candidate: range 120–150 px,
damage 14–18, interval 1.2 s, plus a last-stand bonus below 40 % health. The shipped range
of 24 px means a ranged unit can destroy a base from outside retaliation with impunity
once the defending army is gone; the candidate makes the final push a fight.

### 5.6 Turrets

- Three slots per base, placed in front of the base.
- A turret counts toward the population cap.
- A destroyed turret frees its slot; the next turret must reuse the **lowest free slot**,
  not "the number of living turrets" (the shipped code uses the count and can place two
  turrets on the same spot after a loss).
- Candidate second turret line per era: anti-unit (fast, low damage) vs anti-siege (slow,
  high single-target damage, bonus vs structure attackers). The prototype ships one line;
  the second is a future choice, not a requirement.

---

## 6. Special abilities

Abilities are the player's answer to a lane that is drifting. They are intentionally few,
cheap to implement, and readable.

| Ability | Unlock | Cost | Cooldown | Effect | Counterplay |
|---|---|---|---|---|---|
| Rally | era 1 | 60 | 60 s | +25 % damage, +10 % speed for 8 s | disengage, fortify, kill the army before it arrives |
| Volley | era 2 | 80 | 75 s | 45 blast damage to up to 3 front enemies | spread out, bait it on cheap units |
| Fortify | era 3 | 70 | 90 s | base and turrets take 45 % less damage for 10 s | wait it out, attack elsewhere (there is no elsewhere: attack after) |
| Repair | era 3 | 60 + 20×era | 45 s | heal base 12 % max health | burst damage, siege |
| Sabotage | era 4 (future) | 120 | 120 s | disable one enemy turret for 8 s | redundancy |

Rules:

- One global ability bar, three buttons, keyboard `Q/W/E` plus click. Every button shows
  cost, cooldown and a text label; colour is never the only cue.
- Abilities cost supplies, so they compete with the army. They are not free "ultimates".
- The AI uses the same abilities through the same functions. No AI-only ability.
- In the prototype, ship **Rally only** if schedule is tight. Volley/Fortify are the first
  post-prototype additions because they change stalemates most.

---

## 7. Base development

| Lever | Shipped | Candidate | Purpose |
|---|---|---|---|
| Base health | 1500 → 4600 by era | similar curve × 0.7–1.0 | lower health makes a push convert |
| Era-up heal | full heal | heal gained max only | removes a defensive reset |
| Explicit upgrade | +15 % max, cost growth 1.6, repair 2× gain | keep | a supply sink that trades army for survival |
| Repair | absent | 12 % max for 60 + 20×era | lets a defender survive a bad fight without erasing it |
| Turret slots | 3 | 3 | bounded defence |
| Last stand | absent | +80 % retaliation below 40 % | a comeback moment, not invulnerability |
| Retaliation | 24 px / 12 dmg | 120–150 px / 14–18 dmg | makes the final push a fight |

**Base health is a pacing dial.** The shipped 1500 at era 1 and 4600 at era 5 means a
5-unit push needs 20–40 s of uninterrupted damage, during which the defender produces
5–10 replacements. That is why equal armies stall. The candidate lowers effective base
health and stops the era-up full heal; the simulator measures the effect on match length
and rush win rate.

---

## 8. Era progression

### 8.1 Two ladders, one truth

The prototype ships **five eras at indices 0–4**. That ladder is frozen: changing the
indices now would invalidate the unit data, the AI, the tests and Mistral Vibe's in-flight
work. The full game is a **ten-era canonical ladder**. The five prototype eras are anchors
inside it; the other five are inserted between them. A migration updates `era_index` on
every unit and the era list together, as a separate, reviewed data migration.

| Canonical # | Era | Prototype index | Strategic identity |
|---|---|---|---|
| 1 | Stone Age | 0 | cheap swarm, no armour, short reach |
| 2 | Classical Age | 1 | formation, shields, first real reach |
| 3 | Medieval Age | 2 | armour vs reach, first siege |
| 4 | Gunpowder Age | — | pike-and-shot, artillery, linear warfare |
| 5 | Industrial Age | 3 | volume of fire, shrapnel, entrenchment |
| 6 | Modern Age | — | combined arms, precision, mobility |
| 7 | Information Age | — | drones, electronic warfare, stealth |
| 8 | Robotic Age | — | autonomous walkers, repair swarms |
| 9 | Exotic Age | — | energy shields, gravity, phase |
| 10 | Futuristic Age | 4 | hard light, exo-frames, decisive power |

The five new eras are described in `ROSTER_SPECIFICATIONS.json` with unit archetypes,
structures, economy, strengths/weaknesses and art-direction requirements. They are
**future content**, not prototype scope. The canonical stats are a first candidate pass:
the file's `validation.warnings` lists the units that sit outside the era's coarse power
band (tanks, siege and support deliberately sit below the damage band). The canonical block
has not been simulated; do not ship a number from it without a balance run.

### 8.2 Era identity rules

- An era must introduce at least one **new question**, not only bigger numbers. Examples:
  Classical introduces the shield line (cut damage is no longer enough); Medieval
  introduces armour and the first siege; Gunpowder introduces ranged dominance and
  artillery; Information introduces a support/EW unit that is useless alone.
- An era may reuse a previous unit as a cheaper filler. It may not make the previous
  era's specialist strictly obsolete for the same cost.
- The era-up must be visible in the HUD as a text state ("Era 3 — Medieval, next: 420
  supplies + 170 XP"), never only as a colour or icon.

### 8.3 Unlock and cost curve

Candidate prototype costs (frozen data): 220/70, 420/170, 700/330, 1100/560. The simulator
shows that with the shipped income and constant combat, a side that also fights cannot
reach era 4 before ~9 minutes. Two candidate fixes are tested:

1. lower era costs by 15–25 %; or
2. increase income per era and add one population slot per era.

The design preference is (2) plus the no-full-heal rule: it rewards the era-up with
capacity, not only with a stat, and it does not make the early game meaningless.

---

## 9. Enemy AI

Full design and pseudocode: `AI_DESIGN.md`. Summary:

- Six personalities: Aggressive Rush, Defensive Economy, Balanced Progression, Technology
  Rush, Counter-Unit Adaptation, Siege-Focused.
- One utility loop parameterised by weights, not six code paths.
- The AI uses the same purchase, era, turret, repair and ability functions as the player.
- Difficulty is decision quality: reaction interval, mistake rate, adaptation, reserve
  discipline, foresight. No resource multiplier is the default.
- The AI must have a threat response: when the enemy army is visibly larger or the base is
  below 75 %, it stops saving for an era and buys defenders. Without it, a builder AI
  saves for an age it never reaches.

---

## 10. Preventing dominant strategies

A dominant strategy is a choice that wins regardless of the opponent's answer. The
measured baseline has one: an early cheap-melee rush beats every builder policy
(`BALANCING_REPORT.md`). The design answer is a package, not a single nerf:

| Lever | Effect | Risk |
|---|---|---|
| Counter web | composition matters within a tier | tier gap can overpower it |
| Upkeep | cheap mass has a continuing cost | can punish the loser if too strong |
| Base retaliation + last stand | rushing the base is a fight | can make defence too strong |
| No era-up full heal | chip damage persists | can make era-up feel weak |
| Siege units | a locked lane can be broken | can become the new dominant unit |
| Population slot per era | tech gives capacity | can accelerate snowball |
| Threat-aware AI | the defender actually defends | better AI can mask a game flaw |
| Sudden death | no draw | can decide a match on a timer |

**Targets** (measured, not asserted):

- no single unit wins more than 60 % of its cross-roster duels at its own tier;
- no mono-composition beats the balanced policy more than 60 % over 40 seeds;
- personality mean win rates lie in 35–65 % against the field;
- no policy exceeds 75 % against every other policy.

If a target fails, the answer is a data change plus a re-run, not a new mechanic.

---

## 11. Preventing excessive snowballing

Snowballing is acceptable up to the point where the losing player has no decision left.
The design target is **lead conversion 60–80 %**, not 100 %: a one-era lead should usually
win, not always.

| Mechanic | Who gets it | Why it is fair |
|---|---|---|
| Catch-up XP | the side behind in era or base health | same formula both sides, visible |
| Era discount | the side behind in era | capped at 30 % |
| Bounty comeback | the side behind in base health | capped, only on kills |
| Upkeep | the side with fewer units pays less | symmetric; rewards recovery |
| Base last stand | the defender below 40 % | ends when the base dies; no invulnerability |
| Sudden death | both sides | ends the match; no draw |

What is **not** used: free units, hidden income, AI resource multipliers, stat rubber-banding
during combat, or "the losing side deals more damage". Those are invisible and teach the
player nothing.

---

## 12. Replayability

- Six AI personalities with different opening, composition and era timing.
- Three difficulty levels per personality (Cadet, Veteran, Commander) via decision quality.
- Seeded matches: the same seed and the same inputs reproduce the same match (the
  simulator is the reference; the game should expose a seed for tests).
- Composition space: 12 prototype units × 5 eras × 3 turret choices × 3 abilities. The
  number of *viable* openings is the metric, not the nominal count.
- Future: daily seed, modifiers (low income, no turrets, double population), campaign
  chapters. These are post-prototype; they are not needed to make the core loop replayable.

---

## 13. Accessibility

Accessibility is a set of defaults, not a settings page bolted on at the end.

### Visual

- Team identity: blue vs orange **plus** disc vs diamond badge **plus** ground ring
  **plus** spawn side and facing. Colour is never the only cue. The measured CVD colour
  distances are in `ASSET_AUDIT.md`; the shapes carry the meaning if the hues collapse.
- Every status has text: supplies, income, era, XP, population, base health, ability
  cooldown, catch-up. No icon-only state.
- Health bars use length and a number on the base; unit bars are backed by a dark outline
  so they survive the ground colour.
- Minimum contrast target: 3:1 for large text and UI shapes, 4.5:1 for body text, against
  the actual battlefield background (`#1a1f2b`/`#2b2621`).
- UI scale 100/125/150 %, independent of resolution.
- Reduced motion: disable screen shake, damage-number float, idle bob and hit flash
  strobing; keep a static tint and a text damage log.
- Colour-vision modes: protanopia, deuteranopia, tritanopia simulation is a **test**, not a
  player setting; the game must already pass without it.

### Motor

- Mouse-first, but every action has a keyboard shortcut (`1–6`, `E`, `T`, `Q/W/E`, `Space`,
  `R`, `Esc`).
- No precision clicking during combat; buttons are large and persistent.
- Pause is a real pause: training, era-up, upgrades and abilities are **disabled** while
  paused (the shipped build allows purchases during pause, which is an exploit and an
  accessibility problem: a player who pauses to think gains an advantage).
- Game speed 0.75× / 1× / 1.25× for players who need more reading time; the AI uses the
  same clock, so it is not a difficulty cheat.

### Cognitive

- One lane, one resource, three abilities. The HUD shows the **next** decision ("Era 3 in
  120 supplies", "Turret slot 2 free"), not only the current state.
- The first match starts with a short, skippable overlay: "train → they walk → break the
  base". No tutorial campaign.
- Failure feedback: after a loss, the result screen names the cause ("your line had no
  answer to armour", "you banked too long"). The simulator's telemetry is the source of
  these categories; the game should record the same counters.

### Auditory

- Audio is optional. Any cue that matters has a visual equivalent (hit flash, damage
  number, base bar, text log). No audio-only warning.

### Difficulty

- Cadet: slower AI reactions, fewer adaptations, the AI sometimes leaves a counter on the
  table. No extra player income by default.
- Veteran: the reference AI.
- Commander: faster reactions, full adaptation, better reserve discipline.
- An explicit "Assist" toggle may give the player +10 % income; it is labelled as an
  assist, not hidden in a difficulty name.

---

## 14. Scope: mandatory, recommended, future

### 14.1 Prototype mandatory (P0) — finish and fix, no new systems

| Item | Why | Effort |
|---|---|---|
| Pause must block purchases | pause currently grants free planning/queue advantage | 0.5 h |
| Turret slot reuse by lowest free slot | two turrets can overlap after a loss | 0.5 h |
| Remove dead turrets from the entity list | unbounded entity growth in a long match | 0.5 h |
| Fix splash XP (`min(secondary, secondary)`) | XP is overcounted on splash | 0.5 h |
| Deterministic RNG separation | damage-number jitter currently shares the AI RNG | 1 h |
| One siege unit row + placeholder art | the roster has no structure-damage role; lane can lock | 2–4 h |
| Base defence + no era-up full heal (tuned) | the measured rush dominates; the reset stalls | 1 h |
| Threat-response AI | a builder AI must defend before saving | 2 h |
| Acceptance suite from `ACCEPTANCE_TESTS.md` | the prototype must be independently verifiable | 1–2 d |

### 14.2 Prototype recommended (P1) — only if the milestone has room

| Item | Why | Effort |
|---|---|---|
| Attack type / armour class fields + counter table | the depth layer; data-only until UI tooltips | 2–3 d |
| Upkeep | anti-mass and anti-snowball in one term | 0.5 d |
| Catch-up XP / era discount | lead conversion target | 0.5 d |
| Rally ability | first active decision; tests the ability architecture | 1–2 d |
| Two AI personalities (Rush, Balanced) | the personality architecture, not all six | 1–2 d |
| Base repair | defensive supply sink | 0.5 d |
| Sudden death | no-draw guarantee | 0.5 d |

### 14.3 Post-prototype (P2/P3)

| Item | Why later |
|---|---|
| Five new eras + ~20 units | content, art cost, migration of era indices |
| Full six-personality AI + difficulty | needs the counter web and abilities to be meaningful |
| Volley / Fortify / Sabotage | ability architecture first |
| Technology tree | scope; the era ladder already provides progression |
| Campaign, meta progression, saves | out of prototype scope by decision |
| Second turret line, support units | needs art and a longer balance pass |
| Build queue / build times | strong anti-rush lever, but changes the core feel; test first |

**Explicit non-goals for this design:** multiplayer, mobile layout, hero units, procedural
maps, monetisation, cloud services.

---

## 15. Data contract for implementation

The game already reads `game/data/*.json`. The design needs these additional fields, all
optional with safe defaults so the shipped data keeps working:

```jsonc
// units.json row
{
  "attack_type": "cut",        // cut|pierce|impact|ballistic|blast|energy, default cut
  "armor_class": "light",      // light|medium|heavy|shield|structure, default light
  "tier": 1,                   // 1..10, default 1
  "upkeep": 0.0,               // absolute supplies/s, default cost × upkeep_rate
  "structure_multiplier": 1.0, // extra multiplier vs base/turret, default 1
  "prefer_structure": false,   // siege tunnel vision, default false
  "build_time": 0.0            // future: seconds in the recruit queue, default 0
}
// ages.json row
{
  "population_cap": 12,        // future: per-era cap, default balance.match.population_cap
  "ability_unlock": "rally"    // future, default none
}
// balance.json
{
  "economy": {"upkeep_rate": 0.0025, "upkeep_floor_fraction": 0.15},
  "catchup": {"xp_per_era": 0.15, "xp_per_health": 0.25, "xp_cap": 1.5,
              "era_discount_per_era": 0.10, "era_discount_floor": 0.70},
  "base": {"repair_cost_base": 60, "repair_health_fraction": 0.12,
           "last_stand_threshold": 0.40, "last_stand_bonus": 0.80},
  "match": {"base_retaliation_range": 150, "base_retaliation_damage": 16,
            "base_retaliation_interval": 1.2, "sudden_death_start": 480}
}
```

Defaults preserve the current behaviour exactly. A field that is present but unused is
cheaper to review than a field that is invented in code.

---

## 16. Open questions and risks

1. **Counter web vs tier.** The simulator shows that a 1.3 multiplier does not let a tier-1
   unit beat a tier-5 unit. Is that acceptable? The design says yes: counters are a
   within-tier tool. If playtests disagree, the answer is a flat armour subtraction, not a
   bigger multiplier.
2. **Siege dominance.** A long-range siege unit can hit a base from behind the line. The
   first simulator run made it win in 23 s from a 800-supply start. It needs a fragility
   and cost pass; the design does not ship it untuned.
3. **Upkeep and the loser.** Upkeep helps the side that just lost an army, but if it is too
   strong, the winning side cannot convert. The sweep in `BALANCING_REPORT.md` gives the
   range.
4. **AI quality masking balance.** A threat-aware AI makes the defence look better than
   the game is for a human. The reports separate "mechanics only" from "mechanics + AI".
5. **Art throughput.** Five new eras × 3–4 units is 15–20 new cycles, roughly 2–4 GPU hours
   per unit at the measured Phase 03 rate, plus human review. This is the real cost of the
   canonical ladder, not the JSON.
6. **Accessibility is not verified by a screenshot.** The acceptance suite checks contrast,
   labels, keybinds and pause semantics; it cannot check whether a player understands the
   game. That remains a human playtest, and the report says so.
