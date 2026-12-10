# Regression catalogue

`tests/test_regressions.py` is the executable form of this file. Two kinds of
test:

- **Guard** (PT-Gxx / promoted PT-Rxx): true today, must stay true. A failure is
  a regression.
- **Tripwire** (PT-Rxx): the defect exists today. The test is marked
  `unittest.expectedFailure`, so the suite is green while the defect is open.
  When someone fixes it, unittest reports **unexpected success** and the
  tripwire must be promoted to a guard. A fix cannot land silently.

Run:

```powershell
cd research/opencode/playtesting
python -m unittest discover -s tests -v
```

Current status (baseline `efffda7`, re-measured 2026-12-10): **10 guards pass,
4 tripwires expected-fail, 14 tests.**

## Guards

| ID | Property | How it is checked | Cost |
|---|---|---|---|
| PT-G01 | The lab reads a committed snapshot | `snapshot.load()` resolves the pinned production baseline (`efffda7`, fetched read-only), all four blobs parse, hashes present | <1 s |
| PT-G02 | A refused action does not mutate state | 8 illegal calls (no supplies, no XP, at cap, above slots, repair disabled); before/after state must be identical | <1 s |
| PT-G03 | Random action sequences keep state valid | 25 trials × 100 actions of mixed legal/illegal calls; supplies, population, queue, turrets, health, era, entity finiteness | 3 s |
| PT-G04 | Turrets cost population and the cap is enforced | buy a turret, fill to cap, next train is refused with `population full` | <1 s |
| PT-G05 | Replays are deterministic | same seed twice → same winner, duration, trained count | 1 s |
| PT-G06 | Supplies never leave `[0, cap]` | fuzz, filtered to the two supply violation kinds | 2 s |
| PT-G07 | Mirror play climbs the era ladder | AI vs AI, median era at 300 s ≥ 2 | 8 s |
| PT-R03 (promoted) | A mono ranged strategy is competitive | best of hunter/sling/archer mono wins ≥ 3/6 vs the shipped AI (measured: hunter 6/6, sling 6/6 at re-baseline) | 6 s |
| PT-R04 (promoted) | An era advance does not restore > 50 % of the base | probe damages each base to 10 %, advances, asserts healed share ≤ 0.5 (measured: 0.0 — production ships `era_advance_heal_fraction: 0.0`) | <1 s |
| PT-R05 (promoted) | No archetype beats every other | every ordered archetype pair, 2 seeds each; asserts no clean sweep (measured: best is 6 of 14) | 10 s |

Promotion evidence, recorded when the tripwires flipped at the 2026-12-10
re-baseline: production's T-G08 (rifle damage 22), T-H09 (base guard
100 px/14/1.2 s, spearman 52/16) and D72 (era heal fraction 0, attrition)
closed the ranged-dominance, full-repair and turret-sweep defects measured at
the old baseline. The thresholds kept are the ones the tripwires demanded, not
the levels the numbers happened to reach.

## Tripwires

| ID | Property that should hold | Current measurement | Flips when |
|---|---|---|---|
| PT-R01 | No strategy destroys the AI base inside 90 s | champion 12/12, median 61.7 s (fresh seeds: 12/12) | the policy contest the opening (smart reserve, measured in `fixes.json`) |
| PT-R02 | The AI's first purchase is not a duel-losing unit | first purchase `prehistoric_hunter` (the dearest era-0 unit; the club that beats it costs 20) | the purchase scores units by value, not cost |
| PT-R06 | Units above era 2 are used in normal play | 8 of 12 units never bought by any composed archetype | the opening stops deciding the match |
| PT-R07 | An equal-fraction attrition endgame is not a lane | 12/12 seeds drop the player-side base; 10 of 28 archetype pairs produce no winner in either direction | the attrition tie-break stops preferring the enemy side on an exact tie |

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
