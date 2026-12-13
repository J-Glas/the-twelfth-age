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

`kite_range` 70 sits beyond every melee reach (10-18) and every siege reach (up to 46), so a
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

## What changed

1. `game/data/units.json` — `mythic_sun_archer` gains `"kite_range": 70` and a blurb that
   names the role. No other row changes; `kite_range` defaults to 0, which is "never kite",
   so every other unit's behaviour is byte-identical.
2. `game/scripts/battle.gd` — `Fighter.kite_range`, loaded from the row in `_spawn_unit`;
   `_unit_think` retreated via `_move` with an explicit direction when the nearest enemy is
   inside `kite_range`, and still fires when its target is in range. Data-driven: the
   script contains no unit id.
3. `tests/sun_archer_check.py` — new Python check: the data declares the role on exactly one
   unit, and a faithful port of the combat rules shows the Sun Archer behaves distinctly
   from a non-kiting ranged unit in a simulated fight.

## Verification

- `python -m pytest tests/sun_archer_check.py` (also runnable as
  `python tests/sun_archer_check.py`): data checks plus four simulated duels
  (Sun Archer vs Temple Guard, vs a non-kiting clone of itself, vs Plasma Blade Trooper,
  vs Arcane Alchemist).
- `python tests/balance_check.py` must stay green (the new field is data, no script names a
  unit id, no stat signature changed).
- Godot suites (`tests/run_suites.ps1 -Suite all` on a machine with `tools/godot/`,
  Windows-only in this sandbox): the `duel` matrix and the golden-match fingerprint are
  *expected to change* — that is the instrument recording the new role. Re-record with
  `-Suite duel` (rewrites `reports/duel_matrix.json`, whose `units_sha256` pin follows
  `units.json`) and `-Suite sim` / the fingerprint suite (rewrites `docs/GOLDEN_MATCH.json`).
  Until then those two suites fail on the pin by design, not by defect.
