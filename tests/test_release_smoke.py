"""Run python3 tests/test_release_smoke.py or pytest -s tests/ with Godot on PATH."""

import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "game/assets"


def test_release_assets():
    art = json.loads((ASSETS / "art_manifest.json").read_text(encoding="utf-8"))["art"]
    units = json.loads((ASSETS / "units/units_manifest.json").read_text(encoding="utf-8"))["units"]
    paths = list(art)
    for unit, sheet in units.items():
        for cycle, spec in sheet["cycles"].items():
            for team in spec["teams"]:
                for frame in range(spec["frames"]):
                    paths.append(f"units/{unit}/{cycle}/{team}/{cycle}_{frame:02d}.png")
    missing = [name for name in paths if not (ASSETS / name).is_file()]
    if not art or not units or missing:
        raise AssertionError(f"Empty manifest or missing assets: {missing}")


def run_godot(executable, *args, timeout):
    process = subprocess.run(
        [executable, "--headless", "--path", "game", *args],
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        encoding="utf-8", errors="replace", timeout=timeout,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if process.returncode or "ERROR:" in process.stdout:
        raise AssertionError(f"Godot {args} exited {process.returncode}\n{process.stdout}")
    return process.stdout


def test_release_match():
    bundled = ROOT / "tools/godot/Godot_v4.7.2-stable_win64_console.exe"
    engine = os.getenv("GODOT") or (bundled if bundled.is_file() else None)
    engine = engine or shutil.which("godot4") or shutil.which("godot")
    if not engine:
        raise RuntimeError("Godot 4.7.2 missing. Set GODOT to the engine executable.")
    run_godot(engine, "--import", timeout=300)
    output = run_godot(
        engine, "--fixed-fps", "60", "--script", "res://tests/release_smoke.gd", timeout=45
    )
    for line in output.splitlines():
        if line.startswith("{"):
            try:
                report = json.loads(line)
            except json.JSONDecodeError:
                continue
            if report.get("suite") == "release_smoke" and report.get("status") == "PASS":
                print(line)
                return
    raise AssertionError(f"Missing release smoke PASS report\n{output}")


if __name__ == "__main__":
    test_release_assets()
    test_release_match()
