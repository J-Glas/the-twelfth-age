# Validating the external deliverables — T-G09

Task T-G09 (milestone G), requirement REQ-G09. Verification suites: `smoke`, `sim`, `balance`,
`assets`. This record applies the adoption checklist of `docs/DECISIONS.md` D60 to everything
the OpenCode research track delivered, states a verdict per artefact, and records the runs that
back each verdict. The decision itself is D69.

## What was validated, and against what

Source: `C:/Users/jensg/agentic-coding/age-evolution-opencode` at commit `7544bea`, working
tree clean. That is the same commit milestone H imported its two suites from, so nothing new
has arrived since; the work here is the validation of what is present, not a fresh import.

Checklist (D60), applied per artefact:

1. it compiles,
2. every suite passes,
3. it does not overwrite verified work,
4. no asset reached `game/` by hand.

"Every suite passes" is judged on this repository's suites in this repository's tree, because
that is the only reading that says anything about *this* build.

## Verdicts

| Artefact | Verdict | Reason |
|---|---|---|
| `acceptance/opencode_acceptance.gd` | **adopted** (commit `8385dc5`), re-verified | Runs as the `acceptance` suite: 44 checks, 0 failures. Independent second reading of the same build |
| `acceptance/opencode_probe.gd` | **adopted** (commit `8385dc5`), re-verified | Runs as `probe` and `probe_pause`/`probe_turret`/`probe_xp`: 12 checks, 0 failures. It reproduced 7 defects when it arrived; T-H02–T-H05 repaired them in the game, not in the probe |
| `acceptance/opencode_calibration.gd` | **not adopted** | It has no oracle: it prints rows and never fails, so it is a measurement, not a gate. Its recorded baseline does not reproduce (below), and it leaks 42 ObjectDB instances at exit. The property it measures is already judged with thresholds by `duel` and `balance` |
| `acceptance/reference_checks.py` + `scenarios.json` + `simulator/` | **validated, not adopted** | Runs green against this tree (27 unit tests, 14 reference checks). Its bands are the *model's* truth, not the game's: D63 judges dominance from the matrix the game itself produces. Committing a second rules implementation as a gate would give the project two sources of balance truth |
| `tools/png_probe.py` + `ASSET_AUDIT.md` | **findings accepted as evidence, tool not adopted** | The measurements are real and specific (detached component on `prehistoric_melee attack` 02 at 3.94 % against a 2 % target; `phase03_qa.py` checks mean IoU where the art bible says min). Acting on them is REQ-H04's own task. A second pixel-metric implementation beside `tests/validate_assets.py` would double the source of truth |
| `tools/static_audit.py` | **not adopted** | A risk-pattern scan whose findings are already consumed by milestone H tasks; its output would be a third opinion beside `smoke` and the asset gates |
| `ROSTER_SPECIFICATIONS.json`, `AI_DESIGN.md`, `GAME_DESIGN.md`, the canonical ten-era plan | **deferred to the design target** | D64 already records the canonical roster and the six personalities as a design target, not prototype scope |
| `ENGINEERING_REVIEW.md`, `BALANCING_REPORT.md`, `ACCEPTANCE_TESTS.md`, `INTEGRATION_HANDOFF.md`, `INTEGRATION_TASKS.json`, `BASELINE.json`, `FINAL_REPORT.md`, `evidence/` | **read, not committed** | They describe commit `bea50b0`; several of their findings are already repaired here. They are cited where they inform a decision, and are not evidence about the current build |

Nothing was copied out of that checkout into `game/` in this task, and no asset was touched.

## Runs

All from this repository root, this tree.

| Command | Result |
|---|---|
| `tests/run_suites.ps1 -Suite smoke` | **PASS**, 209 checks, exit 0 |
| `tests/run_suites.ps1 -Suite sim` | **PASS**, 72 checks, exit 0 |
| `tests/run_suites.ps1 -Suite balance` | **PASS**, 282 checks, exit 0 |
| `tests/run_suites.ps1 -Suite assets` | **PASS**, 435 checks, exit 0 |
| `tests/run_suites.ps1 -Suite acceptance` | **PASS**, 44 checks, exit 0 |
| `tests/run_suites.ps1 -Suite probe` | **PASS**, 12 checks, exit 0 |

### The Python model, run against this tree's data

`research/opencode/{acceptance,simulator}` was copied to a scratch directory inside this
repository (so the model loads *this* `game/data/`), run, and deleted afterwards; the tree is
unchanged.

```
python -m unittest discover -s research/opencode/simulator/tests -v
Ran 27 tests in 1.027s
OK

python research/opencode/acceptance/reference_checks.py --quick
ok DATA-01..07 (12 units, 5 eras, unique ids, eras 0-4, cap 1800 vs dearest 1100, 12 reachable, every era has a turret)
ok D1 5/5 wins, 9.01 s   ok D2 5/5 wins, 7.02 s   ok D3 5/5 draws, 12.52 s   ok D4 5/5 wins, 8.12 s
ok M1 2/2 wins, 46.1 s, both base ends   ok M2 2 losses, 600.0 s   ok M3 2/2 wins, 102.2 s, both base ends
{"status": "PASS", "checks": 14, "failed": []}
```

That the model's own tests pass on data it did not train on is worth stating plainly: it reads
`units.json` with `industrial_rifle` at damage 22 (T-G08's change, after the model's baseline),
and its invariants still hold.

### The calibration probe, run against this tree

```
Godot_v4.7.2-stable_win64_console.exe --headless --path game --script res://tests/opencode_calibration.gd
seed 1 draw      enemy base 4530 / player 4600
seed 2 draw      4600 / 4600
seed 3 victory   4354 / 4600
seed 4 draw      4600 / 4600
seed 5 defeat    3449 / 4600
all five: 600.02 s, both sides era 4
```

The research recorded "5/5 draws at 600 s, both bases full" on `bea50b0`. It does not
reproduce, which is expected: the data and the battle script both changed since (T-G08's
rifle damage, T-H02–T-H05's pause, turret, splash and RNG repairs). That is a dated measurement,
not a defect — and it is the reason a pass/fail-free harness is not a good gate.

One finding worth naming rather than filing away: AI against AI still reaches the time limit in
three of five seeds, so the mirror match is decided by base health rather than by play. That is
a pacing observation for a later balance task, not something T-G09 repairs.

## What this task could not verify

- Whether the model's absolute numbers are right. They agree with the game on direction and
  bands, but a duel model is not the game; only the game's own `duel` matrix is evidence for
  the game.
- Anything the research describes about commits after `bea50b0`. Its documents are dated and
  were treated as such.
- Human visual acceptance. No artefact here changes it; the provisional cycles stay
  provisional (D51).
