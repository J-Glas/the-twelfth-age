"""Issue #25 and #236 pacing checks against the accelerated simulation clock."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

if __package__:
    from .soak_perf import PLAYER_ACTION_INTERVAL, SIDES, SimBattle, load_game_data
else:
    from soak_perf import PLAYER_ACTION_INTERVAL, SIDES, SimBattle, load_game_data


ISSUE236_SEEDS = (1000, 1001)
ISSUE236_MINIMUM_FIRST_ERA_SECONDS = 120.0


def simulate(tables, seed):
    battle = SimBattle(tables=tables, seed=seed, player_ai=False)
    match = battle.balance["match"]
    hz = match["fixed_timestep_hz"]
    first = {}
    timer = 0.0
    dt = 1 / hz
    for _ in range(match["time_limit_seconds"] * hz):
        battle.step(dt)
        timer -= dt
        if timer <= 0 and not battle.ended:
            battle.drive_basic_player()
            timer = PLAYER_ACTION_INTERVAL
        for side, state in battle.economy.items():
            if side not in first and state["era"] == 1:
                first[side] = battle.match_time
        if battle.ended:
            break
    return first, battle.match_time, battle.result


def simulate_ai_mirror_first_advances(tables, seed):
    from scripts.balance_sim import BalanceSimulation, DT

    battle = BalanceSimulation(
        tables,
        seed,
        player_policy="ai",
        enemy_policy="ai",
        player_ai=True,
        enemy_ai=True,
    )
    limit = float(battle.data["balance"]["match"]["time_limit_seconds"])
    for _ in range(int(limit / DT)):
        battle.step(DT)
        if all(battle.sides[side].era_index >= 1 for side in SIDES) or battle.ended:
            break
    return {side: battle.era_one_at[side] for side in SIDES if battle.era_one_at[side] >= 0.0}


class DefaultAIPacingTest(unittest.TestCase):
    def test_attrition_window(self):
        match = load_game_data()["balance"]["match"]
        attrition = match["attrition"]
        start = attrition["starts_after_seconds"]
        rate = attrition["base_decay_fraction_per_second"]
        self.assertGreaterEqual(start, 600)
        self.assertGreater(rate, 0)
        end = start + 1 / rate
        self.assertGreater(end, match["double_gold"]["starts_after_seconds"])
        self.assertLessEqual(end, match["time_limit_seconds"])

    def test_default_ai_match(self):
        tables = load_game_data()
        for seed in (11, 23, 37, 41, 59):
            with self.subTest(seed=seed):
                first, end, result = simulate(tables, seed)
                times = {side: round(t, 2) for side, t in first.items()}
                print(f"Seed {seed}: {result} at {end:.2f}s, Era 1 at {times}")
                self.assertIn(result, ("victory", "defeat"))
                self.assertCountEqual(first, SIDES)
                for time in first.values():
                    self.assertTrue(0 < time < end, time)
                self.assertTrue(600 <= end <= 900, end)

    def test_issue236_ai_mirror_first_era_is_not_too_fast(self):
        # This acceptance is intentionally red until the owner chooses a rule change:
        # positive passive XP cannot delay a threshold already reached by combat XP.
        tables = load_game_data()
        for seed in ISSUE236_SEEDS:
            with self.subTest(seed=seed):
                first = simulate_ai_mirror_first_advances(tables, seed)
                times = {side: round(t, 2) for side, t in first.items()}
                print(f"AI mirror seed {seed}: first Era 1 at {times}")
                self.assertCountEqual(first, SIDES)
                for side, time in first.items():
                    self.assertGreaterEqual(
                        time,
                        ISSUE236_MINIMUM_FIRST_ERA_SECONDS,
                        f"side {side} first Era 1 at {time:.2f}s is below "
                        f"{ISSUE236_MINIMUM_FIRST_ERA_SECONDS:.0f}s",
                    )


if __name__ == "__main__":
    unittest.main()
