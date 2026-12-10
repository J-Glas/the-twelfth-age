"""Regression tests derived from measured findings.

Two kinds of test live here:

* **Guards** pass today and must keep passing. They protect the invariants the
  laboratory verified: no invalid resource/population state, snapshot integrity,
  deterministic replay.
* **Tripwires** encode the *desired* property for a defect that currently
  exists. They are marked ``expectedFailure`` so the suite stays green while the
  defect is open; the moment someone fixes the defect, unittest reports
  "unexpected success" and the tripwire must be converted into a guard. That is
  the whole point: the fix cannot land silently.

Each test names the finding it protects (PT-Rxx, see REGRESSIONS.md).
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB_ROOT))

from lab import snapshot, harness, probes, invariants, metrics  # noqa: E402
from lab.strategies import Genome, GenomePolicy, build_archetypes  # noqa: E402

_SEEDS = list(range(1, 7))
_CACHE = {}


def data_and_cfg():
    if "cfg" not in _CACHE:
        snap = snapshot.load()
        data = snapshot.load_game_data(snap)
        _CACHE["snap"] = snap
        _CACHE["data"] = data
        # The lab's regression contract is with the production baseline as it ships
        # (snapshot.DEFAULT_BASELINE_COMMIT): attrition, the shipped era-up heal
        # formula and the shipped draw band included. "baseline" stays available for
        # comparing against the lab's original measurements.
        _CACHE["cfg"] = harness.config("shipped_efffda7", data)
    return _CACHE["data"], _CACHE["cfg"]


def run(strategy, seeds=_SEEDS, opponent=None):
    data, cfg = data_and_cfg()
    policy = strategy if hasattr(strategy, "decide") else GenomePolicy(
        build_archetypes()[strategy], name=strategy)
    return [harness.run_match(data, cfg, policy,
                              (opponent or harness.honest_legacy)(), seed,
                              strategy_name=getattr(policy, "name", "?"))
            for seed in seeds]


# --------------------------------------------------------------------------
# Guards: true today, must stay true
# --------------------------------------------------------------------------


class GuardTests(unittest.TestCase):
    def test_PT_G01_snapshot_is_clean_and_complete(self):
        snap = _CACHE.get("snap") or data_and_cfg() and _CACHE["snap"]
        self.assertEqual(snap.source, "git", "the lab must read a committed snapshot")
        self.assertEqual(sorted(snap.blobs), sorted(snapshot.DATA_FILES))
        for name, info in snap.blobs.items():
            self.assertEqual(len(info["sha256"]), 64, name)
            self.assertGreater(info["bytes"], 100, name)

    def test_PT_G02_illegal_actions_are_refused_without_mutation(self):
        data, cfg = data_and_cfg()
        checks = invariants.illegal_action_checks(data, cfg)
        failed = [c for c in checks if not c["pass"]]
        self.assertEqual(failed, [], "refusals mutated state: %r" % failed)

    def test_PT_G03_random_action_fuzz_keeps_state_valid(self):
        data, cfg = data_and_cfg()
        result = invariants.fuzz(data, cfg, trials=25, actions_per_trial=100,
                                 seed=99)
        self.assertTrue(result["ok"], result["violations"][:3])
        self.assertGreater(result["accepted"], 10,
                           "the fuzz never reached a successful action")

    def test_PT_G04_turrets_consume_population_and_cap_is_enforced(self):
        data, cfg = data_and_cfg()
        pop = probes.probe_population(data, cfg)
        self.assertTrue(pop["turret_contributes_population"])
        self.assertTrue(pop["train_refused_at_cap"])
        self.assertFalse(pop["population_exceeded"])

    def test_PT_G05_replays_are_deterministic(self):
        data, cfg = data_and_cfg()
        a = run("rush_melee", seeds=[3])[0]
        b = run("rush_melee", seeds=[3])[0]
        self.assertEqual(a.winner, b.winner)
        self.assertAlmostEqual(a.duration, b.duration, 3)
        self.assertEqual(a.player["trained"], b.player["trained"])

    def test_PT_G06_supplies_never_go_negative_or_above_cap(self):
        data, cfg = data_and_cfg()
        result = invariants.fuzz(data, cfg, trials=15, actions_per_trial=80,
                                 seed=1234)
        kinds = {v["kind"] for entry in result["violations"]
                 for v in entry["violations"]}
        self.assertFalse({"supplies_negative", "supplies_above_cap"} & kinds)

    def test_PT_G07_era_curve_advances(self):
        """Mirror play must still climb the era ladder: the gates are reachable."""
        data, cfg = data_and_cfg()
        runs = [harness.run_match(data, cfg, harness.honest_legacy(),
                                  harness.honest_legacy(), seed)
                for seed in (1, 2)]
        curve = metrics.era_curve(runs)
        self.assertIn("300", curve)
        self.assertGreaterEqual(
            curve["300"]["median_era"], 2,
            "shipped AI mirror play had not reached era 2 at 300 s")


# --------------------------------------------------------------------------
# Tripwires: the defect exists today; the test says what should be true
# --------------------------------------------------------------------------


class ExploitTripwires(unittest.TestCase):
    @unittest.expectedFailure
    def test_PT_R01_shipped_ai_survives_the_first_wave(self):
        """PT-R01: no strategy should destroy the AI base inside 90 s."""
        runs = run("rush_melee")
        fast_wins = [r for r in runs
                     if r.winner == "player" and r.duration < 90]
        self.assertEqual(fast_wins, [],
                         "the player destroyed the AI base inside 90 s in "
                         "%d/%d matches" % (len(fast_wins), len(runs)))

    @unittest.expectedFailure
    def test_PT_R02_ai_first_purchase_is_not_its_weakest_unit(self):
        """PT-R02: the AI's opening purchases must not be the losing unit.

        At the efffda7 re-baseline the root cause transformed, not healed: the
        shipped policy now trains the most expensive affordable unit (cost-
        descending roster), and at era 0 that is still the hunter (cost 30 over
        the sling's 26 and the club's 20). The measured defect is the same shape
        as the old one — the opening unit loses the duel the melee wins — but
        the lever is now "cost is not a value function", not roster order.
        """
        data, cfg = data_and_cfg()
        order = probes.probe_ai_purchase_order(data, cfg, seeds=range(1))
        first = order["first_choice"]
        self.assertNotEqual(
            first, "prehistoric_hunter",
            "the AI opens with the hunter, which loses every mono duel")

    def test_PT_R03_ranged_units_are_competitive(self):
        """PT-R03: a mono ranged strategy must not be strictly dominated.

        Promoted to a guard at the efffda7 re-baseline: the production changes
        (rifle damage 22, hunter health 62, base guard 100/14/1.2) made the
        hunter and sling mono strategies win 6/6 against the shipped AI, where
        they lost every match at the old baseline. The guarantee kept is the one
        the tripwire demanded: at least one ranged mono strategy is competitive.
        """
        results = {}
        for unit in ("prehistoric_hunter", "prehistoric_ranged",
                     "medieval_archer"):
            runs = run("mono:" + unit)
            results[unit] = sum(1 for r in runs if r.winner == "player")
        self.assertGreaterEqual(
            max(results.values()), 3,
            "every ranged mono strategy lost nearly every match: %r" % results)

    def test_PT_R04_era_advance_is_not_a_free_full_repair(self):
        """PT-R04: advancing must not restore more than half the new maximum.

        Promoted to a guard at the efffda7 re-baseline: the shipped rule heals a
        fraction of the *missing* health (balance.json -> base.
        era_advance_heal_fraction = 0.0), so every measured advance restores 0
        of the new maximum. The tripwire's bar (<= 50 %) is kept deliberately
        loose: the rule may legitimately heal *something* one day, and the
        moment it heals more than half the pool this guard goes red again.
        """
        data, cfg = data_and_cfg()
        probe = probes.probe_era_heal(data, cfg)
        worst = max(r["healed_fraction_of_new_max"] for r in probe["rows"])
        self.assertLessEqual(
            worst, 0.5,
            "an era advance restored %.0f%% of the base" % (100 * worst))

    def test_PT_R05_no_single_archetype_beats_all_others(self):
        """PT-R05: no scripted strategy should beat every other archetype.

        Promoted to a guard at the efffda7 re-baseline: turret_spam went from
        7/7 archetype sweeps to 6 of 14 matchup matches, and no archetype wins
        more than 6 of its 14 (2 seeds x 7 opponents). The guarantee kept is
        "no clean sweep", measured over every ordered pair.
        """
        data, cfg = data_and_cfg()
        table = build_archetypes()
        names = [n for n in table if not n.startswith("mono:")]
        wins = {}
        for a in names:
            total = 0
            for b in names:
                if a == b:
                    continue
                runs = [harness.run_match(
                    data, cfg, GenomePolicy(table[a], name=a),
                    GenomePolicy(table[b], name=b), seed)
                    for seed in (1, 2)]
                total += sum(1 for r in runs if r.winner == "player")
            wins[a] = total
        best = max(wins, key=wins.get)
        self.assertLess(
            wins[best], 2 * (len(names) - 1),
            "%s beat %d/%d matchup matches" % (
                best, wins[best], 2 * (len(names) - 1)))

    @unittest.expectedFailure
    def test_PT_R06_units_above_era_two_are_reachable_in_normal_play(self):
        """PT-R06: composed strategies should use more than the first era."""
        data, cfg = data_and_cfg()
        reach = probes.probe_unit_reachability(data, cfg, seeds=range(2))
        never = set(reach["never_trained_by_archetypes"])
        late = {u.id for u in data.units.values() if u.era_index >= 2}
        self.assertLessEqual(
            len(never & late), 0,
            "units above era 2 never bought by any archetype: %r"
            % sorted(never & late))

    @unittest.expectedFailure
    def test_PT_R07_attrition_tie_is_lane_symmetric(self):
        """PT-R07: an equal-fraction attrition endgame must not be a lane.

        The shipped ``battle.gd::_tick_attrition`` resolves the step where
        either base would fall by comparing remaining fractions with `<=`, so
        a fully-mirrored endgame - both bases equally healthy, neither side
        able to push - is decided by which side of the lane the player
        occupies. Measured at this baseline: the game's own 5-seed AI mirror
        reports 4 defeats to 1 victory, and 10 of 28 archetype pairs produce
        no winner in either direction (FINDINGS F4): whoever plays the player
        side loses. A fair rule would resolve an exact tie some other way -
        kill counts, or a seeded coin flip - so across seeds the player side
        is not always the one that falls.
        """
        data, cfg = data_and_cfg()
        from lab.harness import _import_sim
        _, _, Match = _import_sim()
        enemy_wins = 0
        for seed in range(1, 13):
            match = Match(data, cfg, seed=seed,
                          policies={0: None, 1: None})
            while not match.ended and match.match_time \
                    < cfg.attrition_start_seconds - cfg.dt:
                match.step()
            while not match.ended:
                match.step()
            if match.result == "defeat":
                enemy_wins += 1
        self.assertLess(
            enemy_wins, 12,
            "the attrition endgame dropped the player-side base on %d/12 "
            "seeds with both bases equally healthy: the tie-break is a "
            "lane, not a rule" % enemy_wins)


if __name__ == "__main__":
    unittest.main(verbosity=2)
