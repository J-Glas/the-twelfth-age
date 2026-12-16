# INTEGRATION-MATRIX — PRs #220–#227 vs `crunch/tta-20261216`

Prepared 2026-12-16 night crunch refill. Owner acceptance 2026-12-17 09:00.
PR target branch only: `crunch/tta-20261216`. No merges performed, no game
code changed, no publication, no master merge. This document is the only
deliverable.

## 1. Method (reproducible)

For each PR `N` in 220..227, from a clone with `origin` access:

```bash
git fetch origin pull/N/head:refs/remotes/pr/N        # PR head, local ref
git merge-base refs/remotes/pr/N origin/crunch/tta-20261216   # BASE_N
git diff --name-only BASE_N refs/remotes/pr/N            # FILES_N (PR change set)
git diff --name-only BASE_N origin/crunch/tta-20261216    # TARGET-side change set
# conflict check (content level, no working tree touched):
git merge-tree --write-tree origin/crunch/tta-20261216 refs/remotes/pr/N
# exit 0 = clean, 1 = conflicts (lists conflicted files), >1 = error
```

Risk rules applied below:

- Same file in `FILES_N` and in the target-side change set, or in two PRs'
  `FILES_N` sets → collision candidate; content-level check via `merge-tree`.
- `game/scripts/battle.gd`, `game/scripts/hud.gd`, `game/scripts/game_data.gd`
  → hot files, always flagged HIGH (see §4).
- `game/data/*.json` → canonical data ledger (AGENTS.md): never duplicate its
  numbers in Markdown; merges touching it need the data suites green.
- Assets/docs/pipelines/tools only (`*.png`, `docs/`, `pipelines/`,
  `tools/`, `preview/`) → LOW.

## 2. Environment limitation of this prep session

In this agent session the approval callback denied every network path
(`git fetch`, `git ls-remote`, all `connector_github_app` calls, `curl`), all
of them with `tool_denied`. Therefore the PR #220–#227 head SHAs and file
lists could **not** be pulled here and the per-PR cells in §5 are marked
`PENDING FETCH`. Everything in §3–§4 is computed from local git data of the
crunch branch itself. §5 contains the exact commands to fill every cell in
one pass at acceptance time.

## 3. Baseline: `crunch/tta-20261216` (computed locally)

- Tip: `76a4b337a05516e8d24b831efbadb8db377dbba2` (2026-12-15 21:02 CET),
  "Merge PR #209: Bgfx Rest-Sheets Ages 1-9 …"; local `agent/475` ==
  `origin/crunch/tta-20261216` == `origin/sprint/openbeta-v02-source-unify-20261215`.
- Crunch-side change set since the v0.2 unify commit `4137c0d`: **71 files**
  (`git diff --name-only 4137c0d HEAD`):
  - `game/assets/…`: 29 (bgfx ambient sheet PNGs)
  - `game/scripts/`: 5 — `ambient_sky.gd(+uid)`, `battlefield_background.gd`,
    `battle_fx.gd`, `battle.gd`
  - `game/data/`: 1 — `ambient.json`
  - `game/tests/`: 6 — `ambient_sky.gd`, `animation_playback*.gd`, `gif_capture*.gd`
  - `tools/`, `tests/`, `scripts/`, `preview/`, `.gitignore`: 29

### Already-merged crunch PRs on this branch (evidence for the risk model)

| PR | Non-asset files (diff --name-only) | Collides with |
| --- | --- | --- |
| #205 | `battle.gd`, `battle_fx.gd`, `battlefield_background.gd`, `game/tests/animation_playback.gd`, `game/tests/gif_capture.gd`, `tests/run_suites.ps1`, `tests/test_animation_state_machine.py`, `scripts/*.ps1`, `preview/capture-430.sh` | `battle.gd` also in #208 |
| #208 | `.gitignore`, `game/data/ambient.json`, `ambient_sky.gd`, `battle.gd`, `battlefield_background.gd`, `game/tests/ambient_sky.gd`, `game/tests/animation_playback_runner.gd`, `tools/{generate,preview,verify}_bgfx.py`, `tests/test_verify_bgfx.py`, `preview/bgfx_review.md` | `battle.gd` (#205); `ambient.json`, `ambient_sky.gd`, `tools/*`, `preview/bgfx_review.md` also in #209 |
| #209 | `game/data/ambient.json`, `ambient_sky.gd`, `tools/{generate,preview,verify}_bgfx.py`, `preview/bgfx_review.md` (+ 29 PNG sheets) | `ambient.json`, `ambient_sky.gd`, `tools/*`, `preview/bgfx_review.md` also in #208 |

