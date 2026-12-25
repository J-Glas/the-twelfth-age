# DEFINITION OF DONE — The Twelfth Age

A work package is done when every line below is true. "The edit landed" is not done. "It
compiles" is not done. "It looks right" is not done.

## Per work package

1. **The requirement is met.** The stated acceptance criterion from
   `docs/PRODUCT_REQUIREMENTS.md` holds against the running build, not against the diff.
2. **The check ran.** The verification named for that requirement was executed in this work
   package and its output was read. A test that was written but not run is not evidence.
3. **No test was weakened.** A failing assertion is fixed in the code or the task is marked
   blocked. Thresholds are not lowered to turn a red run green. If a threshold was genuinely
   wrong, the change is a documented decision in `docs/DECISIONS.md`.
4. **The diff was read.** Every changed file was reviewed for scope creep, leftover debug
   output, and comments that describe deliberation instead of behaviour.
5. **The game still runs.** Godot loads the project without a script error, and a headless
   match completes, after the change.
6. **The data still validates.** `tests/balance_check.py` and `assets/validate_assets.py`
   pass, or the failure is explained in the commit message.
7. **The docs moved with the code.** Any rule, number, control or file layout a human needs
   is updated in the same commit. Chat history is never the source of truth.
8. **The state file is updated.** `docs/DEV_STATE.json` reflects the new status, the evidence
   and the next task.
9. **The commit is atomic and conventional.** One milestone per commit, `type(scope): ...`,
   only files this work package owns, never `git add .`.
10. **The licence position is unchanged.** No new dependency, model, font, sound or asset
    entered the tree without a row in `docs/LICENSES.md` / `docs/DEPENDENCIES.md`.

## Per milestone

A milestone (A–E in `docs/ROADMAP.md`) is done when every requirement it contains is at
`TEST_VERIFIED` or better, and at least one match has been played end to end through the
normal interactive path (not only headless) in that milestone's shape.

## Per prototype (the release bar for this phase)

- Every requirement in sections A–F of `docs/PRODUCT_REQUIREMENTS.md` is `COMPLETE`, or is
  explicitly recorded as `PARTIAL`/`BLOCKED` with a reason in `docs/DEV_STATE.json`.
- A Windows executable exists, starts from a cold machine-local path, and a match reaches a
  victory screen and a defeat screen.
- No asset in the build is described as human-approved unless
  `reports/human_acceptance_phase03.json` says `ACCEPTED` for that unit and cycle.
- The repository is clean, the remote is private, and `docs/archive/AUTONOMOUS_RUN_REPORT.md` states what
  was achieved and what is not verified.

## Definition of "not verified"

If a check could not run in this environment (no GPU, no sound device, no display), the
status is `NOT VERIFIED`, never `PASS`. The reason and the exact command a human should run
are written into the report.

## Never done

- A test harness that mocks the thing under test and then declares success.
- A visual or UX claim made without a screenshot in `reports/`.
- A status of `COMPLETE` on a requirement whose verification method did not execute.
