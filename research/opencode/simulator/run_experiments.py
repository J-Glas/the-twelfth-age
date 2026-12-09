#!/usr/bin/env python3
"""Run the independent balance experiments and write JSON/CSV under ``results/``.

Examples:
    python run_experiments.py --quick
    python run_experiments.py --full
    python run_experiments.py --config depth_v1 --duels 400 --personalities 80
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from age_sim.configs import ALL_SCENARIOS, config_by_name  # noqa: E402
from age_sim.data import load_game_data, with_candidate_balance, with_extended_units  # noqa: E402
from age_sim.experiments import (  # noqa: E402
    run_duel_matrix,
    run_lead_experiment,
    run_mono_experiment,
    run_personality_matrix,
    summarise_match_set,
    run_match_set,
    write_duel_outputs,
    write_match_outputs,
    write_mono_outputs,
    write_personality_outputs,
    _write_json,
)
from age_sim.ai import PERSONALITIES  # noqa: E402


def _progress(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="small, fast smoke run")
    parser.add_argument("--full", action="store_true", help="statistically meaningful run")
    parser.add_argument("--config", default=None, help="single scenario name")
    parser.add_argument("--out", default=str(HERE / "results"))
    parser.add_argument("--duels", type=int, default=None)
    parser.add_argument("--personalities", type=int, default=None,
                        help="seeds per personality cell (each cell is mirrored)")
    parser.add_argument("--mono", type=int, default=None)
    parser.add_argument("--lead", type=int, default=None)
    parser.add_argument("--no-duels", action="store_true")
    parser.add_argument("--no-personalities", action="store_true")
    parser.add_argument("--no-mono", action="store_true")
    parser.add_argument("--no-lead", action="store_true")
    parser.add_argument("--extended", action="store_true",
                        help="add the candidate siege/support rows to the roster")
    parser.add_argument("--candidate-balance", action="store_true",
                        help="apply the club/spearman data changes from the balance report")
    args = parser.parse_args()

    quick = args.quick or not args.full
    out_dir = Path(args.out)
    data = load_game_data()
    if args.extended:
        data = with_extended_units(data)
    if args.candidate_balance:
        data = with_candidate_balance(data)

    if args.config:
        configs = [args.config]
    elif quick:
        configs = ["baseline", "defense_v2"]
    else:
        configs = ["baseline", "defense_v2", "defense_v3", "depth_v1"]

    duel_trials = args.duels if args.duels is not None else (40 if quick else 200)
    personality_seeds = args.personalities if args.personalities is not None else (8 if quick else 40)
    mono_seeds = args.mono if args.mono is not None else (8 if quick else 40)
    lead_seeds = args.lead if args.lead is not None else (20 if quick else 60)

    summary: dict[str, object] = {
        "mode": "quick" if quick else "full",
        "duel_trials": duel_trials,
        "personality_seeds_per_cell": personality_seeds,
        "mono_seeds": mono_seeds,
        "lead_seeds": lead_seeds,
        "configs": {},
    }
    started = time.time()
    for name in configs:
        config = config_by_name(name, data)
        _progress(f"[{name}] config ready: dt={config.dt} time_limit={config.time_limit_seconds}")
        entry: dict[str, object] = {}

        if not args.no_duels and (quick or name in ("baseline", "depth_v1", "defense_v2", "defense_v3")):
            t0 = time.time()
            payload = run_duel_matrix(data, config, trials=duel_trials)
            write_duel_outputs(payload, out_dir)
            entry["duel_matrix"] = {
                "file": f"duel_matrix_{name}.json",
                "cells": len(payload["cells"]),
                "seconds": round(time.time() - t0, 2),
            }
            _progress(f"[{name}] duels: {len(payload['cells'])} pairs in {time.time()-t0:.1f}s")

        if not args.no_personalities and name in (
            "baseline", "depth_v1", "defense_v2", "defense_v3", "defense_v4",
            "defense_v5", "defense_v6", "defense_v7",
        ):
            t0 = time.time()
            payload = run_personality_matrix(
                data, config, seeds_per_cell=personality_seeds
            )
            write_personality_outputs(payload, out_dir)
            entry["personality_matrix"] = {
                "file": f"personality_matrix_{name}.json",
                "cells": len(payload["cells"]),
                "seconds": round(time.time() - t0, 2),
                "summary": payload["summary"],
            }
            _progress(f"[{name}] personalities: {len(payload['cells'])} cells in {time.time()-t0:.1f}s")

        if not args.no_mono and name in (
            "baseline", "depth_v1", "defense_v2", "defense_v3", "defense_v4",
            "defense_v5", "defense_v6", "defense_v7",
        ):
            t0 = time.time()
            payload = run_mono_experiment(data, config, seeds=mono_seeds)
            write_mono_outputs(payload, out_dir)
            entry["mono"] = {
                "file": f"mono_{name}.json",
                "seconds": round(time.time() - t0, 2),
                "rows": payload["rows"],
            }
            _progress(f"[{name}] mono: {len(payload['rows'])} units in {time.time()-t0:.1f}s")

        if not args.no_lead and name in (
            "baseline", "depth_v1", "defense_v2", "defense_v3", "defense_v4",
            "defense_v5", "defense_v6", "defense_v7",
        ):
            t0 = time.time()
            payload = run_lead_experiment(data, config, seeds=lead_seeds)
            _write_json(out_dir / f"lead_{name}.json", payload)
            entry["lead"] = {"file": f"lead_{name}.json",
                             "seconds": round(time.time() - t0, 2),
                             "runs": payload["runs"]}
            _progress(f"[{name}] lead: {time.time()-t0:.1f}s")

        summary["configs"][name] = entry  # type: ignore[index]

    summary["elapsed_seconds"] = round(time.time() - started, 1)
    _write_json(out_dir / f"summary_{'quick' if quick else 'full'}.json", summary)
    _progress(f"done in {summary['elapsed_seconds']}s -> {out_dir}")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
