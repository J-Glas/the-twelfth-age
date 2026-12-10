"""Named balance scenarios and the candidate ability definitions."""

from __future__ import annotations

from dataclasses import asdict

from .model import COUNTER_TABLE_V1, GameData, SimulationConfig

# Candidate active abilities. They are not in the shipped build; they are modelled so the
# design can be tested before implementation. Costs are in supplies, cooldowns in seconds.
ABILITIES: dict[str, dict[str, object]] = {
    "rally": {
        "name": "Rally",
        "unlock_era": 0,
        "cost": 60.0,
        "cooldown": 60.0,
        "duration": 8.0,
        "damage_mult": 1.25,
        "speed_mult": 1.10,
        "description": "+25 % damage and +10 % move speed for 8 s.",
    },
    "volley": {
        "name": "Volley",
        "unlock_era": 1,
        "cost": 80.0,
        "cooldown": 75.0,
        "damage": 45.0,
        "targets": 3,
        "search_range": 320.0,
        "attack_type": "blast",
        "description": "Hits up to three enemies near the front for 45 blast damage each.",
    },
    "fortify": {
        "name": "Fortify",
        "unlock_era": 2,
        "cost": 70.0,
        "cooldown": 90.0,
        "duration": 10.0,
        "damage_taken_mult": 0.55,
        "description": "Base and turrets take 45 % less damage for 10 s.",
    },
}


def _base_config(name: str, data: GameData) -> SimulationConfig:
    balance = data.balance
    economy = balance.get("economy", {})
    match = balance.get("match", {})
    return SimulationConfig(
        name=name,
        time_limit_seconds=float(match.get("time_limit_seconds", 600)),
        dt=0.10,
        population_cap=int(match.get("population_cap", 12)),
        kill_bounty_multiplier=float(economy.get("kill_bounty_multiplier", 1.0)),
        ai_think_interval=float(balance.get("ai", {}).get("think_interval_seconds", 0.75)),
        ai_hesitation_chance=float(balance.get("ai", {}).get("hesitation_chance", 0.14)),
        ai_min_army_before_era=int(balance.get("ai", {}).get("min_army_before_era_up", 3)),
    )


