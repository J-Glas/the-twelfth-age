# Balance tuning from the duel matrix — T-G08

Task T-G08 (milestone G), requirements REQ-G03 and REQ-G04. Verification suites: `balance`
and `duel`. The measurement is `reports/duel_matrix.json`: 12 units, 144 ordered pairings,
3 seeds, 90 s window, both AIs off, one unit per side. The suite judges the matrix it has
just produced, and pins the file to `sha256(units.json)`.

## What the matrix exposed

| finding | before |
|---|---|
| `medieval_knight` (cost 75, era 2) scores 0.771 against ranged opponents | 20 wins of 22, beaten only by the dearest unit. The single largest one-axis score in the roster, and the value `docs/DECISIONS.md` D63 named as T-G08's job |
| `medieval_armored` (cost 92) scores 0.708 against ranged opponents | 18 wins of 22 |
| the two worst matchups in the matrix were decided by a handful of hit points | `industrial_rifle` vs `medieval_knight`: the knight survives with 20 of 210; `industrial_rifle` vs `medieval_armored`: the wall survives with 15 of 300 |

Both scores sit above the 0.70 ceiling on one axis. The gate does not block on that (it
blocks when *both* axes exceed it, D63), so this is a tuning finding, not a test failure.

The direction of the problem is stated by `docs/GAME_DESIGN_DOCUMENT.md`: "A late-era unit is
simply better than an early-era unit for its cost." The matrix said the opposite — the
era-2 knight beat the era-3 rifleman (96), the era-4 skirmisher (105) and the era-3 grenadier
(118). The rifleman is the unit whose own blurb promises this matchup: "Volume of fire. Melts
armour it can keep at range."

## The change

One number, in `game/data/units.json`:

```diff
       "id": "industrial_rifle",
-      "damage": 17,
+      "damage": 22,
```

`attack_interval` was deliberately not touched: REQ-G05 ties each unit's attack cycle to its
interval within 25 %, so damage is the knob that cannot desynchronise the animation.
Measured need, not a guess: at damage 17 the rifleman lands 10 shots and is one hit short of
the knight's 210 health; at 20 it still loses that race, at 21 it wins by exactly lethal
health, at 22 it wins with one point of margin (damage 22 and 23 produce an identical matrix,
so the smaller value was kept).

## Before / after, from the two matrices

Exactly four cells changed — the two armour pairings, both lane sides:

| pairing | before | after |
|---|---|---|
| `medieval_knight` vs `industrial_rifle` | knight wins, 9.73 s | rifleman wins, 8.83 s |
| `medieval_armored` vs `industrial_rifle` | wall wins, 14.45 s | rifleman wins, 12.67 s (rifleman keeps 35 hp) |

| unit | wins | score vs melee | score vs ranged |
|---|---|---|---|
| `medieval_knight` | 20 → 18 | 0.467 → 0.467 | **0.771 → 0.629** |
| `medieval_armored` | 18 → 16 | 0.177 → 0.177 | **0.708 → 0.565** |
| `industrial_rifle` | 16 → 20 | 0.135 → 0.483 | 0.646 → 0.646 |

| property | before | after |
|---|---|---|
| units above the ceiling on any single axis | 2 | **0** |
| highest single-axis score | 0.771 | **0.646** |
| highest dual-axis floor (`dominance.worst`) | 0.467 (`medieval_knight`) | 0.483 (`industrial_rifle`) |
| cheaper unit beats the dearer one | 14 pairs | 12 pairs (floor in data: 4) |
| counter eras | 5 | 5 |
| units nobody beats | `futuristic_heavy` (dearest) | `futuristic_heavy` (dearest) |
| ceiling violations | 0 | 0 |
| unresolved / unstable / lane-swap contradictions | 0 / 0 / 0 | 0 / 0 / 0 |
| matrix `units_sha256` | `d361fae5…` (previous `units.json`) | `feb3fcba…` (current `units.json`) |

The dual-axis floor barely moved (0.467 → 0.483). That is honest and expected: the metric's
floor is set by how a unit fares against both classes, and in this combat model a ranged unit
cannot win against a melee unit of comparable cost (see below). The improvement is on the axis
where the roster actually had a problem: no unit is above the ceiling on either axis any more,
and the headroom on the strongest axis grew by 0.125.

## What is not fixed, and why

- **`prehistoric_ranged` wins 0 of 22 duels.** It is the roster's only unit that wins nothing,
  and it loses to the cheaper club (20) as well as to the dearer hunter (30). This is
  structural, not a number: `game/scripts/battle.gd` `_unit_think()` stops a unit as soon as a
  target is in range and never retreats, so a 55-health archer cannot out-trade a 95-health
  club that reaches it. Making the sling win would only hand the 0-win record to the hunter.
  A real fix is a behaviour change (kiting, or a ranged unit that keeps its distance), which
  is outside a data-only task and outside this task's scope.
- **Mirror duels are not all draws.** `prehistoric_melee` vs itself is won by the second-spawned
  side, while `medieval_archer` vs itself ends in mutual destruction. The `duel` suite's
  lane-swap check compares *a vs b* with *b vs a*, so a mirror can never contradict it. Worth a
  task of its own; it is a simulation-order question, not a balance number.

## How this was verified

```
powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite balance   -> PASS (282 checks)
powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite duel      -> PASS (40 checks)
```

Also run because the change touches the data every suite reads, though not this task's suites:

```
powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite smoke        -> PASS (209 checks)
powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite sim          -> PASS (72 checks)
powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite acceptance   -> PASS (44 checks)
```

`sim` matters here: it compares a fixed-seed match against `docs/GOLDEN_MATCH.json`, and a
changed `units.json` may move that fingerprint. It did not — the golden match never fields a
rifleman before its decision.

No threshold, floor or check was changed to reach these numbers.
