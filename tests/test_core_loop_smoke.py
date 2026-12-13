"""Run python3 tests/test_core_loop_smoke.py with GODOT or godot4 on PATH."""

import json
import sys
import unittest
from unittest.mock import Mock, patch

from test_early_game_smoke import ROOT, run_smoke

REPORT = ROOT / "reports" / "_core_loop_smoke" / "report.json"
EVENTS = ("match_initialized", "player_trained", "player_hit", "xp_gained", "era_advanced")


def run_loop(path=REPORT):
    return run_smoke(path, script="core_loop_smoke.gd", events=EVENTS)


class CoreLoopSmoke(unittest.TestCase):
    def test_default_match(self):
        report = run_loop()
        self.assertEqual(report["status"], "PASS", json.dumps(report, indent=2))

    def test_clean_exit_requires_all_milestones(self):
        for missing in (None, *EVENTS):
            output = "\n".join(f"OPENING {event}" for event in EVENTS if event != missing)
            path = Mock()
            with (
                self.subTest(missing=missing),
                patch("subprocess.check_output", return_value="abc"),
                patch("subprocess.run", return_value=Mock(returncode=0, stdout=output, stderr="")),
            ):
                report = run_loop(path)
                self.assertEqual(report["status"], "FAIL" if missing else "PASS")
                if missing:
                    self.assertIn(missing, report["error"])
                self.assertEqual(json.loads(path.write_text.call_args.args[0]), report)


if __name__ == "__main__":
    evidence = run_loop()
    print(REPORT)
    print(json.dumps(evidence, indent=2))
    sys.exit({"PASS": 0, "FAIL": 1, "BLOCKED": 2}[evidence["status"]])
