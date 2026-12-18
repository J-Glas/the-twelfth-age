"""Deterministic headless balance simulation for the three beta eras.

Run from the repository root:

    python3 scripts/balance_sim.py

The simulator reads the canonical JSON data, ports the simulation rules from
``game/scripts/battle.gd``, runs direct duels and full matches, and writes
``reports/balance_sim_2026-12-13.json``. It does not modify game data.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
import random
import statistics
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "game" / "data"
DEFAULT_OUTPUT = ROOT / "reports" / "balance_sim_2026-12-13.json"
DT = 1.0 / 60.0
PLAYER_INTERVAL = 0.75
DUEL_SECONDS = 90.0
DUEL_SEEDS = (1000, 1001, 1002)
DEFAULT_SEEDS = tuple(range(1000, 1030))
DRAFT_SEEDS = tuple(range(2000, 2012))
TARGET_SECONDS = (600.0, 900.0)

VARIANTS: dict[str, dict[str, Any]] = {
    "baseline": {},
    "unit_damage_-15pct": {"unit_damage_scale": 0.85},
    "unit_health_+20pct": {"unit_health_scale": 1.20},
    "base_health_+50pct": {"base_health_scale": 1.50},
    "income_-25pct": {"supply_scale": 0.75},
    "split_xp_45_90": {"era_stats": {
        "1": {"advance_experience": 45},
        "2": {"advance_experience": 90},
    }},
    "split_xp_60_90": {"era_stats": {
        "1": {"advance_experience": 60},
        "2": {"advance_experience": 90},
    }},
}

UNIT_VARIANTS: dict[str, dict[str, Any]] = {
    "mythic_sun_archer": {"damage": 12.0},
    "arcane_alchemist": {"damage": 24.0},
    "orbital_railgun": {"attack_interval": 2.00},
}


@dataclass
class BuildOrder:
    unit_id: str
    cost: float
    elapsed: float = 0.0
    build_seconds: float = 0.0


@dataclass
class Fighter:
    uid: int
    kind: str
    unit_id: str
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
    attack_type: str
    armor_class: str
    preferred_target: str
    kite_radius: float
    bounty: float
    alive: bool = True
    cooldown: float = 0.0
    death_timer: float = 0.0
    slot: int = -1


@dataclass
class Projectile:
    side: int
    x: float
    target: Fighter
    attacker: Fighter
    speed: float
    damage: float
    attack_type: str
    splash: float


@dataclass
class PendingSpecial:
    side: int
    row: dict[str, Any]
    positions: list[float]
    timer: float


@dataclass
class SideState:
    supplies: float
    experience: float = 0.0
    # Issue #236 gate: experience earned in combat, tracked separately so the era
    # advance can cap its contribution (see _gated_experience).
    combat_experience: float = 0.0
    era_index: int = 0
    base_upgrades: int = 0
    turrets_bought: int = 0
    units_trained: int = 0
    queue: list[BuildOrder] = field(default_factory=list)
    special_cooldown: float = 0.0
    specials_fired: int = 0
    units_lost: int = 0
    kills: int = 0
    damage_dealt: float = 0.0
    damage_taken: float = 0.0
    trained_by_unit: Counter = field(default_factory=Counter)
    lost_by_unit: Counter = field(default_factory=Counter)
    kills_by_unit: Counter = field(default_factory=Counter)
    damage_by_unit: Counter = field(default_factory=Counter)


class BalanceSimulation:
    def __init__(
        self,
        data: dict[str, Any],
        seed: int,
        *,
        starting_era: int = 0,
        player_policy: str = "dearest",
        enemy_policy: str = "ai",
        player_ai: bool = False,
        enemy_ai: bool = True,
        forced_unit: str = "",
        overrides: dict[str, Any] | None = None,
    ) -> None:
        self.data = copy.deepcopy(data)
        self.overrides = overrides or {}
        self._apply_overrides()
        self.seed = seed
        self.rng = random.Random(seed)
        self.starting_era = starting_era
        self.player_policy = player_policy
        self.enemy_policy = enemy_policy
        self.ai_controlled = {0: player_ai, 1: enemy_ai}
        self.forced_unit = forced_unit
        self.time = 0.0
        self.ended = False
        self.result = ""
        self.end_reason = ""
        self.entities: list[Fighter] = []
        self.bases: dict[int, Fighter] = {}
        self.sides: list[SideState] = []
        self.projectiles: list[Projectile] = []
        self.pending_specials: list[PendingSpecial] = []
        self.ai_timers = {0: 0.0, 1: 0.0}
        self.player_timer = 0.0
        self.era_one_at = {side: 0.0 if starting_era >= 1 else -1.0 for side in (0, 1)}
        self.era_two_at = {side: 0.0 if starting_era >= 2 else -1.0 for side in (0, 1)}
        self.next_uid = 1
        self._setup()

    def _apply_overrides(self) -> None:
        damage_scale = float(self.overrides.get("unit_damage_scale", 1.0))
        health_scale = float(self.overrides.get("unit_health_scale", 1.0))
        base_scale = float(self.overrides.get("base_health_scale", 1.0))
        supply_scale = float(self.overrides.get("supply_scale", 1.0))
        for row in self.data["units"]["units"]:
            row["damage"] = float(row["damage"]) * damage_scale
            row["health"] = float(row["health"]) * health_scale
        for row in self.data["ages"]["eras"]:
            row["base_health"] = float(row["base_health"]) * base_scale
            row["supply_per_second"] = float(row["supply_per_second"]) * supply_scale
        for unit_id, changes in self.overrides.get("unit_stats", {}).items():
            row = next(row for row in self.data["units"]["units"] if row["id"] == unit_id)
            row.update(changes)
        for era_index, changes in self.overrides.get("era_stats", {}).items():
            self.data["ages"]["eras"][int(era_index)].update(changes)

    def _setup(self) -> None:
        balance = self.data["balance"]
        economy = balance["economy"]
        match = balance["match"]
        battlefield = balance["battlefield"]
        eras = self.data["ages"]["eras"]
        for side in (0, 1):
            era = eras[self.starting_era]
            self.sides.append(SideState(
                supplies=float(economy["starting_supplies"]),
                era_index=self.starting_era,
            ))
            base = Fighter(
                uid=self.next_uid,
                kind="base",
                unit_id="",
                side=side,
                x=float(battlefield["player_base_x" if side == 0 else "enemy_base_x"]),
                radius=float(battlefield["base_radius"]),
                health=float(era["base_health"]),
                max_health=float(era["base_health"]),
                damage=float(match["base_retaliation_damage"]),
                attack_range=float(match["base_retaliation_range"]),
                attack_interval=float(match["base_retaliation_interval"]),
                move_speed=0.0,
                projectile=False,
                projectile_speed=0.0,
                splash_radius=0.0,
                attack_type=balance["combat"]["default_attack_type"],
                armor_class=balance["combat"]["default_armor_class"],
                preferred_target="",
                kite_radius=0.0,
                bounty=0.0,
            )
            self.next_uid += 1
            self.bases[side] = base
            self.entities.append(base)

    def step(self, delta: float = DT) -> None:
        if self.ended:
            return
        self.time += delta
        self._tick_economy(delta)
        self._tick_queue(delta)
        self._tick_ai(delta)
        if self.ended:
            return
        self._tick_fighters(delta)
        if self.ended:
            return
        self._tick_projectiles(delta)
        if self.ended:
            return
        self._tick_pending_specials(delta)
        if self.ended:
            return
        self._tick_attrition(delta)
        self._separate()
        self._check_end()

    def run(self) -> None:
        limit = float(self.data["balance"]["match"]["time_limit_seconds"])
        while not self.ended and self.time < limit:
            self.step(DT)
            if self.ended:
                break
            if not self.ai_controlled[0]:
                self.player_timer -= DT
                if self.player_timer <= 0.0:
                    self.player_timer += PLAYER_INTERVAL
                    self._run_player_policy()

    def _tick_economy(self, delta: float) -> None:
        balance = self.data["balance"]
        cap = float(balance["economy"]["supply_cap"])
        double = balance["match"].get("double_gold", {})
        gold_multiplier = 1.0
        if float(double.get("multiplier", 1.0)) > 1.0 \
                and self.time >= float(double.get("starts_after_seconds", math.inf)):
            gold_multiplier = float(double["multiplier"])
        passive_xp = float(balance["economy"].get("passive_experience_per_second", 0.0))
        for side in (0, 1):
            state = self.sides[side]
            rate = float(self.data["ages"]["eras"][state.era_index]["supply_per_second"])
            state.supplies = min(cap, state.supplies + rate * self._income_multiplier(side)
                                 * gold_multiplier * delta)
            if passive_xp > 0.0:
                state.experience += passive_xp * self._experience_multiplier(side) * delta
            state.special_cooldown = max(0.0, state.special_cooldown - delta)

    def _income_multiplier(self, side: int) -> float:
        if not self.ai_controlled[side]:
            return 1.0
        return float(self._difficulty_tier().get("income_scale", 1.0))

    def _experience_multiplier(self, side: int) -> float:
        if not self.ai_controlled[side]:
            return 1.0
        tier = self._difficulty_tier()
        return float(tier.get("experience_scale", tier.get("income_scale", 1.0)))

    def _tick_queue(self, delta: float) -> None:
        for side in (0, 1):
            queue = self.sides[side].queue
            if not queue:
                continue
            head = queue[0]
            if int(self._unit(head.unit_id).get("era_index", -1)) != self.sides[side].era_index:
                queue.pop(0)
                self.sides[side].supplies += float(head.cost)
                continue
            head.elapsed += delta
            if head.elapsed + 1e-12 < head.build_seconds:
                continue
            queue.pop(0)
            self.sides[side].units_trained += 1
            self._spawn_unit(side, head.unit_id)

    def _tick_ai(self, delta: float) -> None:
        interval = float(self.data["balance"]["ai"]["think_interval_seconds"])
        for side in (0, 1):
            if not self.ai_controlled[side]:
                continue
            self.ai_timers[side] -= delta
            if self.ai_timers[side] > 0.0:
                continue
            self.ai_timers[side] = interval
            self._ai_decide(side)
            if self.ended:
                return

    def _run_player_policy(self) -> None:
        if self.ended:
            return
        if self.player_policy in ("dearest", "saving", "spam_unit"):
            if self._can_use_special(0)["ok"]:
                self._use_special(0)
            if self._can_advance_era(0)["ok"]:
                self._advance_era(0)
                return
            self._train_policy_unit(0)
            return
        if self.player_policy == "ai":
            self._ai_decide(0)

    def _train_policy_unit(self, side: int) -> None:
        if self.player_policy == "spam_unit" and side == 0:
            if self.forced_unit and self._can_train(side, self.forced_unit)["ok"]:
                self._train_unit(side, self.forced_unit)
            return
        roster = self._roster(self.sides[side].era_index)
        order = sorted(roster, key=lambda unit_id: float(self._unit(unit_id)["cost"]), reverse=True)
        for unit_id in order:
            if self._can_train(side, unit_id)["ok"]:
                self._train_unit(side, unit_id)
                return

    def _ai_decide(self, side: int) -> None:
        if self.ended:
            return
        cfg = dict(self.data["balance"]["ai"])
        cfg.update(self._difficulty_tier())
        if self.rng.random() < float(cfg.get("hesitation_chance", 0.0)):
            return
        army = sum(1 for entity in self.entities
                   if entity.kind == "unit" and entity.side == side and entity.alive)
        threatened = self._ai_pressure(side) >= 2
        if self._ai_wants_special(side, cfg):
            self._use_special(side)
            return
        if self._ai_special_pending(side, cfg):
            return
        if self._next_era_available(side) and not threatened \
                and self._can_advance_era(side)["ok"] \
                and army >= int(cfg.get("min_army_before_era_up", 3)):
            self._advance_era(side)
            return
        turret_timer = float(cfg.get("turret_after_seconds", 120.0))
        defensive_timer = float(cfg.get("defensive_turret_seconds", 9999.0))
        wants_turret = self.time > turret_timer
        if not wants_turret and self._ai_pressure(side) >= 2:
            wants_turret = self.time > defensive_timer
        if wants_turret:
            max_turrets = int(cfg.get("max_turrets", 2))
            if self._turret_count(side) < max_turrets and self._can_buy_turret(side)["ok"]:
                row = self._turret_row(side)
                if self.sides[side].supplies >= float(row["cost"]) * 1.6:
                    self._buy_turret(side)
                    return
        best_id = ""
        best_score = -1.0
        counter_aware = bool(cfg.get("counter_aware", False))
        roster = self._roster(self.sides[side].era_index)
        for unit_id in roster:
            row = self._unit(unit_id)
            if self.sides[side].supplies < float(row["cost"]):
                continue
            if not self._can_train(side, unit_id)["ok"]:
                continue
            if not counter_aware:
                best_id = unit_id
                break
            score = self._ai_unit_score(side, unit_id) + float(row["cost"]) * 0.0001
            if score > best_score:
                best_score = score
                best_id = unit_id
        if best_id:
            self._train_unit(side, best_id)

    def _ai_pressure(self, side: int) -> int:
        battlefield = self.data["balance"]["battlefield"]
        own_x = float(battlefield["player_base_x" if side == 0 else "enemy_base_x"])
        width = float(battlefield["width"])
        return sum(
            1 for entity in self.entities
            if entity.side != side and entity.alive and entity.kind != "base"
            and abs(entity.x - own_x) < width * 0.35
        )

    def _ai_cluster(self, side: int, radius: float) -> int:
        xs = [entity.x for entity in self.entities
              if entity.side != side and entity.alive and entity.kind != "base"]
        return max((sum(1 for other in xs if abs(x - other) <= radius) for x in xs), default=0)

    def _ai_wants_special(self, side: int, cfg: dict[str, Any]) -> bool:
        policy = str(cfg.get("special_policy", "never"))
        if policy == "never" or not self._can_use_special(side)["ok"]:
            return False
        if policy == "ready":
            return True
        return self._ai_cluster(side, float(self._special_row(side).get("radius", 150.0))) >= 2

    def _ai_special_pending(self, side: int, cfg: dict[str, Any]) -> bool:
        # Mirror of battle.gd: a clustered special with its cluster present but its cost
        # not yet banked holds spending until the bank covers it.
        if str(cfg.get("special_policy", "never")) != "clustered":
            return False
        row = self._special_row(side)
        if not row or self.sides[side].special_cooldown > 0.0:
            return False
        if self.sides[side].supplies >= float(row.get("cost", 0.0)):
            return False
        # Holding window is twice the strike radius (battle.gd); firing needs a true cluster.
        return self._ai_cluster(side, float(row.get("radius", 150.0)) * 2.0) >= 2

    def _ai_unit_score(self, side: int, unit_id: str) -> float:
        row = self._unit(unit_id)
        attack = str(row.get("attack_type", ""))
        armor = str(row.get("armor_class", ""))
        offence = 0.0
        defence = 0.0
        seen = 0
        for entity in self.entities:
            if entity.side == side or not entity.alive or entity.kind != "unit":
                continue
            foe = self._unit(entity.unit_id)
            offence += self._attack_multiplier(attack, str(foe.get("armor_class", "")))
            incoming = self._attack_multiplier(str(foe.get("attack_type", "")), armor)
            defence += 1.0 / max(incoming, 0.01)
            seen += 1
        if seen == 0:
            return 1.0
        score = (offence / seen) * 0.55 + (defence / seen) * 0.25
        own = Counter(
            self._unit(entity.unit_id).get("role", "")
            for entity in self.entities
            if entity.side == side and entity.alive and entity.kind == "unit"
        )
        foe = Counter(
            self._unit(entity.unit_id).get("role", "")
            for entity in self.entities
            if entity.side != side and entity.alive and entity.kind == "unit"
        )
        role = str(row.get("role", ""))
        ranged_own = own["ranged"] + own["siege"]
        front_own = own["melee"]
        if role in ("ranged", "siege") and ranged_own * 2 <= front_own:
            score += 0.30
        foe_total = sum(foe.values())
        if foe_total > 0:
            foe_melee = foe["melee"]
            foe_shooting = foe["ranged"] + foe["siege"]
            if foe_melee * 5 >= foe_total * 4 and role in ("ranged", "siege"):
                score += 0.25
            elif foe_shooting * 5 >= foe_total * 4 and role == "melee":
                score += 0.25
        return score

    def _tick_fighters(self, delta: float) -> None:
        finished: list[Fighter] = []
        for entity in self.entities.copy():
            if entity.kind == "base":
                entity.cooldown = max(0.0, entity.cooldown - delta)
                self._base_retaliate(entity)
                continue
            if not entity.alive:
                if entity.kind == "unit":
                    entity.death_timer += delta
                    if entity.death_timer > 1.4:
                        finished.append(entity)
                continue
            entity.cooldown = max(0.0, entity.cooldown - delta)
            if entity.kind == "unit":
                self._unit_think(entity, delta)
            else:
                self._turret_think(entity)
            if self.ended:
                return
        for entity in finished:
            if entity in self.entities:
                self.entities.remove(entity)

    def _unit_think(self, entity: Fighter, delta: float) -> None:
        target = self._acquire_target(entity)
        threat = self._kite_threat(entity)
        if threat is not None:
            direction = -1.0 if threat.x > entity.x else 1.0
            self._move(entity, delta, direction)
        elif target is None:
            self._move(entity, delta)
            return
        if target is not None and entity.cooldown <= 0.0:
            self._fire(entity, target)

    def _turret_think(self, entity: Fighter) -> None:
        target = self._acquire_target(entity)
        if target is not None and entity.cooldown <= 0.0:
            self._fire(entity, target)

    def _base_retaliate(self, base: Fighter) -> None:
        if base.cooldown > 0.0:
            return
        best = None
        best_gap = math.inf
        for entity in self.entities:
            if entity.kind == "base" or not entity.alive or entity.side == base.side:
                continue
            gap = abs(entity.x - base.x) - (entity.radius + base.radius)
            if gap <= base.attack_range and gap < best_gap:
                best = entity
                best_gap = gap
        if best is not None:
            base.cooldown = base.attack_interval
            self._apply_damage(base.side, best, base.damage, attack_type=base.attack_type)

    def _move(self, entity: Fighter, delta: float, direction: float = 0.0) -> None:
        if direction == 0.0:
            direction = 1.0 if entity.side == 0 else -1.0
        entity.x += direction * entity.move_speed * delta
        width = float(self.data["balance"]["battlefield"]["width"])
        entity.x = min(max(entity.x, 50.0), width - 50.0)

    def _kite_threat(self, entity: Fighter) -> Fighter | None:
        if entity.kite_radius <= 0.0:
            return None
        threat = None
        best_gap = math.inf
        for other in self.entities:
            if not other.alive or other.side == entity.side:
                continue
            gap = abs(other.x - entity.x) - (other.radius + entity.radius)
            if gap <= entity.kite_radius and gap < best_gap:
                threat = other
                best_gap = gap
        return threat

    def _acquire_target(self, entity: Fighter) -> Fighter | None:
        best = None
        best_score = math.inf
        preference_bonus = float(self.data["balance"]["combat"]["target_preference_bonus"])
        for other in self.entities:
            if not other.alive or other.side == entity.side:
                continue
            gap = abs(other.x - entity.x) - (other.radius + entity.radius)
            if gap > entity.attack_range:
                continue
            weight = 0.0 if other.kind == "base" else -1.0
            if other.kind != "base" and entity.preferred_target \
                    and other.armor_class == entity.preferred_target:
                weight -= preference_bonus
                if other.health < other.max_health:
                    weight -= preference_bonus
            score = gap + weight
            if score < best_score:
                best = other
                best_score = score
        return best

    def _fire(self, attacker: Fighter, target: Fighter) -> None:
        attacker.cooldown = attacker.attack_interval
        if attacker.projectile:
            self.projectiles.append(Projectile(
                side=attacker.side,
                x=attacker.x,
                target=target,
                attacker=attacker,
                speed=attacker.projectile_speed,
                damage=attacker.damage,
                attack_type=attacker.attack_type,
                splash=attacker.splash_radius,
            ))
        else:
            self._apply_damage(attacker.side, target, attacker.damage,
                               attack_type=attacker.attack_type, attacker=attacker)

    def _tick_projectiles(self, delta: float) -> None:
        done: list[Projectile] = []
        for projectile in self.projectiles:
            target = projectile.target
            if not target.alive:
                done.append(projectile)
                continue
            direction = 1.0 if projectile.x < target.x else -1.0
            projectile.x += direction * projectile.speed * delta
            if abs(target.x - projectile.x) <= 10.0 \
                    or direction * (projectile.x - target.x) > 0.0:
                self._apply_damage(projectile.side, target, projectile.damage,
                                   splash=projectile.splash,
                                   attack_type=projectile.attack_type,
                                   attacker=projectile.attacker)
                done.append(projectile)
                if self.ended:
                    break
        for projectile in done:
            if projectile in self.projectiles:
                self.projectiles.remove(projectile)

    def _tick_pending_specials(self, delta: float) -> None:
        for pending in self.pending_specials.copy():
            pending.timer -= delta
            if pending.timer > 0.0:
                continue
            self._resolve_special(pending.side, pending.row, pending.positions)
            self.pending_specials.remove(pending)
            if self.ended:
                return

    def _apply_damage(
        self,
        attacker_side: int,
        target: Fighter,
        amount: float,
        splash: float = 0.0,
        attack_type: str = "",
        attacker: Fighter | None = None,
    ) -> None:
        if not target.alive or target.kind == "turret":
            # Turrets are indestructible defensive support (owner order 2026-12-15).
            return
        scaled = amount * self._attack_multiplier(attack_type, target.armor_class)
        dealt = min(scaled, target.health)
        target.health -= scaled
        state = self.sides[attacker_side]
        dealt_xp = dealt * float(self.data["balance"]["economy"]["damage_experience_per_point"])
        state.experience += dealt_xp
        state.combat_experience += dealt_xp
        state.damage_dealt += dealt
        self.sides[target.side].damage_taken += dealt
        if attacker is not None and attacker.kind == "unit":
            state.damage_by_unit[attacker.unit_id] += dealt
        if splash > 0.0:
            for other in self.entities.copy():
                if other is target or not other.alive or other.side == attacker_side \
                        or other.kind == "turret":
                    continue
                if abs(other.x - target.x) <= splash + other.radius:
                    secondary = scaled * 0.6
                    secondary_dealt = min(secondary, other.health)
                    other.health -= secondary
                    secondary_xp = secondary_dealt * float(
                        self.data["balance"]["economy"]["damage_experience_per_point"]
                    )
                    state.experience += secondary_xp
                    state.combat_experience += secondary_xp
                    state.damage_dealt += secondary_dealt
                    self.sides[other.side].damage_taken += secondary_dealt
                    if attacker is not None and attacker.kind == "unit":
                        state.damage_by_unit[attacker.unit_id] += secondary_dealt
                    if other.health <= 0.0:
                        self._kill(other, attacker_side, attacker)
                        if self.ended:
                            return
        if target.health <= 0.0:
            self._kill(target, attacker_side, attacker)

    def _kill(self, target: Fighter, killer_side: int, attacker: Fighter | None = None) -> None:
        if not target.alive:
            return
        target.alive = False
        target.health = 0.0
        if target.kind == "base":
            self._end_match(killer_side, "base_destroyed")
            return
        state = self.sides[killer_side]
        bounty = target.bounty * float(self.data["balance"]["economy"]["kill_bounty_multiplier"])
        cap = float(self.data["balance"]["economy"]["supply_cap"])
        state.supplies = min(cap, state.supplies + bounty)
        kill_xp = target.bounty * float(
            self.data["balance"]["economy"]["kill_experience_fraction"]
        )
        state.experience += kill_xp
        state.combat_experience += kill_xp
        state.kills += 1
        if attacker is not None and attacker.kind == "unit":
            state.kills_by_unit[attacker.unit_id] += 1
        self.sides[target.side].units_lost += 1
        if target.kind == "unit":
            self.sides[target.side].lost_by_unit[target.unit_id] += 1
        elif target.kind == "turret" and target in self.entities:
            self.entities.remove(target)

    def _end_match(self, winner_side: int, reason: str) -> None:
        if self.ended:
            return
        self.ended = True
        self.result = "victory" if winner_side == 0 else "defeat"
        self.end_reason = reason

    def _tick_attrition(self, delta: float) -> None:
        cfg = self.data["balance"]["match"].get("attrition", {})
        rate = float(cfg.get("base_decay_fraction_per_second", 0.0))
        if rate <= 0.0 or self.time < float(cfg.get("starts_after_seconds", 0.0)):
            return
        player = self.bases[0]
        enemy = self.bases[1]
        player_after = player.health - player.max_health * rate * delta
        enemy_after = enemy.health - enemy.max_health * rate * delta
        if player_after <= 0.0 or enemy_after <= 0.0:
            if player.health / player.max_health <= enemy.health / enemy.max_health:
                player.health = 0.0
                self._end_match(1, "attrition")
            else:
                enemy.health = 0.0
                self._end_match(0, "attrition")
            return
        player.health = player_after
        enemy.health = enemy_after

    def _separate(self) -> None:
        for side in (0, 1):
            units = [entity for entity in self.entities
                     if entity.kind == "unit" and entity.side == side and entity.alive]
            for index, first in enumerate(units):
                for second in units[index + 1:]:
                    overlap = (first.radius + second.radius) - abs(first.x - second.x)
                    if overlap <= 0.0:
                        continue
                    push = overlap * 0.5
                    if first.x <= second.x:
                        first.x -= push
                        second.x += push
                    else:
                        first.x += push
                        second.x -= push

    def _check_end(self) -> None:
        if self.ended:
            return
        for side in (0, 1):
            if self.bases[side].health <= 0.0:
                self._end_match(1 - side, "base_destroyed")
                return
        limit = float(self.data["balance"]["match"]["time_limit_seconds"])
        if self.time >= limit:
            player_fraction = self.bases[0].health / self.bases[0].max_health
            enemy_fraction = self.bases[1].health / self.bases[1].max_health
            self.ended = True
            self.end_reason = "time_limit"
            if abs(player_fraction - enemy_fraction) < 0.02:
                self.result = "draw"
            else:
                self.result = "victory" if player_fraction > enemy_fraction else "defeat"

    def _can_train(self, side: int, unit_id: str) -> dict[str, Any]:
        row = self._unit(unit_id)
        if not row:
            return {"ok": False, "reason": "unknown unit"}
        state = self.sides[side]
        if int(row.get("era_index", 0)) != state.era_index:
            return {"ok": False, "reason": "era locked"}
        if state.supplies < float(row["cost"]):
            return {"ok": False, "reason": "not enough supplies"}
        if len(state.queue) >= int(self.data["balance"]["economy"]["queue_slots"]):
            return {"ok": False, "reason": "queue full"}
        if self._population(side) + len(state.queue) >= int(
                self.data["balance"]["match"]["population_cap"]):
            return {"ok": False, "reason": "population full"}
        if self.ended:
            return {"ok": False, "reason": "match over"}
        return {"ok": True, "reason": ""}

    def _train_unit(self, side: int, unit_id: str) -> bool:
        check = self._can_train(side, unit_id)
        if not check["ok"]:
            return False
        row = self._unit(unit_id)
        state = self.sides[side]
        cost = float(row["cost"])
        state.supplies -= cost
        build_seconds = float(row.get("build_seconds", max(
            0.1, cost * float(self.data["balance"]["economy"]["build_seconds_per_cost"])
        )))
        state.queue.append(BuildOrder(unit_id=unit_id, cost=cost, build_seconds=build_seconds))
        return True

    def _spawn_unit(self, side: int, unit_id: str) -> Fighter:
        row = self._unit(unit_id)
        battlefield = self.data["balance"]["battlefield"]
        entity = Fighter(
            uid=self.next_uid,
            kind="unit",
            unit_id=unit_id,
            side=side,
            x=float(battlefield["player_spawn_x" if side == 0 else "enemy_spawn_x"]),
            radius=float(battlefield["unit_radius"]),
            health=float(row["health"]),
            max_health=float(row["health"]),
            damage=float(row["damage"]),
            attack_range=float(row["attack_range"]),
            attack_interval=float(row["attack_interval"]),
            move_speed=float(row["move_speed"]),
            projectile=bool(row.get("projectile", False)),
            projectile_speed=float(row.get("projectile_speed", 0.0)),
            splash_radius=float(row.get("splash_radius", 0.0)),
            attack_type=str(row.get("attack_type", "")),
            armor_class=str(row.get("armor_class", "")),
            preferred_target=str(row.get("preferred_target", "")),
            kite_radius=float(row.get("kite_radius", 0.0)),
            bounty=float(row["bounty"]),
        )
        self.next_uid += 1
        self.entities.append(entity)
        self.sides[side].trained_by_unit[unit_id] += 1
        return entity

    def spawn_unit_at(self, side: int, unit_id: str, x: float) -> Fighter:
        entity = self._spawn_unit(side, unit_id)
        entity.x = x
        return entity

    def _next_era_available(self, side: int) -> bool:
        return self.sides[side].era_index + 1 < len(self.data["ages"]["eras"])

    def _gated_experience(self, state: SideState, threshold: float) -> float:
        # Issue #236 gate (owner fix 2026-12-18): combat XP counts toward the next
        # era advance only up to `economy.combat_experience_cap_fraction` of its
        # threshold; the rest must come from passive XP, so fighting alone cannot
        # rush the first era (a 0.3 cap puts the era-1 floor at (1-0.3)*140/0.8 = 122.5 s).
        cap_fraction = float(self.data["balance"]["economy"].get(
            "combat_experience_cap_fraction", 1.0))
        if cap_fraction >= 1.0:
            return state.experience
        return state.experience - max(0.0, state.combat_experience - cap_fraction * threshold)

    def _can_advance_era(self, side: int) -> dict[str, Any]:
        if not self._next_era_available(side):
            return {"ok": False, "reason": "final era"}
        state = self.sides[side]
        threshold = float(self.data["ages"]["eras"][state.era_index + 1]["advance_experience"])
        if self._gated_experience(state, threshold) < threshold:
            return {"ok": False, "reason": "not enough experience"}
        if self.ended:
            return {"ok": False, "reason": "match over"}
        return {"ok": True, "reason": ""}

    def _advance_era(self, side: int) -> bool:
        if not self._can_advance_era(side)["ok"]:
            return False
        state = self.sides[side]
        state.era_index += 1
        if state.era_index == 1 and self.era_one_at[side] < 0.0:
            self.era_one_at[side] = self.time
        if state.era_index == 2 and self.era_two_at[side] < 0.0:
            self.era_two_at[side] = self.time
        # Issue #170: advancing clears every earlier-era unit on the field, on both
        # sides, and refunds/drops their queued orders. Built turrets stay standing.
        for entity in list(self.entities):
            if entity.kind != "unit" or not entity.alive:
                continue
            if int(self._unit(entity.unit_id).get("era_index", state.era_index)) < state.era_index:
                entity.alive = False
                entity.health = 0.0
                self.sides[entity.side].units_lost += 1
                self.entities.remove(entity)
        for other in (0, 1):
            kept = []
            for order in self.sides[other].queue:
                if int(self._unit(order.unit_id).get("era_index", -1)) < state.era_index:
                    self.sides[other].supplies += float(order.cost)
                else:
                    kept.append(order)
            self.sides[other].queue = kept
        base = self.bases[side]
        new_max = float(self.data["ages"]["eras"][state.era_index]["base_health"])
        heal_fraction = float(self.data["balance"]["base"]["era_advance_heal_fraction"])
        missing = max(0.0, new_max - base.health)
        base.max_health = new_max
        base.health = min(new_max, base.health + missing * heal_fraction)
        return True

    def _special_row(self, side: int) -> dict[str, Any]:
        era_index = self.sides[side].era_index
        for row in self.data["specials"]["specials"]:
            if int(row["era_index"]) == era_index:
                return row
        return {}

    def _can_use_special(self, side: int) -> dict[str, Any]:
        row = self._special_row(side)
        if not row:
            return {"ok": False, "reason": "no special"}
        if self.ended:
            return {"ok": False, "reason": "match over"}
        if self.sides[side].special_cooldown > 0.0:
            return {"ok": False, "reason": "recharging"}
        if self.sides[side].supplies < float(row["cost"]):
            return {"ok": False, "reason": "not enough supplies"}
        return {"ok": True, "reason": ""}

    def _use_special(self, side: int) -> bool:
        if not self._can_use_special(side)["ok"]:
            return False
        row = self._special_row(side)
        state = self.sides[side]
        state.supplies -= float(row["cost"])
        state.special_cooldown = float(row["cooldown"])
        state.specials_fired += 1
        positions = self._compute_special_positions(side, row)
        # Issue #237 mirror: both sides queue the cinematic and damage lands at the impact
        # moment (build-up + descent from balance.json fx.era_special), at the positions
        # locked here. The aftermath is presentation only, so the pending entry ends at
        # impact in the sim - no number in it can change a hit.
        special_fx = self.data["balance"].get("fx", {}).get("era_special", {})
        impact_at = float(special_fx.get("buildup_seconds", 1.5)) \
            + float(special_fx.get("descent_seconds", 2.5))
        self.pending_specials.append(PendingSpecial(side, row, positions, impact_at))
        return True

    def _compute_special_positions(self, side: int, row: dict[str, Any]) -> list[float]:
        enemy = 1 - side
        battlefield = self.data["balance"]["battlefield"]
        low = float(battlefield["player_spawn_x" if enemy == 0 else "enemy_spawn_x"])
        high = low
        for entity in self.entities:
            if entity.side == enemy and entity.alive and entity.kind != "base":
                low = min(low, entity.x)
                high = max(high, entity.x)
        radius = float(row.get("radius", 150.0))
        span = max(high - low, radius)
        strikes = max(1, int(row.get("strikes", 1)))
        positions = []
        for index in range(strikes):
            share = 0.5 if strikes == 1 else index / (strikes - 1)
            positions.append(low + span * (0.25 + share * 0.5))
        return positions

    def _resolve_special(self, side: int, row: dict[str, Any], positions: list[float]) -> None:
        enemy = 1 - side
        radius = float(row.get("radius", 150.0))
        damage = float(row.get("damage", 0.0))
        for position in positions:
            for entity in self.entities.copy():
                if entity.side != enemy or not entity.alive:
                    continue
                if abs(entity.x - position) <= radius:
                    self._apply_damage(side, entity, damage)
                    if self.ended:
                        return

    def _turret_row(self, side: int) -> dict[str, Any]:
        turret_id = self.data["ages"]["eras"][self.sides[side].era_index]["turret"]
        return next(row for row in self.data["structures"]["structures"] if row["id"] == turret_id)

    def _can_buy_turret(self, side: int) -> dict[str, Any]:
        row = self._turret_row(side)
        state = self.sides[side]
        if self._free_turret_slot(side) < 0:
            return {"ok": False, "reason": "turret slots full"}
        if len(state.queue) >= int(self.data["balance"]["economy"]["queue_slots"]):
            return {"ok": False, "reason": "queue full"}
        if self._population(side) + len(state.queue) >= int(
                self.data["balance"]["match"]["population_cap"]):
            return {"ok": False, "reason": "population full"}
        if state.supplies < float(row["cost"]):
            return {"ok": False, "reason": "not enough supplies"}
        if self.ended:
            return {"ok": False, "reason": "match over"}
        return {"ok": True, "reason": ""}

    def _buy_turret(self, side: int, turret_id: str = "") -> bool:
        if not self._can_buy_turret(side)["ok"]:
            return False
        row = self._turret_row(side) if not turret_id else next(
            row for row in self.data["structures"]["structures"] if row["id"] == turret_id)
        state = self.sides[side]
        state.supplies -= float(row["cost"])
        state.turrets_bought += 1
        battlefield = self.data["balance"]["battlefield"]
        base_x = float(battlefield["player_base_x" if side == 0 else "enemy_base_x"])
        enemy_base_x = float(battlefield["enemy_base_x" if side == 0 else "player_base_x"])
        direction = 1.0 if side == 0 else -1.0
        slot = self._free_turret_slot(side)
        combat_offsets = battlefield["turret_combat_offsets"]
        turret_x = base_x + direction * float(combat_offsets[slot])
        base_gap_cap = abs(enemy_base_x - turret_x) \
            - (float(battlefield["base_radius"]) + float(battlefield["turret_radius"])) - 1.0
        entity = Fighter(
            uid=self.next_uid,
            kind="turret",
            unit_id=str(row["id"]),
            side=side,
            x=turret_x,
            radius=float(battlefield["turret_radius"]),
            health=float(row["health"]),
            max_health=float(row["health"]),
            damage=float(row["damage"]),
            attack_range=min(float(row["attack_range"]) * float(
                self.data["balance"]["combat"]["turret_range_multiplier"]),
                max(base_gap_cap, 0.0)),
            attack_interval=float(row["attack_interval"]),
            move_speed=0.0,
            projectile=True,
            projectile_speed=float(row["projectile_speed"]),
            splash_radius=0.0,
            attack_type=str(row["attack_type"]),
            armor_class=str(row["armor_class"]),
            preferred_target="",
            kite_radius=0.0,
            bounty=float(row["cost"]) * 0.4,
            slot=slot,
        )
        self.next_uid += 1
        self.entities.append(entity)
        return True

    def _free_turret_slot(self, side: int) -> int:
        taken = {entity.slot for entity in self.entities
                 if entity.kind == "turret" and entity.side == side and entity.alive}
        slots = int(self.data["balance"]["battlefield"]["turret_max_slots"])
        for slot in range(slots):
            if slot not in taken:
                return slot
        return -1

    def _population(self, side: int) -> int:
        return sum(1 for entity in self.entities if entity.side == side and entity.alive
                   and entity.kind in ("unit", "turret"))

    def _turret_count(self, side: int) -> int:
        return sum(1 for entity in self.entities
                   if entity.side == side and entity.alive and entity.kind == "turret")

    def _unit(self, unit_id: str) -> dict[str, Any]:
        return next((row for row in self.data["units"]["units"] if row["id"] == unit_id), {})

    def _roster(self, era_index: int) -> list[str]:
        return sorted(
            (row["id"] for row in self.data["units"]["units"]
             if int(row["era_index"]) == era_index),
            key=lambda unit_id: float(self._unit(unit_id)["cost"]),
            reverse=True,
        )

    def _difficulty_tier(self) -> dict[str, Any]:
        tier_id = self.data["balance"]["difficulty"]["default"]
        return next(row for row in self.data["balance"]["difficulty"]["tiers"]
                    if row["id"] == tier_id)

    def _attack_multiplier(self, attack_type: str, armor_class: str) -> float:
        combat = self.data["balance"]["combat"]
        attack = attack_type or combat["default_attack_type"]
        armor = armor_class or combat["default_armor_class"]
        return float(combat["multipliers"].get(attack, {}).get(armor, 1.0))

    def snapshot(self) -> dict[str, Any]:
        sides = {}
        for side, name in enumerate(("player", "enemy")):
            state = self.sides[side]
            base = self.bases[side]
            sides[name] = {
                "era": state.era_index,
                "era_id": self.data["ages"]["eras"][state.era_index]["id"],
                "base_health": round(base.health, 3),
                "base_max_health": round(base.max_health, 3),
                "supplies": round(state.supplies, 3),
                "experience": round(state.experience, 3),
                "trained": state.units_trained,
                "lost": state.units_lost,
                "kills": state.kills,
                "specials": state.specials_fired,
                "turrets_bought": state.turrets_bought,
                "damage_dealt": round(state.damage_dealt, 3),
                "damage_taken": round(state.damage_taken, 3),
                "trained_by_unit": dict(state.trained_by_unit),
                "lost_by_unit": dict(state.lost_by_unit),
                "kills_by_unit": dict(state.kills_by_unit),
                "damage_by_unit": {key: round(value, 3)
                                   for key, value in state.damage_by_unit.items()},
            }
        return {
            "seed": self.seed,
            "seconds": round(self.time, 2),
            "result": self.result,
            "end_reason": self.end_reason,
            "player_era_one_seconds": round(self.era_one_at[0], 2),
            "enemy_era_one_seconds": round(self.era_one_at[1], 2),
            "player_era_two_seconds": round(self.era_two_at[0], 2),
            "enemy_era_two_seconds": round(self.era_two_at[1], 2),
            "sides": sides,
        }


def run_turret_counterplay(data: dict[str, Any], era_index: int, turret_count: int,
                           *, turret_id: str = "", seconds: float = 90.0,
                           full_army: bool = False,
                           base_retaliation: bool = True) -> dict[str, Any]:
    """Measure a capped, mixed army spending the same gold on attacking turrets."""
    era = data["ages"]["eras"][era_index]
    if turret_id:
        turret = next(row for row in data["structures"]["structures"] if row["id"] == turret_id)
    else:
        turret = next(row for row in data["structures"]["structures"]
                      if row["id"] == era["turret"])
    if int(turret["era_index"]) != era_index:
        raise ValueError("turret and army must belong to the same era")
    match = BalanceSimulation(data, 247, starting_era=era_index,
                              player_ai=False, enemy_ai=False)
    match.sides[1].supplies = float(turret["cost"]) * turret_count
    if not base_retaliation:
        match.bases[1].damage = 0.0
    for _ in range(turret_count):
        if not match._buy_turret(1, turret["id"]):
            raise ValueError("could not mount requested turrets")
    budget = float(turret["cost"]) * turret_count
    roster = {row["id"]: row for row in data["units"]["units"]}
    era_units = [roster[unit_id] for unit_id in era["units"]]
    roles = tuple(dict.fromkeys(row["role"] for row in era_units))
    by_role = {role: [row for row in era_units if row["role"] == role]
               for role in roles}
    army: list[dict[str, Any]] = []
    spent = 0.0
    cap = int(data["balance"]["match"]["population_cap"])
    while len(army) < cap and (full_army or spent < budget):
        choices = []
        for role in roles:
            counts = sum(row["role"] == role for row in army)
            if counts >= cap // len(roles):
                continue
            affordable = [row for row in by_role[role]
                          if full_army or spent + float(row["cost"]) <= budget]
            if affordable:
                choices.append((counts, float(affordable[0]["cost"]), role, affordable[0]))
        if not choices:
            break
        _, _, _, row = min(choices, key=lambda choice: (choice[0], -choice[1], choice[2]))
        army.append(row)
        spent += float(row["cost"])
    start_x = float(data["balance"]["battlefield"]["width"]) * 0.3
    for row in army:
        unit = match.spawn_unit_at(0, row["id"], start_x)
        unit.x += len([entity for entity in match.entities
                       if entity.kind == "unit" and entity.side == 0]) % 4 * 80.0
    base = match.bases[1]
    initial_health = base.max_health
    while match.time < seconds and any(entity.kind == "unit" and entity.side == 0
                                       and entity.alive for entity in match.entities):
        match.step(DT)
    survivors = [entity for entity in match.entities
                 if entity.kind == "unit" and entity.side == 0 and entity.alive]
    return {
        "era_id": era["id"],
        "turret_id": turret["id"],
        "turret_count": turret_count,
        "army_cost": spent,
        "turret_cost": float(turret["cost"]) * turret_count,
        "full_army": full_army,
        "base_retaliation": base_retaliation,
        "army_size": len(army),
        "army_composition": dict(Counter(row["role"] for row in army)),
        "seconds": round(match.time, 2),
        "base_damage": round(initial_health - base.health, 3),
        "army_survivors": len(survivors),
        "army_health_fraction": round(sum(unit.health for unit in survivors)
                                      / sum(unit.max_health for unit in survivors), 4)
        if survivors else 0.0,
        "turrets_alive": match._turret_count(1),
    }


def load_data() -> dict[str, Any]:
    names = ("balance", "units", "ages", "structures", "specials")
    return {name: json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))
            for name in names}


def input_hashes() -> dict[str, str]:
    return {
        f"game/data/{name}.json": hashlib.sha256(
            (DATA / f"{name}.json").read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
        for name in ("balance", "units", "ages", "structures", "specials")
    }


def percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = math.ceil(fraction * (len(ordered) - 1))
    return ordered[index]


def _timing_summary(values: list[float]) -> dict[str, Any]:
    return {
        "matches": len(values),
        "min": round(min(values), 2) if values else None,
        "median": round(statistics.median(values), 2) if values else None,
        "max": round(max(values), 2) if values else None,
    }


def summarize_matches(rows: list[dict[str, Any]]) -> dict[str, Any]:
    durations = [float(row["seconds"]) for row in rows]
    wins = Counter(row["result"] for row in rows)
    target_count = sum(TARGET_SECONDS[0] <= value <= TARGET_SECONDS[1] for value in durations)
    era_timings = {}
    for side in ("player", "enemy"):
        era_one = []
        era_two = []
        era_one_dwell = []
        for row in rows:
            one_at = float(row.get(f"{side}_era_one_seconds", -1.0))
            two_at = float(row.get(f"{side}_era_two_seconds", -1.0))
            if one_at >= 0.0:
                era_one.append(one_at)
                dwell_end = two_at if two_at >= 0.0 else float(row["seconds"])
                era_one_dwell.append(dwell_end - one_at)
            if two_at >= 0.0:
                era_two.append(two_at)
        era_timings[f"{side}_era_1_arrival_seconds"] = _timing_summary(era_one)
        era_timings[f"{side}_era_1_dwell_seconds"] = _timing_summary(era_one_dwell)
        era_timings[f"{side}_era_2_arrival_seconds"] = _timing_summary(era_two)
    return {
        "matches": len(rows),
        "player_wins": wins["victory"],
        "enemy_wins": wins["defeat"],
        "draws": wins["draw"],
        "player_win_rate": round(wins["victory"] / len(rows), 4) if rows else 0.0,
        "seconds_min": round(min(durations), 2) if durations else 0.0,
        "seconds_p25": round(percentile(durations, 0.25), 2),
        "seconds_median": round(statistics.median(durations), 2) if durations else 0.0,
        "seconds_p75": round(percentile(durations, 0.75), 2),
        "seconds_max": round(max(durations), 2) if durations else 0.0,
        "seconds_mean": round(statistics.mean(durations), 2) if durations else 0.0,
        "in_600_900_seconds": target_count,
        "in_600_900_rate": round(target_count / len(rows), 4) if rows else 0.0,
        "base_destroyed": sum(row["end_reason"] == "base_destroyed" for row in rows),
        "attrition_decided": sum(row["end_reason"] == "attrition" for row in rows),
        "time_limit_decided": sum(row["end_reason"] == "time_limit" for row in rows),
        "player_era_1_reached": sum(row["sides"]["player"]["era"] >= 1 for row in rows),
        "player_era_2_reached": sum(row["sides"]["player"]["era"] >= 2 for row in rows),
        "enemy_era_1_reached": sum(row["sides"]["enemy"]["era"] >= 1 for row in rows),
        "enemy_era_2_reached": sum(row["sides"]["enemy"]["era"] >= 2 for row in rows),
        "total_player_losses": sum(row["sides"]["player"]["lost"] for row in rows),
        "total_enemy_losses": sum(row["sides"]["enemy"]["lost"] for row in rows),
        **era_timings,
    }


def _match_task(task: tuple[dict[str, Any], int, dict[str, Any]]) -> dict[str, Any]:
    data, seed, options = task
    simulation = BalanceSimulation(data, seed, **options)
    simulation.run()
    return simulation.snapshot()


def run_match_scenario(
    data: dict[str, Any],
    name: str,
    seeds: tuple[int, ...],
    *,
    jobs: int = 1,
    **options: Any,
) -> dict[str, Any]:
    tasks = [(data, seed, options) for seed in seeds]
    if jobs > 1 and len(tasks) > 1:
        with ProcessPoolExecutor(max_workers=min(jobs, len(tasks))) as executor:
            rows = list(executor.map(_match_task, tasks))
    else:
        rows = [_match_task(task) for task in tasks]
    return {
        "name": name,
        "options": {
            key: value for key, value in options.items()
            if key not in ("overrides",)
        },
        "overrides": options.get("overrides", {}),
        "summary": summarize_matches(rows),
        "rows": rows,
    }


def run_duels(data: dict[str, Any]) -> dict[str, Any]:
    units = data["units"]["units"]
    ids = [row["id"] for row in units]
    rows = []
    for a_id in ids:
        for b_id in ids:
            runs = []
            for seed in DUEL_SEEDS:
                simulation = BalanceSimulation(data, seed, player_ai=False, enemy_ai=False)
                mid = float(data["balance"]["battlefield"]["width"]) * 0.5
                mine = simulation.spawn_unit_at(0, a_id, mid - 100.0)
                theirs = simulation.spawn_unit_at(1, b_id, mid + 100.0)
                steps = int(DUEL_SECONDS / DT)
                for _ in range(steps):
                    simulation.step(DT)
                    if not mine.alive or not theirs.alive or simulation.ended:
                        break
                if not mine.alive and not theirs.alive:
                    outcome = "draw"
                elif not mine.alive:
                    outcome = "b"
                elif not theirs.alive:
                    outcome = "a"
                else:
                    outcome = "timeout"
                runs.append({
                    "seed": seed,
                    "outcome": outcome,
                    "seconds": round(simulation.time, 2),
                    "a_health": round(max(mine.health, 0.0), 3),
                    "b_health": round(max(theirs.health, 0.0), 3),
                })
            outcomes = [run["outcome"] for run in runs]
            stable = len(set(outcomes)) == 1
            rows.append({
                "a": a_id,
                "b": b_id,
                "outcome": outcomes[0] if stable else "unstable",
                "stable": stable,
                "runs": runs,
            })
    scoreboard = {}
    for unit_id in ids:
        wins = losses = draws = timeouts = 0
        for row in rows:
            if row["a"] != unit_id or row["b"] == unit_id or not row["stable"]:
                continue
            if row["outcome"] == "a":
                wins += 1
            elif row["outcome"] == "b":
                losses += 1
            elif row["outcome"] == "draw":
                draws += 1
            else:
                timeouts += 1
        decided = wins + losses + draws
        scoreboard[unit_id] = {
            "wins": wins,
            "losses": losses,
            "draws": draws,
            "timeouts": timeouts,
            "win_rate": round(wins / decided, 4) if decided else 0.0,
        }
    contradictions = []
    lookup = {(row["a"], row["b"]): row["outcome"] for row in rows}
    for index, a_id in enumerate(ids):
        for b_id in ids[index + 1:]:
            forward = lookup[(a_id, b_id)]
            backward = lookup[(b_id, a_id)]
            forward_winner = a_id if forward == "a" else b_id if forward == "b" else ""
            backward_winner = b_id if backward == "a" else a_id if backward == "b" else ""
            if forward_winner and backward_winner and forward_winner != backward_winner:
                contradictions.append({"a": a_id, "b": b_id,
                                       "forward": forward, "backward": backward})
    return {
        "rules": {
            "step_seconds": DT,
            "duel_seconds": DUEL_SECONDS,
            "seeds": list(DUEL_SEEDS),
            "approach_offset_pixels": 100.0,
            "note": "One unit per side, both AIs off, no turrets, bases out of reach.",
        },
        "pairings": len(rows),
        "runs": len(rows) * len(DUEL_SEEDS),
        "rows": rows,
        "scoreboard": scoreboard,
        "lane_swap_contradictions": contradictions,
        "summary": {
            "resolved": sum(row["outcome"] in ("a", "b", "draw") for row in rows),
            "unresolved": sum(row["outcome"] in ("timeout", "ended") for row in rows),
            "unstable": sum(not row["stable"] for row in rows),
            "mutual_destruction": sum(row["outcome"] == "draw" for row in rows),
            "shortest_seconds": min(run["seconds"] for row in rows for run in row["runs"]),
            "longest_seconds": max(run["seconds"] for row in rows for run in row["runs"]),
        },
    }


def run_variants(data: dict[str, Any], seeds: tuple[int, ...], *, jobs: int = 1) -> dict[str, Any]:
    scenarios = {}
    for name, overrides in VARIANTS.items():
        scenario = run_match_scenario(
            data,
            name,
            seeds,
            jobs=jobs,
            overrides=overrides,
            player_policy="dearest",
            enemy_policy="ai",
            player_ai=False,
            enemy_ai=True,
        )
        scenarios[name] = {
            "overrides": overrides,
            "summary": scenario["summary"],
        }
    return scenarios


def run_unit_variants(data: dict[str, Any], seeds: tuple[int, ...],
                      *, jobs: int = 1) -> dict[str, Any]:
    scenarios = {}
    for unit_id, changes in UNIT_VARIANTS.items():
        unit = next(row for row in data["units"]["units"] if row["id"] == unit_id)
        scenario = run_match_scenario(
            data,
            f"{unit_id}_variant",
            seeds,
            jobs=jobs,
            starting_era=int(unit["era_index"]),
            forced_unit=unit_id,
            player_policy="spam_unit",
            enemy_policy="ai",
            player_ai=False,
            enemy_ai=True,
            overrides={"unit_stats": {unit_id: changes}},
        )
        scenarios[unit_id] = {
            "changes": changes,
            "summary": scenario["summary"],
        }
    return scenarios


def build_report(data: dict[str, Any], *, draft_seeds: int = 6,
                 default_seeds: int = 12, jobs: int = 2) -> dict[str, Any]:
    default = run_match_scenario(
        data, "default_dearest", DEFAULT_SEEDS[:default_seeds], jobs=jobs,
        player_policy="dearest", enemy_policy="ai", player_ai=False, enemy_ai=True,
    )
    mirror = run_match_scenario(
        data, "veteran_ai_mirror", DEFAULT_SEEDS[:default_seeds], jobs=jobs,
        player_policy="ai", enemy_policy="ai", player_ai=True, enemy_ai=True,
    )
    era_mixed = {}
    for era_index, era in enumerate(data["ages"]["eras"]):
        scenario = run_match_scenario(
            data,
            f"era{era_index}_mixed",
            DRAFT_SEEDS[:draft_seeds],
            jobs=jobs,
            starting_era=era_index,
            player_policy="dearest",
            enemy_policy="ai",
            player_ai=False,
            enemy_ai=True,
        )
        era_mixed[era["id"]] = {
            "era_index": era_index,
            "summary": scenario["summary"],
            "rows": scenario["rows"],
        }
    drafts = {}
    for era_index, era in enumerate(data["ages"]["eras"]):
        for unit_id in era["units"]:
            scenario = run_match_scenario(
                data,
                f"era{era_index}_{unit_id}",
                DRAFT_SEEDS[:draft_seeds],
                jobs=jobs,
                starting_era=era_index,
                forced_unit=unit_id,
                player_policy="spam_unit",
                enemy_policy="ai",
                player_ai=False,
                enemy_ai=True,
            )
            drafts[unit_id] = {
                "era_index": era_index,
                "era_id": era["id"],
                "summary": scenario["summary"],
                "rows": scenario["rows"],
            }
    return {
        "metadata": {
            "report_date": "2026-12-13",
            "generated_by": "scripts/balance_sim.py",
            "command": "python3 scripts/balance_sim.py",
            "model": "Deterministic Python port of game/scripts/battle.gd simulation rules",
            "fixed_timestep_seconds": DT,
            "default_seeds": list(DEFAULT_SEEDS[:default_seeds]),
            "draft_seeds": list(DRAFT_SEEDS[:draft_seeds]),
            "variant_seeds": list(DEFAULT_SEEDS[:min(default_seeds, 6)]),
            "duel_seeds": list(DUEL_SEEDS),
            "target_seconds": list(TARGET_SECONDS),
            "era_advance_experience": [
                int(era["advance_experience"]) for era in data["ages"]["eras"]
            ],
            "input_sha256": input_hashes(),
        },
        "default_dearest": default,
        "veteran_ai_mirror": mirror,
        "era_mixed": era_mixed,
        "era_unit_drafts": drafts,
        "duels": run_duels(data),
        "variants": run_variants(data, DEFAULT_SEEDS[:min(default_seeds, 6)], jobs=jobs),
        "unit_variants": run_unit_variants(data, DRAFT_SEEDS[:draft_seeds], jobs=jobs),
    }


def validate_era_ladder(eras: list[dict[str, Any]]) -> list[str]:
    if len(eras) < 2:
        return ["era ladder must contain at least two eras"]
    try:
        thresholds = [float(era["advance_experience"]) for era in eras]
    except (KeyError, TypeError, ValueError):
        return ["era ladder thresholds must be numeric"]
    if not all(math.isfinite(value) for value in thresholds):
        return ["era ladder thresholds must be finite"]
    if not all(later > earlier for earlier, later in zip(thresholds, thresholds[1:])) \
            or thresholds[1] <= 0.0:
        return ["era ladder thresholds must increase strictly after era 0"]
    return []


def validate_era_timings(rows: list[dict[str, Any]], scenario: str) -> list[str]:
    errors = []
    for row in rows:
        for side in ("player", "enemy"):
            one_key = f"{side}_era_one_seconds"
            two_key = f"{side}_era_two_seconds"
            if one_key not in row or two_key not in row:
                errors.append(f"{scenario} seed {row.get('seed')} is missing {side} era timings")
                continue
            one_at = float(row[one_key])
            two_at = float(row[two_key])
            era = int(row["sides"][side]["era"])
            if era >= 1 and one_at < 0.0:
                errors.append(f"{scenario} seed {row.get('seed')} reached {side} era 1 without a time")
            if era < 1 and one_at >= 0.0:
                errors.append(f"{scenario} seed {row.get('seed')} recorded an unreached {side} era 1")
            if era >= 2 and two_at < 0.0:
                errors.append(f"{scenario} seed {row.get('seed')} reached {side} era 2 without a time")
            if era < 2 and two_at >= 0.0:
                errors.append(f"{scenario} seed {row.get('seed')} recorded an unreached {side} era 2")
            if two_at >= 0.0 and (one_at < 0.0 or two_at < one_at or two_at > float(row["seconds"])):
                errors.append(f"{scenario} seed {row.get('seed')} has incoherent {side} era timings")
    return errors


def validate_report(report: dict[str, Any]) -> list[str]:
    errors = []
    thresholds = report["metadata"]["era_advance_experience"]
    errors.extend(f"canonical ladder: {error}" for error in validate_era_ladder(
        [{"advance_experience": value} for value in thresholds]
    ))
    for name, scenario in report["variants"].items():
        variant_thresholds = list(thresholds)
        for era_index, changes in scenario["overrides"].get("era_stats", {}).items():
            if "advance_experience" in changes:
                variant_thresholds[int(era_index)] = changes["advance_experience"]
        errors.extend(f"variant {name}: {error}" for error in validate_era_ladder(
            [{"advance_experience": value} for value in variant_thresholds]
        ))
    for name in ("default_dearest", "veteran_ai_mirror"):
        errors.extend(validate_era_timings(report[name]["rows"], name))
    for name, scenario in report["era_mixed"].items():
        errors.extend(validate_era_timings(scenario["rows"], f"era_mixed {name}"))
    for name, scenario in report["era_unit_drafts"].items():
        errors.extend(validate_era_timings(scenario["rows"], f"unit draft {name}"))
    for group in ("variants", "unit_variants"):
        for name, scenario in report[group].items():
            summary = scenario["summary"]
            for side in ("player", "enemy"):
                arrival = summary[f"{side}_era_2_arrival_seconds"]
                if arrival["matches"] != summary[f"{side}_era_2_reached"]:
                    errors.append(f"{group} {name} did not record every {side} era 2 arrival")
    duels = report["duels"]
    if duels["pairings"] != 81 or duels["runs"] != 243:
        errors.append("duel matrix must contain 81 pairings and 243 runs")
    if duels["lane_swap_contradictions"]:
        errors.append("duel lane-swap contradictions found")
    if duels["summary"]["unresolved"]:
        errors.append("unresolved duels found")
    if duels["summary"]["unstable"]:
        errors.append("unstable duels found")
    for name in ("default_dearest", "veteran_ai_mirror"):
        summary = report[name]["summary"]
        if summary["matches"] == 0:
            errors.append(f"{name} has no matches")
        if summary["base_destroyed"] + summary["attrition_decided"] \
                + summary["time_limit_decided"] != summary["matches"]:
            errors.append(f"{name} has incoherent end reasons")
    if len(report["era_unit_drafts"]) != 9:
        errors.append("era unit drafts must cover nine units")
    if len(report["era_mixed"]) != 3:
        errors.append("mixed-era scenarios must cover three eras")
    if len(report["unit_variants"]) != 3:
        errors.append("unit variants must cover three proposed changes")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--default-seeds", type=int, default=12)
    parser.add_argument("--draft-seeds", type=int, default=6)
    parser.add_argument("--jobs", type=int, default=min(2, os.cpu_count() or 1))
    args = parser.parse_args()
    if args.default_seeds < 1 or args.draft_seeds < 1 or args.jobs < 1:
        parser.error("seed counts and jobs must be positive")
    if args.default_seeds > len(DEFAULT_SEEDS) or args.draft_seeds > len(DRAFT_SEEDS):
        parser.error(f"at most {len(DEFAULT_SEEDS)} default and {len(DRAFT_SEEDS)} draft seeds")
    data = load_data()
    report = build_report(data, default_seeds=args.default_seeds,
                          draft_seeds=args.draft_seeds, jobs=args.jobs)
    errors = validate_report(report)
    report["validation"] = {"status": "FAIL" if errors else "PASS", "errors": errors}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {args.output.relative_to(ROOT) if args.output.is_relative_to(ROOT) else args.output}")
    for name in ("default_dearest", "veteran_ai_mirror"):
        summary = report[name]["summary"]
        print(f"{name}: {summary['player_wins']}/{summary['matches']} player wins, "
              f"median {summary['seconds_median']:.2f}s, "
              f"in target {summary['in_600_900_rate']:.1%}")
    print(f"duels: {report['duels']['runs']} runs, "
          f"{report['duels']['summary']['unresolved']} unresolved, "
          f"{len(report['duels']['lane_swap_contradictions'])} lane contradictions")
    print(f"validation: {report['validation']['status']}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
