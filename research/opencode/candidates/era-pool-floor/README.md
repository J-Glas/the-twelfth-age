# DRAFT (verification pending) — era-advance pool floor (Devin's base-reinforcement finding)

Status: **DRAFT — the defect is reproduced code-side and the fix is drafted;
every runtime check below is still pending because the PowerShell reinstall
removed the shell (`pwsh` absent, so no Godot/Python/git execution is
possible in this session). This package becomes READY only when the probe and
the suites below have actually run.** Written 2026-12-10 by the OpenCode track.
Baseline: the finding and the patch context are verified against the current
production working tree (`master` at `de64179`, read directly), where
`advance_era` still resets the pool; the marathon's pinned baseline `efffda7`
carries the identical advance logic (D72 heal formula already in place), and
the verification pass cross-checks the hunk against the fetched `origin/master`
blob before READY. Consumer: Mistral Vibe, under its own gates.

## The confirmed problem

`battle.gd::advance_era` **overwrites** the base pool with the next era's flat
value (`base.max_health = new_max` from `ages.json`: 1500/2100/2800/3600/4600),
while `battle.gd::upgrade_base` adds each `Reinforce base` purchase on top of
the *current* pool (15 % of max per purchase, `upgrade_health_fraction`). The
two rules interact destructively: every reinforcement that lifts the pool above
the next era's flat value is discarded at the advance, and `base.health` is
clamped down with it (`missing` is measured against the flat value, and with
`era_advance_heal_fraction = 0` nothing is restored).

With era 0's pool of 1500 and 15 % per purchase:

| purchases | pool after purchases | era 1 flat | discarded on advance |
|---|---|---|---|
| 2 | 1983.75 | 2100 | 0 (topped up for free) |
| 3 | 2281.31 | 2100 | **181.31** |
| 4 | 2623.51 | 2100 | **523.51** |

The third purchase costs 230.4 supplies (`90 × 1.6²`) and the fourth 368.6; at
era 3 the same three purchases lose **887.9** pool against era 4's flat 4600.
A player following the HUD's own advice ("Reinforce base (B)") is punished for
it at the next advance, with no warning anywhere in the UI or the data.

## Why this is a defect, not a tuning choice

- Production's own `game/data/balance.json` states the contract: a base "can be
  reinforced explicitly, **on top of the health it gains from era advancement**
  (REQ-B07)". The overwrite contradicts the data file that governs it.
- REQ-B06/B07 both describe growth ("raises the health pool", "the upgrade
  raises max health"); no requirement, design document or decision row
  (`docs/DECISIONS.md` has none between D72 and this) describes a pool reset.
- The adjacent interaction (an era advance as a full repair) was already
  found, measured and deliberately removed (D72, `era_advance_heal_fraction =
  0`). The pool discard is the same family — an era-advance/health interaction
  that erases work one side paid for — and went unnoticed because no committed
  test exercises purchases before an advance (`match_sim.gd` tests upgrades
  and advances separately, never together).

## Measured reach, stated honestly

No shipped policy can reach the discard: the inline AI never buys a base
upgrade (`_ai_decide` has three priorities — era, turret, train — and no
upgrade branch), and the profile package caps upgrades at two
(`max_upgrades = 2` lifetime), which is always below the next era's flat pool.
For those policies the overwrite is currently *beneficial* (a two-upgrade pool
is topped up to the flat value for free). Every existing suite, the duel
matrices and the whole playtesting lab are therefore unaffected by the fix,
and the lab's simulator twin models the same overwrite
(`age_sim/match.py::advance_era`), so the twin stays calibrated under either
rule. This is a human-play defect: the "Reinforce base" button costs real
supplies and can silently revert.

## The candidate

- `patches/0001-battle-gd-era-pool-floor.patch` — one guarded line: the era's
  flat value becomes a **floor** (`if new_max < base.max_health: new_max =
  base.max_health`). Purchased pool above the flat value survives the advance;
  purchased pool below it is still topped up exactly as today; the shipped
  heal formula is untouched (`missing` is measured against the final pool).
  Inert whenever the pool is at or below the next era's flat value — which is
  every state any shipped policy or committed test produces.
- `files/game/tests/era_pool_probe.gd` — the measurement instrument: per
  starting era, 2/3/4 purchases then one advance, recording pool and health
  before/after and the discarded amount. Unpatched it shows the discard (the
  finding, reproduced game-side); patched it must show the discard column at
  zero with the two-purchase rows unchanged.

The declined alternative, for the record: **additive stacking** (final pool =
era flat + every purchased gain carried forward). That is a redesign, not a
defect fix — it buffs every upgrader including the defensive profile (a
two-upgrade era-0 pool would ride at 2583.75 instead of today's 2100), so it
would invalidate the profile matrix and need its own balance pass. The floor
changes nothing that any current measurement reads.

## Verification checklist (the runs that turn this DRAFT into READY)

1. **Reproduce the finding on the unpatched production tree** (a scratch
   worktree at current `master` and/or the fetched `efffda7` baseline — the
   advance logic is identical): `era_pool_probe.gd` shows `discarded > 0` rows
   (expected: the 3- and 4-purchase rows at every era; 8 of 12 rows).
2. **Apply the patch, re-run the probe**: every `discarded` is 0, and the
   2-purchase rows are identical to the unpatched run (the top-up path is
   unchanged).
3. **The production suites stay green with the patch**: `smoke`, `sim`,
   `duel`, `balance` (the discard path is untouched by every committed test,
   so any failure is a regression caused by the patch, not a pre-existing
   red).
4. **The simulator twin gains the same rule as an option**
   (`SimulationConfig.era_pool_floor`, default `False` = the shipped
   overwrite), with unit tests for both rules; a lab re-run of the profile
   matrix with the option on shows zero decided-outcome change (no profile
   reaches the floor).
5. **Deduplication against Devin Gameplay**: before declaring READY, read
   `origin/devin-pilot/gameplay` (be23aa5) in the Devin pilot repository and
   confirm whether Devin's own branch already fixes this. If it does, this
   package records the cross-reference and declines to ship a second fix;
   if it only reports the finding, this package is the measured candidate.
6. **The hunk applies at both baselines**: `git apply --check` against a
   worktree at current `master` and against the fetched `efffda7` revision
   (line offsets are tolerated; the context text is what must match), and the
   canonical `index` blob header is regenerated by `git diff` there.

## Rollback

One hunk, one file (`git checkout game/scripts/battle.gd`); the probe file is
additive and inert outside a direct call.

## Known limitations

- The probe is one side with an unbounded wallet and no fighting: it measures
  the rule, not a match. Whether three-plus upgrades before an advance is a
  *common* human line is unmeasured (no human-play telemetry exists in this
  project); the defect stands on the rule, the data contract and the reach
  analysis above.
- The `index` blob header is absent from the patch (it is written outside a
  git execution); the canonical header is regenerated by `git diff` when the
  verification worktree applies the change.
- No balance.json gate is proposed: unlike kiting (a broad behaviour change
  behind `kiting_enabled = false`), this is a defect fix in the PT-R07 class —
  narrow, measured, and invisible to every shipped policy. Production can
  still decline it; the floor's balance price is zero by measurement.
