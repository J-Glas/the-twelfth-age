# Prioritised recommendations

> **Status after the efffda7 re-baseline (2026-12-10).** This file was written
> against the old baseline. Of its recommendations: **P0-2 is CLOSED** (production
> adopted the attrition phase, D72 — a different mechanism than the proposed
> overtime, same goal, measured working), **P1-1 is CLOSED as stated** (the
> production data pass made era-0 ranged mono win 6/6; the dead content moved to
> the late roster), **P1-2 is CLOSED** (`era_advance_heal_fraction: 0.0`), and
> **P2-1 is CLOSED** (no archetype sweeps the matrix any more). **P0-1 is
> CONFIRMED and strengthened**: the champion still wins 12/12 at 61.7 s, the
> flatness worsened (100 % of sampled genomes win), and the measured decisive
> lever is the *reserve* — every no-reserve variant holds the champion to 0/8
> while the match now ends by play, so the old "the game cannot end" objection
> is gone. Two new open findings are recorded in `REBASELINE_efffda7.md` and
> `FINDINGS.md`: the attrition tie-break resolves exact ties against the player
> side (PT-R07), and the late roster remains dead content (PT-R06). The text
> below is kept for the reasoning, not as the current to-do list.

Each recommendation names the finding it answers, the file it changes, the
measurement that justifies it and the test that flips when it is done. Numbers
come from `results/*.json`; the measurement commands are in `README.md`.

The order is by *severity × cheapness*, not by how interesting the problem is.
P0 items are the ones that make a match a non-game today.

---

## P0-1 — Fix the AI's opening: best unit, and save only when close

**Answers:** F1, F2, F6 (the AI loses every match inside 60-120 s to a strategy
that simply buys the cheapest melee unit).

**Where:** `game/scripts/battle.gd::_ai_decide`, the unit loop (the
`for unit_id in data.roster(...)` block) and the reserve line
(`reserve = next_cost`).

**What the measurements say**

- The AI's first purchases are `prehistoric_hunter` because that is the first
  row of the era-0 roster. 5 hunters cost 150 supplies; the same 150 buys 7
  melee. The AI starts every match 5 units against 7.
- The hunter loses every mono duel (0/4) while melee wins every one (4/4).
- 72 % of 90 randomly sampled spending strategies beat the AI; the median
  sampled genome wins every one of its 8 matches. The best genome wins
  12/12 on 12 fresh seeds at 59 s.
- Changing only the unit choice (`melee_first`) delays the loss 59 s → 96 s.
  Changing only the reserve (`no_era_reserve`) delays it to 600 s. Changing
  **both** takes the champion from 12/12 to **0/8** (Wilson upper bound 32 %).

**Proposed change (two edits, no new data field)**

1. Replace the roster-order loop with a score, e.g.
   `(damage / attack_interval) / cost`, with a ×1.35 bonus for `attack_range < 40`
   so front-line units are preferred while the ranged units are being fixed.
2. Keep the era reserve, but only once the AI is actually close to affording
   the next era: `reserve = next_cost if supplies >= next_cost * 0.75 else 0`.

Both are implemented and measured in `lab/interventions.py`
(`melee_first_smart_reserve`), which is a subclass of the shipped policy with
only those two decisions changed.

**Acceptance:** `tests/test_regressions.py::test_PT_R01` and `PT_R02` stop being
expected failures; the champion's win rate against the AI falls below 50 % in
`results/fixes.json`.

**Risk:** with the reserve change the AI never banks early, so it can stay in
era 0 in a long game. That is acceptable only together with P0-2; the measured
combination is exactly the 600 s draw described there.

---

## P0-2 — Give the match an end: sudden death or overtime

**Answers:** F7 and the second half of F10 (with P0-1 applied, 8/8 matches run
the full 600 s with both bases untouched).

**Where:** `game/data/balance.json` (`match.time_limit_seconds`) and the
overtime block in `battle.gd::_check_end` / `advance` loop.

**What the measurements say**

- Shipped mirror play: 8/8 matches end at the time limit with **0 % base
  damage** on either side.
- With the fixed AI and `overtime_enabled` (120 s, 1 % base decay per second),
  undecided matches fall from **8/8 to 0/8** and every match ends by base
  destruction at a median of 700 s.

The simulator already implements both `overtime_enabled` and
`sudden_death_enabled`; this recommendation is to ship one of them, not to
invent one. Overtime is the cheaper of the two because it needs no new damage
scaling.

**Acceptance:** `test_PT_R01` still passes and no match in the depth suite ends
`undecided`; add a guard that `undecided_rate == 0` in the mirror.

**Risk:** overtime as configured decays both bases and resolves the tie on
kills, so it can end in a double destruction. If that reads badly, decay only
the base with the lower health fraction, or use `sudden_death_enabled` instead.

---

## P1-1 — Make ranged units viable, or delete them from the roster

**Answers:** F3 (all three era-0/2 ranged units are strictly dominated; the
crossbow wins 1/4).

**Where:** `game/data/units.json` (`attack_range`, `damage`, `health` for
`prehistoric_hunter`, `prehistoric_ranged`, `medieval_archer`, and to a lesser
degree `industrial_grenadier`).

**What the measurements say**

- Mono win rates against the shipped AI: melee 4/4, spearman 4/4, knight 4/4,
  armored 4/4, rifle 4/4, scout 4/4, heavy 4/4; hunter 0/4, ranged 0/4, archer
  0/4, crossbow 1/4, grenadier 3/4.
