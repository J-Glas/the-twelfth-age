"""Scripted wave approximation for issue #25. Run python3 tests/test_pacing.py.

Both sides cycle the roster. Matched waves trade in lane, surplus waves
reach the base and fight its retaliation one unit at a time. This models
economy and siege pressure without AI decisions, specials or turrets.
Use pacing_check.py for the engine's basic player against the actual AI.
"""

import json
import math
import unittest
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "game/data"


def load(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def simulate():
    balance = load("balance")
    economy, match = balance["economy"], balance["match"]
    difficulty = balance["difficulty"]
    tier = next(t for t in difficulty["tiers"] if t["id"] == difficulty["default"])
    eras = load("ages")["eras"]
    units = {u["id"]: u for u in load("units")["units"]}
    field = balance["battlefield"]
    distance = field["enemy_spawn_x"] - field["player_spawn_x"]
    decay = match["attrition"]
    gold = [economy["starting_supplies"]] * 2
    xp = [0.0, 0.0]
    age = [match["starting_era"]] * 2
    hp = [eras[age[0]]["base_health"]] * 2
    ready = [0.0, 0.0]
    waves = [[], []]
    first = None

    def defeat(side, unit):
        xp[side] += unit["health"] * economy["damage_experience_per_point"]
        xp[side] += unit["bounty"] * economy["kill_experience_fraction"]
        gold[side] += unit["bounty"] * economy["kill_bounty_multiplier"]

    for second in range(1, match["time_limit_seconds"] + 1):
        for side in (0, 1):
            scale = 1.0 if side == 0 else tier["income_scale"]
            xp_scale = 1.0 if side == 0 else tier.get("experience_scale", scale)
            if age[side] + 1 < len(eras) and xp[side] >= eras[age[side] + 1]["advance_experience"]:
                age[side] += 1
                if side == 0 and age[side] == 1:
                    first = second
            era = eras[age[side]]
            xp[side] += economy.get("passive_experience_per_second", 0.0) * xp_scale
            if second >= decay["starts_after_seconds"]:
                hp[side] -= era["base_health"] * decay["base_decay_fraction_per_second"]
            gold[side] += era["supply_per_second"] * scale
            wave = [units[key] for key in era["units"]]
            cost = sum(u["cost"] for u in wave)
            if gold[side] >= cost and second >= ready[side]:
                gold[side] -= cost
                ready[side] = second + cost * economy["build_seconds_per_cost"]
                travel = distance / min(u["move_speed"] for u in wave)
                waves[side].append((ready[side], travel, wave))

        if all(q and q[0][0] + q[0][1] / 2 <= second for q in waves):
            for side, queue in enumerate(waves):
                for unit in queue.pop(0)[2]:
                    defeat(1 - side, unit)
        for side, queue in enumerate(waves):
            if queue and queue[0][0] + queue[0][1] <= second:
                for unit in queue.pop(0)[2]:
                    hits = math.ceil(unit["health"] / match["base_retaliation_damage"])
                    lifetime = (hits - 1) * match["base_retaliation_interval"]
                    damage = math.ceil(lifetime / unit["attack_interval"]) * unit["damage"]
                    hp[1 - side] -= damage
                    xp[side] += damage * economy["damage_experience_per_point"]
                    defeat(1 - side, unit)
        if min(hp) <= 0:
            return first, second
    raise AssertionError("match reached time limit")


class PacingTest(unittest.TestCase):
    def test_default_waves(self):
        first, end = simulate()
        print(f"Scripted waves: era 1 at {first}s, base fell at {end}s")
        self.assertIsNotNone(first)
        self.assertTrue(0 < first < end)
        self.assertTrue(600 <= end <= 900)


if __name__ == "__main__":
    unittest.main()
