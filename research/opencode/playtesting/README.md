# Age Evolution — automated playtesting laboratory

CPU-only, standard-library Python. It plays the committed game against scripted
player strategies, searches for the strongest one, probes exploitable mechanics,
fuzzes the resource and population state, tests candidate AI fixes, and turns
what it finds into regression tests.

No GPU, no network, no paid service, no window, and it never writes to `game/`.
The game data is read from a git object (`git show <commit>:game/data/...`), not
from the working tree.

## Quick start

```powershell
cd research/opencode/playtesting

# the whole laboratory: invariants, probes, depth, search, fixes (~100 s)
python run_lab.py --suite all --seeds 8

# one suite
python run_lab.py --suite invariants
python run_lab.py --suite probes
python run_lab.py --suite depth
python run_lab.py --suite search --scale full

# regression suite: 7 guards pass, 6 tripwires expected-fail
python -m unittest discover -s tests -v

# regenerate FINDINGS.md from results/*.json
python -m lab.report

# re-check the headline claims on seeds the search never used
python tools/verify_claims.py
```

Python 3.11+. No `pip install`. The only dependency is the sibling simulator in
`../simulator`, imported through `sys.path`.

## What it found (one line each)

| Finding | Measurement | Document |
|---|---|---|
| The AI loses to any coherent rush | 12/12 champion wins, median 59 s | F1 |
| The AI opens with its weakest unit | first purchase `prehistoric_hunter`, mono 0/4 | F2 |
| Every ranged unit is dominated | hunter/ranged/archer 0/4 each | F3 |
| One defensive strategy beats all others | `turret_spam` 7/7 archetypes | F4 |
| An era advance is a free full repair | up to 4240 HP, 886 per 100 supplies | F5 |
| The strategy space is flat | 72 % of 90 random genomes win | F6 |
| Symmetric play never ends | 8/8 mirror matches at 600 s, 0 % base damage | F7 |
| Most of the roster is dead content | 8 of 12 units never bought in composed play | F8 |
| Resource and population state is sound | 8/8 refusals clean, 0 fuzz violations | F9 |
| A two-line AI fix removes the exploit but leaves 600 s draws | 12/12 → 0/8, all undecided | F10 |
| There is no snowball: a 25 % income edge still cannot kill a base | 0/6 wins at every multiplier, all 600 s | F11 |

Prioritised, implementation-ready changes: `RECOMMENDATIONS.md`.
The test catalogue: `REGRESSIONS.md`. How it measures: `METHOD.md`.
Full generated report with tables: `FINDINGS.md`.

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
