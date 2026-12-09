"""Design profiles that the shipped JSON does not carry yet.

The current game's ``units.json`` has no armour class, damage type, tier or upkeep field.
The simulator must not pretend those fields exist. It overlays this declared candidate
profile only when a scenario asks for it (``armor_enabled`` / ``upkeep_enabled``), and
``baseline`` uses the neutral table so the simulated baseline is the shipped rules.

The mapping is a design proposal, not a measurement of the game. It is recorded here so a
balance run is reproducible and so the integration handoff can say exactly which fields
the implementation needs.
"""

from __future__ import annotations

# unit id -> (attack_type, armor_class, tier)
UNIT_PROFILES: dict[str, tuple[str, str, int]] = {
    "prehistoric_melee": ("cut", "light", 1),
    "prehistoric_hunter": ("pierce", "light", 1),
    "prehistoric_ranged": ("impact", "light", 1),
    "classical_spearman": ("pierce", "medium", 2),
    "medieval_knight": ("cut", "heavy", 3),
    "medieval_armored": ("cut", "shield", 3),
    "medieval_archer": ("pierce", "light", 3),
    "medieval_crossbow": ("pierce", "medium", 3),
    "industrial_rifle": ("ballistic", "medium", 4),
    "industrial_grenadier": ("blast", "medium", 4),
    "futuristic_scout": ("energy", "light", 5),
    "futuristic_heavy": ("impact", "heavy", 5),
}

# structure id -> attack_type. Structures are always armour class "structure".
STRUCTURE_PROFILES: dict[str, str] = {
    "stone_turret": "impact",
    "classical_turret": "pierce",
    "medieval_turret": "pierce",
    "industrial_turret": "ballistic",
    "futuristic_turret": "energy",
}

# Candidate siege / support additions used by the design chapter and by future roster
# experiments. They are not loaded from the shipped data unless a scenario supplies them.
EXTENDED_UNITS: dict[str, dict[str, object]] = {
    "medieval_trebuchet": {
        "name": "Trebuchet",
        "era_index": 2,
        "role": "siege",
        "cost": 150,
        "health": 140,
        "damage": 40,
        "attack_range": 380,
        "attack_interval": 4.0,
        "move_speed": 22,
        "projectile": True,
        "projectile_speed": 300,
        "splash_radius": 50,
        "bounty": 38,
        "armor_class": "light",
        "attack_type": "blast",
        "tier": 3,
        "structure_multiplier": 1.6,
        "prefer_structure": True,
        "population_cost": 3,
        "blurb": "Out-ranges the line and hits the base from behind it; dies to anything that reaches it.",
    },
    "medieval_ram": {
        "name": "Battering Ram",
        "era_index": 2,
        "role": "siege",
        "cost": 120,
        "health": 380,
        "damage": 24,
        "attack_range": 10,
        "attack_interval": 3.0,
        "move_speed": 26,
        "projectile": False,
        "projectile_speed": 0,
        "splash_radius": 0,
        "bounty": 30,
        "armor_class": "shield",
        "attack_type": "impact",
        "tier": 3,
        "structure_multiplier": 1.6,
        "prefer_structure": True,
        "population_cost": 2,
        "blurb": "Breaks a turret or a base; loses to anything that can circle it.",
    },
    "industrial_field_gun": {
        "name": "Field Gun",
        "era_index": 3,
        "role": "siege",
        "cost": 160,
        "health": 220,
        "damage": 38,
        "attack_range": 260,
        "attack_interval": 3.2,
        "move_speed": 26,
        "projectile": True,
        "projectile_speed": 360,
        "splash_radius": 35,
        "bounty": 42,
        "armor_class": "light",
        "attack_type": "blast",
        "tier": 4,
        "structure_multiplier": 1.5,
        "prefer_structure": True,
        "population_cost": 3,
        "blurb": "Out-ranges a turret and punishes a clump; fragile if reached.",
    },
    "classical_shield_bearer": {
        "name": "Shield Bearer",
        "era_index": 1,
        "role": "defensive",
        "cost": 55,
        "health": 210,
        "damage": 12,
        "attack_range": 6,
        "attack_interval": 1.7,
        "move_speed": 34,
        "projectile": False,
        "projectile_speed": 0,
        "splash_radius": 0,
        "bounty": 16,
        "armor_class": "shield",
        "attack_type": "cut",
        "tier": 2,
        "population_cost": 1,
        "blurb": "A slow wall that soaks pierce and protects the line.",
    },
}
