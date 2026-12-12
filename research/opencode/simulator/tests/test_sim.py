"""Unit and invariant tests for the independent simulator.

Run:
    python -m unittest discover -s research/opencode/simulator/tests -v
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import age_sim  # noqa: E402
from age_sim import Match, config_by_name, load_game_data  # noqa: E402
from age_sim.ai import MonoPolicy, PassivePolicy, policy_by_name  # noqa: E402
from age_sim.combat import simulate_duel  # noqa: E402


DATA = load_game_data()


class TestData(unittest.TestCase):
    def test_shipment_schema(self) -> None:
        self.assertEqual(len(DATA.units), 12)
        self.assertEqual(DATA.era_count(), 5)
        self.assertEqual([e.index for e in DATA.eras], [0, 1, 2, 3, 4])
        for unit in DATA.units.values():
            self.assertGreater(unit.cost, 0)
            self.assertGreater(unit.health, 0)
            self.assertGreater(unit.attack_interval, 0)
            self.assertIn(unit.armor_class, age_sim.ARMOR_CLASSES)
            self.assertIn(unit.attack_type, age_sim.ATTACK_TYPES)

    def test_fingerprint_is_stable(self) -> None:
        first = age_sim.data_fingerprint(DATA)
        second = age_sim.data_fingerprint(DATA)
        self.assertEqual(first["sha256"], second["sha256"])
        self.assertEqual(first["units"], 12)

    def test_counter_table_shape(self) -> None:
        self.assertEqual(age_sim.validate_counter_table(age_sim.COUNTER_TABLE_V1), [])
        self.assertEqual(age_sim.validate_counter_table({}), [
            *[f"missing attack type {a}" for a in age_sim.ATTACK_TYPES]
        ])

    def test_scenarios_construct(self) -> None:
        for name in age_sim.ALL_SCENARIOS:
            cfg = config_by_name(name, DATA)
            self.assertEqual(cfg.name, name)
            self.assertGreaterEqual(cfg.dt, 0.02)
            self.assertGreater(cfg.time_limit_seconds, 0)


class TestDuel(unittest.TestCase):
    def test_determinism(self) -> None:
        cfg = config_by_name("baseline", DATA)
        a = simulate_duel(DATA.units["prehistoric_melee"], DATA.units["prehistoric_hunter"],
                          cfg, seed=42)
        b = simulate_duel(DATA.units["prehistoric_melee"], DATA.units["prehistoric_hunter"],
                          cfg, seed=42)
        self.assertEqual(a, b)

    def test_same_unit_mirror_has_no_systematic_winner(self) -> None:
        cfg = config_by_name("baseline", DATA)
        unit = DATA.units["medieval_knight"]
        results = [simulate_duel(unit, unit, cfg, seed=i) for i in range(40)]
        wins_a = sum(1 for r in results if r.winner == "a")
        wins_b = sum(1 for r in results if r.winner == "b")
        # A true mirror may double-KO (draw) or split; it must never be one-sided.
        self.assertLessEqual(abs(wins_a - wins_b), 4,
                             f"mirror is biased: {wins_a}/{wins_b}")
        for result in results:
            self.assertAlmostEqual(result.hp_a, result.hp_b, places=3)

    def test_armor_table_direction(self) -> None:
        cfg = config_by_name("depth_v1", DATA)
        self.assertGreater(cfg.multiplier("impact", "heavy"), cfg.multiplier("cut", "heavy"))
        self.assertGreater(cfg.multiplier("cut", "light"), cfg.multiplier("impact", "light"))
        self.assertGreater(cfg.multiplier("blast", "structure"), cfg.multiplier("pierce", "structure"))

    def test_armor_changes_measured_damage(self) -> None:
        # The tier-5 heavy still wins; the point is that the impact attacker deals more
        # damage before dying when the counter table is enabled.
        base = config_by_name("baseline", DATA)
        depth = config_by_name("depth_v1", DATA)
        heavy = DATA.units["futuristic_heavy"]
        impact = DATA.units["prehistoric_ranged"]
        base_result = simulate_duel(impact, heavy, base, seed=3)
        depth_result = simulate_duel(impact, heavy, depth, seed=3)
        self.assertGreater(depth_result.damage_a, base_result.damage_a)


class TestMatch(unittest.TestCase):
    def test_determinism(self) -> None:
        cfg = config_by_name("baseline", DATA)
        def run() -> dict:
            match = Match(DATA, cfg, seed=7, policies={
                0: policy_by_name("balanced"), 1: policy_by_name("balanced")
            })
            match.run()
            return match.snapshot()
        self.assertEqual(run(), run())

    def test_no_supplies_means_no_unit(self) -> None:
        cfg = config_by_name("baseline", DATA)
        match = Match(DATA, cfg, seed=1, policies={0: PassivePolicy(), 1: PassivePolicy()})
        match.economy[0].supplies = 0.0
        self.assertFalse(match.train_unit(0, "prehistoric_melee"))
        self.assertEqual(match.economy[0].supplies, 0.0)
        self.assertEqual(len(match.units_of(0)), 0)

    def test_population_cap(self) -> None:
        cfg = config_by_name("baseline", DATA)
        match = Match(DATA, cfg, seed=1, policies={0: PassivePolicy(), 1: PassivePolicy()})
        match.economy[0].supplies = 1_000_000.0
        trained = 0
        while match.train_unit(0, "prehistoric_melee") and trained < 100:
            trained += 1
        self.assertEqual(trained, cfg.population_cap)
        self.assertEqual(match.population(0), cfg.population_cap)

    def test_turret_slot_reuse_does_not_overlap(self) -> None:
        cfg = config_by_name("baseline", DATA)
        match = Match(DATA, cfg, seed=1, policies={0: PassivePolicy(), 1: PassivePolicy()})
        match.economy[0].supplies = 1_000_000.0
        for _ in range(3):
            self.assertTrue(match.buy_turret(0))
        slots = sorted(t.slot for t in match.turrets_of(0))
        self.assertEqual(slots, [0, 1, 2])
        # Destroy the middle turret, then buy again: the lowest free slot must be reused,
        # and the new turret must not share an x with a living one.
        middle = next(t for t in match.turrets_of(0) if t.slot == 1)
        match._kill(middle, 1)
        self.assertNotIn(middle, match.entities, "a dead turret must leave the entity list")
        self.assertTrue(match.buy_turret(0))
        living = match.turrets_of(0)
        self.assertEqual(sorted(t.slot for t in living), [0, 1, 2])
        xs = [t.x for t in living]
        self.assertEqual(len(xs), len(set(xs)), "turrets must not share a position")

    def test_time_limit_ends_match(self) -> None:
        cfg = config_by_name("baseline", DATA)
        cfg.time_limit_seconds = 5.0
        match = Match(DATA, cfg, seed=1, policies={0: PassivePolicy(), 1: PassivePolicy()})
        match.run()
        self.assertTrue(match.ended)
        self.assertEqual(match.ended_by, "time")

    def test_base_repair(self) -> None:
        cfg = config_by_name("depth_v1", DATA)
        match = Match(DATA, cfg, seed=1, policies={0: PassivePolicy(), 1: PassivePolicy()})
        match.economy[0].supplies = 10_000.0
        base = match.bases[0]
        base.health = base.max_health * 0.5
        before = base.health
        self.assertTrue(match.repair_base(0))
        self.assertGreater(base.health, before)
        self.assertLess(base.health, base.max_health + 0.001)

    def test_ability_cost_and_cooldown(self) -> None:
        cfg = config_by_name("depth_v1", DATA)
        match = Match(DATA, cfg, seed=1, policies={0: PassivePolicy(), 1: PassivePolicy()})
        match.economy[0].supplies = 10_000.0
        before = match.supplies(0)
        self.assertTrue(match.use_ability(0, "rally"))
        self.assertLess(match.supplies(0), before)
        self.assertFalse(match.use_ability(0, "rally"), "cooldown must refuse a second use")

    def test_upkeep_reduces_net_income(self) -> None:
        cfg = config_by_name("depth_v1", DATA)
        match = Match(DATA, cfg, seed=1, policies={0: PassivePolicy(), 1: PassivePolicy()})
        match.economy[0].supplies = 10_000.0
        match.train_unit(0, "futuristic_heavy") if match.era_index(0) else None
        # Force a legal high-tier unit so upkeep is measurable.
        match.economy[0].era_index = 4
        match.economy[0].supplies = 10_000.0
        match.train_unit(0, "futuristic_heavy")
        before = match.supplies(0)
        match._tick_economy(1.0)
        gross = DATA.era(4).supply_per_second
        gained = match.supplies(0) - before
        self.assertLess(gained, gross + 0.001)
        self.assertGreater(match.economy[0].upkeep_paid, 0.0)

    def test_population_cost_is_respected(self) -> None:
        from age_sim.data import with_extended_units
        extended = with_extended_units(DATA)
        cfg = config_by_name("defense_v7", extended)
        match = Match(extended, cfg, seed=1, policies={0: PassivePolicy(), 1: PassivePolicy()})
        match.economy[0].supplies = 1_000_000.0
        match.economy[0].era_index = 2
        # A trebuchet costs 3 population. With 10 used, it cannot fit in a 12 cap.
        for _ in range(10):
            match._spawn_unit(0, extended.units["prehistoric_melee"])
        self.assertEqual(match.population(0), 10)
        ok, _ = match.can_train(0, "medieval_trebuchet")
        self.assertFalse(ok, "10 used + 3 cost must exceed a 12 cap")
        self.assertFalse(match.train_unit(0, "medieval_trebuchet"))

    def test_build_queue_delays_spawn(self) -> None:
        from age_sim.data import with_extended_units
        extended = with_extended_units(DATA)
        cfg = config_by_name("defense_v7", extended)
        match = Match(extended, cfg, seed=1, policies={0: PassivePolicy(), 1: PassivePolicy()})
        match.economy[0].supplies = 1_000_000.0
        self.assertTrue(match.train_unit(0, "prehistoric_melee"))
        self.assertEqual(len(match.units_of(0)), 0, "the unit is queued, not spawned")
        self.assertEqual(len(match.queues[0]), 1)
        for _ in range(100):
            match.step(0.1)
        self.assertEqual(len(match.units_of(0)), 1, "the unit spawns after its build time")
        self.assertEqual(len(match.queues[0]), 0)

    def test_overtime_never_draws_when_kills_differ(self) -> None:
        from age_sim.data import with_extended_units
        extended = with_extended_units(DATA)
        cfg = config_by_name("defense_v7", extended)
        cfg.time_limit_seconds = 2.0
        cfg.overtime_seconds = 2.0
        match = Match(extended, cfg, seed=1, policies={0: PassivePolicy(), 1: PassivePolicy()})
        match.economy[0].kills = 1
        match.run()
        self.assertTrue(match.ended)
        self.assertNotEqual(match.result, "draw", "a kill-count difference decides overtime")

    def test_no_negative_supplies(self) -> None:
        cfg = config_by_name("depth_v1", DATA)
        match = Match(DATA, cfg, seed=3, policies={
            0: policy_by_name("rusher"), 1: policy_by_name("economist")
        })
        for _ in range(2000):
            match.step()
            self.assertGreaterEqual(match.supplies(0), -0.001)
            self.assertGreaterEqual(match.supplies(1), -0.001)
            if match.ended:
                break


class TestPolicies(unittest.TestCase):
    def test_all_personalities_construct(self) -> None:
        for name in age_sim.PERSONALITIES:
            policy = policy_by_name(name)
            self.assertTrue(hasattr(policy, "decide"))
            self.assertEqual(policy.name, name)

    def test_personalities_are_not_identical(self) -> None:
        ids = set()
        for p in age_sim.PERSONALITIES.values():
            key = (p.aggression, p.economy, p.tech, p.adaptation, p.siege)
            self.assertNotIn(key, ids, f"duplicate personality weights for {p.id}")
            ids.add(key)

    def test_mono_policy_only_trains_its_unit(self) -> None:
        cfg = config_by_name("baseline", DATA)
        cfg.starting_era = 2
        cfg.starting_supplies = 2000
        match = Match(DATA, cfg, seed=2, policies={
            0: MonoPolicy("medieval_knight"), 1: PassivePolicy()
        })
        for _ in range(600):
            match.step()
        composition = match.economy[0].composition
        self.assertTrue(composition)
        self.assertEqual(set(composition), {"medieval_knight"})

    def test_legacy_policy_trains(self) -> None:
        from age_sim.ai import LegacyPolicy
        cfg = config_by_name("baseline", DATA)
        match = Match(DATA, cfg, seed=1, policies={
            0: LegacyPolicy(), 1: PassivePolicy()
        })
        for _ in range(120):
            match.step()
        self.assertGreater(len(match.units_of(0)), 0, "the shipped-policy model must train")

    def test_policy_never_exceeds_cap(self) -> None:
        cfg = config_by_name("baseline", DATA)
        match = Match(DATA, cfg, seed=4, policies={
            0: policy_by_name("rusher"), 1: policy_by_name("rusher")
        })
        for _ in range(4000):
            match.step()
            self.assertLessEqual(match.population(0), cfg.population_cap)
            self.assertLessEqual(match.population(1), cfg.population_cap)
            if match.ended:
                break


class TestEraPoolFloor(unittest.TestCase):
    """The era advance's pool rule: the shipped overwrite vs the floor candidate.

    battle.gd::advance_era resets the pool to the next era's flat value, which
    discards purchased reinforcement above it; the era-pool-floor candidate
    treats the flat value as a floor. The shipped rule stays the simulator's
    default so baseline numbers are comparable.
    """

    def _prepared_match(self, floor: bool):
        cfg = config_by_name("shipped_efffda7", DATA)
        cfg.era_pool_floor = floor
        match = Match(DATA, cfg, seed=1,
                      policies={0: PassivePolicy(), 1: PassivePolicy()})
        match.economy[0].supplies = 10_000.0
        match.economy[0].experience = 10_000.0
        return match

    def test_shipped_rule_discards_purchased_pool(self) -> None:
        match = self._prepared_match(floor=False)
        base = match.bases[0]
        for _ in range(3):
            self.assertTrue(match.upgrade_base(0))
        purchased = base.max_health
        self.assertGreater(purchased, match.data.era(1).base_health,
                            "three purchases must lift the pool above the "
                            "next era's flat value for the discard to bite")
        self.assertTrue(match.advance_era(0))
        self.assertEqual(base.max_health, match.data.era(1).base_health)
        self.assertLess(base.max_health, purchased,
                        "the shipped overwrite discards purchased pool")

    def test_floor_keeps_purchased_pool(self) -> None:
        match = self._prepared_match(floor=True)
        base = match.bases[0]
        for _ in range(3):
            self.assertTrue(match.upgrade_base(0))
        purchased = base.max_health
        self.assertTrue(match.advance_era(0))
        self.assertAlmostEqual(base.max_health, purchased, places=3)

    def test_floor_preserves_the_top_up_path(self) -> None:
        # Two purchases stay below the next era's flat pool, so both rules
        # must top the pool up to the flat value identically.
        for floor in (False, True):
            with self.subTest(floor=floor):
                match = self._prepared_match(floor=floor)
                base = match.bases[0]
                for _ in range(2):
                    self.assertTrue(match.upgrade_base(0))
                self.assertLess(base.max_health,
                                match.data.era(1).base_health)
                self.assertTrue(match.advance_era(0))
                self.assertEqual(base.max_health,
                                 match.data.era(1).base_health)


class TestExperimentsShape(unittest.TestCase):
    def test_duel_matrix_shape(self) -> None:
        from age_sim.experiments import run_duel_matrix
        cfg = config_by_name("baseline", DATA)
        payload = run_duel_matrix(DATA, cfg, trials=2)
        self.assertEqual(payload["kind"], "duel_matrix")
        self.assertEqual(len(payload["cells"]), 12 * 11)
        self.assertIn("prehistoric_melee", payload["summary"])
        json.dumps(payload)

    def test_match_summary_shape(self) -> None:
        from age_sim.experiments import run_match_set, summarise_match_set
        cfg = config_by_name("baseline", DATA)
        cfg.time_limit_seconds = 30.0
        payload = run_match_set(DATA, cfg, "balanced", "rusher", seeds=range(2))
        summary = summarise_match_set(payload)
        self.assertEqual(summary["matches"], 2)
        self.assertIn("win_rate", summary)
        self.assertIn("duration_p50", summary)


if __name__ == "__main__":
    unittest.main()
