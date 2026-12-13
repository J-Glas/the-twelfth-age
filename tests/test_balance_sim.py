"""Focused tests for the deterministic headless balance simulator."""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def simulator():
    import scripts.balance_sim as balance_sim

    return balance_sim


class BalanceSimulationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.balance_sim = simulator()
        cls.data = cls.balance_sim.load_data()

    def test_canonical_data_shape_and_hashes(self) -> None:
        self.assertEqual(len(self.data["ages"]["eras"]), 3)
        self.assertEqual(len(self.data["units"]["units"]), 9)
        hashes = self.balance_sim.input_hashes()
        self.assertEqual(len(hashes), 5)
        self.assertTrue(all(len(value) == 64 for value in hashes.values()))

    def test_duel_matrix_is_complete_stable_and_lane_symmetric(self) -> None:
        report = self.balance_sim.run_duels(self.data)
        self.assertEqual(report["pairings"], 81)
        self.assertEqual(report["runs"], 243)
        self.assertEqual(report["summary"]["resolved"], 81)
        self.assertEqual(report["summary"]["unresolved"], 0)
        self.assertEqual(report["summary"]["unstable"], 0)
        self.assertEqual(report["lane_swap_contradictions"], [])

    def test_same_seed_reproduces_the_same_state(self) -> None:
        options = {
            "player_policy": "dearest",
            "enemy_policy": "ai",
            "player_ai": False,
            "enemy_ai": True,
        }
        first = self.balance_sim.BalanceSimulation(self.data, 4242, **options)
        second = self.balance_sim.BalanceSimulation(self.data, 4242, **options)
        for _ in range(600):
            first.step()
            second.step()
        self.assertEqual(first.snapshot(), second.snapshot())

    def test_default_match_finishes_with_a_coherent_result(self) -> None:
        match = self.balance_sim.BalanceSimulation(
            self.data,
            1000,
            player_policy="dearest",
            enemy_policy="ai",
            player_ai=False,
            enemy_ai=True,
        )
        match.run()
        snapshot = match.snapshot()
        self.assertTrue(snapshot["seconds"] > 0.0)
        self.assertIn(snapshot["result"], ("victory", "defeat", "draw"))
        self.assertIn(snapshot["end_reason"], ("base_destroyed", "attrition", "time_limit"))
        self.assertLessEqual(snapshot["seconds"], 1080.0)

    def test_overrides_do_not_mutate_canonical_data(self) -> None:
        before = copy.deepcopy(self.data)
        self.balance_sim.BalanceSimulation(
            self.data,
            7,
            overrides={
                "unit_stats": {"mythic_hoplite": {"cost": 40}},
                "era_stats": {"2": {"advance_experience": 90}},
            },
        )
        self.assertEqual(self.data, before)

    def test_duration_summary_uses_measured_rows(self) -> None:
        rows = [
            {"seconds": 100.0, "result": "victory", "end_reason": "base_destroyed",
             "sides": {"player": {"era": 0, "lost": 1}, "enemy": {"era": 0, "lost": 2}}},
            {"seconds": 300.0, "result": "defeat", "end_reason": "attrition",
             "sides": {"player": {"era": 1, "lost": 2}, "enemy": {"era": 1, "lost": 1}}},
        ]
        summary = self.balance_sim.summarize_matches(rows)
        self.assertEqual(summary["seconds_median"], 200.0)
        self.assertEqual(summary["player_win_rate"], 0.5)
        self.assertEqual(summary["attrition_decided"], 1)
        self.assertEqual(summary["total_player_losses"], 3)


if __name__ == "__main__":
    unittest.main()
