"""Run python3 tests/test_early_game_smoke.py for live Godot opening evidence."""

import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports" / "_early_game_smoke" / "report.json"
PINNED = ROOT / "tools/godot/Godot_v4.7.2-stable_win64_console.exe"
EVENTS = ("match_initialized", "player_trained", "enemy_deployed", "player_hit")
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
ERROR = re.compile(r"\b(error|fatal|crash|crashed|segmentation fault)\b", re.I)


def engine():
    if os.getenv("GODOT"):
        return os.environ["GODOT"]
    if PINNED.is_file():
        return str(PINNED)
    return shutil.which("godot") or shutil.which("godot4") or "godot"


def launch(command, timeout):
    result = {"command": command, "exit_code": None, "stdout": "", "stderr": ""}
    try:
        process = subprocess.run(
            command, cwd=ROOT, capture_output=True, encoding="utf-8", errors="replace",
            timeout=timeout, creationflags=FLAGS,
        )
        result.update(exit_code=process.returncode, stdout=process.stdout, stderr=process.stderr)
        if process.returncode:
            result["error"] = f"Godot exited with {process.returncode}"
        elif ERROR.search(process.stdout + "\n" + process.stderr):
            result["error"] = "Godot reported an error"
    except subprocess.TimeoutExpired as exc:
        result["error"] = f"Godot timed out after {timeout}s"
        for stream in ("stdout", "stderr"):
            value = getattr(exc, stream) or b""
            result[stream] = value.decode(errors="replace") if isinstance(value, bytes) else value
    except FileNotFoundError as exc:
        result.update(status="BLOCKED", error=f"Godot not found: {exc}")
    except OSError as exc:
        result["error"] = str(exc)
    return result


def run_smoke(path=REPORT, *, script="early_game_smoke.gd", events=EVENTS):
    base = [engine(), "--headless", "--path", "game"]
    command = [*base, "--script", f"res://tests/{script}"]
    report = {"status": "FAIL", "command": command, "events": [], "exit_code": None}
    try:
        report["commit"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, creationflags=FLAGS, timeout=10,
        ).strip()
        # A fresh checkout needs imported textures and the global script class cache.
        setup = launch([*base, "--import"], 120)
        report["import"] = setup
        if "error" in setup:
            report.update(status=setup.get("status", "FAIL"), error=setup["error"])
        else:
            report.update(launch(command, 30))
            report["events"] = [
                line.removeprefix("OPENING ") for line in report["stdout"].splitlines()
                if line.startswith("OPENING ")
            ]
            missing = sorted(set(events) - set(report["events"]))
            if missing:
                report.setdefault("error", "Missing events: " + ", ".join(missing))
            if "error" not in report:
                report["status"] = "PASS"
    except (OSError, subprocess.SubprocessError) as exc:
        report["error"] = str(exc)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


class EarlyGameSmoke(unittest.TestCase):
    def check_run(self, outcome, status, *, importing=False):
        path = Mock()
        results = [] if importing else [subprocess.CompletedProcess([], 0, "", "")]
        with (
            patch("subprocess.check_output", return_value="abc"),
            patch("subprocess.run", side_effect=[*results, outcome]) as run,
        ):
            report = run_smoke(path)
        self.assertEqual(report["status"], status, report)
        self.assertEqual(json.loads(path.write_text.call_args.args[0]), report)
        self.assertEqual(report["commit"], "abc")
        for call in run.call_args_list:
            self.assertIn("--headless", call.args[0])
            self.assertEqual(call.kwargs["creationflags"], FLAGS)
            self.assertGreater(call.kwargs["timeout"], 0)
        if not importing:
            self.assertEqual(run.call_args.args[0], report["command"])
        return report

    def test_opening(self):
        output = "\n".join(f"OPENING {event}" for event in EVENTS)
        report = self.check_run(subprocess.CompletedProcess([], 0, output, ""), "PASS")
        self.assertEqual(report["events"], list(EVENTS))
        self.assertEqual(report["exit_code"], 0)
        for line in output.splitlines():
            with self.subTest(missing=line):
                self.check_run(subprocess.CompletedProcess([], 0, output.replace(line, ""), ""), "FAIL")
        self.check_run(subprocess.CompletedProcess([], 0, "Godot Engine", ""), "FAIL")

    def test_crash_and_error_output_fail(self):
        output = "\n".join(f"OPENING {event}" for event in EVENTS)
        for code, extra, error in [
            (-11, "", ""), (1, "", ""), (0, "\nSCRIPT ERROR: bad script", ""),
            (0, "", "ERROR: engine failure"), (0, "\nFATAL: crash", ""),
        ]:
            with self.subTest(code=code, extra=extra, error=error):
                self.check_run(subprocess.CompletedProcess([], code, output + extra, error), "FAIL")

    def test_timeout_preserves_partial_evidence(self):
        timeout = subprocess.TimeoutExpired([], 30, b"OPENING match_initialized\n", b"stalled")
        report = self.check_run(timeout, "FAIL")
        self.assertEqual(report["events"], ["match_initialized"])
        self.assertEqual(report["stderr"], "stalled")
        self.assertIsNone(report["exit_code"])

    def test_missing_engine_and_import_failure(self):
        self.check_run(FileNotFoundError("godot"), "BLOCKED", importing=True)
        self.check_run(subprocess.CompletedProcess([], 0, "Parse Error: bad", ""), "FAIL",
                       importing=True)


if __name__ == "__main__":
    evidence = run_smoke()
    print(REPORT)
    print(json.dumps(evidence, indent=2))
    sys.exit({"PASS": 0, "FAIL": 1, "BLOCKED": 2}[evidence["status"]])
