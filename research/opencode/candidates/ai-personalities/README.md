# READY — opponent policy profiles + the game-side match matrix (Priority 1)

Status: **READY with one measured limitation, stated below.** Written
2026-12-10 by the OpenCode track. Baseline: production `efffda7`. Consumer:
Mistral Vibe, production repository, under its own gates.

## The verified problem this answers

The re-baselined playtesting lab (`../../playtesting/REBASELINE_efffda7.md`)
measured, against the game as it ships:

- 100 % of 90 sampled spending strategies beat the shipped AI; the champion
  melee rush ends the match at **61.7 s** (game-side: **68.5 s**, reproduced
  in `evidence/policy_matrix_game_seeds3.json`, rush vs `shipped`).
- The shipped policy banks the era cost the moment the experience gate is
  met, freezing purchases for ~44 s (220 supplies at 5/s), which is why any
  side that keeps spending rolls over it.
- Production's own suite proves nothing about opponent strategy: nothing in
  the project plays two AI policies against each other over many seeds
  (their words, `reports/BASE_DEFENCE_T-H09.md` §6).

## What this package delivers

| File | Kind | What it is |
|---|---|---|
| `files/game/data/ai.json` | new data | Six profiles: `shipped` (the current policy, parameter for parameter) + `aggressive`, `defensive`, `economic`, `adaptive`, `balanced`. Every number is data; the game falls back to the shipped inline policy when the file or a row is missing |
| `files/game/scripts/ai_policy.gd` | new script | One utility loop over the profile row: scored purchases (with counter-selection against the observed enemy mix, measured as an exchange rate), army-gated era fund, sliding-window pressure (base damage, not army counts), patience for the counter body, era catch-up, fortification purchases, tempo multipliers. Bounded O(roster + bodies) per think tick; every decision records a reason string |
| `files/game/tests/policy_matrix.gd` | new test | The game-side match matrix production lacks: compat checks, the scripted-rush table, behaviour rows with decision telemetry, the profile-vs-profile pool, JSON summary |
| `files/game/tests/attrition_tie_probe.gd` | new test | PT-R07 evidence probe: which side's base falls when attrition meets an exact tie |
| `patches/0001-battle-gd-profile-hook.patch` | patch | `battle.gd`: profile hook in `setup()`/`_tick_ai()` + `_policy_for` fallback + restart profile preservation. The shipped path is untouched when no profile is selected |
| `patches/0002-game-data-ai-json.patch` | patch | `game_data.gd`: load `ai.json` non-fatally beside palette/visuals |
| `patches/0003-battle-gd-attrition-tie.patch` | patch | **Independent candidate**: the PT-R07 attrition tie fix (an exact tie resolves on a seeded coin flip instead of the player side) |
| `evidence/` | evidence | The game-side matrix JSON (seeds 1-3), the simulator matrix (seeds 1-8, both tie rules), and the re-baseline report |
| `tools/` | tools | The simulator twin (`../../simulator/age_sim/policy_profiles.py`), the matrix runners, log extraction helpers |

`ai_policy.gd` is a line-for-line twin of
`research/opencode/simulator/age_sim/policy_profiles.py` — the same profile
schema, decision order and formulas — so a measurement in the cheap simulator
and a measurement in the game are readings of the same policy. The calibration
holds: game rush table vs simulator (shipped concedes 68.5 s vs 61 s;
defensive/economic grind to ~558 s vs 558 s; adaptive/balanced ~503 s vs 503 s
— the same per-profile pattern in both engines).

## Measured results (game-side unless stated)

**1. The opening is contested.** The scripted melee rush destroys the shipped
AI's base at 68.5 s (3/3). Against every profile in this package the same rush
cannot finish: `aggressive` holds it to 560 s and wins 3/3; the banking
profiles hold to 467-558 s. The 61-second concession is gone; the guard check
`PT-R01 ... contests the opening past 300 s` passes for all five profiles.

**2. The profiles are distinguishable** (all 10 pairwise checks pass):

| profile | first era | turrets | identity |
|---|---|---|---|
| shipped | 53.3 s | 0 | the reference: banks at the XP gate, concedes the opening |
| aggressive | never | 0 | era-0 brawler: 45 trains, no fund, no defence |
| defensive | 38.3 s | 1 | turrets from 45 s, base reinforced, banks behind a line |
| economic | 45.0 s | 0 | thinnest line, everything into the era race |
| adaptive | 38.4 s | 2 | counter-selection + patience + mixed line (buys spearmen against a club rush in the simulator, 38-47 per match) |
| balanced | 38.3 s | 0 | the scored-line reference banker |

**3. Explainable and lightweight.** Every decision records a reason
(`train X`, `turret`, `advance era`, `wait for X`, `under fire: fund cut`) and
the harness dumps the decision histogram per profile. One pass per think tick
over ≤ 12 roster rows + living bodies; the sim suite's perf numbers are
unchanged by the patch (85 checks PASS, mean step 0.56 ms at the cap).

