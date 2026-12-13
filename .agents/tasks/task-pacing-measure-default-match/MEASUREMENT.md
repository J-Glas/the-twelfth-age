# Default-Match Pacing Measurement (issue #105)

## Goal

Confirm the default-match duration sits inside the 10-15 minute target corridor
(600-900 simulated seconds) by measuring with the existing tooling, then apply the
user's decision rule: change nothing if the median is in band; otherwise change
exactly one balance parameter (smallest possible data change) and re-measure.

## Environment

- Engine: Godot 4.7.2.stable.official.ed1daf0bf (Linux headless at `/projects/sandbox/.godot-bin/godot`)
- HOME set to `/tmp/godot-home` for the engine runs (Godot cannot write its user dir under `/root`)
- Default tier: `veteran`
- Target band: 600-900 s (10-15 min)

## Authoritative pacing gate

Command:

```
export HOME=/tmp/godot-home && /projects/sandbox/.godot-bin/godot --headless --path game --script res://tests/difficulty.gd
```

- Suite: `difficulty`, policy `saving`, tier `veteran`
- Result: `status: PASS` (55 checks, 0 failures)
- `decided_by_the_time_limit`: 0 (no match ended on the time limit)

Per-seed durations (before, no change applied):

| seed | seconds | result  | decided_by_time_limit | player_era | enemy_era |
|------|---------|---------|-----------------------|------------|-----------|
| 11   | 856.08  | victory | no                    | 1          | 1         |
| 23   | 856.08  | victory | no                    | 1          | 1         |
| 37   | 856.08  | victory | no                    | 1          | 1         |
| 41   | 856.08  | victory | no                    | 1          | 1         |
| 59   | 845.80  | defeat  | no                    | 1          | 1         |

- min: 845.80 s, max: 856.08 s
- Median of the five seeds: **856.08 s = 14.27 min**

## Cross-check: measurement harness

Command:

```
export HOME=/tmp/godot-home && /projects/sandbox/.godot-bin/godot --headless --path game --script res://tests/match_duration.gd
```

- Suite: `match_duration`, seeds [11, 23, 37], tier `veteran`
- Result: `status: PASS` (11 checks, 0 failures)
- `total_seconds` per seed: 11 -> 856.08, 23 -> 856.08, 37 -> 856.08 (agrees with the gate)

## Band verdict and decision

- Median 856.08 s is **inside** the 600-900 s band on every measured seed.
- Decision per the user's rule: **no balance parameter is changed.** No file under
  `game/data/` is modified, and `docs/GOLDEN_MATCH.json` is **not** re-recorded.

This file is a report of measured values only. It intentionally records no canonical
balance number as a new source of truth; the authoritative numbers stay in
`game/data/*.json`.

## Pre-existing GOLDEN_MATCH divergence (documented, not fixed here)

`docs/GOLDEN_MATCH.json` is stale relative to current master and is flagged for the
orchestrator as a separate, pre-existing issue outside this task's scope:

- The committed golden fingerprint (`95482c70...`) no longer matches the current
  match trajectory. The era-0 base health recorded in the golden match (~2100) is
  below the current `base_health` of 6000 in `game/data/ages.json`.
- That `base_health` increase landed in commit `4a76713` (#25 pacing tuning) without
  re-recording the golden match; the `_reason` field only documents the earlier
  XP-only era-advance change (commit `2f4741e`).
- Because this task changes no balance/rules parameter, the golden match is left
  untouched and the sim gate is **not** weakened. Re-recording would require a
  documented `_reason` in the same commit as the rules change that caused it, which
  is not this task.
