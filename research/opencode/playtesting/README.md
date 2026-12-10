# Age Evolution — automated playtesting laboratory

CPU-only, standard-library Python. It plays the committed game against scripted
player strategies, searches for the strongest one, probes exploitable mechanics,
fuzzes the resource and population state, tests candidate AI fixes, and turns
what it finds into regression tests.

No GPU, no network, no paid service, no window, and it never writes to `game/`.
The game data is read from a git object (`git show <commit>:game/data/...`), not
from the working tree: the lab pins to the production repository's baseline
(`snapshot.DEFAULT_BASELINE_COMMIT`, fetched read-only), so every number below
describes the game as it ships, not as this checkout's `game/` happens to be.

## Quick start

```powershell
cd research/opencode/playtesting

# the whole laboratory: invariants, probes, depth, search, fixes (~110 s)
python run_lab.py --suite all --seeds 8

# one suite
python run_lab.py --suite invariants
python run_lab.py --suite probes
python run_lab.py --suite depth
python run_lab.py --suite search --scale full

# regression suite: 10 guards pass, 4 tripwires expected-fail
python -m unittest discover -s tests -v

# regenerate FINDINGS.md from results/*.json
python -m lab.report

# re-check the headline claims on seeds the search never used
python tools/verify_claims.py

# calibrate the model against the game's own headless mirror run
python tools/calibrate_mirror.py
```

Python 3.11+. No `pip install`. The only dependency is the sibling simulator in
`../simulator`, imported through `sys.path`.

## What it found (re-baselined to production efffda7, 2026-12-10)

| Finding | Measurement | Document |
|---|---|---|
| The AI loses to any coherent rush — worse than before | champion 12/12, median 61.7 s; 100 % of 90 genomes win | F1 |
| The AI opens with its duel-losing unit (now by cost order) | first purchase `prehistoric_hunter`, the dearest era-0 row | F2 |
| Ranged mono is competitive now; the late roster is dead | hunter/sling mono 6/6; every era≥2 unit 0/4 at 72 s | F3 |
| No archetype sweeps the matrix, but 10 of 28 pairs are lane-decided | best archetype 6 of 14 cells | F4 |
| The era-advance repair exploit is **closed** | largest heal 0 HP (production ships heal fraction 0.0) | F5 |
| The strategy space is flat against the AI — flatter than before | 100 % of 90 random genomes win | F6 |
| Symmetric stalemate is **closed**; attrition ends matches | 0/8 time-limit, decided ~411 s | F7 |
| Most of the roster is still dead content | 8 of 12 units never bought in composed play | F8 |
| Resource and population state is sound | 8/8 refusals clean, 0 fuzz violations | F9 |
| The policy is the defect; a two-decision fix holds the champion to 0/8 | smart reserve 0/8, matches end by play at 560 s | F10 |
| There is still no snowball: a 25 % income edge cannot convert | 0/6 at every multiplier, decided by attrition | F11 |
| NEW: the attrition tie-break is a lane | 12/12 seeds drop the player-side base on an exact tie | F4/PT-R07 |

Prioritised, implementation-ready changes: `RECOMMENDATIONS.md`.
The test catalogue: `REGRESSIONS.md`. How it measures: `METHOD.md`.
Full generated report with tables: `FINDINGS.md`.
The re-baseline verdicts against production: `REBASELINE_efffda7.md`.
The old baseline's results are archived in `results_archive_be50b0/` and
`FINDINGS_be50b0.md`.

## Layout

```
lab/
  snapshot.py      pin to a committed game/data revision
  harness.py       match runner, telemetry, honest shipped-AI opponent
  strategies.py    17-number spending genome, archetypes, mono units
  probes.py        era heal, AI purchase order, turret spam, population,
                   supply cap, unit reachability, ablation, stalemate breaker
  invariants.py    refusal checks + randomised action fuzz
  metrics.py       Wilson, stalemate/duration profile, snowball, era curve,
                   unit usage, affordability
  search.py        random genome sampling + hill climbing + landscape
  interventions.py candidate AI fixes, each changing one decision
  report.py        FINDINGS.md from results/*.json
run_lab.py         CLI
tests/             regression guards and tripwires
results/           JSON evidence, one file per suite
```

## Determinism

Every match seeds `random.Random(seed * 2 + side + 7919)` inside the simulator;
the harness adds no randomness except the strategy genome's own seeded choices.
Same commit + same suite + same seeds reproduce the same numbers. `PT-G05`
asserts it.

## Scope boundary

This laboratory does **not** modify `game/`, does not change the simulator, and
does not claim that a simulated result is a playtest. It measures; the owner
decides.
