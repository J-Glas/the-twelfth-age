"""Experiment orchestration and JSON/CSV export."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import platform
import sys
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from .ai import ALL_POLICIES, PERSONALITIES, MonoPolicy, PassivePolicy, policy_by_name
from .combat import duel_win_rate
from .configs import ALL_SCENARIOS, config_by_name, config_fingerprint
from .data import data_fingerprint, load_game_data
from .match import Match
from .model import GameData, SimulationConfig, quantile, wilson_interval


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8")


def _write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fields})


def _meta(data: GameData, config: SimulationConfig) -> dict[str, Any]:
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "data": data_fingerprint(data),
        "config": config_fingerprint(config),
    }


# --------------------------------------------------------------------- duels


def run_duel_matrix(data: GameData, config: SimulationConfig, trials: int = 200) -> dict[str, Any]:
    ids = sorted(data.units)
    cells: list[dict[str, Any]] = []
    for a_id in ids:
        for b_id in ids:
            if a_id == b_id:
                continue
            result = duel_win_rate(
                data.units[a_id], data.units[b_id], config, trials=trials,
                seed_base=hash((a_id, b_id)) % 100000,
            )
            cells.append(result)
    # Cost efficiency: expected win rate against the whole roster, and a power index.
    summary: dict[str, Any] = {}
    for unit_id in ids:
        wins = [c["win_rate_decided"] for c in cells if c["unit_a"] == unit_id]
        summary[unit_id] = {
            "mean_win_rate": sum(wins) / len(wins) if wins else 0.0,
            "min_win_rate": min(wins) if wins else 0.0,
            "max_win_rate": max(wins) if wins else 0.0,
            "cost": data.units[unit_id].cost,
            "dps": round(data.units[unit_id].dps, 2),
            "health": data.units[unit_id].health,
            "armor_class": data.units[unit_id].armor_class,
            "attack_type": data.units[unit_id].attack_type,
            "power_per_supply": round(
                (data.units[unit_id].dps * data.units[unit_id].health) ** 0.5
                / data.units[unit_id].cost,
                4,
            ),
        }
    return {
        "kind": "duel_matrix",
        "meta": _meta(data, config),
        "trials_per_pair": trials,
        "cells": cells,
        "summary": summary,
    }


# ------------------------------------------------------------------- matches


def run_match_set(
    data: GameData,
    config: SimulationConfig,
    policy_player: str,
    policy_enemy: str,
    seeds: Iterable[int],
) -> dict[str, Any]:
    results = []
    for seed in seeds:
        player = PassivePolicy() if policy_player == "passive" else policy_by_name(policy_player)
        enemy = PassivePolicy() if policy_enemy == "passive" else policy_by_name(policy_enemy)
        match = Match(data, config, seed=seed, policies={0: player, 1: enemy})
        match.run()
        results.append(match.result_record(policy_player, policy_enemy))
    return {
        "kind": "match_set",
        "meta": _meta(data, config),
        "policy_player": policy_player,
        "policy_enemy": policy_enemy,
        "results": [asdict(r) for r in results],
    }


def summarise_match_set(payload: dict[str, Any]) -> dict[str, Any]:
    results = payload["results"]
    n = len(results)
    wins = sum(1 for r in results if r["winner"] == "player")
    losses = sum(1 for r in results if r["winner"] == "enemy")
    draws = n - wins - losses
    decided = max(1, wins + losses)
    low, high = wilson_interval(wins, decided)
    durations = [r["duration"] for r in results]
    eras = [r["player"]["era_end"] for r in results]
    enemy_eras = [r["enemy"]["era_end"] for r in results]
    first_era = [r["player"]["first_era_time"] for r in results if r["player"]["first_era_time"]]
    base_times = [
        r["enemy"]["first_base_damage_time"] for r in results
        if r["enemy"]["first_base_damage_time"]
    ]
    return {
        "matches": n,
        "wins": wins,
        "losses": losses,
        "draws": draws,
        "win_rate": wins / n if n else 0.0,
        "win_rate_decided": wins / decided,
        "ci_low": low,
        "ci_high": high,
        "duration_mean": sum(durations) / n if n else 0.0,
        "duration_p10": quantile(durations, 0.10),
        "duration_p50": quantile(durations, 0.50),
        "duration_p90": quantile(durations, 0.90),
        "ended_by_base": sum(1 for r in results if r["ended_by"] == "base") / n if n else 0.0,
        "era_mean": sum(eras) / n if n else 0.0,
        "enemy_era_mean": sum(enemy_eras) / n if n else 0.0,
        "first_era_mean": sum(first_era) / len(first_era) if first_era else None,
        "enemy_first_base_damage_mean": (
            sum(base_times) / len(base_times) if base_times else None
        ),
        "player_units_trained_mean": sum(r["player"]["units_trained"] for r in results) / n,
        "enemy_units_trained_mean": sum(r["enemy"]["units_trained"] for r in results) / n,
        "player_max_army_mean": sum(r["player"]["max_army"] for r in results) / n,
        "enemy_max_army_mean": sum(r["enemy"]["max_army"] for r in results) / n,
        "player_upkeep_mean": sum(r["player"]["upkeep_paid"] for r in results) / n,
        "player_turrets_mean": sum(r["player"]["turrets_bought"] for r in results) / n,
        "player_repairs_mean": sum(r["player"]["repairs"] for r in results) / n,
        "player_abilities_mean": sum(r["player"]["abilities_used"] for r in results) / n,
        "player_supplies_spent_mean": sum(r["player"]["supplies_spent"] for r in results) / n,
        "player_supplies_earned_mean": sum(r["player"]["supplies_earned"] for r in results) / n,
    }


def run_personality_matrix(
    data: GameData,
    config: SimulationConfig,
    seeds_per_cell: int = 40,
    policies: list[str] | None = None,
) -> dict[str, Any]:
    policies = policies or list(PERSONALITIES)
    cells = []
    for a in policies:
        for b in policies:
            # Mirror the sides to remove first-move / left-side bias.
            payload_ab = run_match_set(
                data, config, a, b, seeds=range(seeds_per_cell)
            )
            payload_ba = run_match_set(
                data, config, b, a, seeds=range(seeds_per_cell)
            )
            ab = summarise_match_set(payload_ab)
            ba = summarise_match_set(payload_ba)
            # A's win rate is its win rate as player in AB plus its win rate as enemy in BA.
            wins = ab["wins"] + ba["losses"]
            b_wins = ab["losses"] + ba["wins"]
            n = ab["matches"] + ba["matches"]
            decided = max(1, wins + b_wins)
            low, high = wilson_interval(wins, decided)
            cells.append({
                "policy_a": a,
                "policy_b": b,
                "matches": n,
                "a_wins": wins,
                "b_wins": b_wins,
                "draws": ab["draws"] + ba["draws"],
                "a_win_rate": wins / n if n else 0.0,
                "ci_low": low,
                "ci_high": high,
                "duration_p50": (ab["duration_p50"] + ba["duration_p50"]) / 2,
                "a_era_mean": (ab["era_mean"] + ba["enemy_era_mean"]) / 2,
                "b_era_mean": (ab["enemy_era_mean"] + ba["era_mean"]) / 2,
                "ended_by_base": (ab["ended_by_base"] + ba["ended_by_base"]) / 2,
                "a_units_mean": (ab["player_units_trained_mean"] + ba["enemy_units_trained_mean"]) / 2,
                "a_max_army_mean": (ab["player_max_army_mean"] + ba["enemy_max_army_mean"]) / 2,
            })
    table: dict[str, Any] = {}
    for p in policies:
        rows = [c for c in cells if c["policy_a"] == p]
        table[p] = {
            "mean_win_rate": sum(r["a_win_rate"] for r in rows) / len(rows),
            "min_win_rate": min(r["a_win_rate"] for r in rows),
            "max_win_rate": max(r["a_win_rate"] for r in rows),
            "duration_mean": sum(r["duration_p50"] for r in rows) / len(rows),
            "description": (
                PERSONALITIES[p].description if p in PERSONALITIES else "shipped policy model"
            ),
        }
    return {
        "kind": "personality_matrix",
        "meta": _meta(data, config),
        "seeds_per_cell": seeds_per_cell,
        "cells": cells,
        "summary": table,
    }


# ------------------------------------------------------------------ snowball


def run_lead_experiment(
    data: GameData,
    config: SimulationConfig,
    seeds: int = 60,
    era_lead: int = 1,
    supply_lead: float = 250.0,
) -> dict[str, Any]:
    """Give one side a head start and measure whether the lead converts into a win.

    The head start is applied to both sides in turn, so a measured conversion rate is not
    a side effect of the left-hand base. A fair game may convert a large lead often; the
    design target is a band, not zero.
    """
    runs = []
    for leader in (0, 1):
        wins = 0
        durations = []
        for seed in range(seeds):
            cfg = SimulationConfig(**{**asdict(config)})
            cfg.name = config.name + f"_lead{leader}"
            # Apply the lead by constructing a match and mutating its starting state. This
            # is a measurement fixture, not a game rule; it is never exposed as an AI bonus.
            match = Match(data, cfg, seed=seed, policies={
                0: policy_by_name("balanced"), 1: policy_by_name("balanced"),
            })
            if leader == 0:
                match.economy[0].supplies += supply_lead
                match.economy[0].era_index = min(
                    data.era_count() - 1, match.economy[0].era_index + era_lead
                )
                base = match.bases[0]
                era = data.era(match.economy[0].era_index)
                base.max_health = era.base_health * cfg.base_health_scale
                base.health = base.max_health
            else:
                match.economy[1].supplies += supply_lead
                match.economy[1].era_index = min(
                    data.era_count() - 1, match.economy[1].era_index + era_lead
                )
                base = match.bases[1]
                era = data.era(match.economy[1].era_index)
                base.max_health = era.base_health * cfg.base_health_scale
                base.health = base.max_health
            match.run()
            record = match.result_record("balanced", "balanced")
            durations.append(record.duration)
            if (leader == 0 and record.winner == "player") or (
                leader == 1 and record.winner == "enemy"
            ):
                wins += 1
        low, high = wilson_interval(wins, seeds)
        runs.append({
            "leader_side": leader,
            "leader_wins": wins,
            "leader_win_rate": wins / seeds,
            "ci_low": low,
            "ci_high": high,
            "duration_p50": quantile(durations, 0.5),
        })
    return {
        "kind": "lead_experiment",
        "meta": _meta(data, config),
        "era_lead": era_lead,
        "supply_lead": supply_lead,
        "seeds": seeds,
        "runs": runs,
    }


# ------------------------------------------------------------------- mono


def run_mono_experiment(
    data: GameData,
    config: SimulationConfig,
    seeds: int = 40,
    unit_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Force one side to spam one unit against a balanced opponent, in that unit's era."""
    unit_ids = unit_ids or sorted(data.units)
    rows = []
    for unit_id in unit_ids:
        unit = data.units[unit_id]
        cfg = SimulationConfig(**{**asdict(config)})
        cfg.name = config.name + f"_mono_{unit_id}"
        cfg.starting_era = max(config.starting_era or 0, unit.era_index)
        wins = 0
        durations = []
        for seed in range(seeds):
            mono = MonoPolicy(unit_id)
            match = Match(data, cfg, seed=seed, policies={
                0: mono, 1: policy_by_name("balanced"),
            })
            match.run()
            record = match.result_record(f"mono:{unit_id}", "balanced")
            if record.winner == "player":
                wins += 1
            durations.append(record.duration)
        low, high = wilson_interval(wins, seeds)
        rows.append({
            "unit_id": unit_id,
            "era": unit.era_index,
            "cost": unit.cost,
            "matches": seeds,
            "wins": wins,
            "win_rate": wins / seeds,
            "ci_low": low,
            "ci_high": high,
            "duration_p50": quantile(durations, 0.5),
        })
    return {
        "kind": "mono_experiment",
        "meta": _meta(data, config),
        "rows": rows,
    }


