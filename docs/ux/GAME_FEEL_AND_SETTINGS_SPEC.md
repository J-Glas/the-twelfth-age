# Game Feel and Settings Specification

This document defines concrete UX, combat feel, and settings tasks for the public itch.io beta.
Every task maps to existing files and symbols in the repository.
Tasks are ordered by player impact against implementation cost, with Quick Wins first.

---

## Priority Matrix

| Order | ID | Task | Category | Impact | Cost |
| --- | --- | --- | --- | --- | --- |
| 1 | UX-01 | Fix continuous base damage smoke and add hit flash | Combat Feel | High | 25 min |
| 2 | UX-02 | Add Era Special hotkey and ready state highlight | First-60s Clarity | High | 30 min |
| 3 | UX-03 | Add queue count badge and full-queue warning | First-60s Clarity | High | 30 min |
| 4 | UX-04 | Add turret slot counter and low-gold pulse | First-60s Clarity | High | 35 min |
| 5 | UX-05 | Add visible hotkey badges on HUD action buttons | Player Settings | High | 40 min |
| 6 | UX-06 | Add Fullscreen toggle and F11 shortcut | Player Settings | High | 45 min |
| 7 | UX-07 | Tune unit hit flash curve and add turret flash | Combat Feel | Medium | 45 min |
| 8 | UX-08 | Add era-advance base pulse and HUD strip highlight | Combat Feel | Medium | 45 min |
| 9 | UX-09 | Replace stepped volume buttons with HSlider controls | Player Settings | High | 1.5 hr |
| 10 | UX-10 | Add Settings panel to Main Menu and persist on startup | Player Settings | High | 1.5 hr |
| 11 | UX-11 | Add tapered projectile trails with impact fade-out | Combat Feel | Medium | 1.5 hr |
| 12 | UX-12 | Add presentation-only micro hitstop on heavy hits | Combat Feel | High | 2 hr |
| 13 | UX-13 | Add enemy Era Special telegraph before impact | Combat Feel | High | 3 hr |

---

## Tier 1: Quick Wins (Under 1 Hour Each)

### UX-01: Fix continuous base damage smoke and add base hit flash

- **Impact:** High | **Cost:** 25 min
- **Files:** `game/scripts/battle.gd`
- **Symbols:** `_refresh_structure_damage()`, `_apply_damage()`, `_sync_views()`
- **Problem:** `_refresh_structure_damage()` returns early when `node.get_meta("damage")` matches `state`. As a result, `FX_SMOKE` spawns only once when a base crosses a damage threshold. Bases also do not flash when hit.
- **Tasks:**
  1. Move the `FX_SMOKE` spawn check outside the `if String(node.get_meta("damage", "")) == state: continue` guard in `_refresh_structure_damage()`.
  2. Add a `hurt_timer` update for bases in `_apply_damage()` (`target.hurt_timer = 0.12` when `target.kind == "base"`).
  3. Decrement `hurt_timer` for bases in `_tick_fighters()`.
  4. Apply `HIT_FLASH_COLOUR` to the base `Art` sprite in `_sync_views()` when `base.hurt_timer > 0.0` and `flash_enabled and not reduced_motion`.
- **Verification:** Run a headless match with `force_damage(base, 500)`. Confirm `base.hurt_timer > 0.0` and `FX_SMOKE` spawns repeatedly every `0.85` seconds while damaged.

---

### UX-02: Add Era Special hotkey and ready state highlight

- **Impact:** High | **Cost:** 30 min
- **Files:** `game/scripts/hud.gd`
- **Symbols:** `_handle_keys()`, `_refresh_special()`, `_build()`
- **Problem:** `_special_button` has no keyboard shortcut. When ready, the button uses only a flat `0.28` alpha fill. Players miss when the special is ready or why it is disabled.
- **Tasks:**
  1. Bind `KEY_Q` in `_handle_keys()` to call `_use_special()`.
  2. Update `_refresh_special()` to show `"[Q] %s"` when ready and `"[Q] %s %d%%"` while recharging.
  3. When `can_use_special(SIDE_PLAYER)["ok"]` is `true`, pulse the `Charge` fill alpha between `0.35` and `0.65` using `Time.get_ticks_msec()`.
  4. When `ready >= 1.0` but gold is too low, set `_special_button.text` to `"[Q] %s (%dg)"` so the player sees the gold block.
- **Verification:** Confirm pressing `Q` fires the special when ready and emits `refused` when on cooldown or low on gold.

