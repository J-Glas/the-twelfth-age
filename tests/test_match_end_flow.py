"""Live end-screen integration test using the same engine discovery as match smoke."""

import json
import unittest

from test_match_smoke import find_engine, run_godot, scan_log


class MatchEndFlow(unittest.TestCase):
    def test_rematches_and_menu(self):
        engine = find_engine(None)
        self.assertIsNotNone(engine, "Set GODOT to the Godot console executable")
        for args in [("--import",), ("--script", "res://tests/match_end_flow.gd")]:
            run = run_godot(engine, "--headless", *args, timeout=600)
            output = run.stdout + run.stderr
            self.assertEqual(run.returncode, 0, output)
            self.assertFalse(scan_log(output)[0], output)

        def rows(prefix):
            return [json.loads(line.removeprefix(prefix)) for line in run.stdout.splitlines()
                    if line.startswith(prefix)]

        initial, = rows("INITIAL ")
        self.assertFalse(initial["ended"])
        self.assertEqual(initial["time"], 0)
        ends = rows("END ")
        expected = ["victory", "defeat", "victory", "defeat", "draw"]
        self.assertEqual(len(ends), len(expected), output)
        for index, end in enumerate(ends):
            state = end["snapshot"]
            self.assertTrue(state["ended"] and end["visible"] and end["frozen"])
            self.assertGreater(state["time"], 0)
            self.assertEqual(state["result"], expected[index])
            self.assertEqual(end["signals"], expected[:index + 1])
            self.assertTrue(end["headline"].startswith(expected[index].upper()))
            self.assertIn("Match time", end["summary"])
            fallen = [side for side, stats in state["sides"].items() if stats["base_health"] <= 0]
            if index < 2:
                self.assertEqual(fallen, [["enemy"], ["player"]][index])
                self.assertIn("base has fallen", end["headline"])
            else:
                self.assertEqual(fallen, [])
                self.assertIn("time ran out", end["headline"])
        self.assertEqual(rows("RESET "), [{"snapshot": initial, "visible": False}] * (len(expected) - 1))
        self.assertIn("MENU res://scenes/main_menu.tscn", run.stdout.splitlines())


if __name__ == "__main__":
    unittest.main()
