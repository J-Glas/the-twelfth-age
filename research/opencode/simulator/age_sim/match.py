"""Full-match simulation: economy, era ladder, turrets, bases, combat and AI hooks.

The rule order deliberately mirrors ``game/scripts/battle.gd``: economy, AI, fighters,
projectiles, separation, end check. Where the simulator differs (an additional upkeep
term, armour multipliers, repair, abilities, a corrected turret slot allocation) the
difference is a *candidate design* and is named in the scenario. It is never silently
attributed to the shipped build.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

from .configs import ABILITIES
from .model import GameData, MatchResult, MatchStats, SimulationConfig, Unit

SIDE_PLAYER = 0
SIDE_ENEMY = 1
SIDES = (SIDE_PLAYER, SIDE_ENEMY)

UNIT_RADIUS = 40.0
TURRET_RADIUS = 30.0
BASE_RADIUS = 70.0
FIELD_WIDTH = 1280.0


@dataclass
class Fighter:
    kind: str
    uid: int
    side: int
    x: float
    radius: float
    health: float
    max_health: float
    damage: float
    attack_range: float
    attack_interval: float
    move_speed: float
    projectile: bool
    projectile_speed: float
    splash_radius: float
    bounty: float
    armor_class: str
    attack_type: str
    structure_multiplier: float = 1.0
    prefer_structure: bool = False
    population_cost: int = 1
    unit: Unit | None = None
    unit_id: str = ""
    slot: int = -1
    alive: bool = True
    cooldown: float = 0.0
    state: str = "advance"
    target: Fighter | None = None
    death_timer: float = 0.0
    movable: bool = False


@dataclass
class _SideState:
    supplies: float
    experience: float = 0.0
    era_index: int = 0
    base_upgrades: int = 0
    turrets_bought: int = 0
    units_trained: int = 0
    units_lost: int = 0
    kills: int = 0
    damage_dealt: float = 0.0
    damage_taken: float = 0.0
    supplies_earned: float = 0.0
    supplies_spent: float = 0.0
    upkeep_paid: float = 0.0
    repairs: int = 0
    abilities_used: int = 0
    max_army: int = 0
    first_era_time: float | None = None
    first_base_damage_time: float | None = None
    composition: dict[str, int] = field(default_factory=dict)
    ability_cooldowns: dict[str, float] = field(default_factory=dict)
    rally_timer: float = 0.0
    fortify_timer: float = 0.0


class Match:
    """A deterministic single battle.

    ``policies`` maps side -> policy object with ``decide(match, side, rng)``. ``None``
    means a passive side (useful for "AI versus a player who does nothing" baselines).
    """

    def __init__(self, data: GameData, config: SimulationConfig, seed: int = 1,
                 policies: dict[int, Any] | None = None) -> None:
        self.data = data
        self.config = config
        self.seed = seed
        self.rng = {side: random.Random(seed * 2 + side + 7919) for side in SIDES}
        self.policies = policies or {SIDE_PLAYER: None, SIDE_ENEMY: None}
        self.entities: list[Fighter] = []
        self.bases: dict[int, Fighter] = {}
        self.projectiles: list[dict[str, Any]] = []
        self.queues: dict[int, list[dict[str, Any]]] = {SIDE_PLAYER: [], SIDE_ENEMY: []}
        self.economy: dict[int, _SideState] = {}
        self.match_time = 0.0
        self.ended = False
        self.result = ""
        self.ended_by = ""
        self._next_uid = 1
        self._ai_timer = {SIDE_PLAYER: 0.0, SIDE_ENEMY: 0.0}
        self.events: list[dict[str, Any]] = []
        self._first_contact_logged = False
        self._setup()

    # ------------------------------------------------------------------ setup

    def _setup(self) -> None:
        start_era = int(
            self.config.starting_era
            if self.config.starting_era is not None
            else self.data.balance.get("match", {}).get("starting_era", 0)
        )
        starting_supplies = float(
            self.config.starting_supplies
            if self.config.starting_supplies is not None
            else self.data.balance.get("economy", {}).get("starting_supplies", 150)
        )
        for side in SIDES:
            self.economy[side] = _SideState(supplies=starting_supplies, era_index=start_era)
            self._build_base(side)

    def _build_base(self, side: int) -> None:
        era = self.data.era(self.economy[side].era_index)
        balance_match = self.data.balance.get("match", {})
        base_health = era.base_health * self.config.base_health_scale
        base = Fighter(
            kind="base",
            uid=self._next_uid,
            side=side,
            x=92.0 if side == SIDE_PLAYER else FIELD_WIDTH - 92.0,
            radius=BASE_RADIUS,
            health=base_health,
            max_health=base_health,
            damage=float(
                self.config.base_retaliation_damage
                if self.config.base_retaliation_damage is not None
                else balance_match.get("base_retaliation_damage", 12)
            ),
            attack_range=float(
                self.config.base_retaliation_range
                if self.config.base_retaliation_range is not None
                else balance_match.get("base_retaliation_range", 24)
            ),
            attack_interval=float(
                self.config.base_retaliation_interval
                if self.config.base_retaliation_interval is not None
                else balance_match.get("base_retaliation_interval", 1.6)
            ),
            move_speed=0.0,
            projectile=False,
            projectile_speed=0.0,
            splash_radius=0.0,
            bounty=0.0,
            armor_class="structure",
            attack_type="impact",
            movable=False,
        )
        self._next_uid += 1
        self.bases[side] = base
        self.entities.append(base)

    # --------------------------------------------------------------- queries

    def supplies(self, side: int) -> float:
        return self.economy[side].supplies

    def experience(self, side: int) -> float:
        return self.economy[side].experience

    def era_index(self, side: int) -> int:
        return self.economy[side].era_index

    def base_of(self, side: int) -> Fighter:
        return self.bases[side]

    def units_of(self, side: int) -> list[Fighter]:
        return [e for e in self.entities if e.kind == "unit" and e.side == side and e.alive]

    def turrets_of(self, side: int) -> list[Fighter]:
        return [e for e in self.entities if e.kind == "turret" and e.side == side and e.alive]

    def population(self, side: int) -> int:
        used = sum(f.population_cost for f in self.units_of(side))
        used += sum(f.population_cost for f in self.turrets_of(side))
        for item in self.queues.get(side, []):
            unit = self.data.units.get(str(item["unit_id"]))
            if unit is not None:
                used += unit.population_cost
        return used

    def _build_time(self, unit: Unit) -> float:
        if not self.config.build_time_enabled:
            return 0.0
        if unit.build_time > 0.0:
            return unit.build_time
        return self.config.build_time_base + unit.cost * self.config.build_time_per_cost

    def population_cap(self) -> int:
        return self.config.population_cap

    def next_era_available(self, side: int) -> bool:
        return self.era_index(side) + 1 < self.data.era_count()

    def era_advance_cost(self, side: int) -> float:
        if not self.next_era_available(side):
            return -1.0
        base_cost = self.data.era(self.era_index(side) + 1).advance_cost
        if self.config.catchup_enabled:
            enemy = 1 - side
            deficit = max(0, self.era_index(enemy) - self.era_index(side))
            discount = max(
                self.config.catchup_era_discount_floor,
                1.0 - self.config.catchup_era_discount_per_era * deficit,
            )
            return base_cost * discount
        return base_cost

    def era_advance_experience(self, side: int) -> float:
        if not self.next_era_available(side):
            return -1.0
        return self.data.era(self.era_index(side) + 1).advance_experience

    # ------------------------------------------------------------- purchases

    def can_train(self, side: int, unit_id: str) -> tuple[bool, str]:
        if self.ended:
            return False, "match over"
        unit = self.data.units.get(unit_id)
        if unit is None:
            return False, "unknown unit"
        if unit.era_index > self.era_index(side):
            return False, "era locked"
        if self.supplies(side) < unit.cost:
            return False, "not enough supplies"
        if self.population(side) + unit.population_cost > self.population_cap():
            return False, "population full"
        if len(self.queues.get(side, [])) >= self.config.max_queue:
            return False, "queue full"
        return True, ""

    def train_unit(self, side: int, unit_id: str) -> bool:
        ok, _ = self.can_train(side, unit_id)
        if not ok:
            return False
        unit = self.data.units[unit_id]
        state = self.economy[side]
        state.supplies -= unit.cost
        state.supplies_spent += unit.cost
        state.units_trained += 1
        state.composition[unit_id] = state.composition.get(unit_id, 0) + 1
        build_time = self._build_time(unit)
        if build_time > 0.0:
            self.queues[side].append({"unit_id": unit_id, "remaining": build_time})
        else:
            self._spawn_unit(side, unit)
        state.max_army = max(state.max_army, len(self.units_of(side)))
        return True

    def _tick_queue(self, dt: float) -> None:
        for side in SIDES:
            finished: list[dict[str, Any]] = []
            for item in self.queues[side]:
                item["remaining"] = float(item["remaining"]) - dt
                if item["remaining"] <= 0.0:
                    finished.append(item)
            for item in finished:
                self.queues[side].remove(item)
                unit = self.data.units.get(str(item["unit_id"]))
                if unit is not None:
                    self._spawn_unit(side, unit)

    def can_advance_era(self, side: int) -> tuple[bool, str]:
        if self.ended:
            return False, "match over"
        if not self.next_era_available(side):
            return False, "final era"
        if self.supplies(side) < self.era_advance_cost(side):
            return False, "not enough supplies"
        if self.experience(side) < self.era_advance_experience(side):
            return False, "not enough experience"
        return True, ""

    def advance_era(self, side: int) -> bool:
        ok, _ = self.can_advance_era(side)
        if not ok:
            return False
        cost = self.era_advance_cost(side)
        state = self.economy[side]
        state.supplies -= cost
        state.supplies_spent += cost
        state.era_index += 1
        if state.first_era_time is None:
            state.first_era_time = self.match_time
            self.events.append({"time": self.match_time, "event": "first_era", "side": side})
        era = self.data.era(state.era_index)
        base = self.bases[side]
        old_max = base.max_health
        old_health = base.health
        new_max = era.base_health * self.config.base_health_scale
        if self.config.era_pool_floor and new_max < base.max_health:
            # Candidate rule (era-pool-floor): the era's flat pool is a floor,
            # not an overwrite, so purchased reinforcement above it survives the
            # advance. Kept behind a config flag so the default mirrors the
            # shipped reset exactly.
            new_max = base.max_health
        base.max_health = new_max
        if self.config.era_up_heal_fraction_of_missing is not None:
            # The shipped formula (battle.gd::advance_era): heal a fraction of what is
            # missing, not of what was gained. At fraction 0 an advance keeps the damage
            # every siege paid for, which is what stops an era-up being a full repair.
            missing = max(0.0, new_max - old_health)
            base.health = min(
                new_max,
                old_health + missing * self.config.era_up_heal_fraction_of_missing,
            )
        elif self.config.era_up_full_heal:
            base.health = new_max
        else:
            gain = max(0.0, new_max - old_max)
            base.health = min(
                new_max,
                old_health + gain * self.config.era_up_health_fraction_of_gain,
            )
        return True

    def base_upgrade_cost(self, side: int) -> float:
        section = self.data.balance.get("base", {})
        base_cost = float(section.get("upgrade_cost_base", 90))
        growth = float(section.get("upgrade_cost_growth", 1.6))
        bought = self.economy[side].base_upgrades
        return round(base_cost * (growth ** bought) + self.era_index(side) * base_cost * 0.5)

    def can_upgrade_base(self, side: int) -> tuple[bool, str]:
        if self.ended:
            return False, "match over"
        if self.supplies(side) < self.base_upgrade_cost(side):
            return False, "not enough supplies"
        return True, ""

    def upgrade_base(self, side: int) -> bool:
        ok, _ = self.can_upgrade_base(side)
        if not ok:
            return False
        cost = self.base_upgrade_cost(side)
        state = self.economy[side]
        state.supplies -= cost
        state.supplies_spent += cost
        state.base_upgrades += 1
        base = self.bases[side]
        fraction = float(self.data.balance.get("base", {}).get("upgrade_health_fraction", 0.15))
        gained = base.max_health * fraction
        base.max_health += gained
        repair = float(self.data.balance.get("base", {}).get("upgrade_repair_fraction", 2.0))
        base.health = min(base.max_health, base.health + gained * repair)
        return True

    def repair_cost(self, side: int) -> float:
        section = self.data.balance.get("base", {})
        base = float(section.get("repair_cost_base", 60))
        return round(base * (1.0 + 0.20 * self.era_index(side)))

    def can_repair_base(self, side: int) -> tuple[bool, str]:
        if not self.config.repair_enabled:
            return False, "repair disabled"
        if self.ended:
            return False, "match over"
        base = self.bases[side]
        if base.health >= base.max_health - 0.5:
            return False, "base already full"
        if self.supplies(side) < self.repair_cost(side):
            return False, "not enough supplies"
        return True, ""

    def repair_base(self, side: int) -> bool:
        ok, _ = self.can_repair_base(side)
        if not ok:
            return False
        cost = self.repair_cost(side)
        state = self.economy[side]
        state.supplies -= cost
        state.supplies_spent += cost
        state.repairs += 1
        base = self.bases[side]
        fraction = float(self.data.balance.get("base", {}).get("repair_health_fraction", 0.12))
        base.health = min(base.max_health, base.health + base.max_health * fraction)
        return True

    def turret_row(self, side: int):
        return self.data.turret_for_era(self.era_index(side))

    def can_buy_turret(self, side: int) -> tuple[bool, str]:
        if self.ended:
            return False, "match over"
        if self.config.repair_enabled is None:  # pragma: no cover - defensive
            pass
        row = self.turret_row(side)
        if row is None:
            return False, "no turret for this era"
        max_slots = int(self.data.balance.get("battlefield", {}).get("turret_max_slots", 3))
        if len(self.turrets_of(side)) >= max_slots:
            return False, "turret slots full"
        if self.population(side) + row.population_cost > self.population_cap():
            return False, "population full"
        if self.supplies(side) < row.cost:
            return False, "not enough supplies"
        return True, ""

    def buy_turret(self, side: int) -> bool:
        ok, _ = self.can_buy_turret(side)
        if not ok:
            return False
        row = self.turret_row(side)
        # Lowest free slot, not "count of living turrets". Reusing a count after a loss
        # would place the new turret on top of an existing one (see ENGINEERING_REVIEW).
        used = {t.slot for t in self.turrets_of(side)}
        max_slots = int(self.data.balance.get("battlefield", {}).get("turret_max_slots", 3))
        slot = next((i for i in range(max_slots) if i not in used), -1)
        if slot < 0:
            return False
        state = self.economy[side]
        state.supplies -= row.cost
        state.supplies_spent += row.cost
        state.turrets_bought += 1
        self._spawn_turret(side, row, slot)
        return True

    # -------------------------------------------------------------- abilities

    def ability_unlocked(self, side: int, name: str) -> bool:
        defn = ABILITIES.get(name)
        return bool(defn and self.era_index(side) >= int(defn["unlock_era"]))

    def can_use_ability(self, side: int, name: str) -> tuple[bool, str]:
        if not self.config.abilities_enabled:
            return False, "abilities disabled"
        if self.ended:
            return False, "match over"
        defn = ABILITIES.get(name)
        if defn is None:
            return False, "unknown ability"
        if not self.ability_unlocked(side, name):
            return False, "era locked"
        if self.economy[side].ability_cooldowns.get(name, 0.0) > 0.0:
            return False, "cooldown"
        if self.supplies(side) < float(defn["cost"]):
            return False, "not enough supplies"
        return True, ""

    def use_ability(self, side: int, name: str) -> bool:
        ok, _ = self.can_use_ability(side, name)
        if not ok:
            return False
        defn = ABILITIES[name]
        state = self.economy[side]
        state.supplies -= float(defn["cost"])
        state.supplies_spent += float(defn["cost"])
        state.abilities_used += 1
        state.ability_cooldowns[name] = float(defn["cooldown"])
        if name == "rally":
            state.rally_timer = float(defn["duration"])
        elif name == "fortify":
            state.fortify_timer = float(defn["duration"])
        elif name == "volley":
            self._resolve_volley(side, defn)
        self.events.append({"time": self.match_time, "event": "ability", "side": side,
                            "ability": name})
        return True

    def _resolve_volley(self, side: int, defn: dict[str, object]) -> None:
        enemies = [e for e in self.entities if e.alive and e.side != side and e.kind == "unit"]
        # Front-most enemies: for the player, the enemy front is the lowest x; reverse for
        # the enemy side. A volley that hits the back line would not be a front-line tool.
        enemies.sort(key=lambda e: e.x, reverse=(side == SIDE_ENEMY))
        targets = enemies[: int(defn.get("targets", 3))]
        for target in targets:
            if abs(target.x - self.bases[side].x) <= float(defn.get("search_range", 320)) * 3:
                self._apply_damage(side, target, float(defn["damage"]),
                                   str(defn.get("attack_type", "blast")), source="ability")

    # ------------------------------------------------------------------ step

    def step(self, delta: float | None = None) -> None:
        if self.ended:
            return
        dt = self.config.dt if delta is None else delta
        self.match_time += dt
        if (
            self.config.overtime_enabled
            and self.config.time_limit_seconds <= self.match_time
            <= self.config.time_limit_seconds + self.config.overtime_seconds
        ):
            for side in SIDES:
                base = self.bases[side]
                base.health -= (
                    base.max_health * self.config.overtime_base_decay_fraction * dt
                )
        self._tick_economy(dt)
        self._tick_queue(dt)
        self._tick_ai(dt)
        self._tick_effects(dt)
        self._tick_fighters(dt)
        self._tick_projectiles(dt)
        self._tick_attrition(dt)
        self._separate()
        self._check_end()

    def run(self, max_time: float | None = None) -> None:
        limit = self.config.time_limit_seconds if max_time is None else max_time
        if max_time is None and self.config.overtime_enabled:
            limit += self.config.overtime_seconds
        steps = int(limit / self.config.dt) + 2
        for _ in range(steps):
            if self.ended or self.match_time >= limit:
                break
            self.step()

    # ------------------------------------------------------------- attrition

    def _tick_attrition(self, dt: float) -> None:
        """The shipped long-match breaker, modelled exactly (battle.gd::_tick_attrition).

        Both bases take the same siege damage per second from the start time, so the base
        that falls is the one the fighting has already ruined. In the step where either
        base would fall, only the base with the smaller remaining fraction falls and the
        other keeps the health it had: a match decided by attrition ends with exactly one
        destroyed base.
        """
        if not self.config.attrition_enabled:
            return
        if self.match_time < self.config.attrition_start_seconds:
            return
        rate = self.config.attrition_rate_fraction_per_second
        if rate <= 0.0:
            return
        player = self.bases[SIDE_PLAYER]
        enemy = self.bases[SIDE_ENEMY]
        if self.config.attrition_siege_scaling:
            own_p = float(len(self.units_of(SIDE_PLAYER)))
            own_e = float(len(self.units_of(SIDE_ENEMY)))
            share_p = own_p / max(1.0, own_p + own_e)
            share_e = own_e / max(1.0, own_p + own_e)
            rate_p = rate * (0.25 + 0.75 * share_p)
            rate_e = rate * (0.25 + 0.75 * share_e)
        else:
            rate_p = rate
            rate_e = rate
        player_after = player.health - player.max_health * rate_p * dt
        enemy_after = enemy.health - enemy.max_health * rate_e * dt
        if player_after <= 0.0 or enemy_after <= 0.0:
            player_fraction = player.health / max(player.max_health, 0.001)
            enemy_fraction = enemy.health / max(enemy.max_health, 0.001)
            if player_fraction == enemy_fraction \
                    and self.config.attrition_tiebreak in ("kills_then_seed",
                                                          "seed"):
                # PT-R07: an exact tie in remaining health is a tie in play.
                # "seed" flips a fair coin; "kills_then_seed" consults the kill
                # ledger first (measured: that favours the heavier trader, which
                # at this baseline is the era-0 rush). Neither falls back to
                # which side of the lane the player occupies.
                player_kills = self.economy[SIDE_PLAYER].kills
                enemy_kills = self.economy[SIDE_ENEMY].kills
                if self.config.attrition_tiebreak == "kills_then_seed" \
                        and player_kills != enemy_kills:
                    if player_kills < enemy_kills:
                        player.health = 0.0
                    else:
                        enemy.health = 0.0
                    self.events.append({
                        "time": self.match_time, "event": "attrition_tie",
                        "resolved": "kills"})
                    return
                if self.rng[SIDE_PLAYER].random() < 0.5:
                    player.health = 0.0
                else:
                    enemy.health = 0.0
                self.events.append({
                    "time": self.match_time, "event": "attrition_tie",
                    "resolved": "seed"})
                return
            if player_fraction == enemy_fraction \
                    and self.config.attrition_tiebreak != "kills_then_seed":
                # PT-R07, the shipped rule: an exact tie drops the player-side
                # base, so a mirrored endgame is decided by lane position.
                # Tagged so a matrix can count how many "wins" were lane
                # decisions rather than play.
                self.events.append({
                    "time": self.match_time, "event": "attrition_tie",
                    "resolved": "lane"})
            if player_fraction <= enemy_fraction:
                player.health = 0.0
            else:
                enemy.health = 0.0
            return
        player.health = player_after
        enemy.health = enemy_after

    # ----------------------------------------------------------------- economy

    def _tick_economy(self, dt: float) -> None:
        cap = float(self.data.balance.get("economy", {}).get("supply_cap", 1800))
        for side in SIDES:
            state = self.economy[side]
            era = self.data.era(state.era_index)
            income_mult = (
                self.config.player_income_multiplier if side == SIDE_PLAYER
                else self.config.enemy_income_multiplier
            )
            gross = era.supply_per_second * income_mult
            upkeep = 0.0
            if self.config.upkeep_enabled:
                for unit in self.units_of(side):
                    upkeep += (
                        unit.unit.upkeep if unit.unit and unit.unit.upkeep > 0
                        else (unit.unit.cost * self.config.upkeep_rate if unit.unit else 0.0)
                    )
            net = gross - upkeep
            if net < gross * self.config.upkeep_floor_fraction:
                net = gross * self.config.upkeep_floor_fraction
            before = state.supplies
            state.supplies = min(cap, state.supplies + net * dt)
            gained = max(0.0, state.supplies - before)
            state.supplies_earned += gained
            state.upkeep_paid += min(upkeep, gross) * dt

    # --------------------------------------------------------------------- AI

    def _tick_ai(self, dt: float) -> None:
        for side in SIDES:
            policy = self.policies.get(side)
            if policy is None:
                continue
            self._ai_timer[side] -= dt
            if self._ai_timer[side] > 0.0:
                continue
            interval = self.config.ai_think_interval * float(
                getattr(policy, "think_interval_multiplier", 1.0)
            )
            self._ai_timer[side] = max(0.05, interval)
            if self.rng[side].random() < self.config.ai_hesitation_chance * float(
                getattr(policy, "hesitation_multiplier", 1.0)
            ):
                continue
            policy.decide(self, side, self.rng[side])

    # ----------------------------------------------------------------- effects

    def _tick_effects(self, dt: float) -> None:
        for side in SIDES:
            state = self.economy[side]
            state.rally_timer = max(0.0, state.rally_timer - dt)
            state.fortify_timer = max(0.0, state.fortify_timer - dt)
            for name in list(state.ability_cooldowns):
                state.ability_cooldowns[name] = max(
                    0.0, state.ability_cooldowns[name] - dt
                )

    # ---------------------------------------------------------------- fighters

    def _tick_fighters(self, dt: float) -> None:
        remove: list[Fighter] = []
        for f in list(self.entities):
            if f.kind == "base":
                f.cooldown = max(0.0, f.cooldown - dt)
                self._base_retaliate(f)
                continue
            if not f.alive:
                if f.kind == "unit":
                    f.death_timer += dt
                    if f.death_timer > 1.4:
                        remove.append(f)
                continue
            f.cooldown = max(0.0, f.cooldown - dt)
            if f.movable:
                self._unit_think(f, dt)
            else:
                self._turret_think(f)
        for f in remove:
            if f in self.entities:
                self.entities.remove(f)

    def _unit_think(self, f: Fighter, dt: float) -> None:
        if f.prefer_structure:
            # Siege tunnel vision: advance until a structure is in range, even while
            # enemy units are in range. This is what lets artillery break a lane
            # stalemate, and it is also the siege unit's clear weakness: it ignores the
            # units that are killing it.
            structure = self._acquire_structure_target(f)
            if structure is None:
                nearest = self._nearest_enemy_structure(f)
                if nearest is not None:
                    f.state = "advance"
                    self._move_toward(f, nearest.x, dt)
                    return
            target = structure
        else:
            target = self._acquire_target(f)
        f.target = target
        if target is None:
            f.state = "advance"
            self._move(f, dt)
            return
        if f.cooldown <= 0.0:
            f.state = "attack"
            self._fire(f, target)
        else:
            f.state = "hold"

    def _acquire_structure_target(self, self_ref: Fighter) -> Fighter | None:
        best: Fighter | None = None
        best_gap = float("inf")
        for e in self.entities:
            if not e.alive or e.side == self_ref.side or e.kind not in ("base", "turret"):
                continue
            gap = abs(e.x - self_ref.x) - (e.radius + self_ref.radius)
            if gap <= self_ref.attack_range and gap < best_gap:
                best = e
                best_gap = gap
        return best

    def _nearest_enemy_structure(self, self_ref: Fighter) -> Fighter | None:
        best: Fighter | None = None
        best_distance = float("inf")
        for e in self.entities:
            if not e.alive or e.side == self_ref.side or e.kind not in ("base", "turret"):
                continue
            distance = abs(e.x - self_ref.x)
            if distance < best_distance:
                best = e
                best_distance = distance
        return best

    def _move_toward(self, f: Fighter, target_x: float, dt: float) -> None:
        direction = 1.0 if target_x > f.x else -1.0
        f.x += direction * f.move_speed * dt
        f.x = max(50.0, min(FIELD_WIDTH - 50.0, f.x))

    def _turret_think(self, f: Fighter) -> None:
        target = self._acquire_target(f)
        f.target = target
        if target is not None and f.cooldown <= 0.0:
            self._fire(f, target)

    def _base_retaliate(self, base: Fighter) -> None:
        if base.cooldown > 0.0:
            return
        best: Fighter | None = None
        best_gap = float("inf")
        for e in self.entities:
            if e.kind == "base" or not e.alive or e.side == base.side:
                continue
            gap = abs(e.x - base.x) - (e.radius + base.radius)
            if gap <= base.attack_range and gap < best_gap:
                best = e
                best_gap = gap
        if best is None:
            return
        base.cooldown = base.attack_interval
        damage = base.damage
        if self.config.base_last_stand:
            fraction = base.health / max(base.max_health, 0.001)
            damage *= 1.0 + self.config.base_last_stand_bonus * (1.0 - fraction)
        self._apply_damage(base.side, best, damage, base.attack_type, source="base")

    def _move(self, f: Fighter, dt: float) -> None:
        direction = 1.0 if f.side == SIDE_PLAYER else -1.0
        f.x += direction * f.move_speed * dt
        f.x = max(50.0, min(FIELD_WIDTH - 50.0, f.x))

    def _acquire_target(self, self_ref: Fighter) -> Fighter | None:
        best: Fighter | None = None
        best_score = float("inf")
        for e in self.entities:
            if not e.alive or e.side == self_ref.side:
                continue
            gap = abs(e.x - self_ref.x) - (e.radius + self_ref.radius)
            if gap > self_ref.attack_range:
                continue
            weight = 0.0 if e.kind == "base" else -1.0
            if self_ref.prefer_structure and e.kind in ("base", "turret"):
                weight -= 1000.0
            score = gap + weight
            if score < best_score:
                best = e
                best_score = score
        return best

    def _fire(self, attacker: Fighter, target: Fighter) -> None:
        attacker.cooldown = attacker.attack_interval
        if attacker.projectile and attacker.projectile_speed > 0:
            self.projectiles.append(
                {
                    "side": attacker.side,
                    "x": attacker.x,
                    "target": target,
                    "speed": attacker.projectile_speed,
                    "base_damage": attacker.damage,
                    "attack_type": attacker.attack_type,
                    "splash": attacker.splash_radius,
                    "structure_multiplier": attacker.structure_multiplier,
                }
            )
        else:
            self._apply_damage(
                attacker.side, target, attacker.damage, attacker.attack_type,
                structure_multiplier=attacker.structure_multiplier, source="melee",
            )

    def _tick_projectiles(self, dt: float) -> None:
        done: list[dict[str, Any]] = []
        for p in self.projectiles:
            target: Fighter | None = p["target"]
            if target is None or not target.alive:
                done.append(p)
                continue
            direction = 1.0 if p["x"] < target.x else -1.0
            p["x"] += direction * float(p["speed"]) * dt
            if abs(target.x - float(p["x"])) <= 10.0 or direction * (
                float(p["x"]) - target.x
            ) > 0.0:
                self._apply_damage(
                    int(p["side"]), target, float(p["base_damage"]),
                    str(p["attack_type"]), splash=float(p["splash"]),
                    structure_multiplier=float(p["structure_multiplier"]),
                    source="projectile",
                )
                done.append(p)
        for p in done:
            if p in self.projectiles:
                self.projectiles.remove(p)

    # ------------------------------------------------------------------ damage

    def _xp_multiplier(self, side: int) -> float:
        if not self.config.catchup_enabled:
            return 1.0
        enemy = 1 - side
        era_deficit = max(0, self.era_index(enemy) - self.era_index(side))
        own_base = self.bases[side]
        enemy_base = self.bases[enemy]
        own_fraction = own_base.health / max(own_base.max_health, 0.001)
        enemy_fraction = enemy_base.health / max(enemy_base.max_health, 0.001)
        health_deficit = max(0.0, enemy_fraction - own_fraction)
        return min(
            self.config.catchup_xp_cap,
            1.0
            + self.config.catchup_xp_per_era * era_deficit
            + self.config.catchup_xp_per_health * health_deficit,
        )

    def _damage_amount(self, attacker_side: int, target: Fighter, base_damage: float,
                       attack_type: str, structure_multiplier: float = 1.0) -> float:
        amount = base_damage * self.config.multiplier(attack_type, target.armor_class)
        if target.kind in ("base", "turret"):
            amount *= structure_multiplier
            if (
                self.config.sudden_death_enabled
                and self.match_time > self.config.sudden_death_start
            ):
                span = max(1.0, self.config.time_limit_seconds - self.config.sudden_death_start)
                progress = min(1.0, (self.match_time - self.config.sudden_death_start) / span)
                amount *= 1.0 + self.config.sudden_death_structure_ramp * progress
        state = self.economy[attacker_side]
        if state.rally_timer > 0.0:
            amount *= 1.25
        target_state = self.economy[target.side]
        if target_state.fortify_timer > 0.0 and target.kind in ("base", "turret"):
            amount *= 0.55
        return amount

    def _apply_damage(self, attacker_side: int, target: Fighter, base_damage: float,
                      attack_type: str, splash: float = 0.0,
                      structure_multiplier: float = 1.0, source: str = "direct") -> None:
        if target is None or not target.alive or attacker_side not in self.economy:
            return
        amount = self._damage_amount(
            attacker_side, target, base_damage, attack_type, structure_multiplier
        )
        dealt = min(amount, target.health)
        target.health -= amount
        attacker = self.economy[attacker_side]
        attacker.damage_dealt += dealt
        self.economy[target.side].damage_taken += dealt
        if target.kind == "base" and self.economy[target.side].first_base_damage_time is None:
            self.economy[target.side].first_base_damage_time = self.match_time
            self.events.append(
                {"time": self.match_time, "event": "first_base_damage", "side": target.side}
            )
        xp = dealt * float(
            self.data.balance.get("economy", {}).get("damage_experience_per_point", 0.5)
        ) * self._xp_multiplier(attacker_side)
        attacker.experience += xp
        if splash > 0.0:
            for e in list(self.entities):
                if e is target or not e.alive or e.side == target.side:
                    continue
                if abs(e.x - target.x) <= splash + e.radius:
                    secondary = self._damage_amount(
                        attacker_side, e, base_damage * 0.6, attack_type,
                        structure_multiplier,
                    )
                    secondary_dealt = min(secondary, e.health)
                    e.health -= secondary
                    attacker.damage_dealt += secondary_dealt
                    self.economy[e.side].damage_taken += secondary_dealt
                    attacker.experience += secondary_dealt * float(
                        self.data.balance.get("economy", {}).get(
                            "damage_experience_per_point", 0.5
                        )
                    ) * self._xp_multiplier(attacker_side)
                    if e.health <= 0.0:
                        self._kill(e, attacker_side)
        if target.health <= 0.0:
            self._kill(target, attacker_side)

    def _kill(self, target: Fighter, killer_side: int) -> None:
        if not target.alive:
            return
        target.alive = False
        target.health = 0.0
        if target.kind == "base":
            self._end_match(1 - target.side, "base")
            return
        killer = self.economy[killer_side]
        target_state = self.economy[target.side]
        target_state.units_lost += 1
        bounty_mult = self.config.kill_bounty_multiplier
        if self.config.bounty_comeback_bonus > 0.0:
            killer_base = self.bases[killer_side]
            victim_base = self.bases[target.side]
            k_frac = killer_base.health / max(killer_base.max_health, 0.001)
            v_frac = victim_base.health / max(victim_base.max_health, 0.001)
            if k_frac < v_frac:
                bounty_mult *= 1.0 + self.config.bounty_comeback_bonus
        bounty = target.bounty * bounty_mult
        cap = float(self.data.balance.get("economy", {}).get("supply_cap", 1800))
        killer.supplies = min(cap, killer.supplies + bounty)
        killer.supplies_earned += bounty
        fraction = float(
            self.data.balance.get("economy", {}).get("kill_experience_fraction", 0.6)
        )
        killer.experience += target.bounty * fraction * self._xp_multiplier(killer_side)
        killer.kills += 1
        if target.kind == "unit":
            target.death_timer = 0.0
        else:
            if target in self.entities:
                self.entities.remove(target)

    def _separate(self) -> None:
        for side in SIDES:
            units = self.units_of(side)
            for i in range(len(units)):
                for j in range(i + 1, len(units)):
                    a = units[i]
                    b = units[j]
                    overlap = (a.radius + b.radius) - abs(a.x - b.x)
                    if overlap <= 0.0:
                        continue
                    push = overlap * 0.5
                    if a.x <= b.x:
                        a.x -= push
                        b.x += push
                    else:
                        a.x += push
                        b.x -= push
                    a.x = max(50.0, min(FIELD_WIDTH - 50.0, a.x))
                    b.x = max(50.0, min(FIELD_WIDTH - 50.0, b.x))

    # -------------------------------------------------------------------- end

    def _check_end(self) -> None:
        if self.ended:
            return
        dead = [side for side in SIDES if self.bases[side].health <= 0.0]
        if len(dead) == 2:
            # Simultaneous destruction is rare; a kill-count tiebreak is at least visible.
            p_kills = self.economy[SIDE_PLAYER].kills
            e_kills = self.economy[SIDE_ENEMY].kills
            if p_kills == e_kills:
                self._end_match(None, "base")
            else:
                self._end_match(SIDE_PLAYER if p_kills > e_kills else SIDE_ENEMY, "base")
            return
        if len(dead) == 1:
            self._end_match(1 - dead[0], "base")
            return
        limit = self.config.time_limit_seconds
        if self.match_time >= limit:
            if self.config.overtime_enabled and self.match_time < limit + self.config.overtime_seconds:
                return
            p = self.bases[SIDE_PLAYER]
            e = self.bases[SIDE_ENEMY]
            p_frac = p.health / max(p.max_health, 0.001)
            e_frac = e.health / max(e.max_health, 0.001)
            if abs(p_frac - e_frac) < 0.02:
                if not self.config.time_limit_kill_tiebreak:
                    # The shipped rule (battle.gd::_check_end): equal fractions are a
                    # draw; the clock does not consult the kill count.
                    self._end_match(None, "time")
                    return
                p_kills = self.economy[SIDE_PLAYER].kills
                e_kills = self.economy[SIDE_ENEMY].kills
                if p_kills == e_kills:
                    self._end_match(None, "time")
                else:
                    self._end_match(SIDE_PLAYER if p_kills > e_kills else SIDE_ENEMY, "time")
            else:
                self._end_match(SIDE_PLAYER if p_frac > e_frac else SIDE_ENEMY, "time")

    def _end_match(self, winner: int | None, reason: str) -> None:
        if self.ended:
            return
        self.ended = True
        self.ended_by = reason
        self.result = "draw" if winner is None else (
            "victory" if winner == SIDE_PLAYER else "defeat"
        )
        self.events.append(
            {"time": self.match_time, "event": "match_end", "winner": winner, "reason": reason}
        )

    # ---------------------------------------------------------------- spawn

    def _spawn_unit(self, side: int, unit: Unit) -> Fighter:
        f = Fighter(
            kind="unit", uid=self._next_uid, side=side,
            x=150.0 if side == SIDE_PLAYER else FIELD_WIDTH - 150.0,
            radius=UNIT_RADIUS,
            health=unit.health, max_health=unit.health,
            damage=unit.damage,
            attack_range=unit.attack_range,
            attack_interval=unit.attack_interval,
            move_speed=unit.move_speed,
            projectile=unit.projectile,
            projectile_speed=unit.projectile_speed,
            splash_radius=unit.splash_radius,
            bounty=unit.bounty,
            armor_class=unit.armor_class,
            attack_type=unit.attack_type,
            structure_multiplier=unit.structure_multiplier,
            prefer_structure=unit.prefer_structure,
            population_cost=unit.population_cost,
            unit=unit, unit_id=unit.id, movable=True,
            cooldown=self.rng[side].uniform(0.0, unit.attack_interval * 0.2),
        )
        self._next_uid += 1
        self.entities.append(f)
        return f

    def spawn_unit_at(self, side: int, unit_id: str, x: float) -> Fighter:
        f = self._spawn_unit(side, self.data.units[unit_id])
        f.x = x
        return f

    def _spawn_turret(self, side: int, row, slot: int) -> Fighter:
        base_x = 92.0 if side == SIDE_PLAYER else FIELD_WIDTH - 92.0
        offset = float(self.data.balance.get("battlefield", {}).get("turret_slot_offset", 92))
        direction = 1.0 if side == SIDE_PLAYER else -1.0
        f = Fighter(
            kind="turret", uid=self._next_uid, side=side,
            x=base_x + direction * (offset + slot * 34.0),
            radius=TURRET_RADIUS,
            health=row.health, max_health=row.health,
            damage=row.damage, attack_range=row.attack_range,
            attack_interval=row.attack_interval,
            move_speed=0.0, projectile=True,
            projectile_speed=row.projectile_speed,
            splash_radius=0.0,
            bounty=row.cost * 0.4,
            armor_class=row.armor_class,
            attack_type=row.attack_type,
            population_cost=row.population_cost,
            unit=None, unit_id=row.id, slot=slot, movable=False,
        )
        self._next_uid += 1
        self.entities.append(f)
        return f

    # ------------------------------------------------------------- telemetry

    def _stats(self, side: int) -> MatchStats:
        state = self.economy[side]
        base = self.bases[side]
        return MatchStats(
            side="player" if side == SIDE_PLAYER else "enemy",
            era_end=state.era_index,
            supplies_end=round(state.supplies, 2),
            experience_end=round(state.experience, 2),
            units_trained=state.units_trained,
            units_lost=state.units_lost,
            kills=state.kills,
            damage_dealt=round(state.damage_dealt, 1),
            damage_taken=round(state.damage_taken, 1),
            supplies_earned=round(state.supplies_earned, 1),
            supplies_spent=round(state.supplies_spent, 1),
            upkeep_paid=round(state.upkeep_paid, 1),
            turrets_bought=state.turrets_bought,
            base_upgrades=state.base_upgrades,
            repairs=state.repairs,
            abilities_used=state.abilities_used,
            max_army=state.max_army,
            first_era_time=None if state.first_era_time is None else round(state.first_era_time, 2),
            first_base_damage_time=(
                None if state.first_base_damage_time is None
                else round(state.first_base_damage_time, 2)
            ),
            composition=dict(sorted(state.composition.items())),
            points=round(
                state.damage_dealt
                + 100.0 * state.kills
                - 40.0 * state.units_lost
                + 0.5 * base.health,
                1,
            ),
        )

    def snapshot(self) -> dict[str, Any]:
        sides: dict[str, Any] = {}
        for side in SIDES:
            base = self.bases[side]
            sides["player" if side == SIDE_PLAYER else "enemy"] = {
                "era": self.era_index(side),
                "supplies": round(self.supplies(side), 1),
                "experience": round(self.experience(side), 1),
                "units": len(self.units_of(side)),
                "turrets": len(self.turrets_of(side)),
                "base_health": int(round(base.health)),
                "base_max_health": int(round(base.max_health)),
                "kills": self.economy[side].kills,
                "lost": self.economy[side].units_lost,
            }
        return {
            "time": round(self.match_time, 2),
            "ended": self.ended,
            "result": self.result,
            "ended_by": self.ended_by,
            "sides": sides,
            "entities": len(self.entities),
            "projectiles": len(self.projectiles),
        }

    def result_record(self, policy_player: str, policy_enemy: str) -> MatchResult:
        winner = "draw"
        if self.result == "victory":
            winner = "player"
        elif self.result == "defeat":
            winner = "enemy"
        return MatchResult(
            seed=self.seed,
            config_name=self.config.name,
            policy_player=policy_player,
            policy_enemy=policy_enemy,
            winner=winner,
            ended_by=self.ended_by or "time",
            duration=round(self.match_time, 2),
            player=self._stats(SIDE_PLAYER),
            enemy=self._stats(SIDE_ENEMY),
            events=self.events,
        )