---

### UX-03: Add queue count badge and full-queue warning

- **Impact:** High | **Cost:** 30 min
- **Files:** `game/scripts/hud.gd`
- **Symbols:** `_queue_caption`, `_refresh_queue_slots()`, `_on_refused()`
- **Problem:** `_queue_caption` displays static `"QUEUE"` text. When all 5 slots are full, players do not immediately see that the queue is full or that clicking a slot refunds 100% gold.
- **Tasks:**
  1. Update `_queue_caption.text` in `_refresh_queue_slots()` to `"QUEUE %d/%d"` using `rows.size()` and `_queue_slots.size()`.
  2. When `rows.size() >= _queue_slots.size()`, set `_queue_caption.text` to `"QUEUE FULL"` and tint it `ORANGE`.
  3. When `_on_refused()` receives `"queue full"`, set `_notice.text` to `"Queue full (5/5) — click a queue slot to cancel and refund."`
- **Verification:** Queue 5 units in a match. Confirm `_queue_caption` shows `"QUEUE FULL"` in `ORANGE`.

---

### UX-04: Add turret slot counter and low-gold pulse

- **Impact:** High | **Cost:** 35 min
- **Files:** `game/scripts/hud.gd`
- **Symbols:** `_bottom_bar()`, `_refresh()`, `_on_refused()`
- **Problem:** The Turret button shows only `"Turret"` without slot count. Low-gold refusals print a small bottom line that players miss during combat.
- **Tasks:**
  1. Store a reference `_turret_button: Button` in `BattleHud`.
  2. Update `_turret_button.text` in `_refresh()` to `"Turret (%d/%d)"` using `player["turrets"]` and `turret_max_slots`.
  3. Disable `_turret_button` when all turret slots are full and set its text to `"Turrets Full"`.
  4. Add a `_gold_flash_timer: float` in `BattleHud`. Set it to `0.45` s when `_on_refused()` receives `"not enough supplies"`.
  5. Tint `_player_info` toward `ORANGE` while `_gold_flash_timer > 0.0`.
- **Verification:** Click `Train` or `Turret` with low gold. Confirm `_player_info` flashes `ORANGE` for `0.45` s.

---

### UX-05: Add visible hotkey badges on HUD action buttons

- **Impact:** High | **Cost:** 40 min
- **Files:** `game/scripts/hud.gd`
- **Symbols:** `_bottom_bar()`, `_build()`
- **Problem:** Action hotkeys (`E`, `T`, `B`, `V`, `R`, `Space`) appear only inside hover tooltips. New players on itch.io cannot see keyboard controls at a glance.
- **Tasks:**
  1. Update action button labels in `_bottom_bar()` to include compact key tags: `"[E] Era"`, `"[T] Turret"`, `"[B] Reinforce"`, `"[V] Effects"`, `"[R] Restart"`.
  2. Update `_pause_button.text` in `_build()` to `"[Space] Pause"`.
  3. Add a 1-line compact key strip in `_build_pause_sheet()` below `Actions`: `"Keys: 1-3 Train | Q Special | E Era | T Turret | B Base | A/D Pan"`.
- **Verification:** Open a match and confirm no button clips at `1280x720` in `_bottom_bar()` or `_corner`.

---

### UX-06: Add Fullscreen toggle and F11 shortcut

- **Impact:** High | **Cost:** 45 min
- **Files:** `game/scripts/battle.gd`, `game/scripts/hud.gd`, `game/scenes/main_menu.gd`
- **Symbols:** `save_preferences()`, `_build_pause_sheet()`, `_handle_keys()`
- **Problem:** No fullscreen toggle exists in menus or config. Browser and desktop itch.io players expect a fullscreen option.
- **Tasks:**
  1. Add a shared helper `PresentationSettings.apply_fullscreen(enabled: bool)` in `presentation_settings.gd` (or a static helper) that calls `DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN)` or `WINDOW_MODE_WINDOWED`.
  2. Read `"fullscreen"` (default `false`) from `PresentationSettings.read()` in `main_menu.gd` `_ready()` and apply it at startup.
  3. Add `_pause_buttons["fullscreen"]` toggle button in `_build_pause_sheet()` under `PRESENTATION`.
  4. Bind `KEY_F11` in `hud.gd` `_handle_keys()` and `main_menu.gd` `_unhandled_input()` to toggle fullscreen and save preferences.
  5. Include `"fullscreen"` in `battle.gd` `save_preferences()`.
