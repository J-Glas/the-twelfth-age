# Decision: an era advance is paid with experience, and the clock may not decide a match

- **Date:** 2026-12-14
- **Decided by:** engineering (agent, issue #25). The rule itself is the owner's
  (`docs/factory/BETA_DECISIONS.md`: "XP only for Era Advance; Gold only for units and turrets",
  "Automatically double gold production past 15 minutes (900 s)", "Match Pace: 10-15 minutes on
  default difficulty"). This record only carries the rule into the data and names the
  measurement that keeps it honest.
- **Status:** Implemented. `game/data/ages.json` prices an era advance in `advance_experience`
  and in nothing else; `game/data/balance.json` declares `match.double_gold` and no longer
  lets the attrition phase or the time limit decide a match inside the pacing target.

## Context

`T-014` measured the default tier (`veteran`) and found two defects, both filed as issue #25:

1. A whole default-tier match ended in era `0` for both sides, so six of the nine units in the
   locked scope were never trained. `ages.json` charged 220 and 620 gold for the ladder, and the
   bank went to units instead - which is exactly what the owner's rule forbids.
2. Every match ended between 435 and 535 s, and the last 60-100 s of it were the attrition
   phase, because `match.attrition` started at 360 s and removed 0.5 % of a base pool per
   second. The closing minute decided nothing; it was a decay curve.

Issue #25 ordered the mechanic change first (`T-008`), a fresh measurement second, and any touch
of `time_limit_seconds` or `match.attrition` only after that measurement.

## Decision

1. **An era advance costs experience and no gold.** `_era_advance_cost()` and every reader of
   `age.cost`/`age.advance_cost` are gone; `can_advance_era()` consults the XP gate alone and
   `advance_era()` spends nothing but the ladder's own threshold. Experience is a threshold, not
   a currency: it is not deducted.
2. **The AI stops saving for the ladder.** `difficulty.tiers[].era_up_supply_ratio` is gone
   because it priced a purchase that no longer costs gold. What a tier still decides about the
   advance is `min_army_before_era_up` - how thin its army may be when it climbs. Consequence,
   measured below: the AI now actually reaches era 2.
3. **Double gold is a rule, and it is data.** `match.double_gold` (`starts_after_seconds` 900,
   `multiplier` 2.0) multiplies both sides' trickle past fifteen minutes. It is read from
   `match_time`, so it is the simulation's clock and not a second timer that a replay could
   disagree with.
4. **The clock may not decide a match inside the pacing target.** `match.time_limit_seconds`
   goes 600 -> 1200 and `match.attrition` goes `360 s / 0.5 %` -> `600 s / 0.25 %`. The second
   of those two numbers is the load-bearing one: from 600 s a base at its *full* pool falls 400 s
   later, at 1000 s, which is before the 1200 s limit. A stalemate therefore always ends on a
   destroyed base, and fifteen minutes of double gold (900 s) happens inside that window. The
   arithmetic is now asserted in the `sim` suite rather than left to a reader.
5. **The guide states the rule it is bound to.** Every string that said "supplies + experience"
   says experience; the era page, the strategy calculator, the onboarding step and the practice
   coach no longer invent a gold price or a payback time for a step that spends no supplies.

## Measured after the change

All runs are headless, deterministic and on this checkout. The default-tier rows are the
`default_tier` block of the `difficulty` suite's JSON line; the AI-mirror rows are the `decision`
block of the `sim` suite's.

A whole match on the default tier (`veteran`), naive script, played to its end:

| Seed | Result | Seconds | Player era | Enemy era | Player base | Enemy base | Decided by the clock |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 11 | defeat | 304.32 | 2 | 2 | 0 | 1215 | no |
| 23 | defeat | 309.43 | 2 | 2 | 0 | 1215 | no |
| 37 | defeat | 312.47 | 2 | 2 | 0 | 1215 | no |

An AI-vs-AI mirror (seeds 1-5): decisions at 231.83-704.27 s, mean 449.23 s, five of five on a
destroyed base, `decided_by_the_time_limit 0`, `attrition_starts_after_seconds 600`.

Before the change, on the same checkout, the default tier was 443.78-461.78 s at era `0/0` for
every seed and every one of those matches was closed by the attrition phase.

## What this does not fix, measured and named

**The 10-15 minute target is not met, and the clock was not why.** A default-tier match now ends
at 4.6-5.2 minutes (re-measured on the rebase onto master, see the last section), which is
*shorter* than the 7.3-8.7 minutes measured before. The cause is
visible in the same table: the naive script now loses on every seed (before, it won on every
seed), because the AI climbs the ladder and answers the script's composition, so the match is a
rout rather than a grind. Two knobs were measured and rejected as pacing instruments on this
branch:

| Variant | Default-tier seconds (seeds 11/23/37/41/59) | Note |
| --- | --- | --- |
| shipped | 304.32 / 309.43 / 312.47 / 319.42 / 410.55 | eras 2/2 |
| `advance_experience` 240 / 720 | 302.37 / 266.38 / 331.18 / 290.77 / 309.93 | no change: XP income is in the thousands |
| `base_health` doubled (3000/4200/5800) | 364.17 / 383.47 / 363.77 / 371.37 / 411.63 | +60-80 s only; the lane, not the pool, decides |

So the remaining gap is not a clock or an era-gate problem, and it is not repaired here: match
duration is decided by how fast one side's lane breaks, which is the roster's damage-versus-health
balance (`T-002`, `#24` and the counter matrix). Trimming unit damage or growing base pools to
stretch the fight was rejected for the reason `T-014` recorded for the archer: the numbers that
move the pacing enough also move the duel matrix and `REQ-G04`.

What is promised instead, and asserted: the ladder is climbed (both sides reach era 2 on the
default tier), the match ends on a destroyed base, and no match ends on the clock.

## Consequences

- `T-008` is `DONE` for its mechanic half (XP-only advance, gold only for units/turrets, double
  gold past 900 s, default `veteran`). Its remaining half - clearing previous-era units on an
  advance, 20-30 % role counters, era power jumps, specials hitting units only - is untouched and
  stays in the ledger.
- The default tier is now harder in practice than `T-014` measured, because the AI climbs. That
  is a design observation for the owner, not a defect: the four default-tier checks of
  `T-014` (match resolves, resolves on a base, lasts at least two minutes, both sides fight) all
  still pass, and two more were added: both sides reach era 1 at least, and no match is decided
  on the clock.
- The golden match was re-recorded, because the enemy side keeps the 220 supplies its step to
  the Arcane Empire used to cost. The closing state is otherwise identical.
- `docs/archive/AUDIT.md` `A-03` listed four deviations from `docs/factory/BETA_DECISIONS.md`. Three are now
  closed here (era advance costs gold, no double gold rule, a 600 s match limit); the fourth -
  the 10-15 minute pace - is measured, `NOT VERIFIED`, and named above.

## Evidence

- `difficulty` PASS, 54 checks, `default_tier` rows as above.
- `sim` PASS, 101 checks, `decided_by_the_time_limit 0`, `ended_on_a_destroyed_base 5`.
- `balance` PASS, 284 checks; `smoke` 1002; `guide` 519; `guide_playtest` 318; `duel` 41;
  `assets` 597; `perf` 14; `probe` 12; `acceptance` 45; `base_defence` 11; `controller` 44;
  `export` 20 (the exported build played 441.9 s and reached era 1/1, where it used to report
  0/0).
- `ruff`, `gdlint` PASS.

## Re-measured after the rebase onto master (issue #28)

`vibe/issue-25` was rebased onto `master` at `de716dc` (`#26`) after this record was written, so
the change now runs on top of the UX and difficulty work that landed in between. Only one file
conflicted (`game/scripts/hud.gd`: the era button's key hint and the three member buttons that
`#6` introduced) and it was resolved in favour of both changes - `#6`'s labels, hotkeys and member
buttons stay, and this change's XP-only tooltip wording replaces the old gold-and-experience one.
Every number below is a reading of the committed run on the rebased branch.

| Seed | Result | Seconds | Player era | Enemy era | Player base | Enemy base | Decided by the clock |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 11 | defeat | 281.82 | 2 | 2 | 0 | 1215 | no |
| 23 | defeat | 275.57 | 2 | 2 | 0 | 1215 | no |
| 37 | defeat | 309.65 | 2 | 2 | 0 | 1215 | no |

AI-vs-AI mirror (seeds 1-5, `sim`): decisions at 231.83-713.93 s, mean 410.63 s, five of five on a
destroyed base, `decided_by_the_time_limit 0`, `attrition_starts_after_seconds 600`.

The conclusion does not change: **the 10-15 minute target is still `NOT VERIFIED`**, now at
4.6-5.2 minutes instead of 5.1-5.2, so the rebase moved the pace slightly the wrong way and did
not repair it. Nothing here is repriced to chase it - the rejected levers above stay rejected,
and the lever that is left (the roster's damage-versus-health balance, `#24`) is outside this
change.

Evidence of the rebased run: `run_suites.ps1 -Suite all` PASS - `balance` 284, `assets` 597,
`smoke` 1050, `sim` 101, `guide` 519, `guide_playtest` 318, `duel` 41, `perf` 14, `probe` 12,
`acceptance` 45, `difficulty` 54, `export` 20 (the exported build played 441.9 s and reached era
1/1); `base_defence` 11 PASS; `controller_check.py` 44 PASS; `ruff`, `gdlint game`,
`Godot --headless --path game --check-only`, `scripts/generate_third_party_notices.py --check`
clean; `jscpd --min-lines 8 --min-tokens 60` reports 19 clones over 223 duplicated lines (0.55 % of
40876), and `master` at `de716dc` measured the same run reports 19 clones over the same 223 lines
(0.55 % of 40729), so the change adds no duplication. `gitleaks` is not
installed on this host and was not run; that gate stays `NOT VERIFIED` for this branch.
