#!/usr/bin/env python3
"""Regression lock for era advance (issue #170 behaviour, task-370 seeds run).

Two halves, both about the same rule -- advancing an era replaces the roster:

* Data (no engine needed): every era in ``game/data/ages.json`` fields exactly
  its own 4 units (one per declared role) and exactly its 3 turret choices,
  the primary turret is the first choice, rosters/turrets are disjoint across
  eras, and every named unit/turret exists in ``units.json`` /
  ``structures.json`` filed under that era.
* Behaviour (engine needed, skipped -- not passed -- without one): the
  headless ``game/tests/era_roster.gd`` suite plays through all twelve eras
  plus the enemy-advance mirror and asserts that earlier-era field units and
  queued orders are cleared on BOTH sides (refunded), built turrets stay
  standing, and the new era is trainable immediately. This test runs that
  suite and pins its PASS verdict and its headline labels, so the behaviour
  cannot quietly stop being exercised.

Run:
    python3 tests/test_era_advance_regression.py
    python3 -m unittest tests.test_era_advance_regression
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "game" / "data"
PINNED_GODOT = ROOT / "tools" / "godot" / "Godot_v4.7.2-stable_win64_console.exe"

# Floor, not an exact count: era_roster.gd currently makes 133 checks. Dropping
# below the floor means coverage was removed; adding checks stays green.
ERA_ROSTER_MIN_CHECKS = 133
# Labels era_roster.gd prints for the three behaviours this lock exists for.
ERA_ROSTER_LABELS = (
    "no earlier-era unit remains on the field on either side",
    "built turrets stay standing",
    "trainable set is exactly its era's 4 units",
)


def load(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def find_godot() -> str | None:
    env = os.environ.get("GODOT")
    if env and Path(env).is_file():
        return env
    if PINNED_GODOT.is_file():
        return str(PINNED_GODOT)
    return shutil.which("godot") or shutil.which("godot4")


def run_godot(engine: str, *args: str, timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run(
        [engine, "--path", "game", *args], cwd=ROOT, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


class EraAdvanceDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ages = load("ages.json").get("eras", [])
        cls.units = {row["id"]: row for row in load("units.json").get("units", [])}
        cls.structures = {
            row["id"]: row for row in load("structures.json").get("structures", [])
        }
        balance = load("balance.json")
        cls.roles = sorted(
            key
            for key in balance.get("recruitment", {}).get("role_labels", {})
            if not key.startswith("_")
        )

    def test_twelve_eras_in_order(self) -> None:
        self.assertEqual(len(self.ages), 12)
        self.assertEqual([era.get("index") for era in self.ages],
                         list(range(len(self.ages))))

    def test_each_era_fields_exactly_four_units_and_three_turrets(self) -> None:
        # Crunch 2026-12-16: four units per era; turret choices remain three.
        for era in self.ages:
            with self.subTest(era=era.get("id")):
                self.assertEqual(len(era.get("units", [])), 4, era.get("units"))
                self.assertEqual(len(era.get("turrets", [])), 3, era.get("turrets"))
                self.assertEqual(era.get("turret"), era["turrets"][0])
                self.assertEqual(len(set(era["units"])), 4)
                self.assertEqual(len(set(era["turrets"])), 3)

    def test_rosters_and_turrets_are_disjoint_across_eras(self) -> None:
        seen_units: set[str] = set()
        seen_turrets: set[str] = set()
        for era in self.ages:
            self.assertTrue(seen_units.isdisjoint(era["units"]), era["units"])
            self.assertTrue(seen_turrets.isdisjoint(era["turrets"]), era["turrets"])
            seen_units.update(era["units"])
            seen_turrets.update(era["turrets"])
        # The twelve eras together are the whole shipped roster: nothing extra,
        # nothing stranded in an era no ladder rung offers.
        self.assertEqual(seen_units, set(self.units))
        # Crunch 2026-12-16: four units per era; turret choices remain three.
        self.assertEqual(len(self.units), 4 * len(self.ages))
        self.assertEqual(seen_turrets, set(self.structures))
        self.assertEqual(len(self.structures), 3 * len(self.ages))
        self.assertTrue(seen_turrets.issubset(set(self.structures)))

    def test_every_unit_and_turret_is_filed_under_its_era(self) -> None:
        for era in self.ages:
            index = era["index"]
            for unit_id in era["units"]:
                with self.subTest(unit=unit_id):
                    self.assertIn(unit_id, self.units)
                    self.assertEqual(self.units[unit_id].get("era_index"), index)
            for turret_id in era["turrets"]:
                with self.subTest(turret=turret_id):
                    self.assertIn(turret_id, self.structures)
                    row = self.structures[turret_id]
                    self.assertEqual(row.get("kind"), "turret")
                    self.assertEqual(row.get("era_index"), index)

    def test_each_era_fields_one_unit_per_declared_role(self) -> None:
        # Crunch 2026-12-16: four units per era; turret choices remain three.
        self.assertEqual(len(self.roles), 4, self.roles)
        for era in self.ages:
            with self.subTest(era=era.get("id")):
                roles = sorted(self.units[u]["role"] for u in era["units"])
                self.assertEqual(roles, self.roles)

    def test_advance_prices_climb_the_ladder(self) -> None:
        prices = [era.get("advance_experience") for era in self.ages]
        self.assertEqual(prices[0], 0)
        self.assertTrue(all(b > a for a, b in zip(prices, prices[1:])), prices)


class EraAdvanceBehaviourTest(unittest.TestCase):
    def test_era_roster_suite_locks_advance_behaviour(self) -> None:
        godot = find_godot()
        if godot is None:
            self.skipTest(
                "no Godot binary (GODOT env, pinned exe, or godot/godot4 on PATH); "
                "era_roster.gd is the Windows-runner half of this lock"
            )
        # A fresh checkout has no import cache or global script-class cache;
        # import once first so the suite below can load its scripts/resources.
        import_proc = run_godot(godot, "--headless", "--import", timeout=300)
        import_output = (import_proc.stdout or "") + (import_proc.stderr or "")
        self.assertEqual(import_proc.returncode, 0, import_output[-2000:])
        proc = run_godot(
            godot, "--headless", "--script", "res://tests/era_roster.gd", timeout=300
        )
        output = proc.stdout + proc.stderr
        summaries = [
            json.loads(line)
            for line in output.splitlines()
            if line.strip().startswith('{"checks"')
        ]
        self.assertEqual(proc.returncode, 0, output[-2000:])
        self.assertTrue(summaries, output[-2000:])
        summary = summaries[-1]
        self.assertEqual(summary.get("suite"), "era_roster")
        self.assertEqual(summary.get("status"), "PASS", summary.get("failed"))
        self.assertGreaterEqual(int(summary.get("checks", 0)), ERA_ROSTER_MIN_CHECKS)
        for label in ERA_ROSTER_LABELS:
            self.assertIn(label, output)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