- **Verification:** Toggle fullscreen in the pause sheet and press `F11`. Confirm `"fullscreen"` is written to `PresentationSettings.FILE_PATH`.

---

### UX-07: Tune unit hit flash curve and add turret hit flash

- **Impact:** Medium | **Cost:** 45 min
- **Files:** `game/scripts/battle.gd`
- **Symbols:** `_sync_views()`, `_apply_damage()`, `HIT_FLASH_COLOUR`
- **Problem:** `hurt_timer` is `0.28` s, which holds `HIT_FLASH_COLOUR` as a flat tint for too long. Turrets do not flash when damaged.
- **Tasks:**
  1. Keep `f.hurt_timer = 0.28` for the `hit` animation cycle, but flash `HIT_FLASH_COLOUR` only while `f.hurt_timer > 0.18` (a crisp `100` ms flash) and lerp back to `Color.WHITE` over the remaining `0.18` s.
  2. Set `target.hurt_timer = 0.12` for `target.kind == "turret"` in `_apply_damage()`.
  3. Apply the same flash tint to turret `Art` or `Body` nodes in `_sync_views()` when `f.hurt_timer > 0.0`.
- **Verification:** Run a duel in headless/windowed mode and verify `modulate` returns to `Color.WHITE` within `0.28` s after hit.

---

### UX-08: Add era-advance base pulse and HUD strip highlight

- **Impact:** Medium | **Cost:** 45 min
- **Files:** `game/scripts/battle.gd`, `game/scripts/hud.gd`
- **Symbols:** `_spawn_era_change()`, `_on_era_advanced()`
- **Problem:** Advancing an era shows a `20` px top banner and 3 dust puffs. The transition feels abrupt on the player's base and HUD.
- **Tasks:**
  1. In `_spawn_era_change(side)`, spawn `5` `FX_SPECIAL` vertical column particles in the new era's accent color around `base.x` (if `not reduced_motion`).
  2. In `hud.gd` `_on_era_advanced(side, era_index)`, flash `_player_accent` (or `_enemy_accent`) width/brightness for `0.6` s when that side advances.
  3. Show the unlocked special name in `_era_cue_label.text` if `side == SIDE_PLAYER`: `"%s REACHED — %s UNLOCKED"`.
- **Verification:** Advance to Era 2 in a match. Confirm `_era_cue` text shows the new era and special name.

---

## Tier 2: Core Polish (1 to 2 Hours Each)

### UX-09: Replace stepped volume buttons with HSlider controls

- **Impact:** High | **Cost:** 1.5 hr
- **Files:** `game/scripts/hud.gd`
- **Symbols:** `_build_pause_sheet()`, `_refresh_pause_buttons()`, `_cycle_master()`, `_cycle_sfx()`, `_cycle_music()`
- **Problem:** The pause sheet uses 4-step cycle buttons for volume. Players expect smooth sliders with exact mute control for Master, Music, SFX, and Ambience.
- **Tasks:**
  1. Replace the 4 volume buttons in `_build_pause_sheet()` with labeled rows (`Label` + `HSlider` + `% Label`).
  2. Configure each `HSlider` with `min_value = 0.0`, `max_value = 1.0`, `step = 0.05`.
  3. Connect `value_changed` on each slider to `AudioDirector.set_master_volume`, `set_music_volume`, `set_sfx_volume`, and `set_ambience_volume`.
  4. Play `"click"` on SFX slider `drag_ended` so the player hears the new SFX level.
  5. Call `_persist_preferences()` on `drag_ended` (not every frame while dragging).
- **Verification:** Drag each slider in the pause sheet. Confirm `AudioDirector` values update and persist to disk on release.

---

### UX-10: Add Settings panel to Main Menu and persist on startup

- **Impact:** High | **Cost:** 1.5 hr
- **Files:** `game/scenes/main_menu.gd`, `game/scripts/audio_director.gd`
- **Symbols:** `_build()`, `_ready()`, `_ui()`
- **Problem:** The Main Menu has no Settings button. `AudioDirector.music_volume` defaults to `0.0`, so new players hear zero music unless they pause mid-match and cycle Music up.
- **Tasks:**
  1. Add a `"Settings"` button in `main_menu.gd` `actions` row next to `"Credits & Licences"`.
  2. Build an overlay `PanelContainer` (`SettingsSheet`) on the main menu with Master, Music, SFX, Ambience `HSlider` controls and the Fullscreen toggle.
  3. Read `PresentationSettings.read(_settings_path)` in `main_menu.gd` `_ready()` and apply all audio volumes and fullscreen mode immediately.
  4. Save updated values to `_settings_path` via `PresentationSettings.write()` when changed in the menu.
  5. Set `AudioDirector.music_volume` default to `0.3` for fresh installs (keep saved `0.0` if user muted it).
