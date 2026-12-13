"""Source checks for the guards exercised in game/tests/scene_smoke.gd."""

import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "game" / "scripts"


def body(script, name):
    source = (SCRIPTS / f"{script}.gd").read_text(encoding="utf-8")
    return source.split(f"\nfunc {name}(", 1)[1].split("\nfunc ", 1)[0]


class PlaytestChecks(unittest.TestCase):
    def test_queue_identity_and_repeat(self):
        self.assertIn('slot.button_down.connect', body("hud", "_build_queue_slot"))
        self.assertIn("_next_order_id = 1", body("battle", "setup"))
        cancel = body("hud", "_cancel_queued")
        self.assertLess(cancel.index("now <"), cancel.index("battle.cancel_queued"))
        self.assertIn("index, order_id)", cancel)
        rule = body("battle", "cancel_queued")
        self.assertLess(rule.index('entry["order_id"] != expected_id'), rule.index('["supplies"]'))

    def test_era_repeat_only_after_success(self):
        advance = body("hud", "_advance_era")
        self.assertRegex(advance, r"now >= _era_unlock_ms and battle.advance_era.*:\s+"
                                  r"_era_unlock_ms = now \+ REPEAT_GUARD_MS")

    def test_era_button_shows_advance_state(self):
        # Issue #17 era-advance HUD slice: the advance control carries its own
        # enabled/disabled state and the XP progress, read from the battle's XP-only
        # advance interface (PR #29), never re-decided in the HUD.
        refresh = body("hud", "_refresh_era_button")
        self.assertIn("battle.era_advance_experience(Battle.SIDE_PLAYER)", refresh)
        self.assertIn("battle.can_advance_era(Battle.SIDE_PLAYER)", refresh)
        self.assertIn('_era_button.disabled = not bool(check["ok"])', refresh)
        self.assertIn('"Era MAX"', refresh)
        self.assertIn('"Advance [R] READY"', refresh)
        self.assertIn('"Era [R] %d/%d XP"', refresh)
        info = body("hud", "_refresh")
        self.assertIn('"XP %d/%s"', info)

    def test_terminal_combat(self):
        for phase in ("ai", "fighters", "projectiles", "pending_specials"):
            self.assertIn(f"_tick_{phase}(delta)\n\tif ended:\n\t\treturn", body("battle", "step"))
        self.assertIn(
            "_apply_damage(side, f, damage)\n\t\t\tif ended:\n\t\t\t\treturn",
            body("battle", "_resolve_special_strikes"),
        )
        self.assertIn(
            "_resolve_special_strikes(side, row, positions)\n\tif ended:\n\t\treturn true",
            body("battle", "use_special"),
        )
        self.assertIn(
            '_resolve_special_strikes(side, row, entry["positions"])\n'
            "\t\t\tif ended:\n\t\t\t\treturn",
            body("battle", "_tick_pending_specials"),
        )
        self.assertRegex(body("battle", "_tick_fighters"), r"_turret_think\(f\)\s+if ended:\s+return")
        self.assertRegex(body("battle", "_tick_projectiles"), r"done.append\(p\)\s+if ended:\s+break")
        self.assertRegex(body("battle", "_apply_damage"), r"_kill\(e, attacker_side\)\s+if ended:\s+return")

    def test_footstep_cleanup(self):
        self.assertIn("\n\t_footstep_at.erase(f.uid)", body("battle", "_remove"))

    def test_pointer_actions_are_locked_once(self):
        train = body("hud", "_train")
        self.assertIn('"train:%s" % unit_id', train)
        self.assertLess(train.index("_repeat_ready(key)"), train.index("battle.train_unit"))
        self.assertGreater(train.index("_arm_repeat(key)"), train.index("battle.train_unit"))
        for action in ("buy_turret", "sell_turret", "upgrade_base"):
            handler = body("hud", f"_{action}")
            self.assertIn(f'_repeat_ready("{action}")', handler)
            self.assertLess(handler.index(f'_repeat_ready("{action}")'),
                            handler.index(f"battle.{action}"))
        self.assertIn("_action_guard_ms[key] = Time.get_ticks_msec() + REPEAT_GUARD_MS",
                      body("hud", "_arm_repeat"))

    def test_turret_purchase_ignores_unit_queue(self):
        check = body("battle", "can_buy_turret")
        self.assertNotIn("queue_capacity(", check)
        self.assertNotIn('"queue full"', check)
        self.assertIn('"turret slots full"', check)
        self.assertIn("population(side) + queue_of(side).size()", check)

    def test_camera_resize_reclamps(self):
        self.assertIn("size_changed.connect(_on_viewport_resized)",
                      body("battle", "_connect_viewport_resize"))
        self.assertIn("set_camera_x(camera_x)", body("battle", "_on_viewport_resized"))
        self.assertIn("_connect_viewport_resize()", body("battle", "_build_camera"))
        self.assertIn("over_panel", body("battle", "_pan_from_input"))

    def test_separated_bodies_stay_in_lane(self):
        separate = body("battle", "_separate")
        self.assertEqual(separate.count("clampf("), 4)
