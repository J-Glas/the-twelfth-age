"""Regression coverage for XP-only era advance (PR #29 / issue #25).

Locks in the intended behavior across data, GDScript simulation, HUD state, and the
Python battle mirror:

  1. Era advance requires XP only (no gold/supplies or other resource gate).
  2. XP accounting on advance follows the PR #29 cumulative-threshold contract:
     advancing spends zero supplies and intentionally does NOT deduct experience
     (docs/decisions/2026-12-14-xp-only-era-advance-and-pacing.md,
     game/data/guide/guide_strings.json, tests/player_docs_check.py). Because
     `advance_experience` thresholds in game/data/ages.json strictly increase per era
     (0 < era 1 < era 2), advancing at an era's minimum XP immediately raises the
     required threshold so the next era remains gated until total XP reaches it, and
     the final era caps cleanly.
  3. Simulation state and HUD reflect the new era (era index/name, base health pool,
     supply trickle, unlocked roster/turret/special, XP bar, era button state, banner,
     event log, and double-press repeat guard).

PR #29 status on master:
  PR #29 is already merged on this branch's base (master), so all data, GDScript
  contract, HUD reflection, and Python simulation assertions run live without skips.

Windows-only / Godot-host verification (non-blocking on Linux CI):
  Live Godot headless execution (`game/tests/opencode_acceptance.gd`, ERA-01..ERA-05)
  runs automatically when a Godot 4.7.2 binary is present (pinned Windows console exe,
  `GODOT` env var, or `godot`/`godot4` on PATH) and is skipped cleanly on hosts
  without Godot. Interactive windowed playtest and screenshot checks remain manual
  Windows-only QA (`docs/windows-verification.md`).

Run:
    python3 tests/test_era_advance_xp.py
    python3 -m unittest tests/test_era_advance_xp.py -v
    pytest tests/test_era_advance_xp.py
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "game" / "data"
SCRIPTS = ROOT / "game" / "scripts"
PINNED_GODOT = ROOT / "tools" / "godot" / "Godot_v4.7.2-stable_win64_console.exe"
SOAK_PERF_PATH = Path(__file__).resolve().parent / "soak_perf.py"

FORBIDDEN_ERA_COST_KEYS = (
    "advance_cost",
    "cost",
    "advance_supply",
    "advance_supplies",
    "advance_gold",
    "gold_cost",
)


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_script(name: str) -> str:
    return (SCRIPTS / f"{name}.gd").read_text(encoding="utf-8")


def _function_body(script: str, name: str) -> str:
    """Extract a top-level GDScript function body from its `func` line to the next one."""
    match = re.search(rf"^func {re.escape(name)}\b.*?(?=^func |\Z)", script, re.M | re.S)
    return match.group(0) if match else ""


def _find_godot() -> str | None:
    env = os.environ.get("GODOT")
    if env and Path(env).is_file():
        return env
    if PINNED_GODOT.is_file():
        return str(PINNED_GODOT)
    for name in ("godot", "godot4"):
        found = shutil.which(name)
        if found:
            return found
    return None


def _load_soak_perf():
    existing = sys.modules.get("soak_perf")
    if existing is not None:
        return existing
    spec = importlib.util.spec_from_file_location("soak_perf", SOAK_PERF_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load module spec for {SOAK_PERF_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["soak_perf"] = module
    spec.loader.exec_module(module)
    return module


class EraAdvanceDataContractTests(unittest.TestCase):
    """Canonical data in game/data/ locks in XP-only era advance."""

    def test_ages_price_era_advance_in_xp_only(self) -> None:
        ages = _read_json(DATA / "ages.json")
        eras = ages.get("eras", [])
        self.assertEqual(len(eras), 3, "locked scope has exactly three eras")
        self.assertEqual([e.get("index") for e in eras], [0, 1, 2])

        previous_xp = -1.0
        for era in eras:
            era_id = era.get("id", "?")
            for forbidden in FORBIDDEN_ERA_COST_KEYS:
                self.assertNotIn(
                    forbidden,
                    era,
                    f"era {era_id} must not declare a non-XP resource gate ({forbidden})",
                )
            self.assertIn("advance_experience", era, f"era {era_id} missing advance_experience")
            xp = era["advance_experience"]
            self.assertIsInstance(xp, (int, float))
            if era["index"] == 0:
                self.assertEqual(float(xp), 0.0, "starting era must require 0 advance_experience")
            else:
                self.assertGreater(
                    float(xp),
                    previous_xp,
                    f"era {era_id} advance_experience ({xp}) must strictly exceed previous "
                    f"threshold ({previous_xp}) so cumulative XP cannot free-chain eras",
                )
            previous_xp = float(xp)

    def test_each_era_declares_distinct_progression_payload(self) -> None:
        eras = _read_json(DATA / "ages.json").get("eras", [])
        units = {row["id"]: row for row in _read_json(DATA / "units.json").get("units", [])}
        structures = {
            row["id"]: row for row in _read_json(DATA / "structures.json").get("structures", [])
        }
        specials = {
            row["id"]: row for row in _read_json(DATA / "specials.json").get("specials", [])
        }

        prev_hp = 0.0
        prev_rate = 0.0
        for era in eras:
            era_id = era["id"]
            self.assertTrue(str(era.get("name", "")).strip(), f"era {era_id} needs a display name")
            roster = era.get("units", [])
            self.assertEqual(len(roster), 3, f"era {era_id} must unlock 3 role units")
            for unit_id in roster:
                self.assertIn(unit_id, units)
                self.assertEqual(int(units[unit_id]["era_index"]), int(era["index"]))
            self.assertIn(era.get("turret", ""), structures)
            self.assertIn(era.get("special", ""), specials)

            hp = float(era["base_health"])
            rate = float(era["supply_per_second"])
            self.assertGreater(hp, prev_hp, f"era {era_id} base_health must strictly increase")
            self.assertGreater(
                rate, prev_rate, f"era {era_id} supply_per_second must strictly increase"
            )
            prev_hp = hp
            prev_rate = rate

    def test_ai_difficulty_tiers_have_no_supply_gate_for_era_advance(self) -> None:
        balance = _read_json(DATA / "balance.json")
        economy = balance.get("economy", {})
        self.assertGreater(float(economy.get("damage_experience_per_point", 0.0)), 0.0)
        self.assertGreater(float(economy.get("kill_experience_fraction", 0.0)), 0.0)

        tiers = balance.get("difficulty", {}).get("tiers", [])
        self.assertGreaterEqual(len(tiers), 1)
        for tier in tiers:
            self.assertNotIn(
                "era_up_supply_ratio",
                tier,
                f"difficulty tier {tier.get('id')} must not gate era advance on supplies",
            )

    def test_guide_strings_document_xp_only_non_deducted_advance(self) -> None:
        by_lang = _read_json(DATA / "guide" / "guide_strings.json").get("strings", {})
        en_strings = by_lang.get("en", {})
        era_body = str(en_strings.get("glossary.era_advance.body", "")).lower()
        xp_more = str(en_strings.get("ob.experience.more", "")).lower()
        self.assertIn("experience", era_body)
        self.assertIn("no supplies are spent", era_body)
        self.assertIn("not deducted", era_body)
        self.assertIn("does not spend experience", xp_more)
        for lang, table in by_lang.items():
            for key, text in table.items():
                self.assertNotIn(
                    "supplies + experience",
                    str(text).lower(),
                    f"stale gold+XP wording remains in guide string {lang}.{key}",
                )


class EraAdvanceSimulationContractTests(unittest.TestCase):
    """Static GDScript contract checks on game/scripts/battle.gd."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.battle = _read_script("battle")

    def test_battle_has_no_gold_or_supply_era_advance_cost(self) -> None:
        self.assertNotIn("_era_advance_cost", self.battle)
        self.assertNotIn("advance_cost", self.battle)

        xp_fn = _function_body(self.battle, "era_advance_experience")
        self.assertTrue(xp_fn, "battle.gd must define era_advance_experience()")
        self.assertIn("_next_era_available(side)", xp_fn)
        self.assertIn("return -1.0", xp_fn)
        self.assertIn('"advance_experience"', xp_fn)

    def test_can_advance_era_gates_on_xp_only_without_supply_check(self) -> None:
        fn = _function_body(self.battle, "can_advance_era")
        self.assertTrue(fn, "battle.gd must define can_advance_era()")
        self.assertIn("_next_era_available(side)", fn)
        self.assertIn('"final era"', fn)
        self.assertIn("experience(side) < era_advance_experience(side)", fn)
        self.assertIn('"not enough experience"', fn)
        self.assertIn("if ended:", fn)
        self.assertIn('"match over"', fn)
        self.assertIn("if paused:", fn)
        self.assertIn('"paused"', fn)
        self.assertIn('return {"ok": true, "reason": ""}', fn)

        # Strip comments so docstrings explaining why gold is excluded do not trigger false hits.
        code_lines = [
            line for line in fn.splitlines() if not line.lstrip().startswith("#")
        ]
        code_only = "\n".join(code_lines)
        for forbidden in ("supplies(", '["supplies"]', "gold", "cost", "population(", "queue_of("):
            self.assertNotIn(
                forbidden,
                code_only,
                f"can_advance_era() must not consult non-XP resource/gate: {forbidden}",
            )

    def test_advance_era_updates_state_without_spending_supplies_or_deducting_xp(self) -> None:
        fn = _function_body(self.battle, "advance_era")
        self.assertTrue(fn, "battle.gd must define advance_era()")
        self.assertIn("var check := can_advance_era(side)", fn)
        self.assertIn('refused.emit(side, String(check["reason"]))', fn)
        self.assertIn('economy[side]["era_index"] = era_index(side) + 1', fn)
        self.assertIn("base.max_health = new_max", fn)
        self.assertIn("era_advance_heal_fraction", fn)
        self.assertIn("_refresh_background()", fn)
        self.assertIn("_redress_structures(side)", fn)
        self.assertIn("_spawn_era_change(side)", fn)

        bump_pos = fn.find('economy[side]["era_index"] = era_index(side) + 1')
        emit_pos = fn.find("era_advanced.emit(side, era_index(side))")
        self.assertGreaterEqual(bump_pos, 0)
        self.assertGreater(
            emit_pos,
            bump_pos,
            "era_advanced must emit only after economy[side]['era_index'] has moved",
        )

        # PR #29 contract: no supplies spent and experience is a cumulative threshold
        # (not deducted as a currency).
        code_only = "\n".join(
            line for line in fn.splitlines() if not line.lstrip().startswith("#")
        )
        self.assertIsNone(
            re.search(r'(?:supplies\([^)]*\)\s*-|\["supplies"\]\s*(?:-=|=))', code_only),
            "advance_era() must never spend or modify supplies",
        )
        self.assertIsNone(
            re.search(r'(?:experience\([^)]*\)\s*-|\["experience"\]\s*(?:-=|=))', code_only),
            "advance_era() follows PR #29's cumulative XP threshold (must not deduct XP)",
        )

    def test_battle_state_and_snapshot_reflect_new_era(self) -> None:
        snap = _function_body(self.battle, "snapshot")
        self.assertIn('"era": era_index(side)', snap)
        self.assertIn('"era_name": data.era_name(era_index(side))', snap)
        self.assertIn('"experience":', snap)
        self.assertIn('"supplies":', snap)
        self.assertIn('"base_health":', snap)
        self.assertIn('"base_max_health":', snap)

        can_train = _function_body(self.battle, "can_train")
        self.assertIn('int(row.get("era_index", 0)) > era_index(side)', can_train)

        turret = _function_body(self.battle, "turret_row")
        self.assertIn("data.turret_for_era(era_index(side))", turret)

        special = _function_body(self.battle, "special_of")
        self.assertIn("data.special_for_era(era_index(side))", special)

        economy_tick = _function_body(self.battle, "_tick_economy")
        self.assertIn('data.era(era_index(side)).get("supply_per_second"', economy_tick)

        ai_decide = _function_body(self.battle, "_ai_decide")
        self.assertIn("era_advance_experience(side)", ai_decide)
        self.assertIn('can_advance_era(side)["ok"]', ai_decide)
        self.assertIn("advance_era(side)", ai_decide)
        self.assertNotIn("era_up_supply_ratio", ai_decide)


