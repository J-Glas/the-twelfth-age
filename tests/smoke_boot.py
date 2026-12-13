#!/usr/bin/env python3
"""Headless boot-and-play smoke test for release evidence (issue #10).

Launches Age Evolution headless through the shipped entry point (`main_menu.tscn`) with
the `--smoke` CLI flag, starts a default match on the configured default difficulty tier,
simulates a bounded window (default 30 s), advances through available player commands
(camera pan, unit train, queue cancel, turret buy/sell, pause/resume, era special, base
upgrade, era-advance check/advance, and restart), asserts zero crashes or error-log
entries, and writes a clear log artifact plus JSON summary under
`reports/_smoke_boot/<UTC timestamp>/` (git-ignored via `reports/_*`).

CI / Linux behaviour:
  - When a Godot binary is available (`--godot PATH`, `GODOT` env var, pinned Windows
    console binary under `tools/godot/`, or `godot`/`godot4` on `PATH`), runs the live
    headless `--import` + `--smoke` pass (`--mode auto` or `--mode live`).
  - When no Godot binary is installed on a Linux CI host (`--mode auto` or `--mode static`),
    runs all static boot, `--smoke` CLI-wiring, command-surface, and default-match data
    checks, records `engine_boot_status = "NOT VERIFIED"` honestly (per
    `docs/stages/03_qa_and_export/CONTEXT.md`), writes the full log artifact documenting
    the Windows/Godot manual steps (`docs/windows-verification.md`), and exits 0.
  - With `--mode live`, a missing Godot binary fails (exit 1).
  - With `--replay FILE` (or `--mode replay --replay FILE`), validates a previously
    captured `--smoke` engine log through the exact same parser and assertions.

Run (from the repository root):
    python3 tests/smoke_boot.py
    python3 tests/smoke_boot.py --seconds 30 --seed 20261209
    python3 tests/smoke_boot.py --mode live --godot /path/to/godot
    python3 tests/smoke_boot.py --replay path/to/captured_smoke.log

Exit codes:
    0: all applicable smoke checks passed and log artifacts were written.
    1: at least one check failed (crash, error log entry, missing command, failed verdict).
    2: usage or I/O error prevented producing the smoke run.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME_DIR = ROOT / "game"
DATA_DIR = GAME_DIR / "data"
SCRIPTS_DIR = GAME_DIR / "scripts"
SCENES_DIR = GAME_DIR / "scenes"
PINNED_GODOT = ROOT / "tools" / "godot" / "Godot_v4.7.2-stable_win64_console.exe"
ARTIFACTS_ROOT = ROOT / "reports" / "_smoke_boot"

DEFAULT_SECONDS = 30.0
DEFAULT_SEED = 20261209
DEFAULT_TIMEOUT = 180

ERROR_PREFIXES = ("ERROR:", "FATAL:")
ERROR_MARKERS = ("SCRIPT ERROR", "Parse Error")

CORE_COMMANDS = (
    "pan_camera",
    "train_unit",
    "cancel_queued",
    "buy_turret",
    "toggle_pause",
    "restart",
)
MID_COMMANDS = ("sell_turret", "use_special")
LATE_COMMANDS = ("upgrade_base",)

BATTLE_COMMAND_METHODS = (
    "setup",
    "step",
    "pan_camera",
    "train_unit",
    "cancel_queued",
    "buy_turret",
    "sell_turret",
    "upgrade_base",
    "use_special",
    "can_advance_era",
    "advance_era",
    "toggle_pause",
    "restart",
    "snapshot",
)

WINDOWS_MANUAL_STEPS = (
    "Windows-only manual verification (non-blocking for Linux CI, see docs/windows-verification.md):",
    "  - W1 local Windows build & fresh-folder boot: scripts/package_windows_zip.ps1",
    "  - W2 itch.io upload preview: butler push --dry-run <zip> <itch-user>/age-evolution:windows",
    "  - W3 windowed release binary smoke: scripts/verify_export.ps1 -Interactive",
    "  - W6 windowed screenshots: python tests/release_smoke.py -Interactive",
)


class SmokeLog:
    """Collects check outcomes and human-readable log lines for one smoke run."""

    def __init__(self) -> None:
        self.checks = 0
        self.failures: list[str] = []
        self.lines: list[str] = []
        self.notes: list[str] = []

    def info(self, message: str) -> None:
        self.lines.append(message)
        print(message)

    def check(self, condition: bool, label: str, detail: str = "") -> None:
        self.checks += 1
        if condition:
            line = f"ok    {label}"
        else:
            entry = label if not detail else f"{label} ({detail})"
            self.failures.append(entry)
            line = f"FAIL  {label}  {detail}" if detail else f"FAIL  {label}"
        self.lines.append(line)
        print(line)

    def skip(self, label: str, detail: str) -> None:
        line = f"skip  {label}  {detail}"
        self.notes.append(f"{label}: {detail}")
        self.lines.append(line)
        print(line)


def find_engine(override: str | None) -> str | None:
    """Locate a Godot executable: explicit flag, GODOT env var, pinned binary, or PATH."""
    if override:
        return override if Path(override).is_file() else None
    env_path = os.environ.get("GODOT")
    if env_path and Path(env_path).is_file():
        return env_path
    if PINNED_GODOT.is_file():
        return str(PINNED_GODOT)
    for name in ("godot", "godot4"):
        found = shutil.which(name)
        if found:
            return found
    return None


def scan_error_lines(output: str) -> list[str]:
    """Return engine error/fatal/script-error lines; warnings and normal output are excluded."""
    return [
        line.strip()
        for line in output.splitlines()
        if line.startswith(ERROR_PREFIXES) or any(marker in line for marker in ERROR_MARKERS)
    ]


def extract_smoke_trace(output: str) -> list[str]:
    """Return structured `SMOKE ...` trace lines emitted by `--smoke`."""
    return [line.strip() for line in output.splitlines() if line.strip().startswith("SMOKE ")]


def parse_verdict(output: str, verdict_file: Path | None = None) -> dict:
    """Parse the final JSON verdict line from stdout or the optional `--smoke-out` file."""
    if verdict_file is not None and verdict_file.is_file():
        raw = verdict_file.read_text(encoding="utf-8", errors="replace").strip()
        if raw:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
    for line in reversed(output.splitlines()):
        stripped = line.lstrip()
        if stripped.startswith("{"):
            try:
                parsed = json.loads(stripped)
            except json.JSONDecodeError:
                continue
            if isinstance(parsed, dict) and parsed.get("suite") == "smoke_boot":
                return parsed
    return {}


def _load_json(path: Path, log: SmokeLog) -> dict:
    if not path.is_file():
        log.check(False, f"{path.relative_to(ROOT).as_posix()} exists")
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        log.check(False, f"{path.relative_to(ROOT).as_posix()} is valid JSON", str(exc))
        return {}
    log.check(isinstance(data, dict), f"{path.relative_to(ROOT).as_posix()} loads as JSON object")
    return data if isinstance(data, dict) else {}


def check_static_boot_surface(log: SmokeLog) -> dict:
    """Verify the boot scene, `--smoke` CLI flag wiring, command methods, and default data."""
    project_file = GAME_DIR / "project.godot"
    log.check(project_file.is_file(), "game/project.godot exists")
    project_text = project_file.read_text(encoding="utf-8") if project_file.is_file() else ""
    log.check(
        'run/main_scene="res://scenes/main_menu.tscn"' in project_text,
        "project.godot sets main_menu.tscn as the boot entry scene",
    )
    version_match = re.search(r'^config/version="([^"]+)"$', project_text, re.MULTILINE)
    version = version_match.group(1) if version_match else ""
    log.check(
        re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version) is not None,
        "project.godot declares a semantic version",
        version,
    )

    for scene_name in ("main_menu.tscn", "battle.tscn", "credits.tscn"):
        log.check((SCENES_DIR / scene_name).is_file(), f"game/scenes/{scene_name} exists")

    menu_gd = SCENES_DIR / "main_menu.gd"
    menu_text = menu_gd.read_text(encoding="utf-8") if menu_gd.is_file() else ""
    log.check(
        "SELFTEST.smoke_requested()" in menu_text and "SELFTEST.run_smoke(get_tree())" in menu_text,
        "main_menu.gd dispatches --smoke to SelfTest.run_smoke",
    )

    selftest_gd = SCRIPTS_DIR / "selftest.gd"
    selftest_text = selftest_gd.read_text(encoding="utf-8") if selftest_gd.is_file() else ""
    for marker, label in (
        ('"--smoke"', "--smoke flag parsed"),
        ('"--smoke-seconds="', "--smoke-seconds option parsed"),
        ('"--smoke-seed="', "--smoke-seed option parsed"),
        ('"--smoke-out="', "--smoke-out option parsed"),
        ("static func run_smoke(", "run_smoke entry point defined"),
        ("difficulty_default()", "default difficulty tier loaded"),
    ):
        log.check(marker in selftest_text, f"selftest.gd wires {label}", marker)

    battle_gd = SCRIPTS_DIR / "battle.gd"
    battle_text = battle_gd.read_text(encoding="utf-8") if battle_gd.is_file() else ""
    for method in BATTLE_COMMAND_METHODS:
        log.check(
            f"\nfunc {method}(" in battle_text,
            f"battle.gd defines command/lifecycle method {method}()",
        )

    balance = _load_json(DATA_DIR / "balance.json", log)
    ages = _load_json(DATA_DIR / "ages.json", log)
    units = _load_json(DATA_DIR / "units.json", log)
    structures = _load_json(DATA_DIR / "structures.json", log)
    specials = _load_json(DATA_DIR / "specials.json", log)

    default_tier = str(balance.get("difficulty", {}).get("default", ""))
    tier_ids = [str(t.get("id", "")) for t in balance.get("difficulty", {}).get("tiers", [])]
    log.check(
        bool(default_tier) and default_tier in tier_ids,
        "balance.json declares a valid default difficulty tier",
        f"default={default_tier!r}",
    )

    eras = ages.get("eras", [])
    unit_rows = units.get("units", [])
    structure_rows = structures.get("structures", [])
    special_rows = specials.get("specials", [])
    log.check(len(eras) == 3, "ages.json declares 3 locked eras", str(len(eras)))
    log.check(len(unit_rows) == 9, "units.json declares 9 units", str(len(unit_rows)))
    log.check(len(structure_rows) == 3, "structures.json declares 3 era turrets", str(len(structure_rows)))
    log.check(len(special_rows) == 3, "specials.json declares 3 era specials", str(len(special_rows)))

    starting_supplies = float(balance.get("economy", {}).get("starting_supplies", 0.0))
    era0_units = [u for u in unit_rows if int(u.get("era_index", -1)) == 0]
    min_unit_cost = min((float(u.get("cost", 0.0)) for u in era0_units), default=float("inf"))
    era0_turret_cost = next(
        (float(s.get("cost", 0.0)) for s in structure_rows if int(s.get("era_index", -1)) == 0),
        float("inf"),
    )
    log.check(
        starting_supplies >= min_unit_cost + era0_turret_cost,
        "starting supplies fund an opening unit and turret for immediate command smoke",
        f"supplies={starting_supplies} min_unit={min_unit_cost} turret={era0_turret_cost}",
    )

    return {
        "version": version,
        "default_difficulty": default_tier,
        "eras": len(eras),
        "units": len(unit_rows),
        "starting_supplies": starting_supplies,
    }


def validate_engine_output(
    output: str,
    seconds_limit: float,
    log: SmokeLog,
    verdict_file: Path | None = None,
    label: str = "smoke run",
) -> tuple[dict, list[str], list[str]]:
    """Assert zero error entries, trace presence, PASS verdict, and exercised commands."""
    errors = scan_error_lines(output)
    log.check(not errors, f"{label} log carries no ERROR/FATAL/SCRIPT ERROR lines", "; ".join(errors[:5]))

    trace = extract_smoke_trace(output)
    log.check(bool(trace), f"{label} emitted structured SMOKE trace lines")

    verdict = parse_verdict(output, verdict_file=verdict_file)
    log.check(
        verdict.get("suite") == "smoke_boot" and verdict.get("status") == "PASS",
        f"{label} reported smoke_boot PASS verdict",
        json.dumps(verdict)[:240] if verdict else "missing smoke_boot JSON verdict",
    )

    sim_seconds = float(verdict.get("simulated_seconds", 0.0) or 0.0)
    steps = int(verdict.get("steps", 0) or 0)
    units_trained = int(verdict.get("units_trained", 0) or 0)
    ended = bool(verdict.get("ended", False))
    commands = verdict.get("commands") if isinstance(verdict.get("commands"), dict) else {}

    log.check(sim_seconds > 0.0, f"{label} simulated time advanced", f"simulated_seconds={sim_seconds}")
    log.check(steps > 0, f"{label} executed simulation ticks", f"steps={steps}")
    log.check(units_trained >= 1, f"{label} trained at least one player unit", f"units_trained={units_trained}")

    for cmd in CORE_COMMANDS:
        log.check(int(commands.get(cmd, 0)) >= 1, f"{label} exercised command {cmd}")
    if not ended and seconds_limit >= 10.0:
        for cmd in MID_COMMANDS:
            log.check(int(commands.get(cmd, 0)) >= 1, f"{label} exercised command {cmd}")
    if not ended and seconds_limit >= 25.0:
        for cmd in LATE_COMMANDS:
            log.check(int(commands.get(cmd, 0)) >= 1, f"{label} exercised command {cmd}")

    era_exercised = int(commands.get("advance_era", 0)) >= 1 or int(commands.get("advance_era_check", 0)) >= 1
    log.check(era_exercised, f"{label} exercised era-advance check or advance")
    return verdict, trace, errors


def _run_godot(engine: str, args: list[str], timeout: int) -> subprocess.CompletedProcess:
    return subprocess.run(
        [engine, "--headless", "--path", "game", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def run_live_smoke(
    engine: str,
    seconds: float,
    seed: int,
    timeout: int,
    verdict_file: Path,
    log: SmokeLog,
) -> tuple[dict, list[str], str, list[str]]:
    """Run headless `--import` then headless `--smoke` through the real Godot binary."""
    import_cmd = [engine, "--headless", "--path", "game", "--import"]
    log.info(f"exec  {' '.join(import_cmd)}")
    import_run = _run_godot(engine, ["--import"], timeout=timeout)
    import_out = (import_run.stdout or "") + (import_run.stderr or "")
    log.check(import_run.returncode == 0, "headless --import exits 0", f"exit code {import_run.returncode}")
    import_errors = scan_error_lines(import_out)
    log.check(not import_errors, "headless --import log carries no error entries", "; ".join(import_errors[:5]))

    smoke_args = [
        "--",
        "--smoke",
        f"--smoke-seconds={seconds}",
        f"--smoke-seed={seed}",
        f"--smoke-out={verdict_file}",
    ]
    smoke_cmd = [engine, "--headless", "--path", "game", *smoke_args]
    log.info(f"exec  {' '.join(smoke_cmd)}")
    smoke_run = _run_godot(engine, smoke_args, timeout=timeout)
    smoke_out = (smoke_run.stdout or "") + (smoke_run.stderr or "")
    log.check(smoke_run.returncode == 0, "headless --smoke exits 0 (no crash)", f"exit code {smoke_run.returncode}")

    verdict, trace, _ = validate_engine_output(
        smoke_out,
        seconds_limit=seconds,
        log=log,
        verdict_file=verdict_file,
        label="live --smoke",
    )
    return verdict, trace, smoke_out, smoke_cmd


def _repo_relative(path: Path) -> str:
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)


def write_artifacts(
    out_dir: Path,
    report: dict,
    log: SmokeLog,
    raw_engine_output: str,
) -> tuple[Path, Path]:
    """Write human-readable `smoke_boot.log` and machine-readable `report.json`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "smoke_boot.log"
    report_path = out_dir / "report.json"

    sections = [
        "=== Age Evolution — Headless Boot & Play Smoke Test (issue #10) ===",
        f"timestamp_utc:      {report['timestamp_utc']}",
        f"platform:           {report['platform']}",
        f"mode:               {report['mode']}",
        f"engine:             {report['engine'] or 'NOT FOUND'}",
        f"engine_boot_status: {report['engine_boot_status']}",
        f"seconds_limit:      {report['seconds_limit']}",
        f"seed:               {report['seed']}",
        f"wall_seconds:       {report['wall_seconds']}",
        "",
        "--- Checks ---",
        *log.lines,
    ]
    if report.get("command"):
        sections.extend(["", "--- Engine Command ---", " ".join(report["command"])])
    if report.get("trace"):
        sections.extend(["", "--- SMOKE Command Trace ---", *report["trace"]])
    if raw_engine_output.strip():
        sections.extend(["", "--- Raw Engine Output ---", raw_engine_output.rstrip()])
    sections.extend([
        "",
        "--- Manual Verification (Windows-only) ---",
        *WINDOWS_MANUAL_STEPS,
        "",
        "--- Verdict ---",
        json.dumps(report, indent=2),
        "",
    ])
    log_path.write_text("\n".join(sections), encoding="utf-8")
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return log_path, report_path


