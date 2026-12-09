# AUTONOMOUS RUN REPORT — Age Evolution

Run date: 2026-12-09. This report covers the initial development run: establishing the
persistent plan, building the autonomous controller, and taking the project from "asset
production research" to a playable prototype.

Everything below states what was verified and how. Where a claim could not be verified, it
says so.

## Result in one line

The game is playable: a complete side-view match across five eras with an economy, turrets,
base upgrades, an enemy AI, victory, defeat and restart, backed by 815 deterministic checks.
The autonomous controller exists, and it completed a real end-to-end cycle during this run
(bounded session → verification → commit → verified push).

## What was verified

`powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite all`

| Suite | Checks | Result | What it covers |
|---|---|---|---|
| balance | 230 | PASS | era ladder, roster reachability, unit distinctness, supply cap vs era cost, no tuned number hiding in a script |
| assets | 435 | PASS | the synced art tree matches its source, review status is derived not authored, both teams present, audio position |
| smoke | 104 | PASS | data loads, both scenes instantiate, five animation cycles per unit and team, placeholder fallback, HUD text, combat feedback, team identity |
| sim | 46 | PASS | trickle and cap, cost and refusal, population cap, movement, melee, ranged, death and removal, pause, era advancement, base upgrade, turret, restart, victory, defeat, AI defeats a passive player, a full match terminates |
| export | 1 | **BLOCKED** | the Windows build cannot exist: the Godot export templates are not installed |

815 checks pass. The one BLOCKED suite is a missing external prerequisite, not a pass and not
a code failure — see "Blocked" below.

Evidence that is not a test: `reports/menu_screenshot.png` and
`reports/gameplay_screenshot.png` are rendered frames from the real scene (6:40 into an
AI-vs-AI match, both sides in the Futuristic Age, twelve units each). They were captured
because two defects in this build were invisible in code review and obvious in the frame.

## Milestones

| Milestone | State | Note |
|---|---|---|
| A — Core gameplay | **done** | menu, battlefield, spawning, movement, melee, ranged, death, AI, victory, defeat, restart, pause |
| B — Economy and progression | **done** | trickle, cap, costs, recruitment, experience, five eras, base upgrade, turrets, balance in JSON |
| C — Visual integration | **done** | 576 frames synced from the pipeline, 20/60 cycles ACCEPTED and 40 marked PROVISIONAL, accessible team identity |
| D — Content and polish | **in progress** | feedback verified, HUD readable, AI banks for an era; three tasks remain open in the backlog |
| E — Playable build | **blocked** | export templates missing; headless match simulation (REQ-E03) is done |
| F — Controller | **done** | deadline, lock, verification gate, status, persistence, no-paid-API guard |

Requirement counts at the end of the run: 39 of 42 verified (TEST_VERIFIED or
RUNTIME_VERIFIED), 2 BLOCKED on the export templates, 1 open.

## The controller

`.\develop.ps1 -Hours 4` runs bounded Vibe sessions against `docs/BACKLOG.json` until a real
`time.monotonic()` deadline (five minutes reserved for final tests, commit and cleanup).
Each session gets:

- a compact, task-specific brief naming the task, its requirements, its verification suites
  and the rules it may not break;
- a fresh process with `--time-limit`, `--max-turns`, `--max-tokens` and `--max-price 0`, so
  an overrun is stopped by the CLI and a paid model fails closed;
- no authority to commit and no authority to edit its own status file.

The controller then runs the task's suites itself. Green → it commits only the changed paths
after a secret scan and updates the state. Red → it reverts the working tree, increments the
attempt counter and moves on; three attempts block the task. One controller at a time, by an
exclusive pid lock that reclaims a dead holder. Stagnation (three sessions without a green
suite or a commit) ends the run.

Observed during this run, `.\develop.ps1 -Status`:

```
[BLUE MILESTONE] D  |  current task T-D02
[BLUE TASKS] 37/42 done  |  [BLUE REQUIREMENTS] 40/42 verified
[BLUE TOKENS] total 2143069  |  cost $0.0000
smoke PASS, sim PASS, balance PASS, assets PASS, export BLOCKED
[ORANGE BLOCKER] EX-1: export templates not installed
```

Every indicator carries a word next to its colour, so nothing depends on colour alone.

### The two smoke runs, honestly

The first smoke run failed and that failure is the useful part:

- `--max-tokens 1400000` was below the cached input a file-reading session accumulates. The
  session stopped after 24 steps having edited `battle.gd` into a parse error.
- The controller read `usage.total`, which the CLI does not write, so every session was
  recorded as zero tokens.
