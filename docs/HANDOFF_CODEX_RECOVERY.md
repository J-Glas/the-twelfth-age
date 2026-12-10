# Handoff: Codex recovery and integration (2026-12-10)

Written for whoever picks this up next — Codex when its allowance returns, or a fresh Mistral
session. Everything below is a record of what was executed and measured, not a plan.

## State

| | |
| --- | --- |
| Production repository | `C:\Users\jensg\agentic-coding\age-evolution`, branch `master` |
| Integrated commit | `7a28cb6` (remote and local agree, `git ls-remote` verified) |
| Integration worktree | `C:\Users\jensg\agentic-coding\age-evolution-integration`, branch `integration/codex-recovery` |
| Worktree note | `tools/` and `assets/generated/` are junctions to the production checkout; Godot needs a headless `--import` in a fresh worktree or every `class_name` fails to resolve |
| Codex workspace | `age-evolution-codex`, branch `codex/integration-rehearsal` at `efffda7`, **11 uncommitted entries preserved untouched** |
| Codex release worktree | `~/.codex/worktrees/d129/age-evolution-codex`, branch `codex/release-quality` at `efcc571`, clean |

## Recovered candidates (all six integrated)

Applied in the backlog's dependency order, each only after `git apply --check` and a sha256
match against its `READY_INTEGRATION_MANIFEST.json`. All six applied cleanly to `9e1aae9`; no
conflict resolution was needed.

| Backlog | Candidate | Files |
| --- | --- | --- |
| CX-01 | `keyboard_focus_note` | hud.gd, scene_smoke.gd |
| CX-02 | `animation_state_blend` | battle.gd (+2) |
| CX-04 | `presentation_settings` | presentation_settings.gd (new), main_menu.gd, audio_director.gd (+2) |
| CX-05 | `menu_audio_settings` | audio_director.gd, credits.gd, main_menu.gd |
| CX-06 | `master_volume` | hud.gd, presentation_settings.gd, audio_director.gd (+4) |
| CX-07 | `reduced_motion` | battle.gd, presentation_settings.gd, hud.gd (+1) |

No candidate was rejected. The recorded patch hashes all verified; the patches in
`age-evolution-codex/integration/*/` are still the authoritative copies and were not modified.

**One gate had to be corrected to verify them.** `REQ-L01 ... fits its declared footprint`
compared raw texture size to the declared box, which only held while structure art was 1x. The
Batch 02b takes are 2x and are fitted by `min(h/tex_h, w/tex_w)`, so it failed on correct art —
and it passed on production only because the import cache still held the previous textures. It
now asserts the fitted size stays inside the box and touches one bound, which is stricter: a
take that renders too small now fails.

## Verification actually run

On the integration worktree after a headless import, then re-run on production after merging:

| Suite | Result |
| --- | --- |
| smoke | **PASS 760** |
| sim | **PASS 85** |
| balance | **PASS 328** |
| assets | **PASS 686** |

Codex's historical figures (750 / 85 / 328 / 666) reproduce, the deltas being checks this
integration adds.

**Not verified: rendered visual approval.** No window was opened (AGENTS.md background policy),
so nothing here claims the game looks right. **No new Windows build was produced** in this
session; `game/export/windows/AgeEvolution.exe` is the previous build and does not contain
these changes. The export suite was not run.

## Ownership

- **Mistral Vibe** — production integration owner (this handoff).
- **Codex** — author of the six candidates; workspace preserved, nothing reset or cleaned.
- **Antigravity** — artwork production (`age-evolution-art`, LOCAL_ONLY, no remote; HEAD moved
  to `35709ac` during this work). Runtime integration of art is Mistral's.
- **OpenCode** — gameplay balance, opponent AI, replayability. Not touched here.

No second supervisor was started and the canonical controller's gates were left as they are.

## Remaining backlog and the exact next task

1. **CX-08** (pending): measure production HUD focus and pause geometry across common window
   sizes. This is the natural next step — the keyboard-focus note now exists and its layout
   behaviour is unmeasured.
2. **CX-03** (pending_external): packed export and integration verification. Requires the
   export templates locally; produces the updated playable build.
3. Age Evolution backlog priorities above: first-match onboarding, recruitment-card usability,
   HUD readability, settings migration, victory/defeat presentation, measured performance.
4. **BL-2** (blocked, external): Batch 02b `base_medieval` renders 205 px into a 236 px box
   (86.9 % vs the 90 % contract). The shipped medieval base is the older phase05 asset, so the
   five bases are not one generation. Needs a corrected delivery, not a lowered threshold.
5. Art still to integrate: Batch 04 VFX / 04b animated sheets, Batch 06 icons, Batch 03
   environment, through `pipelines/phase08_import_ready_batches.py --batches ...`.

## How to resume

```powershell
cd C:\Users\jensg\agentic-coding\age-evolution
.\tools\godot\Godot_v4.7.2-stable_win64_console.exe --headless --path game --import
powershell -File tests/run_suites.ps1 -Suite all
git worktree list                      # the integration worktree is still registered
```

To retire the integration worktree once its branch is merged:
`git worktree remove ../age-evolution-integration` (it is already fast-forwarded into `master`).
