#!/usr/bin/env python3
"""Linux/Python counterpart of tests/run_suites.ps1.

The suite names, order, headless policy and JSON report shape intentionally match
run_suites.ps1. Windows-only export verification remains BLOCKED on Linux when
PowerShell or the Windows export artefacts are unavailable; it is never silently
reported as PASS.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUITES = (
    "balance", "sun_archer_role", "assets", "smoke", "sim", "guide", "i18n",
    "era_roster", "guide_playtest", "duel", "perf", "probe", "acceptance",
    "difficulty", "package", "export", "soak", "class_names",
)
CHOICES = SUITES + (
    "all", "soak_live", "probe_pause", "probe_turret", "probe_xp", "controller",
    "base_defence", "era_feedback", "artq",
)


def find_godot() -> str | None:
    env = os.environ.get("GODOT")
    if env and Path(env).is_file():
        return env
    candidates = (
        ROOT / "tools/godot/Godot_v4.7.2-stable_linux.x86_64",
        ROOT / "tools/godot/Godot_v4.7.2-stable_win64_console.exe",
    )
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return shutil.which("godot") or shutil.which("godot4")


def run(command: list[str], timeout: int = 600) -> tuple[int, list[str]]:
    try:
        proc = subprocess.run(
            command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except FileNotFoundError:
        return 127, [f"command not found: {command[0]}"]
    output = (proc.stdout + proc.stderr).splitlines()
    return proc.returncode, [line for line in output if line]


def summarize(name: str, code: int, output: list[str], started: float) -> dict:
    payload = None
    for line in output:
        if line.lstrip().startswith("{"):
            try:
                candidate = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(candidate, dict):
                payload = candidate
    status = "PASS" if code == 0 else "BLOCKED" if code == 3 else "FAIL"
    return {
        "suite": name,
        "status": status,
        "exitCode": code,
        "checks": int((payload or {}).get("checks", 0)),
        "seconds": round(time.monotonic() - started, 1),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", action="append", choices=CHOICES)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    selected = args.suite or ["all"]
    names = list(SUITES) if "all" in selected else selected
    godot = find_godot()
    python = sys.executable

    if godot and any(name in names for name in ("all", "smoke", "assets")):
        run([godot, "--headless", "--path", "game", "--import"], timeout=300)

    results = []
    for name in names:
        if not args.quiet:
            print(f"\n=== suite: {name} ===", flush=True)
        started = time.monotonic()
        code, output = 0, []

        def native(command: list[str], timeout: int = 600) -> tuple[int, list[str]]:
            nonlocal code, output
            run_code, run_output = run(command, timeout)
            output.extend(run_output)
            if run_code:
                code = run_code
            return run_code, run_output

        def gd(script: str, *tail: str) -> tuple[int, list[str]]:
            if not godot:
                code, output = 127, ["godot not found; set GODOT (looked for 4.7.2 in tools/godot and PATH)"]
                return code, output
            return native([godot, "--headless", "--path", "game", "--script", script, *tail])

        if name in {"smoke", "sim", "guide", "guide_playtest", "duel", "perf",
                    "acceptance", "difficulty", "era_roster", "base_defence"}:
            scripts = {
                "smoke": "scene_smoke.gd", "sim": "match_sim.gd",
                "guide": "guide_check.gd", "guide_playtest": "guide_playtest.gd",
                "duel": "duel.gd", "perf": "perf.gd",
                "acceptance": "opencode_acceptance.gd", "difficulty": "difficulty.gd",
                "era_roster": "era_roster.gd", "base_defence": "base_defence.gd",
            }
            script = scripts[name]
            if not (ROOT / "game/tests" / script).is_file():
                code, output = 3, [json.dumps({"suite": name, "status": "BLOCKED", "checks": 1,
                                               "detail": f"game/tests/{script} does not exist"})]
            else:
                tail = ("--", "--seed=12345") if name == "sim" else ()
                gd(f"res://tests/{script}", *tail)
        elif name in {"probe", "probe_pause", "probe_turret", "probe_xp"}:
            script = ROOT / "game/tests/opencode_probe.gd"
            if not script.is_file():
                code, output = 3, [json.dumps({"suite": "opencode_probe", "status": "BLOCKED",
                                               "checks": 1, "detail": "probe harness missing"})]
            else:
                probe_code, probe_output = gd("res://tests/opencode_probe.gd")
                code, output = probe_code, probe_output
                only = {"probe_pause": "PAUSE", "probe_turret": "TURRET", "probe_xp": "XP"}.get(name)
                if only:
                    payload = next((json.loads(line) for line in reversed(output)
                                    if line.lstrip().startswith("{")), {})
                    still_open = [item for item in payload.get("failed", [])
                                  if str(item).startswith(only)]
                    code = 1 if still_open else 0
        elif name == "assets":
            for check in ("audio_check.py", "asset_integrity.py", "animation_audit_check.py",
                          "animation_data_check.py"):
                native([python, f"tests/{check}"], timeout=900)
        elif name == "artq":
            native([python, "tests/phase03_qa.py"], timeout=900)
            report = ROOT / "reports/phase03_qa.json"
            if not report.is_file():
                code, output = 3, output + [json.dumps({"suite": "artq", "status": "BLOCKED",
                                                       "checks": 1, "detail": "no QA report"})]
            else:
                totals = json.loads(report.read_text(encoding="utf-8")).get("summary", {}).get("gate_totals", {})
                failed = [key for key, value in totals.items() if int(value.get("FAIL", 0))]
                checks = sum(int(value.get(key, 0)) for value in totals.values()
                             for key in ("PASS", "FAIL", "NOT VERIFIED", "NOT APPLICABLE"))
                output.append(json.dumps({"suite": "artq", "status": "FAIL" if failed else "PASS",
                                          "checks": checks, "failed": failed}))
                code = 1 if failed else 0
        elif name == "package":
            native([python, "tests/package_release_check.py"])
        elif name == "export":
            pwsh = shutil.which("pwsh") or shutil.which("powershell")
            if not pwsh:
                code, output = 3, [json.dumps({"suite": "export", "status": "BLOCKED", "checks": 1,
                                               "detail": "PowerShell is unavailable on this host"})]
            else:
                native([pwsh, "-ExecutionPolicy", "Bypass", "-File", "scripts/verify_export.ps1"])
        elif name == "controller":
            native([python, "tests/controller_check.py"])
        elif name == "era_feedback":
            native([python, "tests/era_feedback_check.py"])
        elif name == "class_names":
            native([python, "tests/class_name_collision_check.py"])
        elif name == "i18n":
            native([python, "tests/i18n_check.py"])
        elif name == "sun_archer_role":
            native([python, "tests/sun_archer_role_check.py"])
        elif name == "soak":
            native([python, "tests/soak_check.py"])
        elif name == "soak_live":
            native([python, "tests/soak_perf.py", "--mode", "godot"])
        elif name == "balance":
            native([python, "tests/balance_check.py"])
        else:
            code, output = 1, [f"unsupported suite: {name}"]

        if not args.quiet:
            for line in output:
                if not line.startswith(("WARNING:", "ERROR:", "   at: ")):
                    print(line)
        result = summarize(name, code, output, started)
        results.append(result)
        if not args.quiet:
            print(f"-> {name}: {result['status']} ({result['checks']} checks, {result['seconds']}s)")

    failed = any(item["status"] == "FAIL" for item in results)
    blocked = any(item["status"] == "BLOCKED" for item in results)
    status = "FAIL" if failed else "PASS_WITH_BLOCKED" if blocked else "PASS"
    report = {"generatedAt": datetime.now(timezone.utc).isoformat(), "suites": results, "status": status}
    report_dir = ROOT / "reports"
    report_dir.mkdir(exist_ok=True)
    (report_dir / "_suites.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if not args.quiet:
        print(f"\nOVERALL: {status}")
    return 1 if failed else 3 if blocked else 0


if __name__ == "__main__":
    raise SystemExit(main())
