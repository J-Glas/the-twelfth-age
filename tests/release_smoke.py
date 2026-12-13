#!/usr/bin/env python3
"""Release smoke test with screenshot capture for the 18:00 run (issue #10).

Launches the headless default match through the pinned Godot binary, asserts that the
process did not crash and that its log carries no error entries, and - in an explicit
`-Interactive` pass on a Windows desktop - captures the three release-evidence frames
(start, mid-match era 1, end) as timestamped PNGs into a per-run evidence folder.

The two halves follow the repo's evidence rules (docs/stages/03_qa_and_export/CONTEXT.md):
a headless run has no rasteriser, so in the default background mode the screenshots are
reported PENDING, never taken and never PASS. Only `-Interactive` opens game windows.

Run (from the repository root):
    python tests/release_smoke.py                 # headless smoke, screenshots pending
    python tests/release_smoke.py -Interactive     # windowed pass, captures the three frames
    python tests/release_smoke.py --godot PATH    # another installation of the pinned engine

Evidence: reports/_release_smoke/<UTC timestamp>/{start,midmatch_era1,end}.png plus a
report.json with the JSON line below. The folder is git-ignored (reports/_*).

Exit code 0: no crash and no error-log entries (a SKIP note is printed and recorded when
    no Godot binary is on this host; the engine run is the documented Windows step,
    never a CI blocker - same convention as tests/default_match_pacing_check.py).
Exit code 1: a crash, an error-log entry, a failed harness check or an invalid screenshot.
Exit code 2: the report itself could not be produced.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import zlib
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PINNED = ROOT / "tools" / "godot" / "Godot_v4.7.2-stable_win64_console.exe"
HARNESS = ROOT / "game" / "tests" / "match_duration.gd"
CAPTURE = ROOT / "game" / "tests" / "capture.gd"
EVIDENCE_ROOT = ROOT / "reports" / "_release_smoke"

# Godot prints script failures as "SCRIPT ERROR:", parse failures as "Parse Error:" and
# engine errors as lines starting with "ERROR:" (run_suites.ps1 filters exactly the
# WARNING/ERROR prefix lines). WARNING lines are not error-log entries.
ERROR_MARKERS = ("SCRIPT ERROR", "Parse Error")

# The three key moments of the 18:00 release run. Options go to res://tests/capture.gd;
# --release pins seed 4, fixed timestep and reduced motion, as in release_screenshots.py.
MOMENTS = {
    "start": ["--era=0", "--sim=0.25", "--camera=0.5"],
    "midmatch_era1": ["--era=1", "--camera=0.5"],
    "end": ["--era=2", "--end=victory", "--camera=1"],
}

sys.path.insert(0, str(Path(__file__).resolve().parent))
from release_screenshots import check_png  # noqa: E402

failures: list[str] = []
notes: list[str] = []
screenshots: list[str] = []
checks = 0


def check(condition: bool, label: str, detail: str = "") -> None:
    global checks
    checks += 1
    if condition:
        print(f"ok    {label}")
    else:
        failures.append(label if not detail else f"{label} ({detail})")
        print(f"FAIL  {label}  {detail}")


def find_engine(override: str | None) -> str | None:
    if override:
        return override if Path(override).is_file() else None
    if PINNED.is_file():
        return str(PINNED)
    for name in ("godot", "godot4"):
        found = shutil.which(name)
        if found:
            return found
    return None


def run_godot(engine: str, *args: str, timeout: int) -> subprocess.CompletedProcess:
    return subprocess.run(
        [engine, "--path", "game", *args], cwd=ROOT, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def error_log_entries(output: str) -> list[str]:
    return [
        line.strip() for line in output.splitlines()
        if line.startswith("ERROR:") or any(marker in line for marker in ERROR_MARKERS)
    ]


def scan_run(label: str, run: subprocess.CompletedProcess) -> None:
    """A crash (non-zero exit, no JSON report) or an error-log entry fails the smoke run."""
    combined = (run.stdout or "") + (run.stderr or "")
    check(run.returncode == 0, f"{label} exits 0 (no crash)", f"exit code {run.returncode}")
    entries = error_log_entries(combined)
    check(not entries, f"{label} log carries no error entries",
          "; ".join(entries[:5]))


def smoke_headless_match(engine: str) -> dict:
    """Import, then play the default match headless and require its PASS report line."""
    scan_run("import", run_godot(engine, "--headless", "--import", timeout=300))
    run = run_godot(engine, "--headless", "--script", "res://tests/match_duration.gd",
                    timeout=600)
    scan_run("default match", run)
    line = next((s for s in reversed((run.stdout or "").splitlines())
                 if s.lstrip().startswith("{")), "")
    report = json.loads(line) if line else {}
    if not isinstance(report, dict):
        report = {}
    check(report.get("suite") == "match_duration" and report.get("status") == "PASS",
          "the default match harness reports PASS",
          line[:200] if line else "no JSON report line in the output")
    return report


def capture_moments(engine: str, evidence: Path) -> None:
    """Windowed -Interactive pass: one rendered frame per key moment, validated as PNG."""
    for name, options in MOMENTS.items():
        relative = evidence.relative_to(ROOT) / f"{name}.png"
        target = evidence / f"{name}.png"
        target.unlink(missing_ok=True)
        run = run_godot(
            engine, "--fixed-fps", "60", "--resolution", "1280x720",
            "--script", "res://tests/capture.gd", "--", "--release",
            f"--out={relative.as_posix()}", *options, timeout=180,
        )
        scan_run(f"capture {name}", run)
        try:
            check_png(target)
        except (OSError, ValueError, zlib.error) as error:
            check(False, f"capture {name} is a valid 1280x720 PNG", str(error))
        else:
            check(True, f"capture {name} is a valid 1280x720 PNG")
        screenshots.append(relative.as_posix())
        print(f"captured {relative}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-Interactive", action="store_true", dest="interactive",
                        help="windowed pass: capture the three evidence frames (Windows desktop)")
    parser.add_argument("--godot", default=None,
                        help="Godot executable; default is the pinned tools/godot console exe "
                             "or godot/godot4 on PATH")
    parser.add_argument("--evidence", type=Path, default=None,
                        help="evidence folder; default is reports/_release_smoke/<UTC timestamp>/")
    args = parser.parse_args()

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    evidence = args.evidence or (EVIDENCE_ROOT / stamp)
    evidence.mkdir(parents=True, exist_ok=True)

    check(HARNESS.is_file(), "the default-match harness game/tests/match_duration.gd exists")
    check(CAPTURE.is_file(), "the capture harness game/tests/capture.gd exists")

    engine = find_engine(args.godot)
    if engine is None:
        notes.append(
            "no Godot binary on this host (pinned tools/godot console exe or godot/godot4 "
            "on PATH); the engine run is skipped, not failed - run on Windows via "
            "`powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite all` "
            "or with --godot PATH, same convention as tests/default_match_pacing_check.py")
        print("skip  engine run  no Godot binary found")
    else:
        smoke_headless_match(engine)

    if args.interactive and engine is not None:
        capture_moments(engine, evidence)
    else:
        notes.append(
            "screenshots pending: a headless/background run cannot rasterise "
            "(docs/stages/03_qa_and_export/CONTEXT.md), so they are reported PENDING, "
            "never taken; capture them with -Interactive on a Windows desktop - GPU and "
            "screenshot rendering differ there and that pass is manual QA evidence")
        print("skip  screenshots  pending (-Interactive pass on a Windows desktop)")

    status = "FAIL" if failures else ("SKIP" if engine is None else "PASS")
    report = {
        "suite": "release_smoke",
        "issue": 10,
        "mode": "interactive" if args.interactive else "headless",
        "engine": engine,
        "checks": checks,
        "failures": len(failures),
        "failed": failures,
        "evidence": evidence.relative_to(ROOT).as_posix(),
        "screenshots": screenshots,
        "notes": notes,
        "status": status,
    }
    (evidence / "report.json").write_text(
        json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(report))
    return 0 if not failures else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError,
            subprocess.SubprocessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
