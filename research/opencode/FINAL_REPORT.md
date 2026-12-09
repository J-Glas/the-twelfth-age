# Final Report — OpenCode Independent Track

**Project:** Age Evolution
**Baseline:** `bea50b0` (`feat(polish): Combat feedback: damage numbers, hit flash, live
health bars`)
**Working copy:** `C:\Users\jensg\agentic-coding\age-evolution-opencode` (independent clone)
**Started:** 2026-12-09 12:22 local
**Finished:** 2026-12-09 13:57 local (final verification)
**Elapsed:** ~1 h 35 min of the 5 h window
**Owner:** OpenCode (independent track), parallel to Mistral Vibe

---

## 1. Constraints honoured

| Constraint | Status |
|---|---|
| Never modify the original `age-evolution` directory | PASS — read-only; the clone was used for every write |
| Never interfere with Mistral Vibe or its processes | PASS — no process was started, stopped or signalled |
| Never launch ComfyUI / local GPU inference / image generation | PASS — no GPU work |
| Never install another full development environment | PASS — Python 3.15.2 and the existing Godot 4.7.2 console were used |
| Never modify system-wide configuration | PASS |
| Never push, merge or publish remotely | PASS — local commits only |
| No paid API outside the OpenCode Go subscription | PASS — no API call was made by the work |
| Keep CPU/RAM moderate | PASS — CPU-only simulations; no GPU; one background process at a time |
| Store all deliverables under `research/opencode/` | PASS |
| Commit locally | PASS (see §11) |

The original working tree had uncommitted changes before this track started. They were
never touched. They are **not** reviewed; a finding may already be fixed there.

---

## 2. Deliverables

| File | What it contains |
|---|---|
| `GAME_DESIGN.md` | Core loop, 10-era design, counter web, roles, economy, base development, abilities, AI personalities, pacing, anti-dominance, anti-snowball, accessibility, scope split, data contract |
| `BALANCING_REPORT.md` | Baseline dominant rush, five measured iterations, personality matrix, mono gate, lead conversion, duel/role failures, recommendations, uncertainty, integration gap |
| `simulator/` | Standard-library Python engine: model, data loader, duels, full matches, six AI personalities, experiments, 27 tests, results in JSON/CSV |
| `ROSTER_SPECIFICATIONS.json` | 5-era prototype block (frozen, exact) + 10-era canonical block (32 units, 10 eras, structures, abilities, art direction, production briefs), generated and validated |
| `AI_DESIGN.md` | Six personalities, utility architecture, threat response, adaptation, siege behaviour, difficulty, Godot pseudocode, anti-cheat invariants, failure modes |
| `ASSET_AUDIT.md` | Independent pixel audit of 12 units / 60 cycles / 864 frames; detached club head, gate/document mismatches, team-badge and CVD verification, head/foot risk cues |
| `ENGINEERING_REVIEW.md` | 22 severity-ranked findings with effort and obsolescence risk; runtime-reproduced defects; release, evidence and security gaps |
| `ACCEPTANCE_TESTS.md` | 11 test areas, 44-check runtime suite, 12-check defect probe, 14-check reference gate, criteria, tolerances, integration order |
| `INTEGRATION_HANDOFF.md` / `INTEGRATION_TASKS.json` | 26 prioritised tasks (9 P0, 10 P1, 7 P2) with rationale, benefit, dependencies, effort, files, acceptance criteria, verification and obsolescence |
| `acceptance/` | `opencode_acceptance.gd`, `opencode_probe.gd`, `reference_checks.py`, `scenarios.json` |
| `evidence/` | Asset probe, static audit, runtime outputs, reference results, balance summary |
| `tools/` | PNG probe, static audit, roster builder, handoff builder, result analyzer |
| `BASELINE.json` | Exact commit, environment, clone provenance, notes |

---

## 3. Work package results

### WP1 — Game design

Delivered a 10-era canonical ladder (Stone, Classical, Medieval, Gunpowder, Industrial,
Modern, Information, Robotic, Exotic, Futuristic) with the five prototype eras frozen at
indices 0–4 and a migration plan for the other five. The depth layer is a six-type ×
five-armour counter web, a role taxonomy (vanguard/skirmisher/line/siege/support/garrison),
upkeep, catch-up, base development, three abilities, six AI personalities, sudden death and
an accessibility baseline. Mandatory prototype work is separated from recommended and
future work. No feature is declared implemented; the data contract is explicit.

### WP2 — Mathematical balancing engine

Standard-library Python. It loads the shipped `game/data/*.json`, models gap-based range,
projectile travel, splash, economy, XP, era gates, base/turret/population rules, and adds
candidate armour, upkeep, catch-up, repair, abilities, overtime, build queue and siege
population cost. It runs deterministic duels and full matches, supports named scenarios and
ablations, and exports JSON/CSV with a data SHA-256 and config fingerprint.

Key results:

- Baseline rush: **100 % decided wins, 97 s median**.
- Baseline builders: 0 %, 68 % draws.
- Baseline mono: **7 of 12 units win 100 %** when spammed.
- `depth_v1` (armour/upkeep/catch-up/abilities) still loses 100 % to the rush.
- `defense_v2` (base guard, no full heal, base HP ×0.7) removes the rush but makes every
  rush matchup a 600 s draw and makes siege 74 %.
