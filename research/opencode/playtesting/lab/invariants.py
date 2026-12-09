"""Invariant fuzzing for resources, population and entity state.

The brief asks for "invalid resource and population states".  There are two ways
to fail that: a legal action sequence can drive the state out of bounds, or an
illegal action can mutate the state before being refused.  This module tests
both, with randomised action sequences against the shipped ``Match`` API, and it
records the exact violation when one occurs.

It is deliberately not a copy of the simulator's unit tests: those check model
helpers in isolation. This drives the *public* action API the game calls, in
sequences a player can produce.
"""

from __future__ import annotations

import math
import random

ACTIONS = ("train", "advance", "turret", "upgrade", "repair", "step")


def _state_violations(match) -> list:
    out = []
    cap = match.population_cap()
    for side in (0, 1):
        state = match.economy[side]
        base = match.bases[side]
        supplies = match.supplies(side)
        if math.isnan(supplies) or math.isinf(supplies):
            out.append({"side": side, "kind": "supplies_non_finite",
                        "value": supplies})
        if supplies < -1e-6:
            out.append({"side": side, "kind": "supplies_negative",
                        "value": round(supplies, 6)})
        cap_supply = float(match.data.balance.get("economy", {}).get(
            "supply_cap", 1800))
        if supplies > cap_supply + 1e-6:
            out.append({"side": side, "kind": "supplies_above_cap",
                        "value": round(supplies, 3)})
        pop = match.population(side)
        if pop > cap:
            out.append({"side": side, "kind": "population_above_cap",
                        "value": pop, "cap": cap})
        if pop < 0:
            out.append({"side": side, "kind": "population_negative",
                        "value": pop})
        if math.isnan(base.health) or math.isinf(base.health):
            out.append({"side": side, "kind": "base_health_non_finite",
                        "value": base.health})
        if base.health < -1e-6:
            out.append({"side": side, "kind": "base_health_negative",
                        "value": round(base.health, 3)})
        if base.health > base.max_health + 1e-6:
            out.append({"side": side, "kind": "base_health_above_max",
                        "value": round(base.health, 3),
                        "max": round(base.max_health, 3)})
        if base.max_health <= 0:
            out.append({"side": side, "kind": "base_max_not_positive"})
        era_count = len(match.data.eras)
        if not 0 <= state.era_index < era_count:
            out.append({"side": side, "kind": "era_out_of_range",
                        "value": state.era_index})
        if math.isnan(state.experience) or state.experience < -1e-6:
            out.append({"side": side, "kind": "experience_invalid",
                        "value": state.experience})
        if len(match.queues[side]) > match.config.max_queue:
            out.append({"side": side, "kind": "queue_above_max",
                        "value": len(match.queues[side]),
                        "max": match.config.max_queue})
        slots = int(match.data.balance.get("battlefield", {}).get(
            "turret_max_slots", 3))
        if len(match.turrets_of(side)) > slots:
            out.append({"side": side, "kind": "turrets_above_slots",
                        "value": len(match.turrets_of(side)), "max": slots})
        for fighter in match.units_of(side) + match.turrets_of(side):
            if not all(math.isfinite(v) for v in (fighter.x, fighter.health)):
                out.append({"side": side, "kind": "entity_non_finite",
                            "uid": fighter.uid})
                break
    return out


def _snapshot(match) -> dict:
    return {
        "supplies": [match.supplies(0), match.supplies(1)],
        "era": [match.era_index(0), match.era_index(1)],
        "pop": [match.population(0), match.population(1)],
        "health": [match.bases[0].health, match.bases[1].health],
        "max": [match.bases[0].max_health, match.bases[1].max_health],
        "queue": [len(match.queues[0]), len(match.queues[1])],
        "turrets": [len(match.turrets_of(0)), len(match.turrets_of(1))],
        "upgrades": [match.economy[0].base_upgrades,
                     match.economy[1].base_upgrades],
        "xp": [match.economy[0].experience, match.economy[1].experience],
    }


