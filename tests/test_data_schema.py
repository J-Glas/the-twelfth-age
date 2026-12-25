"""Structural schema checks for every canonical game/data JSON file."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "game" / "data"


def load(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def rows(document: dict, key: str) -> list[dict]:
    value = document.get(key)
    if not isinstance(value, list) or not value:
        raise AssertionError(f"{key} must be a non-empty array")
    return value


def unique_ids(items: list[dict]) -> dict[str, dict]:
    result = {}
    for item in items:
        ident = item.get("id")
        if not isinstance(ident, str) or not ident:
            raise AssertionError(f"row has no non-empty string id: {item!r}")
        if ident in result:
            raise AssertionError(f"duplicate id: {ident}")
        result[ident] = item
    return result


def positive(item: dict, key: str) -> None:
    value = item.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        raise AssertionError(f"{item.get('id')}.{key} must be positive, got {value!r}")


class DataSchemaTests(unittest.TestCase):
    def test_every_json_file_parses_to_an_object(self) -> None:
        files = sorted(DATA.rglob("*.json"))
        self.assertGreaterEqual(len(files), 10)
        for path in files:
            with self.subTest(path=path.relative_to(ROOT)):
                value = json.loads(path.read_text(encoding="utf-8"))
                self.assertIsInstance(value, dict)

    def test_eras_units_turrets_and_specials_have_unique_ids(self) -> None:
        for name, key in (("ages.json", "eras"), ("units.json", "units"),
                          ("structures.json", "structures"), ("specials.json", "specials")):
            with self.subTest(file=name):
                unique_ids(rows(load(name), key))

    def test_era_references_resolve_and_match_era_index(self) -> None:
        eras = unique_ids(rows(load("ages.json"), "eras"))
        units = unique_ids(rows(load("units.json"), "units"))
        turrets = unique_ids(rows(load("structures.json"), "structures"))
        specials = unique_ids(rows(load("specials.json"), "specials"))
        for era in eras.values():
            index = era.get("index")
            self.assertIsInstance(index, int)
            self.assertEqual(len(era.get("units", [])), 3)
            self.assertEqual(len(era.get("turrets", [])), 3)
            self.assertIn(era.get("turret"), era.get("turrets", []))
            for unit_id in era.get("units", []):
                self.assertIn(unit_id, units)
                self.assertEqual(units[unit_id].get("era_index"), index)
            for turret_id in era.get("turrets", []):
                self.assertIn(turret_id, turrets)
                self.assertEqual(turrets[turret_id].get("era_index"), index)
            self.assertIn(era.get("special"), specials)
            self.assertEqual(specials[era["special"]].get("era_index"), index)
            positive(era, "base_health")
            positive(era, "supply_per_second")

    def test_combat_rows_have_positive_required_numbers(self) -> None:
        for name, key in (("units.json", "units"), ("structures.json", "structures")):
            for item in rows(load(name), key):
                for field in ("cost", "health", "damage", "attack_range", "attack_interval"):
                    with self.subTest(id=item.get("id"), field=field):
                        positive(item, field)
        for item in rows(load("specials.json"), "specials"):
            for field in ("cost", "cooldown", "damage", "radius", "strikes"):
                with self.subTest(id=item.get("id"), field=field):
                    positive(item, field)

    def test_balance_required_sections_and_default_tier(self) -> None:
        balance = load("balance.json")
        for key in ("economy", "match", "battlefield", "difficulty"):
            self.assertIsInstance(balance.get(key), dict, key)
        positive(balance["match"], "time_limit_seconds")
        positive(balance["match"], "fixed_timestep_hz")
        tiers = unique_ids(rows(balance["difficulty"], "tiers"))
        self.assertIn(balance["difficulty"].get("default"), tiers)


if __name__ == "__main__":
    unittest.main(verbosity=2)
