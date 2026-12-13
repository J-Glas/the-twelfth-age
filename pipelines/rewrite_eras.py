"""Rewrite the project's data set for the three locked prototype eras.

The creative spec fixes three eras with three roles each (docs/GAME_DESIGN_SPEC.md §2). The
project shipped five demographically-named ages with ten units spread across them, so the
roster, the eras, the turrets, the visual rows, the palettes and the props all have to be
re-keyed at once. Doing that by hand across six JSON files is how a data set drifts.

Two things are deliberate here and worth reading before changing this script:

1. `art` aliases. A new era id needs plates, palettes, props, base art and turret art, and
   those files are named after the ages that existed. Every new unit therefore carries an
   `art` field naming the delivered sheet it uses until milestone M4 delivers era-specific
   sheets, and `scripts/art_library.gd` carries the same alias table for the era-keyed art.
   An alias is an honest placeholder with a declared source; a missing file is a blank
   field, and a blank field is the slop the spec forbids.

2. Roles, not names. Each era holds exactly one melee, one ranged and one siege row, which
   is the matrix the spec fixes, and the counters are expressed in the data the combat model
   already reads (attack_type against armor_class).

Usage:
    tools/venv/Scripts/python.exe pipelines/rewrite_eras.py [--check]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "game" / "data"

## The era table. `art` is the delivered age whose assets this era borrows until M4.
ERAS = [
    {
        "id": "mythic_dawn",
        "index": 0,
        "name": "Mythic Dawn",
        "art": "classical",
        "advance_experience": 0,
        "base_health": 6000,
        "supply_per_second": 5.5,
        "turret": "olympus_ballista",
        "turrets": ["olympus_ballista", "temple_talon", "aegis_shrine"],
        "special": "wrath_of_the_sky",
        "blurb": "Gods on the ridge, bronze in the dust.",
    },
    {
        "id": "arcane_empire",
        "index": 1,
        "name": "Arcane Empire",
        "art": "medieval",
        "advance_experience": 90,
        "base_health": 8400,
        "supply_per_second": 7.0,
        "turret": "sunfire_obelisk",
        "turrets": ["sunfire_obelisk", "mana_spire", "ward_bastion"],
        "special": "solar_cataclysm",
        "blurb": "Alchemy on the walls, fire in the vaults.",
    },
    {
        "id": "orbital",
        "index": 2,
        "name": "Orbital Sci-Fi",
        "art": "futuristic",
        "advance_experience": 320,
        "base_health": 11600,
        "supply_per_second": 9.0,
        "turret": "ion_pod",
        "turrets": ["ion_pod", "lance_array", "nova_siege"],
        "special": "orbital_strike",
        "blurb": "A ship in low orbit, and no sky left to argue with.",
    },
]

## The roster: three roles per era, in the order the bar sells them.
UNITS = [
    # era 0 - Mythic Dawn
    dict(id="mythic_hoplite", name="Temple Guard", era_index=0, role="melee", art="mythic_melee",
         cost=22, health=112, damage=16, attack_type="pierce", armor_class="bronze",
         attack_range=10, attack_interval=1.15, move_speed=52, projectile=False,
         projectile_speed=0, splash_radius=0, bounty=9,
         blurb="Bronze and a shield wall. Holds a lane while the archers work."),
    dict(id="mythic_sun_archer", name="Sun Archer", era_index=0, role="ranged", art="mythic_ranged",
         cost=34, health=68, damage=11, attack_type="fire", armor_class="cloth",
         preferred_target="cloth",
         attack_range=158, attack_interval=1.55, move_speed=54,
         kite_radius=70, base_followup_multiplier=1.5, projectile=True,
         projectile_speed=420, splash_radius=0, bounty=13,
         blurb="Shoots past the front line to hunt cloth targets, wounded first. Backs away from threats. Every second uninterrupted shot at a base deals bonus damage."),
    dict(id="mythic_minotaur", name="Minotaur", era_index=0, role="siege", art="mythic_siege",
         cost=64, health=215, damage=27, attack_type="blunt", armor_class="hide",
         attack_range=42, attack_interval=1.95, move_speed=39, projectile=False,
         projectile_speed=0, splash_radius=46, bounty=20,
         blurb="Slow, enormous, and it breaks formations rather than fighting them."),
    # era 1 - Arcane Empire
    dict(id="arcane_paladin", name="Aegis Paladin", era_index=1, role="melee", art="arcane_melee",
         cost=58, health=186, damage=23, attack_type="slash", armor_class="plate",
         attack_range=10, attack_interval=1.30, move_speed=50, projectile=False,
         projectile_speed=0, splash_radius=0, bounty=22,
         blurb="Plate, oath and a warded shield. The line that does not move."),
    dict(id="arcane_alchemist", name="Arcane Alchemist", era_index=1, role="ranged", art="arcane_ranged",
         cost=76, health=104, damage=21, attack_type="fire", armor_class="cloth",
         attack_range=176, attack_interval=1.85, move_speed=46, projectile=True,
         projectile_speed=360, splash_radius=42, bounty=28,
         blurb="Throws something that bursts. Punishes a packed lane, hates a spread one."),
    dict(id="arcane_automaton", name="War Automaton", era_index=1, role="siege", art="arcane_siege",
         cost=120, health=332, damage=33, attack_type="blunt", armor_class="plate",
         attack_range=14, attack_interval=1.65, move_speed=36, projectile=False,
         projectile_speed=0, splash_radius=0, bounty=40,
         blurb="A siege engine with a sword arm. Walks into fire and keeps walking."),
    # era 2 - Orbital Age
    dict(id="orbital_blade", name="Plasma Blade Trooper", era_index=2, role="melee", art="orbital_melee",
         cost=108, health=244, damage=31, attack_type="energy", armor_class="shielded",
         attack_range=12, attack_interval=1.05, move_speed=66, projectile=False,
         projectile_speed=0, splash_radius=0, bounty=34,
         blurb="Closes the distance faster than anything on the field. Dies to reach."),
    dict(id="orbital_railgun", name="Railgun Marksman", era_index=2, role="ranged", art="orbital_ranged",
         cost=136, health=148, damage=37, attack_type="energy", armor_class="shielded",
         attack_range=250, attack_interval=2.05, move_speed=44, projectile=True,
         projectile_speed=900, splash_radius=0, bounty=44,
         blurb="One shot, one hole, from further away than anything that can answer it."),
    dict(id="orbital_colossus", name="Cyber-Colossus", era_index=2, role="siege", art="orbital_siege",
         cost=196, health=430, damage=48, attack_type="energy", armor_class="plate",
         attack_range=18, attack_interval=1.75, move_speed=30, projectile=False,
         projectile_speed=0, splash_radius=62, bounty=60,
         blurb="A building that walks. The answer to a wall, and to a queue of anything else."),
]

## Three turrets per era (issue #170): a cheap fast one, the balanced default
## named by the era's `turret` field, and a heavy slow one. `turrets` in ages.json
## lists exactly these three ids per era, with the default first today - but the
## contract is the `turret` field, not list position (see GameData.turret_for_era).
TURRETS = [
    dict(id="olympus_ballista", name="Olympus Ballista", short_name="Ballista",
         era_index=0, kind="turret", art_era="classical",
         cost=74, health=190, damage=12,
         attack_type="pierce", armor_class="bronze",
         attack_range=155, attack_interval=1.45,
         projectile_speed=430, blurb="A siege engine mounted on a temple step."),
    dict(id="temple_talon", name="Temple Talon", short_name="Talon",
         era_index=0, kind="turret", art_era="classical",
         cost=55, health=120, damage=7,
         attack_type="pierce", armor_class="bronze",
         attack_range=150, attack_interval=0.9,
         projectile_speed=520,
         blurb="A light bronze thrower. Cheap, fast, and breaks long before a ballista does."),
    dict(id="aegis_shrine", name="Aegis Shrine", short_name="Shrine",
         era_index=0, kind="turret", art_era="classical",
         cost=110, health=340, damage=20,
         attack_type="pierce", armor_class="bronze",
         attack_range=165, attack_interval=2.2,
         projectile_speed=400, blurb="A shrine of warded bronze. Slow to loose, hard to pull down."),
    dict(id="sunfire_obelisk", name="Sunfire Obelisk", short_name="Obelisk",
         era_index=1, kind="turret", art_era="medieval",
         cost=132, health=280, damage=20,
         attack_type="fire", armor_class="plate",
         attack_range=168, attack_interval=1.6,
         projectile_speed=380, blurb="A standing stone that answers with light."),
    dict(id="mana_spire", name="Mana Spire", short_name="Spire",
         era_index=1, kind="turret", art_era="medieval",
         cost=95, health=180, damage=12,
         attack_type="fire", armor_class="plate",
         attack_range=160, attack_interval=0.95,
         projectile_speed=460, blurb="An alchemist's spike that spends mana fast and hits often."),
    dict(id="ward_bastion", name="Ward Bastion", short_name="Bastion",
         era_index=1, kind="turret", art_era="medieval",
         cost=185, health=460, damage=34,
         attack_type="fire", armor_class="plate",
         attack_range=175, attack_interval=2.4,
         projectile_speed=360, blurb="A warded bastion that trades speed for a wall of fire."),
    dict(id="ion_pod", name="Ion Defense Pod", short_name="Ion Pod",
         era_index=2, kind="turret", art_era="futuristic",
         cost=210, health=380, damage=31,
         attack_type="energy", armor_class="shielded",
         attack_range=215, attack_interval=1.2,
         projectile_speed=820, blurb="Point defence with a targeting solution and no patience."),
    dict(id="lance_array", name="Lance Array", short_name="Lance",
         era_index=2, kind="turret", art_era="futuristic",
         cost=150, health=260, damage=20,
         attack_type="energy", armor_class="shielded",
         attack_range=205, attack_interval=0.85,
         projectile_speed=900, blurb="A rapid lance battery. It kills fast and dies faster."),
    dict(id="nova_siege", name="Nova Siege Lance", short_name="Nova",
         era_index=2, kind="turret", art_era="futuristic",
         cost=290, health=620, damage=52,
         attack_type="energy", armor_class="shielded",
         attack_range=230, attack_interval=2.6,
         projectile_speed=760,
         blurb="A siege lance with a ship's reactor behind it. Slow, enormous, final."),
]

## The era specials: one active ability per era, on a cooldown, with a cost in gold.
SPECIALS = [
    dict(id="wrath_of_the_sky", name="Wrath of the Sky", era_index=0, cost=120, cooldown=32.0,
         damage=95.0, radius=170.0, strikes=3, kind="barrage", fx_colour="#ffe98a", sound="special",
         blurb="Three strikes of lightning down the enemy lane."),
    dict(id="solar_cataclysm", name="Solar Cataclysm", era_index=1, cost=180, cooldown=38.0,
         damage=150.0, radius=190.0, strikes=2, kind="beam", fx_colour="#ffb14a", sound="special",
         blurb="A focused beam that sweeps the enemy half of the field."),
    dict(id="orbital_strike", name="Orbital Strike", era_index=2, cost=260, cooldown=44.0,
         damage=240.0, radius=210.0, strikes=2, kind="orbital", fx_colour="#7fe3ff", sound="special",
         blurb="A satellite laser, then the EMP that follows it."),
]


def era_row(era: dict) -> dict:
    return {
        "id": era["id"],
        "index": era["index"],
        "name": era["name"],
        "advance_experience": era["advance_experience"],
        "base_health": era["base_health"],
        "supply_per_second": era["supply_per_second"],
        "units": [u["id"] for u in UNITS if u["era_index"] == era["index"]],
        "turret": era["turret"],
        "turrets": list(era["turrets"]),
        "special": era["special"],
        "blurb": era["blurb"],
    }


def write(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def rekey(path: Path, aliases: dict[str, str]) -> None:
    """Keep only the eras that still exist, under the new ids, in the new order."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    eras = payload.get("eras", {})
    rebuilt = {}
    for era in ERAS:
        source = aliases.get(era["id"], era["id"])
        if source in eras:
            rebuilt[era["id"]] = eras[source]
        elif era["id"] in eras:
            rebuilt[era["id"]] = eras[era["id"]]
    payload["eras"] = rebuilt
    write(path, payload)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify only")
    args = parser.parse_args()
    if args.check:
        print("rewrite_eras has no staged form; run it without --check", file=sys.stderr)
        return 1

    aliases = {era["id"]: era["art"] for era in ERAS}

    # Refuse to emit an era without exactly three turret choices whose default
    # (`turret`) is one of them: that schema is the issue #170 contract every
    # reader (bar, Q/AI default, guides) relies on, and silently dropping back
    # to one turret per era is how this generator used to erase it.
    for era in ERAS:
        if len(era.get("turrets", [])) != 3 or era.get("turret") not in era.get("turrets", []):
            print(f"era {era['id']} must declare exactly 3 turrets including its default",
                  file=sys.stderr)
            return 1

    ages = json.loads((DATA / "ages.json").read_text(encoding="utf-8"))
    ages["eras"] = [era_row(era) for era in ERAS]
    ages["_about"] = (
        "The three prototype eras (docs/GAME_DESIGN_SPEC.md §2), generated by "
        "pipelines/rewrite_eras.py. Each era names its own roster of exactly 3 units, its 3 "
        "turret choices (`turrets`; `turret` names the balanced default of the three, kept "
        "for readers that buy without choosing) and its era special, so the ladder, the bar "
        "and the ability all read from one table. `art` on a unit and `art_era` on a turret "
        "name the delivered age whose sheets they use until era-specific art exists; that "
        "alias is a declared placeholder, not a missing file."
    )
    write(DATA / "ages.json", ages)

    units = json.loads((DATA / "units.json").read_text(encoding="utf-8"))
    rebuilt_units = []
    for row in UNITS:
        row = dict(row)
        row.setdefault("faces", "right")
        order = ["id", "name", "era_index", "role", "faces", "art", "cost", "health", "damage",
                 "attack_type", "armor_class", "preferred_target", "attack_range",
                 "attack_interval", "move_speed", "kite_radius", "base_followup_multiplier",
                 "projectile", "projectile_speed", "splash_radius", "bounty", "blurb"]
        rebuilt_units.append({key: row[key] for key in order if key in row})
    units["units"] = rebuilt_units
    units["_about"] = (
        "The prototype roster: three roles in each of three eras (docs/GAME_DESIGN_SPEC.md §2). "
        "`faces` is the direction the delivered sheet looks (M1); `art` names the delivered "
        "sheet a unit borrows until era-specific art ships in M4 - a declared placeholder, so no "
        "unit renders as a blank or a polygon."
    )
    write(DATA / "units.json", units)

    structures = json.loads((DATA / "structures.json").read_text(encoding="utf-8"))
    structures["structures"] = TURRETS
    structures["_about"] = (
        "Three turrets per era (issue #170): each era offers exactly 3 turret choices, a "
        "cheap fast one, the balanced default named by the era's `turret` in ages.json, and "
        "a heavy slow one. `art_era` names the delivered age whose turret art each one draws "
        "with until M4 ships era-specific art. `short_name` is the compact HUD label; the "
        "full `name` stays in the tooltip."
    )
    write(DATA / "structures.json", structures)

    specials = {"_about": (
        "One active era special per era (docs/GAME_DESIGN_SPEC.md §2): a cost in gold, a "
        "cooldown in seconds, and a strike pattern. The battle applies them through the same "
        "damage path as a projectile, so a special can never invent damage the combat model "
        "does not already resolve."), "specials": SPECIALS}
    write(DATA / "specials.json", specials)

    for name in ("visuals", "palette", "props"):
        rekey(DATA / f"{name}.json", aliases)

    print("eras:", ", ".join(era["id"] for era in ERAS))
    print("units:", len(UNITS), "turrets:", len(TURRETS), "specials:", len(SPECIALS))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
