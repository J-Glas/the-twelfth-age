# Playtest notes — issue #17 beta UX polish (what a new player sees in the first 60 seconds)

Source of truth for these notes is the shipped code, not a recording: `game/scripts/hud.gd`
(first-run hint, era button, XP bar, era cue), `game/scripts/battle.gd` (`advance_era`,
`can_advance_era`, refusal reasons) and `game/data/*.json` (hint text constants live in
`hud.gd`, banner seconds in `balance.json presentation.era_banner_seconds = 2.0`, era 1
threshold in `ages.json` = 90 XP). Automated guards: `tests/test_playtest.py`,
`tests/era_feedback_check.py`, `game/tests/ux_polish_check.gd` (smoke suite).

## First 60 seconds of a fresh profile

- **0:00 — match loads.** Top-left status strip: `YOU` row with team badge (blue square),
  era name and `1/3` counter, gold, army size, base health bar, and a thin XP progress bar
  under the player line reading `XP 0/90`. The enemy row mirrors it (`ENEMY`, orange
  triangle). Top-right: special button, match clock, `1x`, `Pause`. Bottom bar: action
  buttons, five queue slots, roster cards, one status line.
- **0:00 — first-run hint.** A single line on the band across the very top edge, shown for
  12 s: `GOAL: destroy the enemy base · 1-3 train · Q turret · Space special · R era ·
  A/D pan · Esc pause`. It is dismissed early by the first key press and remembered in the
  profile (`battle_hint_seen`), so a returning player is not told the rules again. It never
  covers the lane.
- **0:00–0:60 — goal and controls are discoverable.** The era button on the bottom bar reads
  `Era [R] 0/90 XP` and is disabled; its tooltip names the next era (Arcane Empire), the XP
  price, and that experience — not gold — is the cost. Hovering a recruit card marks it with
  the era accent ring and explains the unit (name, role, price) on the status line. The
  pause sheet prints the full key line (`1-9 Train | Q/E Turret | Space Special | R Era |
  A/D Pan | Esc Pause | F11 Full`).
- **Blocked feedback.** Pressing `R` below the XP threshold is refused by the battle
  (`not enough experience`) and the status line says in words: `Refused: not enough
  experience — deal damage in a fight to earn experience, then press R`. The same plain-
  words treatment covers queue full, population full, era locked and paused refusals.
- **Era 1 reached (visible confirmation).** Once XP reaches 90 the button flips to
  `Advance [R] READY` and enables; on advance the top band announces
  `ARCANE EMPIRE REACHED — <special> UNLOCKED` for the data-declared banner seconds (2.0 s),
  the `era` sound cue plays once, a stamped line `Era reached: Arcane Empire` enters the
  event log in the upper HUD margin, the field redresses to the new era, and the whole HUD
  plate re-themes. An enemy era advance is announced the same way (`THE ENEMY HAS REACHED
  THE …`). At the final era the button reads `Era MAX`, disabled, tooltip "final era".

## Windows-only manual verification (non-blocking, per docs/windows-verification.md)

Recorded as manual QA, never as CI blockers; unrun items are `BLOCKED` / `NOT VERIFIED`,
never `PASS`:

1. **W3 in-game visual pass on the shipped `.exe`** — confirm the three moments above on a
   real Windows desktop: hint band on a fresh profile (delete the profile file first to
   see it), disabled `Era [R] 0/90 XP` state and tooltip, the era-1 banner + sound + log
   line on advance, and the refusal line on a blocked `R`. Follow
   `docs/qa/HUMAN_PLAYTEST_SCRIPT.md` for the full 15-minute pass.
2. **Returning-profile check** — start a second match on the same profile and confirm the
   hint does not reappear.
3. **Reduced-motion check** — enable reduced motion in the pause sheet and confirm the era
   banner no longer pulses.
