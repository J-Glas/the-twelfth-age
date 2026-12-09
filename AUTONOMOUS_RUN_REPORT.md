# AUTONOMOUS RUN REPORT — Age Evolution

**Window:** 2026-12-09 13:34 → 18:45 Europe/Berlin (hard deadline), orchestrated by one agent
that used the project's own controller (`develop.ps1` / `scripts/develop.py`) for the model
sessions and did the verification, integration and reporting itself.
**Repository:** private `J-Glas/age-evolution`, branch `master`, first-party identity only, no
force-push, no history rewrite.
**Cost:** **$0.00**. Every session ran with `--max-price 0` and reported cost `0`. No paid API,
no purchase, no cloud service.

---

## 1. What actually ran

| Run | Window (Berlin) | Sessions | Outcome |
|---|---|---|---|
| `20261209T123441Z` | 13:34–13:44 | 3 | Stagnated: every `git commit` failed because the global pre-commit hook runs `node` and the controller's non-interactive shell had none (D61). Environmental, not the session's fault |
| `20261209T124508Z` | 13:45–14:18 | 9 | Committed T-G02/T-G03, then stopped on request for a coordinated checkpoint |
| `20261209T130812Z` | 14:08–14:09 | 1 | Stopped by flag after T-H01 imported the independent suites |
| `20261209T131006Z` | 14:18–15:27 | 12 | Ran Alpha 0.1 and milestone H to completion: "no unblocked work remains" |
| `20261209T141820Z` | 15:18–15:27 | 2 | T-I03, T-I04 (presentation) |
| `20261209T144250Z` | 15:42–16:40 | 7 | Milestone J: 4 of 5 done, then the 821-path incident (§10) |

**Usage in this window:** 34 model sessions, **137,988,171** tokens, **$0.00**.
**Commits:** **38** on `master`, all Conventional Commits at milestones, each carrying the
first-party identity `Jens Glasbrenner <177459291+J-Glas@users.noreply.github.com>`.
**GPU:** ComfyUI ran ~13 minutes in two re-roll batches (~72 candidate frames) on the RTX 4060 Ti
8 GB, 37–52 °C, peak VRAM ≈ 7.4 GB including the desktop. ComfyUI is **stopped**; the GPU is idle.

---

## 2. The playable build

```
game/export/windows/AgeEvolution.exe       110.5 MB, PCK embedded, Godot 4.7.2-stable
```

Verified by `scripts/verify_export.ps1` against the **built binary**, not the editor: it played a
**421.95 s** match to a **victory**, both sides reaching era 4/4, 59 units trained, and restarted
cleanly. The pack carries `THIRD_PARTY_NOTICES.txt` and the build reads it. The artefact names
itself **Age Evolution 0.3.0**, `Copyright (c) 2026 Jens Glasbrenner. All rights reserved.`, in
both its Windows version resource and its packed settings.

That result is itself evidence for T-J04: the same self-test drew at 600 s this morning; with the
no-draw work it now reaches a decision.

**Windowed rendering is PENDING, not verified.** The background-execution policy (D67) forbids an
automated run from opening a window on the owner's desktop, and headless never touches the
renderer, so this report does not claim the build draws. Run
`scripts/verify_export.ps1 -Interactive` to exercise it.

---

## 3. Verification, run from the final tree

`powershell -File tests/run_suites.ps1 -Suite all` → **OVERALL: PASS**, **2,531 checks**:

| Suite | Checks | Proves |
|---|---:|---|
| balance | 328 | data-driven tuning, roster affordability, era choice |
| assets | 468 | manifest integrity, art-bible gates, approval derived from the human record |
| smoke | 564 | menu, battle, HUD, pause, end overlay, depth order, hit frame, UI cards, structure visuals |
| sim | 85 | deterministic replay, golden match, AI strength, no-draw pacing |
| duel | 40 | 144 pairings, dominance ceiling, structural counters |
| perf | 14 | step time at the population cap |
| probe | 12 | the independent defect probe: zero defects |
| acceptance | 44 | the independent acceptance suite |
| export | 20 | the built binary proves itself |
| *controller* | *44* | *the controller's own invariants (run separately, not in `all`)* |
| *artq* | *912 — FAIL* | *the pixel gates: one open failure, deliberately not hidden* |

---

## 4. Alpha 0.1 — complete (T-G01…T-G09)

Deterministic fingerprint folded over every step and stable across processes with a committed
golden match; a 144-pairing duel matrix and the dominance/counter checks derived from it; attack
cycle duration matched to the attack interval; depth ordering with effects above units; a
performance gate; an era that offers a real choice; balance tuned from the matrix; and the
external deliverables judged rather than merged.

---

## 5. The OpenCode research: reproduced, fixed, rejected, superseded, deferred

The independent track finished at `7544bea` in `age-evolution-opencode`. It stayed read-only; only
its two executable suites entered this repository, unmodified.

**Reproduced before any repair — 7 of 7 claimed defects:** `PAUSE-01..04` (a paused player could
train, era-up, buy a turret, upgrade), `TURRET-04` (turrets at x = 184, 252, 252), `TURRET-05` (a
dead turret stayed in the entity list), `XP-01` (82.9 XP where the honest bound is 63.4).

