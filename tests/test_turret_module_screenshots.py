import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import turret_module_screenshots as shots
from test_release_screenshots import frame


class TurretModuleScreenshots(unittest.TestCase):
    def test_capture_then_check(self):
        with tempfile.TemporaryDirectory(dir=shots.ROOT) as folder:
            output = Path(folder)
            manifest = output / "issue_175_turrets.json"
            written = []

            def render(executable, *args):
                if args == ("--headless", "--import"):
                    return
                self.assertIn("res://tests/capture.gd", args)
                self.assertIn("--release", args)
                self.assertIn("--turrets=3", args)
                out = next(arg.split("=", 1)[1] for arg in args if arg.startswith("--out="))
                path = shots.ROOT / out
                path.write_bytes(frame(100 + len(written)))
                written.append(path)

            with patch.object(shots, "OUTPUT", output), patch.object(
                shots, "MANIFEST", manifest
            ), patch.object(shots, "run_godot", side_effect=render) as launch, patch.object(
                shots, "commit_hash", return_value="abc123"
            ), patch.object(sys, "argv", ["capture", "-Interactive"]):
                shots.main()
                self.assertEqual(launch.call_count, 7)
                self.assertEqual(len(written), 6)
                report = json.loads(manifest.read_text(encoding="utf-8"))
                self.assertEqual(report["issue"], 175)
                self.assertEqual(report["commit"], "abc123")
                self.assertEqual(report["capture_status"], "PASS")
                self.assertEqual(report["visual_review"], "NOT VERIFIED")
                self.assertEqual(len(report["screenshots"]), 6)
                sys.argv[-1] = "--check"
                shots.main()
                self.assertEqual(launch.call_count, 7)
                written[-1].write_bytes(written[0].read_bytes())
                with self.assertRaisesRegex(ValueError, "Duplicate"):
                    shots.main()


if __name__ == "__main__":
    unittest.main()