# ------------------------------------------------------------------- export


def write_duel_outputs(payload: dict[str, Any], out_dir: Path) -> None:
    _write_json(out_dir / f"duel_matrix_{payload['meta']['config']['name']}.json", payload)
    rows = []
    for c in payload["cells"]:
        rows.append({
            "unit_a": c["unit_a"],
            "unit_b": c["unit_b"],
            "trials": c["trials"],
            "wins_a": c["wins_a"],
            "wins_b": c["wins_b"],
            "draws": c["draws"],
            "win_rate_a": round(c["win_rate_a"], 4),
            "ci_low": round(c["ci_low"], 4),
            "ci_high": round(c["ci_high"], 4),
            "mean_duration": round(c["mean_duration"], 3),
            "mean_hp_advantage_a": round(c["mean_hp_advantage_a"], 4),
        })
    _write_csv(
        out_dir / f"duel_matrix_{payload['meta']['config']['name']}.csv",
        rows,
        list(rows[0]) if rows else ["unit_a"],
    )
    summary_rows = []
    for unit_id, s in payload["summary"].items():
        summary_rows.append({"unit_id": unit_id, **{
            k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()
        }})
    _write_csv(
        out_dir / f"unit_summary_{payload['meta']['config']['name']}.csv",
        summary_rows,
        list(summary_rows[0]) if summary_rows else ["unit_id"],
    )


