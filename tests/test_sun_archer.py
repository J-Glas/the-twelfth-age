"""Source contracts for the Sun Archer's base follow-up, alongside sun_archer_role_check."""

import unittest

from checklib import SCRIPTS, function_body, load

BATTLE = (SCRIPTS / "battle.gd").read_text(encoding="utf-8")
THINK = function_body(BATTLE, "_unit_think")
FIRE = function_body(BATTLE, "_fire")
RELEASE = function_body(BATTLE, "_release_attack")


class SunArcherTests(unittest.TestCase):
    def test_only_early_ranged_units_can_charge(self):
        rows = load("units.json")["units"]
        enabled = [r["id"] for r in rows if r.get("base_followup_multiplier", 1) != 1]
        self.assertEqual(enabled, ["stone_slinger", "mythic_sun_archer", "iron_archer"])
        for unit_id in enabled:
            unit = next(r for r in rows if r["id"] == unit_id)
            self.assertEqual(unit["role"], "ranged")
            self.assertTrue(unit["projectile"])
            self.assertGreater(unit["base_followup_multiplier"], 1)
        self.assertIn('row.get("base_followup_multiplier", 1.0)', function_body(BATTLE, "_spawn_unit"))

    def test_every_other_base_shot_and_target_loss(self):
        self.assertIn("if target != f.target and f.pending_timer < 0.0:\n\t\tf.charging_base_shot = false", THINK)
        self.assertLess(THINK.index("f.charging_base_shot = false"), THINK.index("f.target = target"))
        self.assertIn('attacker.charging_base_shot and target.kind == "base"', FIRE)
        self.assertIn('attacker.base_followup_multiplier > 1.0 and target.kind == "base" and not charged', RELEASE)
        self.assertLess(FIRE.index("var charged"), FIRE.index("attacker.pending_charged = charged"))

    def test_bonus_travels_with_projectile(self):
        self.assertIn("var multiplier := attacker.base_followup_multiplier if charged else 1.0", RELEASE)
        self.assertIn('"damage": attacker.damage * multiplier', RELEASE)
        self.assertIn('target, float(p["damage"])', function_body(BATTLE, "_tick_projectiles"))

    def test_followup_waits_for_normal_cooldown(self):
        self.assertEqual(THINK.count("_fire(f, target)"), 1)
        self.assertIn('if target != null and f.cooldown <= 0.0:\n\t\tf.state = "attack"\n\t\t_fire(f, target)', THINK)
        self.assertEqual(FIRE.count("attacker.cooldown"), 1)
        self.assertIn("attacker.cooldown = attacker.attack_interval", FIRE)
        self.assertIn("f.charging_base_shot", function_body(BATTLE, "_sync_swing"))
        self.assertIn("f.cooldown", function_body(BATTLE, "_sync_swing"))
        self.assertIn("attacker.anim.frame =", RELEASE)


if __name__ == "__main__":
    unittest.main()
