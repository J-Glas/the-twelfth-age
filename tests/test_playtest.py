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
        cancel = body("hud", "_cancel_queued")
        self.assertLess(cancel.index("now <"), cancel.index("battle.cancel_queued"))
        self.assertIn("index, order_id)", cancel)
        rule = body("battle", "cancel_queued")
        self.assertLess(rule.index('entry["order_id"] != expected_id'), rule.index('["supplies"]'))

    def test_era_repeat_only_after_success(self):
        advance = body("hud", "_advance_era")
        self.assertRegex(advance, r"now >= _era_unlock_ms and battle.advance_era.*:\s+"
                                  r"_era_unlock_ms = now \+ REPEAT_GUARD_MS")

    def test_terminal_combat(self):
        for phase in ("fighters", "projectiles"):
            self.assertIn(f"_tick_{phase}(delta)\n\tif ended:\n\t\treturn", body("battle", "step"))
        self.assertRegex(body("battle", "_tick_fighters"), r"_turret_think\(f\)\s+if ended:\s+return")
        self.assertRegex(body("battle", "_tick_projectiles"), r"done.append\(p\)\s+if ended:\s+break")
        self.assertRegex(body("battle", "_apply_damage"), r"_kill\(e, attacker_side\)\s+if ended:\s+return")

    def test_footstep_cleanup(self):
        self.assertIn("\n\t_footstep_at.erase(f.uid)", body("battle", "_remove"))
