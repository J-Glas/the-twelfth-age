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
        guard = 'if expected_id >= 0 and entry.get("order_id") != expected_id:\n\t\treturn false'
        self.assertLess(rule.index(guard), rule.index('["supplies"]'))

    def test_match_menu_requires_explicit_exit_or_restart(self):
        bar = body("hud", "_bottom_bar")
        self.assertIn('"Match menu", func() -> void: battle.toggle_pause()', bar)
        self.assertNotIn("battle.restart()", bar)
        self.assertNotIn("_to_menu()", bar)
        sheet = body("hud", "_build_pause_sheet")
        self.assertIn("battle.restart()", sheet)
        self.assertIn("_to_menu()", sheet)

    def test_space_does_not_activate_focused_recruit(self):
        event = body("hud", "_input")
        self.assertIn("event.keycode == KEY_SPACE", event)
        self.assertIn("set_input_as_handled()", event)
        self.assertIn("handle_key_code(KEY_SPACE)", body("hud", "_handle_keys"))

    def test_turret_repeat_only_after_success(self):
        self.assertRegex(body("hud", "_buy_turret"),
                         r"now >= _turret_unlock_ms and battle.buy_turret.*:\s+"
                         r"_turret_unlock_ms = now \+ REPEAT_GUARD_MS")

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

    def test_era_xp_progress_bar_and_card_highlight(self):
        # Issue #17 UX batch: the player status strip carries a visible XP progress bar
        # toward the next era (PR #29's XP-only advance), the hovered/focused unit card is
        # marked on its face, the pause-sheet key hint matches the cumulative 1-9 roster,
        # and the Sell button says when no turret is mounted.
        hud = (SCRIPTS / "hud.gd").read_text(encoding="utf-8")
        build = body("hud", "_build")
        self.assertIn("_xp_bar = _xp_progress_bar(player_stack)", build)
        self.assertIn('bar.name = "XpBar"', body("hud", "_xp_progress_bar"))
        refresh = body("hud", "_refresh")
        self.assertIn("_xp_bar.value", refresh)
        self.assertIn("battle.era_advance_experience(Battle.SIDE_PLAYER)", refresh)
        self.assertIn("_xp_bar", body("hud", "_apply_era_theme"))
        self.assertIn("set_active", body("hud", "_show_focus_hint"))
        card = (SCRIPTS / "roster_card.gd").read_text(encoding="utf-8")
        self.assertIn("func set_active(", card)
        self.assertIn("Pixel.focus_ring", card)
        self.assertIn("1-9 Train", hud)
        self.assertNotIn("1-3 Train", hud)
        self.assertIn("No turret is mounted right now.", refresh)

    def test_defense_tooltips_show_current_prices(self):
        refresh = body("hud", "_refresh")
        self.assertIn('_base_button.tooltip_text = ("Reinforce [B] - %d gold', refresh)
        self.assertIn("battle.base_upgrade_cost(Battle.SIDE_PLAYER)", refresh)
        self.assertIn("repair damage", refresh)
        self.assertIn("battle.turret_row(Battle.SIDE_PLAYER)", refresh)
        self.assertIn('_turret_button.tooltip_text = ("Turret [Q] - %d gold', refresh)
        self.assertIn('int(turret["cost"])', refresh)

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
