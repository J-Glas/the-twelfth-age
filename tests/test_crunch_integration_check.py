#!/usr/bin/env python3
"""Stdlib unit tests for the crunch integration check evaluators.

These tests pin the *harness logic* of `crunch_integration_check.py` against
synthetic compliant / non-compliant inputs, so the check itself can be green
while the integration verdict on the current base stays honestly FAIL (the
crunch lanes for speed steps and the 4-unit roster have not landed yet).

Run: python3 tests/test_crunch_integration_check.py
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

import crunch_integration_check as cic  # noqa: E402

GOOD_BATTLE = """
const SPEED_MIN := 1.0
const SPEED_MAX := 4.0
const SPEED_STEP := 0.25
var time_scale: float = 1.0
func set_game_speed(value: float) -> void:
\ttime_scale = clampf(round(value / SPEED_STEP) * SPEED_STEP, SPEED_MIN, SPEED_MAX)
func _process(delta: float) -> void:
\tpass
"""

GOOD_BATTLE_HELPER = """
const GAME_SPEED_MIN := 1.0
const GAME_SPEED_MAX := 4.0
const GAME_SPEED_STEP := 0.25
var _time_scale_value: float = 1.0
var time_scale: float:
\tget:
\t\treturn _time_scale_value
\tset(value):
\t\t_time_scale_value = _snap_game_speed(value)
static func _snap_game_speed(value: float) -> float:
\treturn clampf(roundf(value / GAME_SPEED_STEP) * GAME_SPEED_STEP,
\t\tGAME_SPEED_MIN, GAME_SPEED_MAX)
func set_game_speed(value: float) -> float:
\ttime_scale = value
\treturn time_scale
"""

BAD_BATTLE_NO_API = """
var time_scale: float = 1.0
func _process(delta: float) -> void:
\tpass
"""

BAD_BATTLE_NO_STEP = """
func set_game_speed(value: float) -> void:
\ttime_scale = clampf(value, 1.0, 4.0)
"""

BAD_BATTLE_MENTION_ONLY = """
func set_game_speed(value: float) -> void:
\t# time_scale = clampf(round(value / 0.25) * 0.25, 1.0, 4.0)
\tprint(time_scale)
"""

BAD_BATTLE_COMMENT_LITERALS_ONLY = """
func set_game_speed(value: float) -> void:
\ttime_scale = value # clampf(round(value / 0.25) * 0.25, 1.0, 4.0)
"""

GOOD_HUD_KEYS = """
func handle_key_code(code: int) -> bool:
\tif code == KEY_SPACE:
\t\tbattle.toggle_pause()
\t\treturn true
\tif code == KEY_ENTER or code == KEY_KP_ENTER:
\t\t_advance_era()
\t\treturn true
\tif code == KEY_EQUAL or code == KEY_KP_ADD:
\t\tbattle.set_game_speed(battle.time_scale + 0.25)
\t\treturn true
\tif code == KEY_MINUS:
\t\tbattle.set_game_speed(battle.time_scale - 0.25)
\t\treturn true
\tif code == KEY_T:
\t\t_buy_turret(2)
\t\treturn true
\tif code == KEY_E:
\t\t_sell_turret()
\t\treturn true
\treturn false
"""

GOOD_SHORTCUTS = """
const BINDINGS := {
\t"train_1": KEY_1, "train_2": KEY_2, "train_3": KEY_3, "train_4": KEY_4,
\t"turret_1": KEY_Q, "turret_2": KEY_W, "turret_3": KEY_T, "sell": KEY_E,
\t"speed_down": KEY_MINUS, "speed_up": KEY_EQUAL,
\t"pause": KEY_SPACE, "advance": KEY_ENTER,
}
"""

GOOD_HUD_ACTIONS = """
func handle_key_code(code: int) -> bool:
\tif code == Shortcuts.BINDINGS["pause"]:
\t\tbattle.toggle_pause()
\t\treturn true
\tif code == Shortcuts.BINDINGS["advance"]:
\t\t_advance_era()
\t\treturn true
\tif code == Shortcuts.BINDINGS["speed_down"]:
\t\t_adjust_speed(-1)
\t\treturn true
\tif code == Shortcuts.BINDINGS["speed_up"]:
\t\t_adjust_speed(1)
\t\treturn true
\tif code == Shortcuts.BINDINGS["sell"]:
\t\t_sell_turret()
\t\treturn true
\tfor slot in range(3):
\t\tif code == Shortcuts.BINDINGS["turret_%d" % (slot + 1)]:
\t\t\t_buy_turret(slot)
\t\t\treturn true
\treturn false
"""

BAD_HUD_KEYS = """
func handle_key_code(code: int) -> bool:
\tif code == KEY_SPACE:
\t\t_use_special()
\t\treturn true
\tif code == KEY_E:
\t\t_sell_turret()
\t\treturn true
\treturn false
"""


def good_balance() -> dict:
    return {
        "recruitment": {
            "shortcut_keys": ["1", "2", "3", "4"],
            "turret_shortcut_keys": ["Q", "W", "T"],
            "card_min_width": 132,
        },
        "battlefield": {"hud_bottom_panel_height": 128},
    }


def good_ages_units(per_era: int = 4) -> tuple[dict, dict]:
    eras = []
    units = []
    for era in range(12):
        ids = []
        for slot in range(per_era):
            uid = f"u{era}_{slot}"
            ids.append(uid)
            units.append({"id": uid, "era_index": era, "role": "melee", "cost": 10})
        eras.append({"id": f"era{era}", "index": era, "units": ids})
    return {"eras": eras}, {"units": units}


class SpeedStepsTest(unittest.TestCase):
    def test_expected_steps_cover_contract(self) -> None:
        steps = cic.expected_speed_steps()
        self.assertEqual(len(steps), 13)
        self.assertEqual(steps[0], 1.0)
        self.assertEqual(steps[-1], 4.0)
        for prev, cur in zip(steps, steps[1:], strict=False):
            self.assertAlmostEqual(cur - prev, 0.25)

    def test_compliant_set_game_speed_passes(self) -> None:
        result = cic.evaluate_speed(GOOD_BATTLE)
        self.assertEqual(result["status"], "PASS", result["details"])

    def test_speed_helper_path_passes(self) -> None:
        result = cic.evaluate_speed(GOOD_BATTLE_HELPER)
        self.assertEqual(result["status"], "PASS", result["details"])

    def test_missing_api_fails(self) -> None:
        result = cic.evaluate_speed(BAD_BATTLE_NO_API)
        self.assertEqual(result["status"], "FAIL")

    def test_clamp_without_step_snapping_fails(self) -> None:
        result = cic.evaluate_speed(BAD_BATTLE_NO_STEP)
        self.assertEqual(result["status"], "FAIL")

    def test_mention_only_body_fails(self) -> None:
        result = cic.evaluate_speed(BAD_BATTLE_MENTION_ONLY)
        self.assertEqual(result["status"], "FAIL", result["details"])
        self.assertTrue(
            any("never assigns time_scale" in detail for detail in result["details"]),
            result["details"])

    def test_comment_literals_only_body_fails(self) -> None:
        result = cic.evaluate_speed(BAD_BATTLE_COMMENT_LITERALS_ONLY)
        self.assertEqual(result["status"], "FAIL", result["details"])
        self.assertFalse(
            any("never assigns time_scale" in detail for detail in result["details"]),
            result["details"])
        self.assertTrue(
            any("lack minimum 1.0" in detail for detail in result["details"]),
            result["details"])


class RosterTest(unittest.TestCase):
    def test_four_per_age_passes(self) -> None:
        ages, units = good_ages_units(4)
        self.assertEqual(cic.evaluate_roster(ages, units)["status"], "PASS")

    def test_three_per_age_fails(self) -> None:
        ages, units = good_ages_units(3)
        self.assertEqual(cic.evaluate_roster(ages, units)["status"], "FAIL")

    def test_missing_unit_fails(self) -> None:
        ages, units = good_ages_units(4)
        ages["eras"][0]["units"][0] = "ghost_unit"
        self.assertEqual(cic.evaluate_roster(ages, units)["status"], "FAIL")

    def test_duplicate_unit_in_era_fails(self) -> None:
        ages, units = good_ages_units(4)
        ages["eras"][0]["units"][1] = ages["eras"][0]["units"][0]
        self.assertEqual(cic.evaluate_roster(ages, units)["status"], "FAIL")

    def test_null_era_index_fails_without_exception(self) -> None:
        ages, units = good_ages_units(4)
        units["units"][0]["era_index"] = None
        result = cic.evaluate_roster(ages, units)
        self.assertEqual(result["status"], "FAIL", result["details"])
        self.assertTrue(
            any("era_index" in detail for detail in result["details"]),
            result["details"])

    def test_string_era_index_fails_without_exception(self) -> None:
        ages, units = good_ages_units(4)
        units["units"][0]["era_index"] = "0"
        result = cic.evaluate_roster(ages, units)
        self.assertEqual(result["status"], "FAIL", result["details"])
        self.assertTrue(
            any("era_index" in detail for detail in result["details"]),
            result["details"])

    def test_bool_era_index_fails_without_exception(self) -> None:
        ages, units = good_ages_units(4)
        units["units"][4]["era_index"] = True
        result = cic.evaluate_roster(ages, units)
        self.assertEqual(result["status"], "FAIL", result["details"])
        self.assertTrue(
            any("era_index" in detail for detail in result["details"]),
            result["details"])

    def test_non_dict_era_fails_without_exception(self) -> None:
        ages, units = good_ages_units(4)
        ages["eras"][0] = "not-an-era"
        result = cic.evaluate_roster(ages, units)
        self.assertEqual(result["status"], "FAIL", result["details"])
        self.assertTrue(
            any("era row is not an object" in detail for detail in result["details"]),
            result["details"])

    def test_unhashable_roster_entry_fails_without_exception(self) -> None:
        ages, units = good_ages_units(4)
        ages["eras"][0]["units"][0] = ["ghost_unit"]
        result = cic.evaluate_roster(ages, units)
        self.assertEqual(result["status"], "FAIL", result["details"])
        self.assertTrue(
            any("unhashable" in detail for detail in result["details"]),
            result["details"])

    def test_non_list_roster_fails_without_exception(self) -> None:
        ages, units = good_ages_units(4)
        ages["eras"][0]["units"] = "u0_0"
        result = cic.evaluate_roster(ages, units)
        self.assertEqual(result["status"], "FAIL", result["details"])
        self.assertTrue(
            any("roster is not a list" in detail for detail in result["details"]),
            result["details"])

    def test_non_dict_unit_row_fails_without_exception(self) -> None:
        ages, units = good_ages_units(4)
        units["units"].append("junk-row")
        result = cic.evaluate_roster(ages, units)
        self.assertEqual(result["status"], "FAIL", result["details"])
        self.assertTrue(
            any("unit row is not an object" in detail for detail in result["details"]),
            result["details"])


class ShortcutsTest(unittest.TestCase):
    def test_compliant_shortcuts_pass(self) -> None:
        result = cic.evaluate_shortcuts(good_balance(), GOOD_HUD_KEYS)
        self.assertEqual(result["status"], "PASS", result["details"])

    def test_canonical_map_and_dispatcher_pass(self) -> None:
        result = cic.evaluate_shortcuts(good_balance(), GOOD_HUD_ACTIONS, GOOD_SHORTCUTS)
        self.assertEqual(result["status"], "PASS", result["details"])

    def test_wrong_canonical_binding_fails(self) -> None:
        shortcuts = GOOD_SHORTCUTS.replace('"pause": KEY_SPACE', '"pause": KEY_P')
        result = cic.evaluate_shortcuts(good_balance(), GOOD_HUD_ACTIONS, shortcuts)
        self.assertEqual(result["status"], "FAIL")
        self.assertTrue(any("canonical map binds pause" in d for d in result["details"]))

    def test_missing_canonical_action_dispatch_fails(self) -> None:
        hud = GOOD_HUD_ACTIONS.replace('"speed_up"', '"not_speed_up"')
        result = cic.evaluate_shortcuts(good_balance(), hud, GOOD_SHORTCUTS)
        self.assertEqual(result["status"], "FAIL")
        self.assertTrue(any("speed-up action" in d for d in result["details"]))

    def test_space_special_and_e_sell_fail(self) -> None:
        result = cic.evaluate_shortcuts(good_balance(), BAD_HUD_KEYS)
        self.assertEqual(result["status"], "FAIL")

    def test_wrong_declared_keys_fail(self) -> None:
        balance = good_balance()
        balance["recruitment"]["shortcut_keys"] = ["1", "2", "3"]
        balance["recruitment"]["turret_shortcut_keys"] = ["Q", "W", "E"]
        result = cic.evaluate_shortcuts(balance, GOOD_HUD_KEYS)
        self.assertEqual(result["status"], "FAIL")


class HudBadgesTest(unittest.TestCase):
    GOOD_CARD = """
