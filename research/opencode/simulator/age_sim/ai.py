"""Opponent policies.

All policies act through the same public purchase/era/turret/ability methods the player
uses. There is no resource multiplier, no free unit and no hidden income. Difficulty is
expressed as decision quality (reaction interval, mistake rate, adaptation, reserve
discipline), which is the property the design requires.

The six required personalities are data, not code branches: ``PERSONALITIES`` holds their
weights, and ``Policy`` is one utility loop over those weights.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from .configs import ABILITIES
from .match import Match, SIDE_PLAYER
from .model import ARMOR_CLASSES, ATTACK_TYPES, Unit


@dataclass(frozen=True)
class Personality:
    id: str
    name: str
    aggression: float
    economy: float
    tech: float
    adaptation: float
    siege: float
    ability: float
    diversity: float
    reserve_ratio: float
    min_army: int
    max_turrets: int
    repair_threshold: float
    think_interval_multiplier: float = 1.0
    hesitation_multiplier: float = 1.0
    mistake_chance: float = 0.0
    prefer_cheap: float = 0.0
    description: str = ""


PERSONALITIES: dict[str, Personality] = {
    "rusher": Personality(
        id="rusher", name="Aggressive Rush",
        aggression=0.95, economy=0.10, tech=0.20, adaptation=0.35, siege=0.10,
        ability=0.45, diversity=0.15, reserve_ratio=0.35, min_army=2, max_turrets=0,
        repair_threshold=0.25, think_interval_multiplier=0.90, mistake_chance=0.03,
        prefer_cheap=0.55,
        description="Spends almost everything on cheap units and attacks before the opponent stabilises.",
    ),
    "economist": Personality(
        id="economist", name="Defensive Economy",
        aggression=0.35, economy=0.95, tech=0.55, adaptation=0.45, siege=0.25,
        ability=0.55, diversity=0.55, reserve_ratio=1.00, min_army=3, max_turrets=3,
        repair_threshold=0.70, think_interval_multiplier=1.05, mistake_chance=0.02,
        description="Builds turrets and base upgrades, repairs, and only pushes with a paid-for army.",
    ),
    "balanced": Personality(
        id="balanced", name="Balanced Progression",
        aggression=0.55, economy=0.55, tech=0.55, adaptation=0.55, siege=0.45,
        ability=0.60, diversity=0.55, reserve_ratio=1.00, min_army=3, max_turrets=2,
        repair_threshold=0.50, think_interval_multiplier=1.0, mistake_chance=0.02,
        description="The reference opponent: army, economy and era are kept in proportion.",
    ),
    "technologist": Personality(
        id="technologist", name="Technology Rush",
        aggression=0.40, economy=0.30, tech=0.98, adaptation=0.50, siege=0.35,
        ability=0.65, diversity=0.45, reserve_ratio=1.20, min_army=2, max_turrets=1,
        repair_threshold=0.45, think_interval_multiplier=0.95, mistake_chance=0.02,
        description="Banks supplies and experience toward the next era, accepting a smaller army.",
    ),
    "counter": Personality(
        id="counter", name="Counter-Unit Adaptation",
        aggression=0.55, economy=0.45, tech=0.55, adaptation=1.00, siege=0.40,
        ability=0.65, diversity=0.75, reserve_ratio=1.00, min_army=3, max_turrets=2,
        repair_threshold=0.50, think_interval_multiplier=0.85, mistake_chance=0.01,
        description="Reads the enemy's armour mix and buys the unit that beats it.",
    ),
    "siege": Personality(
        id="siege", name="Siege-Focused",
        aggression=0.45, economy=0.35, tech=0.55, adaptation=0.40, siege=1.00,
        ability=0.50, diversity=0.50, reserve_ratio=1.00, min_army=3, max_turrets=1,
        repair_threshold=0.45, think_interval_multiplier=1.0, mistake_chance=0.03,
        description="Escorts siege units, breaks turrets and the base, and is vulnerable to a fast flank.",
    ),
}


def _distributions(match: Match, side: int) -> tuple[dict[str, float], dict[str, float]]:
    """Observed enemy armour and attack-type shares (perfect information, as in the game)."""
    enemy_units = match.units_of(1 - side)
    armor_counts = {a: 0.0 for a in ARMOR_CLASSES}
    attack_counts = {a: 0.0 for a in ATTACK_TYPES}
    for f in enemy_units:
        armor_counts[f.armor_class] = armor_counts.get(f.armor_class, 0.0) + 1.0
        attack_counts[f.attack_type] = attack_counts.get(f.attack_type, 0.0) + 1.0
    total = sum(armor_counts.values()) or 1.0
    armor = {k: v / total for k, v in armor_counts.items()}
    total_a = sum(attack_counts.values()) or 1.0
    attack = {k: v / total_a for k, v in attack_counts.items()}
    if not enemy_units:
        armor = {a: 1.0 / len(ARMOR_CLASSES) for a in ARMOR_CLASSES}
        attack = {a: 1.0 / len(ATTACK_TYPES) for a in ATTACK_TYPES}
    return armor, attack


def unit_score(
    unit: Unit,
    match: Match,
    side: int,
    personality: Personality,
    *,
    neutral: bool = False,
) -> float:
    """Utility of one unit for one side. Higher is better; it is not a damage formula."""
    armor_dist, attack_dist = _distributions(match, side)
    if neutral or personality.adaptation <= 0.0:
        armor_dist = {a: 1.0 / len(ARMOR_CLASSES) for a in ARMOR_CLASSES}
        attack_dist = {a: 1.0 / len(ATTACK_TYPES) for a in ATTACK_TYPES}
    else:
        uniform_a = {a: 1.0 / len(ARMOR_CLASSES) for a in ARMOR_CLASSES}
        uniform_t = {a: 1.0 / len(ATTACK_TYPES) for a in ATTACK_TYPES}
        mix = personality.adaptation
        armor_dist = {a: mix * armor_dist[a] + (1 - mix) * uniform_a[a] for a in ARMOR_CLASSES}
        attack_dist = {a: mix * attack_dist[a] + (1 - mix) * uniform_t[a] for a in ATTACK_TYPES}

    outgoing = sum(
        match.config.multiplier(unit.attack_type, armor) * share
        for armor, share in armor_dist.items()
    )
    incoming = sum(
        match.config.multiplier(attack, unit.armor_class) * share
        for attack, share in attack_dist.items()
    )
    dps = (unit.damage / unit.attack_interval) * outgoing
    tank = unit.health / max(0.35, incoming)
    # Cost is a real constraint, but a population slot is the scarcer resource once the
    # cap is reached. A pure cost-efficiency score always picks the cheapest unit and
    # never techs; the 0.4 exponent keeps cheap units viable without making them dominant.
    value = ((dps * tank) ** 0.5) / (max(1.0, unit.cost) ** 0.40)
    if match.population(side) >= match.population_cap() * 0.8:
        value *= 1.0 + 0.15 * unit.tier

    # Role and personality shaping. These are preferences, not rules.
    if unit.prefer_structure or unit.role == "siege":
        # A siege unit is bought for structure damage, not for its unit-vs-unit DPS. The
        # enemy base always exists, so the job always exists; the question is whether the
        # personality is willing to pay for it.
        structure_dps = (
            (unit.damage / unit.attack_interval)
            * unit.structure_multiplier
            * match.config.multiplier(unit.attack_type, "structure")
        )
        value += (structure_dps / (max(1.0, unit.cost) ** 0.40)) * (0.6 + 1.4 * personality.siege)
        if not unit.projectile and unit.attack_range < 40:
            value *= 0.85  # a ram must walk into the defender's line
    if unit.role == "ranged":
        value *= 1.0 + 0.20 * personality.aggression
    if unit.armor_class in ("heavy", "shield"):
        value *= 1.0 + 0.20 * (1.0 - personality.aggression)
    if personality.prefer_cheap > 0.0:
        value *= 1.0 + personality.prefer_cheap * (1.0 - min(1.0, unit.cost / 160.0))
    if personality.tech > 0.75 and unit.tier >= match.era_index(side) + 1:
        value *= 1.0 + 0.15 * personality.tech
    own = match.economy[side].composition
    total_own = sum(own.values()) or 1
    share = own.get(unit.id, 0) / total_own
    if share > 0.55:
        value *= 1.0 - 0.35 * personality.diversity
    return value


class Policy:
    """One utility policy parameterised by a personality."""

    def __init__(self, personality: Personality | str) -> None:
        self.personality = (
            PERSONALITIES[personality] if isinstance(personality, str) else personality
        )
        self.think_interval_multiplier = self.personality.think_interval_multiplier
        self.hesitation_multiplier = self.personality.hesitation_multiplier

    @property
    def name(self) -> str:
        return self.personality.id

    def _reserve(self, match: Match, side: int) -> float:
        if not match.next_era_available(side):
            return 0.0
        if match.experience(side) < match.era_advance_experience(side):
            return 0.0
        reserve = self.personality.reserve_ratio * match.era_advance_cost(side)
        if self.personality.tech > 0.75:
            reserve *= 1.15
        if self.personality.aggression > 0.75:
            reserve *= 0.55
        return reserve

    def _near_contact(self, match: Match, side: int, distance: float = 260.0) -> bool:
        own = match.units_of(side)
        enemy = match.units_of(1 - side)
        if not own or not enemy:
            return False
        return min(abs(a.x - b.x) for a in own for b in enemy) <= distance

    def _try_ability(self, match: Match, side: int, rng: random.Random) -> bool:
        if rng.random() > self.personality.ability:
            return False
        base = match.bases[side]
        base_fraction = base.health / max(base.max_health, 0.001)
        enemy_units = match.units_of(1 - side)
        own_units = match.units_of(side)
        if match.can_use_ability(side, "rally")[0] and len(own_units) >= 3 \
                and self._near_contact(match, side):
            return match.use_ability(side, "rally")
        if match.can_use_ability(side, "volley")[0] and len(enemy_units) >= 2 \
                and self._near_contact(match, side, 340.0):
            return match.use_ability(side, "volley")
        if match.can_use_ability(side, "fortify")[0] and base_fraction < 0.85:
            closest = min(
                (abs(e.x - base.x) for e in match.units_of(1 - side)), default=9999
            )
            if closest < 420.0:
                return match.use_ability(side, "fortify")
        return False

    def decide(self, match: Match, side: int, rng: random.Random) -> None:
        if match.ended:
            return
        if rng.random() < self.personality.mistake_chance:
            return

        state = match.economy[side]
        base = match.bases[side]
        fraction = base.health / max(base.max_health, 0.001)
        reserve = self._reserve(match, side)
        own_units = match.units_of(side)
        enemy_units = match.units_of(1 - side)
        # Threat response: a visible army advantage matters more than the era fund. Without
        # this, a builder policy saves for an age it never reaches because the lane is lost.
        if match.config.ai_threat_response and (
            len(enemy_units) >= len(own_units) + 2 or fraction < 0.75
        ):
            reserve *= 0.25
        # A reserve is a plan, not a suicide pact: if the lane is empty and the enemy is
        # at the gate, one emergency unit is bought before the era fund is protected.
        if match.config.ai_smart_spending and not own_units:
            closest = min(
                (abs(e.x - base.x) for e in match.units_of(1 - side)), default=9999
            )
            if closest < 420.0:
                reserve = 0.0

        # 1. Emergency repair. A dead base cannot spend its savings.
        if match.config.repair_enabled and fraction < self.personality.repair_threshold:
            cost = match.repair_cost(side)
            if match.supplies(side) >= cost + min(reserve, match.era_advance_cost(side) * 0.4):
                if match.repair_base(side):
                    return

        # 2. Ability. Used when it can change a fight, never on cooldown spam.
        if match.config.abilities_enabled and self._try_ability(match, side, rng):
            return

        # 3. Era. A technologist takes it as soon as the gates allow; a rusher waits for
        #    a minimum army so the era-up does not hand the lane to the opponent.
        if match.next_era_available(side) and match.can_advance_era(side)[0]:
            army = len(match.units_of(side))
            eager = self.personality.tech > 0.75
            if army >= self.personality.min_army or eager \
                    or match.supplies(side) >= match.era_advance_cost(side) * 1.5:
                if match.advance_era(side):
                    return

        # 4. Defensive economy: a turret first, then base upgrades.
        if self.personality.economy > 0.20 and match.match_time > 45.0:
            turrets = len(match.turrets_of(side))
            if turrets < self.personality.max_turrets and match.can_buy_turret(side)[0]:
                cost = match.turret_row(side).cost
                if match.supplies(side) - reserve >= cost * (1.0 + 0.25 * self.personality.economy):
                    if match.buy_turret(side):
                        return
            upgrade_cap = 1 + int(2 * self.personality.economy)
            if state.base_upgrades < upgrade_cap and fraction > 0.70 \
                    and match.can_upgrade_base(side)[0]:
                cost = match.base_upgrade_cost(side)
                if match.supplies(side) - reserve >= cost * (1.0 + 0.3 * self.personality.economy):
                    if match.upgrade_base(side):
                        return

        # 5. Train. Every candidate is scored against the observed enemy composition.
        roster = match.data.roster(match.era_index(side))
        spendable = match.supplies(side) - reserve
        unlocked = [u for u in roster if u.era_index <= match.era_index(side)]
        if not unlocked or match.population(side) >= match.population_cap():
            return
        affordable = [u for u in unlocked if u.cost <= spendable and match.can_train(side, u.id)[0]]
        if not affordable:
            return
        best_affordable = max(
            affordable, key=lambda u: unit_score(u, match, side, self.personality)
        )
        if match.config.ai_smart_spending:
            best_overall = max(
                unlocked, key=lambda u: unit_score(u, match, side, self.personality)
            )
            # When the army is nearly full, a cheap filler blocks the slot that the better
            # unit needs. A patient policy waits; a rusher deliberately does not.
            if best_overall.id != best_affordable.id and self.personality.aggression < 0.80:
                slack = match.population_cap() - match.population(side)
                close_in = best_overall.cost <= match.supplies(side) + 8.0
                if slack <= 2 or close_in:
                    return
        match.train_unit(side, best_affordable.id)


class MonoPolicy:
    """Train one unit only. Used to test whether a single composition dominates."""

    def __init__(self, unit_id: str) -> None:
        self.unit_id = unit_id
        self.think_interval_multiplier = 1.0
        self.hesitation_multiplier = 0.5
        self.name = f"mono:{unit_id}"

    def decide(self, match: Match, side: int, rng: random.Random) -> None:
        if match.ended:
            return
        unit = match.data.units[self.unit_id]
        if match.era_index(side) < unit.era_index:
            if match.can_advance_era(side)[0] and match.advance_era(side):
                return
            # Spend nothing on a substitute: the test is about the named unit.
            return
        if match.can_train(side, self.unit_id)[0]:
            match.train_unit(side, self.unit_id)


class PassivePolicy:
    """Does nothing. The baseline for 'can the AI actually win on its own?'."""

    name = "passive"
    think_interval_multiplier = 1.0
    hesitation_multiplier = 1.0

    def decide(self, match: Match, side: int, rng: random.Random) -> None:
        return


class LegacyPolicy:
    """A line-by-line model of the shipped ``battle.gd::_ai_decide`` policy.

    It exists to keep the baseline honest. The six personalities are a candidate
    improvement; comparing them against this policy separates "the game's rules are
    rush-dominated" from "the candidate policy is better at defending".
    """

    name = "legacy"
    think_interval_multiplier = 1.0
    hesitation_multiplier = 1.0

    def decide(self, match: Match, side: int, rng: random.Random) -> None:
        if match.ended:
            return
        if rng.random() < match.config.ai_hesitation_chance:
            return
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
            if match.experience(side) >= match.era_advance_experience(side):
                reserve = next_cost
        turret_after = float(match.data.balance.get("ai", {}).get("turret_after_seconds", 120))
        max_turrets = int(match.data.balance.get("ai", {}).get("max_turrets", 2))
        if match.match_time > turret_after:
            if len(match.turrets_of(side)) < max_turrets and match.can_buy_turret(side)[0]:
                turret_cost = match.turret_row(side).cost
                if match.supplies(side) - reserve >= turret_cost * 1.6:
                    if match.buy_turret(side):
                        return
        for unit_id in match.data.roster(match.era_index(side)):
            unit = match.data.units[unit_id]
            if match.supplies(side) - reserve < unit.cost:
                continue
            if match.can_train(side, unit_id)[0]:
                match.train_unit(side, unit_id)
                return


def policy_by_name(name: str) -> Policy | MonoPolicy | PassivePolicy | LegacyPolicy:
    if name in PERSONALITIES:
        return Policy(name)
    if name == "passive":
        return PassivePolicy()
    if name == "legacy":
        return LegacyPolicy()
    if name.startswith("mono:"):
        return MonoPolicy(name.split(":", 1)[1])
    raise ValueError(f"unknown policy {name!r}")


ALL_POLICIES = list(PERSONALITIES) + ["legacy", "passive"]
