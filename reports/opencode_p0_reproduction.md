# The OpenCode defect probe, reproduced against this tree

Task T-H01 / REQ-H02. This report records what the independent OpenCode research track
asserts about this build, measured here, with the raw run text. It does not repair anything:
the repairs are T-H02 (pause), T-H03 (turret) and T-H04 (splash XP), each of which gates on
its own `probe_*` suite. The probe is *expected* to be red at this point in Milestone H; the
gate for this task is the `acceptance` suite, which is green.

## What was imported

Two committed deliverables, copied byte-for-byte out of the separate read-only checkout
`C:/Users/jensg/agentic-coding/age-evolution-opencode` at commit `7544bea`
(`research/opencode/acceptance/`). Nothing was reimplemented and nothing in the copied bodies
was changed: only a header comment naming the source commit and the runner was prepended, so a
future reader knows the file is not ours to edit.

| File in `game/tests/` | Source | Body |
|---|---|---|
| `opencode_acceptance.gd` | `research/opencode/acceptance/opencode_acceptance.gd` | 44 checks, byte-identical below the header |
| `opencode_probe.gd` | `research/opencode/acceptance/opencode_probe.gd` | 12 checks, byte-identical below the header |

Both suites were already registered in `tests/run_suites.ps1`; that file was not edited.

## Result

Commands, run from the repository root:

```
powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite acceptance
powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite probe
```

| Suite | Status | Checks | Note |
|---|---|---|---|
| `acceptance` | **PASS** | 44 | 0 failures, one non-fatal `WARN A11Y-05` (see below) |
| `probe` | **FAIL** | 12 | 7 defects reproduced, exit code 1, `DEFECTS_REPRODUCED` |

The acceptance suite is an independent second reading of the same build: all of economy,
recruitment, melee and ranged combat, death and removal, era advance, turret behaviour,
victory/defeat, restart, AI versus a passive player, determinism by seed, the invariants and
the 60 s performance check pass. That is the gate for REQ-H02, and it passes.

The probe is red on four groups. Seven `DEFECT` labels were reproduced; five checks passed
(`TURRET-01`, `TURRET-02`, `TURRET-03`, `TIME-01`, `TIME-02`). The probe's own guard
(`checks < 8`) was not tripped, so all of its assertions ran.

## Reproduced defects

Labels below are the probe's own; the `T-00x` ids are the research track's repair tasks in
`research/opencode/INTEGRATION_TASKS.json`. Line numbers are `game/scripts/battle.gd` at
commit `27a54d5`.

| Probe label | Asserted behaviour | Root cause in this tree | Research task | Repaired by |
|---|---|---|---|---|
| `PAUSE-01` pause blocks training | `train_unit` must refuse while paused | `can_train` (:272) / `train_unit` (:289) never read `paused` | T-001 | T-H02 |
| `PAUSE-02` pause blocks era advance | `advance_era` must refuse while paused | `can_advance_era` (:301) / `advance_era` (:313) never read `paused` | T-001 | T-H02 |
| `PAUSE-03` pause blocks turret purchase | `buy_turret` must refuse while paused | `can_buy_turret` (:363) / `buy_turret` (:378) never read `paused` | T-001 | T-H02 |
| `PAUSE-04` pause blocks base upgrade | `upgrade_base` must refuse while paused | `can_upgrade_base` (:336) / `upgrade_base` (:344) never read `paused` | T-001 | T-H02 |
| `TURRET-04` no two turrets share a position | a replacement turret reuses the freed slot | `_spawn_turret` (:728) derives the slot from the live turret count, so killing the middle turret puts the replacement on the last turret's x | T-002 | T-H03 |
| `TURRET-05` a dead turret leaves the entity list | a destroyed turret is removed from `entities` | `_kill` (:594) frees the node of a non-unit (:617) but leaves the `Fighter` in `entities`; `_tick_fighters` (:426) only queues `kind == "unit"` (:434) for `_remove` | T-003 | T-H03 |
| `XP-01` splash XP counts actual damage | splash XP is credited on damage actually removed | `_apply_damage` (:587) credits `min(secondary, secondary)`, a no-op, so an overkill splash pays for the full splash amount | T-004 | T-H04 |

Measured `XP-01` value: `gained 82.9`, probe's correct upper bound `63.4`, secondary target at
10 HP. Measured `TURRET-04` positions: `[184, 252, 252]`.

The pause group is the one the backlog calls P0: `step()` returns at :402 while paused, but
the four purchase entry points and the HUD keep working, so a paused player can fill the
population cap and buy a turret with the simulation frozen.

## Non-fatal observation, not a defect of this task

The acceptance suite emits `WARN A11Y-05 every roster slot has a keyboard shortcut — roster
has 8 slots; keys 1-6 cover only six`. `warn()` does not fail the suite, by the deliverable's
design. It is a real gap against keyboard coverage and belongs to T-016 in the research
sequencing, not to T-H01.

## Raw run text

### `tests/run_suites.ps1 -Suite probe` (exit 1)