def write_match_outputs(payload: dict[str, Any], summary: dict[str, Any], out_dir: Path) -> None:
    tag = f"{payload['meta']['config']['name']}_{payload['policy_player']}_vs_{payload['policy_enemy']}"
    _write_json(out_dir / f"matches_{tag}.json", {**payload, "summary": summary})
    rows = []
    for r in payload["results"]:
        rows.append({
            "seed": r["seed"],
            "winner": r["winner"],
            "ended_by": r["ended_by"],
            "duration": r["duration"],
            "p_era": r["player"]["era_end"],
            "e_era": r["enemy"]["era_end"],
            "p_kills": r["player"]["kills"],
            "e_kills": r["enemy"]["kills"],
            "p_lost": r["player"]["units_lost"],
            "e_lost": r["enemy"]["units_lost"],
            "p_damage": r["player"]["damage_dealt"],
            "e_damage": r["enemy"]["damage_dealt"],
            "p_supplies": r["player"]["supplies_end"],
            "e_supplies": r["enemy"]["supplies_end"],
            "p_max_army": r["player"]["max_army"],
            "e_max_army": r["enemy"]["max_army"],
            "p_upkeep": r["player"]["upkeep_paid"],
            "e_upkeep": r["enemy"]["upkeep_paid"],
            "p_turrets": r["player"]["turrets_bought"],
            "e_turrets": r["enemy"]["turrets_bought"],
            "p_repairs": r["player"]["repairs"],
            "e_repairs": r["enemy"]["repairs"],
            "p_abilities": r["player"]["abilities_used"],
            "e_abilities": r["enemy"]["abilities_used"],
        })
    _write_csv(out_dir / f"matches_{tag}.csv", rows, list(rows[0]) if rows else ["seed"])


def write_personality_outputs(payload: dict[str, Any], out_dir: Path) -> None:
    tag = payload["meta"]["config"]["name"]
    _write_json(out_dir / f"personality_matrix_{tag}.json", payload)
    rows = [{**c, "ci_low": round(c["ci_low"], 4), "ci_high": round(c["ci_high"], 4)}
            for c in payload["cells"]]
    _write_csv(out_dir / f"personality_matrix_{tag}.csv", rows, list(rows[0]) if rows else ["policy_a"])


def write_mono_outputs(payload: dict[str, Any], out_dir: Path) -> None:
    tag = payload["meta"]["config"]["name"]
    _write_json(out_dir / f"mono_{tag}.json", payload)
    _write_csv(out_dir / f"mono_{tag}.csv", payload["rows"], list(payload["rows"][0]) if payload["rows"] else ["unit_id"])
