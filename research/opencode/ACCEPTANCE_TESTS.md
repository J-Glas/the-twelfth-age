# Independent Acceptance Tests — Age Evolution

This is the test specification and the executable suite for the playable prototype. It is
independent of `game/tests/match_sim.gd` and `game/tests/scene_smoke.gd`: a green run there
and a green run here are two readings of the same build.

Evidence from the baseline (`bea50b0`):

| Suite | Result | Evidence |
|---|---|---|
| `acceptance/opencode_acceptance.gd` | **44 checks PASS, 1 warning** | `evidence/opencode_acceptance_run.txt` |
| `acceptance/opencode_probe.gd` | **12 checks, 7 defects reproduced** | `evidence/opencode_probe_run.txt` |
| `acceptance/reference_checks.py` | **14 checks PASS** | `evidence/reference_checks.json` |
| `simulator/tests/test_sim.py` | **27 tests PASS** | run output |
| `tools/static_audit.py` | report produced | `evidence/static_audit.json` |
| `tools/png_probe.py` | 12 units / 60 cycles measured | `evidence/asset_probe.json` |
| `acceptance/opencode_calibration.gd` | 5 shipped-AI mirror seeds: 5/5 draws at 600 s, both bases full, both era 4 | `evidence/opencode_calibration_run.txt` |
| project `match_sim.gd` | 46 checks PASS on the clone (same engine, same data) | `evidence/project_match_sim_run.txt` |
| project `scene_smoke.gd` | 104 checks PASS on the clone | `evidence/project_scene_smoke_run.txt` |
| project `balance_check.py` | 230 checks PASS on the clone | `evidence/project_balance_check_run.txt` |

The acceptance suite passing means the **core loop works**. The probe failing means the
baseline has **seven specific defects** (pause purchases, turret slot overlap, dead turret
leak, splash XP, and the time-limit draw). Both statements are true at once; they are
different questions.

---

## 1. How to run

From the clone root (`age-evolution-opencode`):

```powershell
# 1. import once, so the class cache exists for a headless --script run
..\age-evolution\tools\godot\Godot_v4.7.2-stable_win64_console.exe --headless --path game --import

# 2. core acceptance
Copy-Item research/opencode/acceptance/opencode_acceptance.gd game/tests/opencode_acceptance.gd -Force
..\age-evolution\tools\godot\Godot_v4.7.2-stable_win64_console.exe --headless --path game `
  --script res://tests/opencode_acceptance.gd
Remove-Item game/tests/opencode_acceptance.gd -Force

# 3. defect probe (expected to fail until the seven defects are fixed)
Copy-Item research/opencode/acceptance/opencode_probe.gd game/tests/opencode_probe.gd -Force
..\age-evolution\tools\godot\Godot_v4.7.2-stable_win64_console.exe --headless --path game `
  --script res://tests/opencode_probe.gd
Remove-Item game/tests/opencode_probe.gd -Force

# 4. balance reference gate
python research/opencode/acceptance/reference_checks.py

# 5. simulator unit tests
python -m unittest discover -s research/opencode/simulator/tests -v

# 6. asset and static audits
python research/opencode/tools/png_probe.py --root . --out research/opencode/evidence/asset_probe.json
python research/opencode/tools/static_audit.py --root . --out research/opencode/evidence/static_audit.json
```

A run that reports `checks: 0` is a failure, not a pass. Both GDScript suites include a
minimum-check floor for that reason.

---

## 2. Acceptance criteria by area

### A. Complete playable match

| ID | Criterion | Oracle | Tolerance | Baseline |
|---|---|---|---|---|
| ACC-A01 | An AI vs a passive player reaches an end state | `battle.ended == true`, result `defeat` | within 620 s | PASS |
| ACC-A02 | An AI vs AI match reaches an end state and reports a result | `ended`, result in `victory/defeat/draw` | within 620 s | PASS |
| ACC-A03 | The time limit ends a match with equal bases | `result == draw` | exact | PASS |
| ACC-A04 | The match does not end before the first unit can act | `match_time > 0` at first end | — | PASS |

