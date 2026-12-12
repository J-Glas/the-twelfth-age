# Marathon backlog — gameplay depth and replayability (OpenCode track)

Started 2026-12-10 from the autonomous continuation mandate. One line per work
package; a package is DONE only when its verification ran in this clone and its
READY manifest exists. Statuses: `pending`, `in_progress`, `done`, `blocked`,
`declined`.

Baseline: production `C:/Users/jensg/agentic-coding/age-evolution` at `efffda7`
(fetched read-only as `origin/master`). My repo's `game/` stays at the old
baseline `bea50b0`; production's current tree is measured in a git worktree
under `.scratch/` (gitignored, reproducible from the fetched objects).

Ownership: gameplay research, numerical balancing, opponent strategy candidates
and scenario development are this track's lane (mission §2). UI, art, audio and
release engineering stay with Vibe/Codex/Antigravity. Nothing is pushed; the
remote points into the production working tree.

| ID | Mission priority | Package | Verification | Status |
|---|---|---|---|---|
| MB-00 | — | Recovery: read DEV_STATE/BACKLOG/handovers, fetch efffda7, prove the headless instrument in a worktree | worktree + one green production suite run | done |
| MB-01 | 0 | Re-baseline the playtesting lab against efffda7: pin the snapshot, model the shipped AI policy as it is now, re-run every suite, publish a per-finding CLOSED/OPEN/CHANGED verdict table | `run_lab.py --suite all` on the new pin + reproduction report | done — `REBASELINE_efffda7.md`, 3 tripwires promoted, PT-R07 added; calibration matches the game 5/5 seeds |
| MB-02 | 0 | READY manifest + cherry-pick instructions for the unreceived playtesting commits, aligned with production's D63/D69 adoption verdicts; integration ledger so no session re-derives what production took | manifest review + `git cat-file` proof per commit | done — `READY/2026-12-10-playtesting-lab.md` names six commits (production's T-M03 undercounted: the lab core was never named) + `READY/INTEGRATION_LEDGER.md` |
| MB-03 | 1 | Opponent policy profiles (aggressive/defensive/economic/adaptive/balanced) as data + a small GDScript candidate patch against efffda7, measured both in the simulator and game-side over seeds: distinguishable openings/compositions, no profile >65% decided vs the balanced pool, adaptive counters repeated compositions, decisions explainable and bounded | simulator personality matrix + game headless policy matrix + READY manifest | done with one measured limitation — `candidates/ai-personalities/README.md`: the opening is contested (shipped concedes 68.5 s game-side, every profile holds 467-560 s), all pairs distinguishable, backward-compat bit-identical; the 65% pool bar is NOT met under a fair endgame (aggressive 67-78%) because the era-0 rush dominates the current rules — stated as a rules-level finding with candidate levers, not hidden |
| MB-04 | 1 | Game-side match matrix instrument (the thing production says it lacks): seeded N-match harness driving two policies through the real `step()`, JSON output — delivered as a patch + harness, evidence for MB-03/05/06 | harness reproduces a known result (champion vs shipped AI) inside tolerance | done — `candidates/ai-personalities/files/game/tests/policy_matrix.gd`: reproduces the rush exploit game-side (68.5 s vs the lab's 61.7 s simulator-side), compat checks prove patch inertness, decision telemetry per profile |
| MB-05 | 4 | Difficulty tiers as policy quality (mistake chance, reaction interval, adaptation rate — no economy cheats), measured ladders: early-game survival, win-rate progression vs a fixed reference strategy set | simulator + game matrix over tiers | in_progress — `tools/difficulty_ladder.py` written and corrected this session: it originally counted the *reference's* wins (reference on the player side) while its bars are stated in tier wins, which inverts the monotonic ladder check, and it had no "every tier is a game" decided check; both fixed (tier now plays the player side, draws are counted and gated). The run itself is pending: the PowerShell reinstall removed the shell (`pwsh` absent from the old path; Store/MSIX alias present; OpenCode service restart awaited). The corrected tool has never executed — no ladder result exists yet. |
| MB-06 | 2 | Ranged viability: kiting/keep-distance behaviour candidate for ranged units (production names it the real fix and out of scope for a data-only task), gated by data, measured with the duel matrix before/after + mono/archetype ladders | duel matrix delta + lab ladders + READY manifest | in_progress — `candidates/ranged-kiting/` is drafted complete (README naming its one intentional red gate REQ-G03, patches 0001/0002, evidence: baseline + kiting-on matrices and the 40-check duel suite log with the named single FAIL). This session verified integrity by reading: the evidence format matches `compare_matrices.py`, the suite log is sha256-stamped, and the patch context matches the current production tree (`_unit_think` early-return + cooldown check, balance.json neutral-multiplier block). Still owed before READY: re-apply in a scratch worktree, re-run the duel suite, run `compare_matrices.py` over the evidence pair, commit the package together with the two ai-personalities tools it references (untracked: `compare_matrices.py`, `set_json_flag.py`). Blocked on the same shell. The mono/archetype ladder half of the verification is honestly declined in the README (the simulator twin does not model kiting; inventing a model result is refused). |
| MB-07 | 2 | Counter-web candidate: non-neutral multiplier(s) proposed ONLY where the duel matrix shows a structural hole (prehistoric_ranged 0/22), in production's own required format: duel before, duel after, both in reports | duel suite before/after in scratch + evidence report | pending |
| MB-08 | 3 | Scenario contract: data-driven `scenarios.json` + minimal loader candidate (starting supplies/era/base-health asymmetry, income, time limit, roster subset, opponent profile+difficulty), 8 scenarios (survival, limited resources, aggressive opponent, era encounter, asymmetric start, economy challenge, composition puzzle, difficulty ladder) | headless scenario harness: each scenario is winnable and losable as designed, deterministic replays | pending |
| MB-09 | 5 | Discovery extensions: adaptation probe (repeated-strategy response), scenario-config fuzz, duration-tail check on attrition, determinism replay across scenario patches; findings become tripwires | new lab suites + regression tests | pending |
| MB-10 | — | Turret-spam re-measure on the new baseline (archetype matrix game-side; production never measured PvP), candidate cap/cost only if still dominant | archetype matrix + verdict | done by the re-baseline — turret_spam no longer sweeps the archetype matrix (6 of 14 cells, PT-R05 promoted to a guard); the pool dominance that remains is the era-0 rush, named honestly in the MB-03 manifest's limitation section |
| MB-11 | — | Era-advance base reinforcement (Devin's finding): `advance_era` overwrites the pool with the era's flat value, discarding purchased reinforcement above it | reproduce + reach analysis + probe + candidate only if justified, deduplicated against Devin Gameplay | in_progress — reproduced by direct read of the current production master (`de64179`): `battle.gd::advance_era` sets `base.max_health = new_max` (flat 1500/2100/2800/3600/4600) and clamps health down, while `upgrade_base` adds 15 % of max per purchase, so 3+ purchases in one era lose pool (era 0, three purchases: 2281 -> 2100, ~230 supplies erased; era 3: 887.9 pool). No shipped policy reaches it (inline AI buys no upgrades, profiles cap at two, which the flat value tops up for free), no committed test covers purchases-then-advance, and `balance.json`'s own contract says reinforcement sits "on top of" era health — a defect, not tuning. Drafted: `candidates/era-pool-floor/` (floor patch, `era_pool_probe.gd`, README with the full verification checklist) plus the simulator twin option `SimulationConfig.era_pool_floor` (default False = shipped overwrite) with three unit tests. READY only after the checklist runs (probe before/after, suites green, hunk cross-check at efffda7 and current master, dedup against `origin/devin-pilot/gameplay` be23aa5). |

Sequencing note: MB-01 gates everything (its verdict table decides which of
MB-06/07/10 are still real). MB-04 gates MB-03/05/08's game-side evidence.
Pause rule from the mission: a task blocked by ownership moves to `declined`
with the reason recorded, and the next independent task starts.

Execution resume order after the shell returns (PowerShell reinstall session,
2026-12-10; `pwsh` absent from the old path, Store/MSIX alias present, OpenCode
service restart awaited): 1. `git status`, confirm HEAD `b19064a`, then the
ranged-kiting re-verification — re-apply both patches in a production worktree,
flip `combat.kiting_enabled`, run the `duel` suite, `compare_matrices.py` over
the evidence pair (expect 10 flips and the one named REQ-G03 FAIL). 2. Run
`research/opencode/playtesting/tools/difficulty_ladder.py` (first execution
ever; expect the three stated bars and `results/difficulty_ladder.json`).
3. The era-pool-floor checklist in `candidates/era-pool-floor/README.md`:
probe unpatched, apply, probe patched, `smoke`+`sim`+`duel`+`balance` green,
hunk cross-check at both baselines, dedup read of `origin/devin-pilot/gameplay`
in the Devin pilot. 4. Simulator unit tests
(`python -m unittest discover -s research/opencode/simulator/tests`) for the
`era_pool_floor` twin. 5. Commit at the milestone: the ranged-kiting package,
the two ai-personalities tools, the ladder tool, the era-pool-floor draft, the
simulator twin change and this backlog; then update the affected rows to their
verified status.
