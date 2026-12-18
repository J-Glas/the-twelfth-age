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
        # Counts derive from the shipped tables (12 eras since the 2026-12-14 unify;
        # the per-era roster length is owned by tests/crunch_contract_check.py and
        # tests/balance_check.py), so this shape check stays true across a roster
        # retune instead of pinning the pre-unify 3x3 numbers.
        eras = self.data["ages"]["eras"]
        self.assertEqual(len(eras), 12)
        self.assertEqual(len(self.data["units"]["units"]),
                         sum(len(era["units"]) for era in eras))
        hashes = self.balance_sim.input_hashes()
        self.assertEqual(len(hashes), 5)
        self.assertTrue(all(len(value) == 64 for value in hashes.values()))

    def test_duel_matrix_is_complete_stable_and_lane_symmetric(self) -> None:
        report = self.balance_sim.run_duels(self.data)
        # Every ordered pair of roster units, three runs each: derived from the
        # shipped roster, not the pre-unify 9x9 (81 pairings) the test used to pin.
        units = len(self.data["units"]["units"])
        self.assertEqual(report["pairings"], units * units)
        self.assertEqual(report["runs"], 3 * units * units)
        self.assertEqual(report["summary"]["resolved"], units * units)
        self.assertEqual(report["summary"]["unresolved"], 0)
        self.assertEqual(report["summary"]["unstable"], 0)
        self.assertEqual(report["lane_swap_contradictions"], [])

    def test_archer_finishes_wounded_cloth_in_reach(self) -> None:
        match = self.balance_sim.BalanceSimulation(self.data, 7)
        mid = self.data["balance"]["battlefield"]["width"] / 2
        archer = match.spawn_unit_at(0, "mythic_sun_archer", mid)
        guard = match.spawn_unit_at(1, "mythic_hoplite", mid + archer.radius)
        front = match.spawn_unit_at(1, "mythic_sun_archer", mid + archer.attack_range / 2)
        rear = match.spawn_unit_at(1, "mythic_sun_archer", mid + archer.attack_range)
        guard.health /= 2
        self.assertIs(match._acquire_target(archer), front)
        rear.health /= 2
        self.assertIs(match._acquire_target(archer), rear)
        for unit in ("arcane_alchemist", "orbital_railgun"):
            shooter = match.spawn_unit_at(0, unit, mid)
            self.assertIs(match._acquire_target(shooter), guard)
        front.health -= 1
        self.assertIs(match._acquire_target(archer), front)
        front.health = front.max_health
        rear.x += archer.radius + rear.radius + 1
        self.assertIs(match._acquire_target(archer), front)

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
                "era_stats": {"2": {"advance_experience": 110}},
            },
        )
        self.assertEqual(self.data, before)

    def test_duration_summary_uses_measured_rows(self) -> None:
        rows = [
            {"seconds": 100.0, "result": "victory", "end_reason": "base_destroyed",
             "player_era_one_seconds": -1.0, "enemy_era_one_seconds": -1.0,
             "player_era_two_seconds": -1.0, "enemy_era_two_seconds": -1.0,
             "sides": {"player": {"era": 0, "lost": 1}, "enemy": {"era": 0, "lost": 2}}},
            {"seconds": 300.0, "result": "defeat", "end_reason": "attrition",
             "player_era_one_seconds": 60.0, "enemy_era_one_seconds": 90.0,
             "player_era_two_seconds": 180.0, "enemy_era_two_seconds": -1.0,
             "sides": {"player": {"era": 2, "lost": 2}, "enemy": {"era": 1, "lost": 1}}},
        ]
        summary = self.balance_sim.summarize_matches(rows)
        self.assertEqual(summary["seconds_median"], 200.0)
        self.assertEqual(summary["player_win_rate"], 0.5)
        self.assertEqual(summary["attrition_decided"], 1)
        self.assertEqual(summary["total_player_losses"], 3)
        self.assertEqual(summary["player_era_2_arrival_seconds"],
                         {"matches": 1, "min": 180.0, "median": 180.0, "max": 180.0})
        self.assertEqual(summary["player_era_1_dwell_seconds"]["median"], 120.0)
        self.assertEqual(summary["enemy_era_1_dwell_seconds"]["median"], 210.0)

    def test_era_two_arrival_is_recorded_and_reported(self) -> None:
        match = self.balance_sim.BalanceSimulation(
            self.data, 7, player_ai=False, enemy_ai=False,
        )
        match.time = 12.0
        match.sides[0].experience = 145.0
        self.assertTrue(match._advance_era(0))
        match.time = 30.0
        match.sides[0].experience = 335.0
        self.assertTrue(match._advance_era(0))
        snapshot = match.snapshot()
        self.assertEqual(snapshot["player_era_one_seconds"], 12.0)
        self.assertEqual(snapshot["player_era_two_seconds"], 30.0)
        self.assertEqual(snapshot["enemy_era_two_seconds"], -1.0)
        self.assertEqual(self.balance_sim.validate_era_timings([snapshot], "fixture"), [])

    def test_era_locked_match_records_starting_era_arrivals(self) -> None:
        match = self.balance_sim.BalanceSimulation(
            self.data, 7, starting_era=2, player_ai=False, enemy_ai=False,
        )
        snapshot = match.snapshot()
        self.assertEqual(snapshot["player_era_one_seconds"], 0.0)
        self.assertEqual(snapshot["player_era_two_seconds"], 0.0)
        self.assertEqual(snapshot["enemy_era_two_seconds"], 0.0)
        self.assertEqual(self.balance_sim.validate_era_timings([snapshot], "fixture"), [])

    def test_variant_era_ladders_are_strictly_increasing(self) -> None:
        for name, overrides in self.balance_sim.VARIANTS.items():
            with self.subTest(variant=name):
                eras = copy.deepcopy(self.data["ages"]["eras"])
                for era_index, changes in overrides.get("era_stats", {}).items():
                    eras[int(era_index)].update(changes)
                self.assertEqual(self.balance_sim.validate_era_ladder(eras), [])
        invalid = copy.deepcopy(self.data["ages"]["eras"])
        invalid[2]["advance_experience"] = invalid[1]["advance_experience"]
        self.assertTrue(self.balance_sim.validate_era_ladder(invalid))
        invalid[1]["advance_experience"] = 0
        invalid[2]["advance_experience"] = 320
        self.assertTrue(self.balance_sim.validate_era_ladder(invalid))

    def test_era_timing_validation_rejects_a_missing_era_two_arrival(self) -> None:
        row = {
            "seed": 1,
            "seconds": 300.0,
            "player_era_one_seconds": 60.0,
            "enemy_era_one_seconds": 90.0,
            "player_era_two_seconds": -1.0,
            "enemy_era_two_seconds": 180.0,
            "sides": {"player": {"era": 2}, "enemy": {"era": 2}},
        }
        errors = self.balance_sim.validate_era_timings([row], "fixture")
        self.assertEqual(len(errors), 1)
        self.assertIn("player era 2 without a time", errors[0])


if __name__ == "__main__":
    unittest.main()