A "complete match" means the player/AI can train, fight, damage a base and reach a result
without a script error. It does not mean the result is balanced; that is §J.

### B. Resource integrity

| ID | Criterion | Oracle | Baseline |
|---|---|---|---|
| ACC-B01 | Supplies trickle up with time | `after > before` over 4 s | PASS |
| ACC-B02 | Supplies respect the cap | `supplies <= cap + 0.001` | PASS |
| ACC-B03 | An unaffordable unit is refused and changes nothing | `train_unit == false`, supplies unchanged | PASS |
| ACC-B04 | An affordable unit is accepted and debits exactly its cost | `abs(delta - cost) < 0.001` | PASS |
| ACC-B05 | Supplies never go negative in a 120 s AI match | `supplies >= -0.001` every step | PASS |
| ACC-B06 | The population cap is enforced for both sides | `population <= cap` every step | PASS |

**Not yet covered:** a randomized economy fuzzer over 10,000 ticks; a test that a refused
purchase emits exactly one `refused` signal (the signal exists, but the probe does not count
it). Add these when the economy changes.

### C. Combat correctness

| ID | Criterion | Oracle | Baseline |
|---|---|---|---|
| ACC-C01 | Two melee units in range damage each other | both health decrease | PASS |
| ACC-C02 | A ranged unit damages a distant target without closing to contact | target health decreases; gap > 60 | PASS |
| ACC-C03 | A unit dies at zero health and is removed after its death animation | `alive == false`, then not in `entities` | PASS |
| ACC-C04 | A projectile whose target dies is discarded, not retargeted | no second target takes the hit | NOT TESTED |
| ACC-C05 | Splash damages enemies within the radius and not allies | ally health unchanged | NOT TESTED |
| ACC-C06 | Splash XP counts actual damage, not the full splash amount | XP <= dealt × 0.5 + bounties | **DEFECT (XP-01)** |
| ACC-C07 | Damage is never applied after the match ends | health unchanged after `ended` | NOT TESTED |

C04, C05 and C07 are gaps in the executable suite, not gaps in the specification. They are
cheap to add and should be in the next iteration.

### D. Unit recruitment

| ID | Criterion | Oracle | Baseline |
|---|---|---|---|
| ACC-D01 | Training adds exactly one unit at the owner's spawn and debits cost | count +1, supplies -cost | PASS |
| ACC-D02 | Training is refused at the population cap | `train_unit == false` | PASS |
| ACC-D03 | An era-locked unit is refused | `train_unit == false` | PASS |
| ACC-D04 | Every roster unit appears as a HUD button with its cost | button count >= roster count; cost text present | PASS |
| ACC-D05 | A turret can be bought, stands in front of the base, and damages an enemy | `turret.x > base.x`, target health decreases | PASS |
| ACC-D06 | A destroyed turret frees its slot without overlapping a living turret | unique x positions; dead turret removed | **DEFECT (TURRET-04/05)** |

### E. Era progression

| ID | Criterion | Oracle | Baseline |
|---|---|---|---|
| ACC-E01 | Era advance is refused without experience | `advance_era == false` | PASS |
| ACC-E02 | Era advance succeeds with supplies and experience | `advance_era == true` | PASS |
| ACC-E03 | The era index advances by one | `era_index == previous + 1` | PASS |
| ACC-E04 | The new era's unit is unlocked and was not available before | roster contains it; previous roster did not | PASS |
| ACC-E05 | The base health pool rises with the era | `max_health` increases | PASS |
| ACC-E06 | Era advance does not retroactively buff existing units | existing unit stats unchanged | NOT TESTED |
| ACC-E07 | The cost is debited exactly and a failed advance debits nothing | supplies delta | NOT TESTED |
| ACC-E08 | The era-up full-heal behaviour is a decided, tested rule | current: full heal; candidate: gain-only | NOT TESTED (design decision) |

