#!/usr/bin/env python3
"""Automated tests for tests/smoke_boot.py (issue #10 headless boot-and-play smoke).

Runs on Linux CI without a Godot installation using stdlib unittest (and works under
pytest as well):
    python3 -m unittest tests/test_smoke_boot.py
    pytest tests/test_smoke_boot.py
"""

from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

import smoke_boot  # noqa: E402


SAMPLE_COMMANDS = {
    "pan_camera": 2,
    "train_unit": 3,
    "cancel_queued": 1,
    "buy_turret": 1,
    "toggle_pause": 2,
    "sell_turret": 1,
    "use_special": 1,
    "upgrade_base": 1,
    "advance_era_check": 1,
    "restart": 1,
}


def _sample_verdict(commands: dict | None = None, status: str = "PASS") -> dict:
    return {
        "suite": "smoke_boot",
        "status": status,
        "seed": 42,
        "difficulty": "veteran",
        "seconds_limit": 30.0,
        "simulated_seconds": 30.0,
        "steps": 1800,
        "ended": False,
        "result": "",
        "player_era": 0,
        "enemy_era": 0,
        "units_trained": 3,
        "commands": SAMPLE_COMMANDS if commands is None else commands,
        "metadata": {"name": "Age Evolution", "version": "0.3.0"},
        "failed": [] if status == "PASS" else ["forced failure"],
    }


