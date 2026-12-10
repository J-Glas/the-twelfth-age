#!/usr/bin/env python3
"""Build ``ROSTER_SPECIFICATIONS.json`` from the shipped data plus the design tables.

The output has two blocks:

* ``prototype`` — the five eras and twelve units that exist today, copied from
  ``game/data`` and the committed unit specs. Frozen.
* ``canonical`` — the ten-era design ladder. Existing units keep their prototype stats
  and are marked ``rebalance_required``; new units carry candidate stats inside a stated
  power band. This is a design artefact, not a claim that the game already has it.

Run:
    python research/opencode/tools/build_roster.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "game" / "data"
OUT = ROOT / "research" / "opencode" / "ROSTER_SPECIFICATIONS.json"

PROTOTYPE_ROLES = {
    "prehistoric_melee": ("vanguard", "melee"),
    "prehistoric_hunter": ("skirmisher", "ranged"),
    "prehistoric_ranged": ("skirmisher", "ranged"),
    "classical_spearman": ("line", "melee"),
    "medieval_knight": ("vanguard", "melee"),
    "medieval_armored": ("line", "melee"),
    "medieval_archer": ("skirmisher", "ranged"),
    "medieval_crossbow": ("skirmisher", "ranged"),
    "industrial_rifle": ("skirmisher", "ranged"),
    "industrial_grenadier": ("siege", "ranged"),
    "futuristic_scout": ("skirmisher", "ranged"),
    "futuristic_heavy": ("vanguard", "melee"),
}

CANONICAL_PROFILES = {
    "prehistoric_melee": ("cut", "light"),
    "prehistoric_hunter": ("pierce", "light"),
    "prehistoric_ranged": ("impact", "light"),
    "classical_spearman": ("pierce", "medium"),
    "medieval_knight": ("cut", "heavy"),
    "medieval_armored": ("cut", "shield"),
    "medieval_archer": ("pierce", "light"),
    "medieval_crossbow": ("pierce", "medium"),
    "industrial_rifle": ("ballistic", "medium"),
    "industrial_grenadier": ("blast", "medium"),
    "futuristic_scout": ("energy", "light"),
    "futuristic_heavy": ("impact", "heavy"),
}

COUNTERPLAY = {
    "prehistoric_melee": "Dies to reach, armour and blast; must close distance to do anything.",
    "prehistoric_hunter": "Long range but paper health; dies to any fast unit that closes.",
    "prehistoric_ranged": "Cheap chip damage; cannot stop a line on its own.",
    "classical_spearman": "Reach punishes a club rush; loses to impact and blast.",
    "medieval_knight": "Fast heavy hitter; cut damage is poor against shields.",
    "medieval_armored": "Soaks cut and pierce; slow enough for siege and blast.",
    "medieval_archer": "Long range, low health; dies to cavalry and splash.",
    "medieval_crossbow": "High burst, long reload; poor against shields.",
    "industrial_rifle": "Volume of fire; melts to blast and armour if it cannot keep range.",
    "industrial_grenadier": "The only shipped splash unit; slow shell, big answer to clumps.",
    "futuristic_scout": "Fastest unit; punishes slow compositions, dies to a wall.",
    "futuristic_heavy": "Walks through a line; cannot catch anything that runs.",
}

# Canonical era design. Prototype eras keep their shipped economy values; inserted eras
# carry a candidate band, not a promise.
ERAS: list[dict[str, Any]] = [
    {
        "canonical_index": 1, "prototype_index": 0, "id": "stone", "name": "Stone Age",
        "identity": "Cheap swarm, no armour, short reach. The age of body count.",
        "strategic_question": "Can you win before the opponent's first real unit?",
        "unlock": {"advance_cost": 0, "advance_experience": 0},
        "economy": {"supply_per_second": 5.0, "base_health": 1500, "population_cap": 12},
        "strengths": ["cheapest bodies", "fast first contact", "forgiving economy"],
        "weaknesses": ["no armour", "no siege", "short range", "dies to splash"],
        "art_direction": {
            "palette": ["ochre", "sienna", "umber", "bone", "muted green"],
            "materials": ["hide", "fur", "bone", "stone", "wood"],
            "silhouette_rule": "oversized club head breaks the head line; bare chest and fur ankle wraps",
            "beard_rank": 3,
            "beard": "very long, thick, shaggy, ears to chest",
            "notes": "The most primitive silhouette; the club is the readable weapon.",
        },
    },
    {
        "canonical_index": 2, "prototype_index": 1, "id": "classical", "name": "Classical Age",
        "identity": "Formation and reach. The shield line makes raw body count insufficient.",
        "strategic_question": "Do you answer the shield with impact, or go around it with range?",
        "unlock": {"advance_cost": 220, "advance_experience": 70},
        "economy": {"supply_per_second": 6.2, "base_health": 2100, "population_cap": 13},
        "strengths": ["shield line", "long melee reach", "first disciplined formation"],
        "weaknesses": ["slow", "vulnerable to blast", "few ranged options"],
        "art_direction": {
            "palette": ["bronze", "linen", "leather", "dark red"],
            "materials": ["bronze", "linen", "leather", "wood"],
            "silhouette_rule": "one unbroken crest; round shield at chest height, clear of the knees",
            "beard_rank": 2,
            "beard": "short cropped beard along the jawline, clearly shorter than prehistoric",
            "notes": "Bronze reads as a new material; the crest must not split into horns.",
        },
    },
    {
        "canonical_index": 3, "prototype_index": 2, "id": "medieval", "name": "Medieval Age",
        "identity": "Armour versus reach. The first siege unit makes a static defence breakable.",
        "strategic_question": "Do you pay for armour, or for the weapon that defeats it?",
        "unlock": {"advance_cost": 420, "advance_experience": 170},
        "economy": {"supply_per_second": 7.4, "base_health": 2800, "population_cap": 14},
        "strengths": ["widest roster", "heavy armour", "first siege"],
        "weaknesses": ["expensive", "slow heavy units", "siege is fragile"],
        "art_direction": {
            "palette": ["mail grey", "plate steel", "heraldic blue", "leather brown"],
            "materials": ["mail", "plate", "wood", "canvas"],
            "silhouette_rule": "kite shield on the far arm; open or raised helm so the beard is visible",
            "beard_rank": 1,
            "beard": "short, neatly trimmed, square-cut, groomed and close to the face",
            "notes": "A closed visor cannot show a beard; the face stays open.",
        },
    },
    {
        "canonical_index": 4, "prototype_index": None, "id": "gunpowder", "name": "Gunpowder Age",
        "identity": "Pike and shot. Ranged volume arrives; artillery outranges the line.",
        "strategic_question": "Do you hold the line with pikes or race to artillery?",
        "unlock": {"advance_cost": 580, "advance_experience": 280},
        "economy": {"supply_per_second": 8.2, "base_health": 3200, "population_cap": 15},
        "strengths": ["ranged volume", "first long-range artillery", "cheap shot"],
        "weaknesses": ["reload windows", "fragile gunners", "smoke and formation"],
        "art_direction": {
            "palette": ["buff leather", "iron grey", "powder black", "faded red"],
            "materials": ["buff coat", "iron", "wood", "brass"],
            "silhouette_rule": "long horizontal musket plus bayonet; tricorn or broad hat breaks the head line",
            "beard_rank": 0,
            "beard": "none",
            "notes": "The horizontal musket is the era's readable prop.",
        },
    },
    {
        "canonical_index": 5, "prototype_index": 3, "id": "industrial", "name": "Industrial Age",
        "identity": "Volume of fire and shrapnel. Entrenchment and splash define the fight.",
        "strategic_question": "Do you clump for defence and eat a grenade, or spread and lose the line?",
        "unlock": {"advance_cost": 700, "advance_experience": 330},
        "economy": {"supply_per_second": 8.8, "base_health": 3600, "population_cap": 16},
        "strengths": ["sustained ranged DPS", "splash", "cheap field gun"],
        "weaknesses": ["fragile to a fast push", "no armour", "slow siege"],
        "art_direction": {
            "palette": ["olive drab", "brass", "coal black", "rust"],
            "materials": ["greatcoat", "brass", "steel", "canvas"],
            "silhouette_rule": "long rifle with bayonet; greatcoat hem; pack breaks the back line",
            "beard_rank": 0,
            "beard": "none",
            "notes": "The greatcoat and rifle are the silhouette; no beard from this era on.",
        },
    },
    {
        "canonical_index": 6, "prototype_index": None, "id": "modern", "name": "Modern Age",
        "identity": "Combined arms. Mobility and precision make static lines obsolete.",
        "strategic_question": "Do you buy the fast flank or the heavy anchor?",
        "unlock": {"advance_cost": 1000, "advance_experience": 520},
        "economy": {"supply_per_second": 10.0, "base_health": 4300, "population_cap": 18},
        "strengths": ["mobility", "precision ranged", "armoured transport"],
        "weaknesses": ["expensive", "no energy weapons yet", "weak to massed cheap units"],
        "art_direction": {
            "palette": ["olive", "gunmetal", "desert tan", "signal orange"],
            "materials": ["nylon", "steel", "composite", "rubber"],
            "silhouette_rule": "bullpup rifle, helmet with a visor, radio antenna; compact and asymmetric",
            "beard_rank": 0,
            "beard": "none",
            "notes": "Modern gear is compact; the antenna and visor are the era cue.",
        },
    },
    {
        "canonical_index": 7, "prototype_index": None, "id": "information", "name": "Information Age",
        "identity": "Drones, electronic warfare and stealth. Information is the weapon.",
        "strategic_question": "Do you blind the enemy, or overwhelm the screen with bodies?",
        "unlock": {"advance_cost": 1400, "advance_experience": 760},
        "economy": {"supply_per_second": 11.2, "base_health": 5000, "population_cap": 20},
        "strengths": ["drone range", "debuff support", "fast skirmishers"],
        "weaknesses": ["fragile support", "high cost", "bad in a straight melee"],
        "art_direction": {
            "palette": ["cool grey", "cyan", "matte black", "white"],
            "materials": ["carbon fibre", "polymer", "glass", "LED"],
            "silhouette_rule": "drone controller with a raised antenna; angular visor and cable bundle",
            "beard_rank": 0,
            "beard": "none",
            "notes": "Cyan light is the era cue, but shape must carry it without colour.",
        },
    },
    {
        "canonical_index": 8, "prototype_index": None, "id": "robotic", "name": "Robotic Age",
        "identity": "Autonomous walkers and repair swarms. Attrition becomes industrial.",
        "strategic_question": "Do you kill the repair or the thing it repairs?",
        "unlock": {"advance_cost": 1900, "advance_experience": 1050},
        "economy": {"supply_per_second": 12.4, "base_health": 5700, "population_cap": 22},
        "strengths": ["heavy walkers", "repair", "long-range railgun"],
        "weaknesses": ["slow", "vulnerable to energy", "expensive losses"],
        "art_direction": {
            "palette": ["white", "servo grey", "warning yellow", "black"],
            "materials": ["ceramic plate", "servo", "cable", "lens"],
            "silhouette_rule": "walker legs or a shoulder rail; a single lens reads as the head",
            "beard_rank": 0,
            "beard": "none",
            "notes": "No human face; the head is a lens and must not read as a face.",
        },
    },
    {
        "canonical_index": 9, "prototype_index": None, "id": "exotic", "name": "Exotic Age",
        "identity": "Energy shields, gravity and phase. Defence and burst become exotic.",
        "strategic_question": "Do you break the shield with impact, or outlast it with sustain?",
        "unlock": {"advance_cost": 2500, "advance_experience": 1400},
        "economy": {"supply_per_second": 13.6, "base_health": 6400, "population_cap": 24},
        "strengths": ["energy shields", "gravity artillery", "phase skirmishers"],
        "weaknesses": ["extreme cost", "shield downtime", "few bodies"],
        "art_direction": {
            "palette": ["violet", "cyan", "white", "deep blue"],
            "materials": ["hard light", "alloy", "crystal", "field emitter"],
            "silhouette_rule": "a coil or halo that breaks the head line; shield projector on the far arm",
            "beard_rank": 0,
            "beard": "none",
            "notes": "The halo must be a shape, not a glow; it has to survive a greyscale export.",
        },
    },
    {
        "canonical_index": 10, "prototype_index": 4, "id": "futuristic", "name": "Futuristic Age",
        "identity": "Hard light and exo-frames. The endgame is decisive power, not attrition.",
        "strategic_question": "Can you land the one push before the opponent's endgame arrives?",
        "unlock": {"advance_cost": 3200, "advance_experience": 1800},
        "economy": {"supply_per_second": 15.0, "base_health": 7200, "population_cap": 26},
        "strengths": ["exo heavies", "fast skirmishers", "hardlight siege"],
        "weaknesses": ["highest cost", "few units", "one mistake is fatal"],
        "art_direction": {
            "palette": ["hard light cyan", "olive exo", "grey", "black"],
            "materials": ["exo-frame", "hard light", "ceramic", "cable"],
            "silhouette_rule": "shoulder cannon plus two huge pauldrons; the cannon is never duplicated",
            "beard_rank": 0,
            "beard": "none",
            "notes": "Preserve the Phase 03 futuristic_heavy silhouette rule.",
        },
    },
]

# Candidate new units. Existing units are added from game/data at their canonical era.
NEW_UNITS: list[dict[str, Any]] = [
    {
        "id": "classical_shield_bearer", "name": "Shield Bearer", "canonical_era": 2,
        "role": "line", "role_class": "melee", "cost": 55, "health": 210, "damage": 12,
        "attack_range": 6, "attack_interval": 1.7, "move_speed": 34, "projectile": False,
        "projectile_speed": 0, "splash_radius": 0, "bounty": 16, "attack_type": "cut",
        "armor_class": "shield", "tier": 2, "structure_multiplier": 1.0,
        "prefer_structure": False,
        "counterplay": "A slow wall that soaks pierce; impact and blast answer it.",
        "production": {
            "distinctive_silhouette": "a tall round shield covering the chest, a short spear over the rim",
            "beard": True, "face_visible": True, "style_preset": "ae_heavy_ink",
            "prompt_brief": "classical bronze-age shield bearer, round wooden shield with bronze rim, short spear, linen tunic, crested open helmet, short cropped beard, side view facing right",
            "tokens": {"weapon": "a short bronze-tipped spear", "weapon_hand": "the near hand",
                       "armor": "a linen tunic and a bronze round shield", "offhand": "the round shield on the far arm",
                       "carry": "the spear upright at the near side, the shield covering the chest"},
            "art_requirements": ["shield never covers the knees", "one unbroken crest", "beard inside the head width"],
        },
    },
    {
        "id": "classical_archer", "name": "Bronze Archer", "canonical_era": 2,
        "role": "skirmisher", "role_class": "ranged", "cost": 50, "health": 80, "damage": 13,
        "attack_range": 170, "attack_interval": 1.4, "move_speed": 52, "projectile": True,
        "projectile_speed": 460, "splash_radius": 0, "bounty": 14, "attack_type": "pierce",
        "armor_class": "light", "tier": 2, "structure_multiplier": 0.8,
        "prefer_structure": False,
        "counterplay": "Outranges the shield line; dies to any fast melee that reaches it.",
        "production": {
            "distinctive_silhouette": "a short recurve bow held vertically, a quiver on the back",
            "beard": True, "face_visible": True, "style_preset": "ae_heavy_ink",
            "prompt_brief": "classical bronze-age archer, short recurve bow, linen tunic, leather bracer, simple open helmet, short cropped beard, side view facing right",
            "tokens": {"weapon": "a short recurve bow", "weapon_hand": "the near hand",
                       "armor": "a linen tunic and a leather bracer", "offhand": "a quiver on the back",
                       "carry": "the bow held vertically in front of the near shoulder"},
            "art_requirements": ["bow taller than the torso", "quiver visible in every frame", "no second bow"],
        },
    },
    {
        "id": "medieval_trebuchet", "name": "Trebuchet", "canonical_era": 3,
        "role": "siege", "role_class": "siege", "cost": 140, "health": 160, "damage": 45,
        "attack_range": 400, "attack_interval": 3.6, "move_speed": 24, "projectile": True,
        "projectile_speed": 300, "splash_radius": 55, "bounty": 34, "attack_type": "blast",
        "armor_class": "light", "tier": 3, "structure_multiplier": 2.0,
        "prefer_structure": True,
        "counterplay": "Outranges the line and hits the base from behind it; dies to anything that reaches it.",
        "production": {
            "distinctive_silhouette": "a tall A-frame with a raised counterweight arm, a sling and a crew of one",
            "beard": True, "face_visible": True, "style_preset": "ae_heavy_ink",
            "prompt_brief": "medieval siege engineer with a wooden trebuchet, A-frame, counterweight, rope and sling, short groomed beard, side view facing right, the machine is the dominant silhouette",
            "tokens": {"weapon": "a wooden trebuchet with a counterweight arm", "weapon_hand": "the near hand on the winch",
                       "armor": "a leather apron and a wool tunic", "offhand": "a wooden mallet on the belt",
                       "carry": "the trebuchet stands on its own frame, the arm raised behind the shoulder"},
            "art_requirements": ["machine silhouette readable at 64 px", "one arm, one sling", "crew visible beside it"],
        },
    },
    {
        "id": "gunpowder_arquebusier", "name": "Arquebusier", "canonical_era": 4,
        "role": "skirmisher", "role_class": "ranged", "cost": 95, "health": 110, "damage": 26,
        "attack_range": 230, "attack_interval": 2.2, "move_speed": 45, "projectile": True,
        "projectile_speed": 700, "splash_radius": 0, "bounty": 26, "attack_type": "pierce",
        "armor_class": "light", "tier": 4, "structure_multiplier": 0.8,
        "prefer_structure": False,
        "counterplay": "Long-range burst; the reload is the window for a charge.",
        "production": {
            "distinctive_silhouette": "a long horizontal matchlock musket with a forked rest, a broad hat",
            "beard": False, "face_visible": True, "style_preset": "ae_heavy_ink",
            "prompt_brief": "gunpowder-age arquebusier, long matchlock musket, forked rest, buff coat, broad hat, bandolier, side view facing right",
            "tokens": {"weapon": "a long matchlock musket", "weapon_hand": "both hands on the stock",
                       "armor": "a buff coat and a bandolier", "offhand": "a forked rest",
                       "carry": "the musket horizontal at chest height, the barrel pointing right"},
            "art_requirements": ["musket stays horizontal in every frame", "one barrel", "no bayonet"],
        },
    },
    {
        "id": "gunpowder_pikeman", "name": "Pikeman", "canonical_era": 4,
        "role": "line", "role_class": "melee", "cost": 100, "health": 260, "damage": 22,
        "attack_range": 38, "attack_interval": 1.6, "move_speed": 42, "projectile": False,
        "projectile_speed": 0, "splash_radius": 0, "bounty": 28, "attack_type": "pierce",
        "armor_class": "medium", "tier": 4, "structure_multiplier": 1.0,
        "prefer_structure": False,
        "counterplay": "Long reach protects the gunners; impact and blast break the formation.",
        "production": {
            "distinctive_silhouette": "an extremely long pike, a morion helmet and a breastplate",
            "beard": False, "face_visible": True, "style_preset": "ae_heavy_ink",
            "prompt_brief": "gunpowder-age pikeman, very long pike, morion helmet, breastplate over a buff coat, side view facing right",
            "tokens": {"weapon": "a very long pike", "weapon_hand": "both hands on the shaft",
                       "armor": "a breastplate over a buff coat", "offhand": "a dagger on the belt",
                       "carry": "the pike angled forward at shoulder height, the tip clear of the ground"},
            "art_requirements": ["pike is the tallest element", "one pike", "helmet does not read as horns"],
        },
    },
    {
        "id": "gunpowder_culverin", "name": "Culverin", "canonical_era": 4,
        "role": "siege", "role_class": "siege", "cost": 155, "health": 190, "damage": 50,
        "attack_range": 360, "attack_interval": 3.2, "move_speed": 26, "projectile": True,
        "projectile_speed": 380, "splash_radius": 45, "bounty": 38, "attack_type": "blast",
        "armor_class": "light", "tier": 4, "structure_multiplier": 2.0,
        "prefer_structure": True,
        "counterplay": "Outranges the line; a fast unit that reaches the crew ends it.",
        "production": {
            "distinctive_silhouette": "a long bronze cannon on a wheeled carriage, a crew of one",
            "beard": False, "face_visible": True, "style_preset": "ae_heavy_ink",
            "prompt_brief": "gunpowder-age gunner with a long bronze culverin on a wooden carriage, rammer and powder ladle, side view facing right, the cannon is the dominant silhouette",
            "tokens": {"weapon": "a long bronze culverin on a wheeled carriage", "weapon_hand": "the near hand on the rammer",
                       "armor": "a leather apron and a buff coat", "offhand": "a powder ladle",
                       "carry": "the barrel horizontal, the muzzle pointing right, the wheels on the ground"},
            "art_requirements": ["one barrel, one carriage", "muzzle clear of the frame", "crew visible"],
        },
    },
    {
        "id": "industrial_field_gun", "name": "Field Gun", "canonical_era": 5,
        "role": "siege", "role_class": "siege", "cost": 150, "health": 240, "damage": 44,
        "attack_range": 280, "attack_interval": 3.0, "move_speed": 28, "projectile": True,
        "projectile_speed": 360, "splash_radius": 40, "bounty": 40, "attack_type": "blast",
        "armor_class": "light", "tier": 5, "structure_multiplier": 1.8,
        "prefer_structure": True,
        "counterplay": "Breaks turrets from outside their range; fragile if reached.",
        "production": {
            "distinctive_silhouette": "a long field gun with a shield plate and two spoked wheels",
            "beard": False, "face_visible": True, "style_preset": "ae_heavy_ink",
            "prompt_brief": "industrial-age field gun crew, long steel field gun with a shield plate and spoked wheels, greatcoat, side view facing right",
            "tokens": {"weapon": "a long steel field gun", "weapon_hand": "the near hand on the breech",
                       "armor": "a greatcoat and a leather apron", "offhand": "a rammer",
                       "carry": "the barrel horizontal, the wheels on the ground, the muzzle pointing right"},
            "art_requirements": ["one barrel", "shield plate does not cover the crew", "wheels on the ground line"],
        },
    },
    {
        "id": "modern_rifleman", "name": "Modern Rifleman", "canonical_era": 6,
        "role": "skirmisher", "role_class": "ranged", "cost": 170, "health": 230, "damage": 30,
        "attack_range": 240, "attack_interval": 1.0, "move_speed": 52, "projectile": True,
        "projectile_speed": 850, "splash_radius": 0, "bounty": 46, "attack_type": "ballistic",
        "armor_class": "medium", "tier": 6, "structure_multiplier": 0.8,
        "prefer_structure": False,
        "counterplay": "Sustained precision; armour and smoke break the line of fire.",
        "production": {
            "distinctive_silhouette": "a bullpup rifle, a visored helmet and a radio antenna",
            "beard": False, "face_visible": False, "style_preset": "ae_heavy_ink",
            "prompt_brief": "modern infantryman, bullpup rifle, visored helmet, plate carrier, radio antenna, side view facing right",
            "tokens": {"weapon": "a bullpup rifle", "weapon_hand": "both hands on the rifle",
                       "armor": "a plate carrier and a visored helmet", "offhand": "a radio antenna on the back",
                       "carry": "the rifle horizontal at chest height, the muzzle pointing right"},
            "art_requirements": ["rifle stays horizontal", "visor is a shape not a face", "one antenna"],
        },
    },
    {
        "id": "modern_apc", "name": "Armoured Carrier", "canonical_era": 6,
        "role": "line", "role_class": "melee", "cost": 240, "health": 520, "damage": 24,
        "attack_range": 40, "attack_interval": 1.8, "move_speed": 40, "projectile": False,
        "projectile_speed": 0, "splash_radius": 0, "bounty": 60, "attack_type": "impact",
        "armor_class": "heavy", "tier": 6, "structure_multiplier": 1.2,
        "prefer_structure": False,
        "counterplay": "A mobile wall; energy and blast answer it, cheap units cannot.",
        "production": {
            "distinctive_silhouette": "a boxy armoured carrier with tracks and a small turret",
            "beard": False, "face_visible": False, "style_preset": "ae_heavy_ink",
            "prompt_brief": "modern armoured personnel carrier, boxy hull, tracks, small remote turret, side view facing right, no human face",
            "tokens": {"weapon": "a small remote turret", "weapon_hand": "none",
                       "armor": "a boxy steel hull with tracks", "offhand": "smoke launchers",
                       "carry": "the turret on the roof, the tracks on the ground line"},
            "art_requirements": ["tracks on the ground", "one turret", "no face on the hull"],
        },
    },
    {
        "id": "modern_mortar", "name": "Mortar Team", "canonical_era": 6,
        "role": "siege", "role_class": "siege", "cost": 220, "health": 180, "damage": 55,
        "attack_range": 380, "attack_interval": 3.4, "move_speed": 24, "projectile": True,
        "projectile_speed": 340, "splash_radius": 70, "bounty": 54, "attack_type": "blast",
        "armor_class": "light", "tier": 6, "structure_multiplier": 1.8,
        "prefer_structure": True,
        "counterplay": "Indirect fire breaks clumps and turrets; a fast push kills the crew.",
        "production": {
            "distinctive_silhouette": "a heavy mortar tube on a bipod, two crew, a base plate",
            "beard": False, "face_visible": True, "style_preset": "ae_heavy_ink",
            "prompt_brief": "modern mortar team, heavy mortar tube on a bipod with a base plate, two crew in helmets, side view facing right",
            "tokens": {"weapon": "a heavy mortar tube", "weapon_hand": "the near hand on the bipod",
                       "armor": "helmets and plate carriers", "offhand": "a shell crate",
                       "carry": "the tube angled up and forward, the base plate on the ground"},
            "art_requirements": ["one tube", "base plate on the ground line", "crew readable"],
        },
    },
    {
        "id": "info_drone_operator", "name": "Drone Operator", "canonical_era": 7,
        "role": "skirmisher", "role_class": "ranged", "cost": 250, "health": 220, "damage": 26,
        "attack_range": 280, "attack_interval": 0.9, "move_speed": 55, "projectile": True,
        "projectile_speed": 900, "splash_radius": 0, "bounty": 58, "attack_type": "energy",
        "armor_class": "light", "tier": 7, "structure_multiplier": 0.8,
        "prefer_structure": False,
        "counterplay": "Long-range chip; the operator is fragile if the drone screen is broken.",
        "production": {
            "distinctive_silhouette": "a controller with a raised antenna, a small drone above the shoulder",
            "beard": False, "face_visible": True, "style_preset": "ae_heavy_ink",
            "prompt_brief": "information-age drone operator, controller with antenna, small quadcopter drone above the shoulder, angular visor, side view facing right",
            "tokens": {"weapon": "a drone controller", "weapon_hand": "both hands on the controller",
                       "armor": "a carbon-fibre vest and an angular visor", "offhand": "a small drone above the shoulder",
                       "carry": "the controller at chest height, the drone hovering above the shoulder"},
            "art_requirements": ["one drone", "antenna is a straight shape", "drone does not merge with the head"],
        },
    },
    {
        "id": "info_cyber_infantry", "name": "Cyber Infantry", "canonical_era": 7,
        "role": "vanguard", "role_class": "melee", "cost": 260, "health": 380, "damage": 40,
        "attack_range": 8, "attack_interval": 1.2, "move_speed": 48, "projectile": False,
        "projectile_speed": 0, "splash_radius": 0, "bounty": 62, "attack_type": "energy",
        "armor_class": "medium", "tier": 7, "structure_multiplier": 0.9,
        "prefer_structure": False,
        "counterplay": "Fast energy bruiser; impact and shields blunt it.",
        "production": {
            "distinctive_silhouette": "a cable bundle from the neck to the back, a hardlight blade",
            "beard": False, "face_visible": True, "style_preset": "ae_heavy_ink",
            "prompt_brief": "information-age cyber infantry, cable bundle from neck to back, hardlight blade, angular armour, side view facing right",
            "tokens": {"weapon": "a hardlight blade", "weapon_hand": "the near hand",
                       "armor": "angular composite armour", "offhand": "a cable bundle on the back",
                       "carry": "the blade low at the near side, the cable bundle behind the shoulder"},
            "art_requirements": ["one blade", "cable bundle does not read as a second arm", "visor is a shape"],
        },
    },
    {
        "id": "info_ew_operator", "name": "EW Operator", "canonical_era": 7,
        "role": "support", "role_class": "support", "cost": 230, "health": 200, "damage": 12,
        "attack_range": 220, "attack_interval": 2.0, "move_speed": 46, "projectile": True,
        "projectile_speed": 800, "splash_radius": 0, "bounty": 52, "attack_type": "energy",
        "armor_class": "light", "tier": 7, "structure_multiplier": 0.5,
        "prefer_structure": False,
        "counterplay": "Debuffs the enemy's damage; useless alone, must be protected.",
        "ability": {"id": "jam", "effect": "enemy damage -15 % while alive", "status": "future"},
        "production": {
            "distinctive_silhouette": "a backpack dish and a handheld jammer, a long coat",
            "beard": False, "face_visible": True, "style_preset": "ae_heavy_ink",
            "prompt_brief": "information-age electronic warfare operator, backpack dish, handheld jammer, long coat, side view facing right",
            "tokens": {"weapon": "a handheld jammer", "weapon_hand": "the near hand",
                       "armor": "a long coat and a carbon vest", "offhand": "a backpack dish",
                       "carry": "the jammer at chest height, the dish above the shoulder"},
            "art_requirements": ["one dish", "dish is a shape not a glow", "no second weapon"],
        },
    },
    {
        "id": "robotic_walker", "name": "Combat Walker", "canonical_era": 8,
        "role": "line", "role_class": "melee", "cost": 360, "health": 800, "damage": 55,
        "attack_range": 12, "attack_interval": 1.9, "move_speed": 34, "projectile": False,
        "projectile_speed": 0, "splash_radius": 0, "bounty": 84, "attack_type": "impact",
        "armor_class": "heavy", "tier": 8, "structure_multiplier": 1.2,
        "prefer_structure": False,
        "counterplay": "A walking wall; energy and siege answer it, cheap units feed it.",
        "production": {
            "distinctive_silhouette": "two reverse-jointed legs, a single lens head, a heavy front plate",
            "beard": False, "face_visible": False, "style_preset": "ae_heavy_ink",
            "prompt_brief": "robotic-age combat walker, reverse-jointed legs, single lens head, heavy front plate, side view facing right, no human face",
            "tokens": {"weapon": "a heavy front-mounted cannon", "weapon_hand": "none",
                       "armor": "ceramic plate over a servo frame", "offhand": "a stabiliser fin",
                       "carry": "the cannon on the front torso, the legs on the ground line"},
            "art_requirements": ["single lens, not a face", "two legs, both visible", "one cannon"],
        },
    },
    {
        "id": "robotic_railgun", "name": "Railgun Platform", "canonical_era": 8,
        "role": "siege", "role_class": "siege", "cost": 400, "health": 300, "damage": 90,
        "attack_range": 420, "attack_interval": 4.0, "move_speed": 20, "projectile": True,
        "projectile_speed": 1200, "splash_radius": 30, "bounty": 92, "attack_type": "energy",
        "armor_class": "light", "tier": 8, "structure_multiplier": 2.0,
        "prefer_structure": True,
        "counterplay": "Long-range structure killer; a fast unit that reaches the platform ends it.",
        "production": {
            "distinctive_silhouette": "two long parallel rails on a low tripod, a glowing capacitor bank",
            "beard": False, "face_visible": False, "style_preset": "ae_heavy_ink",
            "prompt_brief": "robotic-age railgun platform, two long parallel rails on a low tripod, capacitor bank, side view facing right, no human face",
            "tokens": {"weapon": "a twin-rail railgun", "weapon_hand": "none",
                       "armor": "a low armoured tripod", "offhand": "a capacitor bank",
                       "carry": "the rails horizontal, the muzzle pointing right, the tripod on the ground"},
            "art_requirements": ["two rails, one barrel", "capacitor is a shape not a glow", "tripod on the ground"],
        },
    },
    {
        "id": "robotic_repair_drone", "name": "Repair Drone", "canonical_era": 8,
        "role": "support", "role_class": "support", "cost": 280, "health": 220, "damage": 0,
        "attack_range": 120, "attack_interval": 2.0, "move_speed": 50, "projectile": False,
        "projectile_speed": 0, "splash_radius": 0, "bounty": 64, "attack_type": "energy",
        "armor_class": "light", "tier": 8, "structure_multiplier": 0.0,
        "prefer_structure": False,
        "counterplay": "Heals the line; kill it first or the fight never ends.",
        "ability": {"id": "repair_aura", "effect": "heals the nearest damaged ally 18 HP/s", "status": "future"},
        "production": {
            "distinctive_silhouette": "a hovering disc with two repair arms and a single lens",
            "beard": False, "face_visible": False, "style_preset": "ae_heavy_ink",
            "prompt_brief": "robotic repair drone, hovering disc, two articulated repair arms, single lens, side view facing right, no human face",
            "tokens": {"weapon": "two repair arms", "weapon_hand": "none",
                       "armor": "a ceramic disc chassis", "offhand": "a tool cluster",
                       "carry": "hovering above the ground, arms folded forward"},
            "art_requirements": ["no legs, clearly hovering", "one lens", "two arms, not four"],
        },
    },
    {
        "id": "exotic_plasma_trooper", "name": "Plasma Trooper", "canonical_era": 9,
        "role": "skirmisher", "role_class": "ranged", "cost": 380, "health": 420, "damage": 48,
        "attack_range": 250, "attack_interval": 1.1, "move_speed": 50, "projectile": True,
        "projectile_speed": 1000, "splash_radius": 20, "bounty": 96, "attack_type": "energy",
        "armor_class": "medium", "tier": 9, "structure_multiplier": 1.0,
        "prefer_structure": False,
        "counterplay": "High energy burst; shields and impact blunt it.",
        "production": {
            "distinctive_silhouette": "a plasma coil on the back, a vented rifle, a smooth sealed helm",
            "beard": False, "face_visible": False, "style_preset": "ae_heavy_ink",
            "prompt_brief": "exotic-age plasma trooper, plasma coil backpack, vented plasma rifle, smooth sealed helm, side view facing right",
            "tokens": {"weapon": "a vented plasma rifle", "weapon_hand": "both hands on the rifle",
                       "armor": "a smooth sealed helm and alloy plate", "offhand": "a plasma coil on the back",
                       "carry": "the rifle horizontal at chest height, the coil behind the shoulder"},
            "art_requirements": ["one coil", "rifle stays horizontal", "helm has no face"],
        },
    },
    {
        "id": "exotic_shield_trooper", "name": "Shield Trooper", "canonical_era": 9,
        "role": "line", "role_class": "melee", "cost": 420, "health": 720, "damage": 40,
        "attack_range": 30, "attack_interval": 1.5, "move_speed": 38, "projectile": False,
        "projectile_speed": 0, "splash_radius": 0, "bounty": 104, "attack_type": "impact",
        "armor_class": "shield", "tier": 9, "structure_multiplier": 1.0,
        "prefer_structure": False,
        "counterplay": "A hardlight wall; impact and siege break it, cut and pierce do not.",
        "production": {
            "distinctive_silhouette": "a projected hardlight shield on the far arm, a heavy gauntlet",
            "beard": False, "face_visible": False, "style_preset": "ae_heavy_ink",
            "prompt_brief": "exotic-age shield trooper, projected hardlight shield on the far arm, heavy gauntlet, sealed helm, side view facing right",
            "tokens": {"weapon": "a heavy gauntlet", "weapon_hand": "the near hand",
                       "armor": "alloy plate and a sealed helm", "offhand": "a projected hardlight shield",
                       "carry": "the shield on the far arm at chest height, the gauntlet low at the near side"},
            "art_requirements": ["shield is a shape, not only a glow", "one shield", "shield does not cover the legs"],
        },
    },
    {
        "id": "exotic_gravity_mortar", "name": "Gravity Mortar", "canonical_era": 9,
        "role": "siege", "role_class": "siege", "cost": 460, "health": 320, "damage": 85,
        "attack_range": 430, "attack_interval": 4.2, "move_speed": 22, "projectile": True,
        "projectile_speed": 360, "splash_radius": 90, "bounty": 112, "attack_type": "blast",
        "armor_class": "light", "tier": 9, "structure_multiplier": 2.2,
        "prefer_structure": True,
        "counterplay": "Huge splash and structure damage; the slow projectile is dodgeable by fast units.",
        "production": {
            "distinctive_silhouette": "a floating gravity ring above a short mortar tube",
            "beard": False, "face_visible": True, "style_preset": "ae_heavy_ink",
            "prompt_brief": "exotic-age gravity mortar team, floating gravity ring above a short mortar tube, crew in sealed suits, side view facing right",
            "tokens": {"weapon": "a short gravity mortar tube", "weapon_hand": "the near hand on the ring",
                       "armor": "sealed suits and alloy plate", "offhand": "a gravity ring above the tube",
                       "carry": "the ring floating above the tube, the base on the ground"},
            "art_requirements": ["ring is a shape, not a glow", "one tube", "base on the ground line"],
        },
    },
    {
        "id": "futuristic_lancer", "name": "Hardlight Lancer", "canonical_era": 10,
        "role": "siege", "role_class": "siege", "cost": 520, "health": 560, "damage": 70,
        "attack_range": 300, "attack_interval": 1.6, "move_speed": 46, "projectile": True,
        "projectile_speed": 1100, "splash_radius": 0, "bounty": 130, "attack_type": "energy",
        "armor_class": "heavy", "tier": 10, "structure_multiplier": 1.8,
        "prefer_structure": True,
        "counterplay": "Mobile structure killer; impact and a shield line stop it.",
        "production": {
            "distinctive_silhouette": "a long hardlight lance under the arm, two narrow pauldrons",
            "beard": False, "face_visible": False, "style_preset": "ae_heavy_ink",
            "prompt_brief": "futuristic hardlight lancer, long hardlight lance under the near arm, narrow pauldrons, sealed helm, side view facing right",
            "tokens": {"weapon": "a long hardlight lance", "weapon_hand": "the near hand",
                       "armor": "an exo-frame with narrow pauldrons", "offhand": "a targeting lens",
                       "carry": "the lance under the near arm, the tip pointing right, clear of the ground"},
            "art_requirements": ["one lance", "lance does not read as a second leg", "pauldrons do not merge with the head"],
        },
    },
]

NEW_STRUCTURES: list[dict[str, Any]] = [
    {"id": "gunpowder_bastion", "name": "Star Bastion", "canonical_era": 4, "cost": 240,
     "health": 520, "damage": 34, "attack_range": 260, "attack_interval": 1.6,
     "projectile_speed": 800, "attack_type": "ballistic",
     "blurb": "Angled walls and a long gun; the first turret that outranges a line."},
    {"id": "modern_sentry", "name": "Sentry Nest", "canonical_era": 6, "cost": 320,
     "health": 700, "damage": 44, "attack_range": 300, "attack_interval": 1.4,
     "projectile_speed": 950, "attack_type": "ballistic",
     "blurb": "A sandbagged automatic weapon; fast, precise, still blind to siege."},
    {"id": "info_ew_tower", "name": "EW Tower", "canonical_era": 7, "cost": 380,
     "health": 800, "damage": 38, "attack_range": 340, "attack_interval": 1.2,
     "projectile_speed": 1000, "attack_type": "energy",
     "blurb": "Jams and fires; the support structure of the information age."},
    {"id": "robotic_autoturret", "name": "Autoturret", "canonical_era": 8, "cost": 460,
     "health": 1000, "damage": 60, "attack_range": 380, "attack_interval": 1.3,
     "projectile_speed": 1200, "attack_type": "energy",
     "blurb": "Self-repairing and tireless; the answer to a walker push."},
    {"id": "exotic_phase_bastion", "name": "Phase Bastion", "canonical_era": 9, "cost": 540,
     "health": 1200, "damage": 75, "attack_range": 420, "attack_interval": 1.5,
     "projectile_speed": 1300, "attack_type": "energy",
     "blurb": "Phases out of damage between shots; the last static defence."},
]

POPULATION_COST = {
    "medieval_trebuchet": 3,
    "medieval_ram": 2,
    "industrial_field_gun": 3,
    "gunpowder_culverin": 3,
    "modern_mortar": 3,
    "robotic_railgun": 3,
    "exotic_gravity_mortar": 3,
    "futuristic_lancer": 2,
}

CANDIDATE_CHANGES = [
    {
        "id": "club-impact",
        "field": "prehistoric_melee.attack_type",
        "from": "cut",
        "to": "impact",
        "why": "a club is a blunt weapon; gives the first armour unit an early answer",
        "evidence": "simulator defense_v7 mono: shield bearer 85 % -> 0 %",
        "task": "T-013",
    },
    {
        "id": "spearman-nerf",
        "field": "classical_spearman.cost / damage",
        "from": "45 / 19",
        "to": "52 / 16",
        "why": "strongest mono unit in defense_v6 (90 % when spammed)",
        "evidence": "simulator mono defense_v7: 0 of 16 units above 60 %",
        "task": "T-013",
    },
    {
        "id": "siege-pop",
        "field": "siege units population_cost",
        "from": "1 (implicit)",
        "to": "2-3",
        "why": "limits artillery spam; a siege unit should cost more than a slot",
        "evidence": "simulator defense_v6/v7",
        "task": "T-012",
    },
    {
        "id": "build-time",
        "field": "recruit queue",
        "from": "instant spawn",
        "to": "1.0 s + 0.015 s per supply of cost, max queue 5",
        "why": "a lost army cannot be replaced instantly, so a push converts",
        "evidence": "simulator defense_v6: base-end 91-100 %, draws 1-12 %",
        "task": "T-011",
    },
]

ABILITIES_BY_ERA = {
    1: ["rally"],
    2: ["rally", "volley"],
    3: ["rally", "volley", "fortify"],
    5: ["rally", "volley", "fortify", "repair"],
    7: ["rally", "volley", "fortify", "repair", "sabotage"],
}


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_spec(unit_id: str) -> dict | None:
    for folder in ("specs", "specs_ext"):
        path = ROOT / "units" / folder / f"{unit_id}.json"
        if path.is_file():
            return load_json(path)
    return None


def prototype_block() -> dict:
    balance = load_json(DATA / "balance.json")
    ages = load_json(DATA / "ages.json")
    units = load_json(DATA / "units.json")
    structures = load_json(DATA / "structures.json")
    out_units = []
    for row in units["units"]:
        role, role_class = PROTOTYPE_ROLES.get(row["id"], ("vanguard", "melee"))
        spec = load_spec(row["id"])
        out_units.append({
            "id": row["id"], "name": row["name"], "era_index": row["era_index"],
            "role": role, "role_class": role_class,
            "cost": row["cost"], "health": row["health"], "damage": row["damage"],
            "attack_range": row["attack_range"], "attack_interval": row["attack_interval"],
            "move_speed": row["move_speed"], "projectile": row["projectile"],
            "projectile_speed": row["projectile_speed"], "splash_radius": row["splash_radius"],
            "bounty": row["bounty"],
            "dps": round(row["damage"] / row["attack_interval"], 3),
            "counterplay": COUNTERPLAY.get(row["id"], ""),
            "art": {
                "status": "existing_prototype",
                "spec_path": (f"units/specs/{row['id']}.json"
                              if (ROOT / "units/specs" / f"{row['id']}.json").is_file()
                              else f"units/specs_ext/{row['id']}.json"),
                "beard": bool(spec.get("beard", False)) if spec else False,
                "face_visible": bool(spec.get("face_visible", False)) if spec else False,
                "distinctive_silhouette": (spec or {}).get("distinctive_silhouette", ""),
                "style_preset": (spec or {}).get("style_preset", "ae_heavy_ink"),
            },
        })
    return {
        "status": "frozen_prototype",
        "about": "The five eras and twelve units that exist in the shipped prototype. Copied from game/data; do not edit here without editing the source.",
        "eras": ages["eras"],
        "units": out_units,
        "structures": structures["structures"],
        "balance": {
            "economy": balance["economy"], "match": balance["match"],
            "battlefield": balance["battlefield"], "ai": balance["ai"],
            "base": balance["base"],
        },
    }


def canonical_block() -> dict:
    prototype = prototype_block()
    by_id = {u["id"]: u for u in prototype["units"]}
    era_units: dict[int, list[dict]] = {era["canonical_index"]: [] for era in ERAS}
    mapping = {0: 1, 1: 2, 2: 3, 3: 5, 4: 10}
    for unit in prototype["units"]:
        canonical_era = mapping[unit["era_index"]]
        attack_type, armor_class = CANONICAL_PROFILES.get(unit["id"], ("cut", "light"))
        row = {
            "id": unit["id"], "name": unit["name"], "canonical_era": canonical_era,
            "prototype_era_index": unit["era_index"], "role": unit["role"],
            "role_class": unit["role_class"], "cost": unit["cost"],
            "health": unit["health"], "damage": unit["damage"],
            "attack_range": unit["attack_range"], "attack_interval": unit["attack_interval"],
            "move_speed": unit["move_speed"], "projectile": unit["projectile"],
            "projectile_speed": unit["projectile_speed"], "splash_radius": unit["splash_radius"],
            "bounty": unit["bounty"], "attack_type": attack_type, "armor_class": armor_class,
            "dps": round(unit["damage"] / unit["attack_interval"], 3),
            "tier": canonical_era, "structure_multiplier": 1.0, "prefer_structure": False,
            "rebalance_required": canonical_era in (5, 10),
            "balance_note": (
                "Prototype stats are anchored. Rebalance to the canonical power band when "
                "eras 4 and 6-9 are inserted; do not treat these values as endgame balance."
                if canonical_era in (5, 10) else "Anchored prototype stats; already close to the band."
            ),
            "counterplay": unit["counterplay"], "art": unit["art"],
        }
        era_units[canonical_era].append(row)
    for unit in NEW_UNITS:
        era_units[unit["canonical_era"]].append({
            **{k: v for k, v in unit.items() if k != "production"},
            "dps": round(unit["damage"] / unit["attack_interval"], 3),
            "population_cost": POPULATION_COST.get(unit["id"], 1),
            "prototype_era_index": None,
            "rebalance_required": False,
            "balance_status": "candidate_unvalidated",
            "art": {
                "status": "candidate_new", "style_preset": "ae_heavy_ink",
                **unit["production"],
            },
        })
    eras = []
    for era in ERAS:
        idx = era["canonical_index"]
        units = era_units[idx]
        structures = [s for s in prototype["structures"]
                      if mapping_prototype_era(s["era_index"]) == idx]
        structures += [s for s in NEW_STRUCTURES if s["canonical_era"] == idx]
        eras.append({
            **era,
            "units": units,
            "structures": structures,
            "abilities": ABILITIES_BY_ERA.get(idx, []),
            "power_band": power_band(idx),
            "status": ("prototype_anchor" if era["prototype_index"] is not None
                       else "future_candidate"),
        })
    return {
        "status": "candidate_design",
        "about": "The ten-era design ladder. Existing units are anchored to their prototype stats and marked for rebalance; new units are candidates inside a stated power band. This block is not implemented.",
        "eras": eras,
        "migration": {
            "warning": "Do not apply this while the prototype acceptance suite is running. Inserting eras changes every unit era_index and every test that assumes five eras.",
            "steps": [
                "Freeze the prototype data as a named baseline.",
                "Insert Gunpowder at canonical 4 and shift Industrial from prototype 3 to canonical 5.",
                "Map Futuristic from prototype 4 to canonical 10.",
                "Reorder game/data/ages.json and update every units.json era_index in one commit.",
                "Update tests/balance_check.py (five eras -> ten) and the AI roster.",
                "Re-run the simulator on the canonical roster before shipping any number.",
            ],
        },
    }


def mapping_prototype_era(prototype_index: int) -> int:
    return {0: 1, 1: 2, 2: 3, 3: 5, 4: 10}[prototype_index]


def power_band(canonical_era: int) -> dict:
    bands = {
        1: {"cost": [18, 32], "health": [50, 100], "dps": [7, 14]},
        2: {"cost": [40, 65], "health": [75, 215], "dps": [8, 18]},
        3: {"cost": [55, 145], "health": [90, 320], "dps": [9, 26]},
        4: {"cost": [90, 165], "health": [110, 360], "dps": [16, 31]},
        5: {"cost": [95, 175], "health": [130, 430], "dps": [18, 36]},
        6: {"cost": [150, 275], "health": [180, 560], "dps": [24, 48]},
        7: {"cost": [200, 350], "health": [200, 680], "dps": [30, 60]},
        8: {"cost": [260, 450], "health": [220, 900], "dps": [38, 78]},
        9: {"cost": [340, 570], "health": [300, 1100], "dps": [48, 95]},
        10: {"cost": [380, 680], "health": [400, 1400], "dps": [60, 120]},
    }
    return bands[canonical_era]


def validate(report: dict) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    canonical = report["canonical"]
    ids = set()
    for era in canonical["eras"]:
        idx = era["canonical_index"]
        if not era["units"]:
            errors.append(f"era {idx} has no units")
        for unit in era["units"]:
            uid = unit["id"]
            if uid in ids:
                errors.append(f"duplicate unit id {uid}")
            ids.add(uid)
            if unit.get("attack_type") not in (
                "cut", "pierce", "impact", "ballistic", "blast", "energy"
            ):
                errors.append(f"{uid}: bad attack_type")
            if unit.get("armor_class") not in (
                "light", "medium", "heavy", "shield", "structure"
            ):
                errors.append(f"{uid}: bad armor_class")
            for field in ("cost", "health", "attack_interval"):
                if float(unit.get(field, 0)) <= 0:
                    errors.append(f"{uid}: {field} must be positive")
            art = unit.get("art", {})
            if str(unit.get("canonical_era")) in ("4", "5", "6", "7", "8", "9", "10"):
                if art.get("beard") is True:
                    errors.append(f"{uid}: beard is not allowed after the medieval age")
            if unit.get("balance_status") == "candidate_unvalidated":
                band = power_band(int(unit["canonical_era"]))
                if not (band["cost"][0] <= float(unit["cost"]) <= band["cost"][1]):
                    warnings.append(f"{uid}: cost {unit['cost']} outside {band['cost']}")
                if not (band["health"][0] <= float(unit["health"]) <= band["health"][1]):
                    warnings.append(f"{uid}: health {unit['health']} outside {band['health']}")
                if float(unit.get("damage", 0)) > 0 and not (
                    band["dps"][0] <= float(unit.get("dps", 0)) <= band["dps"][1]
                ):
                    warnings.append(
                        f"{uid}: dps {unit.get('dps')} outside {band['dps']} "
                        "(tank/siege/support roles may sit below the band)"
                    )
    for era in report["prototype"]["eras"]:
        if era["index"] not in range(5):
            errors.append(f"prototype era index {era['index']} outside 0..4")
    return errors, warnings


def _validation(report: dict) -> dict:
    errors, warnings = validate(report)
    return {
        "errors": errors,
        "warnings": warnings,
        "status": "PASS" if not errors else "FAIL",
        "warning_note": "Warnings are candidate stat bands, not defects. Tanks, siege and support units may sit below the damage band by design; the canonical block has not been simulated.",
    }


def main() -> int:
    report = {
        "schema": 1,
        "kind": "age_evolution_roster_specifications",
        "generated_by": "research/opencode/tools/build_roster.py",
        "source_of_truth": "game/data/*.json and units/specs/*.json for the prototype block; design tables in this tool for the canonical block",
        "candidate_data_changes": CANDIDATE_CHANGES,
        "constraints": {
            "preserve": [
                "the five prototype era indices 0..4",
                "the twelve existing unit ids and their shipped stats",
                "the era-scaled beard rule (stone 3, classical 2, medieval 1, none after)",
                "blue disc / orange diamond plus ground ring team identity",
                "AE Heavy Ink: one contour, two-step cel shading, side view, right-facing source",
            ],
            "do_not": [
                "generate graphical assets from this file",
                "change game/data automatically",
                "claim canonical stats are balanced before a simulation run",
            ],
        },
        "prototype": prototype_block(),
        "canonical": canonical_block(),
    }
    report["validation"] = _validation(report)
    errors = report["validation"]["errors"]
    OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "out": str(OUT),
        "prototype_units": len(report["prototype"]["units"]),
        "canonical_eras": len(report["canonical"]["eras"]),
        "canonical_units": sum(len(e["units"]) for e in report["canonical"]["eras"]),
        "validation": report["validation"],
    }, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