def run_smoke(
    seconds: float = DEFAULT_SECONDS,
    seed: int = DEFAULT_SEED,
    mode: str = "auto",
    godot: str | None = None,
    replay: Path | None = None,
    log_dir: Path | None = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> dict:
    """Execute the smoke test, write log + JSON artifacts, and return the report dict."""
    if mode not in ("auto", "live", "replay", "static"):
        raise ValueError(f"unknown mode {mode!r}")
    if seconds <= 0.0:
        raise ValueError(f"--seconds must be positive, got {seconds}")

    started = time.perf_counter()
    now_utc = datetime.now(timezone.utc)
    stamp = now_utc.strftime("%Y%m%dT%H%M%SZ")
    out_dir = log_dir or (ARTIFACTS_ROOT / stamp)
    out_dir.mkdir(parents=True, exist_ok=True)
    log = SmokeLog()

    static_info = check_static_boot_surface(log)

    resolved_mode = mode
    if resolved_mode == "auto" and replay is not None:
        resolved_mode = "replay"

    engine = None if resolved_mode in ("replay", "static") else find_engine(godot)
    verdict: dict = {}
    trace: list[str] = []
    raw_output = ""
    command: list[str] = []

    if resolved_mode == "replay":
        if replay is None:
            raise ValueError("--mode replay requires --replay FILE")
        raw_output = replay.read_text(encoding="utf-8-sig")
        verdict, trace, _ = validate_engine_output(
            raw_output,
            seconds_limit=seconds,
            log=log,
            label=f"replay {replay.name}",
        )
        engine_boot_status = "REPLAY_PASS" if not log.failures else "FAIL"
    elif resolved_mode == "live":
        if engine is None:
            log.check(
                False,
                "Godot binary available for live --smoke launch",
                "none found via --godot, GODOT env var, tools/godot/, or PATH",
            )
            engine_boot_status = "FAIL"
        else:
            verdict_file = out_dir / "engine_verdict.json"
            verdict, trace, raw_output, command = run_live_smoke(
                engine=engine,
                seconds=seconds,
                seed=seed,
                timeout=timeout,
                verdict_file=verdict_file,
                log=log,
            )
            engine_boot_status = "PASS" if not log.failures else "FAIL"
    elif resolved_mode == "auto" and engine is not None:
        resolved_mode = "live"
        verdict_file = out_dir / "engine_verdict.json"
        verdict, trace, raw_output, command = run_live_smoke(
            engine=engine,
            seconds=seconds,
            seed=seed,
            timeout=timeout,
            verdict_file=verdict_file,
            log=log,
        )
        engine_boot_status = "PASS" if not log.failures else "FAIL"
    else:
        resolved_mode = "static"
        reason = (
            "static mode requested (--mode static)"
            if mode == "static"
            else "no Godot binary on this host (checked --godot, GODOT env var, tools/godot/, PATH); "
                 "run `python3 tests/smoke_boot.py --mode live --godot <path>` where Godot 4.7.2 is installed"
        )
        log.skip("live headless engine boot", reason)
        engine_boot_status = "NOT VERIFIED"

    status = "FAIL" if log.failures else "PASS"
    report = {
        "suite": "smoke_boot",
        "issue": 10,
        "timestamp_utc": now_utc.isoformat(),
        "platform": platform.platform(),
        "mode": resolved_mode,
        "engine": engine,
        "engine_boot_status": engine_boot_status,
        "seconds_limit": seconds,
        "seed": seed,
        "wall_seconds": round(time.perf_counter() - started, 3),
        "checks": log.checks,
        "failures": len(log.failures),
        "failed": log.failures,
        "static": static_info,
        "command": command,
        "trace": trace,
        "verdict": verdict,
        "notes": log.notes,
        "log_artifact": _repo_relative(out_dir / "smoke_boot.log"),
        "report_artifact": _repo_relative(out_dir / "report.json"),
        "status": status,
    }
    log_path, _ = write_artifacts(out_dir, report, log, raw_output)
    print(f"log artifact: {_repo_relative(log_path)}")
    print(json.dumps(report))
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--seconds",
        type=float,
        default=DEFAULT_SECONDS,
        help=f"bounded simulated match duration in seconds (default: {DEFAULT_SECONDS})",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help=f"deterministic match seed (default: {DEFAULT_SEED})",
    )
    parser.add_argument(
        "--mode",
        choices=("auto", "live", "replay", "static"),
        default="auto",
        help="auto (default: live if Godot found else static CI checks), live, replay, or static",
    )
    parser.add_argument(
        "--godot",
        default=None,
        help="path to Godot executable (else GODOT env var, tools/godot/ pinned exe, or PATH)",
    )
    parser.add_argument(
        "--replay",
        type=Path,
        default=None,
        help="captured --smoke engine log to validate (implies --mode replay when --mode is auto)",
    )
    parser.add_argument(
        "--log-dir",
        type=Path,
        default=None,
        help="directory for smoke_boot.log and report.json (default: reports/_smoke_boot/<UTC>/)",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
        help=f"subprocess timeout in seconds for Godot calls (default: {DEFAULT_TIMEOUT})",
    )
    args = parser.parse_args(argv)
    report = run_smoke(
        seconds=args.seconds,
        seed=args.seed,
        mode=args.mode,
        godot=args.godot,
        replay=args.replay,
        log_dir=args.log_dir,
        timeout=args.timeout,
    )
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError,
            subprocess.SubprocessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
