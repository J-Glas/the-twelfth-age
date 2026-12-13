"""Sun Archer role checks (issue #24): the kiting archer, in data and in a simulated fight.

The design note is docs/decisions/2026-12-13-sun-archer-kiting-role.md. The role: while the
nearest enemy is closer than the unit's `kite_range`, the Sun Archer falls back from it and
still fires at whatever is in `attack_range`. The previous fix attempt was a stat bump, which
the duel matrix showed to be the wrong instrument (issue #18 decision); this suite therefore
checks behaviour, not numbers.

Two halves:
  1. data - `kite_range` exists on exactly one unit, the Sun Archer, and sits between 0 and
     its attack range; `battle.gd` reads the field generically and never names the unit.
  2. simulation - a faithful port of the 1v1 combat rules of game/scripts/battle.gd (gap
     targeting, cooldowns, projectile flight, the balance.json armour matrix, lane clamps)
     plays four duels and asserts the Sun Archer behaves distinctly from a non-kiting
     ranged unit with identical stats, and that its declared counterplay still answers it.

Run:
    python -m pytest tests/sun_archer_check.py
    python tests/sun_archer_check.py
Exit code 0 means every check passed; 1 means at least one failed.
"""

from __future__ import annotations

import json
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "game" / "data"
SCRIPTS = ROOT / "game" / "scripts"

SUN_ARCHER = "mythic_sun_archer"

DT = 1.0 / 60.0
DUEL_SECONDS = 90.0
APPROACH_OFFSET = 150.0  # same as game/tests/duel.gd