- `defense_v6` (adds build time, siege pop cost, overtime) gets base-end to 91–100 %, draws
  to 1–12 %, but shield/spearman mono to 85–90 %.
- `defense_v7` (adds club→impact, spearman 52/16, 480 s regulation + 90 s overtime):
  personality spread 27–66 %, **mono 0 of 16**, lead conversion 63–83 %, 96–100 % base-end,
  median 9.1 min.

The candidate is not finished: the rusher is underpowered (27 %) and the economist is at
the top edge (66.3 %). The report gives the next tuning targets and the exact levers.

### WP3 — Era and roster design

`ROSTER_SPECIFICATIONS.json` has a frozen prototype block (exact 12 units, 5 eras) and a
canonical block (10 eras, 32 units). Each era has a strategic identity, unlock requirements,
economy, strengths, weaknesses, art direction, beard rank and team identity. Existing units
are reused and marked for rebalance where their prototype stats are anchored; new units
carry candidate stats inside a stated power band and a production brief compatible with the
existing `units/specs` format. Validation passes.

### WP4 — Enemy AI

Six personalities (Rush, Economy, Balanced, Technology, Counter-Adaptation, Siege), one
utility loop, a blackboard, the same purchase API as the player, no resource cheat,
difficulty via reaction/mistakes/adaptation. The simulator reproduces the personalities and
measures them; the design includes Godot pseudocode, anti-cheat invariants and failure
modes. A key measured finding: the shipped AI's reserve can deadlock, and a threat response
is the single most important AI fix.

### WP5 — Asset quality audit

Independent stdlib PNG decoder over 864 frames. Findings:

- `prehistoric_melee attack` frame 02 has a **599 px detached component** (3.94 % of the
  silhouette, bbox 191,177–219,207) — the club head — and passes because the implemented
  cohesion gate allows 10 % dominant / 20 % island frames. The art bible says ≤ 2 %.
- The art bible says **min** IoU ≥ 0.40; the gate checks **mean** IoU. `prehistoric_melee
  walk` min is 0.3638 (project) / 0.383 (independent).
- `outline_quality` checks only 0.8 % ink, not the 3–4 px contour or 55 % boundary band.
- Team identity is strong and redundant: blue disc fill 0.782, orange diamond 0.501, 23 px,
  100 % own-hue mass, CVD ΔE 96–141.
- `classical_spearman` head/foot colour distance 9.1 is still the lowest on the roster; the
  known "head reads as boot" risk is not fully retired.
- Facing remains `NOT VERIFIED`; no new verdict was invented.

### WP6 — Engineering review

22 findings, 7 reproduced by an independent Godot probe:

1. Pause allows training, era, turret and base upgrade.
2. Turret slot reuse overlaps (x = 184, 252, 252 after a loss).
3. Dead turrets leak into `entities`.
4. Splash XP overcounts (82.9 vs a correct upper bound of 63.4).
5. Visual jitter shares the AI RNG.
6. No Godot MIT notice/credits in the shipped build.
7. `REQ-F01`–`F06` are `TEST_VERIFIED` without a committed controller suite; the asset
   gates are weaker than the art bible.

Also: hard-coded balance multipliers, two roster sources of truth, ignored data-load
errors, no CI, incomplete release metadata, accessibility gaps, AI/pacing issues and the
controller's model-with-full-repo-access risk. Each has effort and obsolescence.

### WP7 — Acceptance suite

- `opencode_acceptance.gd`: **44 checks PASS**, one warning (keyboard covers 6 of 8 roster
  slots at era 3). Covers economy, recruitment, combat, death, era, turrets, victory/defeat,
  restart, AI, determinism, invariants, performance and HUD accessibility.
- `opencode_probe.gd`: **12 checks, 7 defects** — the independent release gate for the
  runtime defects above.
- `reference_checks.py`: **14 checks PASS** — data invariants, four duel scenarios and three
  match scenarios with fixed seeds and declared bands.
- `simulator/tests/test_sim.py`: **27 tests PASS**.

### WP8 — Integration handoff

26 tasks, each with rationale, benefit, dependencies, effort, files, acceptance criteria,
verification and obsolescence risk. P0 is nine small correctness/release/evidence tasks;
P1 is the measured balance/AI/accessibility package; P2 is the canonical roster, CI,
performance, asset-gate hardening and controller sandbox.

---

## 4. Test and simulation evidence

| Evidence | Result |
|---|---|
| Python unit tests | 23 PASS |
| Runtime acceptance | 44 PASS, 1 warning, exit 0 |
| Runtime defect probe | 12 checks, 7 defects, exit 1 (expected) |
| Reference gate | 14 PASS |
| Roster validation | PASS (10 eras, 32 units) |
| Asset probe | 12 units, 60 cycles, 864 frames |
| Static audit | 42 requirements, 31 referenced, 11 unreferenced |
| Duel matrix | 200 seeds/pair, baseline + depth_v1 + defense_v2/v3/v6/v7 |
| Personality matrix | 10 seeds/cell (60-seed confirmation for v7) |
| Mono test | 100 seeds/unit for the v7 confirmation; 20 for the earlier screens |
| Lead test | 30 seeds/side, baseline/depth/v2/v6/v7 |
| Game calibration | 5 fixed seeds, shipped AI mirror: 5/5 draws at 600 s, both bases full, both era 4 |