- A session stopped by a limit was classed as a failure, so complete work would have been
  thrown away.
- A failed session left its half-finished edits in the working tree, and a session could
  edit `docs/DEV_STATE.json` — the record it is judged by.

All four are fixed. The second run completed the whole cycle: 175 s, 2 143 069 tokens,
**$0.0000**, suites green, committed, pushed, remote head verified. The session added a real
combat-feedback test (15 new checks) and a hit-flash to `battle.gd`.

## Two defects the frame caught and the code did not

1. **The supply cap (900) sat below the cost of the last era (1100).** Era five was
   unreachable, and because the AI banked toward an unaffordable era it stopped buying units
   entirely and the economy died. `tests/balance_check.py` now checks that the cap leaves
   room above the most expensive era.
2. **The recruitment row ran off the right edge** once a second era's units unlocked. It is a
   wrapping container now, with a short `~` marker for provisional art instead of a phrase on
   every button.

## Blocked

**EX-1 — Windows export templates.** `game/export_presets.cfg`, `scripts/export_windows.ps1`
and `scripts/verify_export.ps1` are in place and correct, but Godot 4.7.2's export templates
are not installed on this machine and this project does not download toolchain artefacts on
its own initiative. The suite reports `BLOCKED` (exit 3), which is distinct from `PASS` and
from `FAIL`.

To clear it:

```powershell
# once: unzip Godot_v4.7.2-stable_export_templates.tpz into
#   %APPDATA%\Godot\export_templates\4.7.2.stable\
powershell -ExecutionPolicy Bypass -File scripts/export_windows.ps1
powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite export
```

REQ-E01 and REQ-E02 stay BLOCKED until then. **No Windows executable exists.** The
`develop.ps1 -Status` build line says `none (see blocker EX-1)`.

## Preserved owner actions (not attempted)

- The Kopia backup password entry and the repository lifecycle registration. The push hook
  reported: *"age-evolution is not in the repository registry; no publication policy
  applies"*. The project is not registered; that is an owner action.
- The pending full Kopia backup and the clean-machine bootstrap validation are **not** done
  and are not claimed.
- The human visual verdict for the 40 provisional unit cycles in
  `reports/human_acceptance_phase03.json`.

## Decisions taken without asking

Recorded as D46–D55 in `docs/DECISIONS.md`, with the measurement or the failure behind each.
The ones that changed the shape of the work:

- One battle scene driven by JSON, with the node tree built in GDScript; `.tscn` stays
  minimal because hand-authored scene text fails opaquely.
- `step(delta)` is the simulation and `_process` only calls it, so the headless suites run
  the code the player runs.
- Art enters the game only through `scripts/sync_game_assets.py`, which derives ACCEPTED vs
  PROVISIONAL from the human acceptance record. Seven unreviewed units are used as
  explicitly provisional art; nothing in the build is called approved.
- The controller commits, the session does not. That split is what makes the verification
  independent of the worker.
- Commits carry the first-party identity only, with no AI co-author trailer: the user's
  global rules require first-party identity exclusively and the pre-commit gate enforces it
  fail-closed. The gate passed on every commit (`verdict: OK`).

## What to do next

```powershell
.\develop.ps1 -Status                 # where the project is
.\develop.ps1 -Hours 4                # continue autonomously for four hours
.\develop.ps1 -Hours 48 -UntilComplete
```

Open backlog work the controller will pick up: T-D06 (verify the victory overlay), T-D07
(measure and record a performance baseline), T-D08 (check that every era's roster is
affordable inside its own era), then T-E01/E02 once the templates exist.

## Nothing here was faked

- No test threshold was lowered. Two checks were *added* because a real defect slipped
  through: the supply cap versus the era cost, and a floor on the number of checks a suite
  must execute so a suite that dies on a script error cannot report PASS.
- No asset is described as approved. 40 of 60 cycles are provisional.
- No executable is claimed.
- The one visual claim in this report points at a PNG in `reports/`.

---

# Second run — export cleared, Alpha 0.1 opened

Run date: 2026-12-09 (continuation). Scope: resolve the Windows export blocker with real
evidence, then move the controller from prototype completion to Alpha 0.1 and let it work.

## The export is done, and it was verified by running it

`REQ-E01`, `REQ-E02` and `REQ-E04` are `RUNTIME_VERIFIED`. Blocker EX-1 is cleared.

