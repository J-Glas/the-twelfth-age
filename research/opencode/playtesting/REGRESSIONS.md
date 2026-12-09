# Regression catalogue

`tests/test_regressions.py` is the executable form of this file. Two kinds of
test:

- **Guard** (PT-Gxx): true today, must stay true. A failure is a regression.
- **Tripwire** (PT-Rxx): the defect exists today. The test is marked
  `unittest.expectedFailure`, so the suite is green while the defect is open.
  When someone fixes it, unittest reports **unexpected success** and the
  tripwire must be promoted to a guard. A fix cannot land silently.

Run:

```powershell
cd research/opencode/playtesting
python -m unittest discover -s tests -v
```

Current status: **7 guards pass, 6 tripwires expected-fail, 13 tests, 18 s.**

## Guards

| ID | Property | How it is checked | Cost |
|---|---|---|---|
| PT-G01 | The lab reads a committed snapshot | `snapshot.load()` resolves the last commit touching `game/data`, all four blobs parse, hashes present | <1 s |
| PT-G02 | A refused action does not mutate state | 8 illegal calls (no supplies, no XP, at cap, above slots, repair disabled); before/after state must be identical | <1 s |
| PT-G03 | Random action sequences keep state valid | 25 trials × 100 actions of mixed legal/illegal calls; supplies, population, queue, turrets, health, era, entity finiteness | 3 s |
| PT-G04 | Turrets cost population and the cap is enforced | buy a turret, fill to cap, next train is refused with `population full` | <1 s |
| PT-G05 | Replays are deterministic | same seed twice → same winner, duration, trained count | 1 s |
| PT-G06 | Supplies never leave `[0, cap]` | fuzz, filtered to the two supply violation kinds | 2 s |
| PT-G07 | Mirror play climbs the era ladder | AI vs AI, median era at 300 s ≥ 2 | 8 s |

## Tripwires

| ID | Property that should hold | Current measurement | Flips when |
|---|---|---|---|
| PT-R01 | No strategy destroys the AI base inside 90 s | 12/12 champion wins, median 59 s | P0-1 + P0-2 land |
| PT-R02 | The AI's first purchase is not its weakest unit | first purchase is `prehistoric_hunter`, 0/4 mono | P0-1 lands |
| PT-R03 | A ranged mono strategy is competitive | hunter 0/4, ranged 0/4, archer 0/4, crossbow 1/4 | P1-1 lands (≥3/6) |
| PT-R04 | An era advance does not restore >50 % of the base | 92-93 % of new max, up to 4240 HP | P1-2 lands |
| PT-R05 | No archetype beats every other | `turret_spam` beats 7/7 at 100 % | P2-1 lands |
| PT-R06 | Units above era 2 are used in normal play | 8 of 12 units never bought by any composed archetype | P0-1 + P0-2 land, or the rush is slowed |

## How to promote a tripwire

1. Remove `@unittest.expectedFailure`.
2. Tighten the threshold to the level the fix guarantees (not to the level it
   happened to reach on one seed).
3. Add the measured before/after to `FINDINGS.md` via the suite that produces
   it, not by hand.
4. Re-run `python run_lab.py --suite all` and commit `results/` with the fix.

## What is deliberately *not* a regression test

- **Balance numbers themselves.** "Melee must cost 20" would freeze a design
  choice. The tests assert properties (no dominant archetype, a competitive
  ranged unit), not values.
- **The simulator's own unit tests.** `research/opencode/simulator/tests` covers
  the model's helpers; this suite drives the public action API in sequences a
  player can produce. Where they overlap, the overlap is stated in `METHOD.md`.
- **Frame-accurate behaviour.** The simulator steps at 0.1 s; a 1/60 s
  regression belongs in the game's own GDScript tests.
