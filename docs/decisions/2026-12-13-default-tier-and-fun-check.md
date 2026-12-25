# Decision: a new match starts on the owner's Tier 3, and the default tier is measured

- **Date:** 2026-12-13
- **Decided by:** engineering (agent, issue #18). The default tier is an owner decision from
  `docs/factory/BETA_DECISIONS.md`; this record only carries it into the data and names the
  measurement that keeps it honest.
- **Status:** Implemented. `game/data/balance.json` declares `difficulty.default = "veteran"`.
  `game/tests/difficulty.gd` reads the locked tier out of the decision file and refuses a
  default that disagrees with it.

## Context

`docs/archive/AUDIT.md` A-03 recorded the deviation: `game/data/balance.json` declared
`difficulty.default = "soldier"`, which is rung 2 of the five-tier ladder, while
`docs/factory/BETA_DECISIONS.md` locks "default Tier 3 (`Veteran`)". A player who never opens
the difficulty selector therefore met a colder opponent than the brief describes, and nothing
in the suite noticed, because `tests/difficulty.gd` only asserted that *some* declared default
existed.

Issue #18 asks for the balance fine-tuning of the final sprint, Tier 3 as the default, and a
fun check ("Spass-Check") - a measurement that says the tier a player starts on behaves like a
game and not like a slider.

## Decision

1. **The default tier is data, and the data now says `veteran`.** No script is touched:
   `main_menu.gd` and `battle.gd` already read `GameData.difficulty_default()`.
2. **The locked tier is read, not remembered.** `_locked_default_tier()` parses
   "default Tier 3 (`Veteran`)" out of `docs/factory/BETA_DECISIONS.md` and the suite compares
   the rung number, the rung name and the declared default against it. Moving the owner's
   decision turns the suite red until the data follows; changing the data alone turns it red
   immediately. Both directions are covered by one check each.
3. **The default tier is played, not asserted.** Four checks measure a match on the default
   tier, driven by the naive script the progression test already uses, on seeds 11, 23 and 37:
   the match reaches its own ending, it ends because a base fell rather than on the clock, it
   lasts at least `FUN_MINIMUM_SECONDS` (120 s) so the player had a decision to make, and each
   side loses at least `FUN_MINIMUM_LOSSES` (10) units so the lane is a fight and not a walk.

The floors are not pacing targets. The pacing target is the brief's 10-15 minute match and it
is not met (see below); these four checks are the weaker, currently true statement: the match
is a game, and a regression that turns it into a rout or a time-limit comparison fails loudly.

## Measured before and after

All runs are headless, deterministic and on this checkout. `reports/_suites.json` is a run
artefact; the numbers below are copied from the suite JSON lines of the run recorded in this
branch.

| Suite | Before | After |
| --- | --- | --- |
| `difficulty` | PASS, 45 checks | PASS, 52 checks (4 default-tier checks and 3 locked-tier checks added) |
| `balance` | PASS, 281 checks | PASS, 281 checks |
| `sim` | PASS, 90 checks | PASS, 90 checks |
| `duel` | PASS, 41 checks | PASS, 41 checks |
| Declared default tier | `soldier` | `veteran` |

`tests/run_suites.ps1 -Suite all` on the finished tree: 12 of 12 suites PASS - `balance` 281,
`assets` 597, `smoke` 1002, `sim` 90, `guide` 519, `guide_playtest` 316, `duel` 41, `perf` 14,
`probe` 12, `acceptance` 45, `difficulty` 52, `export` 20.

A match on the default tier, naive script, whole match played to its end (simulated seconds):

| Tier | Seed | Result | Seconds | Player base | Enemy base | Units lost (player / enemy) |
| --- | --- | --- | --- | --- | --- | --- |
| veteran | 11 | victory | 443.78 | 293 | 0 | 134 / 53 |
| veteran | 23 | victory | 443.78 | 751 | 0 | 134 / 55 |
| veteran | 37 | victory | 443.78 | 318 | 0 | 129 / 49 |
| veteran | 41 | victory | 445.65 | 498 | 0 | 124 / 61 |
| veteran | 59 | victory | 461.78 | 46 | 0 | 142 / 43 |
| soldier | 11 | victory | 521.98 | 95 | 0 | 144 / 113 |

Every one of those matches ended on a destroyed base. None ended on the time limit. Each is
7.3 to 7.8 minutes long.

## What was measured and deliberately not changed

These are the results of the fine-tuning pass. Each one is a number, not an opinion, and each
one ends in "no data change", which is the honest outcome for the remaining sprint time.

1. **The Sun Archer is the roster outlier, and a stat bump is the wrong instrument.** In
   `reports/duel_matrix.json` (`duel` suite, 81 pairings, 243 runs) `mythic_sun_archer` wins
   0 of 16 pairings and scores `melee 0.000 / ranged 0.000` against a dominance ceiling of
   0.70, so it violates no rule - it is simply the weakest unit per cost. Candidate tuning was
   measured and rejected: `health 68 -> 76`, `damage 11 -> 14`, `attack_range 158 -> 190`,
   `attack_interval 1.55 -> 1.4` raises the damage it deals to a Temple Guard from 44 of 112
   to 70 of 112 and turns the archer mirror into a mutual destruction, and it still wins no
   pairing - while `REQ-G04 Grandmaster is not beaten by the same basic play` goes from PASS to
   **FAIL, 3 of 3 seeds**. A number that moves the archer enough to matter destroys the top of
   the ladder. The unit needs a lane role (reach behind a melee front, which the duel harness
   cannot see), not a bigger stat line.
2. **One-role spam wins 2 of 3 matches against the default tier.** `docs/factory/BETA_DECISIONS.md`
   requires tiers 4 and 5 to punish single-unit spam, and both do (`tactician` and
   `grandmaster` are 0 of 3 against the spammer). The default tier is not required to, so this
   is recorded as a design observation for the owner and not repaired here.
3. **A match never leaves the first era.** Every match above ends at `era 0` for the player.
   `game/data/ages.json` prices the advance at 220 gold and the match is decided before the
   bank gets there, so six of the nine units are never trained by the naive script. This is
   the sharpest fun finding of the run and it belongs to `T-008` ("XP-only Era Advance", "Gold
   only for units and turrets"), a mechanic change, not a balance tweak.
4. **Matches are shorter than the brief.** Measured 7.3-7.8 minutes on the default tier and
   8.7 minutes on `soldier`, against the locked 10-15 minutes. The last 60-100 seconds of every
   match are the attrition phase (`match.attrition` starts at 360 s), so the closing minute is
   a decay curve and not a fight. Raising the decay or the limit without the double-gold rule
   of `T-008` would move the same problem, not fix it.

## Follow-ups

Filed as GitHub issues with the `vibe-ready` label by this task:

- #24 - the Sun Archer needs a lane answer, with the duel numbers above as the starting point.
- #25 - era advance and match pacing: the default-tier match never reaches era 1 and ends about
  three minutes before the locked target.

## Evidence

- `powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite all`: `OVERALL: PASS`,
  every suite green (counts above), including `export` against the build in this checkout.
- `-Suite difficulty` alone: PASS, 52 checks,
  `{"suite": "difficulty", "checks": 52, "failures": 0, "status": "PASS"}`.
- `-Suite balance`: PASS, 281 checks.
- `-Suite sim`: PASS, 90 checks, `decided_by_the_time_limit 0`, `ended_on_a_destroyed_base 5`.
- `-Suite duel`: PASS, 41 checks, matrix pinned to the current `units.json` digest, dominance
  violations empty, counter pairs 8.
- `python tests/controller_check.py`: PASS.
