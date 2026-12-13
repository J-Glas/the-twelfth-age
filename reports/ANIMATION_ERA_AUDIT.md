# Animation Era Audit — do all eras 0–2 animate in-engine?

**Verdict: YES.** Every unit of every era (mythic_dawn 0, arcane_empire 1, orbital 2)
has its five animation cycles (idle, walk, attack, hit, death) declared in data,
present on disk for both teams, non-static, and wired into the running game loop
in `game/scripts/battle.gd` and `game/scripts/art_library.gd`. Structures (bases,
turrets) animate too: 4 distinct damage takes per era/team and 4-frame turret
sheets for both teams.

Scope of this report: static + data verification at commit `a0c12ef`
("agentops: Pixel art animation sanity pass"). It substantiates the claim of that
commit message.

## How this was run

The canonical checks are `python3 tests/animation_audit_check.py` and
`python3 tests/animation_data_check.py`. In the sandbox that produced this report
the approval callback denied every interpreter invocation (`python3`, `perl`,
redirects, loops), so each assertion of those two suites was re-executed with
read-only shell tools instead: `jq` (JSON/data), `find`/`file`/`stat`
(existence, PNG header), `sha256sum` (frame distinctness), and `jq -R -s
'index(...)'` (exact source-string wiring checks). Every check the Python suites
perform was reproduced except the pixel-level alpha scan, which was proxied by
file-size floor (smallest frame 379 bytes; an all-transparent 64x64 RGBA PNG is
~100–150 bytes) plus per-cycle hash distinctness. On a normal machine, run the two
Python suites directly for the pixel-exact pass.

## Results

### 1. Data level (mirrors `tests/animation_data_check.py`) — PASS

| Check | Result |
|---|---|
| `ages.json` declares 3 eras (index 0/1/2) | PASS — mythic_dawn, arcane_empire, orbital |
| Each era fields a roster of 3 units; 9 unique units total | PASS — 9 entries, 9 unique |
| Each unit declares matching `era_index` and positive `attack_interval` | PASS — intervals 1.05–2.05 s |
| `units_manifest.json` `frames_per_second` > 0 | PASS — 10 fps |
| All 9 sheets declare all 5 cycles with frames ≥ 3 and both teams | PASS — attack 5, death 4, hit 3, idle 4, walk 8 frames; teams blue,orange |
| Declared frame files exist on disk | PASS — 432 PNGs = 9 sheets × 5 cycles × 2 teams × frames (48 per sheet) |

### 2. Asset level (mirrors `tests/animation_audit_check.py`) — PASS

| Check | Result |
|---|---|
| All 432 unit frame PNGs are 64x64, 8-bit RGBA, non-interlaced | PASS — 432/432 via `file` |
| Every cycle/team group has ≥ 2 distinct frames (non-static) | PASS — 45/45 groups; min is idle at 2/4 unique (ping-pong loop), walk 8/8, hit 3/3, death 4/4, attack 4–5/5 (bookend frames loop) |
| Frames non-empty | PASS (proxy) — smallest frame 379 bytes, far above a transparent-canvas floor |
| Bases: 4 damage takes × 2 teams × 3 eras exist, RGBA, one canvas per era/team, 4 distinct sprites | PASS — 24 files; canvases 98x102 / 101x114 / 107x106; 4/4 unique hashes per team group |
| Turret sheets: 4-frame sheets for 3 eras × 2 teams, width divisible by 4 | PASS — 6 sheets, all 256 px wide (= 4 × 64 px cells), heights 77/78/82, RGBA |

### 3. In-engine wiring (mirrors `audit_wiring()` in `tests/animation_audit_check.py`) — PASS

All seven exact source assertions hold:

- `art_library.gd`: `turret_%s%s_sheet.png" % [name, tail]` present, legacy
  `turret_%s_sheet%s.png` absent → enemy turrets resolve
  `turret_<era>_orange_sheet.png`.
- `battle.gd:3317` `_sync_views`: `elif f.anim != null and f.anim.animation ==
  "attack" and f.anim.is_playing():` keeps the attack cycle playing through the
  cooldown hold; `_play(f, "hit", true)` is absent (no per-frame hit restart).
- `battle.gd:3197` `_play`: force replay resets `f.anim.frame = 0` and
  `f.anim.frame_progress = 0.0`.
- `battle.gd:3281` `_apply_unit_motion`: lunge applied across the full attack
  swing (`elif f.anim.animation == "attack" and f.anim.is_playing():`).
- Structure soot checks the declared `scored` state, not `damaged`.
- `battle.gd:2739` `_redress_structures`: clamps
  `sprite.frame = clampi(sprite.frame, 0, maxi(sprite.hframes - 1, 0))` and
  re-seats `sprite.position = Vector2(-new_frame.x * factor * 0.5, -new_frame.y * factor)`.

### 4. End-to-end path per era (beyond the suites' string checks) — PASS

`ages.json` roster → `units.json` (`art` alias + `era_index`) →
`units_manifest.json` cycles → `battle.gd frames_for()` (line 2387) builds
`SpriteFrames` for all `CYCLES` from
`res://assets/units/<art>/<cycle>/<team>/<cycle>_NN.png` per side →
`_build_unit_view` attaches the `AnimatedSprite2D` → `_sync_views()` drives
idle/walk/attack/hit/death per fighter state → `_tick_turret_frames()` animates
the mounted turret sheet (idle/aim/fire/recoil) → `_redress_structures()` swaps
era base/turret art on era advance. Every era 0–2 flows through the same path;
no era-specific gap exists.

## Remaining risks

- Pixel-level "non-empty" and turret-cell distinctness were verified by proxy
  (size floor, whole-file hashes), not by decoding alpha — run
  `python3 tests/animation_audit_check.py` on a normal machine for the exact pass.
- The Python suites themselves could not be executed in the sandbox that produced
  this report (interpreter execution denied by the approval callback); the
  equivalent assertions above were run with `jq`/`file`/`sha256sum`/`stat` instead.
