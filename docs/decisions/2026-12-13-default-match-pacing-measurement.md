# Decision: retain the default-match pacing measurement

- **Date:** 2026-12-13
- **Source:** issue #105 and PR #120
- **Measured revision:** `3617d45` (PR #120, including its compile-only annotations)
- **Consolidation base:** `2ee89fd`
- **Status:** Historical measurement retained. A fresh engine measurement of the
  consolidation base is `NOT VERIFIED` in this documentation-only change.

## Goal

Measure the default `veteran` match against the owner's 10-15 minute target
(600-900 simulated seconds). Change one balance parameter only if the median falls
outside that band; otherwise change no balance data.

## Measurement

Engine: Godot 4.7.2.stable.official.ed1daf0bf, Linux headless. The authoritative
gate was `game/tests/difficulty.gd` with policy `saving` and tier `veteran`.

| Seed | Seconds | Result | Decided by time limit | Player era | Enemy era |
| --- | ---: | --- | --- | ---: | ---: |
| 11 | 856.08 | victory | no | 1 | 1 |
| 23 | 856.08 | victory | no | 1 | 1 |
| 37 | 856.08 | victory | no | 1 | 1 |
| 41 | 856.08 | victory | no | 1 | 1 |
| 59 | 845.80 | defeat | no | 1 | 1 |

- Range: 845.80-856.08 s.
- Median: **856.08 s = 14.27 min**, inside the 600-900 s band.
- Gate: `PASS`, 55 checks, 0 failures; no match ended on the time limit.
- Cross-check: `game/tests/match_duration.gd` on seeds 11/23/37 reported
  856.08 s for each seed.

## Decision

PR #120 changed no balance parameter because the measured median was already in
band. It also did not re-record `docs/GOLDEN_MATCH.json`.

## Reconciliation with current master

- The two `Sprite2D` annotations required by PR #120 are already present in
  `game/scripts/battle.gd`; this consolidation adds no code change.
- PR #120's pre-existing golden-match finding was resolved by PR #96, which is
  merged into `2ee89fd`. The old warning must not be restored.
- Later master changes include the supply-rate pacing work and the Sun Archer role
  update. The 856.08 s median therefore belongs to the measured revision above; it
  is not presented as a fresh measurement of `2ee89fd`.
- Release-host pacing verification remains required before publication.

## Superseded pull requests

- **PR #69** — release documentation reconciliation. Its still-valid player-copy
  updates are consolidated here; the newer `CHANGELOG.md` and player guides on
  current master are preserved.
- **PR #120** — default-match pacing measurement. This note retains its measured
  result; its code fix and stale golden-match warning are superseded by current
  master.
