# Age of War 1 parity audit — Age Evolution

Date: 2026-12-10. Scope: the production tree only (`game/`), read for facts, not redesigned.
Statuses: `DONE`, `PARTIAL`, `MISSING`, `INTENTIONALLY_DIFFERENT`. A status is about observable
behaviour in the shipped code, not about a plan or a mock. Citations are file:line.

This audit changes no balance and adds no system. Anything marked MISSING is reported for an
owner decision, not implemented behind their back.

---

## 1. Battlefield and unit spacing

| Requirement | Status | Evidence |
|---|---|---|
| Fixed screen, units advance across it | DONE | `game/data/balance.json` `battlefield` (1280x720, `player_spawn_x` 150, `enemy_spawn_x` 1130); `battlefield_background.gd` has no camera or scroll node. |
| Friendly units do not stack | PARTIAL | `battle.gd:1105-1115` pushes overlapping bodies apart each step, so they cannot occupy one x. They still **queue into a single file** rather than fanning out into ranks, so a large army reads as a snake. |
| Ranged fire over melee | DONE | `battle.gd:880-925` draws a projectile from shooter to target with an arc/height and no friendly blocking; melee resolves at contact in `battle.gd:1955+`. |
| Lane scrolling (camera follows the front) | INTENTIONALLY_DIFFERENT | Age of War 1 also fought on one screen. Not a gap; listed so it is not mistaken for one. |

## 2. Economy and 5-era progression

