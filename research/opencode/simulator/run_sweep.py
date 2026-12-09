#!/usr/bin/env python3
"""Targeted parameter sweeps for the anti-rush / anti-stalemate question.

This is deliberately a small, named set of experiments rather than a full factorial: the
question is which single lever changes the outcome, and a full grid would spend CPU on
combinations that the design would never ship.

    python run_sweep.py --sweep defense --seeds 4
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from age_sim import load_game_data  # noqa: E402
from age_sim.configs import config_by_name  # noqa: E402
from age_sim.experiments import run_personality_matrix, _write_json  # noqa: E402


POLICIES = ["rusher", "balanced", "economist", "technologist", "counter", "siege"]


def _variant(base, **overrides):
    return replace(base, **overrides)


def defense_sweep(data, seeds: int) -> dict:
    base = config_by_name("defense_v1", data)
    variants = {
        "defense_v1": {},
        "defense_v1_hp60": {"base_health_scale": 0.60},
        "defense_v1_hp75": {"base_health_scale": 0.75},
        "defense_v1_hp90": {"base_health_scale": 0.90},
        "defense_v1_hp60_nostand": {"base_health_scale": 0.60, "base_last_stand": False},
        "defense_v1_hp60_noupkeep": {"base_health_scale": 0.60, "upkeep_enabled": False},
        "defense_v1_hp60_nocatchup": {"base_health_scale": 0.60, "catchup_enabled": False},
        "defense_v1_hp60_noability": {"base_health_scale": 0.60, "abilities_enabled": False},
    }
    out = {}
    for name, overrides in variants.items():
        cfg = _variant(base, **overrides)
        cfg.name = name
        t0 = time.time()
        payload = run_personality_matrix(data, cfg, seeds_per_cell=seeds, policies=POLICIES)
        out[name] = {
            "seconds": round(time.time() - t0, 1),
            "summary": payload["summary"],
            "cells": payload["cells"],
        }
        print(f"{name}: {time.time()-t0:.0f}s", file=sys.stderr, flush=True)
    return {"sweep": "defense", "seeds_per_cell": seeds, "variants": out}


def rush_sweep(data, seeds: int) -> dict:
    """Measure the rush itself, one lever at a time, against the balanced policy."""
    base = config_by_name("baseline", data)
    variants = {
        "baseline": {},
        "base_guard_100": {"base_retaliation_range": 100.0, "base_retaliation_damage": 16.0},
        "base_guard_150": {"base_retaliation_range": 150.0, "base_retaliation_damage": 16.0},
        "base_guard_200": {"base_retaliation_range": 200.0, "base_retaliation_damage": 16.0},
        "base_guard_dmg24": {"base_retaliation_range": 150.0, "base_retaliation_damage": 24.0},
        "start_80": {"starting_supplies": 80.0},
        "start_100": {"starting_supplies": 100.0},
        "hp60": {"base_health_scale": 0.60},
        "hp60_guard150": {
            "base_health_scale": 0.60,
            "base_retaliation_range": 150.0,
            "base_retaliation_damage": 16.0,
        },
    }
    out = {}
    for name, overrides in variants.items():
        cfg = _variant(base, **overrides)
        cfg.name = name
        payload = run_personality_matrix(data, cfg, seeds_per_cell=seeds, policies=POLICIES)
        out[name] = {"summary": payload["summary"], "cells": payload["cells"]}
        print(f"{name}: done", file=sys.stderr, flush=True)
    return {"sweep": "rush", "seeds_per_cell": seeds, "variants": out}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sweep", choices=["defense", "rush"], default="defense")
    parser.add_argument("--seeds", type=int, default=3)
    parser.add_argument("--out", default=str(HERE / "results"))
    args = parser.parse_args()
    data = load_game_data()
    if args.sweep == "defense":
        payload = defense_sweep(data, args.seeds)
    else:
        payload = rush_sweep(data, args.seeds)
    _write_json(Path(args.out) / f"sweep_{args.sweep}.json", payload)
    print(json.dumps({
        k: {p: round(v["mean_win_rate"], 3) for p, v in val["summary"].items()}
        for k, val in payload["variants"].items()
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
