#!/usr/bin/env python3
"""Stdlib tests for the headless boot-and-play smoke runner (issue #10)."""

from __future__ import annotations

import importlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

smoke_boot = importlib.import_module("smoke_boot")


SAMPLE_COMMANDS = {
    "pan_camera": 2,
    "train_unit": 1,
    "cancel_queued": 1,
    "buy_turret": 1,
    "toggle_pause": 2,
    "sell_turret": 1,
    "use_special": 1,
    "upgrade_base": 1,
    "advance_era_check": 1,
    "restart": 1,
}


def sample_verdict(commands: dict | None = None, status: str = "PASS") -> dict:
    return {
        "suite": "smoke_boot",
        "status": status,
        "seed": 42,
        "difficulty": "veteran",
        "seconds_limit": 45.0,
        "simulated_seconds": 45.0,
        "steps": 2700,
        "ended": False,
        "result": "",
        "player_era": 0,
        "enemy_era": 0,
        "units_trained": 1,
        "commands": SAMPLE_COMMANDS if commands is None else commands,
        "metadata": {"name": "The Twelfth Age", "version": "0.1.0"},
        "failed": [] if status == "PASS" else ["forced failure"],
    }


def sample_log(verdict: dict, extra_lines: list[str] | None = None) -> str:
    lines = [
        "Godot Engine v4.7.2.stable.official",
        "SMOKE boot entry=main_menu seed=42 seconds_limit=45.0",
        "SMOKE match_start difficulty=veteran era=0 supplies=150",
        "SMOKE cmd pan_camera before=640.0 mid=760.0 after=640.0",
        "SMOKE cmd train_unit unit=mythic_hoplite",
        "SMOKE cmd cancel_queued order_id=2",
        "SMOKE cmd buy_turret turrets=1",
        "SMOKE cmd toggle_pause verified=true",
        "SMOKE cmd advance_era_check ok=false reason=not enough experience t=2.25",
        "SMOKE cmd sell_turret t=4.50",
        "SMOKE cmd use_special t=6.00",
        "SMOKE tick t=10.00 era=0 supplies=24 xp=1.2 units=1 enemy_units=1",
        "SMOKE cmd upgrade_base t=22.50",
        "SMOKE cmd restart verified=true",
        *(extra_lines or []),
        json.dumps(verdict),
    ]
    return "\n".join(lines) + "\n"


def completed(output: str = "", returncode: int = 0) -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess(
        args=["godot"],
        returncode=returncode,
        stdout=output,
        stderr="",
    )