def illegal_action_checks(data, cfg) -> list:
    """Every refusal must leave the state byte-for-byte unchanged."""
    from .harness import _import_sim
    _, _, Match = _import_sim()
    match = Match(data, cfg, seed=7, policies={0: None, 1: None})
    checks = []

    def attempt(label, fn, expect_refusal):
        before = _snapshot(match)
        ok = fn()
        after = _snapshot(match)
        unchanged = before == after
        if expect_refusal:
            passed = (not ok) and unchanged
        else:
            passed = bool(ok)
        checks.append({
            "label": label, "returned": ok,
            "expect_refusal": expect_refusal,
            "state_unchanged": unchanged, "pass": bool(passed),
            "before": before if not passed else None,
            "after": after if not passed else None,
        })

    # Broke: nothing is affordable and nothing may mutate state.
    match.economy[0].supplies = 0.0
    unit = data.roster(0)[0]
    attempt("train_without_supplies", lambda: match.train_unit(0, unit.id), True)
    attempt("turret_without_supplies", lambda: match.buy_turret(0), True)
    attempt("upgrade_without_supplies", lambda: match.upgrade_base(0), True)
    attempt("repair_without_supplies", lambda: match.repair_base(0), True)

    # Era gates: plenty of supplies but no experience.
    match.economy[0].supplies = 1e6
    match.economy[0].experience = 0.0
    attempt("advance_without_experience", lambda: match.advance_era(0), True)

    # Population: fill the cap, then the next purchase must be refused.
    match.economy[0].supplies = 1e6
    cheapest = min(data.roster(0), key=lambda u: u.cost)
    while match.can_train(0, cheapest.id)[0]:
        if not match.train_unit(0, cheapest.id):
            break
    attempt("train_at_population_cap", lambda: match.train_unit(0, cheapest.id),
            True)

    # Turret slots: fill them, then the next turret must be refused.
    slots = int(data.balance.get("battlefield", {}).get("turret_max_slots", 3))
    match2 = Match(data, cfg, seed=8, policies={0: None, 1: None})
    match2.economy[0].supplies = 1e6
    bought = 0
    while match2.buy_turret(0):
        bought += 1
        if bought > slots + 2:
            break
    before = _snapshot(match2)
    refused = match2.buy_turret(0)
    checks.append({"label": "turret_above_slots", "returned": refused,
                   "expect_refusal": True, "state_unchanged":
                       before == _snapshot(match2),
                   "pass": (not refused) and before == _snapshot(match2),
                   "turrets": len(match2.turrets_of(0)), "slots": slots})

    # A damaged base may not be "repaired" when the config disables repair.
    match3 = Match(data, cfg, seed=9, policies={0: None, 1: None})
    match3.economy[0].supplies = 1e6
    match3.bases[0].health = match3.bases[0].max_health * 0.5
    before = _snapshot(match3)
    refused = match3.repair_base(0)
    enabled = bool(getattr(cfg, "repair_enabled", False))
    checks.append({
        "label": "repair_when_disabled", "returned": refused,
        "expect_refusal": not enabled,
        "state_unchanged": before == _snapshot(match3),
        "pass": bool((not refused) and (before == _snapshot(match3)))
                if not enabled else bool(refused),
    })
    return checks


def fuzz(data, cfg, trials: int = 40, actions_per_trial: int = 120,
         seed: int = 1, dt_limit: float = 90.0) -> dict:
    """Random legal/illegal action sequences; report the first violations."""
    from .harness import _import_sim
    _, _, Match = _import_sim()
    rng = random.Random(seed)
    violations = []
    action_counts = {a: 0 for a in ACTIONS}
    refused = 0
    accepted = 0
    supply_cap = float(data.balance.get("economy", {}).get("supply_cap", 1800))
    for trial in range(trials):
        match = Match(data, cfg, seed=seed * 1000 + trial,
                      policies={0: None, 1: None})
        # Generous resources make the interesting guards (population, slots,
        # era gates) reachable; the supply guard is tested separately.  The
        # setup is clamped to the cap so the fuzz does not report its own
        # out-of-band write as an engine violation.
        match.economy[0].supplies = min(supply_cap, rng.choice(
            (0.0, 50.0, 300.0, 5000.0)))
        match.economy[1].supplies = min(supply_cap, rng.choice(
            (0.0, 120.0, 1500.0)))
        baseline = _state_violations(match)
        for _ in range(actions_per_trial):
            if match.ended:
                break
            action = rng.choice(ACTIONS)
            action_counts[action] += 1
            side = rng.choice((0, 1))
            if action == "step":
                match.step()
            elif action == "train":
                roster = match.data.roster(match.era_index(side))
                uid = rng.choice([u.id for u in roster])
                accepted += 1 if match.train_unit(side, uid) else 0
                refused += 0 if match.can_train(side, uid)[0] else 1
            elif action == "advance":
                if not match.advance_era(side):
                    refused += 1
                else:
                    accepted += 1
            elif action == "turret":
                if not match.buy_turret(side):
                    refused += 1
                else:
                    accepted += 1
            elif action == "upgrade":
                if not match.upgrade_base(side):
                    refused += 1
                else:
                    accepted += 1
            else:  # repair
                if not match.repair_base(side):
                    refused += 1
                else:
                    accepted += 1
            bad = [v for v in _state_violations(match) if v not in baseline]
            if bad:
                violations.append({"trial": trial, "time": match.match_time,
                                   "action": action, "side": side,
                                   "violations": bad})
                break
            if match.match_time > dt_limit:
                break
    return {
        "trials": trials, "actions": action_counts,
        "accepted": accepted, "refused": refused,
        "violations": violations,
        "ok": not violations,
    }
