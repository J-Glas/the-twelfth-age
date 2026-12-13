# Decision 2026-12-13 — the Sun Archer's lane role (issue #24)

## The role in one sentence

The Sun Archer is Mythic Dawn's unarmoured-body hunter: a fragile fire shooter that
stands behind the melee front, prefers to shoot cloth-armoured bodies over anything else
in reach, and is deliberately wasted on plate and shields.

## Why a role and not a stat line

`docs/decisions/2026-12-13-default-tier-and-fun-check.md` measured the Sun Archer as the
roster outlier in the duel matrix and rejected the stat bump (`health`/`damage`/
`attack_range`/`attack_interval`) because the numbers that would make it matter break
REQ-G04 at the top of the difficulty ladder. The duel harness also cannot see the one thing the unit is for:
reach behind a melee front. So the answer is expressed as a role — a counter relationship
plus a positioning rule plus a targeting preference — and not as bigger numbers. No stat
in `game/data/units.json` changed in this decision.

## The counter relationship

The Sun Archer's `attack_type` is `fire` and its own `armor_class` is `cloth`
(`game/data/units.json`, row `mythic_sun_archer`). What fire does to each armour class
is declared in `game/data/balance.json` under `combat.multipliers`: it beats `cloth` and
is wasted on `plate` and `shielded`. That matrix is the whole counter — the multipliers
were already there, the missing piece was that nothing in the rules *used* them as a
preference.

## Positioning

Ranged fire over the front line is already the simulation's rule
(`docs/GAME_DESIGN_SPEC.md` §2: ranged units fire over frontline allies), and the Sun
Archer's `attack_range` is a gap, so it reaches what a melee body in front of it cannot
be reached by in return. Its `cloth` armour is the price of that position: anything that
arrives deletes it, which is why it must not be the front line.

## How it differs from the other ranged units

- **Arcane Alchemist** (era 1): fire damage with a splash radius — the anti-pack answer
  that punishes a clumped lane, not the single-body hunter.
- **Railgun Marksman** (era 2): energy damage from further away than anything can answer,
  itself `shielded` — the siege-of-one answer, not the fragile cloth hunter.
- The Sun Archer is the only unit that declares `preferred_target`, so the only one whose
  own targeting rule actively hunts the armour its attack type counters.

## Implementation

- `game/data/units.json`: `mythic_sun_archer` declares `"preferred_target": "cloth"` (a
  declared armour class) and `"kite_radius": 70`, and its blurb states the role in words.
- `game/data/balance.json`: `combat.target_preference_bonus` is the score bonus a
  preferred target earns; it only has to exceed any gap inside the weapon's range.
- `game/scripts/battle.gd`: `Fighter.preferred_target` is copied from the row in
  `_spawn_unit`, and `_acquire_target` subtracts the bonus from a candidate wearing the
  preferred armour class. Bodies without a declared preference (every other unit, every
  turret, every base) target exactly as before. No unit id appears in the script.
- `tests/sun_archer_role_check.py` asserts the role: the declared preference is a real
  counter (the multiplier against the preferred class beats 1.0 and against plate and
  shielded does not), the targeting code reads the preference, the bonus dominates any
  in-range gap, and the other ranged units keep their different answers.

## The movement trait: kiting

The targeting preference says *what* the Sun Archer shoots; the kite radius says *how it
survives being reached*. `kite_radius: 70` in the Sun Archer's row is read into
`Fighter.kite_radius` by `_spawn_unit`, and `_unit_think` asks `_kite_threat` for the
nearest living enemy inside that radius. When one is found the archer backs away at its
`move_speed` instead of standing in `hold`, and still fires when its cooldown is ready -
a skirmisher, not a statue. The radius is well inside its own 158 attack range, so the
archer keeps shooting while it retreats, and it is short enough that a body cornered at
its own base edge (the lane clamps at x=50) is still caught: slow melee (Temple Guard 52,
Minotaur 39) never closes the gap, while the era 2 Plasma Blade (66) walks through it.
That is the whole distinction from the other ranged units: the Alchemist is the anti-pack
splash answer, the Railgun Marksman is the extreme-reach single-target answer, and the
Sun Archer is the fragile mobile skirmisher that hunts cloth and keeps melee at arm's
length. The trait is data (`kite_radius` on the row); 0 - every other unit, turret and
base - means no kiting, and no unit id appears in the script.

## Verification

See the PR description. The Python checks run with
`tools/venv/Scripts/python.exe tests/sun_archer_role_check.py` (and
`tests/balance_check.py`, `ruff check tests/`) on the Windows runner. Because a targeting
rule changed and the golden match fields Sun Archers, `tests/run_suites.ps1 -Suite all`
must be re-run on Windows; if the sim/duel fingerprints moved,
`docs/GOLDEN_MATCH.json` and `reports/duel_matrix.json` are re-recorded with the
Godot headless commands their own headers document, in the same commit.
