# READY — playtesting laboratory checkpoint for production (T-M03)

Status: **READY for cherry-pick**. Written 2026-12-10 by the OpenCode track.
Consumer: Mistral Vibe, production repository `age-evolution`, task T-M03
("An independent checkout's committed work is integrated or explicitly
declined").

## Correction to the measured inventory

Production's T-M03 note records **three** commits this checkout holds that
production does not have. The actual count is **six**: the playtesting
laboratory is four commits (its core was never named), and this session added
an evidence-repair commit and a re-baseline commit on top:

| order | commit | subject | content |
|---|---|---|---|
| 1 | `3570c5a` | feat(playtesting): CPU-only playtesting lab core | `lab/` (snapshot, harness, strategies, probes, invariants, metrics, search, interventions), `run_lab.py`, `METHOD.md` |
| 2 | `dff0a21` | feat(playtesting): suites, candidate fixes, findings and regression tripwires | `results/` (old baseline), `FINDINGS.md`, `REGRESSIONS.md`, `RECOMMENDATIONS.md`, `README.md`, `tests/` |
| 3 | `7879ce5` | test(playtesting): independent claim check and staleness warning | `tools/verify_claims.py` (was swallowed by the ignore rule — landed via `9900ef5`), snapshot staleness wiring |
| 4 | `4275e8f` | test(playtesting): measure snowballing and duration tails, wire them in | snowball/duration metrics wired into suites and report |
| 5 | `9900ef5` | fix(research): commit the analysis tools the reports reference but never tracked | `research/opencode/tools/*` (5 tools), `research/opencode/audio/tools/sync_audio.ps1`, `playtesting/tools/{verify_claims,calibrate_mirror}.py`, `.gitignore` anchor fix |
| 6 | `89f3aec` | feat(playtesting): re-baseline the lab on production efffda7 and close four findings | snapshot pin `efffda7`, `shipped_efffda7` scenario (attrition, era-up heal, draw band), promoted guards, `REBASELINE_efffda7.md`, re-measured `results/`, archived old baseline |

## What this is and is not

- **Is**: the playtesting laboratory — a CPU-only, standard-library Python
  harness that plays the committed game data against scripted strategies,
  searches for the strongest one, probes mechanics, and holds the findings as
  regression tests. After the re-baseline (commit 6) it measures production's
  own `efffda7` rules end to end and is calibrated against the game's own
  headless mirror (same winner 5/5 seeds, durations within ~5 %).
- **Is not**: a gate. Per production's D63/D69 verdicts, a second rules
  implementation committed as a suite would give the project two sources of
  balance truth. The lab stays a research instrument under
  `research/opencode/playtesting/`; nothing in these commits touches `game/`
  or any production suite. Cherry-pick it for the evidence and the tooling,
  not for the gate surface.

## Integration instructions (T-M03's own rule: cherry-pick, never push)

```powershell
# in the production repository, on a branch, under the usual gates:
git cherry-pick 3570c5a dff0a21 7879ce5 4275e8f 9900ef5 89f3aec
```

- All six touch only `research/opencode/**` plus the root `.gitignore`.
  The first four add files production has never had: they apply clean.
- `9900ef5`'s `.gitignore` hunk anchors the toolchain pattern
  (`tools/` -> `/tools/`). Production's `.gitignore` is its own file; if the
  hunk conflicts, take the eight tool files and drop the hunk, or scope the
  pattern as production prefers. The substance is that
  `research/opencode/**/tools/` must not be silently ignored again.
- `89f3aec` pins the lab to `efffda7` (`snapshot.DEFAULT_BASELINE_COMMIT`).
  In production that hash is native history, so the pin resolves there without
  any fetch. When production advances and wants the lab re-measured, bump the
  pin and re-run (that is the designed re-baselining path, not an error).

## Acceptance (run in production's tree after the pick)

```powershell
cd research/opencode/playtesting
python run_lab.py --suite all --seeds 8            # ~90 s; expect the numbers below
python -m unittest discover -s tests -v           # 10 guards, 4 expected failures
python tools/verify_claims.py                      # fresh-seed headline check
python tools/calibrate_mirror.py                  # compare with game/tests/match_sim.gd
```

Expected, measured in this checkout at `efffda7` (numbers, not bytes, are the
acceptance — the `seconds` timing fields vary by machine):

- search: 90 sampled, **100 % winning**, champion **12/12** at median 61.7 s
- probes: era heal **no free heal**, AI first buy `prehistoric_hunter`,
  turret-spam 6/6, never-trained 8 of 12 units
- depth: mirror **0/8 time-limit**, decided ~411 s; no archetype sweep
- fixes: shipped 8/8 vs champion; `melee_first_smart_reserve` **0/8** at ~560 s
- regressions: **10 guards pass, 4 expected failures** (PT-R01, PT-R02,
  PT-R06, PT-R07)

## What the findings say, in one paragraph

The production balance pass closed the era-repair exploit, the ranged
dominance, the turret sweep and the mirror stalemate. What remains open is
measured in `REBASELINE_efffda7.md`: the shipped policy does not contest the
opening (100 % of sampled strategies win; the champion ends the match at 62 s;
the decisive lever is the era reserve — every no-reserve variant holds the
champion to 0/8 while the match now ends by play, so the measured fix is safe
to adopt); the attrition tie-break resolves exact ties against the player side
(PT-R07, with a one-line candidate fix); and 8 of 12 units remain dead content
because the opening decides the match (PT-R06).

## Rollback

`git reset --hard` to the pre-pick commit, or revert the six commits in
reverse order. Nothing lands in `game/`, so no game state, gate or golden
record is affected by either direction.

## Open questions this handoff deliberately does not decide

- Whether the smart-reserve fix, the attrition tie fix and the policy profiles
  (the marathon's next packages) are adopted in `game/` is production's call
  under its own gates; the lab supplies the measurements, not the decision.
- The lane-asymmetric tie (PT-R07) is a rules question in `battle.gd`; the
  OpenCode track will deliver it as an isolated candidate patch with before and
  after measurements rather than folding it into this checkpoint.
