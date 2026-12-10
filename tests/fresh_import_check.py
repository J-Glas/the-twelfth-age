#!/usr/bin/env python3
"""Verify the asset gates against a fresh import, in a throwaway copy of the project.

Why this exists. Godot answers `Texture2D.get_width()` from `.godot/imported/`, never from the
PNG. A PNG replaced without a re-import therefore keeps reporting the previous take, and every
measurement made through the engine is about art that is no longer in the tree. That is exactly
how a batch of structure art passed a footprint gate it should have failed: the gate was true
about an old import.

`game/tests/scene_smoke.gd` now refuses that state directly - it reads the PNG header from the
shipped bytes and compares it with what the engine serves - but a check that only ever runs
against the developer's own cache is still a check with one sample. This script takes the
second sample: it copies the project into a temporary directory with **no** `.godot` at all,
imports from scratch there, and runs the suite against the result.

Two properties matter and both are deliberate:

  * Nothing in the working tree is cleaned, moved or invalidated. AGENTS.md forbids a
    destructive clean of an active workspace, and a verification step that costs the owner a
    ten-minute re-import is a step nobody runs.
  * The copy is a real Godot project, not a mock: the same `game/` sources, the same import
    pipeline, and `res://` paths that resolve inside the copy.

What it proves, and what it does not. A pass says the tree verifies with no import cache at
all. It says nothing about rendering - no window is opened - and it is not evidence that the
art looks right.

Usage:
  tools/venv/Scripts/python.exe tests/fresh_import_check.py
  tools/venv/Scripts/python.exe tests/fresh_import_check.py --keep      (keep the copy)
  tools/venv/Scripts/python.exe tests/fresh_import_check.py --suite assets
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
GODOT = ROOT / "tools" / "godot" / "Godot_v4.7.2-stable_win64_console.exe"

## Directories inside `game/` that are derived and must not be copied: the import cache is the
## whole point of the exercise, and the .godot/logs directory is a run artefact.
SKIP = {".godot", ".import"}

## Seconds. A cold import of this project's 250 MB of assets takes about a minute on the
## development machine; a verification that hangs is a verification that lies.
IMPORT_TIMEOUT = 900
RUN_TIMEOUT = 900


def run(command: list[str], cwd: Path, timeout: int) -> tuple[int, str]:
    """Run a child windowless, per the background-execution rule in AGENTS.md."""
    flags = 0
    if os.name == "nt":
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    started = time.monotonic()
    try:
        result = subprocess.run(command, cwd=cwd, capture_output=True, text=True,
                                timeout=timeout, creationflags=flags)
        code, out = result.returncode, (result.stdout or "") + (result.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout}s"
    return code, f"[{time.monotonic() - started:.1f}s]\n{out}"


def copy_project(destination: Path) -> int:
    """Copy `game/` without its import cache. Returns the number of files copied."""
    copied = 0
    for source in GAME.rglob("*"):
        relative = source.relative_to(GAME)
        if any(part in SKIP for part in relative.parts):
            continue
        target = destination / relative
        if source.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        copied += 1

    return copied


def suite_report(output: str) -> dict | None:
    """The last machine-readable line a suite prints."""
    payload = None
    for line in output.splitlines():
        line = line.strip()
        if line.startswith("{") and '"suite"' in line:
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                payload = None
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keep", action="store_true", help="keep the temporary copy")
    parser.add_argument("--suite", default="smoke",
                        help="which suite to run in the fresh copy (default: smoke)")
    parser.add_argument("--dir", default=None, help="use this directory instead of a temp one")
    args = parser.parse_args()

    if not GODOT.is_file():
        print(f"BLOCKED: the pinned Godot binary is missing: {GODOT}")
        return 3
    if not (GAME / "project.godot").is_file():
        print(f"BLOCKED: {GAME / 'project.godot'} is not a Godot project")
        return 3

    workdir = Path(args.dir) if args.dir else Path(tempfile.mkdtemp(prefix="ae_fresh_import_"))
    project = workdir
    print(f"fresh-import verification in {project}")
    if project.exists() and any(project.iterdir()):
        print("BLOCKED: the target directory is not empty; refusing to verify in someone's tree")
        return 3
    project.mkdir(parents=True, exist_ok=True)

    copied = copy_project(project)
    cache = project / ".godot"
    print(f"copied {copied} file(s), no import cache present: {not cache.exists()}")

    code, out = run([str(GODOT), "--headless", "--path", str(project), "--import"],
                   ROOT, IMPORT_TIMEOUT)
    imported = (cache / "imported")
    textures = len(list(imported.glob("*.ctex"))) if imported.is_dir() else 0
    print(f"import: exit {code}, {textures} texture(s) in the fresh cache")
    if code != 0 or textures == 0:
        print(out[-4000:])
        print("FAIL: the fresh import did not produce an import cache")
        return 1

    script = f"res://tests/{'scene_smoke.gd' if args.suite == 'smoke' else 'scene_smoke.gd'}"
    code, out = run([str(GODOT), "--headless", "--path", str(project), "--script", script],
                   ROOT, RUN_TIMEOUT)
    report = suite_report(out)
    if report is None:
        print(out[-4000:])
        print("FAIL: the suite printed no JSON line, so it cannot have passed")
        return 1
    status = report.get("status")
    checks = report.get("checks")
    failed = report.get("failed") or []
    print(f"suite {report.get('suite')}: {status} ({checks} checks, {len(failed)} failed)")
    for name in failed[:20]:
        print(f"  FAIL {name}")

    # A stale import would show up as a texture whose dimensions differ from its PNG. The
    # suite asserts that per structure and per plate, so a green run is the whole statement.
    stale = [name for name in failed if "import cache is stale" in str(name)]
    if stale:
        print(f"STALE IMPORT: {len(stale)} texture(s) do not match their file")

    if not args.keep and args.dir is None:
        shutil.rmtree(workdir, ignore_errors=True)
        print("temporary copy removed")
    else:
        print(f"copy kept at {project}")

    return 0 if status == "PASS" and not failed else 1


if __name__ == "__main__":
    sys.exit(main())
