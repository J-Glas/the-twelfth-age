#!/usr/bin/env python3
"""Durable regression gate for issue #25 pacing and the PR #29 XP-only era advance.

Plays one default match headless/simulated (no GUI, no real-time wait) and asserts:

  (a) the match reaches era 1 partway through,
  (b) the match duration lands in the 10-15 minute (600-900 s) target band of
      docs/factory/BETA_DECISIONS.md "Match Pace",
  (c) an era advance is still paid with experience alone - gold is never consulted
      by the gate and never spent by the purchase (PR #29 / issue #25).

Match evidence comes from, in order:
  1. a live headless engine run of game/tests/match_duration.gd when a Godot binary is
     available (pinned tools/godot console exe, GODOT env var, or godot/godot4 on PATH).
     The harness itself is the fast-forward hook: it steps the battle with
     battle.step(1/60) in a loop instead of waiting real time, so a 10-15 minute match
     is measured in seconds of wall clock;
  2. otherwise a deterministic pure-Python simulation of the same default match driven
     by the canonical data (game/data/balance.json, ages.json, units.json). The
     simulation iterates whole seconds of sim time (a time-scale hook: one simulated
     second per loop iteration), so it also runs in about a second of wall clock and
     needs no engine - the engine run remains the documented Windows step
     (`powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite all`),
     never a CI blocker.

In --mode auto (the default) both sources run when possible: the simulation always,
the engine run when a binary is found (reported SKIP with a note otherwise). The
10-15 minute band and the era-1 assertion are hard checks on every source that ran;
the XP-only rule is checked behaviourally in the simulation's advance predicate and
statically against the engine source (game/scripts/battle.gd) and the price table
(game/data/ages.json), without modifying either.

Run (from the repository root):
    python -m pytest tests/test_pacing_regression.py     # pytest entry point
    python tests/test_pacing_regression.py               # standalone, same checks
    python tests/test_pacing_regression.py --mode sim    # force the simulation only
    python tests/test_pacing_regression.py --mode live   # force the engine run

Exit code 0: all hard checks passed (a SKIP note is printed and recorded, not failed).
Exit code 1: at least one hard check failed. Exit code 2: the run could not be produced.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "game" / "data"
SCRIPTS = ROOT / "game" / "scripts"
HARNESS = ROOT / "game" / "tests" / "match_duration.gd"
PINNED = ROOT / "tools" / "godot" / "Godot_v4.7.2-stable_win64_console.exe"

# The brief's pace target (docs/factory/BETA_DECISIONS.md, "Match Pace: 10-15 minutes
# on default difficulty"), in seconds of sim time.
PACE_BAND_SECONDS = (600.0, 900.0)

# A cleanly ended match is decided by a base falling, never by the clock.
CLEAN_RESULTS = ("victory", "defeat")


class Runner:
    """One run: checks, failures and notes, in the tests/ house style."""

    def __init__(self) -> None:
        self.checks = 0
        self.failures: list[str] = []
        self.notes: list[str] = []

    def check(self, condition: bool, label: str, detail: str = "") -> None:
        self.checks += 1
        if condition:
            print(f"ok    {label}")
        else:
            self.failures.append(label if not detail else f"{label} ({detail})")
            print(f"FAIL  {label}  {detail}")


def load(name: str) -> dict:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def gd_body(script: str, name: str) -> str:
    """The body of `func name(` in a game script, for source-level rule checks."""
    source = (SCRIPTS / f"{script}.gd").read_text(encoding="utf-8")
    parts = source.split(f"\nfunc {name}(", 1)
    if len(parts) != 2:
        raise ValueError(f"game/scripts/{script}.gd declares no func {name}()")
    return parts[1].split("\nfunc ", 1)[0]


def find_engine(override: str | None) -> str | None:
    if override:
        return override if Path(override).is_file() else None
    env = os.environ.get("GODOT")
    if env and Path(env).is_file():
        return env
    if PINNED.is_file():
        return str(PINNED)
    for name in ("godot", "godot4"):
        found = shutil.which(name)
        if found:
            return found
    return None


def run_godot(engine: str, *args: str, timeout: int) -> subprocess.CompletedProcess:
    return subprocess.run(
        [engine, "--headless", "--path", "game", *args], cwd=ROOT, capture_output=True,
        text=True, encoding="utf-8", errors="replace", timeout=timeout,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def sim_can_advance(xp: float, age: int, eras: list) -> bool:
    """The era-advance gate of the simulation, mirroring battle.gd can_advance_era().

    Experience is the whole price (PR #29): the predicate takes no supplies argument,
    because a gold balance must never be able to refuse or allow the climb.
    """
    if age + 1 >= len(eras):
        return False
    return xp >= float(eras[age + 1].get("advance_experience", 0.0))


def simulate_default_match(balance: dict, ages: dict, units: dict) -> dict:
    """One whole default-tier match, fast-forwarded one sim second per loop iteration.

    The model is the scripted-wave approximation of tests/test_pacing.py driven by the
    canonical data: both sides cycle their era's roster, matched waves trade in lane,
    surplus waves reach the base and fight its retaliation, attrition and double gold
    run on the sim clock, and an era advance fires when the XP gate alone allows it.
    Returns the match's own durations: time to the first era-1 reach and total time.
    """
    economy, match = balance["economy"], balance["match"]
    difficulty = balance["difficulty"]
    tier = next(t for t in difficulty["tiers"] if t["id"] == difficulty["default"])
    eras = ages["eras"]
    unit_rows = {u["id"]: u for u in units["units"]}
    field = balance["battlefield"]
    distance = field["enemy_spawn_x"] - field["player_spawn_x"]
    decay, double_gold = match["attrition"], match.get("double_gold", {})
    gold = [float(economy["starting_supplies"])] * 2
    xp = [0.0, 0.0]
    age = [int(match["starting_era"])] * 2
    hp = [float(eras[age[0]]["base_health"])] * 2
    ready = [0.0, 0.0]
    waves: list[list] = [[], []]
    era_one_seconds: float | None = None
    gold_at_era_one = 0.0
    xp_at_era_one = 0.0

    def defeat(side: int, unit: dict) -> None:
        xp[side] += unit["health"] * economy["damage_experience_per_point"]
        xp[side] += unit["bounty"] * economy["kill_experience_fraction"]
        gold[side] += unit["bounty"] * economy["kill_bounty_multiplier"]

    for second in range(1, int(match["time_limit_seconds"]) + 1):
        for side, scale in enumerate((1.0, float(tier["income_scale"]))):
            if sim_can_advance(xp[side], age[side], eras):
                age[side] += 1
                if side == 0 and age[side] == 1:
                    era_one_seconds = float(second)
                    gold_at_era_one = gold[side]
                    xp_at_era_one = xp[side]
            era = eras[age[side]]
            if second >= decay["starts_after_seconds"]:
                hp[side] -= era["base_health"] * decay["base_decay_fraction_per_second"]
            income = era["supply_per_second"] * scale
            if second >= double_gold.get("starts_after_seconds", math.inf):
                income *= double_gold.get("multiplier", 1.0)
            gold[side] += income
            wave = [unit_rows[key] for key in era["units"]]
            cost = sum(u["cost"] for u in wave)
            if gold[side] >= cost and second >= ready[side]:
                gold[side] -= cost
                ready[side] = second + cost * economy["build_seconds_per_cost"]
                travel = distance / min(u["move_speed"] for u in wave)
                waves[side].append((ready[side], travel, wave))
        if all(q and q[0][0] + q[0][1] / 2 <= second for q in waves):
            for side, queue in enumerate(waves):
                for unit in queue.pop(0)[2]:
                    defeat(1 - side, unit)
        for side, queue in enumerate(waves):
            if queue and queue[0][0] + queue[0][1] <= second:
                for unit in queue.pop(0)[2]:
                    hits = math.ceil(unit["health"] / match["base_retaliation_damage"])
                    lifetime = (hits - 1) * match["base_retaliation_interval"]
                    damage = math.ceil(lifetime / unit["attack_interval"]) * unit["damage"]
                    hp[1 - side] -= damage
                    xp[side] += damage * economy["damage_experience_per_point"]
                    defeat(1 - side, unit)
        if min(hp) <= 0:
            return {
                "ended": True, "result": "victory" if hp[1] <= 0 else "defeat",
                "era_one_seconds": era_one_seconds, "total_seconds": float(second),
                "player_era": age[0], "enemy_era": age[1],
                "gold_at_era_one": gold_at_era_one, "xp_at_era_one": xp_at_era_one,
            }
    return {
        "ended": False, "result": "time_limit", "era_one_seconds": era_one_seconds,
        "total_seconds": float(match["time_limit_seconds"]), "player_era": age[0],
        "enemy_era": age[1], "gold_at_era_one": gold_at_era_one,
        "xp_at_era_one": xp_at_era_one,
    }


def check_match_pacing(runner: Runner, label: str, match: dict, band: tuple) -> None:
    """(a) era 1 reached inside the match, (b) total duration inside the pace band."""
    low, high = band
    total = float(match["total_seconds"])
    era_one = match["era_one_seconds"]
    runner.check(bool(match["ended"]), f"{label} the default match completes", str(match["result"]))
    runner.check(match["result"] in CLEAN_RESULTS,
                 f"{label} the match is decided by a base falling, not the clock",
                 str(match["result"]))
    runner.check(era_one is not None and 0.0 <= era_one <= total,
                 f"{label} the match reaches era 1 partway through",
                 f"era_one_seconds={era_one} total_seconds={total:.2f}")
    runner.check(low <= total <= high,
                 f"{label} the match duration {total:.2f}s lands in the pace band "
                 f"[{low:.0f}, {high:.0f}]s ({low / 60:.0f}-{high / 60:.0f} min)",
                 f"{total:.2f}s ({total / 60:.2f} min)")


def check_config_band(runner: Runner, balance: dict, band: tuple) -> None:
    """The pace band is coherent against the match clock declared in config."""
    low, high = band
    match = balance["match"]
    limit = float(match["time_limit_seconds"])
    attrition_start = float(match["attrition"]["starts_after_seconds"])
    double_gold_start = float(match["double_gold"]["starts_after_seconds"])
    runner.check(0.0 < low < high <= limit,
                 "the pace band is coherent with the time limit: band inside the clock",
                 f"band [{low:.0f}, {high:.0f}]s, limit {limit:.0f}s")
    runner.check(low <= attrition_start <= high,
                 "attrition onset sits inside the pace band (endgame decay closes a "
                 "stalemate inside the target, not before it)",
                 f"attrition starts at {attrition_start:.0f}s")
    runner.check(double_gold_start >= high,
                 "double gold starts past the top of the pace band",
                 f"double gold starts at {double_gold_start:.0f}s")


def check_xp_only_era_rule(runner: Runner, ages: dict) -> None:
    """(c) PR #29 / issue #25: the era ladder is climbed with experience alone.

    Behavioural half: the simulation's gate takes no gold argument, so the scenarios
    below prove the threshold alone decides. Static half: the price lives only in
    game/data/ages.json `advance_experience`, and neither the engine's gate nor its
    purchase consults the gold bank. No game code is modified by this check.
    """
    eras = ages["eras"]
    runner.check(len(eras) == 3, "ages.json declares the three locked eras",
                 str([e.get("id") for e in eras]))
    runner.check(bool(eras) and float(eras[0].get("advance_experience", -1)) == 0.0,
                 "era 0 (mythic_dawn) is the starting era and costs no experience to leave")
    runner.check(len(eras) > 1 and float(eras[1].get("advance_experience", 0)) > 0,
                 "era 1 (arcane_empire) is gated by a positive experience threshold",
                 str(eras[1].get("advance_experience") if len(eras) > 1 else None))
    runner.check(all("advance_experience" in e and "advance_cost" not in e and "cost" not in e
                     for e in eras),
                 "every era prices its advance in advance_experience only (no gold cost key)")
    runner.check(sim_can_advance(float(eras[1]["advance_experience"]), 0, eras),
                 "the gate allows the climb at the threshold with no gold involved")
    runner.check(not sim_can_advance(float(eras[1]["advance_experience"]) - 0.01, 0, eras),
                 "the gate refuses just below the threshold (gold cannot substitute)")
    runner.check(not sim_can_advance(1e12, len(eras) - 1, eras),
                 "the gate refuses past the final era")
    gate = gd_body("battle", "can_advance_era")
    runner.check("experience(side) < era_advance_experience(side)" in gate,
                 "engine can_advance_era gates on experience alone")
    runner.check("supplies" not in gate, "engine can_advance_era never consults the gold bank")
    purchase = gd_body("battle", "advance_era")
    runner.check("supplies" not in purchase, "engine advance_era spends no gold")


def check_simulated_match(runner: Runner, balance: dict, ages: dict, units: dict,
                          band: tuple) -> dict:
    """The fast-forwarded default match (always runs, engine or not)."""
    match = simulate_default_match(balance, ages, units)
    print(f"simulated default match: era 1 at "
          f"{'-' if match['era_one_seconds'] is None else format(match['era_one_seconds'], '.2f')}s, "
          f"total {match['total_seconds']:.2f}s, result {match['result']}, "
          f"eras {match['player_era']}/{match['enemy_era']}")
    check_match_pacing(runner, "simulated", match, band)
    runner.check(match["era_one_seconds"] is not None
                 and match["xp_at_era_one"] >= float(ages["eras"][1]["advance_experience"]),
                 "simulated era 1 was reached by crossing the XP threshold",
                 f"xp_at_era_one={match['xp_at_era_one']:.2f}")
    return match


def check_live_match(runner: Runner, engine: str, band: tuple) -> list:
    """The engine's own headless default matches via game/tests/match_duration.gd."""
    runner.check(HARNESS.is_file(), "the default-match harness game/tests/match_duration.gd exists")
    output = ""
    for label, args in (("import", ("--import",)),
                        ("default match", ("--script", "res://tests/match_duration.gd"))):
        run = run_godot(engine, *args, timeout=600)
        combined = (run.stdout or "") + (run.stderr or "")
        runner.check(run.returncode == 0, f"live {label} exits 0 (no crash)",
                     f"exit code {run.returncode}")
        runner.check("SCRIPT ERROR" not in combined and "Parse Error" not in combined,
                     f"live {label} log carries no script errors")
        if label == "default match":
            output = combined
    line = next((s for s in reversed(output.splitlines()) if s.lstrip().startswith("{")), "")
    report = json.loads(line) if line else {}
    if not isinstance(report, dict):
        report = {}
    runner.check(report.get("suite") == "match_duration" and report.get("status") == "PASS",
                 "the live harness reports PASS",
                 line[:200] if line else "no JSON report line in the output")
    rows = [r for r in report.get("durations", {}).get("rows", []) if isinstance(r, dict)]
    runner.check(bool(rows), "the live run played at least one default match")
    for row in rows:
        d = row.get("durations", {})
        check_match_pacing(runner, f"live seed {row.get('seed')}", {
            "ended": bool(d.get("ended", False)), "result": row.get("result"),
            "era_one_seconds": d.get("era_one_seconds"),
            "total_seconds": d.get("total_seconds", -1.0),
        }, band)
    return rows


def run_suite(mode: str = "auto", godot: str | None = None) -> dict:
    """One full regression run; returns the JSON report dict (status PASS/FAIL)."""
    if mode not in ("auto", "live", "sim"):
        raise ValueError(f"unknown mode {mode!r} (expected auto, live or sim)")
    runner = Runner()
    balance, ages, units = load("balance"), load("ages"), load("units")
    band = PACE_BAND_SECONDS

    check_config_band(runner, balance, band)
    check_xp_only_era_rule(runner, ages)
    sim_match = check_simulated_match(runner, balance, ages, units, band)

    engine = None if mode == "sim" else find_engine(godot)
    if mode == "live" and engine is None:
        raise ValueError("mode 'live' requested but no Godot binary found (pinned "
                         "tools/godot console exe, GODOT env var or godot/godot4 on PATH)")
    live_rows: list = []
    if engine is not None:
        live_rows = check_live_match(runner, engine, band)
    else:
        note = ("live engine run skipped: no Godot binary on this host; the engine run is the "
                "documented Windows step (`powershell -ExecutionPolicy Bypass -File "
                "tests/run_suites.ps1 -Suite all`), never a CI blocker - the fast-forwarded "
                "simulation above carried the hard checks")
        runner.notes.append(note)
        print(f"skip  live engine run  {note}")

    status = "FAIL" if runner.failures else "PASS"
    report = {
        "suite": "pacing_regression",
        "issues": [25, "PR #29"],
        "mode": "live+sim" if engine is not None else "sim",
        "engine": engine,
        "pace_band_seconds": list(band),
        "simulated_match": {k: sim_match[k] for k in
                            ("ended", "result", "era_one_seconds", "total_seconds",
                             "player_era", "enemy_era", "gold_at_era_one", "xp_at_era_one")},
        "live_matches": len(live_rows),
        "checks": runner.checks,
        "failures": len(runner.failures),
        "failed": runner.failures,
        "notes": runner.notes,
        "status": status,
    }
    print(json.dumps(report))
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("auto", "live", "sim"), default="auto",
                        help="sim always runs; auto adds the live engine run when a Godot "
                             "binary is found (default); live forces it and fails without "
                             "one; sim forces the simulation only")
    parser.add_argument("--godot", default=None,
                        help="Godot executable; default is the pinned tools/godot console "
                             "exe, the GODOT env var, or godot/godot4 on PATH")
    args = parser.parse_args(argv)
    report = run_suite(args.mode, args.godot)
    return 0 if report["status"] == "PASS" else 1