- **Verification:** Open Main Menu, adjust Music slider, toggle Fullscreen, quit, and relaunch. Confirm settings restore on startup.

---

### UX-11: Add tapered projectile trails with impact fade-out

- **Impact:** Medium | **Cost:** 1.5 hr
- **Files:** `game/scripts/battle.gd`
- **Symbols:** `_build_projectile_view()`, `_tick_projectiles()`
- **Problem:** Current `Line2D` trails have uniform width and disappear instantly on hit.
- **Tasks:**
  1. In `_build_projectile_view()`, add a `Gradient` to `trail.gradient` fading from `alpha = 0.0` at the tail to `alpha = 0.65` at the projectile head.
  2. Add a `Curve` to `trail.width_curve` tapering from `0.15` at the tail to `1.0` at the head.
  3. Increase trail history from `6` points to `10` points in `_tick_projectiles()`.
  4. On impact (`done`), detach the `Line2D` trail from the projectile and tween its `modulate.a` to `0.0` over `0.12` s before `queue_free()`.
- **Verification:** Fire ranged units with `trail_enabled = true`. Confirm trails taper and fade cleanly without orphan nodes after match end (`_clear_world()`).

---

## Tier 3: Deeper Feel and Telegraphing (2 to 4 Hours Each)

### UX-12: Add presentation-only micro hitstop on heavy hits

- **Impact:** High | **Cost:** 2 hr
- **Files:** `game/scripts/battle.gd`
- **Symbols:** `_process()`, `_apply_damage()`, `_kill()`, `use_special()`
- **Problem:** Heavy siege blows, unit deaths, and Era Specials lack tactile weight. Simulation determinism (`state_fingerprint()`) forbids modifying `step(delta)`.
- **Tasks:**
  1. Add a presentation-only `_hitstop_timer: float = 0.0` in `Battle`.
  2. Trigger `_trigger_hitstop(seconds: float)` only when `not reduced_motion` and `not ended`:
     - `0.03` s on heavy/siege unit kill (`target.bounty >= 40`).
     - `0.045` s on `use_special()`.
  3. In `_process(delta)`, if `_hitstop_timer > 0.0`, decrement `_hitstop_timer -= delta` and skip `step(...)` for that frame while still calling `_tick_shake(delta)`.
  4. Never touch `_hitstop_timer` inside `step(delta)` so headless `step()` tests remain 100% deterministic.
- **Verification:** Run the deterministic golden-match / `sim` suite and confirm `state_fingerprint()` is unchanged.

---

### UX-13: Add enemy Era Special telegraph before impact

- **Impact:** High | **Cost:** 3 hr
- **Files:** `game/scripts/battle.gd`, `game/scripts/hud.gd`
- **Symbols:** `use_special()`, `_apply_special_strikes()`, `step()`, `_on_special_telegraphed()`
- **Problem:** When the AI uses an Era Special, damage lands on the exact same frame as the call. Players have zero warning or visual anticipation.
- **Tasks:**
  1. Add a `pending_specials: Array` list on `Battle` storing `{ "side", "row", "at_positions", "timer" }`.
  2. When `use_special(side)` runs, deduct gold and start cooldown immediately, compute strike `x` positions, and queue a `0.65` s telegraph in `pending_specials` (instead of dealing damage immediately).
  3. Emit a new signal `special_telegraphed(side: int, special_id: String, positions: Array)`.
  4. Render pulsing warning columns (`ColorRect` or `Polygon2D` ground target zones) on `_effect_layer` at each `at` position during the `0.65` s wind-up, plus play a warning sound cue.
  5. In `hud.gd`, show a 1-line alert on `_era_cue` (`"INCOMING ENEMY SPECIAL: %s"`) when `side == SIDE_ENEMY`.
  6. When `timer <= 0.0` inside `step(delta)`, execute the damage loop and spawn `_spawn_special_column()`.
- **Verification:** Let Veteran+ AI fire an Era Special. Confirm `0.65` s warning markers appear on the lane and HUD before damage applies.
