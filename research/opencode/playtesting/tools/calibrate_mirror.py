"""Calibrate the simulator's shipped-baseline model against the game's own run.

The production sim suite (`game/tests/match_sim.gd`) closes every AI-vs-AI mirror
with a JSON block of per-seed rows: decision seconds, kills, result. This tool runs
the same match in the simulator — honest shipped policy on both sides, the
`shipped_efffda7` config, the same seed set — and prints both shapes so a fidelity
gap is a number, not an opinion.

Usage:
    python tools/calibrate_mirror.py [--seeds 5] [--config shipped_efffda7]

The game's reference numbers are the ones recorded in the re-baselining report for
commit efffda7 (5 seeds: decided 5/5, 414.77-425.22 s, no draws). If this tool drifts
far from a fresh game run, the model is stale, not the game.
"""

from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent / "simulator"))

from lab import harness, snapshot  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--config", default="shipped_efffda7")
    args = ap.parse_args()

    snap = snapshot.load()
    data = snapshot.load_game_data(snap)
    cfg = harness.config(args.config, data)
    rows = []
    for seed in range(1, args.seeds + 1):
        tel = harness.run_match(
            data, cfg, harness.honest_legacy(), harness.honest_legacy(), seed,
            sample_every=30.0, strategy_name="legacy", opponent_name="legacy",
        )
        rows.append({
            "seed": seed,
            "result": tel.winner,
            "decision_seconds": round(tel.duration, 2),
            "kills": [tel.player["kills"], tel.enemy["kills"]],
            "era": [tel.player["era"], tel.enemy["era"]],
            "ended_by": tel.ended_by,
        })
    decided = [r for r in rows if r["result"] in ("player", "enemy")]
    print("snapshot %s, config %s" % (snap.short, cfg.name))
    for row in rows:
        print("  seed %d %-8s %8.2f s  kills %s  era %s  by %s"
              % (row["seed"], row["result"], row["decision_seconds"],
                 row["kills"], row["era"], row["ended_by"]))
    if decided:
        print("decided %d/%d, median %.2f s, range %.2f-%.2f s"
              % (len(decided), len(rows),
                 statistics.median(r["decision_seconds"] for r in decided),
                 min(r["decision_seconds"] for r in decided),
                 max(r["decision_seconds"] for r in decided)))
    else:
        print("no decided match in the set")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
