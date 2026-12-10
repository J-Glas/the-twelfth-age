#!/usr/bin/env python3
"""Turn the raw simulator result files into the tables used in BALANCING_REPORT.md.

All numbers are recomputed from the JSON files; nothing is typed by hand. The script also
recomputes the Wilson interval on decided matches, because the experiment writer's first
version used only one side's wins in the denominator.

    python research/opencode/tools/analyze_results.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "simulator" / "results"
OUT = ROOT / "evidence" / "balance_summary.json"


def load(name: str) -> dict:
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def wilson(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    margin = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / denom
    return (max(0.0, center - margin), min(1.0, center + margin))


def personality_tables(name: str) -> dict[str, Any]:
    data = load(f"personality_matrix_{name}.json")
    cells = data["cells"]
    policies = sorted({c["policy_a"] for c in cells})
    # Per-policy totals excluding the mirror cell: a mirror is a design self-check, not a
    # strength measurement.
    totals = {p: {"wins": 0, "losses": 0, "draws": 0, "matches": 0, "durations": [],
                  "base_ends": 0} for p in policies}
    for c in cells:
        if c["policy_a"] == c["policy_b"]:
            continue
        a, b = c["policy_a"], c["policy_b"]
        a_wins = c["a_wins"]
        b_wins = c["matches"] - a_wins - c["draws"]
        totals[a]["wins"] += a_wins
        totals[a]["losses"] += b_wins
        totals[a]["draws"] += c["draws"]
        totals[a]["matches"] += c["matches"]
        totals[a]["durations"].append(c["duration_p50"])
        totals[a]["base_ends"] += c["ended_by_base"] * c["matches"]
        totals[b]["wins"] += b_wins
        totals[b]["losses"] += a_wins
        totals[b]["draws"] += c["draws"]
        totals[b]["matches"] += c["matches"]
        totals[b]["durations"].append(c["duration_p50"])
        totals[b]["base_ends"] += c["ended_by_base"] * c["matches"]
    table = {}
    for p, t in totals.items():
        decided = t["wins"] + t["losses"]
        low, high = wilson(t["wins"], decided)
        table[p] = {
            "matches": t["matches"],
            "wins": t["wins"],
            "losses": t["losses"],
            "draws": t["draws"],
            "win_rate_all": t["wins"] / t["matches"] if t["matches"] else 0.0,
            "win_rate_decided": t["wins"] / decided if decided else 0.0,
            "ci_low": low,
            "ci_high": high,
            "draw_rate": t["draws"] / t["matches"] if t["matches"] else 0.0,
            "base_end_rate": t["base_ends"] / t["matches"] if t["matches"] else 0.0,
            "duration_p50_mean": sum(t["durations"]) / len(t["durations"])
            if t["durations"] else 0.0,
        }
    matrix = {}
    for c in cells:
        if c["policy_a"] == c["policy_b"]:
            continue
        matrix.setdefault(c["policy_a"], {})[c["policy_b"]] = {
            "win_rate_all": c["a_win_rate"],
            "a_wins": c["a_wins"],
            "b_wins": c["matches"] - c["a_wins"] - c["draws"],
            "draws": c["draws"],
            "matches": c["matches"],
            "duration_p50": c["duration_p50"],
            "ended_by_base": c["ended_by_base"],
        }
    return {"name": name, "policies": policies, "table": table, "matrix": matrix,
            "seeds_per_cell": data.get("seeds_per_cell")}


def mono_table(name: str, data: dict) -> list[dict[str, Any]]:
    rows = []
    for row in data["rows"]:
        rows.append({**row, "win_rate": round(row["win_rate"], 4)})
    rows.sort(key=lambda r: (-r["win_rate"], r["unit_id"]))
    return rows


def duel_table(name: str) -> dict[str, Any]:
    data = load(f"duel_matrix_{name}.json")
    summary = data["summary"]
    ranked = sorted(summary.items(), key=lambda kv: -kv[1]["mean_win_rate"])
    cells = data["cells"]
    # Best and worst matchups for the report, with the opponent named.
    matchups = []
    for c in cells:
        if c["trials"] == 0:
            continue
        matchups.append({
            "a": c["unit_a"], "b": c["unit_b"],
            "win_rate": c["win_rate_decided"],
            "ci": [c["ci_low"], c["ci_high"]],
            "duration": c["mean_duration"],
        })
    matchups.sort(key=lambda r: -r["win_rate"])
    return {
        "name": name,
        "trials": data["trials_per_pair"],
        "ranked": [
            {"unit": k, **{kk: vv for kk, vv in v.items()}}
            for k, v in ranked
        ],
        "top_matchups": matchups[:8],
        "bottom_matchups": matchups[-8:],
    }


def main() -> int:
    out: dict[str, Any] = {"personalities": {}, "mono": {}, "duels": {}, "lead": {}}
    for name in (
        "baseline", "depth_v1", "defense_v2", "defense_v3", "defense_v6", "defense_v7"
    ):
        try:
            out["personalities"][name] = personality_tables(name)
        except FileNotFoundError:
            pass
        try:
            out["mono"][name] = mono_table(name, load(f"mono_{name}.json"))
        except FileNotFoundError:
            pass
        try:
            out["duels"][name] = duel_table(name)
        except FileNotFoundError:
            pass
        try:
            out["lead"][name] = load(f"lead_{name}.json")["runs"]
        except FileNotFoundError:
            pass
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    # Markdown tables for the report.
    for name in out["personalities"]:
        print(f"### {name}")
        print("| policy | win% (decided) | 95% CI | draws | base end | median duration |")
        print("|---|---:|---|---:|---:|---:|")
        for p, r in out["personalities"][name]["table"].items():
            print(f"| {p} | {100*r['win_rate_decided']:.1f} | "
                  f"{100*r['ci_low']:.0f}-{100*r['ci_high']:.0f} | "
                  f"{100*r['draw_rate']:.0f}% | {100*r['base_end_rate']:.0f}% | "
                  f"{r['duration_p50_mean']:.0f}s |")
        print()
    for name in out["mono"]:
        print(f"### mono {name}")
        print("| unit | win% | 95% CI | median duration |")
        print("|---|---:|---|---:|")
        for r in out["mono"][name]:
            print(f"| {r['unit_id']} | {100*r['win_rate']:.0f} | "
                  f"{100*r['ci_low']:.0f}-{100*r['ci_high']:.0f} | {r['duration_p50']:.0f}s |")
        print()
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
