# OpenCode Independent Research Track — Age Evolution

This directory is an **independent, read-only-by-contract research clone** of the Age
Evolution repository. It exists so that game design, balancing, AI research, asset
auditing and acceptance engineering can proceed in parallel with the main implementation
without touching the original checkout or interfering with Mistral Vibe.

## Ground rules honoured by this track

- The original `../age-evolution` working tree is never modified, staged, committed or
  pushed.
- This clone never pushes, merges or publishes. All commits are local.
- No ComfyUI, no GPU inference, no image generation, no paid API, no system-wide
  configuration change, no second development environment.
- Everything produced here lives under `research/opencode/`.
- The clone records the exact baseline commit it was taken from in
  `research/opencode/BASELINE.json`.

## Deliverables

| File | Purpose |
|---|---|
| `GAME_DESIGN.md` | Implementable game-design specification, prototype scope vs future |
| `DESIGN_DECISIONS.md` | The independent track's decisions, rejected alternatives and evidence |
| `BALANCING_REPORT.md` | What the simulator measured, with recommendations and uncertainty |
| `simulator/` | CPU-only, standard-library Python balancing engine + tests + results |
| `ROSTER_SPECIFICATIONS.json` | Machine-readable era, unit and structure candidates |
| `AI_DESIGN.md` | Opponent personalities, architecture, pseudocode, simulation evidence |
| `ASSET_AUDIT.md` | Independent pixel-level audit of committed visual evidence |
| `ENGINEERING_REVIEW.md` | Severity-ranked baseline review with effort estimates |
| `ACCEPTANCE_TESTS.md` | Independent acceptance suite, executable where possible |
| `INTEGRATION_HANDOFF.md` | Prioritised, machine-consumable tasks for the main agent |
| `INTEGRATION_TASKS.json` | The same tasks as data |
| `audio/` | Complete original audio pack: 190 synthesised WAVs, manifest, quality gate, Godot integration guide |
| `playtesting/` | CPU-only playtesting lab: strategy search, exploit probes, invariant fuzz, candidate fixes and regression tripwires |
| `acceptance/` | Independent GDScript acceptance suite, defect probe and reference scenarios |
| `evidence/` | Machine-readable evidence produced by the probes and suites |
| `tools/` | Standalone CPU-only analysis tools (PNG probe, static audit, roster/handoff builders) |
| `FINAL_REPORT.md` | What was done, what was measured, what remains |

## Reproducing the evidence

```powershell
# Simulator self-check and experiments (standard library only)
python research/opencode/simulator/run_experiments.py --quick
python research/opencode/simulator/run_experiments.py --full

# Unit tests
python -m unittest discover -s research/opencode/simulator/tests -v

# Independent asset probe (standard library PNG decoder)
python research/opencode/tools/png_probe.py --root . --out research/opencode/evidence/asset_probe.json

# Static engineering probes
python research/opencode/tools/static_audit.py --root . --out research/opencode/evidence/static_audit.json

# Audio pack: self-tests, rebuild, objective gate, report
python -m aeaudio.selftest            # from research/opencode/audio
python -m aeaudio.build --batch all
python -m aeaudio.verify
python -m aeaudio.report

# Playtesting lab: all suites, regression tests, report
cd research/opencode/playtesting
python run_lab.py --suite all --seeds 8
python -m unittest discover -s tests -v
python -m lab.report
```

A result is only quoted in a report when the command that produced it actually ran in
this clone. Anything that could not be executed is marked `NOT VERIFIED` with the exact
command a human should run.

## Current results

| Suite | Result |
|---|---|
| `simulator/tests/test_sim.py` | 27 tests PASS |
| `acceptance/opencode_acceptance.gd` | 44 checks PASS, 1 warning (keyboard coverage) |
| `acceptance/opencode_probe.gd` | 12 checks, 7 defects reproduced on the baseline |
| `acceptance/reference_checks.py` | 14 checks PASS |
| `tools/build_roster.py` | validation PASS (10 eras, 32 units, 12 prototype units) |
| `tools/png_probe.py` | 12 units / 60 cycles / 864 frames measured |
| `tools/static_audit.py` | report produced; 42 requirements, 31 referenced, 11 unreferenced |
| `audio/` quality gate | 190 sounds checked, 190 passed, 0 failed (20 gates) |
| `audio/` self-tests | 26 tests PASS |
| `audio/` reproducibility | 11 sampled files rebuilt byte-identically (SHA-256) |
| `playtesting/` lab | 90 genomes sampled, 72 % beat the shipped AI; champion 12/12 at 59 s |
| `playtesting/` invariants | 8/8 refusals leave state unchanged; 60-trial fuzz found 0 violations |
| `playtesting/` regressions | 13 tests: 7 guards pass, 6 tripwires expected-fail |

The headline balance result: the shipped baseline has a dominant rush (100 % decided wins,
97 s median); the candidate `defense_v7` removes the rush, removes mono dominance (0 of 16,
100 seeds, upper bound 3.7 %),
puts lead conversion at 63–83 %, and ends 96–100 % of matches by base destruction, at a
median of 9.1 minutes. The rusher is then underpowered (27 %) — the next tuning target.

## Status vocabulary

`PASS`, `FAIL`, `BLOCKED`, `NOT VERIFIED`, `NOT APPLICABLE`. A green build is not a
playtest; a simulated win rate is not a human playtest either. The reports keep those
categories separate.