```
=== suite: probe ===
Godot Engine v4.7.2.stable.official.ed1daf0bf - https://godotengine.org

opencode_probe: start
DEFECT PAUSE-01 pause blocks training  train_unit succeeded while paused
DEFECT PAUSE-02 pause blocks era advance  advance_era succeeded while paused
DEFECT PAUSE-03 pause blocks turret purchase  buy_turret succeeded while paused
DEFECT PAUSE-04 pause blocks base upgrade  upgrade_base succeeded while paused
ok    TURRET-01 three turrets exist
ok    TURRET-02 a replacement turret can be bought
ok    TURRET-03 three turrets are alive
DEFECT TURRET-04 no two turrets share a position  [184, 252, 252]
DEFECT TURRET-05 a dead turret leaves the entity list  entities still contains the dead turret
DEFECT XP-01 splash XP counts actual damage  gained 82.9, correct upper bound 63.4 (secondary health was 10)
ok    TIME-01 the time limit ends the match
ok    TIME-02 equal bases at the limit are a draw
{"checks":12,"failed":["PAUSE-01 pause blocks training (train_unit succeeded while paused)","PAUSE-02 pause blocks era advance (advance_era succeeded while paused)","PAUSE-03 pause blocks turret purchase (buy_turret succeeded while paused)","PAUSE-04 pause blocks base upgrade (upgrade_base succeeded while paused)","TURRET-04 no two turrets share a position ([184, 252, 252])","TURRET-05 a dead turret leaves the entity list (entities still contains the dead turret)","XP-01 splash XP counts actual damage (gained 82.9, correct upper bound 63.4 (secondary health was 10))"],"failures":7,"status":"DEFECTS_REPRODUCED","suite":"opencode_probe"}
-> probe: FAIL (12 checks, 0,4s)

OVERALL: FAIL
```

### `tests/run_suites.ps1 -Suite acceptance` (exit 0)

```
=== suite: acceptance ===
Godot Engine v4.7.2.stable.official.ed1daf0bf - https://godotengine.org

opencode_acceptance: start
ok    ECON-01 supplies trickle
ok    ECON-02 supplies respect the cap
ok    ECON-03 an unaffordable unit is refused
ok    ECON-04 an affordable unit is accepted
ok    RECRUIT-01 the population cap is enforced
ok    RECRUIT-02 an era-locked unit is refused
ok    COMBAT-01 melee takes damage
ok    COMBAT-02 melee deals damage
ok    COMBAT-03 melee stays engaged
ok    COMBAT-04 a ranged unit damages a distant target
ok    COMBAT-05 the ranged unit does not close to contact
ok    COMBAT-06 a unit dies at zero health
ok    COMBAT-07 a dead unit is kept for its death animation
ok    COMBAT-08 a dead unit is removed afterwards
ok    ERA-01 era advance is refused without experience
ok    ERA-02 era advance succeeds with both resources
ok    ERA-03 the era index advances
ok    ERA-04 the new era's unit is unlocked
ok    ERA-05 the base health pool rises
ok    DEF-01 a turret can be bought
ok    DEF-02 the turret stands in front of the base
ok    DEF-03 the turret damages an approaching enemy
ok    END-01 destroying the enemy base ends the match
ok    END-02 that result is a victory
ok    END-03 losing your base is a defeat
ok    RESTART-01 the clock resets
ok    RESTART-02 the units are cleared
ok    RESTART-03 the base is restored
ok    RESTART-04 the result is cleared
ok    AI-01 the AI finishes a match against a passive player
ok    AI-02 the AI defeats a passive player
ok    AI-03 the same cost rule applies to both sides
ok    AI-04 the same affordability rule accepts at cost
ok    DET-01 the same seed produces the same snapshot
ok    INV-01 supplies never go negative
ok    INV-02 the population cap holds for both sides
ok    INV-03 the entity list stays bounded
ok    INV-04 the match advanced
ok    PERF-01 60 simulated seconds with 24 units run in under 5 s
ok    PERF-02 the entity list stays bounded
ok    A11Y-01 the HUD names the player in words
ok    A11Y-02 the HUD names the enemy in words
ok    A11Y-03 the HUD explains the team cue
ok    A11Y-04 the HUD exposes the main actions
WARN  A11Y-05 every roster slot has a keyboard shortcut  roster has 8 slots; keys 1-6 cover only six
{"checks":44,"failed":[],"failures":0,"status":"PASS","suite":"opencode_acceptance"}
-> acceptance: PASS (44 checks, 1,8s)

OVERALL: PASS
```

## What this does not claim

- The probe's red is a **reproduced** defect set, not a repaired one. `probe`, `probe_pause`,
  `probe_turret` and `probe_xp` stay red until T-H02..T-H04 land.
- REQ-H02 is satisfied by the acceptance suite plus this record. It is not evidence that the
  pause, turret or splash behaviour is correct.
- The `acceptance` suite and the project's own `sim` / `smoke` suites are still separate
  readings; a green acceptance run does not replace them, and none of their thresholds were
  touched by this task.