The 60-seed confirmation changed the v7 headline from the 10-seed first pass: the rusher is
27 % decided (not 14 %), the economist 66.3 % (not 67 %), and the mono test is 0 of 16 over
100 seeds (95 % upper bound 3.7 %). The report uses the confirmation file, not the first
pass.

---

## 5. What is genuinely better than the baseline

- A measured, reproducible balance process instead of a single "best affordable unit" AI.
- A candidate package that removes the dominant rush and the mono-composition dominance,
  with the trade-offs measured rather than assumed.
- A design that names the missing role (siege) and the missing early counter (a tier-2
  impact platform) instead of adding a multiplier and hoping.
- An independent acceptance suite that can be run by the main agent without trusting this
  report.
- An asset audit that finds a concrete detached-weapon defect and a gate/document mismatch
  the existing numerical gates miss.
- A prioritised handoff that a machine can consume.

---

## 6. Remaining risks

1. **The candidate is not final.** Rusher 27 %, economist 66.3 %, same-tier role failures
   (ram 100 %, field gun 100 %, scout 0 %, shield 100 %), 29 % rusher draws. Do not ship
   `defense_v7` as "balanced"; ship it as the next measured baseline.
2. **The simulator is not the game.** It uses `dt = 0.1`, a simplified projectile model and a
   candidate AI. The game uses `1/60` and the shipped AI. `INTEGRATION_HANDOFF` requires a
   game-side run (T-015) before any number is treated as a game result.
3. **No human playtest.** Fun, clarity and feel are unmeasured.
4. **No Windows export at the reviewed baseline.** `EX-1` blocks it at `bea50b0`; the main
   branch has since added a standalone release build and a self-test (`d144b0f`), so re-run
   the export suite on that build before quoting this risk as current.
5. **Release legal.** The Godot MIT notice is missing from the build. This is a release
   blocker, not legal advice; the owner should review the wording.
6. **Evidence integrity.** The F-requirement tests and the asset gate claims need the
   traceability fix (T-007); otherwise a green status is not reproducible.
7. **Main-branch drift.** The original advanced from `bea50b0` to `d144b0f` during this
   track. The export blocker is closed there; the P0 pause/turret/splash/RNG defects and the
   missing licence/credits remain in the diff. Re-run the probe and static audit on the
   latest merge; findings marked "high obsolescence" may move.

---

## 7. Integration instructions

1. Read `INTEGRATION_HANDOFF.md` (or consume `INTEGRATION_TASKS.json`).
2. Run `acceptance/opencode_acceptance.gd`; it should be green (44 checks).
3. Run `acceptance/opencode_probe.gd`; fix P0 T-001..T-005 until it is green.
4. Apply T-006/T-007/T-009 for the release/evidence blockers.
5. Run the simulator candidate `defense_v7` and the game-side T-015 before changing live
   balance.
6. Keep `step(delta)` as the simulation, the public purchase API as the rule surface, and
   the asset sync as the only art path.
7. Do not start the canonical 10-era migration while the five-era acceptance suite is in
   use.

---

## 8. Reproduction

```powershell
cd research/opencode/simulator
python -m unittest discover -s tests -v
python run_experiments.py --full --extended --duels 200 --personalities 10 --mono 20 --lead 30
python run_experiments.py --config defense_v7 --extended --candidate-balance `
  --duels 200 --personalities 60 --mono 20 --lead 30
python ../acceptance/reference_checks.py
python ../tools/analyze_results.py
```

The Godot runs need the project-local engine:

```powershell
..\age-evolution\tools\godot\Godot_v4.7.2-stable_win64_console.exe --headless `
  --path game --import
# then copy the two acceptance scripts into game/tests/ and run them, as in ACCEPTANCE_TESTS.md
```

---

## 9. Local commits

Three feature/verification commits plus the final docs commit that records this trail; no
push:

| Commit | Subject |
|---|---|
| `8d1b11a` | `feat(research): independent design, balance, AI, audit and acceptance foundation` |
| `4b26da2` | `docs(research): calibrate against the game and harden the simulator` |
| `4bce68c` | `docs(research): confirm the candidate package with 60/100 seeds` |

The original `../age-evolution` checkout was never modified, staged, committed or pushed.
Its HEAD moved from `bea50b0` to `d144b0f` because the main agent continued working; this
track stayed on the baseline it documented.

## 10. Honest limitations

- No graphical assets were generated, modified or approved.
- No GPU, ComfyUI or image model was used.
- No original file was modified; the asset and engineering findings are about the clone's
  committed baseline.
- No remote push, merge or publication.
- The token/time budget was not exhausted; the work stopped at a coherent, verified
  milestone rather than filling the remaining window with redundant output.
