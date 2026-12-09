# Age Evolution Balance Simulator

CPU-only, standard-library Python. No NumPy, no network, no GPU. It models the shipped
rules and the candidate design layers so a balance decision can be measured before it is
implemented.

## Quick start

```powershell
cd research/opencode/simulator

python -m unittest discover -s tests -v
python run_experiments.py --quick
python run_experiments.py --full --extended --duels 200 --personalities 10 --mono 20 --lead 30
python run_experiments.py --config defense_v7 --extended --candidate-balance `
  --duels 200 --personalities 10 --mono 20 --lead 30
```

Results are written to `results/` as JSON and CSV; the report tables are recomputed by
`../tools/analyze_results.py`.

## What is modelled

| Layer | Shipped (`baseline`) | Candidate |
|---|---|---|
| Units, costs, health, damage, range, interval, speed, projectile, splash | exact `game/data` values | data overlays |
| Gap-based range, advance/stop/fire, projectile travel, splash 60 % | yes | yes |
| Economy: trickle, cap, kill bounty, damage/kill XP | yes | yes |
| Era gate: supplies + XP, base health, income, roster | yes | yes |
| Base retaliation, turret slots, turret targeting, population cap | yes | yes |
| AI: purchase/era/turret policy | shipped model (`LegacyPolicy`) and candidate utility policies | six personalities |
| Armour class / attack type multipliers | neutral (1.0) | `COUNTER_TABLE_V1` |
| Upkeep, catch-up XP/era discount, repair, abilities, overtime, build queue | off | `depth_v1`, `defense_v*`, `defense_v7` |

The simulator does **not** model rendering, input, animation timing or the exact
`1/60` step. It uses `dt = 0.1 s` for matches and `dt = 0.02 s` for duels. That is enough
for balance trends, not for frame-exact reproduction.

## Architecture

```
age_sim/
  model.py       dataclasses: Unit, Era, Structure, SimulationConfig, results, Wilson CI
  profiles.py    candidate attack/armour profiles and the extended siege/support rows
  data.py        load game/data, find the repo, overlay profiles, candidate balance
  configs.py     named scenarios and ability definitions
  combat.py      deterministic duels
  match.py       full match: economy, AI, fighters, projectiles, base, overtime, queue
  ai.py          six personalities, mono, passive, shipped-policy model
  experiments.py duel/personality/mono/lead experiments + JSON/CSV writers
run_experiments.py   CLI
run_sweep.py         named parameter sweeps
tests/test_sim.py    27 unit/invariant tests
```

## Scenarios

| Name | What it adds | Why |
|---|---|---|
| `baseline` | shipped rules, neutral table, no extended layers | honest baseline |
| `depth_v1` | armour, upkeep, catch-up, abilities, repair, last stand | tests the depth layer alone |
| `defense_only` | base guard + lower base health + no full heal | isolates the defensive lever |
| `defense_ai` | the above + threat response / smart spending | isolates the AI improvement |
| `defense_v2` | depth + defence + smart AI | the first package; measured 100 % draws for the rusher |
| `defense_v3` | lower base health again | sensitivity |
| `defense_v4/v5` | adds overtime and a softer base guard | pacing experiments |
| `defense_v6` | adds build time and siege population cost | the first package with base-end wins |
| `defense_v7` | v6 + 480 s regulation + candidate data | the current best candidate |

Use `--extended` to add the candidate siege/support rows; `--candidate-balance` to apply
the club→impact and spearman 52/16 data changes.

## Determinism

- Every match owns a `random.Random(seed*2 + side + 7919)`; visual jitter does not exist in
  the simulator.
- `simulate_duel` seeds the initial attack phase and a small starting-gap jitter only.
- A result file records the data fingerprint (SHA-256 of the unit/era/balance rows), the
  config fingerprint, the Python version and the platform.
- The same seed, data and config reproduce the same numbers on the same Python version.
  Floating-point differences across Python versions are possible; the reports use bands,
  not exact decimals.

## Statistical honesty

- `wilson_interval` is a 95 % Wilson score interval. A win rate is reported with it.
- The personality matrix excludes the mirror cell from the per-policy strength totals; a
  mirror is a design self-check, not evidence of strength.
- A 0/20 mono result has a 95 % upper bound of 16 %; it is evidence of "not dominant", not
  proof of "balanced".
- The duel matrix is across all tiers; the mean win rate measures the tier gap, not a
  balance score. Use the same-tier table in `BALANCING_REPORT.md`.

## Integration requirement

The simulator is **not** the game. Before quoting a simulated result as a game result,
verify the field exists in `game/data` and the code path is implemented. The gap is listed
in `BALANCING_REPORT.md` §11 and `INTEGRATION_HANDOFF.md`. In particular:

- `attack_type`, `armor_class`, `population_cost`, `build_time`, `upkeep`, catch-up,
  abilities, overtime and the recruit queue are **candidate** fields, not shipped.
- The base guard in the candidate is 100 px / 14 dmg / 1.2 s; the shipped value is 24 / 12
  / 1.6.
- The candidate `advance_era` does not fully heal; the shipped one does.
- The candidate adds a siege row; the shipped roster has none.

## Adding a scenario

1. Add the flag/data overlay in `configs.py`.
2. Add a named row in `ALL_SCENARIOS`.
3. Run `run_experiments.py --config <name> ...`.
4. Add a test for the flag in `tests/test_sim.py`.
5. Update `BALANCING_REPORT.md` only from a result file, never from a hand-typed number.
