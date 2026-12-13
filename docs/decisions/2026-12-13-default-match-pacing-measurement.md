# Decision: retain the historical measurement and pacing caveat

- **Date:** 2026-12-13
- **Source:** issue #105 and PR #120
- **Measured revision:** `3617d45` (PR #120, including its compile-only annotations)
- **Consolidation base:** `2ee89fd`
- **Status:** Current shipped rules are **pacing-unverified**. The `3617d45`
  measurement is historical provenance only; it is not used to justify removing
  player-facing pacing caveats.

> **Not comparable:** The `3617d45` measurement is not comparable with the exact merge
> base `2ee89fd`: `damage_experience_per_point` and `kill_experience_fraction` changed
> from `0.004` / `0.004` to `0.5` / `0.6`. PR #120's 856.08 s result must not be
> presented as evidence for current master.

## Goal

Measure the default `veteran` match against the owner's 10-15 minute target
(600-900 simulated seconds). Change one balance parameter only if the median falls
outside that band; otherwise change no balance data.

## Measurement

Engine: Godot 4.7.2.stable.official.ed1daf0bf, Linux headless. The authoritative
gate was `game/tests/difficulty.gd` with policy `saving` and tier `veteran`. The table
below is retained only as historical PR #120 provenance, not as a fresh measurement of
`2ee89fd` or current master.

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
band. It also did not re-record `docs/GOLDEN_MATCH.json`. No fresh seed table is
recorded here; the historical result is not used to justify player-facing copy removal.

## Reconciliation with current master

- The two `Sprite2D` annotations required by PR #120 are already present in
  `game/scripts/battle.gd`; this consolidation adds no code change.
- PR #120's pre-existing golden-match finding was resolved by PR #96, which is
  merged into `2ee89fd`. The old warning must not be restored.
- The XP-rate difference called out above makes the historical median non-comparable
  with `2ee89fd`. The current shipped rules remain pacing-unverified; keep the
  player-facing pacing caveat unless and until a fresh authoritative headless Godot
  measurement on the exact merge base `2ee89fd` passes.

## Superseded pull requests

- **PR #69** — release documentation reconciliation. Its still-valid player-copy
  updates are consolidated here; the newer `CHANGELOG.md` and player guides on
  current master are preserved.
- **PR #120** — default-match pacing measurement. This note retains its measured
  result; its code fix and stale golden-match warning are superseded by current
  master.