def config_by_name(name: str, data: GameData) -> SimulationConfig:
    """Return a scenario by name.

    ``baseline`` and ``shipped_efffda7`` model the shipped build (no armour, no upkeep,
    no catch-up, no abilities, no repair). ``shipped_efffda7`` is the stricter of the
    two: it also carries the game's attrition phase, the shipped era-up heal formula and
    the shipped time-limit draw rule, all read from the snapshot's balance.json, so it
    is the model the playtesting lab measures the current production baseline with.
    Every other name is a candidate and is labelled as such in the reports. Ablations
    exist so a measured effect can be attributed, not assumed.
    """
    cfg = _base_config(name, data)

    if name == "baseline":
        return cfg

    # The production baseline as it actually ships at commit efffda7 (fetched read-only
    # as origin/master). Unlike "baseline" this models the game's current rules end to
    # end: base retaliation reads the shipped 100 px / 14 / 1.2 s from balance.json, the
    # era-up heals a fraction of the *missing* health (0.0 in the shipped data), the
    # attrition phase decays both bases from 360 s, and the time-limit draw band has no
    # kill tiebreak. Every number comes from the snapshot's balance.json, so this config
    # is re-pinned by re-running the lab against a newer baseline commit.
    if name == "shipped_efffda7":
        match_section = data.balance.get("match", {})
        attrition = match_section.get("attrition", {})
        base_section = data.balance.get("base", {})
        return SimulationConfig(
            **{
                **asdict(cfg),
                "name": name,
                "era_up_heal_fraction_of_missing": float(
                    base_section.get("era_advance_heal_fraction", 1.0)
                ),
                "time_limit_kill_tiebreak": False,
                "attrition_enabled": float(
                    attrition.get("base_decay_fraction_per_second", 0.0)
                ) > 0.0,
                "attrition_start_seconds": float(
                    attrition.get("starts_after_seconds", 360.0)
                ),
                "attrition_rate_fraction_per_second": float(
                    attrition.get("base_decay_fraction_per_second", 0.005)
                ),
            },
        )

    # The full candidate.
    base_depth = dict(
        armor_enabled=True,
        armor_table={k: dict(v) for k, v in COUNTER_TABLE_V1.items()},
        upkeep_enabled=True,
        upkeep_rate=0.0025,
        catchup_enabled=True,
        abilities_enabled=True,
        repair_enabled=True,
        base_last_stand=True,
    )

    if name == "depth_v1":
        return SimulationConfig(**{**asdict(cfg), **base_depth, "name": name})

    defense = dict(
        base_retaliation_range=150.0,
        base_retaliation_damage=16.0,
        base_retaliation_interval=1.2,
        base_health_scale=1.15,
        starting_supplies=120.0,
    )
    smart_ai = dict(ai_threat_response=True, ai_smart_spending=True)
    if name == "defense_only":
        return SimulationConfig(**{**asdict(cfg), **defense, "name": name})
    if name == "defense_ai":
        return SimulationConfig(
            **{**asdict(cfg), **defense, **smart_ai, "name": name}
        )
    if name == "defense_v1":
        return SimulationConfig(
            **{**asdict(cfg), **base_depth, **defense, **smart_ai, "name": name}
        )
    no_reset = dict(
        era_up_full_heal=False,
        era_up_health_fraction_of_gain=0.5,
        sudden_death_enabled=True,
        sudden_death_start=480.0,
        sudden_death_structure_ramp=2.0,
    )
    if name == "defense_v2":
        return SimulationConfig(
            **{
                **asdict(cfg), **base_depth, **defense, **smart_ai, **no_reset,
                "base_health_scale": 0.70, "name": name,
            }
        )
    if name == "defense_v3":
        return SimulationConfig(
            **{
                **asdict(cfg), **base_depth, **defense, **smart_ai, **no_reset,
                "base_health_scale": 0.50, "name": name,
            }
        )
    overtime = dict(
        overtime_enabled=True,
        overtime_seconds=120.0,
        overtime_base_decay_fraction=0.01,
    )
    if name == "defense_v4":
        return SimulationConfig(
            **{
                **asdict(cfg), **base_depth, **defense, **smart_ai, **no_reset,
                **overtime, "base_health_scale": 0.70, "name": name,
            }
        )
    if name == "defense_v5":
        return SimulationConfig(
            **{
                **asdict(cfg), **base_depth, **defense, **smart_ai, **no_reset,
                **overtime, "base_health_scale": 0.60,
                "base_retaliation_range": 100.0,
                "base_retaliation_damage": 14.0,
                "name": name,
            }
        )
    if name == "defense_v6":
        return SimulationConfig(
            **{
                **asdict(cfg), **base_depth, **defense, **smart_ai, **no_reset,
                **overtime, "base_health_scale": 0.60,
                "base_retaliation_range": 100.0,
                "base_retaliation_damage": 14.0,
                "time_limit_seconds": 540.0,
                "overtime_seconds": 90.0,
                "overtime_base_decay_fraction": 0.015,
                "build_time_enabled": True,
                "build_time_base": 1.0,
                "build_time_per_cost": 0.015,
                "max_queue": 5,
                "name": name,
            }
        )
    if name == "defense_v7":
        return SimulationConfig(
            **{
                **asdict(cfg), **base_depth, **defense, **smart_ai, **no_reset,
                **overtime, "base_health_scale": 0.60,
                "base_retaliation_range": 100.0,
                "base_retaliation_damage": 14.0,
                "time_limit_seconds": 480.0,
                "overtime_seconds": 90.0,
                "overtime_base_decay_fraction": 0.015,
                "build_time_enabled": True,
                "build_time_base": 1.0,
                "build_time_per_cost": 0.015,
                "max_queue": 5,
                "name": name,
            }
        )

    ablations = {
        "depth_no_armor": {"armor_enabled": False},
        "depth_no_upkeep": {"upkeep_enabled": False, "upkeep_rate": 0.0},
        "depth_no_catchup": {"catchup_enabled": False},
        "depth_no_abilities": {"abilities_enabled": False},
        "depth_no_repair": {"repair_enabled": False},
        "depth_no_last_stand": {"base_last_stand": False},
        "depth_low_upkeep": {"upkeep_rate": 0.0015},
        "depth_high_upkeep": {"upkeep_rate": 0.0040},
        "depth_no_upkeep_no_catchup": {
            "upkeep_enabled": False,
            "upkeep_rate": 0.0,
            "catchup_enabled": False,
        },
    }
    if name in ablations:
        merged = {**asdict(cfg), **base_depth, **ablations[name], "name": name}
        return SimulationConfig(**merged)

    raise ValueError(
        f"unknown scenario {name!r}; known: baseline, shipped_efffda7, depth_v1, "
        f"{', '.join(sorted(ablations))}"
    )


ALL_SCENARIOS = [
    "baseline",
    "shipped_efffda7",
    "depth_v1",
    "defense_only",
    "defense_ai",
    "defense_v1",
    "defense_v2",
    "defense_v3",
    "defense_v4",
    "defense_v5",
    "defense_v6",
    "defense_v7",
    "depth_no_armor",
    "depth_no_upkeep",
    "depth_no_catchup",
    "depth_no_abilities",
    "depth_no_repair",
    "depth_no_last_stand",
    "depth_low_upkeep",
    "depth_high_upkeep",
    "depth_no_upkeep_no_catchup",
]


def config_fingerprint(config: SimulationConfig) -> dict[str, object]:
    payload = asdict(config)
    # Drop the table from the short fingerprint but keep a stable digest of it.
    import hashlib
    import json

    table_blob = json.dumps(payload.pop("armor_table"), sort_keys=True).encode("utf-8")
    payload["armor_table_sha256"] = hashlib.sha256(table_blob).hexdigest()
    return payload
