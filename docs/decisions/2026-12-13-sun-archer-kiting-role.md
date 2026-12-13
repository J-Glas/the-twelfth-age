# Decision: the Sun Archer is a kiting archer, not a bigger stat line

- **Date:** 2026-12-13
- **Decided by:** engineering (agent, issue #24). The starting point is the measurement in
  `docs/decisions/2026-12-13-default-tier-and-fun-check.md`: `mythic_sun_archer` wins 0 of 16
  duel pairings, and the stat bump that would fix the duel matrix breaks REQ-G04. The unit
  needs a lane role the duel harness cannot see, not bigger numbers.
- **Status:** Implemented. `game/data/units.json` declares `kite_range` on
  `mythic_sun_archer` only; `game/scripts/battle.gd` reads it generically, so no script names
  the unit (the `balance` suite enforces that). `tests/sun_archer_check.py` simulates the
  role and asserts the behaviour.

## The role

**Mobile kiting archer.** The Sun Archer fights from range and *keeps* its range: while any
enemy is closer than its `kite_range`, it falls back away from that enemy instead of
advancing or holding, and it still fires at whatever is inside its `attack_range`. The shot,
not the stance, is the weapon.

| Identity element | Value |
| --- | --- |
| Range | `attack_range` 158 (gap), projectile — fires over a melee front line |
| Ability trigger | data field `kite_range` (70): nearest enemy gap below it -> retreat, firing continues |
| Counterplay | a melee faster than its `move_speed` 54 (e.g. the Plasma Blade Trooper at 66) closes and pins it; a longer-reach ranged (Alchemist 176, Railgun 250) outranges it; `cloth` armour means pierce and slash hurt it (1.3x / 1.2x) |

`kite_range` 70 sits beyond every melee reach (10-12: Temple Guard 10, Aegis Paladin 10,
Plasma Blade Trooper 12) and every siege reach (14-42: War Automaton 14, Cyber-Colossus 18,
Minotaur 42; 46 is the Minotaur's `splash_radius`, not a reach), so a
slower melee body can never touch it; it is below `attack_range` 158, so the archer still
shoots while falling back.

## Why not a stat bump

Recorded in the issue #18 decision (same date): raising health/damage/range moves the archer
enough to matter in duels but turns `REQ-G04` red (Grandmaster beaten by the same basic play),
because a 1v1 duel cannot see what the role is for — shooting from behind a melee front while
falling back. The mechanic gives the unit a distinct observable behaviour instead: in a
simulated fight the Sun Archer keeps its distance and wins the duel against a slower melee
unit that would kill a hold-and-fire archer with identical stats, and it still loses to the
faster melee and the longer-reach gun, which is exactly the counterplay above.

## The retreat is bounded, twice

A kiting retreat is only safe while it stays in the middle of the lane. While the nearest
enemy is inside `kite_range` the archer falls back at its full `move_speed`, and a chaser
close behind (the Temple Guard at 52 against the archer's 54) keeps the gap pinned just
under 70 - so the whole fight drifts toward the archer's own base at nearly the chaser's
speed. Unbounded, a mid-lane 1v1 against a slow high-HP body (Minotaur, Aegis Paladin, War
Automaton, Cyber-Colossus) walks the chaser into the own base's retaliation envelope
(100 px past the base edge, i.e. x <= 330 or x >= 2230) and into base contact, which is
exactly what REQ-G02 forbids the duel harness from ever seeing. Two bounds close it:

1. **Spawn-line clamp** - `_move` clamps a unit on its own side of the lane at its spawn x
   (`player_spawn_x` 200 for SIDE_PLAYER, `enemy_spawn_x` 2360 for SIDE_ENEMY) instead of
   the field edge (50 / width-50). A unit can therefore never retreat behind its own spawn
   line, whatever the data says.
2. **Retreat budget** - the data field `retreat_limit` (800 px on the Sun Archer, 0 =
   unlimited) caps how far a kiting unit may fall back in total; once the budget is spent it
   stands and lets its shots answer. 800 keeps a mid-lane duel against the slow high-HP
   bodies out of the base envelope (the cornered archer stops around x=330, so even the
   longest chaser stops well past x=330) while still letting the archer out-retreat the
   Temple Guard to the kill.

`_away_from` now always returns the direction toward the unit's own base, so the exact-tie
case can never send the archer forward toward the enemy base, `_nearest_threat` only reads
enemy units (immobile structures do not trigger kiting), and `_unit_think` runs that
field-wide scan only for units with `kite_range > 0`.

## What changed

1. `game/data/units.json` — `mythic_sun_archer` gains `"kite_range": 70`, `"retreat_limit": 800`
   and a blurb that names the role. No other row changes; `kite_range` defaults to 0, which
   is "never kite", so every other unit's behaviour is byte-identical.
2. `game/scripts/battle.gd` — `Fighter.kite_range` / `Fighter.retreat_limit`, loaded from the
   row in `_spawn_unit`; `_unit_think` retreats via `_move` toward its own base while the
   nearest enemy unit is inside `kite_range` and the retreat budget lasts, and still fires
   when its target is in range; `_move` clamps at the own-side spawn x. Data-driven: the
   script contains no unit id.
3. `tests/sun_archer_check.py` — the Python check: the data declares the role on exactly one
   unit, a faithful port of the combat rules (both bases and their retaliation included,
   exactly as `game/tests/duel.gd` stages a duel) shows the Sun Archer behaves distinctly
   from a non-kiting ranged unit, and every mid-lane pairing of the nine roster units on
   both lane sides resolves inside the window with no base damage, no base retaliation and
   no retreat behind the Sun Archer's own spawn line.

## Verification

- `python -m pytest tests/sun_archer_check.py` (also runnable as
  `python tests/sun_archer_check.py`): data checks plus simulated duels
  (Sun Archer vs Temple Guard, vs a non-kiting clone of itself, vs Plasma Blade Trooper,
  vs Arcane Alchemist) and the full 81-pairing mid-lane matrix with both bases on the
  field. The matrix assertions are the Python mirror of what REQ-G02 holds `duel.gd` to:
  zero base damage and zero base retaliation in every duel, so the bounded retreat keeps
  the requirement green instead of trading it for the role.
- `python tests/balance_check.py` must stay green (the new fields are data, no script names a
  unit id, no stat signature changed).
- Godot suites (`tests/run_suites.ps1 -Suite all` on a machine with `tools/godot/`,
  Windows-only in this sandbox): the `duel` matrix and the golden-match fingerprint are
  *expected to change* — that is the instrument recording the new role. Re-record with
  `-Suite duel` (rewrites `reports/duel_matrix.json`, whose `units_sha256` pin follows
  `units.json`) and `-Suite sim` / the fingerprint suite (rewrites `docs/GOLDEN_MATCH.json`).
  Until then those two suites fail on the pin by design, not by defect.
