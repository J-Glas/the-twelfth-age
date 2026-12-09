#!/usr/bin/env python3
"""Standalone reference-scenario gate for the independent balance model.

It runs the scenarios in ``acceptance/scenarios.json`` through the simulator and compares
the measured result with the declared band. It is deterministic: the same seeds and the
same simulator give the same numbers.

    python research/opencode/acceptance/reference_checks.py
    python research/opencode/acceptance/reference_checks.py --quick
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
ROOT = BASE.parent.parent
sys.path.insert(0, str(BASE / "simulator"))

import age_sim  # noqa: E402
from age_sim.ai import PassivePolicy, policy_by_name  # noqa: E402
from age_sim.combat import simulate_duel  # noqa: E402


def load_scenarios() -> dict:
    return json.loads((HERE / "scenarios.json").read_text(encoding="utf-8"))


def data_checks(data, spec: dict) -> list[dict]:
    results = []
    units = data.units
    eras = data.eras
    results.append({
        "id": "DATA-01",
        "pass": len(units) == int(spec["units"]),
        "detail": f"{len(units)} units",
    })
    results.append({
        "id": "DATA-02",
        "pass": len(eras) == int(spec["eras"]),
        "detail": f"{len(eras)} eras",
    })
    unique_ids = len(set(units)) == len(units)
    results.append({"id": "DATA-03", "pass": unique_ids, "detail": "unique unit ids"})
    indices = [e.index for e in eras]
    results.append({
        "id": "DATA-04",
        "pass": indices == list(range(len(eras))),
        "detail": str(indices),
    })
    cap = float(data.balance["economy"]["supply_cap"])
    dearest = max(e.advance_cost for e in eras)
    results.append({
        "id": "DATA-05",
        "pass": cap > dearest * 1.15,
        "detail": f"cap {cap} vs dearest {dearest}",
    })
    reachable = set()
    for era in eras:
        reachable.update(u.id for u in units.values() if u.era_index <= era.index)
    results.append({
        "id": "DATA-06",
        "pass": set(units) <= reachable,
        "detail": f"{len(units)} units reachable",
    })
    turrets_ok = all(era.turret in data.structures for era in eras)
    results.append({"id": "DATA-07", "pass": turrets_ok, "detail": "every era has a turret"})
    return results


def run_duel_scenario(data, scenario: dict, trials: int) -> dict:
    config = age_sim.config_by_name(scenario["config"], data)
    a = data.units[scenario["a"]]
    b = data.units[scenario["b"]]
    wins_a = wins_b = draws = 0
    durations = []
    for i in range(trials):
        result = simulate_duel(
            a, b, config, seed=1000 + i, start_gap=float(scenario["start_gap"])
        )
        durations.append(result.duration)
        if result.winner == "a":
            wins_a += 1
        elif result.winner == "b":
            wins_b += 1
        else:
            draws += 1
    mean_duration = sum(durations) / len(durations)
    expect = scenario["expect"]
    checks = []
    if "min_win_rate_a" in expect:
        rate = wins_a / trials
        checks.append({
            "name": "min_win_rate_a",
            "pass": rate >= float(expect["min_win_rate_a"]),
            "value": round(rate, 4),
            "expected": expect["min_win_rate_a"],
        })
    if "max_abs_win_difference" in expect:
        diff = abs(wins_a - wins_b)
        checks.append({
            "name": "max_abs_win_difference",
            "pass": diff <= int(expect["max_abs_win_difference"]),
            "value": diff,
            "expected": expect["max_abs_win_difference"],
        })
    if "duration_min" in expect:
        checks.append({
            "name": "duration_min",
            "pass": mean_duration >= float(expect["duration_min"]),
            "value": round(mean_duration, 2),
            "expected": expect["duration_min"],
        })
    if "duration_max" in expect:
        checks.append({
            "name": "duration_max",
            "pass": mean_duration <= float(expect["duration_max"]),
            "value": round(mean_duration, 2),
            "expected": expect["duration_max"],
        })
    return {
        "id": scenario["id"],
        "kind": "duel",
        "trials": trials,
        "wins_a": wins_a,
        "wins_b": wins_b,
        "draws": draws,
        "mean_duration": round(mean_duration, 2),
        "checks": checks,
        "pass": all(c["pass"] for c in checks),
    }


def run_match_scenario(data, scenario: dict, seeds: int) -> dict:
    config = age_sim.config_by_name(scenario["config"], data)
    player_name = scenario["policy_player"]
    enemy_name = scenario["policy_enemy"]
    wins = 0
    losses = 0
    draws = 0
    durations = []
    base_ends = 0
    for seed in range(seeds):
        player = PassivePolicy() if player_name == "passive" else policy_by_name(player_name)
        enemy = PassivePolicy() if enemy_name == "passive" else policy_by_name(enemy_name)
        match = age_sim.Match(data, config, seed=seed, policies={0: player, 1: enemy})
        match.run()
        record = match.result_record(player_name, enemy_name)
        durations.append(record.duration)
        if record.winner == "player":
            wins += 1
        elif record.winner == "enemy":
            losses += 1
        else:
            draws += 1
        if record.ended_by == "base":
            base_ends += 1
    expect = scenario["expect"]
    checks = []
    if "min_player_win_rate" in expect:
        rate = wins / seeds
        checks.append({
            "name": "min_player_win_rate",
            "pass": rate >= float(expect["min_player_win_rate"]),
            "value": round(rate, 4),
            "expected": expect["min_player_win_rate"],
        })
    if "duration_min" in expect:
        mean_duration = sum(durations) / len(durations)
        checks.append({
            "name": "duration_min",
            "pass": mean_duration >= float(expect["duration_min"]),
            "value": round(mean_duration, 2),
            "expected": expect["duration_min"],
        })
    if "duration_max" in expect:
        mean_duration = sum(durations) / len(durations)
        checks.append({
            "name": "duration_max",
            "pass": mean_duration <= float(expect["duration_max"]),
            "value": round(mean_duration, 2),
            "expected": expect["duration_max"],
        })
    if "ended_by" in expect:
        rate = base_ends / seeds
        checks.append({
            "name": "ended_by",
            "pass": rate >= 0.8,
            "value": f"{base_ends}/{seeds}",
            "expected": expect["ended_by"],
        })
    return {
        "id": scenario["id"],
        "kind": "match",
        "seeds": seeds,
        "wins": wins,
        "losses": losses,
        "draws": draws,
        "mean_duration": round(sum(durations) / len(durations), 2),
        "base_ends": base_ends,
        "checks": checks,
        "pass": all(c["pass"] for c in checks),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--out", default=str(HERE.parent / "evidence" / "reference_checks.json"))
    args = parser.parse_args()
    data = age_sim.load_game_data(ROOT)
    scenarios = load_scenarios()
    duel_trials = 5 if args.quick else None
    match_seeds = 2 if args.quick else None
    results = data_checks(data, scenarios["data_invariants"])
    for scenario in scenarios["duels"]:
        trials = duel_trials or int(scenario["trials"])
        results.append(run_duel_scenario(data, scenario, trials))
    for scenario in scenarios["matches"]:
        seeds = match_seeds or int(scenario["seeds"])
        results.append(run_match_scenario(data, scenario, seeds))
    failed = [r["id"] for r in results if not r["pass"]]
    payload = {
        "kind": "reference_checks",
        "quick": args.quick,
        "checks": len(results),
        "failed": failed,
        "results": results,
        "status": "PASS" if not failed else "FAIL",
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    for row in results:
        mark = "ok  " if row["pass"] else "FAIL"
        print(f"{mark} {row['id']}: {row.get('checks') or row.get('detail')}")
    print(json.dumps({"status": payload["status"], "checks": payload["checks"],
                      "failed": failed}, indent=2))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