# --- pytest entry point: `python -m pytest tests/test_pacing_regression.py` ---------------------

def test_default_match_reaches_era1_in_pace_band() -> None:
    """(a)+(b): the simulated/live default match reaches era 1 and lands in 10-15 min."""
    report = run_suite("auto")
    assert report["status"] == "PASS", report["failed"]
    assert report["simulated_match"]["era_one_seconds"] is not None
    low, high = report["pace_band_seconds"]
    assert low <= report["simulated_match"]["total_seconds"] <= high


def test_era_advance_is_xp_only() -> None:
    """(c) PR #29: the era advance is gated and paid by experience alone."""
    runner = Runner()
    check_xp_only_era_rule(runner, load("ages"))
    assert not runner.failures, runner.failures


def test_pacing_guard_detects_regressions() -> None:
    """The gate is not vacuous: tampered pacing data must FAIL the band/era checks."""
    balance, ages, units = load("balance"), load("ages"), load("units")
    runner = Runner()
    broken = json.loads(json.dumps(balance))
    broken["match"]["attrition"]["starts_after_seconds"] = 60  # endgame decay too early
    match = simulate_default_match(broken, ages, units)
    check_match_pacing(runner, "tampered", match, PACE_BAND_SECONDS)
    assert runner.failures, "an out-of-band match must fail the pacing checks"
    runner2 = Runner()
    no_era = json.loads(json.dumps(ages))
    no_era["eras"][1]["advance_experience"] = 10 ** 9  # era 1 unreachable
    match2 = simulate_default_match(balance, no_era, units)
    check_match_pacing(runner2, "no-era", match2, PACE_BAND_SECONDS)
    assert runner2.failures, "a match that never reaches era 1 must fail the era check"


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError,
            subprocess.SubprocessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