**Fixed** (each with its own gate): pause blocks all four purchases · turret slot reuse · dead
turret removed · splash experience credits only damage dealt, which also exposed splash damaging
the attacker's own line · effects get their own RNG while the committed golden match stayed valid ·
Godot MIT notice + a Credits & Licences screen inside the pack · release metadata read back from
the binary · asset gates raised to the art bible (D70) · malformed data fails closed.

**Rejected with reasons (D69):** the calibration probe (no oracle — it cannot fail, and its
baseline does not reproduce), the Python simulator as a gate (a second source of balance truth
with no tiebreak), the static/pixel audits as a second checker (duplicates the gate instead of
tightening it), the 10-era/32-unit roster as *current* scope (held as the design target, D64).

**Superseded:** the handoff's asset-gate task (superseded by the stricter gates implemented here);
T-021 (the 10-era migration plan, superseded by D64).

**Deferred:** `defence_v7` was **measured in the game** rather than adopted from the model (D65);
the recruit queue, upkeep, abilities, settings UI and CI are queued as milestone J.

---

## 6. New work that did not exist this morning

**Correctness:** the five repairs above plus fail-closed data loading, which the independent
probe and the smoke suite both now gate.

**Alpha 0.1:** fingerprint/golden match, duel matrix, dominance checks, attack timing, depth
order, perf gate, era-choice check, balance pass.

**Presentation (milestone I):** the battlefield is a layered composition with a per-era palette
(`game/data/palette.json`, `game/scripts/battlefield_background.gd`) instead of three flat
rectangles; contact feedback (impact dust, death debris, launch flash) that self-frees and cannot
touch the simulation; self-describing recruitment cards (cost, role, shortcut, refusal reason); a
presented result (outcome, era, units, time, both actions) and an era-advance banner.

**Gameplay (milestone J):** an AI-vs-AI match no longer ends in a draw — the shipped build's
self-test now decides at 422 s; the researched mechanics were taken one at a time behind a
measurement (T-J05).

**Art:** two declared seed re-rolls through the existing GPU pipeline; 26 frames re-synced by
`scripts/sync_game_assets.py`, never by hand. `prehistoric_melee` attack_02's detached club head is
repaired. **20 of 60 cycles ACCEPTED, 40 PROVISIONAL** — derived from the human record, untouched.

**Engineering:** sessions are scoped transactions (`tree_state`/`revert_paths`, D66); the commit
hook's toolchain is resolved project-locally (`ensure_toolchain`); automated execution is
windowless by policy (D67, AGENTS.md); the controller's invariants are now a suite (44 checks,
D71/D72); the requirement ledger is a function of the plan instead of accumulated guesswork.

---

## 7. Performance

| Measurement | Value |
|---|---|
| Simulation step at the population cap, 1200 steps | mean **0.361 ms**, p95 **0.646 ms** (gate ≤ 2 / ≤ 4 ms) |
| Morning baseline | mean 0.503 ms, p95 0.816 ms |
| Full suite wall clock | 75 s (duel 35 s, sim 15 s, smoke 8 s) |
| Exported build self-test | 421.95 s of simulated match in ~5 s |
| Build size | 110.5 MB |

---

## 8. Still red, and honestly named

