# Animation audit — eras 0-2 (mythic_dawn, arcane_empire, orbital)

Scope: every unit cycle (`idle`, `walk`, `attack`, `hit`, `death`) for all 9 units x 2 teams, plus
turret frame machine and base damage states. No new art, no new units.

## Method
- Read `Battle.frames_for`, `_cycle_speed`, `_play`, `_fire`, `_apply_damage`, `_kill`,
  `_unit_think`, `_sync_views`, `_tick_turret_frames` against the model in
  `tests/test_animation_state_machine.py`.
- Extended that model from one representative unit per era to **all nine units on both teams**
  and added `FullLifecycleSequenceTest`: a scripted frame-sequence run (walk -> hit -> idle ->
  attack -> death) asserting each cycle plays, visits every frame (attack/walk/death), loops only
  idle/walk, ends death on its last frame, and finishes before the 1.4 s corpse removal.

## Findings
No broken or missing state was found in the code or data: all 9 units declare 5/4/3/4/8-frame
cycles on disk for blue and orange, attack length equals `attack_interval` (REQ-G05), hit
returns to idle/walk, death settles and does not restart, the kiting Sun Archer keeps its
swing while retreating, and turrets cycle idle -> aim -> fire -> recoil. No game code changed.

## Results (Linux, no Godot binary available)
- `python3 tests/test_animation_state_machine.py` - 17 tests OK
- `python3 tests/animation_audit_check.py` - 327 checks, 0 failures
- `python3 tests/animation_data_check.py` - 609 checks, 0 failures

## Non-blocking manual (Windows)
- In-engine hook `game/tests/animation_playback.gd` (via `run_suites.ps1 -Suite all`) drives
  every unit through walk/hit/idle/attack/death; it could not run here.
- Visual check: start a match per era, watch each unit walk, trade blows, take a hit and die;
  confirm no frozen pose and no attack replay during cooldown.
