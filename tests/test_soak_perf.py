"""Regression checks for the headless soak wrapper and accelerated diagnostic."""

import io
import json
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import soak_perf as soak


class SoakTests(unittest.TestCase):
    def test_initiate_ai_queues_dearest_era_zero_unit(self):
        battle = soak.SimBattle(
            tables=soak.load_game_data(), seed=11, difficulty_override="initiate"
        )
        era_zero = battle.roster(soak.SIDE_ENEMY)
        battle.economy[soak.SIDE_ENEMY]["supplies"] = sum(
            battle.units_by_id[unit_id]["cost"] for unit_id in era_zero
        )
        expected = max(
            era_zero, key=lambda unit_id: battle.units_by_id[unit_id]["cost"]
        )

        with patch.object(battle.rng, "random", return_value=1.0):
            battle._ai_decide(soak.SIDE_ENEMY)

        self.assertEqual(
            [entry["unit_id"] for entry in battle.economy[soak.SIDE_ENEMY]["queue"]],
            [expected],
        )

    def test_initiate_ai_queues_dearest_affordable_era_zero_unit(self):
        battle = soak.SimBattle(
            tables=soak.load_game_data(), seed=11, difficulty_override="initiate"
        )
        side = soak.SIDE_ENEMY
        era_zero = battle.roster(side)
        affordable_cost = sorted(
            battle.units_by_id[unit_id]["cost"] for unit_id in era_zero
        )[1]
        battle.economy[side]["supplies"] = affordable_cost
        expected = max(
            (
                unit_id
                for unit_id in era_zero
                if battle.units_by_id[unit_id]["cost"] <= affordable_cost
            ),
            key=lambda unit_id: battle.units_by_id[unit_id]["cost"],
        )

        with patch.object(battle.rng, "random", return_value=1.0):
            battle._ai_decide(side)

        self.assertEqual(
            [entry["unit_id"] for entry in battle.economy[side]["queue"]],
            [expected],
        )

    def test_all_turret_slots_use_their_combat_offsets(self):
        battle = soak.SimBattle(soak.load_game_data(), seed=11)
        offsets = battle.bounds["turret_combat_offsets"]
        for side, direction in ((soak.SIDE_PLAYER, 1), (soak.SIDE_ENEMY, -1)):
            with self.subTest(side=side):
                battle.economy[side]["supplies"] = 1000.0
                for _ in range(3):
                    self.assertTrue(battle.buy_turret(side))
                turrets = battle.turrets_of(side)
                self.assertEqual([turret.slot for turret in turrets], [0, 1, 2])
                self.assertEqual(
                    [turret.x for turret in turrets],
                    [battle.bases[side].x + direction * offset for offset in offsets],
                )

    def test_missing_godot_blocks_without_simulation(self):
        for mode in ("auto", "godot"):
            output = io.StringIO()
            with (
                self.subTest(mode=mode),
                patch.object(sys, "argv", ["soak", "--mode", mode, "--report", ""]),
                patch.object(soak, "find_godot", return_value=None),
                patch.object(soak, "run_sim_soak") as sim,
                redirect_stdout(output),
            ):
                self.assertEqual(soak.main(), 3)
                sim.assert_not_called()
                report = json.loads(output.getvalue().splitlines()[-1])
                self.assertEqual(report["status"], "BLOCKED")

    def test_timeout_and_invalid_engine_results(self):
        for ended, result in ((False, "draw"), (True, ""), (True, "data_error")):
            summary = {
                "suite": "soak", "status": "PASS", "matches_completed": 1,
                "matches": [{"ended": ended, "result": result}],
            }
            proc = subprocess.CompletedProcess([], 0, json.dumps(summary), "")
            with patch.object(subprocess, "run", return_value=proc) as run:
                report = soak.run_godot_soak("godot", 900, 11, "", False)
                self.assertGreater(run.call_args.kwargs["timeout"], 900)
                self.assertEqual(report["status"], "FAIL")
                self.assertEqual(report["matches_completed"], 0)

    def test_frozen_match_fails_at_grace_without_reset(self):
        tables = soak.load_game_data()
        tables["balance"]["match"].update(time_limit_seconds=1, fixed_timestep_hz=1)
        with patch.object(soak.SimBattle, "step") as step, redirect_stdout(io.StringIO()):
            report = soak.run_sim_soak(tables, 900, 11, "", False)
        self.assertEqual(step.call_count, 6)
        self.assertEqual(report["status"], "FAIL")
        self.assertIn("grace", report["errors"][0])
        self.assertEqual(report["matches_completed"], 0)
        self.assertEqual(report["suite"], "soak_sim")
        self.assertIn("tick_throughput", report)
        self.assertNotIn("perf", report)
        self.assertEqual(report["rendered_fps"], "NOT VERIFIED")