| Requirement | Status | Evidence |
|---|---|---|
| Two currencies: supplies and experience | DONE | `battle.gd` `economy[side]` with supplies/experience; earn in `_kill` (`battle.gd:1037-1049`), supplies spent in `train_unit` (units, base reinforce/turrets); `advance_era` spends experience, not supplies (issue #25). |
| Era advance costs XP only (owner rule) | DONE | `can_advance_era` consults `era_advance_experience` alone and `advance_era` spends no supplies (issue #25). |
| Base evolves per era (art + HP pool) | DONE | per-era base art `_build_base_view` + `ArtLibrary.structure`; `new_max` from `ages.json` `base_health` (`battle.gd:536-546`). |
| Era advance does not fully repair the base | DONE | `base.era_advance_heal_fraction` in `battle.gd:543-546`; D72 documents why a full heal erased paid siege damage. |

## 3. Units and production

| Requirement | Status | Evidence |
|---|---|---|
| Roles per era (melee/ranged/heavy) | DONE | `balance.json` `recruitment.role_glyphs`, `units.json` roles; 12 units across 5 eras. |
| Visible training queue with progress | MISSING | `train_unit` (`battle.gd:502-511`) charges the cost and spawns the unit in the same call. There is no queue, no build bar, no per-unit timer. |
| Cancel with refund | MISSING | Follows from the above: nothing is pending, so nothing can be cancelled. |
| Canonical facing (both sides look the way they walk) | DONE (fixed 2026-12-10) | Was **broken**: every delivered sheet faces LEFT (measured below) and `battle.gd` flipped the enemy, so the player moonwalked. Now `SOURCE_FACES` + `flip_for(side)` (`battle.gd:1357-1372`), with a pixel-backed check in `scene_smoke.gd` `_test_unit_facing`. |
| Animation readability | PARTIAL | Cycles exist at contract counts (idle 4 / walk 8 / attack 5 / hit 3 / death 4, `data/animation_contracts.json`), but the delivered sheets have pivot jitter and pose swings (see §9) and no delivered refinement batch has been integrated. Procedural bob/lunge/knockback was added in `35deb01`. |

## 4. Base defence / turrets

| Requirement | Status | Evidence |
|---|---|---|
| Multiple turret slots | PARTIAL | `turret_max_slots` 3 (`balance.json`), positions from `_turret_slot_x` (`battle.gd:1181-1185`), all slots available from era 0. No per-era unlock of a second or third slot. |
| Build turret | DONE | `buy_turret` (`battle.gd:630+`), HUD button and `T`. |
| Sell turret / refund | MISSING | No `sell_turret` anywhere in `game/`. |
| Upgrade turret | MISSING | No turret upgrade path; turrets inherit era damage only through respawn/era rules. |
| Era-appropriate projectiles and targeting | DONE | `_turret_think` targets nearest enemy in range; projectile sprite chosen per era in `battle.gd:880+` and `ArtLibrary.projectile_sprite`. |

## 5. Era special abilities

| Requirement | Status | Evidence |
|---|---|---|
| Cooldown-based active power per era to break stalemates | MISSING | No special/ability symbol or cooldown in `game/scripts/`; `grep -n "special\|ability"` finds nothing in `battle.gd`. |

Reported only. This is a system, not a fix, and needs an owner decision on scope and balance.

## 6. HUD, UX and controls

| Requirement | Status | Evidence |
|---|---|---|
| Icons rather than ASCII | DONE | ASCII role arrows replaced by `assets/ui/icons/icon_melee|ranged|siege` in `roster_card.gd` `_role_icon`; batch06d micro-icons on pause/action buttons (`hud.gd`). |
| Fixed, bounded tooltip/status strip | DONE | `hud.gd` status line is a `Label` inside the bottom panel; `scene_smoke.gd` asserts its rect is inside the panel and does not intersect the lane. |
| No text over the sky/lane | DONE | legend moved into the status panel (`hud.gd:113-121`); assertive check in `_test_hud` (`legend ends <= hud_bottom_panel_y`). |
| No provisional/debug text in gameplay | DONE | removed from `roster_card.gd` and the pause sheet in `35deb01`; checks assert no "provisional"/"human review pending" in HUD labels. |
| Menu / pause / outcome flows | DONE | `main_menu.gd` (+ Player Experience hook), pause sheet and end panel in `hud.gd`; covered by `smoke`/`acceptance`. |
| Bare grey default buttons | DONE | 9-slice chrome from batch06c in `ui_theme.gd` with the code-drawn box as fallback. |

## 7. Combat feedback and game feel

| Requirement | Status | Evidence |
|---|---|---|
| Hit flash | DONE | `HIT_FLASH_COLOUR` in `battle.gd`, gated by `flash_enabled` and disabled under reduced motion. |
| Knockback nudge | DONE | `_apply_unit_motion` (`battle.gd`), presentation only. |
| Projectiles and impact effects | DONE | `battle.gd:880+`, `ArtLibrary.projectile_sprite`, procedural contact effects. |
| Kill gold/XP **popup** | PARTIAL | The bounty is credited (`battle.gd:1037-1049`) with a collected sound, but nothing floats a `+N` at the kill. The player sees the bank change, not the reward. |
| Damage states (worn base, smoke) | DONE | `_refresh_structure_damage`, worn take swap, smoke puffs. |
| Clean death fall/fade | PARTIAL | `death` cycle + a settled corpse offset in `_apply_unit_motion`; no fade-out, no corpse linger timer tied to `death_cleanup_total_sec`. |

## 8. Audio and difficulty

| Requirement | Status | Evidence |
|---|---|---|
| Distinct, punchy SFX | PARTIAL | A delivered 190-file pack with a per-cue `pitch_jitter` (`audio_director.gd:136,153`). Whether the takes are punchy is a human judgement; nothing here measures timbre. |
| Per-hit pitch variation | DONE | `pitch_scale = 1 + randf_range(-jitter, jitter)`, its own generator, never `_rng`. |
| BGM | DONE | `audio_director.gd` music channel, looped, ships at 0% by design. |
| Difficulty tiers | MISSING | One AI. `balance.json` has an `ai` block but no tier selection; no difficulty in menu or data. |

---

## 9. Delivered unit art: the facing measurement

Method: alpha silhouette only (colour-independent), upper-body extent bias
`(right_extent - left_extent) / width` over the top 55% of the opaque box; plus an
alpha-mask difference of each blue frame against the orange frame and against its mirror.

* **All 120 delivered sheets face LEFT.** Every idle cycle measures a negative bias
  (-0.17 to -0.22 across units); the head and weapon sit left of the body axis.
* **The orange team is the same drawing re-tinted, not a mirror.** Across all 60 unit×cycle
  pairs, `diff_same` is 0.0000–0.0027 while `diff_mirror` is 0.069–0.202. No row inverts that.
  The pipeline's colour pass therefore never flipped the enemy art, and the runtime's
  `flip_h = side == ENEMY` was inverting the wrong side: the player walked right looking left.
* **No sheet is internally mirrored.** Some cycles swing their bias across the animation
  because the weapon crosses the body; the largest swings are
  `futuristic_scout/walk` (-0.14 → +0.44), `medieval_knight/walk` (-0.20 → +0.38),
  `medieval_crossbow/walk` (-0.17 → +0.25), `prehistoric_melee/walk` (-0.25 → +0.10).
  That is pose/pivot quality, not a mirror, and it matches the batch05b QA notes
  (`prehistoric_melee/walk` jitter 12→31 px, `medieval_armored` walk 2/8).

### For Antigravity (after 16:42 CET)

1. **Decide the handedness convention.** `AGENTS.md` and this code assumed right-facing
   source frames; the delivered set is uniformly left-facing. Runtime now compensates via
   `SOURCE_FACES = "left"`. If the studio re-delivers right-facing sheets, flip that one
   constant and the code follows — do not flip individual units.
2. **Re-deliver or accept** these sheets whose pose swings read as instability at 108 px:
   `futuristic_scout/walk`, `medieval_knight/walk`, `medieval_crossbow/walk|hit|death`,
   `prehistoric_melee/walk`, `medieval_armored/walk|attack`, `industrial_rifle/death`.
3. **batch05b** remains unintegrated: the sanctioned sync path consumes per-frame files, not
   the delivered horizontal sheets, and the delivery's own per-frame QA regresses several
   cycles (see `DEV_STATE` P-5). A sheet→frame slicing stage is the missing piece.
4. The orange team is generated by tinting, not mirroring. If the studio intends mirroring,
   say so explicitly; today the two teams are pixel-identical silhouettes.

---

## 10. Top five gaps by player impact

1. **No training queue or cancel** (§3). Production is instant, so an army appears from a
   click with no anticipation, no counter-play window and no way to undo a misclick. Age of
   War 1's build bar is a core loop, not decoration.
2. **No era special ability** (§5). AoW1's meteor/ice/fire buttons are what break a stalemate;
   without one, a losing lane simply grinds.
3. **Facing was inverted** (§3/§9) — fixed in this pass, listed because it was the single most
   visible defect: a whole army moonwalking.
4. **Kill rewards are invisible** (§7). Bounty and XP are credited silently; the feedback that
   teaches the economy is missing.
5. **No difficulty tiers** (§8). One AI means one curve; there is no way to make the game
   easier for a new player or harder for a returning one.

Deliberately not built in this pass: the training queue, specials, turret sell/upgrade and
difficulty tiers. Each needs an owner decision on scope and balance before code.
