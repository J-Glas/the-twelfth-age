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
    def test_objectdb_class_cache_warning_is_not_a_resource_error(self):
        warning = "WARNING: 6 ObjectDB instances were leaked at exit (run with `--verbose` for details)."
        self.assertIsNone(soak.GODOT_ERROR_RE.match(warning))
        self.assertIsNotNone(soak.GODOT_ERROR_RE.match("ERROR: 2 resources still in use at exit."))
        self.assertIsNotNone(soak.GODOT_ERROR_RE.match("SCRIPT ERROR: invalid call"))
        self.assertIsNotNone(soak.GODOT_ERROR_RE.match("WARNING: 2 Orphan StringName instances leaked"))

    def test_live_wrapper_keeps_resource_errors_hard_but_allows_class_cache_warning(self):
        summary = {
            "suite": "soak", "status": "PASS", "checks": 17, "failed": [],
            "matches_completed": 1, "matches": [{"ended": True, "result": "defeat"}],
        }
        warning = "WARNING: 6 ObjectDB instances were leaked at exit (run with `--verbose` for details)."
        with patch.object(
            subprocess, "run",
            return_value=subprocess.CompletedProcess([], 0, json.dumps(summary) + "\n" + warning, ""),
        ):
            report = soak.run_godot_soak("godot", 900, 11, "", True)
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["warnings_count"], 1)

        with patch.object(
            subprocess, "run",
            return_value=subprocess.CompletedProcess(
                [], 0, json.dumps(summary) + "\nERROR: 2 resources still in use at exit.", ""
            ),
        ):
            report = soak.run_godot_soak("godot", 900, 11, "", True)
        self.assertEqual(report["status"], "FAIL")
        self.assertTrue(report["errors"])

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