def _sample_log_text(verdict: dict, extra_lines: list[str] | None = None) -> str:
    lines = [
        "Godot Engine v4.7.2.stable.official",
        "SMOKE boot entry=main_menu seed=42 seconds_limit=30.0",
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


def _write_mock_godot(
    directory: Path,
    args_record: Path,
    exit_code: int = 0,
    verdict: dict | None = None,
    extra_lines: list[str] | None = None,
) -> Path:
    """Create an executable mock Godot binary that records invocations and prints smoke output."""
    script = directory / "mock_godot.py"
    payload = _sample_log_text(verdict or _sample_verdict(), extra_lines=extra_lines)
    verdict_json = json.dumps(verdict or _sample_verdict())
    body = textwrap.dedent(
        f"""\
        #!{sys.executable}
        import json
        import sys
        from pathlib import Path

        record = Path({str(args_record)!r})
        with record.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(sys.argv[1:]) + "\\n")

        if "--import" in sys.argv:
            print("Godot Engine v4.7.2.stable.official (mock import)")
            sys.exit(0)

        for arg in sys.argv[1:]:
            if arg.startswith("--smoke-out="):
                out_path = Path(arg.split("=", 1)[1])
                out_path.write_text({verdict_json!r} + "\\n", encoding="utf-8")

        sys.stdout.write({payload!r})
        sys.exit({exit_code})
        """
    )
    script.write_text(body, encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return script


class SmokeBootTests(unittest.TestCase):
    def test_static_run_exits_zero_and_writes_log_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "artifacts"
            code = smoke_boot.main(["--mode", "static", "--log-dir", str(out_dir)])
            self.assertEqual(code, 0)

            log_path = out_dir / "smoke_boot.log"
            report_path = out_dir / "report.json"
            self.assertTrue(log_path.is_file(), "smoke_boot.log artifact must be written")
            self.assertTrue(report_path.is_file(), "report.json artifact must be written")

            log_text = log_path.read_text(encoding="utf-8")
            self.assertIn("Age Evolution", log_text)
            self.assertIn("Windows-only manual verification", log_text)

            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(report["suite"], "smoke_boot")
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(report["failures"], 0)
            self.assertEqual(report["engine_boot_status"], "NOT VERIFIED")
            self.assertGreater(report["checks"], 20)

    def test_live_mode_with_mock_godot_end_to_end(self) -> None:
        if os.name == "nt":
            self.skipTest("POSIX executable shebang stub is Linux/macOS CI specific")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            out_dir = tmp_path / "artifacts"
            args_record = tmp_path / "invocations.jsonl"
            mock_engine = _write_mock_godot(tmp_path, args_record)

            code = smoke_boot.main([
                "--mode", "live",
                "--godot", str(mock_engine),
                "--seconds", "30",
                "--seed", "42",
                "--log-dir", str(out_dir),
            ])
            self.assertEqual(code, 0)

            calls = [json.loads(line) for line in args_record.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(calls), 2, "expected --import followed by --smoke")
            self.assertEqual(calls[0], ["--headless", "--path", "game", "--import"])
            self.assertEqual(calls[1][:5], ["--headless", "--path", "game", "--", "--smoke"])
            self.assertIn("--smoke-seconds=30.0", calls[1])
            self.assertIn("--smoke-seed=42", calls[1])

            report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(report["engine_boot_status"], "PASS")
            self.assertEqual(report["mode"], "live")
            self.assertGreaterEqual(len(report["trace"]), 10)

            log_text = (out_dir / "smoke_boot.log").read_text(encoding="utf-8")
            self.assertIn("--- SMOKE Command Trace ---", log_text)
            self.assertIn("SMOKE cmd cancel_queued", log_text)
            self.assertIn("SMOKE cmd restart verified=true", log_text)

    def test_live_mode_fails_on_engine_crash(self) -> None:
        if os.name == "nt":
            self.skipTest("POSIX executable shebang stub is Linux/macOS CI specific")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            out_dir = tmp_path / "artifacts"
            args_record = tmp_path / "invocations.jsonl"
            mock_engine = _write_mock_godot(tmp_path, args_record, exit_code=139)

            code = smoke_boot.main([
                "--mode", "live",
                "--godot", str(mock_engine),
                "--log-dir", str(out_dir),
            ])
            self.assertEqual(code, 1)
            report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "FAIL")
            self.assertTrue(any("exits 0" in f for f in report["failed"]))

    def test_live_mode_fails_on_script_error_in_log(self) -> None:
        if os.name == "nt":
            self.skipTest("POSIX executable shebang stub is Linux/macOS CI specific")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            out_dir = tmp_path / "artifacts"
            args_record = tmp_path / "invocations.jsonl"
            mock_engine = _write_mock_godot(
                tmp_path,
                args_record,
                extra_lines=['SCRIPT ERROR: Invalid call at battle.gd:12'],
            )

            code = smoke_boot.main([
                "--mode", "live",
                "--godot", str(mock_engine),
                "--log-dir", str(out_dir),
            ])
            self.assertEqual(code, 1)
            report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "FAIL")
            self.assertTrue(any("ERROR/FATAL" in f for f in report["failed"]))

    def test_live_mode_fails_when_command_missing(self) -> None:
        if os.name == "nt":
            self.skipTest("POSIX executable shebang stub is Linux/macOS CI specific")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            out_dir = tmp_path / "artifacts"
            args_record = tmp_path / "invocations.jsonl"
            incomplete = dict(SAMPLE_COMMANDS)
            incomplete.pop("cancel_queued")
            mock_engine = _write_mock_godot(
                tmp_path,
                args_record,
                verdict=_sample_verdict(commands=incomplete),
            )

            code = smoke_boot.main([
                "--mode", "live",
                "--godot", str(mock_engine),
                "--log-dir", str(out_dir),
            ])
            self.assertEqual(code, 1)
            report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
            self.assertTrue(any("cancel_queued" in f for f in report["failed"]))

    def test_live_mode_fails_when_godot_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "artifacts"
            code = smoke_boot.main([
                "--mode", "live",
                "--godot", str(Path(tmp) / "missing_godot"),
                "--log-dir", str(out_dir),
            ])
            self.assertEqual(code, 1)

    def test_replay_mode_accepts_good_log_and_rejects_fatal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            good_replay = tmp_path / "good.log"
            good_replay.write_text(_sample_log_text(_sample_verdict()), encoding="utf-8")
            code_ok = smoke_boot.main(["--replay", str(good_replay), "--log-dir", str(tmp_path / "ok")])
            self.assertEqual(code_ok, 0)
            ok_report = json.loads((tmp_path / "ok" / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(ok_report["engine_boot_status"], "REPLAY_PASS")

            bad_replay = tmp_path / "bad.log"
            bad_replay.write_text(
                _sample_log_text(_sample_verdict(), extra_lines=["FATAL: unrecoverable crash"]),
                encoding="utf-8",
            )
            code_fail = smoke_boot.main(["--replay", str(bad_replay), "--log-dir", str(tmp_path / "bad")])
            self.assertEqual(code_fail, 1)


if __name__ == "__main__":
    unittest.main()
