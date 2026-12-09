# Persistent backlog — OpenCode independent track

Updated 2026-12-09. A task is `DONE` only when the named verification ran in this clone.

| ID | Work package | Task | Verification | Status |
|---|---|---|---|---|
| W0 | setup | Independent clone, baseline record, ground rules | `BASELINE.json`, `git status` | DONE |
| W1 | design | `GAME_DESIGN.md`: loop, eras, counters, economy, abilities, anti-snowball, accessibility, scope split | self-review against WP1 checklist | DONE |
| W2 | balancing | Standard-library simulator: model, duels, full matches, determinism, JSON/CSV export | 27 unit tests + full experiment run | DONE |
| W3 | roster | 10-era canonical roster, 5-era prototype mapping, machine-readable specs | `build_roster.py` validation PASS (32 units, 10 eras) | DONE |
| W4 | AI | Six personalities, utility architecture, Godot pseudocode, executable tests | personality matrix + mono + lead runs | DONE |
| W5 | assets | Independent pixel audit of committed frames and evidence | `png_probe.py` on 12 units / 60 cycles | DONE |
| W6 | engineering | Severity-ranked baseline review with effort | `static_audit.py` + `opencode_probe.gd` (7 defects) | DONE |
| W7 | acceptance | Independent acceptance suite + deterministic reference scenarios | `opencode_acceptance.gd` 44 PASS; `reference_checks.py` 14 PASS | DONE |
| W8 | handoff | Prioritised integration tasks with rationale/benefit/deps/effort/acceptance | `build_handoff.py` (26 tasks, JSON + MD) | DONE |
| W9 | polish | Improve simulation, validate additional strategies, refine tests | candidate `defense_v7` run + analysis | DONE |

## Results ledger

| Evidence | Result |
|---|---|
| `simulator/tests/test_sim.py` | 27 tests PASS |
| `acceptance/opencode_acceptance.gd` | 44 checks PASS, 1 warning (keyboard coverage) |
| `acceptance/opencode_probe.gd` | 12 checks, 7 defects reproduced (expected on baseline) |
| `acceptance/reference_checks.py` | 14 checks PASS |
| `tools/build_roster.py` | validation PASS, 12 prototype units, 10 canonical eras, 32 canonical units |
| `tools/png_probe.py` | 12 units / 60 cycles / 864 frames measured |
| `tools/static_audit.py` | report produced; 42 requirements, 31 referenced by tests, 11 unreferenced |
| `simulator/run_experiments.py --full` | baseline, depth_v1, defense_v2/v3, extended roster |
| `simulator/run_experiments.py --config defense_v7` | candidate package: mono 0/16 (100 seeds), lead 63–83 %, median 547 s, 5–36 % draws |

## Remaining work (honest)

- The rusher is underpowered in the candidate (27 % decided); the next tuning target is
  30–40 %.
- The economist is at the top edge (67 %); confirm with 100 seeds.
- Same-tier role failures remain: ram 100 %, field gun 100 %, scout 0 %, shield 100 %.
- No human playtest. No Windows export. No audio. No save.
- The canonical 10-era ladder is a design artefact, not implemented.