E06–E08 are the next tests before changing the era formula. The design candidate in
`BALANCING_REPORT.md` depends on them.

### F. Enemy AI

| ID | Criterion | Oracle | Baseline |
|---|---|---|---|
| ACC-F01 | The AI acts without player input and damages the player base | AI versus passive reaches `defeat` | PASS |
| ACC-F02 | The AI uses the same cost rule | at `cost - 0.01`, purchase refused; at `cost`, accepted | PASS |
| ACC-F03 | The AI uses the same era gate | no XP → no advance; XP + supplies → advance | PASS |
| ACC-F04 | The AI respects the population cap | population <= cap every step | PASS |
| ACC-F05 | The same seed produces the same snapshot | JSON snapshots equal | PASS |
| ACC-F06 | The AI has no hidden vision | blackboard state is a subset of the HUD snapshot | NOT TESTED |
| ACC-F07 | Difficulty does not change income or costs | same cost table for Cadet/Commander | NOT TESTED (no difficulty yet) |
| ACC-F08 | Every AI mutation goes through a public purchase/era/turret call | instrumented battle; no direct writes | NOT TESTED |

F06–F08 become important when the personality architecture lands (`AI_DESIGN.md`). The
current AI already satisfies the spirit of F02–F04 by construction; the test is the guard
against a future "smart" shortcut.

### G. Victory, defeat and draw

| ID | Criterion | Oracle | Baseline |
|---|---|---|---|
| ACC-G01 | Destroying the enemy base reports victory | `ended`, `result == victory` | PASS |
| ACC-G02 | Losing the player base reports defeat | `result == defeat` | PASS |
| ACC-G03 | A time limit with equal base fractions reports draw | `result == draw` | PASS |
| ACC-G04 | A time limit with unequal fractions reports the healthier side | `result` matches the fraction comparison | NOT TESTED |
| ACC-G05 | Simultaneous base destruction has a defined result | no crash; kill tiebreak or draw | NOT TESTED |
| ACC-G06 | No draw is possible in a ranked/overtime mode | result in victory/defeat | NOT APPLICABLE (not implemented) |

### H. Restart behaviour

| ID | Criterion | Oracle | Baseline |
|---|---|---|---|
| ACC-H01 | Restart resets the clock | `match_time < 0.001` | PASS |
| ACC-H02 | Restart clears all units and projectiles | `units == 0`, projectiles empty | PASS |
| ACC-H03 | Restart restores both bases to full health | `health == max_health` | PASS |
| ACC-H04 | Restart clears the result and the end panel | `ended == false`, `result == ""` | PASS |
| ACC-H05 | Restart is safe after a victory and after a defeat | no orphan nodes or duplicate battlefields | NOT TESTED |
| ACC-H06 | A player restart uses a fresh seed; a test restart keeps its seed | different AI hesitation | NOT TESTED (currently reuses seed) |

### I. Accessibility

| ID | Criterion | Oracle | Baseline |
|---|---|---|---|
| ACC-I01 | The HUD names the player and enemy in words | labels contain "YOU" / "ENEMY" | PASS |
| ACC-I02 | The HUD explains the team cue in text | label contains "Legend" | PASS |
| ACC-I03 | Every status has a text label, not only a colour | supplies/era/XP/pop/base/health labels | PASS |
| ACC-I04 | The HUD exposes the main actions as buttons | >= 6 buttons | PASS |
| ACC-I05 | Every roster slot has a keyboard shortcut | roster size <= 6, or a paging key | **WARN** (8 slots, keys 1–6) |
| ACC-I06 | Team identity survives colour-vision deficiency | independent CVD ΔE + shape badge | PASS (asset audit) |
| ACC-I07 | Text contrast meets 3:1 large / 4.5:1 body against the real background | measured WCAG ratio | PARTIAL (asset audit) |
| ACC-I08 | Pause stops simulation *and* purchases | probe PAUSE-01..04 | **DEFECT** |
| ACC-I09 | A pause menu offers resume/restart/settings | menu exists | NOT IMPLEMENTED |
| ACC-I10 | UI scale 100/125/150 % and reduced-motion exist | settings | NOT IMPLEMENTED |
| ACC-I11 | Esc does not discard a match without confirmation | confirm dialog | NOT IMPLEMENTED |

