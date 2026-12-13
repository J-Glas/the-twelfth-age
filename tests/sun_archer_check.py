"""Sun Archer role checks (issue #24): the kiting archer, in data and in a simulated fight.

The design note is docs/decisions/2026-12-13-sun-archer-kiting-role.md. The role: while the
nearest enemy unit is closer than the unit's `kite_range`, the Sun Archer falls back toward
its own base and still fires at whatever is in `attack_range`. The retreat is bounded twice:
the lane clamp in `_move` never lets a unit move behind its own spawn line, and the data
field `retreat_limit` caps how far it may fall back in total, so a mid-lane duel can never
drag the chasing opponent into the own base's retaliation envelope. The previous fix attempt
was a stat bump, which the duel matrix showed to be the wrong instrument (issue #18
decision); this suite therefore checks behaviour, not numbers.

Two halves:
  1. data - `kite_range` exists on exactly one unit, the Sun Archer, and sits between 0 and
     its attack range; `retreat_limit` exists on it too; `battle.gd` reads both fields
     generically and never names the unit.
  2. simulation - a faithful port of the 1v1 combat rules of game/scripts/battle.gd (gap
     targeting, the per-side spawn-line clamp, the retreat budget, cooldowns, projectile
     flight, the balance.json armour matrix, both bases with their retaliation, exactly as
     game/tests/duel.gd sets the stage) plays the duels and asserts the Sun Archer behaves
     distinctly from a non-kiting ranged unit with identical stats, that its declared
     counterplay still answers it, and that no mid-lane duel of any roster pairing on either
     lane side ever damages a base, triggers base retaliation, retreats the Sun Archer behind
     its own spawn line, or fails to resolve inside the duel window.

Run:
    python -m pytest tests/sun_archer_check.py
    python tests/sun_archer_check.py
Exit code 0 means every check passed; 1 means at least one failed.
"""

from __future__ import annotations

import json
import math
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "game" / "data"
SCRIPTS = ROOT / "game" / "scripts"

SUN_ARCHER = "mythic_sun_archer"

DT = 1.0 / 60.0
DUEL_SECONDS = 90.0
APPROACH_OFFSET = 150.0  # same as game/tests/duel.gd

SIDE_PLAYER = 0
SIDE_ENEMY = 1


