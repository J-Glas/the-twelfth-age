# Decision: mega counters and the owner difficulty ladder (issue #240)

- **Date:** 2026-12-17
- **Status:** DONE
- **Canonical data:** `game/data/balance.json`, `game/data/units.json`
- **Measured evidence:** `reports/issue240_balance_evidence.json`

## Decision

The age 10-12 mega units remain slow siege threats that can still destroy an undefended
base, but they no longer auto-win a prepared defence. Their cost, health, damage and
population weight are tuned together in `units.json`; population reservations use the same
weight for queued orders and for the HUD, so a mega cannot enter with too few free slots.

The five difficulty ids remain stable. Easy inherits the former Normal policies, Normal
inherits the former Harder policies and is the new default, and Harder keeps the stronger
counter/special policy that makes one-role spam lose. Nightmare and Impossible receive
explicit resource advantages. Impossible also has a zero era-lead cap: its rich economy
must field armies instead of racing to the final era and repeatedly clearing its own
units.

Normal uses the measured resource scale that lets the tactical script win occasionally
while the basic script remains hard. The exact scale, every before/after mega duel and the
per-difficulty win-rate/match-length rows live only in the canonical JSON and evidence
report; they are intentionally not copied into this Markdown file.

## Evidence

`reports/issue240_balance_evidence.json` contains:

- the complete per-difficulty baseline, spam and tactical win-rate table with mean match
  length;
- the five-seed default-Normal tactical pacing rows;
- before/after mega stat rows and real-Battle duel results for passive defence, equivalent
  cost army, army plus turret, and both special-supported variants;
- time-to-kill, time to first hit and base damage before the mega dies or the match ends.
- The passive scenario uses a 10%-health base to model an underbuilt defence; supported
  scenarios use a full-health base. The focused suites are `balance`, `difficulty` and
  `mega_balance`. The mega evidence uses
the same fixed 60 Hz Battle step as the game and three deterministic seeds.

## Coordination

- **#236 / PR #249:** still open at the time of this change. The AI-only
  `_experience_multiplier()` helper is placed and shaped to match that PR so passive XP
  can call it without a duplicate implementation. This branch does not merge #236.
- **#238:** the latest `crunch/tta-20261216` already carries mega move speeds `31/30/29`.
  Issue #240 leaves those values and the stride-animation work untouched.
- **Rebase:** this branch was rebased onto `origin/crunch/tta-20261216` at `00bd450` before
  validation. No merge, push or publish was performed.