class SmokeBootTests(unittest.TestCase):
    def read_report(self, folder: Path) -> dict:
        return json.loads((folder / "report.json").read_text(encoding="utf-8"))

    def test_static_run_writes_artifacts_and_marks_engine_not_verified(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "artifacts"
            code = smoke_boot.main(["--mode", "static", "--log-dir", str(out_dir)])
            self.assertEqual(code, 0)
            self.assertTrue((out_dir / "smoke_boot.log").is_file())
            report = self.read_report(out_dir)
            self.assertEqual(report["suite"], "smoke_boot")
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(report["engine_boot_status"], "NOT VERIFIED")
            self.assertGreater(report["checks"], 20)
            self.assertIn("Windows-only manual verification", (out_dir / "smoke_boot.log").read_text(encoding="utf-8"))

    def test_auto_without_godot_uses_static_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "artifacts"
            with patch.object(smoke_boot, "find_engine", return_value=None):
                code = smoke_boot.main(["--log-dir", str(out_dir)])
            self.assertEqual(code, 0)
            report = self.read_report(out_dir)
            self.assertEqual(report["mode"], "static")
            self.assertEqual(report["engine_boot_status"], "NOT VERIFIED")
            self.assertTrue(report["notes"])

    def test_live_mode_with_mock_godot_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "artifacts"
            out_dir.mkdir()
            stale_verdict = out_dir / "engine_verdict.json"
            stale_verdict.write_text(json.dumps(sample_verdict(status="FAIL")), encoding="utf-8")
            runs = [
                completed("Godot Engine v4.7.2.stable.official (mock import)"),
                completed(sample_log(sample_verdict())),
            ]
            with patch.object(smoke_boot, "find_engine", return_value="/mock/godot"), patch.object(
                smoke_boot.subprocess, "run", side_effect=runs
            ) as run:
                code = smoke_boot.main([
                    "--mode", "live",
                    "--godot", "/mock/godot",
                    "--seconds", "45",
                    "--seed", "42",
                    "--log-dir", str(out_dir),
                ])
            self.assertEqual(code, 0)
            self.assertEqual(run.call_count, 2)
            import_call = run.call_args_list[0].args[0]
            smoke_call = run.call_args_list[1].args[0]
            self.assertEqual(import_call, ["/mock/godot", "--headless", "--path", "game", "--import"])
            self.assertEqual(smoke_call[:6], ["/mock/godot", "--headless", "--path", "game", "--", "--smoke"])
            self.assertIn("--smoke-seconds=45.0", smoke_call)
            self.assertIn("--smoke-seed=42", smoke_call)
            report = self.read_report(out_dir)
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(report["engine_boot_status"], "PASS")
            self.assertEqual(report["mode"], "live")
            self.assertGreaterEqual(len(report["trace"]), 10)
            self.assertFalse(stale_verdict.exists(), "a stale verdict must not survive a new live run")
            self.assertIn("--- SMOKE Command Trace ---", (out_dir / "smoke_boot.log").read_text(encoding="utf-8"))

    def test_live_mode_fails_on_engine_crash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "artifacts"
            runs = [completed(), completed(sample_log(sample_verdict()), returncode=139)]
            with patch.object(smoke_boot, "find_engine", return_value="/mock/godot"), patch.object(
                smoke_boot.subprocess, "run", side_effect=runs
            ):
                code = smoke_boot.main(["--mode", "live", "--log-dir", str(out_dir)])
            self.assertEqual(code, 1)
            report = self.read_report(out_dir)
            self.assertEqual(report["status"], "FAIL")
            self.assertTrue(any("exits 0" in failure for failure in report["failed"]))

    def test_live_mode_fails_on_script_error_in_log(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "artifacts"
            runs = [
                completed(),
                completed(sample_log(sample_verdict(), ["SCRIPT ERROR: Invalid call at battle.gd:12"])),
            ]
            with patch.object(smoke_boot, "find_engine", return_value="/mock/godot"), patch.object(
                smoke_boot.subprocess, "run", side_effect=runs
            ):
                code = smoke_boot.main(["--mode", "live", "--log-dir", str(out_dir)])
            self.assertEqual(code, 1)
            report = self.read_report(out_dir)
            self.assertTrue(any("ERROR/FATAL" in failure for failure in report["failed"]))

    def test_live_mode_fails_when_command_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "artifacts"
            commands = dict(SAMPLE_COMMANDS)
            commands.pop("cancel_queued")
            runs = [completed(), completed(sample_log(sample_verdict(commands=commands)))]
            with patch.object(smoke_boot, "find_engine", return_value="/mock/godot"), patch.object(
                smoke_boot.subprocess, "run", side_effect=runs
            ):
                code = smoke_boot.main(["--mode", "live", "--log-dir", str(out_dir)])
            self.assertEqual(code, 1)
            report = self.read_report(out_dir)
            self.assertTrue(any("cancel_queued" in failure for failure in report["failed"]))

    def test_live_mode_fails_when_godot_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "artifacts"
            with patch.object(smoke_boot, "find_engine", return_value=None):
                code = smoke_boot.main(["--mode", "live", "--log-dir", str(out_dir)])
            self.assertEqual(code, 1)
            report = self.read_report(out_dir)
            self.assertEqual(report["engine_boot_status"], "FAIL")
            self.assertTrue(any("Godot binary available" in failure for failure in report["failed"]))

    def test_replay_mode_accepts_good_log_and_rejects_fatal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            good_replay = tmp_path / "good.log"
            good_replay.write_text(sample_log(sample_verdict()), encoding="utf-8")
            code_ok = smoke_boot.main(["--replay", str(good_replay), "--log-dir", str(tmp_path / "ok")])
            self.assertEqual(code_ok, 0)
            ok_report = self.read_report(tmp_path / "ok")
            self.assertEqual(ok_report["engine_boot_status"], "REPLAY_PASS")

            bad_replay = tmp_path / "bad.log"
            bad_replay.write_text(
                sample_log(sample_verdict(), ["FATAL: unrecoverable crash"]),
                encoding="utf-8",
            )
            code_fail = smoke_boot.main(["--replay", str(bad_replay), "--log-dir", str(tmp_path / "bad")])
            self.assertEqual(code_fail, 1)
            bad_report = self.read_report(tmp_path / "bad")
            self.assertEqual(bad_report["engine_boot_status"], "FAIL")

    def test_error_scan_ignores_warnings_but_rejects_fatal_and_parse_errors(self) -> None:
        output = "\n".join([
            "WARNING: harmless",
            "ERROR: engine failure",
            "FATAL: crash",
            "SCRIPT ERROR: script failure",
            "Parse Error: invalid syntax",
            "ERROR: Parent node is busy setting up children",
        ])
        self.assertEqual(len(smoke_boot.scan_error_lines(output)), 5)

    def test_invalid_duration_and_mode_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            smoke_boot.run_smoke(seconds=0, mode="static")
        with self.assertRaises(ValueError):
            smoke_boot.run_smoke(mode="unknown")


if __name__ == "__main__":
    unittest.main()