- The arithmetic: a ranged unit stops at its range and fires while the melee
  unit closes at 52 px/s. At era 0 the free-fire window is
  `(150 − 6) / 52 = 2.8 s` of 5.9 dps ≈ 16 damage, against a 33 HP deficit.
  The range advantage is smaller than the stat disadvantage.

**Proposed change**

- Raise `attack_range` of the era-0 ranged pair to 230-250 (free fire 4.3-4.7 s
  ≈ 25-28 damage) and add ~8 HP, or
- reduce `move_speed` of era-0 melee from 52 to 44 (free fire 3.3 s) **and**
  add 8 HP to the ranged pair, or
- accept that this era has no ranged role and remove the units from the roster
  rather than shipping dead content.

The first option is the least invasive. The lab is the measuring instrument:
`python run_lab.py --suite probes` prints the mono ladder again.

**Acceptance:** `test_PT_R03` stops being an expected failure (at least one
ranged unit wins ≥ 3/6 mono matches).

**Risk:** buffing range without touching melee speed makes ranged units win
the duel but still lose to a rush that ignores them. Re-run the archetype
matrix after the change, not only the mono ladder.

---

## P1-2 — Stop the era advance from being a free full repair

**Answers:** F5 (an advance restores up to 4240 HP, 886 HP per 100 supplies,
while the explicit repair is disabled).

**Where:** `game/scripts/battle.gd::advance_era` — the line
`base.health = new_max`.

**What the measurements say**

| Era step | HP before | HP after | Healed | HP per 100 supplies |
|---|---:|---:|---:|---:|
| 0 → 1 | 150 | 2100 | 1950 | 886 |
| 1 → 2 | 210 | 2800 | 2590 | 617 |
| 2 → 3 | 280 | 3600 | 3320 | 474 |
| 3 → 4 | 360 | 4600 | 4240 | 386 |

The correct play when losing the base race is therefore to stop defending and
bank the era cost: the advance undoes the damage *and* keeps the upgrade.

**Proposed change:** set health to
`min(new_max, old_health + (new_max - old_max) * 0.5)` — the upgrade grants
half of the health *gain*, not a full reset. The simulator already models this
as `era_up_full_heal=False, era_up_health_fraction_of_gain=0.5`; the measured
effect is in `results/probes.json` if the flag is flipped.

**Acceptance:** `test_PT_R04` stops being an expected failure (no advance
restores more than 50 % of the new maximum).

**Risk:** bases become much easier to finish after a lost fight; pair with
P0-2 so that losing a base is a decision, not a formality.

---

## P2-1 — Turret stacking is the best move in the scripted metagame

**Answers:** F4 (`turret_spam` beats all 7 other archetypes outright; the matrix
has no counter).

**Where:** `game/data/balance.json` (`battlefield.turret_max_slots`,
`turret_slot_offset`) and `game/data/structures.json` (per-era turret cost,
damage, health).

**What the measurements say**

- `turret_spam` — three turrets, two base upgrades, era rush, cheap melee —
  beats `balanced`, `economist`, `passive`, `rush_melee`, `rush_ranged`,
  `technologist` and `turtle` at 100 % in 3 seeds per cell.
- Turrets consume population (verified), so three turrets cost a quarter of the
  army cap; they are still worth it because they add damage without exposing
  units.
- Against the shipped AI, turrets are irrelevant: the pure melee rush wins in
  59 s, before the first turret is affordable. The domination is a
  player-vs-player problem, not a player-vs-AI one.

**Proposed change (pick one, measure with the matrix)**

- limit to 2 turrets per side (`turret_max_slots: 2`), or
- raise the era-0 turret cost 70 → 90 and keep three slots, or
- give turrets a population cost of 2 so three turrets cost half the army.

**Acceptance:** `test_PT_R05` stops being an expected failure (no archetype
beats every other).

**Risk:** turrets are the only defensive purchase in the game; nerfing them
without P0-1/P0-2 makes the rush stronger. Do the P0 items first.

---

## P2-2 — Roster order should be cosmetic, not a policy

**Answers:** F2, and the root cause behind F1.

**Where:** `game/data/ages.json` (`units` arrays) and `battle.gd::_ai_decide`.

**What the measurements say:** the era-0 roster is
`hunter → ranged → melee`; the AI buys the first affordable row. Nothing in the
data says that order means "preference", but the AI treats it as one.

**Proposed change:** after P0-1 the AI no longer reads order as preference; this
recommendation is to keep it that way and document it, so a future roster edit
cannot silently change AI strength.

**Acceptance:** a unit test asserts that reordering `ages.json` rosters does not
change the AI's first purchase.

---

## P3 — Keep the laboratory in the loop

- Run `python run_lab.py --suite all` before any balance change and store the
  `results/` diff with the change.
- Run `python -m unittest discover -s tests` in CI. The six expected failures
  are the open defects; "unexpected success" means a fix landed and its tripwire
  must be promoted to a guard.
- The guards (PT-G01..G07) cost about 18 s and cover the invariants that should
  never regress: refusal without mutation, state bounds, determinism, era
  reachability.

## What not to do

- **Do not nerf melee damage first.** Melee is not overpowered; the AI's unit
  choice and reserve are. Nerfing melee would slow the rush without fixing the
  reason it wins, and it would weaken the only unit the AI can use.
- **Do not add a new unit to fix the roster.** F8 shows the roster above era 2
  is never reached in normal play; new content would not be reached either.
- **Do not tune against the AI alone.** The turret result only appears in
  archetype-vs-archetype play; the melee result only appears against the AI.
  Both matrices are needed to see the whole game.
