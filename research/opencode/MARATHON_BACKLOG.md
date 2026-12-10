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
| MB-05 | 4 | Difficulty tiers as policy quality (mistake chance, reaction interval, adaptation rate — no economy cheats), measured ladders: early-game survival, win-rate progression vs a fixed reference strategy set | simulator + game matrix over tiers | pending — the tempo knobs (mistake_chance, think/hesitation multipliers) shipped in ai.json as data; the measured tier ladder is the next package |
| MB-06 | 2 | Ranged viability: kiting/keep-distance behaviour candidate for ranged units (production names it the real fix and out of scope for a data-only task), gated by data, measured with the duel matrix before/after + mono/archetype ladders | duel matrix delta + lab ladders + READY manifest | pending |
| MB-07 | 2 | Counter-web candidate: non-neutral multiplier(s) proposed ONLY where the duel matrix shows a structural hole (prehistoric_ranged 0/22), in production's own required format: duel before, duel after, both in reports | duel suite before/after in scratch + evidence report | pending |
| MB-08 | 3 | Scenario contract: data-driven `scenarios.json` + minimal loader candidate (starting supplies/era/base-health asymmetry, income, time limit, roster subset, opponent profile+difficulty), 8 scenarios (survival, limited resources, aggressive opponent, era encounter, asymmetric start, economy challenge, composition puzzle, difficulty ladder) | headless scenario harness: each scenario is winnable and losable as designed, deterministic replays | pending |
| MB-09 | 5 | Discovery extensions: adaptation probe (repeated-strategy response), scenario-config fuzz, duration-tail check on attrition, determinism replay across scenario patches; findings become tripwires | new lab suites + regression tests | pending |
| MB-10 | — | Turret-spam re-measure on the new baseline (archetype matrix game-side; production never measured PvP), candidate cap/cost only if still dominant | archetype matrix + verdict | done by the re-baseline — turret_spam no longer sweeps the archetype matrix (6 of 14 cells, PT-R05 promoted to a guard); the pool dominance that remains is the era-0 rush, named honestly in the MB-03 manifest's limitation section |

Sequencing note: MB-01 gates everything (its verdict table decides which of
MB-06/07/10 are still real). MB-04 gates MB-03/05/08's game-side evidence.
Pause rule from the mission: a task blocked by ownership moves to `declined`
with the reason recorded, and the next independent task starts.
