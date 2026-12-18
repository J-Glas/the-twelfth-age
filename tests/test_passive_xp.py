#!/usr/bin/env python3
"""Issue #236: doubled era-advance XP increments + passive XP per second.

Data half (no engine): every ``advance_experience`` increment in
``game/data/ages.json`` is exactly twice the merged-crunch increment, and
``economy.passive_experience_per_second`` in ``game/data/balance.json`` is a
floor, not a shortcut -- passive-only first era-up lands in ~2.5-3 minutes.

Behaviour half (engine): ``game/tests/passive_xp_probe.gd`` steps a battle
with zero combat and checks both sides accrue ``rate * seconds`` (AI side
carrying the difficulty scale), that pause/end stop the tick, and that the
HUD XP readout visibly ticks up. Skipped, not passed, without a Godot binary.

Run:
    python3 tests/test_passive_xp.py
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

# Merged crunch/tta-20261216 thresholds at the base this change rebases on.
# PR #220 (balance, still open) does not touch ages.json/balance.json, so this
# is the merged state the doubling applies to.
BASE_THRESHOLDS = [0, 70, 165, 285, 445, 650, 890, 1175, 1500, 1865, 2270, 2730]


def load(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def find_godot() -> str | None:
    env = os.environ.get("GODOT")
    if env and Path(env).is_file():
        return env
    if PINNED_GODOT.is_file():
        return str(PINNED_GODOT)
    return shutil.which("godot") or shutil.which("godot4")


class ThresholdDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.eras = load("ages.json").get("eras", [])
        cls.balance = load("balance.json")

    def test_increments_exactly_double_merged_crunch(self) -> None:
        got = [era["advance_experience"] for era in self.eras]
        self.assertEqual(len(got), len(BASE_THRESHOLDS))
        self.assertEqual(got[0], 0)
        for i in range(len(BASE_THRESHOLDS) - 1):
            with self.subTest(step=i):
                self.assertEqual(
                    got[i + 1] - got[i],
                    2 * (BASE_THRESHOLDS[i + 1] - BASE_THRESHOLDS[i]),
                    f"increment {i}: {got[i + 1] - got[i]} vs "
                    f"2x base {2 * (BASE_THRESHOLDS[i + 1] - BASE_THRESHOLDS[i])}",
                )

    def test_passive_rate_is_data_driven_floor(self) -> None:
        rate = self.balance.get("economy", {}).get("passive_experience_per_second")
        self.assertIsInstance(rate, (int, float), "economy.passive_experience_per_second missing")
        self.assertGreater(rate, 0)
        first_threshold = self.eras[1]["advance_experience"]
        passive_only_first_era = first_threshold / rate
        self.assertGreaterEqual(passive_only_first_era, 150.0,
                                f"passive-only first era-up at {passive_only_first_era:.1f}s < 2.5 min")
        self.assertLessEqual(passive_only_first_era, 190.0,
                             f"passive-only first era-up at {passive_only_first_era:.1f}s > ~3 min")

    def test_ai_experience_scale_is_explicit_and_monotone(self) -> None:
        tiers = self.balance["difficulty"]["tiers"]
        scales = [tier.get("experience_scale") for tier in tiers]
        self.assertNotIn(None, scales, "each AI tier must declare experience_scale")
        self.assertEqual(scales, sorted(scales))

    def test_passive_rate_is_a_floor_not_a_shortcut_over_the_ladder(self) -> None:
        # Passive income alone over the whole 1080 s limit must not climb the
        # ladder: combat stays the main accelerator.
        rate = float(self.balance["economy"]["passive_experience_per_second"])
        limit = float(self.balance["match"]["time_limit_seconds"])
        total_passive = rate * limit
        self.assertLess(total_passive, self.eras[-1]["advance_experience"],
                        f"passive-only total {total_passive:.0f} XP would buy the final era")


class PassiveBehaviourTest(unittest.TestCase):
    def test_passive_xp_probe(self) -> None:
        godot = find_godot()
        if godot is None:
            self.skipTest("no Godot binary; passive_xp_probe.gd is the engine half")
        import_proc = subprocess.run(
            [godot, "--headless", "--path", "game", "--import"],
            cwd=ROOT, capture_output=True,
            text=True, errors="replace", timeout=300,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        imp = (import_proc.stdout or "") + (import_proc.stderr or "")
        self.assertEqual(import_proc.returncode, 0, imp[-2000:])
        proc = subprocess.run(
            [godot, "--headless", "--path", "game", "--script",
             "res://tests/passive_xp_probe.gd"],
            cwd=ROOT, capture_output=True, text=True, errors="replace",
            timeout=300,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        output = proc.stdout + proc.stderr
        summaries = [
            json.loads(line) for line in output.splitlines()
            if line.strip().startswith("{") and '"suite":"passive_xp"' in line
        ]
        self.assertEqual(proc.returncode, 0, output[-3000:])
        self.assertTrue(summaries, output[-3000:])
        self.assertEqual(summaries[-1].get("status"), "PASS",
                         summaries[-1].get("failed"))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
