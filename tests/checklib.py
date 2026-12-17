"""Shared harness for the deterministic tests/ check suites.

Every tests/*_check.py prints `ok`/`FAIL` lines and a final JSON summary. The
harness (counter, failure sink, data loader, Godot runner, summary printer)
lives here once, so each suite stays single-purpose. Run a suite directly,
e.g. `python tests/balance_check.py`.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "game" / "data"
SCRIPTS = ROOT / "game" / "scripts"
PINNED_GODOT = ROOT / "tools" / "godot" / "Godot_v4.7.2-stable_win64_console.exe"

failures: list[str] = []
checks = 0


def check(condition: bool, label: str, detail: str = "") -> None:
    global checks
    checks += 1
    if condition:
        print(f"ok    {label}")
    else:
        failures.append(label if not detail else f"{label} ({detail})")
        print(f"FAIL  {label}  {detail}")


def load(name: str) -> dict:
    path = DATA / name
    if not path.is_file():
        failures.append(f"missing data file {name}")
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:  # pragma: no cover - only on a broken edit
        failures.append(f"{name} is not valid JSON: {exc}")
        return {}


def function_body(script: str, name: str) -> str:
    """The text of one GDScript function, from its `func` line to the next one."""
    match = re.search(rf"^(?:static\s+)?func {re.escape(name)}\b.*?(?=^(?:static\s+)?func |\Z)", script, re.M | re.S)
    return match.group(0) if match else ""


def run_godot(tail: list[str]) -> str:
    """Run the pinned headless Godot: once with --import, then with `tail`."""
    engine = PINNED_GODOT if PINNED_GODOT.is_file() else shutil.which("godot") or shutil.which("godot4")
    if not engine:
        raise FileNotFoundError(f"Godot missing at {PINNED_GODOT} and on PATH (godot, godot4)")
    run = None
    for args in (["--import"], tail):
        run = subprocess.run(
            [engine, "--headless", "--path", "game", *args],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=600,
        )
        if run.returncode or "SCRIPT ERROR:" in run.stderr:
            raise RuntimeError(f"{args[0]} failed\n{run.stdout}\n{run.stderr}")
    return run.stdout


def finish(suite: str, status: str | None = None, extra: dict | None = None) -> int:
    report = {
        "suite": suite,
        "checks": checks,
        "failures": len(failures),
        "failed": failures,
        "status": status or ("PASS" if not failures else "FAIL"),
    }
    if extra:
        report.update(extra)
    print(json.dumps(report))
    return 0 if not failures else 1