class EraAdvanceHudContractTests(unittest.TestCase):
    """Static GDScript contract checks on game/scripts/hud.gd."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.hud = _read_script("hud")

    def test_hud_era_button_reads_xp_only_contract(self) -> None:
        self.assertNotIn("_era_advance_cost", self.hud)
        self.assertNotIn("advance_cost", self.hud)

        btn = _function_body(self.hud, "_refresh_era_button")
        self.assertTrue(btn, "hud.gd must define _refresh_era_button()")
        self.assertIn("battle.era_advance_experience(Battle.SIDE_PLAYER)", btn)
        self.assertIn("battle.can_advance_era(Battle.SIDE_PLAYER)", btn)
        self.assertIn('"Era MAX"', btn)
        self.assertIn('"Advance [R] READY"', btn)
        self.assertIn('"Era [R] %d/%d XP"', btn)
        self.assertIn('_era_button.disabled = not bool(check["ok"])', btn)

        code_only = "\n".join(
            line for line in btn.splitlines() if not line.lstrip().startswith("#")
        )
        self.assertNotIn("supplies", code_only, "era button logic must not read supplies")

        # Because XP is not deducted, the repeat guard prevents accidental double-advance
        # on keybounce only once an advance succeeds.
        trigger = _function_body(self.hud, "_advance_era")
        self.assertRegex(
            trigger,
            r"now >= _era_unlock_ms and battle\.advance_era\(Battle\.SIDE_PLAYER\):\s+"
            r"_era_unlock_ms = now \+ REPEAT_GUARD_MS",
        )

    def test_hud_refresh_and_signal_reflect_new_era(self) -> None:
        self.assertIn("battle.era_advanced.connect(_on_era_advanced)", self.hud)

        refresh = _function_body(self.hud, "_refresh")
        self.assertIn('player["era_name"]', refresh)
        self.assertIn('int(player["era"]) + 1', refresh)
        self.assertIn('enemy["era_name"]', refresh)
        self.assertIn('"XP %d/%s"', refresh)
        self.assertIn("_refresh_era_button()", refresh)
        self.assertIn("battle.era_advance_experience(Battle.SIDE_PLAYER)", refresh)
        self.assertIn("_xp_bar.value = 100.0", refresh)
        self.assertIn("battle.era_index(Battle.SIDE_PLAYER) != _roster_era", refresh)
        self.assertIn("_apply_era_theme()", refresh)
        self.assertIn("_rebuild_roster()", refresh)

        handler = _function_body(self.hud, "_on_era_advanced")
        self.assertIn("battle.data.era(era_index)", handler)
        self.assertIn("_era_cue_label.text = reached", handler)
        self.assertIn("_apply_era_theme()", handler)
        self.assertIn("_era_cue.visible = true", handler)
        self.assertIn("era_banner_seconds", handler)
        self.assertIn("_log_event(", handler)

        end_handler = _function_body(self.hud, "_on_match_ended")
        self.assertIn("Era reached: %s (era %d of %d)", end_handler)


class EraAdvanceBehaviorTests(unittest.TestCase):
    """Behavioral regression checks on the data-driven Python SimBattle mirror."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.soak = _load_soak_perf()
        cls.tables = cls.soak.load_game_data()
        cls.eras = cls.tables["ages"]["eras"]

    def _new_battle(self, seed: int = 17):
        battle = self.soak.SimBattle(self.tables, seed=seed, player_ai=False)
        battle.ai_controlled[self.soak.SIDE_ENEMY] = False
        return battle

    def test_era_advance_refused_without_xp_even_with_abundant_supplies(self) -> None:
        battle = self._new_battle()
        side = self.soak.SIDE_PLAYER
        era1_xp = float(self.eras[1]["advance_experience"])
        era0_hp = float(self.eras[0]["base_health"])

        battle.economy[side]["supplies"] = 100000.0
        battle.economy[side]["experience"] = 0.0
        self.assertFalse(battle.can_advance_era(side))
        self.assertFalse(battle.advance_era(side))

        # Just below the XP threshold must still be refused regardless of gold banked.
        battle.economy[side]["experience"] = era1_xp - 0.1
        self.assertFalse(battle.can_advance_era(side))
        self.assertFalse(battle.advance_era(side))

        self.assertEqual(battle.economy[side]["era"], 0)
        self.assertEqual(battle.economy[side]["supplies"], 100000.0)
        self.assertEqual(battle.bases[side].max_health, era0_hp)

    def test_era_advance_succeeds_with_zero_supplies_at_xp_threshold(self) -> None:
        battle = self._new_battle()
        player = self.soak.SIDE_PLAYER
        enemy = self.soak.SIDE_ENEMY
        era1 = self.eras[1]
        era1_xp = float(era1["advance_experience"])

        battle.economy[player]["supplies"] = 0.0
        battle.economy[player]["experience"] = era1_xp

        self.assertTrue(battle.can_advance_era(player))
        self.assertTrue(battle.advance_era(player))

        # State reflects era 1 while supplies remain untouched (0 gold required or spent)
        # and cumulative XP is preserved without deduction.
        self.assertEqual(battle.economy[player]["era"], 1)
        self.assertEqual(battle.economy[player]["supplies"], 0.0)
        self.assertEqual(battle.economy[player]["experience"], era1_xp)
        self.assertEqual(battle.bases[player].max_health, float(era1["base_health"]))
        self.assertEqual(battle.roster(player), list(era1["units"]))
        self.assertEqual(battle.turret_row(player)["id"], era1["turret"])
        self.assertEqual(battle.special_of(player)["id"], era1["special"])

        # Advancing at era 1's minimum XP must NOT unlock era 2 immediately.
        self.assertFalse(battle.can_advance_era(player))
        self.assertFalse(battle.advance_era(player))

        # Enemy state is completely unaffected.
        self.assertEqual(battle.economy[enemy]["era"], 0)
        self.assertEqual(battle.economy[enemy]["experience"], 0.0)

    def test_era_advance_updates_training_unlocks_and_income_rate(self) -> None:
        battle = self._new_battle()
        side = self.soak.SIDE_PLAYER
        era0_rate = float(self.eras[0]["supply_per_second"])
        era1 = self.eras[1]
        era1_unit = era1["units"][0]
        era1_rate = float(era1["supply_per_second"])

        # Era 1 unit cannot be trained in era 0 even with abundant supplies.
        battle.economy[side]["supplies"] = 1000.0
        self.assertFalse(battle.can_train(side, era1_unit))

        # Measure 1 second of era 0 trickle, then advance with 0 gold and verify era 1
        # unlocks its roster unit and raises passive supply_per_second.
        battle.economy[side]["supplies"] = 0.0
        battle._tick_economy(1.0)
        self.assertAlmostEqual(battle.economy[side]["supplies"], era0_rate, places=5)

        battle.economy[side]["supplies"] = 0.0
        battle.economy[side]["experience"] = float(era1["advance_experience"])
        self.assertTrue(battle.advance_era(side))

        battle._tick_economy(1.0)
        self.assertAlmostEqual(battle.economy[side]["supplies"], era1_rate, places=5)
        self.assertGreater(era1_rate, era0_rate)

        battle.economy[side]["supplies"] = 1000.0
        self.assertTrue(battle.can_train(side, era1_unit))

    def test_era_advance_reaches_final_era_and_caps_cleanly(self) -> None:
        battle = self._new_battle()
        side = self.soak.SIDE_PLAYER
        era1 = self.eras[1]
        era2 = self.eras[2]

        battle.economy[side]["supplies"] = 0.0
        battle.economy[side]["experience"] = float(era1["advance_experience"])
        self.assertTrue(battle.advance_era(side))
        self.assertEqual(battle.economy[side]["era"], 1)

        battle.economy[side]["experience"] = float(era2["advance_experience"])
        self.assertTrue(battle.can_advance_era(side))
        self.assertTrue(battle.advance_era(side))
        self.assertEqual(battle.economy[side]["era"], 2)
        self.assertEqual(battle.economy[side]["supplies"], 0.0)
        self.assertEqual(battle.economy[side]["experience"], float(era2["advance_experience"]))
        self.assertEqual(battle.bases[side].max_health, float(era2["base_health"]))
        self.assertEqual(battle.roster(side), list(era2["units"]))
        self.assertEqual(battle.turret_row(side)["id"], era2["turret"])
        self.assertEqual(battle.special_of(side)["id"], era2["special"])

        # Final era refuses any further advance regardless of XP.
        battle.economy[side]["experience"] = 999999.0
        self.assertFalse(battle.can_advance_era(side))
        self.assertFalse(battle.advance_era(side))
        self.assertEqual(battle.economy[side]["era"], 2)

    def test_era_advance_refused_when_match_ended(self) -> None:
        battle = self._new_battle()
        side = self.soak.SIDE_PLAYER
        battle.economy[side]["experience"] = float(self.eras[2]["advance_experience"])
        battle.ended = True
        self.assertFalse(battle.can_advance_era(side))
        self.assertFalse(battle.advance_era(side))
        self.assertEqual(battle.economy[side]["era"], 0)

    def test_sides_advance_independently_on_xp_only(self) -> None:
        battle = self._new_battle()
        player = self.soak.SIDE_PLAYER
        enemy = self.soak.SIDE_ENEMY
        era1_xp = float(self.eras[1]["advance_experience"])

        battle.economy[player]["supplies"] = 5000.0
        battle.economy[player]["experience"] = 0.0
        battle.economy[enemy]["supplies"] = 0.0
        battle.economy[enemy]["experience"] = era1_xp

        self.assertFalse(battle.advance_era(player))
        self.assertTrue(battle.advance_era(enemy))
        self.assertEqual(battle.economy[player]["era"], 0)
        self.assertEqual(battle.economy[enemy]["era"], 1)
        self.assertEqual(battle.economy[enemy]["supplies"], 0.0)

    def test_combat_xp_unlocks_era_advance_without_gold_gate(self) -> None:
        battle = self._new_battle()
        player = self.soak.SIDE_PLAYER
        enemy = self.soak.SIDE_ENEMY
        era1_xp = float(self.eras[1]["advance_experience"])
        heavy_id = self.eras[0]["units"][-1]

        # Earn XP solely by defeating enemy units in combat, then drain supplies to 0
        # before advancing so gold cannot contribute to the gate.
        kills = 0
        while battle.economy[player]["experience"] < era1_xp and kills < 200:
            battle._spawn_unit(enemy, heavy_id)
            target = battle.units_of(enemy)[-1]
            battle._apply_damage(player, target, target.health * 10.0, 0.0, "neutral")
            kills += 1

        self.assertGreaterEqual(battle.economy[player]["experience"], era1_xp)
        battle.economy[player]["supplies"] = 0.0
        self.assertTrue(battle.can_advance_era(player))
        self.assertTrue(battle.advance_era(player))
        self.assertEqual(battle.economy[player]["era"], 1)
        self.assertEqual(battle.economy[player]["supplies"], 0.0)