Observed same-file collisions on the crunch branch so far: `battle.gd`
(#205 × #208), `ambient.json` (#208 × #209), `ambient_sky.gd` / `tools/*` /
`preview/bgfx_review.md` (#208 × #209). Expect the same pattern in #220–#227.

## 4. Hot-file collision flags (as requested)

| File | Risk | Evidence |
| --- | --- | --- |
| `game/scripts/battle.gd` | HIGH | Touched on this branch by both #205 and #208; central battle scene that loads `hud.gd`; any PR touching it must be serialized and merge-tree-checked |
| `game/scripts/hud.gd` | HIGH | Not touched by crunch PRs so far, but historically conflict-prone: on master the inner `class TeamBadge` in `hud.gd` broke compilation of every scene (docs/STATE.md Blockers); loaded via `battle.gd` |
| `game/scripts/game_data.gd` | MEDIUM-HIGH | Not touched since #170; accessor for the canonical `game/data/*.json` ledger, so any data PR that also edits `game_data.gd` needs data-suite verification |

Rule: if any two of PRs #220–#227 touch the same hot file → hard collision,
merge one, rebase the other, re-run `merge-tree` before merging.

## 5. Per-PR matrix for #220–#227 (fill at acceptance; one command per row)

`PENDING FETCH` = not computable in the prep session (network denied, §2).
Fill with: `git fetch origin pull/N/head:refs/remotes/pr/N && git diff --name-only $(git merge-base refs/remotes/pr/N origin/crunch/tta-20261216) refs/remotes/pr/N`

| PR | Head SHA | Files changed (count) | Overlap with crunch tip | Overlap with other PRs #220–#227 | Hot-file hit | merge-tree vs tip | Risk |
| --- | --- | --- | --- | --- | --- | --- | --- |
| #220 | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH |
| #221 | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH |
| #222 | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH |
| #223 | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH |
| #224 | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH |
| #225 | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH |
| #226 | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH |
| #227 | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH | PENDING FETCH |

One-pass regeneration script (run where `origin` is reachable):

```bash
git fetch origin 'refs/pull/22*/head:refs/remotes/pr/22*'
for n in 220 221 222 223 224 225 226 227; do
  b=$(git merge-base refs/remotes/pr/$n origin/crunch/tta-20261216)
  echo "PR #$n base=$b"
  git diff --name-only $b refs/remotes/pr/$n
  git merge-tree --write-tree origin/crunch/tta-20261216 refs/remotes/pr/$n >/dev/null 2>&1 \
    && echo "PR #$n merge-tree: CLEAN" || echo "PR #$n merge-tree: CONFLICTS"
done
```

## 6. Proposed merge order (rule-based; execution is out of scope here)

1. **Assets/docs/pipelines/tools-only PRs first** (LOW risk; the #208/#209
   pattern shows these merge cleanly even when stacked).
2. **`game/tests/` + `tests/` + `scripts/` PRs next** (no runtime coupling).
3. **`game/data/*.json` PRs next**, one at a time, with
   `python tests/controller_check.py` + data suites green after each
   (canonical ledger guardrail).
4. **Hot-file PRs last, strictly serialized**: any PR touching
   `battle.gd` / `hud.gd` / `game_data.gd` goes one at a time, each preceded
   by `git merge-tree --write-tree` against the updated tip and followed by
   `run_suites.ps1 -Suite all`, `controller_check.py`, `ruff`, `gdlint`,
   `jscpd`, `gitleaks`, `godot --headless --check-only`,
   `generate_third_party_notices.py --check`.
5. Between any two merges: re-run the §5 overlap computation, because the
   target tip moved — pairwise overlaps that were empty can become hot-file
   collisions after an earlier merge.

## 7. Verification status of this document

This change is docs-only (one new Markdown file; no game code, no merges).
The repo suites (`run_suites.ps1 -Suite all`, `controller_check.py`, `ruff`,
`gdlint`, `jscpd`, `gitleaks`, Godot `--check-only`) could **not** be
executed in this session: the sandbox approval callback denied `python3`,
`python`, `pwsh`, Godot and all network calls (`tool_denied`), so no test
binary was runnable here. Worth a manual `python tests/controller_check.py`
+ `gitleaks` run at the 2026-12-17 09:00 acceptance.
