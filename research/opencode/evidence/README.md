# Evidence index

All files are produced by a command in `ACCEPTANCE_TESTS.md` or `BALANCING_REPORT.md`. None
are hand-typed. Timestamps are in the JSON `meta.generated_at` where present.

| File | Producer | What it proves |
|---|---|---|
| `asset_probe.json` | `tools/png_probe.py` | independent pixel metrics for 12 units / 60 cycles / 864 frames; CVD/contrast report |
| `static_audit.json` | `tools/static_audit.py` | risk-pattern scan, LOC/function counts, requirement references, release metadata, data consistency, pause guards |
| `opencode_acceptance_run.txt` | `acceptance/opencode_acceptance.gd` | 44 core acceptance checks PASS, 1 keyboard warning |
| `opencode_probe_run.txt` | `acceptance/opencode_probe.gd` | 12 checks, 7 runtime defects reproduced on the baseline |
| `opencode_calibration_run.txt` | `acceptance/opencode_calibration.gd` | 5 shipped-AI mirror seeds: 5/5 draws at 600 s, both bases full, both era 4 |
| `reference_checks.json` | `acceptance/reference_checks.py` | 14 data/duel/match reference checks PASS |
| `balance_summary.json` | `tools/analyze_results.py` | recomputed policy, mono and duel tables used in the report |
| `analyze_results_output.txt` | `tools/analyze_results.py` | the printed tables, including the 60-seed v7 confirmation |
| `project_match_sim_run.txt` | project `game/tests/match_sim.gd` | the project's own 46 checks still pass on the clone; the independent suites read the same build |
| `project_scene_smoke_run.txt` | project `game/tests/scene_smoke.gd` | the project's own 104 scene checks still pass on the clone |
| `project_balance_check_run.txt` | project `tests/balance_check.py` | 230 checks PASS on the clone |

The raw experiment files live in `simulator/results/`. The asset probe is the largest file
(~2.8 MB); it contains the per-frame metrics, not images.
