# Codex deliverables — selective integration review, 2026-12-10

Source: `../age-evolution-codex` (branch `codex/ui-overhaul` @ `5b01364`, plus a release-quality
worktree on `codex/release-quality` @ `fe6eb91`). Its production tree is a snapshot of this
repository at `dbf4d0b`, which **is** an ancestor of `master`, so the packages are proposals
based on older production code, not branches to merge.

Verdict: **two things taken, nine declined.** The review below is the evidence for that, read
from the files and from production's own behaviour, not from the package's manifest claims.

## Decision table (UI)

| Codex artefact | Production already implements it | Verdict |
|---|---|---|
| `team_badge` | `hud.gd: _build()` sides named in words; `battle.gd: _team_pennant` square vs triangle, `_add_ground_ring` | decline — the badge re-wraps what production states twice |
| `resource_indicator` | `hud.gd: _build()` status strip, `_refresh()` fed by `battle.snapshot()` | decline — same numbers, newer binding |
| `base_health` | `hud.gd: _health_bar()`, `battle.gd: _add_health_bar` + the `BASE n / m` label | decline — already exists on screen and in the field |
| `recruit_card` | `roster_card.gd: setup/set_reason/keycode_for`, `hud.gd: _rebuild_roster/_refresh_cards` | **take one behaviour** — `follow_focus` (see below) |
| `era_progress` | `hud.gd: _build_era_banner`, `_on_era_advanced`, `_supplies_for_era` | decline — production announces the era by name |
| `tooltip_panel` | only native `tooltip_text` (mouse hover); nothing on keyboard focus | **gap identified, not yet ported** — see "Open" below |
| `pause_menu` | `hud.gd: _build_pause_sheet` (rewritten after the base commit, `f02d442`) | decline — porting restores a defect that was fixed |
| `settings_menu` | `hud.gd: _toggle_*`, `_cycle_sfx/ambience/music` wired to real state and `AudioDirector` | decline — the component would drop five working settings |
| `result_overlay` | `hud.gd: _build_end_panel`, `_on_match_ended` (upgraded in `3f077d3`) | decline — behaviourally identical, older art |
| `theme/ink.gd`, `theme/ink_theme.tres` | `ui_theme.gd: UITheme.build()` builds the theme in code | decline — opposite palettes; a `.tres` beside it is a second source of truth |

## Animation component

`animation/components/frame_animator.gd` (149 lines) adds (a) a two-sprite alpha crossfade,
(b) a `WeaponSocket` lerped between per-frame anchors, (c) frame/footstep signals, (d) a
`reduced_motion` bypass. About a third of the file is the anchor machinery, and production's
frames are single 256×256 PNGs with the club painted in — the package's own manifest warns
against attaching a second weapon to that art, and with `anchors = []` the socket collapses to
zero. The crossfade is the only part worth having, and it is ~20 lines, not a component.
**Not ported in this pass** (see "Open").

## Taken in this pass

1. **`_roster_scroll.follow_focus = true`** (`game/scripts/hud.gd`), with a smoke check
   ("the roster row scrolls to the card that has keyboard focus"). Without it a keyboard player
   recruits into a card that has scrolled out of the bar's single visible row. Production's own
   suites never checked it; the Codex seven-viewport geometry suite did.
2. **The CRLF/scenario hash finding** was already taken in `293bc2c` (D75): Codex proposed the
   same canonicalisation (`release_quality/patches/scenario_crlf.patch`, `canonical_scenario_hash.py`)
   and production has applied it to both pinned files plus `.gitattributes`. Codex's patch is
   therefore redundant and can be closed.

## Declined, with the reason that matters

The package's manifests still assert a baseline that has moved: `research/codex/tests/check_ready.py`
requires `production_baseline.sim` to start with `FAIL`, and the animation tests pin
`0.311` / `0.3448` byte-identically. Production now records `sim PASS 85` and
`artq PASS 912` with walk 0.5036 / attack 0.4826 after D74. Re-running the package's own
metric against current production art gives walk 0.5036, attack 0.4826, walk→attack 0.3759 —
so the pinned numbers describe the Codex checkout's stale copy of the frames, not this tree.
Anything ported from it must be re-measured here, which is why only behaviour, not numbers,
was taken.

## Open

- **Keyboard-focus note** (`tooltip_panel`'s idea): production explains a card only on mouse
  hover. A focus-triggered note is a real accessibility gap; it needs the pause sheet's note
  area or a small panel of its own, and it must respect the bottom bar's measured height
  (`hud_bottom_panel_height`), which is what the earlier layout pass fought with. Not started.
- **Crossfade between animation states**: worth ~20 lines in `battle.gd: _play()`; must not
  alter `_cycle_speed()` (REQ-G05 pins the attack cycle to the cooldown) and must not double
  the footfall effect, which already throttles at 0.75 s per unit. Not started.
- The seven-viewport layout regression is studio-only (it reaches into 15 private members that
  production does not have). If it is wanted, it belongs beside `game/tests/ui_layout_dump.gd`,
  which is the layout tool production already maintains.