**4. Backward compatibility.** With no profile selected, the patched tree
plays bit-identically to `efffda7`: the full `sim` suite passes with the same
decision rows (414.77-425.22 s, same winners), and the harness's compat checks
prove the named `shipped` profile equals the default and a missing row falls
back safely.

**5. PT-R07 (patch 0003, independent).** With both sides passive and both
bases untouched, the unpatched game drops the **player-side base on 12/12
seeds**; with the patch it is a seeded 4/8 split over 12 seeds, deterministic
per seed. The production `sim` suite stays green with the patch (85 checks;
the one seed that changed was an exact-tie outcome, which is the point). This
fix is a prerequisite for any *fair* pool measurement: under the shipped rule
the pool matrix counts lane-position coin flips as wins.

## The measured limitation, stated honestly

Under a fair endgame the **pool fairness bar (no profile above 65 % of
decided wins, from the old T-020 acceptance) is not met**: `aggressive` wins
8/12 (67 %) game-side and 25/32 (78 %) simulator-side against the other
profiles. This is not a tuning bug in the profiles — it is the measured shape
of the current rules:

- Era costs (220/420/700/1100) against era-0 income (5/s) make advancing and
  contesting **mutually exclusive**: banking requires a ~44 s purchasing
  freeze, and a side that keeps spending can never bank at all.
- A committed era-0 rush keeps its base pristine (its wall contests everything
  at mid-lane) while grinding fortified bases down by continuous pressure
  (defensive's base: 99 % at 120 s, 39 % at 240 s in the simulator), so the
  attrition endgame and every tie rule favour it.
- There is no finisher: knights win the field war but cannot crack a base
  defended by the guard plus a replaced-club stream — the old handoff's siege
  unit (T-012) is the missing role, and counter-selection cannot be *afforded*
  under rush pressure without the patience rule this package adds.

The simulator also measured candidate levers for production's own decision
(each is a rules change, deliberately **not** shipped in this package):
`attrition_siege_scaling` (field presence converts into attrition pressure:
defensive/economic hold the rush 0/8 instead of 8/8, but the wins bluntly
arrive as time-limit decisions), a purchasable repair (the upgrade heal
already exists in data; a dedicated repair row was measured in the old
`depth_v1` candidates), bounty catch-up for the side behind, and the siege
unit. Adopting any of them is a balance decision with its own before/after
run; this package supplies the instrument (`policy_matrix.gd` +
`profile_matrix.py`) to make that run.

## Integration instructions

```powershell
# from the production repository root, at efffda7 or later:
git apply research/opencode/candidates/ai-personalities/patches/0002-game-data-ai-json.patch
git apply research/opencode/candidates/ai-personalities/patches/0001-battle-gd-profile-hook.patch
# new files, no patch needed:
copy research/opencode/candidates/ai-personalities/files/game/data/ai.json game/data/
copy research/opencode/candidates/ai-personalities/files/game/scripts/ai_policy.gd game/scripts/
copy research/opencode/candidates/ai-personalities/files/game/tests/policy_matrix.gd game/tests/
copy research/opencode/candidates/ai-personalities/files/game/tests/attrition_tie_probe.gd game/tests/

tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game --import
tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game `
  --script res://tests/match_sim.gd -- --seed=12345        # regression: must be bit-identical
tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game `
  --script res://tests/policy_matrix.gd -- --seeds=3 --quick   # rush + behaviour evidence

# optionally, the PT-R07 fix as its own change:
git apply research/opencode/candidates/ai-personalities/patches/0003-battle-gd-attrition-tie.patch
tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game `
  --script res://tests/attrition_tie_probe.gd -- --seeds=12
```

Registration in `tests/run_suites.ps1` is production's call (the matrix takes
~10-20 minutes at seeds=3): suggested as a named suite `policy_matrix`,
deliberately **not** in `all`, exactly as `base_defence` was added. The
profile selection itself needs no UI to be useful: `setup({"enemy_profile":
X})` is enough for headless runs and any future menu wiring is a UI task
(Codex/production lane).

## Rollback

Every change is additive: delete `game/data/ai.json`,
`game/scripts/ai_policy.gd`, `game/tests/policy_matrix.gd`,
`game/tests/attrition_tie_probe.gd` and revert the two (or three) patched
files. With no profile selected the patches are inert — the inline shipped
policy runs unchanged — so rollback order does not matter.

## Known limitations

- The 65 % pool bar is not met under a fair endgame (see above); the failure
  is reported by the harness itself, not hidden.
- The game-side matrix ran 3 seeds per cell (runtime); the simulator matrix
  (8 seeds) is the finer instrument. Both agree on the shape.
- No UI for profile selection; headless-only as delivered.
- The simulator twin runs at dt=0.1 with a simplified projectile model; the
  standing calibration check is `tools/calibrate_mirror.py` plus the rush
  table comparison above.
- Nothing here is a human playtest. The profiles change what the opponent
  does; whether each one is *fun* to fight is unmeasured.
