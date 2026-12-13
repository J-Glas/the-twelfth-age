"""Source contracts for the Sun Archer's base follow-up, alongside sun_archer_role_check."""

import unittest

from checklib import SCRIPTS, function_body, load

BATTLE = (SCRIPTS / "battle.gd").read_text(encoding="utf-8")
THINK = function_body(BATTLE, "_unit_think")
FIRE = function_body(BATTLE, "_fire")


class SunArcherTests(unittest.TestCase):
    def test_only_archer_can_charge(self):
        rows = load("units.json")["units"]
        enabled = [r["id"] for r in rows if r.get("base_followup_multiplier", 1) != 1]
        self.assertEqual(enabled, ["mythic_sun_archer"])
        archer = next(r for r in rows if r["id"] == enabled[0])
        self.assertTrue(archer["projectile"])
        self.assertGreater(archer["base_followup_multiplier"], 1)
        self.assertIn('row.get("base_followup_multiplier", 1.0)', function_body(BATTLE, "_spawn_unit"))

    def test_every_other_base_shot_and_target_loss(self):
        self.assertIn("if target != f.target:\n\t\tf.charging_base_shot = false", THINK)
        self.assertLess(THINK.index("f.charging_base_shot = false"), THINK.index("f.target = target"))
        self.assertIn('attacker.charging_base_shot and target.kind == "base"', FIRE)
        self.assertIn('attacker.base_followup_multiplier > 1.0 and target.kind == "base" and not charged', FIRE)
        self.assertLess(FIRE.index("var charged"), FIRE.index("attacker.charging_base_shot ="))

    def test_bonus_travels_with_projectile(self):
        self.assertIn("var multiplier := attacker.base_followup_multiplier if charged else 1.0", FIRE)
        self.assertIn('"damage": attacker.damage * multiplier', FIRE)
        self.assertIn('target, float(p["damage"])', function_body(BATTLE, "_tick_projectiles"))

    def test_followup_waits_for_normal_cooldown(self):
        self.assertEqual(THINK.count("_fire(f, target)"), 1)
        self.assertIn('if target != null and f.cooldown <= 0.0:\n\t\tf.state = "attack"\n\t\t_fire(f, target)', THINK)
        self.assertEqual(FIRE.count("attacker.cooldown"), 1)
        self.assertIn("attacker.cooldown = attacker.attack_interval", FIRE)
        self.assertIn("f.charging_base_shot and f.cooldown", function_body(BATTLE, "_sync_views"))
        self.assertIn("attacker.anim.frame =", FIRE)


if __name__ == "__main__":
    unittest.main()
