# Decision: era advance replaces the roster (issue #170, 2026-12-14)

Owner playtest bug: reaching Orbital still showed nine unit cards and the new era's
units never became trainable. The locked beta rule (`docs/factory/BETA_DECISIONS.md`)
already said "clear previous-era units on Era Advance so only current-era units train
and exist"; the shipped roster was cumulative instead.

## Rule implemented

- Each era offers exactly its own 3 units (Melee/Ranged/Heavy) and exactly 3 turret
  choices. `GameData.roster(era)` and `GameData.turrets_for_era(era)` are exact-era
  sets; `can_train` requires the unit's era to equal the side's current era, and keys
  1-3 train the current era's cards (Q/W/T buy the turret choices; Q keeps buying the
  era's primary turret exactly as before).
- On any era advance, every living unit whose era is earlier than the advancing side's
  new era leaves the field - on **both** sides, by the same rule for player and enemy
  AI (issue #170 wording). Units of the new era or later (only possible on the other
  side) stay. Cleared units count as lost for their owner but credit no bounty, kill
  or experience: the advance is a rules reset, not a kill.
- Queued orders from a cleared era are **refunded in full and dropped** on both sides
  (the documented choice; the same full refund a manual cancel pays). A stale queued
  order can never spawn: the queue tick refunds and drops any entry whose era no
  longer matches its side.
- Already-built turrets stay standing with their bought stats in every era; only the
  turret offer changes to the new era's three choices.
- New turrets added in data: a rapid and a heavy variant beside each era's existing
  balanced primary (`game/data/structures.json`), so each era has three choices with
  distinct cost/reach/cycle trade-offs. The primary keeps its id and stats, so the
  golden scenario, the AI's default turret buy and `turret_for_era()` callers are
  unchanged.

## Evidence

- `game/tests/era_roster.gd` (133 checks): walks one match through all three eras and
  every advance, asserting the exact 3+3 offer, hotkeys, both-sides clearing, queue
  refunds, standing turrets and immediate unlock; plus the enemy-advance mirror.
- Screenshots `reports/screenshots/issue170_era0.png` .. `issue170_era2.png`: bottom
  bar per era showing exactly 3 unit cards on keys 1-3 and the era's 3 turret choices
  on Q/W/T.
- Golden match re-recorded (`docs/GOLDEN_MATCH.json`): the scenario file is unchanged,
  the enemy advance at step 3240 now clears the remaining Mythic units.

## Consequence worth knowing

With dearer exact-era rosters the lane is sparser, so the clustered-special AI rarely
found a cluster it could also afford. `_ai_special_pending()` now holds a clustered
tier's spending while a fight is forming (twice the strike radius) until the bank
covers the special; firing still requires a true cluster inside the radius. The
`difficulty` suite passes with this (Impossible fires its special again; default-tier
matches stay inside the 600-900 s band).
