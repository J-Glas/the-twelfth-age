"""Issue #25. Run both default AIs on the accelerated soak simulation clock."""

import unittest

from soak_perf import SimBattle, load_game_data


def simulate(tables, seed):
    battle = SimBattle(tables=tables, seed=seed, player_ai=True)
    match = battle.balance["match"]
    hz = match["fixed_timestep_hz"]
    first = None
    for _ in range(match["time_limit_seconds"] * hz):
        battle.step(1 / hz)
        if first is None and any(side["era"] == 1 for side in battle.economy.values()):
            first = battle.match_time
        if battle.ended:
            break
    return first, battle.match_time, battle.result


class DefaultAIPacingTest(unittest.TestCase):
    def test_default_ai_match(self):
        first, end, result = simulate(load_game_data(), 37)
        print(f"Default AI vs AI: {result} at {end:.2f}s")
        self.assertIn(result, ("victory", "defeat"))
        self.assertIsNotNone(first)
        print(f"Era 1 at {first:.2f}s")
        self.assertTrue(600 <= first < end, first)
        self.assertTrue(600 <= end <= 900, end)


if __name__ == "__main__":
    unittest.main()