class EraAdvanceGodotAcceptanceTests(unittest.TestCase):
    """Live Godot headless acceptance check (skipped cleanly when Godot is absent)."""

    @unittest.skipUnless(
        _find_godot() is not None,
        "Godot 4.7.2 binary not installed on this host (Windows/engine-host verification "
        "step: run tests/run_suites.ps1 -Suite acceptance / -Suite smoke; non-blocking on "
        "Linux CI)",
    )
    def test_godot_headless_acceptance_era_checks(self) -> None:
        engine = _find_godot()
        if engine is None:
            self.fail("Godot binary unexpectedly disappeared after skipUnless check")
        proc = None
        for tail in (["--import"], ["--script", "res://tests/opencode_acceptance.gd"]):
            proc = subprocess.run(
                [engine, "--headless", "--path", "game", *tail],
                cwd=ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                timeout=300,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"Godot {tail} exited {proc.returncode}\n{proc.stdout}\n{proc.stderr}",
            )
            self.assertNotIn("SCRIPT ERROR:", proc.stderr)
        self.assertIsNotNone(proc)
        report_line = next(
            (line for line in reversed(proc.stdout.splitlines()) if line.lstrip().startswith("{")),
            "",
        )
        self.assertTrue(
            report_line,
            f"missing JSON summary from opencode_acceptance.gd\n{proc.stdout}",
        )
        report = json.loads(report_line)
        self.assertEqual(report.get("suite"), "opencode_acceptance")
        self.assertEqual(report.get("status"), "PASS", str(report.get("failed")))
        era_failures = [
            item for item in report.get("failed", []) if str(item).startswith("ERA-")
        ]
        self.assertEqual(era_failures, [])


if __name__ == "__main__":
    unittest.main()
