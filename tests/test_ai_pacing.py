"""Issue #25. Run a basic player against the default AI on the accelerated soak simulation clock."""

import unittest

if __package__:
    from .soak_perf import PLAYER_ACTION_INTERVAL, SIDES, SimBattle, load_game_data
else:
    from soak_perf import PLAYER_ACTION_INTERVAL, SIDES, SimBattle, load_game_data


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


if __name__ == "__main__":
    unittest.main()