| What | Evidence |
|---|---|
| A Windows release build exists | `game/export/windows/AgeEvolution.exe`, 110.4 MB, PCK embedded, engine 4.7.2.stable |
| It starts without the editor | headless self-test and a real windowed start; `reports/export_build_screenshot.png` |
| It plays a complete match | 600.02 s simulated to a decision, both sides reached era 4, 176 units trained |
| It restarts | restart restored the clock, the bases and an empty field |
| The process is repeatable | `scripts/export_windows.ps1` from a clean checkout; `tests/run_suites.ps1 -Suite export` returns PASS 14 checks |

The templates are project-local (203 MB of `windows_x86_64` only, in
`tools/godot/export_templates/4.7.2/`) and nothing was installed into the user profile, so the
isolated architecture is unchanged.

**How the build proves itself.** `game/tests/` is excluded from the export on purpose, which
meant "the export succeeded" previously meant only that a file had been written. The game now
carries `game/scripts/selftest.gd`: launched with `--selftest` it plays a real match through the
shipped `Battle.step()`, checks the roster and all five animation cycles exist inside the pack,
plays to a decision, restarts, and writes a JSON verdict. `scripts/verify_export.ps1` runs two
stages — headless for correctness, then a windowed start for the renderer, because headless
never touches the Compatibility renderer and a broken one would pass a headless-only check.

**One integrity gap, stated rather than hidden.** The fetch script checks the archive against
the release's `SHA512-SUMS.txt`, but on the first run that step failed (`Get-FileHash` was not
available in this PowerShell host) and the archive had already been removed by the time the
failure surfaced. The evidence for this pack is therefore the exact byte size — 1,281,349,702,
matching the release server — plus the engine accepting it, **not a verified digest**. The
script now uses `certutil` and verifies before deleting, so a re-run does establish it.

Three defects were found by failing, not by reading: a BOM from `Set-Content -Encoding UTF8`
that made Godot reject the preset; Godot's config parser treating a backslash in a quoted value
as an escape, so a Windows template path broke the file; and the new self-test naming a unit id,
which `tests/balance_check.py` rejects by design — the check was right, so the self-test changed.

## Alpha 0.1 is defined and the controller is working it

Alpha is scoped to depth on what exists: no new era, no campaign, no audio, no tech tree.
Ten requirements, six of which are numbers a harness produces — deterministic replay with a
committed golden fingerprint (`REQ-G01`, `REQ-G08`), a 144-pairing duel matrix (`REQ-G02`),
dominance and counter checks derived from it (`REQ-G03`, `REQ-G04`), attack-animation duration
matched to the attack rate (`REQ-G05`), depth ordering (`REQ-G06`), a step-time budget
(`REQ-G07`), an era roster that offers a choice (`REQ-G10`), and an adoption rule for external
deliverables (`REQ-G09`).

Three sessions ran autonomously, each verified by the suites before its commit, each at
**$0.0000**:

| Session | Task | Result | Cost |
|---|---|---|---|
| 1 | T-D06 verify the victory/defeat overlay | smoke 104 → PASS | $0.0000, 2.1 M tokens |
| 2 | T-D07 measure a full-population step | baseline recorded: mean 0.50 ms, p95 0.82 ms at 24 units | $0.0000, 2.1 M tokens |
| 3 | T-D08 every era's roster is affordable | balance +43 lines, PASS | $0.0000, 0.8 M tokens |

Milestone D closed. What remains open is exactly the Alpha set, `T-G01`-`T-G09`.

Two records needed correcting afterwards, and that is recorded rather than tidied away:
`T-D07` had been mapped to `REQ-D04` (AI strength, already verified by `T-A09`) when what it
actually produced is perf material for `REQ-G07`; and `T-G06` was going to build a second
performance harness, so it now adds the *gate* that judges the recorded baseline instead. A
duplicated harness is worse than none, and a stale baseline on a changed population cap is
worse than both — `T-G06` fails loudly on that.

## The OpenCode deliverables

Not available at the time of this run: no branch, no worktree, no file, and nothing outside
`tools/` matching the name. `T-G09` holds the adoption rule so the work is not re-litigated when
they arrive: it must compile, every suite must pass, it must not overwrite verified work, and no
asset may reach `game/` by hand. A rejection gets written into `docs/DECISIONS.md` with its
reason.

## Where it stands

- Suites: balance 230, assets 435, smoke 124, sim 50, export 14 — **853 checks, no failures**.
  `duel` and `perf` report BLOCKED because their harnesses do not exist yet; BLOCKED is named,
  visible and never counted as verified.
- 42 of 51 tasks done, 42 of 52 requirements verified.
- Acceptance records untouched: still 20 of 60 unit cycles human-accepted, 40 provisional.
- Nothing published; the repository is private; every push was verified against the remote.

Continue with:

```powershell
.\develop.ps1 -Status
.\develop.ps1 -Hours 4
```