def load(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


# --- the combat rules, ported from game/scripts/battle.gd ------------------------------
# Only what a 1v1 duel in the middle of the lane reads: `_tick_fighters` with
# `_base_retaliate` for both bases and `_unit_think` (acquire, kite within the retreat
# budget, advance, hold, fire) for the units, `_move` with its per-side spawn-line clamp,
# `_away_from`, `_acquire_target`, `_tick_projectiles` (straight shot, hits at 10 px or on
# passing the target), and `_apply_damage` with the balance.json multiplier and splash.


class Body:
    """One fighter on the field: a unit or a base (battle.gd `Fighter`)."""

    def __init__(self, row: dict, side: int, x: float, bounds: dict, kind: str = "unit") -> None:
        self.kind = kind
        self.side = side
        self.x = x
        self.radius = float(bounds["base_radius"] if kind == "base" else bounds["unit_radius"])
        self.health = float(row["health"])
        self.max_health = self.health
        self.damage = float(row["damage"])
        self.attack_range = float(row["attack_range"])
        self.attack_interval = float(row["attack_interval"])
        self.move_speed = float(row.get("move_speed", 0.0))
        self.kite_range = float(row.get("kite_range", 0.0))
        self.retreat_limit = float(row.get("retreat_limit", 0.0))
        self.retreat_used = 0.0
        self.projectile = bool(row.get("projectile", False))
        self.projectile_speed = float(row.get("projectile_speed", 400))
        self.splash_radius = float(row.get("splash_radius", 0.0))
        self.attack_type = str(row.get("attack_type", ""))
        self.armor_class = str(row.get("armor_class", ""))
        self.alive = True
        self.cooldown = 0.0
        self.state = "advance"
        self.retreated = False
        # battle.gd `_move`: a unit never moves behind its own spawn line, so the bound on
        # its own side of the lane is the spawn x, not the field edge.
        width = float(bounds["width"])
        self.low = float(bounds["player_spawn_x"]) if side == SIDE_PLAYER else 50.0
        self.high = float(bounds["enemy_spawn_x"]) if side == SIDE_ENEMY else width - 50.0

    def gap_to(self, other: "Body") -> float:
        # Distances are gaps: empty pixels between bodies, not centre distance (battle.gd).
        return abs(other.x - self.x) - (other.radius + self.radius)


def simulate(a_row: dict, b_row: dict, balance: dict, base_health: float) -> dict:
    """One mid-lane duel, both units walking in from APPROACH_OFFSET like game/tests/duel.gd
    does, with both bases on the field exactly as the real battlefield places them."""
    bounds = balance["battlefield"]
    match = balance["match"]
    multipliers = balance["combat"]["multipliers"]
    width = float(bounds["width"])
    mid = width * 0.5

    def make_base(side: int) -> Body:
        row = {
            "health": base_health,
            "damage": match["base_retaliation_damage"],
            "attack_range": match["base_retaliation_range"],
            "attack_interval": match["base_retaliation_interval"],
            "attack_type": "neutral",
            "armor_class": "neutral",
        }
        x = float(bounds["player_base_x"] if side == SIDE_PLAYER else bounds["enemy_base_x"])
        return Body(row, side, x, bounds, kind="base")

    a = Body(a_row, SIDE_PLAYER, mid - APPROACH_OFFSET, bounds)
    b = Body(b_row, SIDE_ENEMY, mid + APPROACH_OFFSET, bounds)
    player_base = make_base(SIDE_PLAYER)
    enemy_base = make_base(SIDE_ENEMY)
    entities = [player_base, enemy_base, a, b]
    projectiles: list[dict] = []
    min_gap = math.inf
    elapsed = 0.0
    retaliations = 0

    def multiplier(attack_type: str, armor_class: str) -> float:
        return float(multipliers.get(attack_type, {}).get(armor_class, 1.0))

    def damage(attacker_side: int, target: Body, amount: float, attack_type: str,
               splash: float = 0.0) -> None:
        if not target.alive:
            return
        scaled = amount * multiplier(attack_type, target.armor_class)
        target.health -= scaled
        if splash > 0.0:
            for e in entities:
                if e is target or not e.alive or e.side == attacker_side:
                    continue
                if abs(e.x - target.x) <= splash + e.radius:
                    e.health -= scaled * 0.6
                    if e.health <= 0.0:
                        e.alive = False
        if target.health <= 0.0:
            target.alive = False

    def acquire_target(f: Body):
        # battle.gd `_acquire_target`: a base is the last thing to hit, never the first.
        best = None
        best_score = math.inf
        for e in entities:
            if not e.alive or e.side == f.side:
                continue
            gap = e.gap_to(f)
            if gap > f.attack_range:
                continue
            weight = 0.0 if e.kind == "base" else -1.0
            score = gap + weight
            if score < best_score:
                best = e
                best_score = score
        return best

    def nearest_threat(f: Body):
        # battle.gd `_nearest_threat`: closest enemy unit, immobile structures excluded.
        best = None
        best_gap = math.inf
        for e in entities:
            if not e.alive or e.side == f.side or e.kind != "unit":
                continue
            gap = e.gap_to(f)
            if gap < best_gap:
                best = e
                best_gap = gap
        return best, best_gap

    def away_from(f: Body) -> float:
        # battle.gd `_away_from`: always toward the unit's own base, never forward.
        return -1.0 if f.side == SIDE_PLAYER else 1.0

    def move(f: Body, delta: float, direction: float = 0.0) -> None:
        if direction == 0.0:
            direction = 1.0 if f.side == SIDE_PLAYER else -1.0
        f.x += direction * f.move_speed * delta
        f.x = min(max(f.x, f.low), f.high)

    def fire(f: Body, target: Body) -> None:
        f.cooldown = f.attack_interval
        if f.projectile:
            projectiles.append({
                "side": f.side, "x": f.x, "target": target,
                "speed": f.projectile_speed, "damage": f.damage,
                "attack_type": f.attack_type, "splash": f.splash_radius,
            })
        else:
            damage(f.side, target, f.damage, f.attack_type)

    def base_retaliate(base: Body) -> None:
        nonlocal retaliations
        if base.cooldown > 0.0:
            return
        best = None
        best_gap = math.inf
        for e in entities:
            if e.kind == "base" or not e.alive or e.side == base.side:
                continue
            gap = e.gap_to(base)
            if gap <= base.attack_range and gap < best_gap:
                best = e
                best_gap = gap
        if best is not None:
            base.cooldown = base.attack_interval
            retaliations += 1
            damage(base.side, best, base.damage, base.attack_type)

    def unit_think(f: Body, delta: float) -> None:
        target = acquire_target(f)
        # Only a kiting unit pays for the field-wide threat scan (battle.gd `_unit_think`).
        threat = (None, math.inf)
        if f.kite_range > 0.0:
            threat = nearest_threat(f)
        if f.kite_range > 0.0 and threat[0] is not None and threat[1] < f.kite_range:
            f.state = "retreat"
            if f.retreat_limit <= 0.0 or f.retreat_used < f.retreat_limit:
                before = f.x
                move(f, delta, away_from(f))
                f.retreat_used += abs(f.x - before)
                if (f.side == SIDE_PLAYER and f.x < before) \
                        or (f.side == SIDE_ENEMY and f.x > before):
                    f.retreated = True
            else:
                # The retreat budget is spent: cornered, so stand and let the shots answer.
                f.state = "hold"
        elif target is None:
            f.state = "advance"
            move(f, delta)
        elif f.cooldown > 0.0:
            f.state = "hold"
        if target is not None and f.cooldown <= 0.0:
            f.state = "attack"
            fire(f, target)

    steps = int(round(DUEL_SECONDS / DT))
    a_min_x, a_max_x = a.x, a.x
    b_min_x, b_max_x = b.x, b.x
    for _ in range(steps):
        if not (a.alive and b.alive):
            break
        elapsed += DT
        min_gap = min(min_gap, a.gap_to(b))
        a_min_x, a_max_x = min(a_min_x, a.x), max(a_max_x, a.x)
        b_min_x, b_max_x = min(b_min_x, b.x), max(b_max_x, b.x)
        for f in entities:
            if f.kind == "base":
                f.cooldown = max(0.0, f.cooldown - DT)
                base_retaliate(f)
                continue
            if not f.alive:
                continue
            f.cooldown = max(0.0, f.cooldown - DT)
            unit_think(f, DT)
        for p in list(projectiles):
            target: Body = p["target"]
            if not target.alive:
                projectiles.remove(p)
                continue
            direction = 1.0 if p["x"] < target.x else -1.0
            p["x"] += direction * p["speed"] * DT
            if abs(target.x - p["x"]) <= 10.0 or direction * (p["x"] - target.x) > 0.0:
                damage(p["side"], target, p["damage"], p["attack_type"], p["splash"])
                projectiles.remove(p)

    return {
        "a_alive": a.alive, "b_alive": b.alive,
        "a_health": max(a.health, 0.0), "b_health": max(b.health, 0.0),
        "min_gap": min_gap, "a_retreated": a.retreated, "b_retreated": b.retreated,
        "seconds": elapsed,
        "resolved": not (a.alive and b.alive),
        "a_min_x": a_min_x, "a_max_x": a_max_x,
        "b_min_x": b_min_x, "b_max_x": b_max_x,
        "base_damaged": player_base.health < player_base.max_health
                        or enemy_base.health < enemy_base.max_health,
        "retaliations": retaliations,
    }


def duel(a_id: str, b_id: str) -> dict:
    """One duel by unit id, with the data the real harness reads (balance.json, ages.json)."""
    units = {row["id"]: row for row in load("units.json")["units"]}
    balance = load("balance.json")
    base_health = float(load("ages.json")["eras"][0]["base_health"])
    return simulate(units[a_id], units[b_id], balance, base_health)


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
    # The retreat cap is data too: only the kiting unit carries a limit.
    limit = float(sun.get("retreat_limit", 0))
    assert limit > 0.0, f"{SUN_ARCHER} needs a positive retreat_limit, got {limit}"
    limited = [row["id"] for row in units
               if row["id"] != SUN_ARCHER and float(row.get("retreat_limit", 0)) > 0.0]
    assert not limited, f"units other than the Sun Archer declare retreat_limit: {limited}"


def test_battle_script_reads_kite_range_from_data_without_naming_the_unit() -> None:
    script = (SCRIPTS / "battle.gd").read_text(encoding="utf-8")
    assert 'row.get("kite_range"' in script, \
        "battle.gd must load kite_range from the unit row, not from a constant"
    assert 'row.get("retreat_limit"' in script, \
        "battle.gd must load retreat_limit from the unit row, not from a constant"
    assert SUN_ARCHER not in script, \
        "battle.gd must not name the Sun Archer by id (tests/balance_check.py enforces this)"
    assert '"retreat"' in script, "the kite branch must be reachable in _unit_think"


def test_sun_archer_kites_and_wins_against_a_slower_melee() -> None:
    units = {row["id"]: row for row in load("units.json")["units"]}
    hoplite_range = float(units["mythic_hoplite"]["attack_range"])
    duel_result = duel(SUN_ARCHER, "mythic_hoplite")
    assert duel_result["a_alive"] and not duel_result["b_alive"], \
        f"the kiting Sun Archer should beat the slower Temple Guard: {duel_result}"
    assert duel_result["a_retreated"], f"the Sun Archer never fell back: {duel_result}"
    assert duel_result["min_gap"] > hoplite_range, \
        f"the Sun Archer was reached in melee: min gap {duel_result['min_gap']:.1f} " \
        f"vs hoplite range {hoplite_range}"


def test_a_non_kiting_ranged_clone_loses_that_same_duel() -> None:
    # The distinctness proof: identical stats, kite_range 0 (how every other ranged unit
    # behaves). It holds and fires, the melee walks through its range and kills it.
    units = {row["id"]: row for row in load("units.json")["units"]}
    balance = load("balance.json")
    base_health = float(load("ages.json")["eras"][0]["base_health"])
    clone = dict(units[SUN_ARCHER])
    clone["kite_range"] = 0
    duel_result = simulate(clone, units["mythic_hoplite"], balance, base_health)
    assert not duel_result["a_alive"] and duel_result["b_alive"], \
        f"the hold-and-fire clone should lose to the Temple Guard: {duel_result}"
    assert not duel_result["a_retreated"], "the clone cannot retreat, that is the point"


def test_a_faster_melee_still_counters_the_kiter() -> None:
    units = {row["id"]: row for row in load("units.json")["units"]}
    blade = units["orbital_blade"]
    assert float(blade["move_speed"]) > float(units[SUN_ARCHER]["move_speed"]), \
        "the counter relies on the Plasma Blade Trooper being faster than the Sun Archer"
    duel_result = duel(SUN_ARCHER, "orbital_blade")
    assert not duel_result["a_alive"] and duel_result["b_alive"], \
        f"a faster melee must still pin the kiting archer: {duel_result}"


def test_a_longer_reach_gun_still_counters_the_kiter() -> None:
    units = {row["id"]: row for row in load("units.json")["units"]}
    alchemist = units["arcane_alchemist"]
    assert float(alchemist["attack_range"]) > float(units[SUN_ARCHER]["attack_range"]), \
        "the counter relies on the Arcane Alchemist outranging the Sun Archer"
    duel_result = duel(SUN_ARCHER, "arcane_alchemist")
    assert not duel_result["a_alive"] and duel_result["b_alive"], \
        f"a longer-reach gun must still beat the kiting archer: {duel_result}"


def test_no_mid_lane_duel_touches_a_base_and_every_duel_resolves() -> None:
    # REQ-G02 as game/tests/duel.gd judges it: every pairing of the nine roster units,
    # played on both lane sides (the ordered pairs cover both), in the middle of the lane
    # with both bases on the field. No base may take damage or retaliate, the Sun Archer
    # may never retreat behind its own spawn line, and every duel must resolve inside the
    # window - a kiting retreat that drags the opponent into the base envelope would break
    # the first two, an unbounded one would also strand the duel.
    units = load("units.json")["units"]
    balance = load("balance.json")
    base_health = float(load("ages.json")["eras"][0]["base_health"])
    bounds = balance["battlefield"]
    player_spawn = float(bounds["player_spawn_x"])
    enemy_spawn = float(bounds["enemy_spawn_x"])
    problems: list[str] = []
    played = 0
    for a_row in units:
        for b_row in units:
            played += 1
            label = f"{a_row['id']} vs {b_row['id']}"
            result = simulate(a_row, b_row, balance, base_health)
            if result["base_damaged"]:
                problems.append(f"{label}: a base took damage")
            if result["retaliations"] > 0:
                problems.append(f"{label}: a base retaliated {result['retaliations']}x")
            if not result["resolved"]:
                problems.append(f"{label}: no winner inside {DUEL_SECONDS:.0f}s")
            if a_row["id"] == SUN_ARCHER and result["a_min_x"] < player_spawn:
                problems.append(f"{label}: the Sun Archer retreated to x={result['a_min_x']:.1f}, "
                                f"behind its own spawn line {player_spawn:.1f}")
            if b_row["id"] == SUN_ARCHER and result["b_max_x"] > enemy_spawn:
                problems.append(f"{label}: the Sun Archer retreated to x={result['b_max_x']:.1f}, "
                                f"behind its own spawn line {enemy_spawn:.1f}")
    assert played == len(units) * len(units), f"played {played} duels"
    assert not problems, \
        f"{len(problems)} of {played} mid-lane duels broke the base rules: " + "; ".join(problems[:8])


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