var _keycap: Label
var _cost_badge: Label
func setup() -> void:
\t_keycap = Label.new()
\t_keycap.name = "ShortcutKeycap"
\t_keycap.add_theme_font_size_override("font_size", 12)
\tadd_child(_keycap)
\t_cost_badge = Label.new()
\t_cost_badge.name = "CostBadge"
\t_cost_badge.add_theme_color_override("font_color", Color(1, 0.88, 0.55))
\tadd_child(_cost_badge)
"""

    BAD_CARD = """
func setup() -> void:
\tbutton.text = "[%s]  %d" % [shortcut, cost]
"""

    GOOD_CARD_INFERRED_LOCALS = """
func setup() -> void:
\tvar keycap := Label.new()
\tkeycap.name = "ShortcutKeycap"
\tkeycap.add_theme_font_size_override("font_size", 12)
\tadd_child(keycap)
\tvar cost_badge := Label.new()
\tcost_badge.name = "CostBadge"
\tcost_badge.add_theme_color_override("font_color", Color(1, 0.88, 0.55))
\tadd_child(cost_badge)
"""

    def test_distinct_badge_and_keycap_pass(self) -> None:
        self.assertEqual(cic.evaluate_hud_badges(self.GOOD_CARD)["status"], "PASS")

    def test_badge_and_keycap_via_inferred_locals_pass(self) -> None:
        result = cic.evaluate_hud_badges(self.GOOD_CARD_INFERRED_LOCALS)
        self.assertEqual(result["status"], "PASS", result["details"])

    def test_combined_button_text_fails(self) -> None:
        self.assertEqual(cic.evaluate_hud_badges(self.BAD_CARD)["status"], "FAIL")


class HudLayoutTest(unittest.TestCase):
    PROJECT = """
