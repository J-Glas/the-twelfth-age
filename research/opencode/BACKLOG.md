# Persistent backlog — OpenCode independent track

Updated 2026-12-10 (marathon re-baseline). A task is `DONE` only when the named
verification ran in this clone. W0-W9 are the original track; the marathon
packages live in `MARATHON_BACKLOG.md`.

| ID | Work package | Task | Verification | Status |
|---|---|---|---|---|
| W0 | setup | Independent clone, baseline record, ground rules | `BASELINE.json`, `git status` | DONE |
| W1 | design | `GAME_DESIGN.md`: loop, eras, counters, economy, abilities, anti-snowball, accessibility, scope split | self-review against WP1 checklist | DONE |
| W2 | balancing | Standard-library simulator: model, duels, full matches, determinism, JSON/CSV export | 27 unit tests + full experiment run | DONE |
| W3 | roster | 10-era canonical roster, 5-era prototype mapping, machine-readable specs | `build_roster.py` validation PASS (32 units, 10 eras) | DONE |
| W4 | AI | Six personalities, utility architecture, Godot pseudocode, executable tests | personality matrix + mono + lead runs | DONE |
| W5 | assets | Independent pixel audit of committed frames and evidence | `png_probe.py` on 12 units / 60 cycles | DONE |
| W6 | engineering | Severity-ranked baseline review with effort | `static_audit.py` + `opencode_probe.gd` (7 defects) | DONE (defects repaired in production) |
| W7 | acceptance | Independent acceptance suite + deterministic reference scenarios | `opencode_acceptance.gd` 44 PASS; `reference_checks.py` 14 PASS | DONE (adopted by production) |
| W8 | handoff | Prioritised integration tasks with rationale/benefit/deps/effort/acceptance | `build_handoff.py` (26 tasks, JSON + MD) | DONE |
| W9 | polish | Improve simulation, validate additional strategies, refine tests | candidate `defense_v7` run + analysis | DONE (data half integrated by production: T-G08/T-H09/D72) |
| W10 | re-baseline | Pin the lab to production `efffda7`; model attrition, the shipped era-up heal and the draw band; re-measure every finding; promote flipped tripwires | full lab re-run + calibration vs the game's own mirror + `REBASELINE_efffda7.md` | DONE |

## Results ledger (current, baseline `efffda7`)

| Evidence | Result |
|---|---|
| `simulator/tests/test_sim.py` | 27 tests PASS |
| `playtesting` calibration | honest mirror = game's headless mirror: same winner 5/5 seeds, ~5 % duration band |
| `playtesting` search | 90 genomes, **100 % win** vs the shipped AI; champion 12/12, median 61.7 s |
| `playtesting` probes | era heal 0 HP (closed); AI opens `prehistoric_hunter`; turret-spam 6/6 vs AI; 8 of 12 units never bought |
| `playtesting` depth | mirror decided 8/8 by attrition ~411 s; no archetype sweeps the matrix; 10 of 28 pairs lane-decided |
| `playtesting` fixes | champion vs shipped 8/8; vs smart-reserve 0/8 at 560 s (decided by play) |
| `playtesting` regressions | 10 guards pass (PT-R03/R04/R05 promoted), 4 tripwires expected-fail (PT-R01/R02/R06/R07) |
| `playtesting` independent check | seeds 500-511: champion 12/12, median 61.6 s; era heal 0; first purchase hunter |

## Remaining work (honest)

- The shipped AI does not contest the opening: 100 % of sampled strategies beat
  it; the measured lever is the era reserve (every no-reserve variant holds the
  champion to 0/8). The policy-profile package (MARATHON_BACKLOG MB-03) is the
  fix lane.
- The attrition tie-break resolves exact ties against the player side (PT-R07);
  candidate fix: kill-count tiebreak, then a seeded coin flip.
- 8 of 12 units are dead content in composed play (PT-R06); no new content until
  the opening is contestable.
- A 25 % income edge cannot convert into a win (the population cap binds), so
  difficulty must act on opponent decisions, not on income multipliers.
- No human playtest. No save. The canonical 10-era ladder remains a design
  artefact.