def load(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


# --- the combat rules, ported from game/scripts/battle.gd ------------------------------
# Only what a 1v1 duel in the middle of the lane reads: `_unit_think` (acquire, kite, advance,
# hold, fire), `_move` with its lane clamp, `_tick_projectiles` (straight shot, hits at 10 px
# or on passing the target), and `_apply_damage` with the balance.json multiplier.


class Body:
    def __init__(self, row: dict, side: int, x: float, width: float, radius: float) -> None:
        self.side = side
        self.x = x
        self.radius = radius
        self.health = float(row["health"])
        self.max_health = self.health
        self.damage = float(row["damage"])
        self.attack_range = float(row["attack_range"])
        self.attack_interval = float(row["attack_interval"])
        self.move_speed = float(row["move_speed"])
        self.kite_range = float(row.get("kite_range", 0))
        self.projectile = bool(row.get("projectile", False))
        self.projectile_speed = float(row.get("projectile_speed", 400))
        self.splash_radius = float(row.get("splash_radius", 0))
        self.attack_type = str(row.get("attack_type", ""))
        self.armor_class = str(row.get("armor_class", ""))
        self.alive = True
        self.cooldown = 0.0
        self.low = 50.0
        self.high = width - 50.0
        self.retreated = False

    def gap_to(self, other: "Body") -> float:
        # Distances are gaps: empty pixels between bodies, not centre distance (battle.gd).
        return abs(other.x - self.x) - (other.radius + self.radius)


def simulate(a_row: dict, b_row: dict, multipliers: dict) -> dict:
    """One duel, both units walking in from APPROACH_OFFSET like game/tests/duel.gd does."""
    width = 2560.0
    radius = 40.0  # balance.json battlefield.unit_radius
    mid = width * 0.5
    a = Body(a_row, 0, mid - APPROACH_OFFSET, width, radius)
    b = Body(b_row, 1, mid + APPROACH_OFFSET, width, radius)
    bodies = [a, b]
    projectiles: list[dict] = []
    min_gap = float("inf")
    elapsed = 0.0

    def multiplier(attack_type: str, armor_class: str) -> float:
        return float(multipliers.get(attack_type, {}).get(armor_class, 1.0))

    def damage(target: Body, amount: float, attack_type: str) -> None:
        target.health -= amount * multiplier(attack_type, target.armor_class)
        if target.health <= 0.0:
            target.alive = False

    steps = int(round(DUEL_SECONDS / DT))
    for _ in range(steps):
        if not (a.alive and b.alive):
            break
        elapsed += DT
        min_gap = min(min_gap, a.gap_to(b))
        for f in bodies:
            if not f.alive:
                continue
            f.cooldown = max(0.0, f.cooldown - DT)
            enemy = b if f is a else a
            target = enemy if enemy.gap_to(f) <= f.attack_range else None
            threat = enemy  # the only enemy there is
            if f.kite_range > 0.0 and threat.gap_to(f) < f.kite_range:
                # Same rule as battle.gd `_away_from`: away from the threat, side only
                # breaks an exact tie (never happens in a duel).
                direction = -1.0 if threat.x > f.x else 1.0
                before = f.x
                f.x = min(max(f.x + direction * f.move_speed * DT, f.low), f.high)
                if (f.side == 0 and f.x < before) or (f.side == 1 and f.x > before):
                    f.retreated = True
            elif target is None:
                direction = 1.0 if f.side == 0 else -1.0
                f.x = min(max(f.x + direction * f.move_speed * DT, f.low), f.high)
            # else: hold
            if target is not None and f.cooldown <= 0.0:
                f.cooldown = f.attack_interval
                if f.projectile:
                    projectiles.append({
                        "side": f.side, "x": f.x, "target": target,
                        "speed": f.projectile_speed, "damage": f.damage,
                        "attack_type": f.attack_type,
                    })
                else:
                    damage(target, f.damage, f.attack_type)
        for p in list(projectiles):
            target: Body = p["target"]
            if not target.alive:
                projectiles.remove(p)
                continue
            direction = 1.0 if p["x"] < target.x else -1.0
            p["x"] += direction * p["speed"] * DT
            if abs(target.x - p["x"]) <= 10.0 or direction * (p["x"] - target.x) > 0.0:
                damage(target, p["damage"], p["attack_type"])
                projectiles.remove(p)

    return {
        "a_alive": a.alive, "b_alive": b.alive,
        "a_health": max(a.health, 0.0), "b_health": max(b.health, 0.0),
        "min_gap": min_gap, "a_retreated": a.retreated, "b_retreated": b.retreated,
        "seconds": elapsed,
    }


# --- checks ------------------------------------------------------------------------------


def test_data_declares_kiting_on_exactly_the_sun_archer() -> None:
    units = load("units.json")["units"]
    by_id = {row["id"]: row for row in units}
    sun = by_id[SUN_ARCHER]
    kite = float(sun.get("kite_range", 0))
    assert 0.0 < kite < float(sun["attack_range"]), \
        f"{SUN_ARCHER} kite_range {kite} must sit between 0 and attack_range {sun['attack_range']}"
    others = [row["id"] for row in units
              if row["id"] != SUN_ARCHER and float(row.get("kite_range", 0)) > 0.0]
    assert not others, f"units other than the Sun Archer declare kite_range: {others}"
    ranged = [row["id"] for row in units
              if row.get("role") == "ranged" and row["id"] != SUN_ARCHER]
    assert ranged, "the roster must still hold other ranged units to be distinct from"
    for unit_id in ranged:
        assert float(by_id[unit_id].get("kite_range", 0)) == 0.0, \
            f"{unit_id} kites too; the Sun Archer would not be distinct from other ranged units"


def test_battle_script_reads_kite_range_from_data_without_naming_the_unit() -> None:
    script = (SCRIPTS / "battle.gd").read_text(encoding="utf-8")
    assert 'row.get("kite_range"' in script, \
        "battle.gd must load kite_range from the unit row, not from a constant"
    assert SUN_ARCHER not in script, \
        "battle.gd must not name the Sun Archer by id (tests/balance_check.py enforces this)"
    assert '"retreat"' in script, "the kite branch must be reachable in _unit_think"


def test_sun_archer_kites_and_wins_against_a_slower_melee() -> None:
    units = {row["id"]: row for row in load("units.json")["units"]}
    multipliers = load("balance.json")["combat"]["multipliers"]
    duel = simulate(units[SUN_ARCHER], units["mythic_hoplite"], multipliers)
    hoplite_range = float(units["mythic_hoplite"]["attack_range"])
    assert duel["a_alive"] and not duel["b_alive"], \
        f"the kiting Sun Archer should beat the slower Temple Guard: {duel}"
    assert duel["a_retreated"], f"the Sun Archer never fell back: {duel}"
    assert duel["min_gap"] > hoplite_range, \
        f"the Sun Archer was reached in melee: min gap {duel['min_gap']:.1f} " \
        f"vs hoplite range {hoplite_range}"


def test_a_non_kiting_ranged_clone_loses_that_same_duel() -> None:
    # The distinctness proof: identical stats, kite_range 0 (how every other ranged unit
    # behaves). It holds and fires, the melee walks through its range and kills it.
    units = {row["id"]: row for row in load("units.json")["units"]}
    multipliers = load("balance.json")["combat"]["multipliers"]
    clone = dict(units[SUN_ARCHER])
    clone["kite_range"] = 0
    duel = simulate(clone, units["mythic_hoplite"], multipliers)
    assert not duel["a_alive"] and duel["b_alive"], \
        f"the hold-and-fire clone should lose to the Temple Guard: {duel}"
    assert not duel["a_retreated"], "the clone cannot retreat, that is the point"


def test_a_faster_melee_still_counters_the_kiter() -> None:
    units = {row["id"]: row for row in load("units.json")["units"]}
    multipliers = load("balance.json")["combat"]["multipliers"]
    blade = units["orbital_blade"]
    assert float(blade["move_speed"]) > float(units[SUN_ARCHER]["move_speed"]), \
        "the counter relies on the Plasma Blade Trooper being faster than the Sun Archer"
    duel = simulate(units[SUN_ARCHER], blade, multipliers)
    assert not duel["a_alive"] and duel["b_alive"], \
        f"a faster melee must still pin the kiting archer: {duel}"


def test_a_longer_reach_gun_still_counters_the_kiter() -> None:
    units = {row["id"]: row for row in load("units.json")["units"]}
    multipliers = load("balance.json")["combat"]["multipliers"]
    alchemist = units["arcane_alchemist"]
    assert float(alchemist["attack_range"]) > float(units[SUN_ARCHER]["attack_range"]), \
        "the counter relies on the Arcane Alchemist outranging the Sun Archer"
    duel = simulate(units[SUN_ARCHER], alchemist, multipliers)
    assert not duel["a_alive"] and duel["b_alive"], \
        f"a longer-reach gun must still beat the kiting archer: {duel}"


# --- standalone runner (the repo's other checks are scripts; this one is also pytest-able) -


def main() -> int:
    tests = [(name, fn) for name, fn in sorted(globals().items())
             if name.startswith("test_") and callable(fn)]
    failures: list[str] = []
    for name, fn in tests:
        try:
            fn()
            print(f"ok    {name}")
        except AssertionError as exc:
            failures.append(name)
            print(f"FAIL  {name}  {exc}")
            traceback.print_exc()
    print(json.dumps({
        "suite": "sun_archer",
        "checks": len(tests),
        "failures": len(failures),
        "failed": failures,
        "status": "PASS" if not failures else "FAIL",
    }))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
