"""Core data model for the independent Age Evolution balance simulator.

The simulator is deliberately separate from the Godot implementation. It can load the
shipped ``game/data/*.json`` files and it can also model design extensions (armour
classes, damage types, upkeep, catch-up, abilities) that the current build does not yet
implement. A report must never claim that a simulated extension is present in the game;
``INTEGRATION_HANDOFF.md`` states the gap explicitly.

Python standard library only. No NumPy, no network, no GPU.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

ARMOR_CLASSES: tuple[str, ...] = ("light", "medium", "heavy", "shield", "structure")
ATTACK_TYPES: tuple[str, ...] = ("cut", "pierce", "impact", "ballistic", "blast", "energy")

# Neutral table: every attack type behaves identically. This is the honest model of the
# current build, which has no armour or damage-type system at all.
NEUTRAL_TABLE: dict[str, dict[str, float]] = {
    attack: {armor: 1.0 for armor in ARMOR_CLASSES} for attack in ATTACK_TYPES
}

# Candidate counter web. Values are damage multipliers, not a claim of final balance.
# The simulator's job is to test whether this web produces counters rather than a
# dominant unit; the numbers are inputs that may change after measurement.
COUNTER_TABLE_V1: dict[str, dict[str, float]] = {
    "cut":       {"light": 1.25, "medium": 1.00, "heavy": 0.80, "shield": 0.85, "structure": 0.75},
    "pierce":    {"light": 1.10, "medium": 1.25, "heavy": 0.85, "shield": 0.70, "structure": 0.80},
    "impact":    {"light": 0.80, "medium": 1.00, "heavy": 1.30, "shield": 1.30, "structure": 1.10},
    "ballistic": {"light": 1.20, "medium": 1.10, "heavy": 0.75, "shield": 0.90, "structure": 0.70},
    "blast":     {"light": 1.20, "medium": 1.15, "heavy": 0.95, "shield": 1.00, "structure": 1.60},
    "energy":    {"light": 1.00, "medium": 1.10, "heavy": 1.25, "shield": 0.80, "structure": 1.20},
}


@dataclass(frozen=True)
class Unit:
    """An immutable unit row.

    ``attack_range`` is a **gap** in pixels between body edges, exactly as in the game
    data. ``radius`` is carried separately by the match so a duel and a full match use
    the same geometry.
    """

    id: str
    name: str
    era_index: int
    role: str
    cost: float
    health: float
    damage: float
    attack_range: float
    attack_interval: float
    move_speed: float
    projectile: bool
    projectile_speed: float
    splash_radius: float
    bounty: float
    armor_class: str = "light"
    attack_type: str = "cut"
    tier: int = 1
    upkeep: float = 0.0
    structure_multiplier: float = 1.0
    prefer_structure: bool = False
    population_cost: int = 1
    build_time: float = 0.0
    blurb: str = ""

    @property
    def dps(self) -> float:
        return self.damage / self.attack_interval if self.attack_interval > 0 else 0.0

    @property
    def effective_hp(self) -> float:
        """Health divided by the average neutral multiplier; a coarse cost-efficiency input."""
        return self.health


@dataclass(frozen=True)
class Era:
    id: str
    index: int
    name: str
    advance_cost: float
    advance_experience: float
    base_health: float
    supply_per_second: float
    units: tuple[str, ...]
    turret: str
    blurb: str = ""


@dataclass(frozen=True)
class Structure:
    id: str
    name: str
    era_index: int
    kind: str
    cost: float
    health: float
    damage: float
    attack_range: float
    attack_interval: float
    projectile_speed: float
    armor_class: str = "structure"
    attack_type: str = "pierce"
    population_cost: int = 1
    blurb: str = ""


@dataclass
class GameData:
    """Everything read from ``game/data`` plus the declared design profiles."""

    units: dict[str, Unit]
    eras: list[Era]
    structures: dict[str, Structure]
    balance: dict[str, Any]
    manifest: dict[str, Any] = field(default_factory=dict)
    source_dir: str = ""

    def unit(self, unit_id: str) -> Unit:
        return self.units[unit_id]

    def era(self, index: int) -> Era:
        return self.eras[index]

    def era_count(self) -> int:
        return len(self.eras)

    def roster(self, era_index: int) -> list[Unit]:
        """Units unlocked at or below the era, most expensive first (the game's order)."""
        rows = [u for u in self.units.values() if u.era_index <= era_index]
        rows.sort(key=lambda u: u.cost, reverse=True)
        return rows

    def turret_for_era(self, era_index: int) -> Structure:
        era = self.era(era_index)
        return self.structures[era.turret]


@dataclass
class SimulationConfig:
    """A named balance scenario. Baseline is the shipped game; depth_v1 is a candidate."""

    name: str
    armor_enabled: bool = False
    armor_table: dict[str, dict[str, float]] = field(
        default_factory=lambda: {k: dict(v) for k, v in NEUTRAL_TABLE.items()}
    )
    upkeep_enabled: bool = False
    upkeep_rate: float = 0.0
    upkeep_floor_fraction: float = 0.15
    catchup_enabled: bool = False
    catchup_xp_per_era: float = 0.15
    catchup_xp_per_health: float = 0.25
    catchup_xp_cap: float = 1.50
    catchup_era_discount_per_era: float = 0.10
    catchup_era_discount_floor: float = 0.70
    abilities_enabled: bool = False
    repair_enabled: bool = False
    base_last_stand: bool = False
    base_last_stand_bonus: float = 0.80
    time_limit_seconds: float = 600.0
    dt: float = 0.10
    population_cap: int = 12
    starting_era: int | None = None
    starting_supplies: float | None = None
    # Candidate defensive levers. ``None`` means "use the shipped balance.json value".
    base_retaliation_range: float | None = None
    base_retaliation_damage: float | None = None
    base_retaliation_interval: float | None = None
    base_health_scale: float = 1.0
    # The shipped build fully heals a base on era-up. That is a defensive reset and a
    # stall mechanic; candidates can keep the health instead.
    era_up_full_heal: bool = True
    era_up_health_fraction_of_gain: float = 0.5
    sudden_death_enabled: bool = False
    sudden_death_start: float = 480.0
    sudden_death_structure_ramp: float = 2.0
    overtime_enabled: bool = False
    overtime_seconds: float = 120.0
    overtime_base_decay_fraction: float = 0.01
    # Attrition: the shipped game's own long-match breaker (battle.gd::_tick_attrition,
    # balance.json -> match.attrition). From `attrition_start_seconds` both bases lose
    # `attrition_rate_fraction_per_second` of their pool per second, symmetrically, and in
    # the step where either would fall only the base with the smaller remaining fraction
    # falls. The rate is a fraction of max health, not a flat number, and a rate of 0
    # turns the phase off, exactly as in the game.
    attrition_enabled: bool = False
    attrition_start_seconds: float = 360.0
    attrition_rate_fraction_per_second: float = 0.005
    # Candidate (Priority 2): scale each side's attrition damage by its share of
    # the bodies on the lane, so a side that has won the field converts that
    # into siege pressure instead of watching a pristine-base coin flip decide
    # the match. At the shipped baseline a 12-club rush grinds a fortified
    # banker down by continuous pressure while neither side's field
    # dominance reaches the other's base; this flag measures whether field
    # presence should be the conversion mechanism.
    attrition_siege_scaling: bool = False
    # How the attrition falling-step resolves an exact tie in remaining fractions.
    # "lane" is the shipped rule: the comparison is `<=`, so the player-side base
    # always falls first and a fully-mirrored endgame is decided by which side of
    # the lane the player occupies (PT-R07). "kills_then_seed" resolves an exact
    # tie on the kill ledger, then on a seeded coin flip - measured consequence:
    # it rewards whichever side traded more bodies, which at this baseline is
    # the era-0 rush. "seed" resolves an exact tie on a seeded coin flip alone:
    # a mirror is a tie in play and gets a fair end.
    attrition_tiebreak: str = "lane"
    # The shipped era-up heal formula (battle.gd::advance_era): the advance restores a
    # fraction of the MISSING health, read from balance.json -> base.era_advance_heal_fraction.
    # ``None`` keeps the older candidate semantics (full heal, or fraction of the gained
    # maximum) so existing scenario results stay comparable.
    era_up_heal_fraction_of_missing: float | None = None
    # Candidate: an era advance treats the era's base_health as a floor instead of
    # overwriting the pool, so reinforcements a side paid for are never discarded.
    # The shipped battle.gd::advance_era resets max_health to the next era's flat
    # value, which clamps away purchased pool above it (three or more `Reinforce
    # base` purchases in one era; era 0: 2281 -> 2100). False keeps the shipped
    # overwrite so baseline numbers stay comparable; the era-pool-floor candidate
    # package measures both rules.
    era_pool_floor: bool = False
    # The shipped time-limit rule has no kill tiebreak: equal fractions within 2 % are a
    # draw, full stop (battle.gd::_check_end). The simulator's older tiebreak stays the
    # default so old scenario numbers do not silently change.
    time_limit_kill_tiebreak: bool = True
    build_time_enabled: bool = False
    build_time_base: float = 1.0
    build_time_per_cost: float = 0.015
    max_queue: int = 5
    kill_bounty_multiplier: float = 1.0
    bounty_comeback_bonus: float = 0.0
    # AI defaults; personalities override these.
    ai_think_interval: float = 0.75
    ai_hesitation_chance: float = 0.14
    ai_min_army_before_era: int = 3
    # Candidate AI improvements. Both are off in the shipped-rules baseline so a measured
    # effect can be attributed to the mechanic or to the policy, not to both at once.
    ai_threat_response: bool = False
    ai_smart_spending: bool = False
    # Optional accessibility assist. Never used by the AI and never on by default.
    player_income_multiplier: float = 1.0
    enemy_income_multiplier: float = 1.0

    def multiplier(self, attack_type: str, armor_class: str) -> float:
        if not self.armor_enabled:
            return 1.0
        return self.armor_table.get(attack_type, {}).get(armor_class, 1.0)


@dataclass
class DuelResult:
    unit_a: str
    unit_b: str
    winner: str  # "a", "b" or "draw"
    duration: float
    hp_a: float
    hp_b: float
    damage_a: float
    damage_b: float
    effective_dps_a: float
    effective_dps_b: float
    seed: int
    start_gap: float


@dataclass
class MatchStats:
    """Per-side match telemetry. All values are measured by the simulator."""

    side: str
    era_end: int = 0
    supplies_end: float = 0.0
    experience_end: float = 0.0
    units_trained: int = 0
    units_lost: int = 0
    kills: int = 0
    damage_dealt: float = 0.0
    damage_taken: float = 0.0
    supplies_earned: float = 0.0
    supplies_spent: float = 0.0
    upkeep_paid: float = 0.0
    turrets_bought: int = 0
    base_upgrades: int = 0
    repairs: int = 0
    abilities_used: int = 0
    max_army: int = 0
    first_era_time: float | None = None
    first_base_damage_time: float | None = None
    composition: dict[str, int] = field(default_factory=dict)
    points: float = 0.0


@dataclass
class MatchResult:
    seed: int
    config_name: str
    policy_player: str
    policy_enemy: str
    winner: str  # "player", "enemy", "draw"
    ended_by: str  # "base" or "time"
    duration: float
    player: MatchStats
    enemy: MatchStats
    events: list[dict[str, Any]] = field(default_factory=list)

    @property
    def winner_side(self) -> int | None:
        return {"player": 0, "enemy": 1}.get(self.winner)


def validate_counter_table(table: dict[str, dict[str, float]]) -> list[str]:
    errors: list[str] = []
    for attack in ATTACK_TYPES:
        row = table.get(attack)
        if row is None:
            errors.append(f"missing attack type {attack}")
            continue
        for armor in ARMOR_CLASSES:
            if armor not in row:
                errors.append(f"missing {attack}/{armor}")
            elif not (0.25 <= float(row[armor]) <= 3.0):
                errors.append(f"{attack}/{armor} out of range: {row[armor]}")
    return errors


def wilson_interval(successes: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """95 % Wilson score interval for a binomial proportion.

    A win rate without an interval invites over-reading a 55 % result from 40 matches.
    """
    if n <= 0:
        return (0.0, 0.0)
    p = successes / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    margin = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / denom
    return (max(0.0, center - margin), min(1.0, center + margin))


def quantile(values: Iterable[float], q: float) -> float:
    data = sorted(values)
    if not data:
        return 0.0
    if len(data) == 1:
        return data[0]
    pos = (len(data) - 1) * q
    low = int(pos)
    high = min(low + 1, len(data) - 1)
    frac = pos - low
    return data[low] * (1 - frac) + data[high] * frac
