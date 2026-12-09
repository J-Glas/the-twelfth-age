"""Candidate interventions, measured against the same exploit.

A finding is only useful if the fix can be measured. Each policy here changes
exactly one AI decision and nothing else, so the difference in the champion's
win rate is attributable to that decision.

These are *candidate* policies for the main agent to port into
``battle.gd::_ai_decide``; they are not applied to the game by this repository.
"""

from __future__ import annotations

from . import harness


def _legacy_class():
    from .harness import _import_sim
    return _import_sim()[0]


class UnitPriorityPolicy(_legacy_class()):
    """The shipped policy with the unit loop reordered by a score.

    Everything else (era reserve, one turret, hesitation) is the shipped
    behaviour, so a win-rate change is caused by the unit choice alone.
    """

    def __init__(self, score, name: str, reserve_enabled: bool = True,
                 reserve_near: float = 0.0) -> None:
        super().__init__()
        self.score = score
        self.name = name
        self.reserve_enabled = reserve_enabled
        # 0.0 = reserve the full era cost once the XP gate is met (shipped).
        # >0  = only reserve when supplies are already this close to the cost.
        self.reserve_near = reserve_near
        self.hesitation_multiplier = 0.0

    def decide(self, match, side, rng) -> None:
        if match.ended:
            return
        import random as _random

        army = len(match.units_of(side))
        next_cost = match.era_advance_cost(side)
        reserve = 0.0
        if next_cost > 0.0:
            if match.can_advance_era(side)[0] and (
                army >= match.config.ai_min_army_before_era
                or match.supplies(side) >= next_cost * 1.5
            ):
                if match.advance_era(side):
                    return
            if (self.reserve_enabled
                    and match.experience(side) >= match.era_advance_experience(side)):
                if self.reserve_near <= 0.0:
                    reserve = next_cost
                elif match.supplies(side) >= next_cost * self.reserve_near:
                    reserve = next_cost
        turret_after = float(match.data.balance.get("ai", {}).get(
            "turret_after_seconds", 120))
        max_turrets = int(match.data.balance.get("ai", {}).get(
            "max_turrets", 2))
        if match.match_time > turret_after:
            if (len(match.turrets_of(side)) < max_turrets
                    and match.can_buy_turret(side)[0]):
                cost = match.turret_row(side).cost
                if match.supplies(side) - reserve >= cost * 1.6:
                    if match.buy_turret(side):
                        return
        roster = sorted(match.data.roster(match.era_index(side)),
                        key=self.score, reverse=True)
        for unit in roster:
            if match.supplies(side) - reserve < unit.cost:
                continue
            if match.can_train(side, unit.id)[0]:
                match.train_unit(side, unit.id)
                return


def melee_first():
    """Prefer front-line units: damage per second per supply, melee bonus."""
    return UnitPriorityPolicy(
        lambda u: (u.damage / max(0.1, u.attack_interval)) / max(1, u.cost)
                  * (1.35 if u.attack_range < 40 else 1.0),
        "melee_first")


def melee_first_smart_reserve():
    """Best unit, and save for the era only when it is nearly affordable."""
    return UnitPriorityPolicy(
        lambda u: (u.damage / max(0.1, u.attack_interval)) / max(1, u.cost)
                  * (1.35 if u.attack_range < 40 else 1.0),
        "melee_first_smart_reserve", reserve_enabled=True, reserve_near=0.75)


def melee_first_no_reserve():
    """Both candidate changes at once: best unit, and no era saving."""
    return UnitPriorityPolicy(
        lambda u: (u.damage / max(0.1, u.attack_interval)) / max(1, u.cost)
                  * (1.35 if u.attack_range < 40 else 1.0),
        "melee_first_no_reserve", reserve_enabled=False)


def best_affordable():
    """The shipped loop, reversed: buy the most expensive unit it can afford."""
    return UnitPriorityPolicy(lambda u: u.cost, "best_affordable")


def ranged_first():
    """Control: prefer ranged units, which mirrors the shipped roster order."""
    return UnitPriorityPolicy(
        lambda u: u.attack_range + u.damage, "ranged_first")


def no_era_reserve():
    """Candidate economy policy: never bank supplies for an era advance."""
    Legacy = _legacy_class()

    class _NoReserve(Legacy):
        name = "no_era_reserve"
        hesitation_multiplier = 0.0

        def decide(self, match, side, rng) -> None:
            if match.ended:
                return
            roster = match.data.roster(match.era_index(side))
            for unit in roster:
                if match.can_train(side, unit.id)[0]:
                    match.train_unit(side, unit.id)
                    return
    return _NoReserve()


INTERVENTIONS = {
    "shipped": lambda: harness.honest_legacy(),
    "melee_first": melee_first,
    "melee_first_smart_reserve": melee_first_smart_reserve,
    "melee_first_no_reserve": melee_first_no_reserve,
    "best_affordable": best_affordable,
    "ranged_first": ranged_first,
    "no_era_reserve": no_era_reserve,
}
