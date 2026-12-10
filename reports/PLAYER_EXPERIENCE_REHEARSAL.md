# Player-experience lane: isolated integration rehearsal

Date: 2026-12-10. Rehearsal only. Nothing was merged, nothing was pushed, and no
production file was changed.

## What was rehearsed

| | |
| --- | --- |
| Lane | `age-evolution-devin`, branch `devin-pilot/player-experience` |
| Lane tip | `c540e5b` (upgraded from `88c98f2`; Phase H finalised) |
| Lane guide | `docs/player_experience/INTEGRATION.md` at `c540e5b` |
| Rehearsal base | `a2f55f3` — production `master` after T-L09 and the verified export |
| Rehearsal worktree | `../age-evolution-devin-rehearsal`, branch `rehearsal/devin-player-experience-c540e5b` |
| Method | the lane's additive paths extracted from `c540e5b` with `git archive`, on top of the production tree. No merge, no cherry-pick of the branch, no push. |

The full pilot branch was deliberately **not** merged. Its tree also carries four
bookkeeping changes that belong to the lane's own repository and not to the game:
`.elc.json`, `DEVIN_PLAYER_EXPERIENCE.md`, `docs/BACKLOG.json` and
`docs/DEV_STATE.json`. Those were left out; production's own state files are newer.

## Is it really additive?

Yes, measured rather than taken on trust:

    152 files added, 0 tracked files modified

Everything lands under `game/data/guide/`, `game/scripts/guide/`,
`game/scenes/guide/`, `game/tests/guide_*` (+ their `.uid`), `docs/player_experience/`
and `reports/player_experience/`. `git status --porcelain` in the rehearsal worktree
reports only `??` entries.

## Verification actually run

Windows, Godot 4.7.2-stable (`win64_console`), every run headless. A fresh worktree
needs a headless `--import` first or no `class_name` resolves; that was done before
anything was measured.

| Suite | Result |
| --- | --- |
| `guide` (`game/tests/guide_check.gd`) | **PASS 572** |
| `guide_playtest` (`game/tests/guide_playtest.gd`) | **PASS 326** |
| `smoke` | **PASS 935** — the same count as production, so no existing gate was displaced |
| `balance` | **PASS 328** |
| `assets` | **PASS 686** |
| `sim` | **PASS 85** |
| `main_menu_hook.patch` | `git apply --check` **PASS**, still un-applied |

The `sim` decision block is identical to the production run at the same commit:
5 seeds decided, mean 420.12 s, min 414.77 s, max 425.22 s, outcomes defeat 4 /
victory 1, and the same per-seed kills. Only wall-clock `perf` differs (mean
0.503 ms against 0.465 ms), which is the machine, not the simulation. The golden
match fingerprint is unchanged.

## What this does not prove

- **No window was opened.** The lane's rendered screenshots were produced under
  Xvfb on Linux; they ship as files and were not re-verified here. Nothing in this
  rehearsal is evidence about how the guide looks on a display.
- **No human playtesting.** `guide_playtest.gd` drives real scenes and real inputs,
  but automated interaction is not usability. That stays open as `T-P06`.
- **Linux figures were not reproduced on Linux.** This run is Windows; the lane's
  published numbers (572 / 326 / 717 / 85 / 328 / 666) differ from production's own
  counts only because production has moved on.
- The lane reports two production behaviours for other lanes to judge —
  `Battle.advance_era()` resetting `base.max_health`, and `upgrade_base()` repairing
  where the HUD tooltip says it does not. **Not re-verified here.**

## Still to decide (owner or integration task)

Applying `main_menu_hook.patch` is what makes the package reachable from the menu;
without it the scenes exist and nothing links to them. That patch edits
`game/scenes/main_menu.gd`, which is the first production file this lane would
touch, so it is the point where "strictly additive" stops being true.