The independent asset audit is the evidence for I06/I07; the runtime suite covers I01–I05.

### J. Gameplay balance

Balance is a **model** gate, not a runtime assertion. The criteria are in
`BALANCING_REPORT.md`; the executable gate is `acceptance/reference_checks.py` plus the
simulator experiments.

| ID | Criterion | Target | Baseline | Candidate D |
|---|---|---|---:|---:|
| ACC-J01 | No mono unit beats Balanced above 60 % | <= 60 % | 100 % (7/12) | 0 % (0/16, 100 seeds, upper 3.7 %) |
| ACC-J02 | No policy beats the field above 65 % (decided) | <= 65 % | Rush 100 % | Economist 66.3 % |
| ACC-J03 | Every policy is within 35–65 % (decided) | 35–65 % | Rush 100 %, others 0–70 % | 27–66 % |
| ACC-J04 | Draw rate below 10 % | < 10 % | 68 % mirror | 5–36 % |
| ACC-J05 | Base-end rate above 80 % | > 80 % | 20 % builder | 96–100 % |
| ACC-J06 | 1-era lead conversion 60–80 % | 60–80 % | 100 % | 73 % avg |
| ACC-J07 | Median match 5–9 min | 300–540 s | 97 s rush / 500 s mirror | 547 s |
| ACC-J08 | No unit wins > 60 % of same-tier duels | <= 60 % | many | club 100, shield 100, ram 100, field gun 100, heavy 100 |

Candidate D passes J01/J05/J06 but fails J02 (economist 66.3 %), J03 (rusher 27 %), J04
(rusher 36 % draws) and J07 (547 s, just above 9 min), and J08 (role failures). It is the
best measured package, not a finished one.

The deterministic reference scenarios in `acceptance/scenarios.json` encode the **baseline**
behaviour, including the rush as a regression reference. They are not a balance target. If
the game fixes the rush, M3 should be updated to expect a loss or a close match.

### K. Performance

| ID | Criterion | Oracle | Baseline |
|---|---|---|---|
| ACC-K01 | 60 simulated seconds with 24 units in under 5 s wall time | measured | PASS (see evidence) |
| ACC-K02 | The entity list stays below 200 in a 120 s AI match | `entities.size()` | PASS |
| ACC-K03 | Frame time with 24 units stays under 16.6 ms | `_process` benchmark | NOT TESTED |
| ACC-K04 | No unbounded growth over 10 minutes | entity/label/projectile counts | PARTIAL (dead turret leak) |

K03 needs a real render loop; the headless suite cannot measure GPU/frame time. K04 is
covered by the invalidity: dead turrets leak (E-03), so the current answer is "the entity
list grows linearly with turret deaths". A benchmark that buys and loses 30 turrets would
make it explicit.

### L. Defect probes (must be fixed before release)

| ID | Criterion | Probe | Baseline |
|---|---|---|---|
| ACC-L01 | Pause blocks training, era, turret and upgrade | PAUSE-01..04 | **FAIL ×4** |
| ACC-L02 | A replacement turret never overlaps a living turret | TURRET-04 | **FAIL** |
| ACC-L03 | A dead turret leaves the entity list | TURRET-05 | **FAIL** |
| ACC-L04 | Splash XP counts actual damage | XP-01 | **FAIL** |
| ACC-L05 | Equal bases at the time limit are a draw (or a defined overtime) | TIME-01/02 | PASS |

These are intentionally in a separate suite so the core acceptance suite can stay green
while a known defect is being fixed. A release gate must run both.

---

## 3. Deterministic reference scenarios

`acceptance/scenarios.json`:

