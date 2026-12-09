"""Load the shipped game data and overlay declared design profiles."""

from __future__ import annotations

import json
from pathlib import Path

from .model import Era, GameData, Structure, Unit
from .profiles import STRUCTURE_PROFILES, UNIT_PROFILES


def find_repo_root(start: Path | None = None) -> Path:
    """Find the clone root by walking up until ``game/data/balance.json`` exists."""
    here = (start or Path(__file__)).resolve()
    for candidate in [here, *here.parents]:
        if (candidate / "game" / "data" / "balance.json").is_file():
            return candidate
    raise FileNotFoundError(
        "could not find game/data/balance.json above "
        f"{here}; pass --data-dir explicitly"
    )


def _read_json(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"missing data file: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _number(row: dict, key: str, default: float) -> float:
    value = row.get(key, default)
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def load_game_data(data_dir: str | Path | None = None) -> GameData:
    """Load ``balance.json``, ``ages.json``, ``units.json`` and ``structures.json``.

    Extended fields are read when present; otherwise the declared profile is used. This
    keeps the loader usable for both the shipped data and a future schema.
    """
    if data_dir is None:
        root = find_repo_root()
        data_path = root / "game" / "data"
    else:
        data_path = Path(data_dir)
        if data_path.name != "data" and (data_path / "game" / "data").is_dir():
            data_path = data_path / "game" / "data"

    balance = _read_json(data_path / "balance.json")
    ages = _read_json(data_path / "ages.json")
    units_raw = _read_json(data_path / "units.json")
    structures_raw = _read_json(data_path / "structures.json")

    units: dict[str, Unit] = {}
    for row in units_raw.get("units", []):
        unit_id = str(row["id"])
        attack_type, armor_class, tier = UNIT_PROFILES.get(
            unit_id, (str(row.get("attack_type", "cut")), str(row.get("armor_class", "light")), 1)
        )
        units[unit_id] = Unit(
            id=unit_id,
            name=str(row.get("name", unit_id)),
            era_index=int(row.get("era_index", 0)),
            role=str(row.get("role", "melee")),
            cost=_number(row, "cost", 1),
            health=_number(row, "health", 1),
            damage=_number(row, "damage", 1),
            attack_range=_number(row, "attack_range", 6),
            attack_interval=_number(row, "attack_interval", 1.0),
            move_speed=_number(row, "move_speed", 50),
            projectile=bool(row.get("projectile", False)),
            projectile_speed=_number(row, "projectile_speed", 0),
            splash_radius=_number(row, "splash_radius", 0),
            bounty=_number(row, "bounty", 0),
            armor_class=str(row.get("armor_class", armor_class)),
            attack_type=str(row.get("attack_type", attack_type)),
            tier=int(row.get("tier", tier)),
            upkeep=_number(row, "upkeep", 0),
            structure_multiplier=_number(row, "structure_multiplier", 1.0),
            prefer_structure=bool(row.get("prefer_structure", False)),
            population_cost=int(row.get("population_cost", 1)),
            build_time=_number(row, "build_time", 0),
            blurb=str(row.get("blurb", "")),
        )

    eras: list[Era] = []
    for row in ages.get("eras", []):
        eras.append(
            Era(
                id=str(row["id"]),
                index=int(row["index"]),
                name=str(row["name"]),
                advance_cost=_number(row, "advance_cost", 0),
                advance_experience=_number(row, "advance_experience", 0),
                base_health=_number(row, "base_health", 1500),
                supply_per_second=_number(row, "supply_per_second", 5),
                units=tuple(row.get("units", [])),
                turret=str(row.get("turret", "")),
                blurb=str(row.get("blurb", "")),
            )
        )
    eras.sort(key=lambda e: e.index)

    structures: dict[str, Structure] = {}
    for row in structures_raw.get("structures", []):
        structure_id = str(row["id"])
        structures[structure_id] = Structure(
            id=structure_id,
            name=str(row.get("name", structure_id)),
            era_index=int(row.get("era_index", 0)),
            kind=str(row.get("kind", "turret")),
            cost=_number(row, "cost", 1),
            health=_number(row, "health", 1),
            damage=_number(row, "damage", 1),
            attack_range=_number(row, "attack_range", 100),
            attack_interval=_number(row, "attack_interval", 1.5),
            projectile_speed=_number(row, "projectile_speed", 400),
            armor_class=str(row.get("armor_class", "structure")),
            attack_type=str(row.get("attack_type", STRUCTURE_PROFILES.get(structure_id, "pierce"))),
            population_cost=int(row.get("population_cost", 1)),
            blurb=str(row.get("blurb", "")),
        )

    manifest_path = data_path.parent / "assets" / "units" / "units_manifest.json"
    manifest = _read_json(manifest_path) if manifest_path.is_file() else {}

    return GameData(
        units=units,
        eras=eras,
        structures=structures,
        balance=balance,
        manifest=manifest,
        source_dir=str(data_path),
    )


def with_extended_units(data: GameData) -> GameData:
    """Return a copy with the candidate siege/support rows added.

    The shipped 12-unit roster is left untouched; this copy is what a future-roster
    scenario loads. Adding a row is the same operation the production format expects.
    """
    from dataclasses import replace

    from .profiles import EXTENDED_UNITS

    units = dict(data.units)
    for unit_id, row in EXTENDED_UNITS.items():
        units[unit_id] = Unit(
            id=unit_id,
            name=str(row.get("name", unit_id)),
            era_index=int(row["era_index"]),
            role=str(row.get("role", "siege")),
            cost=float(row["cost"]),
            health=float(row["health"]),
            damage=float(row["damage"]),
            attack_range=float(row["attack_range"]),
            attack_interval=float(row["attack_interval"]),
            move_speed=float(row["move_speed"]),
            projectile=bool(row.get("projectile", False)),
            projectile_speed=float(row.get("projectile_speed", 0)),
            splash_radius=float(row.get("splash_radius", 0)),
            bounty=float(row.get("bounty", 0)),
            armor_class=str(row.get("armor_class", "light")),
            attack_type=str(row.get("attack_type", "blast")),
            tier=int(row.get("tier", 3)),
            upkeep=float(row.get("upkeep", 0)),
            structure_multiplier=float(row.get("structure_multiplier", 1.0)),
            prefer_structure=bool(row.get("prefer_structure", False)),
            population_cost=int(row.get("population_cost", 1)),
            build_time=float(row.get("build_time", 0)),
            blurb=str(row.get("blurb", "")),
        )
    return replace(data, units=units)


def with_candidate_balance(data: GameData) -> GameData:
    """Apply the two data changes the balance report recommends.

    * The club is a blunt weapon: map it to ``impact`` so the first armour unit has an
      early answer (the club is weak against light armour, strong against shields).
    * The bronze spearman is the strongest mono unit measured; +7 cost, -3 damage.

    These are candidate values, not final. Keeping them in one function makes the
    experiment reproducible and makes the integration task a two-line diff.
    """
    from dataclasses import replace

    units = dict(data.units)
    club = units.get("prehistoric_melee")
    if club is not None:
        units["prehistoric_melee"] = replace(club, attack_type="impact")
    spear = units.get("classical_spearman")
    if spear is not None:
        units["classical_spearman"] = replace(spear, cost=52.0, damage=16.0)
    return replace(data, units=units)


def data_fingerprint(data: GameData) -> dict[str, object]:
    """A compact, stable description of the input data for result provenance."""
    import hashlib

    payload = {
        "units": [
            {
                "id": u.id,
                "era": u.era_index,
                "cost": u.cost,
                "health": u.health,
                "damage": u.damage,
                "range": u.attack_range,
                "interval": u.attack_interval,
                "speed": u.move_speed,
                "projectile": u.projectile,
                "splash": u.splash_radius,
                "armor": u.armor_class,
                "attack": u.attack_type,
            }
            for u in sorted(data.units.values(), key=lambda x: x.id)
        ],
        "eras": [
            {
                "id": e.id,
                "cost": e.advance_cost,
                "xp": e.advance_experience,
                "base": e.base_health,
                "rate": e.supply_per_second,
            }
            for e in data.eras
        ],
        "balance": data.balance,
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {
        "sha256": hashlib.sha256(blob).hexdigest(),
        "units": len(data.units),
        "eras": len(data.eras),
        "source": data.source_dir,
    }