window/size/viewport_width=1280
window/size/viewport_height=720
"""
    CARD = "const CARD_HEIGHT := 52.0\n"

    @staticmethod
    def hud(max_columns: int, roster_width: float = 1256.0) -> str:
        return (
            f"const ROSTER_WIDTH := {roster_width}\n"
            "const ROSTER_GAP := 6\n"
            f"const ROSTER_MAX_COLUMNS := {max_columns}\n"
            "const ROSTER_CARD_WIDTH_MAX := 260.0\n"
            "_special_button.custom_minimum_size = Vector2(184, 26)\n"
            "_notice.custom_minimum_size = Vector2(0, 16)\n"
            "button.custom_minimum_size = Vector2(150, 52)\n"
        )

    def test_four_across_one_row_passes(self) -> None:
        result = cic.evaluate_hud_layout(
            self.PROJECT, self.hud(4), self.CARD, good_balance())
        self.assertEqual(result["status"], "PASS", result["details"])

    def test_wrapping_to_two_rows_overflows_panel_fails(self) -> None:
        result = cic.evaluate_hud_layout(
            self.PROJECT, self.hud(3), self.CARD, good_balance())
        self.assertEqual(result["status"], "FAIL")

    def test_cards_below_min_width_fail(self) -> None:
        result = cic.evaluate_hud_layout(
            self.PROJECT, self.hud(4, roster_width=400.0), self.CARD, good_balance())
        self.assertEqual(result["status"], "FAIL")


class WebExportTest(unittest.TestCase):
    GOOD = """
[preset.2]

name="Web"
platform="Web"
runnable=true
export_path="export/web/index.html"
"""
    BAD_PATH = GOOD.replace("index.html", "game.exe")
    NO_WEB = '\n[preset.0]\n\nname="Windows Desktop"\nplatform="Windows Desktop"\nrunnable=true\n'

    def test_web_preset_passes(self) -> None:
        self.assertEqual(cic.evaluate_web_export(self.GOOD)["status"], "PASS")

    def test_non_html_export_path_fails(self) -> None:
        self.assertEqual(cic.evaluate_web_export(self.BAD_PATH)["status"], "FAIL")

    def test_missing_web_preset_fails(self) -> None:
        self.assertEqual(cic.evaluate_web_export(self.NO_WEB)["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