| ID | Scenario | Assertion | Why |
|---|---|---|---|
| D1 | Club vs Hunter, gap 320, baseline | club win rate >= 90 %, 4–18 s | melee closes on an unarmoured thrower |
| D2 | Futuristic Heavy vs Club, gap 320 | heavy win rate >= 90 %, 3–15 s | tier gap must be decisive |
| D3 | Knight vs Knight, gap 320 | win difference <= 8 of 20, 5–25 s | a mirror must not have a systematic side |
| D4 | Club vs Sling, gap 320 | club win rate >= 85 %, 3–18 s | range is not free at close distance |
| M1 | Rusher vs Passive, 5 seeds | >= 80 % player wins, 20–220 s, base end | the AI must beat a do-nothing player |
| M2 | Balanced vs Balanced, 5 seeds | ends 500–620 s, any result | a full mirror terminates |
| M3 | Rusher vs Balanced, 5 seeds | >= 80 % player wins, 60–220 s, base end | **baseline regression reference, not a target** |

The seeds are fixed in the script (`1000 + i` for duels, `0..n` for matches). The simulator
uses a per-side seeded RNG, so a run is reproducible on the same Python version and data.

**Important:** these expectations are produced by the reference model. They are not
independent ground truth for the game. The game-side acceptance suite is the independent
reading of the build; the reference gate guards the model against regressions.

---

## 4. What the suite does not cover

- **Human playtest / fun.** No metric in this suite measures whether the game is enjoyable.
- **Visual quality.** `ASSET_AUDIT.md` measures pixels; it does not judge art.
- **Sound.** No audio is shipped.
- **Save/load.** Out of prototype scope.
- **Network.** None exists; the suite asserts no `HTTPRequest` in the static audit.
- **Windows export.** `EX-1` blocks it; no cold-start test exists.
- **Long-run memory.** A 10-minute match is not a soak test; the dead-turret leak is the
  known unbounded growth.
- **AI fairness under difficulty.** No difficulty levels exist yet.

---

## 5. Integration instructions for the main agent

1. Run the core suite first. It should be green on the current build (44 checks, one
   keyboard warning). If it is red, the change broke the loop; fix that before balance.
2. Run the defect probe. It is red on the baseline. Fix PAUSE-01..04, TURRET-04/05 and
   XP-01, then the probe should be green. Add the probe to `tests/run_suites.ps1` as a
   `probe` suite.
3. Run the Python reference gate. If you change `units.json`, `balance.json` or the AI,
   update the scenario expectations deliberately and record why.
4. Keep the asset audit and the static audit as **advisory** reports; they are not gates
   until the project decides on the thresholds (min IoU, detached area, contour band,
   component count).
5. When the candidate fields land (attack type, armour, build time, abilities), extend
   `opencode_acceptance.gd` with one check per field and re-run the simulator. Do not
   declare a balance change without a simulator run and a game-side acceptance run.

Suggested CI order:

```
balance_check.py -> asset_integrity.py -> opencode_acceptance.gd
-> opencode_probe.gd -> match_sim.gd -> scene_smoke.gd
-> reference_checks.py -> static_audit.py (advisory) -> png_probe.py (advisory)
```

The first five are gates; the last two are reports. A red gate blocks; a warning does not.

---

## 6. Evidence index

| File | What it proves |
|---|---|
| `evidence/opencode_acceptance_run.txt` | 44 core checks, one warning, exit 0 |
| `evidence/opencode_probe_run.txt` | 12 checks, 7 defects, exit 1 |
| `evidence/reference_checks.json` | 14 reference checks, PASS |
| `evidence/static_audit.json` | risk patterns, requirement references, release metadata, data consistency |
| `evidence/asset_probe.json` | 12 units / 60 cycles of independent pixel measurements |
| `evidence/opencode_calibration_run.txt` | shipped AI mirror: 5/5 draws, full bases, era 4; directional calibration of the simulator |
| `simulator/results/*.json|.csv` | duel, personality, mono and lead experiments |
| `evidence/balance_summary.json` | recomputed tables used in `BALANCING_REPORT.md` |
