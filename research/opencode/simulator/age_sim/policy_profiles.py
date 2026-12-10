"""Opponent policy profiles: the data-first twin of the GDScript candidate.

The marathon's Priority 1 package is a set of distinct opponent policies
(aggressive, defensive, economic, adaptive, balanced) expressed as *data* plus
one utility loop. This module is the Python twin of ``game/scripts/ai_policy.gd``
in the candidate package: the same profile schema, the same decision order, the
same public purchase API. It exists so the profiles can be tuned and measured
in the cheap simulator before they are frozen into ``game/data/ai.json`` and
ported to GDScript, and so the two implementations can be calibrated against
each other.

Design constraints, from the mission and from production's own rules (D52):

- every decision goes through train_unit / advance_era / buy_turret /
  upgrade_base exactly as the player does; no income multiplier, no free unit;
- decisions are one bounded pass over the roster (O(roster), no O(n^2));
- each decision records a human-readable reason, because the policy must be
  explainable, and the reason is the calibration evidence;
- the shipped policy is the "shipped" profile: same decision order, same
  numbers, so the default behaviour is unchanged until another profile is
  selected.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from .match import Match


@dataclass(frozen=True)
class UnitChoice:
    mode: str = "cost"            # "cost" = most expensive affordable (shipped)
    melee_bias: float = 1.0       # score multiplier for gap-attackers (< 40 px)
    ranged_bonus: float = 1.0     # score multiplier for projectile units
    cost_weight: float = 0.0      # exponent on cost in the value score
    chase_bias: float = 0.0       # speed bonus when the enemy is ranged-heavy
    adaptation: float = 0.0        # counter-scoring weight vs the observed mix
    counter_patience: float = 0.0   # wait for the best counter instead of filler
    diversity_penalty: float = 0.0
    max_share: float = 0.55


@dataclass(frozen=True)
class Reserve:
    mode: str = "early"           # "early" = shipped; "gated"; "none"
    army_floor: int = 3             # gated: bank only once this many units stand
    min_army: int = 3               # era advance requires this army (or eager supplies)
    era_eager_supply_ratio: float = 1.5


@dataclass(frozen=True)
class Defense:
    turret_after_seconds: float = 120.0
    max_turrets: int = 2
    turret_cost_margin: float = 1.6
    upgrade_base: bool = False
    upgrade_after_seconds: float = 240.0
    upgrade_cost_margin: float = 1.4
    max_upgrades: int = 2
    # A defending profile pays for fortification from the whole wallet, not
    # only from the surplus above the era fund. The era chain (220+420+700+1100)
    # otherwise eats every point of income for an advancing policy, which is
    # why the shipped AI never buys a turret in a live match. Paying from the
    # wallet trades era speed for fortification: the distinguishing axis
    # between a defensive profile and a booming one.
    pays_from_fund: bool = False


@dataclass(frozen=True)
class Threat:
    enabled: bool = False
    # The army deficit at which the era fund is cut. Measured anti-pattern: at
    # equal income a deficit trigger rate-matches a max-rate rusher forever
    # (each cut buys one body, the opponent buys one back, supplies never bank,
    # the policy stalls in era 0 with thousands of unspent XP). Banking
    # profiles therefore set this high and trust the real threat signal:
    # base damage. Only a profile that wants to dump everything into the lane
    # (aggressive) uses a low deficit.
    army_deficit: int = 5
    reserve_scale: float = 0.25
    # Pressure is "the base lost health inside this many seconds". A base
    # never heals, so a threshold on the absolute remaining fraction is a
    # ratchet: one scratch cuts the fund for the rest of the match. A sliding
    # window cuts while the base is actually being hit and lets the fund
    # re-engage once the fire stops.
    pressure_window_seconds: float = 30.0
    emergency_gap: float = 420.0


@dataclass(frozen=True)
class Tempo:
    hesitation_multiplier: float = 1.0
    think_interval_multiplier: float = 1.0
    mistake_chance: float = 0.0


@dataclass(frozen=True)
class Profile:
    id: str
    name: str
    description: str = ""
    unit_choice: UnitChoice = field(default_factory=UnitChoice)
    reserve: Reserve = field(default_factory=Reserve)
    defense: Defense = field(default_factory=Defense)
    threat: Threat = field(default_factory=Threat)
    tempo: Tempo = field(default_factory=Tempo)


PROFILES: dict[str, Profile] = {
    # The shipped policy, parameter for parameter. Selecting this profile must
    # be identical to the shipped battle.gd decision order (the lab's
    # honest_legacy). It exists so "no profile selected" and "shipped selected"
    # are the same behaviour, and so every other profile is a diff against a
    # named reference rather than against folklore.
    "shipped": Profile(
        id="shipped", name="Shipped",
        description="The production policy as it ships: dearest affordable "
                    "unit, era fund banked as soon as the experience gate is "
                    "met, two turrets after two minutes.",
        unit_choice=UnitChoice(mode="cost"),
        reserve=Reserve(mode="early", min_army=3, era_eager_supply_ratio=1.5),
        defense=Defense(turret_after_seconds=120.0, max_turrets=2,
                        turret_cost_margin=1.6),
        threat=Threat(enabled=False),
        tempo=Tempo(),
    ),
    "aggressive": Profile(
        id="aggressive", name="Aggressive",
        description="Spends everything on the front line from the first coin: "
                    "no era fund, no turrets, no upgrades. The opening is the "
                    "plan, and the opening is where the measured exploit lives.",
        unit_choice=UnitChoice(mode="value", melee_bias=1.5, cost_weight=0.25,
                               diversity_penalty=0.2, max_share=0.7),
        reserve=Reserve(mode="none", army_floor=99, min_army=2,
                        era_eager_supply_ratio=1.2),
        defense=Defense(max_turrets=0),
        threat=Threat(enabled=True, army_deficit=4, reserve_scale=0.0,
                      pressure_window_seconds=15.0, emergency_gap=300.0),
        tempo=Tempo(think_interval_multiplier=0.9, mistake_chance=0.03),
    ),
    "defensive": Profile(
        id="defensive", name="Defensive",
        description="Holds the lane before anything else: turrets from the "
                    "first minute, the base reinforced, and the era fund "
                    "banked once a real line stands. Pressure is read as base "
                    "damage, not army counts.",
        unit_choice=UnitChoice(mode="value", melee_bias=1.2, cost_weight=0.5,
                               adaptation=0.3),
        reserve=Reserve(mode="gated", army_floor=4,
                        min_army=3, era_eager_supply_ratio=1.5),
        defense=Defense(turret_after_seconds=45.0, max_turrets=3,
                        turret_cost_margin=1.5, upgrade_base=True,
                        upgrade_after_seconds=180.0, upgrade_cost_margin=1.3,
                        pays_from_fund=True),
        threat=Threat(enabled=True, army_deficit=6, reserve_scale=0.2,
                      pressure_window_seconds=30.0, emergency_gap=420.0),
        tempo=Tempo(mistake_chance=0.05),
    ),
    "economic": Profile(
        id="economic", name="Economic",
        description="Booms: the thinnest line that holds the door, no "
                    "turrets beyond one, everything else banked into the era "
                    "race. Era speed is bought with fortification.",
        unit_choice=UnitChoice(mode="value", melee_bias=1.25, cost_weight=0.6,
                               adaptation=0.3, ranged_bonus=1.3),
        reserve=Reserve(mode="gated", army_floor=5,
                        min_army=5, era_eager_supply_ratio=1.1),
        defense=Defense(turret_after_seconds=90.0, max_turrets=1,
                        turret_cost_margin=1.5, upgrade_base=False,
                        upgrade_after_seconds=240.0, upgrade_cost_margin=1.4,
                        pays_from_fund=True),
        threat=Threat(enabled=True, army_deficit=6, reserve_scale=0.3,
                      pressure_window_seconds=30.0, emergency_gap=420.0),
        tempo=Tempo(mistake_chance=0.02),
    ),
    "adaptive": Profile(
        id="adaptive", name="Adaptive",
        description="Reads the field: banks behind a standing line, answers "
                    "the observed mix with the body that out-trades it, waits "
                    "for that body instead of buying filler, keeps its own "
                    "composition mixed, and catches up in eras when behind. "
                    "Fund cuts react to base damage, not to being "
                    "out-numbered - an arms race at equal income is a stall.",
        unit_choice=UnitChoice(mode="value", melee_bias=1.3, cost_weight=0.4,
                               chase_bias=0.6, adaptation=1.0,
                               counter_patience=0.6,
                               diversity_penalty=0.35, max_share=0.55,
                               ranged_bonus=1.3),
        reserve=Reserve(mode="gated", army_floor=3,
                        min_army=3, era_eager_supply_ratio=1.5),
        defense=Defense(turret_after_seconds=90.0, max_turrets=2,
                        turret_cost_margin=1.5),
        threat=Threat(enabled=True, army_deficit=5, reserve_scale=0.25,
                      pressure_window_seconds=30.0, emergency_gap=420.0),
        tempo=Tempo(think_interval_multiplier=0.85, mistake_chance=0.02),
    ),
    "balanced": Profile(
        id="balanced", name="Balanced",
        description="The reference opponent: a scored line, the era fund "
                    "banked behind a three-unit line, defence that answers "
                    "pressure. Fund cuts react to base damage, not to being "
                    "out-numbered.",
        unit_choice=UnitChoice(mode="value", melee_bias=1.35, cost_weight=0.4,
                               adaptation=0.4, ranged_bonus=1.3),
        reserve=Reserve(mode="gated", army_floor=3,
                        min_army=3, era_eager_supply_ratio=1.5),
        defense=Defense(turret_after_seconds=120.0, max_turrets=2,
                        turret_cost_margin=1.6),
        threat=Threat(enabled=True, army_deficit=5, reserve_scale=0.25,
                      pressure_window_seconds=30.0, emergency_gap=420.0),
        tempo=Tempo(mistake_chance=0.02),
    ),
}


class ProfilePolicy:
    """One decision pass per think tick, driven entirely by a Profile."""

    def __init__(self, profile: Profile | str) -> None:
        self.profile = PROFILES[profile] if isinstance(profile, str) else profile
        self.think_interval_multiplier = self.profile.tempo.think_interval_multiplier
        self.hesitation_multiplier = self.profile.tempo.hesitation_multiplier
        self.decisions: dict[str, int] = {}
        self.last_reason: str = ""
        # Per-side base health history for the pressure window: a list of
        # (match_time, health) samples, appended once per think tick.
        self._health_log: dict[int, list] = {}

    def _under_pressure(self, match: Match, side: int) -> bool:
        """Has this side's base lost health inside the pressure window?"""
        t = self.profile.threat
        base = match.bases[side]
        log = self._health_log.setdefault(side, [])
        log.append((match.match_time, base.health))
        window = t.pressure_window_seconds
        while len(log) > 2 and log[0][0] < match.match_time - window:
            log.pop(0)
        peak = max(health for _, health in log)
        return base.health < peak - 1.0

    @property
    def name(self) -> str:
        return "profile:%s" % self.profile.id

    # ------------------------------------------------------------------ score
    def _enemy_ranged_share(self, match: Match, side: int) -> float:
        enemy = match.units_of(1 - side)
        if not enemy:
            return 0.0
        ranged = sum(1 for f in enemy if f.unit and f.unit.projectile)
        return ranged / float(len(enemy))

    def _enemy_mix(self, match: Match, side: int) -> dict[str, float]:
        """Share of each unit id among the living enemy bodies (perfect
        information, as in the game: both armies are on one visible lane)."""
        enemy = match.units_of(1 - side)
        counts: dict[str, float] = {}
        for f in enemy:
            if f.unit:
                counts[f.unit.id] = counts.get(f.unit.id, 0.0) + 1.0
        total = sum(counts.values())
        if total == 0.0:
            return {}
        return {uid: share / total for uid, share in counts.items()}

    def _trade_ratio(self, match: Match, side: int, unit,
                     mix: dict[str, float]) -> float:
        """How well one candidate body out-trades the observed enemy mix.

        In the current engine (no armour multipliers, no retreat) the honest
        counter measure is the exchange rate: how long this body survives
        their damage, relative to how long their bodies survive this one's
        damage, weighted by how much of their army each of their units is.
        > 1 means this body wins the average trade; it is computable from the
        two stat lines, so the GDScript twin implements the same formula from
        the same data.
        """
        if not mix:
            return 1.0
        their_dps_on_me = 0.0
        their_hp = 0.0
        for uid, share in mix.items():
            their = match.data.units.get(uid)
            if their is None:
                continue
            their_dps_on_me += share * (their.damage / max(0.1, their.attack_interval))
            their_hp += share * their.health
        my_dps = unit.damage / max(0.1, unit.attack_interval)
        if their_dps_on_me <= 0.0 or my_dps <= 0.0 or their_hp <= 0.0:
            return 1.0
        i_survive = unit.health / their_dps_on_me
        they_survive = their_hp / my_dps
        return i_survive / they_survive

    def _unit_score(self, match: Match, side: int, unit) -> float:
        p = self.profile.unit_choice
        if p.mode == "cost":
            # The shipped choice: iteration order is cost-descending and the
            # first affordable row wins. The "score" is therefore rank; the
            # caller keeps the roster order.
            return -float(unit.cost)
        dps = unit.damage / max(0.1, unit.attack_interval)
        value = (dps * unit.health) ** 0.5
        if p.cost_weight > 0.0:
            value /= max(1.0, float(unit.cost)) ** p.cost_weight
        if unit.attack_range < 40.0:
            value *= p.melee_bias
        elif unit.projectile and p.ranged_bonus != 1.0:
            # A ranged row is not just a weaker melee row: its free-fire window
            # before contact is real value against a slower line, which the
            # plain dps*health product understates.
            value *= p.ranged_bonus
        if p.chase_bias > 0.0 and self._enemy_ranged_share(match, side) > 0.5:
            # A ranged-heavy enemy is best answered by bodies that close the
            # free-fire window sooner: speed is the counter the current rules
            # have (there is no armour table yet, D73).
            value *= 1.0 + p.chase_bias * (unit.move_speed / 100.0)
        if p.adaptation > 0.0:
            # Counter-selection against the observed mix: the mission's
            # "recognition of enemy army composition, counter-unit selection",
            # measured as an exchange rate rather than assumed from a table.
            ratio = self._trade_ratio(match, side, unit,
                                      self._enemy_mix(match, side))
            value *= 1.0 + p.adaptation * max(0.0, min(1.0, ratio - 1.0))
        if p.diversity_penalty > 0.0:
            # "My line is too much of one thing" reads the living line, not a
            # cumulative training ledger: the game's economy carries no
            # composition field, so both twins use the same observable.
            own_counts: dict[str, float] = {}
            for f in match.units_of(side):
                if f.unit_id:
                    own_counts[f.unit_id] = own_counts.get(f.unit_id, 0.0) + 1.0
            own_total = sum(own_counts.values())
            share = own_counts.get(unit.id, 0.0) / max(1.0, own_total)
            if share > p.max_share:
                value *= 1.0 - p.diversity_penalty
        return value

    # ---------------------------------------------------------------- reserve
    def _army_floor(self, match: Match, side: int) -> int:
        floor = self.profile.reserve.army_floor
        if self.profile.id == "adaptive" \
                and match.era_index(1 - side) > match.era_index(side):
            # Era catch-up: when behind on the ladder, a thinner line is enough
            # justification to bank - the higher era's roster is the answer.
            return min(floor, 2)
        return floor

    def _reserve(self, match: Match, side: int) -> tuple[float, str]:
        p = self.profile.reserve
        if not match.next_era_available(side):
            return 0.0, "final era"
        if match.experience(side) < match.era_advance_experience(side):
            return 0.0, "xp gate not met"
        if p.mode == "none":
            return 0.0, "no fund"
        if p.mode == "gated":
            # The measured opening defect (F10/REBASELINE): the shipped policy
            # banks the full era cost the moment the experience gate is met,
            # which freezes purchasing for ~44 s (220 supplies at 5/s) and
            # loses the opening to any side that keeps spending. But the era
            # costs make advancement and contesting mutually exclusive: a side
            # that spends its income can never bank 220. The gate is therefore
            # an army floor: buy the line first, bank behind it, and let
            # pressure override the fund (see decide). This is the honest
            # trade-off axis the profile package measures rather than hides.
            if len(match.units_of(side)) < self._army_floor(match, side):
                return 0.0, "building the line first"
        return match.era_advance_cost(side), "era fund held"

    # ---------------------------------------------------------------- decide
    def decide(self, match: Match, side: int, rng: random.Random) -> None:
        if match.ended:
            return
        if rng.random() < self.profile.tempo.mistake_chance:
            self._note("mistake")
            return

        reserve, reserve_reason = self._reserve(match, side)
        own_units = match.units_of(side)
        enemy_units = match.units_of(1 - side)
        base = match.bases[side]
        fraction = base.health / max(1.0, base.max_health)
        deficit = len(enemy_units) - len(own_units)
        pressured = self.profile.threat.enabled and self._under_pressure(match, side)
        threat_reason = ""
        t = self.profile.threat
        if t.enabled:
            if deficit >= t.army_deficit or pressured:
                reserve *= t.reserve_scale
                threat_reason = "under fire: fund cut"
            if not own_units:
                closest = min((abs(e.x - base.x) for e in enemy_units),
                              default=9999.0)
                if closest < t.emergency_gap:
                    reserve = 0.0
                    threat_reason = "lane empty and they are at the gate"
        # Patience (waiting for the counter body instead of buying filler) is
        # only safe under soft pressure: at a large deficit or under fire
        # every second without a body on the lane widens it further, so a
        # hard-pressed policy buys whatever stands up now.
        hard_pressure = (deficit >= t.army_deficit + 1 or pressured
                         or fraction < 0.5 or not t.enabled)
        if not own_units:
            hard_pressure = True

        # 1. Era advance.
        min_army = self.profile.reserve.min_army
        if self.profile.id == "adaptive" \
                and match.era_index(1 - side) > match.era_index(side):
            min_army = 2  # era catch-up: behind in eras, advance on a thinner army
        if match.next_era_available(side) and match.can_advance_era(side)[0]:
            cost = match.era_advance_cost(side)
            if len(own_units) >= min_army \
                    or match.supplies(side) >= self.profile.reserve.era_eager_supply_ratio * cost:
                if match.advance_era(side):
                    self._note("advance era")
                    return

        # 2. Turret.
        d = self.profile.defense
        if d.max_turrets > 0 and match.match_time > d.turret_after_seconds:
            turrets = match.turrets_of(side)
            if len(turrets) < d.max_turrets and match.can_buy_turret(side)[0]:
                cost = match.turret_row(side).cost
                wallet = match.supplies(side) if d.pays_from_fund \
                    else match.supplies(side) - reserve
                if wallet >= cost * d.turret_cost_margin:
                    if match.buy_turret(side):
                        self._note("turret")
                        return

        # 3. Base upgrade.
        if d.upgrade_base and match.match_time > d.upgrade_after_seconds:
            upgrades = match.economy[side].base_upgrades
            if upgrades < d.max_upgrades and match.can_upgrade_base(side)[0]:
                cost = match.base_upgrade_cost(side)
                wallet = match.supplies(side) if d.pays_from_fund \
                    else match.supplies(side) - reserve
                if wallet >= cost * d.upgrade_cost_margin:
                    if match.upgrade_base(side):
                        self._note("upgrade base")
                        return

        # 4. Train.
        roster = match.data.roster(match.era_index(side))
        spendable = match.supplies(side) - reserve
        affordable = [u for u in roster
                      if u.cost <= spendable and match.can_train(side, u.id)[0]]
        if not affordable:
            self._note("wait (%s%s)" % (reserve_reason,
                                         "; " + threat_reason if threat_reason else ""))
            return
        if self.profile.unit_choice.mode == "cost":
            chosen = affordable[0]  # roster is cost-descending: the shipped pick
        else:
            scored = [(self._unit_score(match, side, u), u) for u in roster]
            scored.sort(key=lambda row: row[0], reverse=True)
            best_scored = scored[0][1]
            patience = self.profile.unit_choice.counter_patience
            if patience > 0.0 and not hard_pressure \
                    and best_scored.cost > spendable:
                # Under pressure the affordable filler is a club and the
                # counter body costs 2.6 clubs. Buying the filler resets the
                # wallet to zero every few seconds, so the counter is never
                # reachable: the measured mechanism that keeps a pressured
                # policy mirroring the rush forever. A patient policy waits
                # when the counter is within reach, losing a little tempo to
                # buy the body that out-trades the line it faces.
                if match.supplies(side) >= best_scored.cost / (1.0 + patience) \
                        and match.can_train(side, best_scored.id)[0] is not None:
                    self._note("wait for %s" % best_scored.id)
                    return
            chosen = None
            for score, u in scored:
                if u.cost <= spendable and match.can_train(side, u.id)[0]:
                    chosen = u
                    break
            if chosen is None:
                self._note("wait (%s)" % reserve_reason)
                return
        if match.train_unit(side, chosen.id):
            self._note("train %s" % chosen.id)

    def _note(self, reason: str) -> None:
        self.last_reason = reason
        self.decisions[reason.split(" ")[0]] = \
            self.decisions.get(reason.split(" ")[0], 0) + 1