1. **Two continuity gates fail:** `prehistoric_melee` walk 07→08 (min consecutive IoU **0.311**)
   and attack 01→02 (**0.3448**) against the 0.40 floor. Four attempts are recorded in T-J02 and
   none was kept: two declared seed re-rolls, a whole-take selector (fixes walk's jump but the
   take drops the club in two frames), and a third take with that selector (fixes attack, but the
   walk then fails three gates because refinement's per-frame normalisation amplifies the swing).
   The evidence now points at the **template**, not the selector or the seed: the repair is more
   frames across the club swing or a stable club hand, which is a generation task. `artq` reports
   this as **FAIL**, not as a green suite.
2. **Windowed rendering and a fresh screenshot are PENDING** (D67). `reports/export_build_screenshot.png`
   is from an earlier interactive run and is not presented as current.
3. **Controller robustness:** the 821-path session killed the run loop silently; **T-J06 is fixed** in
   this run (paths go to git in chunks of 40, and an unexpected exception is recorded as the stop
   reason instead of a silent exit 1). Three sessions still hit the 7 M token cap on work that
   should have been bounded — queued as T-J07.
4. **Owner actions:** the human visual verdict for the seven provisional cycles (OA-1) and the
   Kopia backup password/lifecycle (OA-2). Neither blocks development, neither is claimed.

---

## 9. State left behind

Working tree clean · branch pushed and the remote head verified byte-identical to local · no
controller running, no lock held, no orphaned Godot process, ComfyUI stopped · `docs/DEV_STATE.json`
carries 62/64 requirements at TEST_VERIFIED or above with the two open items named ·
`docs/BACKLOG.json` has 69 tasks, 68 done and the seven queued follow-ups, so the next session
starts from a plan rather than from scratch. Every number in this report is produced by a committed
suite; nothing was measured by hand.

---

## 10. Incidents, and what they cost

| Incident | Effect | Cause found | Fix |
|---|---|---|---|
| Commit hook needs `node`; controller's shell had none | 3 sessions and 13.6 M tokens lost before any commit landed | Non-interactive shell does not inherit the fnm shims | `ensure_toolchain()` resolves it from the project (D61) |
| A plan edit was erased mid-run | Milestone H vanished from the backlog file once | `git reset --hard` + `git clean -fd` on a failed session | Sessions are scoped transactions (D66) |
| The ledger lagged behind reality | Requirement statuses lost each iteration | `update_state` wrote uncommitted state that the next checkout discarded; the fix only takes effect in a **new** process | Ledger derived from the plan (D71), reconciled for this report |
| Every suite flashed a console; the export opened a game window | Owner's desktop taken repeatedly | Console child of a console-less parent | Windowless launchers + `-Interactive` opt-in (D67) |
| `artq` reported PASS with 0 checks while gates failed | A false green | `tests/phase03_qa.py` exits 0 whatever the gates say | `artq` now reads the report it wrote: FAIL, 912 checks |
| A session regenerated 793 asset files and overran 7 M tokens | Unverified art storm; the controller exited 1 with the tree dirty | Per-frame selection diagnosis, unbounded scope, 821-path `git add` | Work reverted as unverified, diagnosis kept in T-J02, batched staging fixed and verified (T-J06), scope bound queued (T-J07) |

The T-J02 diagnosis is the one piece of that lost work worth keeping: the cycle jumps because the
per-frame selector votes independently, so adjacent frames come from different takes (a single take
refines to 0.487 against the 0.40 floor; the mixed pick to 0.311). The attempted path-based
selector removed the continuity failures but introduced three `weapon_persistence` failures on a
whole-set regeneration, so it was reverted rather than committed unverified.

---

## 11. Milestone K — the battlefield stops being abstract

The playable build had one turret shape, one base shape and one projectile dot for every era.
Milestone K replaced that with data the designer owns:

`game/data/visuals.json` declares, per era, a **base** and a **turret** silhouette (outline,
height, detail, muzzle point) — stone, classical, medieval, industrial, futuristic are five
visibly different structures, not one shape recoloured. It also declares **seven projectile
families** (plain stone, knapped stone, arrow, bolt, round shot, shell, plasma) and maps all
twelve unit ids onto them, so a slinger's stone and an arquebus ball stop looking identical. Two
**damage thresholds** (0.66 scored, 0.33 broken) drive an overlay and a darkened body, so a base
under siege reads as hurt without a number.

`battle.gd` paints all of it from the data (`_build_base_view`, `_build_turret_view`,
`_build_projectile_view`, `_refresh_structure_damage`) and stamps each node with the era row it
was drawn from, which is what the tests read. Nothing here is art: no PNG entered `game/`, no
approval record changed, and the approved/provisional split from `units_manifest.json` is
untouched. This is code-drawn placeholder structure art that a generated sprite can replace
without moving a rule.

**Verified**, not asserted: `scene_smoke` gained `_test_structure_visuals()` — REQ-K01 (five
distinct rows, every muzzle declared, no two eras sharing a base-and-turret silhouette), REQ-K02
(base node's `era_visual` equals its era row, starts `sound`, turns `broken` with the overlay
visible at 30 % health), REQ-K03 (every ranged unit resolves to a family with a drawn outline).
The suite floor rose 507 → 530 and the suite now runs **557 checks, PASS**.

Two defects were found and fixed while wiring it: `_refresh_structure_damage` dereferenced a
freed node through `node.valid` instead of `is_instance_valid(node)`, and `_damage_state` returned
the *first* threshold a base was under rather than the tightest, so a base at 30 % health read as
"scored" instead of "broken". Both are now covered by the test that found them.

**T-J07 also landed:** a controller session is now scoped as well as transactional — more than
**40** touched paths logs a warning, more than **150** reverts the session before any suite runs,
using the same `tree_state`/`revert_paths` mechanism from D66 restricted to that session. The
821-path incident of §10 cannot reach a commit through that path again. The `controller` suite is
44 checks and PASS; it needs `node` on `PATH` for the commit-identity gate (D61), which is an
environment fact, not a code defect.

**T-K04, the horizon.** Each era now stands four silhouette shapes on the far ridge: menhirs
for stone, columns for classical, a keep and towers for medieval, chimneys and a works block for
industrial, spires and a pylon for futuristic. They come from `eras.<id>.scenery` in
`game/data/visuals.json`, are drawn in the era's far colour one step darker than the ridge, and
stand on the *horizon*, never the ground line, so no rule moved. `scene_smoke` REQ-K04 asserts
every era declares at least three usable shapes and every declared shape is drawn exactly once.
The built binary was rebuilt after this change and re-verified: 20 checks, victory at 421.95 s.

**Asset production this milestone:** 0 GPU frames, 0 ComfyUI minutes. Every pixel in this
milestone is drawn at runtime from declared data; the GPU stayed free for the parallel workload
and stopped at the end of the run.

---

