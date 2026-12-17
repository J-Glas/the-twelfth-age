"""Regression coverage for the owner turret-counterplay order (issue #247)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import balance_sim  # noqa: E402


class TurretBalanceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = balance_sim.load_data()

    def test_turret_dps_stays_in_support_band(self) -> None:
        for era in self.data["ages"]["eras"]:
            unit_rows = {row["id"]: row for row in self.data["units"]["units"]}
            ranged = next(unit_rows[unit_id] for unit_id in era["units"]
                          if unit_rows[unit_id]["role"] == "ranged")
            ranged_dps = ranged["damage"] / ranged["attack_interval"]
            for turret_id in era["turrets"]:
                turret = next(row for row in self.data["structures"]["structures"]
                              if row["id"] == turret_id)
                dps_ratio = turret["damage"] / turret["attack_interval"] / ranged_dps
                with self.subTest(turret=turret_id):
                    self.assertGreaterEqual(dps_ratio, 0.05)
                    self.assertLessEqual(dps_ratio, 0.20)

    def test_heavy_turrets_hit_hardest_in_the_deepest_dps_band(self) -> None:
        structures = {row["id"]: row for row in self.data["structures"]["structures"]}
        for era in self.data["ages"]["eras"]:
            unit_rows = {row["id"]: row for row in self.data["units"]["units"]}
            ranged = next(unit_rows[unit_id] for unit_id in era["units"]
                          if unit_rows[unit_id]["role"] == "ranged")
            ranged_dps = ranged["damage"] / ranged["attack_interval"]
            rows = [structures[turret_id] for turret_id in era["turrets"]]
            heavy = next(row for row in rows if row["variant"] == "heavy")
            for row in rows:
                if row is heavy:
                    continue
                with self.subTest(era=era["id"], turret=row["id"]):
                    self.assertGreaterEqual(heavy["damage"], row["damage"])
            heavy_dps_ratio = heavy["damage"] / heavy["attack_interval"] / ranged_dps
            with self.subTest(era=era["id"], turret=heavy["id"]):
                self.assertLessEqual(heavy_dps_ratio, 0.15)

    def test_turret_simulation_uses_effective_range(self) -> None:
        match = balance_sim.BalanceSimulation(self.data, 247, starting_era=0,
                                              player_ai=False, enemy_ai=False)
        match._buy_turret(1)
        turret = match.entities[-1]
        self.assertEqual(turret.attack_range,
                         match._turret_row(1)["attack_range"]
                         * self.data["balance"]["combat"]["turret_range_multiplier"])

    def test_turrets_remain_indestructible(self) -> None:
        match = balance_sim.BalanceSimulation(self.data, 247, starting_era=0,
                                              player_ai=False, enemy_ai=False)
        match._buy_turret(1)
        turret = match.entities[-1]
        nearby = match.spawn_unit_at(1, self.data["ages"]["eras"][0]["units"][0],
                                     turret.x)
        nearby_health = nearby.health
        experience_before = match.sides[0].experience
        damage_before = match.sides[0].damage_dealt
        match._apply_damage(0, turret, turret.health * 10, splash=100.0)
        self.assertTrue(turret.alive)
        self.assertEqual(turret.health, turret.max_health)
        self.assertTrue(nearby.alive)
        self.assertEqual(nearby.health, nearby_health)
        self.assertEqual(match.sides[0].experience, experience_before)
        self.assertEqual(match.sides[0].damage_dealt, damage_before)

    def test_secondary_splash_does_not_damage_turrets(self) -> None:
        match = balance_sim.BalanceSimulation(self.data, 247, starting_era=0,
                                              player_ai=False, enemy_ai=False)
        match._buy_turret(1)
        turret = match.entities[-1]
        turret.x = self.data["balance"]["battlefield"]["width"] / 2.0
        unit_id = self.data["ages"]["eras"][0]["units"][0]
        target = match.spawn_unit_at(1, unit_id, turret.x)
        secondary = match.spawn_unit_at(1, unit_id, turret.x)
        target_health = target.health
        secondary_health = secondary.health
        turret_health = turret.health
        match._apply_damage(0, target, 10.0, splash=50.0)
        self.assertLess(target.health, target_health)
        self.assertLess(secondary.health, secondary_health)
        self.assertTrue(turret.alive)
        self.assertEqual(turret.health, turret_health)
        expected_damage_taken = ((target_health - target.health)
                                 + (secondary_health - secondary.health))
        self.assertAlmostEqual(match.sides[1].damage_taken, expected_damage_taken)

    def test_equivalent_cost_armies_can_damage_base_through_two_or_three_turrets(self) -> None:
        for era_index in (0, 3, 10, 11):
            for count in (2, 3):
                with self.subTest(era=era_index, turrets=count):
                    turret_id = self.data["ages"]["eras"][era_index]["turrets"][-1]
                    row = balance_sim.run_turret_counterplay(
                        self.data, era_index, count, turret_id=turret_id,
                        base_retaliation=False)
                    self.assertGreater(row["base_damage"], 0.0)
                    self.assertGreater(row["army_survivors"], 0)

    def test_full_armies_can_damage_base_through_three_turrets(self) -> None:
        for era_index in (0, 3, 10, 11):
            era = self.data["ages"]["eras"][era_index]
            for count in (1, 2, 3):
                with self.subTest(era=era_index, turrets=count):
                    row = balance_sim.run_turret_counterplay(
                        self.data, era_index, count, turret_id=era["turrets"][-1],
                        full_army=True)
                    self.assertGreater(row["base_damage"], 0.0)

    def test_counterplay_army_samples_every_era_role(self) -> None:
        for era_index in (0, 3, 10, 11):
            era = self.data["ages"]["eras"][era_index]
            unit_rows = {row["id"]: row for row in self.data["units"]["units"]}
            expected = {unit_rows[unit_id]["role"] for unit_id in era["units"]}
            with self.subTest(era=era_index):
                row = balance_sim.run_turret_counterplay(
                    self.data, era_index, 3, turret_id=era["turrets"][-1],
                    full_army=True)
                self.assertEqual(set(row["army_composition"]), expected)

    def test_three_turrets_do_not_delete_a_full_army_without_base_help(self) -> None:
        for era_index in (0, 3, 10, 11):
            era = self.data["ages"]["eras"][era_index]
            with self.subTest(era=era_index):
                row = balance_sim.run_turret_counterplay(
                    self.data, era_index, 3, turret_id=era["turrets"][-1],
                    full_army=True, base_retaliation=False)
                self.assertGreater(row["base_damage"], 0.0)
                self.assertGreater(row["army_survivors"], 0)


if __name__ == "__main__":
    unittest.main()
