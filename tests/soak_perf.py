#!/usr/bin/env python3
"""Headless soak and performance check for 10-15 minute default-tier sessions.

Both auto and godot require Godot and measure headless SceneTree intervals.
Explicit --mode sim runs a separate accelerated Python tick diagnostic.

Manual Windows-only perf step (non-blocking):
  Headless checks measure simulation and scene-tree stability but not windowed GPU
  rendering or desktop compositor overhead. On Windows, optionally sample an
  interactive 10-15 minute session with Task Manager / Resource Monitor (working
  set MB, GPU %, CPU %) or the Godot Profiler.

Usage:
  python3 tests/soak_perf.py [--mode auto|godot|sim] [--duration 900] [--seed 11]
"""

from __future__ import annotations

import argparse
import gc
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import time
import tracemalloc
from dataclasses import dataclass, field
from pathlib import Path

try:
    import resource
except ImportError:
    resource = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "game" / "data"
SCRIPTS_DIR = ROOT / "game" / "scripts"
DEFAULT_REPORT = ROOT / "reports" / "_soak_perf.json"

SIDE_PLAYER = 0
SIDE_ENEMY = 1
SIDES = (SIDE_PLAYER, SIDE_ENEMY)

# Prototype performance & stability thresholds.
AVG_TPS_MIN = 60.0
BATCH_TPS_MIN = 30.0
P95_TICK_MS_MAX = 16.67
DRIFT_RATIO_MAX = 2.5
TRACEMALLOC_GROWTH_KB_MAX = 4096.0
PLAYER_ACTION_INTERVAL = 0.75

GODOT_ERROR_RE = re.compile(
    r"^(ERROR:|SCRIPT ERROR:|USER ERROR:|WARNING: ObjectDB instances leaked|"
    r"WARNING: .*Orphan StringName)"
)
GODOT_WARN_RE = re.compile(r"^WARNING:")

WINDOWS_MANUAL_NOTE = (
    "Manual non-blocking Windows check: run a 10-15 min windowed default match on "
    "Windows and sample working-set memory, CPU %, and GPU % in Task Manager / "
    "Resource Monitor (or Godot Profiler) to confirm windowed rendering stays flat."
)


# --- data loading -----------------------------------------------------------------------


def load_game_data() -> dict:
    """Load canonical JSON tables from game/data without duplicating values."""
    tables: dict[str, dict] = {}
    for name in ("balance", "ages", "units", "structures", "specials"):
        path = DATA_DIR / f"{name}.json"
        if not path.is_file():
            raise FileNotFoundError(f"missing canonical data file: {path}")
        tables[name] = json.loads(path.read_text(encoding="utf-8"))
    return tables


def find_godot(explicit: str | None) -> str | None:
    """Locate a Godot headless binary if installed in this environment."""
    candidates: list[str] = []
    if explicit:
        return shutil.which(explicit)
    env_bin = os.environ.get("GODOT_BIN")
    if env_bin:
        candidates.append(env_bin)
    local_win = ROOT / "tools" / "godot" / "Godot_v4.7.2-stable_win64_console.exe"
    if local_win.is_file():
        candidates.append(str(local_win))
    for name in ("godot4", "godot"):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    for item in candidates:
        if os.path.isfile(item) and os.access(item, os.X_OK):
            return item
    return None


# --- faithful data-driven Python simulation ---------------------------------------------


@dataclass
class Fighter:
    kind: str
    uid: int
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
    bounty: float
    movable: bool
    slot: int = -1
    alive: bool = True
    cooldown: float = 0.0
    hurt_timer: float = 0.0
    death_timer: float = 0.0


@dataclass
class Projectile:
    side: int
    x: float
    speed: float
    damage: float
    splash: float
    attack_type: str
    target: Fighter


@dataclass
class PendingSpecial:
    side: int
    timer: float
    row: dict
    positions: list[float]


@dataclass
class SimBattle:
    """Data-driven Python mirror of Battle.step() for headless soak without Godot."""

    tables: dict
    seed: int
    difficulty_override: str = ""
    player_ai: bool = False
    rng: random.Random = field(init=False)
    fx_rng: random.Random = field(init=False)
    balance: dict = field(init=False)
    bounds: dict = field(init=False)
    eras: list[dict] = field(init=False)
    units_by_id: dict[str, dict] = field(init=False)
    structures_by_id: dict[str, dict] = field(init=False)
    specials_by_id: dict[str, dict] = field(init=False)
    combat_mults: dict[str, dict[str, float]] = field(init=False)
    difficulty_id: str = field(init=False)
    tier: dict = field(init=False)
    ai_cfg: dict = field(init=False)
    entities: list[Fighter] = field(default_factory=list)
    bases: dict[int, Fighter] = field(default_factory=dict)
    economy: dict[int, dict] = field(default_factory=dict)
    projectiles: list[Projectile] = field(default_factory=list)
    pending_specials: list[PendingSpecial] = field(default_factory=list)
    fading_trails: list[dict] = field(default_factory=list)
    effects: list[dict] = field(default_factory=list)
    floating: list[dict] = field(default_factory=list)
    footstep_at: dict[int, float] = field(default_factory=dict)
    smoke_at: dict[str | int, float] = field(default_factory=dict)
    ai_timer: dict[int, float] = field(default_factory=dict)
    ai_controlled: dict[int, bool] = field(default_factory=dict)
    match_time: float = 0.0
    ended: bool = False
    result: str = ""
    next_uid: int = 1
    fx_window_start: float = 0.0
    fx_window_count: int = 0
    fx_spawns: int = 0

    def __post_init__(self) -> None:
        self.balance = self.tables["balance"]
        self.bounds = self.balance.get("battlefield", {})
        self.eras = self.tables["ages"].get("eras", [])
        self.units_by_id = {r["id"]: r for r in self.tables["units"].get("units", [])}
        self.structures_by_id = {
            r["id"]: r for r in self.tables["structures"].get("structures", [])
        }
        self.specials_by_id = {
            r["id"]: r for r in self.tables["specials"].get("specials", [])
        }
        self.combat_mults = self.balance.get("combat", {}).get("multipliers", {})
        self._resolve_difficulty(self.difficulty_override)
        self.ai_cfg = dict(self.balance.get("ai", {}))
        self.ai_cfg.update(self.tier)
        self.reset(self.seed)

    def _resolve_difficulty(self, requested: str) -> None:
        diff_section = self.balance.get("difficulty", {})
        tiers = {t["id"]: t for t in diff_section.get("tiers", [])}
        chosen = requested if requested in tiers else diff_section.get("default", "soldier")
        if chosen not in tiers and tiers:
            chosen = next(iter(tiers))
        self.difficulty_id = chosen
        self.tier = tiers.get(chosen, {})

    def reset(self, seed: int) -> None:
        self.seed = seed
        self.rng = random.Random(seed)
        self.fx_rng = random.Random(seed ^ 0x5EEDF00D)
        self.entities.clear()
        self.bases.clear()
        self.economy.clear()
        self.projectiles.clear()
        self.pending_specials.clear()
        self.fading_trails.clear()
        self.effects.clear()
        self.floating.clear()
        self.footstep_at.clear()
        self.smoke_at.clear()
        self.match_time = 0.0
        self.ended = False
        self.result = ""
        self.next_uid = 1
        self.fx_window_start = 0.0
        self.fx_window_count = 0
        self.fx_spawns = 0
        self.ai_timer = {SIDE_PLAYER: 0.0, SIDE_ENEMY: 0.0}
        self.ai_controlled = {SIDE_PLAYER: self.player_ai, SIDE_ENEMY: True}

        start_era = int(self.balance.get("match", {}).get("starting_era", 0))
        start_supplies = float(self.balance.get("economy", {}).get("starting_supplies", 150))
        match_cfg = self.balance.get("match", {})
        combat_cfg = self.balance.get("combat", {})
        def_atk = str(combat_cfg.get("default_attack_type", "neutral"))
        def_arm = str(combat_cfg.get("default_armor_class", "neutral"))

        for side in SIDES:
            self.economy[side] = {
                "supplies": start_supplies,
                "experience": 0.0,
                # Issue #236 gate: combat-sourced XP tracked separately so the era
                # advance can cap its contribution (see can_advance_era).
                "combat_experience": 0.0,
                "era": start_era,
                "queue": [],
                "kills": 0,
                "units_lost": 0,
                "damage_dealt": 0.0,
                "special_cooldown": 0.0,
                "specials_fired": 0,
            }
            era_row = self.eras[start_era]
            base_hp = float(era_row.get("base_health", 1500))
            base_x = float(
                self.bounds.get(
                    "player_base_x" if side == SIDE_PLAYER else "enemy_base_x",
                    120 if side == SIDE_PLAYER else 2440,
                )
            )
            base = Fighter(
                kind="base",
                uid=self._alloc_uid(),
                unit_id="",
                side=side,
                x=base_x,
                radius=float(self.bounds.get("base_radius", 70)),
                health=base_hp,
                max_health=base_hp,
                damage=float(match_cfg.get("base_retaliation_damage", 14)),
                attack_range=float(match_cfg.get("base_retaliation_range", 100)),
                attack_interval=float(match_cfg.get("base_retaliation_interval", 1.2)),
                move_speed=0.0,
                projectile=False,
                projectile_speed=0.0,
                splash_radius=0.0,
                attack_type=def_atk,
                armor_class=def_arm,
                bounty=0.0,
                movable=False,
            )
            self.bases[side] = base
            self.entities.append(base)

    def _alloc_uid(self) -> int:
        uid = self.next_uid
        self.next_uid += 1
        return uid

    def attack_multiplier(self, attack_type: str, armor_class: str) -> float:
        combat_cfg = self.balance.get("combat", {})
        atk = attack_type or str(combat_cfg.get("default_attack_type", "neutral"))
        arm = armor_class or str(combat_cfg.get("default_armor_class", "neutral"))
        return float(self.combat_mults.get(atk, {}).get(arm, 1.0))

    def population_cap(self) -> int:
        return int(self.balance.get("match", {}).get("population_cap", 12))

    def units_of(self, side: int) -> list[Fighter]:
        return [f for f in self.entities if f.side == side and f.alive and f.kind == "unit"]

    def turrets_of(self, side: int) -> list[Fighter]:
        return [f for f in self.entities if f.side == side and f.alive and f.kind == "turret"]

    def population(self, side: int) -> int:
        return len(self.units_of(side)) + len(self.economy[side]["queue"])

    def era_row(self, side: int) -> dict:
        idx = int(self.economy[side]["era"])
        return self.eras[min(max(idx, 0), len(self.eras) - 1)]

    def roster(self, side: int) -> list[str]:
        return list(self.era_row(side).get("units", []))

    def can_train(self, side: int, unit_id: str) -> bool:
        if self.ended or unit_id not in self.units_by_id:
            return False
        if unit_id not in self.roster(side):
            return False
        row = self.units_by_id[unit_id]
        econ = self.economy[side]
        if len(econ["queue"]) >= int(self.balance.get("economy", {}).get("queue_slots", 5)):
            return False
        if self.population(side) >= self.population_cap():
            return False
        return float(econ["supplies"]) >= float(row.get("cost", 0))

    def train_unit(self, side: int, unit_id: str) -> bool:
        if not self.can_train(side, unit_id):
            return False
        row = self.units_by_id[unit_id]
        cost = float(row.get("cost", 0))
        self.economy[side]["supplies"] -= cost
        build_s = max(
            0.35,
            cost * float(self.balance.get("economy", {}).get("build_seconds_per_cost", 0.09)),
        )
        self.economy[side]["queue"].append(
            {"unit_id": unit_id, "remaining": build_s, "total": build_s, "cost": cost}
        )
        self._spawn_fx("recruit")
        return True

    def _gated_experience(self, side: int, needed: float) -> float:
        # Issue #236 gate (owner fix 2026-12-18): combat XP counts toward the next era
        # advance only up to `economy.combat_experience_cap_fraction` of the threshold;
        # the rest must come from passive XP, so the first era cannot be rushed by combat.
        econ = self.economy[side]
        cap_fraction = float(self.balance.get("economy", {}).get(
            "combat_experience_cap_fraction", 1.0))
        xp = float(econ["experience"])
        if cap_fraction < 1.0:
            xp -= max(0.0, float(econ.get("combat_experience", 0.0)) - cap_fraction * needed)
        return xp

    def can_advance_era(self, side: int) -> bool:
        if self.ended:
            return False
        nxt = int(self.economy[side]["era"]) + 1
        if nxt >= len(self.eras):
            return False
        needed = float(self.eras[nxt].get("advance_experience", 0))
        return self._gated_experience(side, needed) >= needed

    def advance_era(self, side: int) -> bool:
        if not self.can_advance_era(side):
            return False
        nxt = int(self.economy[side]["era"]) + 1
        self.economy[side]["era"] = nxt
        # Issue #170 mirror: advancing clears earlier-era units on both sides and
        # refunds/drops their queued orders; built turrets stay standing.
        for entity in list(self.entities):
            if entity.kind != "unit" or not entity.alive:
                continue
            row = self.units_by_id.get(entity.unit_id, {})
            if int(row.get("era_index", nxt)) < nxt:
                entity.alive = False
                entity.health = 0.0
                self.economy[entity.side]["units_lost"] = int(self.economy[entity.side].get("units_lost", 0)) + 1
                self.entities.remove(entity)
        for other in (0, 1):
            kept = []
            for order in self.economy[other]["queue"]:
                orow = self.units_by_id.get(str(order["unit_id"]), {})
                if int(orow.get("era_index", -1)) < nxt:
                    self.economy[other]["supplies"] = float(self.economy[other]["supplies"]) + float(order.get("cost", 0))
                else:
                    kept.append(order)
            self.economy[other]["queue"] = kept
        era = self.eras[nxt]
        base = self.bases[side]
        new_max = float(era.get("base_health", base.max_health))
        heal_frac = float(self.balance.get("base", {}).get("era_advance_heal_fraction", 0.0))
        delta_max = max(0.0, new_max - base.max_health)
        base.max_health = new_max
        base.health = min(new_max, base.health + delta_max + (new_max - base.health) * heal_frac)
        self._spawn_fx("recruit")
        return True

    def special_of(self, side: int) -> dict:
        sid = str(self.era_row(side).get("special", ""))
        return self.specials_by_id.get(sid, {})

    def can_use_special(self, side: int) -> bool:
        if self.ended:
            return False
        row = self.special_of(side)
        if not row:
            return False
        econ = self.economy[side]
        if float(econ["special_cooldown"]) > 0.0:
            return False
        return float(econ["supplies"]) >= float(row.get("cost", 0))

    def use_special(self, side: int) -> bool:
        if not self.can_use_special(side):
            return False
        row = self.special_of(side)
        self.economy[side]["supplies"] -= float(row.get("cost", 0))
        self.economy[side]["special_cooldown"] = float(row.get("cooldown", 30.0))
        self.economy[side]["specials_fired"] += 1
        strikes = max(1, int(row.get("strikes", 2)))
        width = float(self.bounds.get("width", 2560))
        low, high = (width * 0.45, width * 0.92) if side == SIDE_PLAYER else (
            width * 0.08,
            width * 0.55,
        )
        positions = [self.rng.uniform(low, high) for _ in range(strikes)]
        # Issue #237 mirror: both sides queue the cinematic; damage lands at the impact
        # moment (build-up + descent from balance.json), at these locked positions.
        special_fx = self.balance.get("fx", {}).get("era_special", {})
        impact_at = float(special_fx.get("buildup_seconds", 1.5)) \
            + float(special_fx.get("descent_seconds", 2.5))
        self.pending_specials.append(
            PendingSpecial(side=side, timer=impact_at, row=row, positions=positions)
        )
        return True

    def _resolve_special_strikes(self, side: int, row: dict, positions: list[float]) -> None:
        radius = float(row.get("radius", 170.0))
        dmg = float(row.get("damage", 95.0))
        for pos in positions:
            for _ in range(3):
                self._spawn_fx("era_special", guaranteed=True)
            for target in list(self.entities):
                if target.side == side or not target.alive or target.kind == "base":
                    continue
                if abs(target.x - pos) <= radius + target.radius:
                    self._apply_damage(side, target, dmg, 0.0, "neutral")

    def turret_row(self, side: int) -> dict:
        tid = str(self.era_row(side).get("turret", ""))
        return self.structures_by_id.get(tid, {})

    def _free_turret_slot(self, side: int) -> int:
        max_slots = int(self.bounds.get("turret_max_slots", 3))
        used = {f.slot for f in self.turrets_of(side)}
        for slot in range(max_slots):
            if slot not in used:
                return slot
        return -1

    def can_buy_turret(self, side: int) -> bool:
        if self.ended:
            return False
        row = self.turret_row(side)
        if not row or self._free_turret_slot(side) < 0:
            return False
        return float(self.economy[side]["supplies"]) >= float(row.get("cost", 0))

    def buy_turret(self, side: int) -> bool:
        if not self.can_buy_turret(side):
            return False
        row = self.turret_row(side)
        self.economy[side]["supplies"] -= float(row.get("cost", 0))
        slot = self._free_turret_slot(side)
        base_x = self.bases[side].x
        offset = float(self.bounds.get("turret_combat_offsets", [44, 16, -12])[slot])
        x = base_x + (offset if side == SIDE_PLAYER else -offset)
        turret = Fighter(
            kind="turret",
            uid=self._alloc_uid(),
            unit_id=str(row.get("id", "")),
            side=side,
            x=x,
            radius=float(self.bounds.get("turret_radius", 30)),
            health=float(row.get("health", 200)),
            max_health=float(row.get("health", 200)),
            damage=float(row.get("damage", 10)),
            attack_range=float(row.get("attack_range", 160)),
            attack_interval=float(row.get("attack_interval", 1.5)),
            move_speed=0.0,
            projectile=True,
            projectile_speed=float(row.get("projectile_speed", 420)),
            splash_radius=0.0,
            attack_type=str(row.get("attack_type", "")),
            armor_class=str(row.get("armor_class", "")),
            bounty=float(row.get("cost", 70)) * 0.4,
            movable=False,
            slot=slot,
        )
        self.entities.append(turret)
        return True

    def _spawn_fx(self, kind: str, guaranteed: bool = False) -> None:
        fx_cfg = self.balance.get("fx", {})
        max_live = max(1, int(fx_cfg.get("max_live", 24)))
        if len(self.effects) >= max_live:
            return
        if not guaranteed:
            if self.match_time - self.fx_window_start >= 1.0:
                self.fx_window_start = self.match_time
                self.fx_window_count = 0
            budget = max(1, int(fx_cfg.get("max_spawns_per_second", 18)))
            if self.fx_window_count >= budget:
                return
            self.fx_window_count += 1
        life = max(0.01, float(fx_cfg.get(kind, {}).get("lifetime_seconds", 0.4)))
        self.effects.append({"kind": kind, "t": 0.0, "life": life})
        self.fx_spawns += 1

    def step(self, delta: float) -> None:
        if self.ended:
            return
        self.match_time += delta
        self._tick_economy(delta)
        self._tick_queue(delta)
        self._tick_ai(delta)
        self._tick_fighters(delta)
        self._tick_projectiles(delta)
        self._tick_pending_specials(delta)
        self._tick_fading_trails(delta)
        self._tick_floating(delta)
        self._tick_effects(delta)
        self._tick_smoke()
        self._tick_attrition(delta)
        self._separate()
        self._check_end()

    def _gold_multiplier(self) -> float:
        cfg = self.balance.get("match", {}).get("double_gold", {})
        mult = float(cfg.get("multiplier", 1.0))
        if mult <= 1.0 or self.match_time < float(cfg.get("starts_after_seconds", 0.0)):
            return 1.0
        return mult

    def _income_multiplier(self, side: int) -> float:
        if not self.ai_controlled.get(side, False):
            return 1.0
        return float(self.tier.get("income_scale", 1.0))

    def _experience_multiplier(self, side: int) -> float:
        if not self.ai_controlled.get(side, False):
            return 1.0
        return float(self.tier.get(
            "experience_scale", self.tier.get("income_scale", 1.0)))

    def _tick_economy(self, delta: float) -> None:
        cap = float(self.balance.get("economy", {}).get("supply_cap", 900))
        g_mult = self._gold_multiplier()
        passive_xp = float(self.balance.get("economy", {}).get(
            "passive_experience_per_second", 0.0))
        for side in SIDES:
            rate = float(self.era_row(side).get("supply_per_second", 5.0))
            rate *= self._income_multiplier(side) * g_mult
            econ = self.economy[side]
            econ["supplies"] = min(cap, float(econ["supplies"]) + rate * delta)
            if passive_xp > 0.0:
                econ["experience"] = float(econ["experience"]) \
                    + passive_xp * self._experience_multiplier(side) * delta
            econ["special_cooldown"] = max(0.0, float(econ["special_cooldown"]) - delta)

    def _tick_queue(self, delta: float) -> None:
        for side in SIDES:
            queue = self.economy[side]["queue"]
            if not queue:
                continue
            queue[0]["remaining"] -= delta
            if queue[0]["remaining"] <= 0.0:
                order = queue.pop(0)
                self._spawn_unit(side, str(order["unit_id"]))

    def _spawn_unit(self, side: int, unit_id: str) -> None:
        row = self.units_by_id[unit_id]
        spawn_x = float(
            self.bounds.get(
                "player_spawn_x" if side == SIDE_PLAYER else "enemy_spawn_x",
                200 if side == SIDE_PLAYER else 2360,
            )
        )
        fighter = Fighter(
            kind="unit",
            uid=self._alloc_uid(),
            unit_id=unit_id,
            side=side,
            x=spawn_x,
            radius=float(self.bounds.get("unit_radius", 40)),
            health=float(row.get("health", 100)),
            max_health=float(row.get("health", 100)),
            damage=float(row.get("damage", 10)),
            attack_range=float(row.get("attack_range", 10)),
            attack_interval=float(row.get("attack_interval", 1.2)),
            move_speed=float(row.get("move_speed", 50)),
            projectile=bool(row.get("projectile", False)),
            projectile_speed=float(row.get("projectile_speed", 0)),
            splash_radius=float(row.get("splash_radius", 0)),
            attack_type=str(row.get("attack_type", "")),
            armor_class=str(row.get("armor_class", "")),
            bounty=float(row.get("bounty", 10)),
            movable=True,
        )
        self.entities.append(fighter)

    def _tick_fighters(self, delta: float) -> None:
        finished: list[Fighter] = []
        for f in list(self.entities):
            if f.kind == "base":
                f.cooldown = max(0.0, f.cooldown - delta)
                f.hurt_timer = max(0.0, f.hurt_timer - delta)
                self._base_retaliate(f)
                continue
            if not f.alive:
                if f.kind == "unit":
                    f.death_timer += delta
                    if f.death_timer > 1.4:
                        finished.append(f)
                continue
            f.cooldown = max(0.0, f.cooldown - delta)
            f.hurt_timer = max(0.0, f.hurt_timer - delta)
            if f.movable:
                target = self._acquire_target(f)
                if target is None:
                    direction = 1.0 if f.side == SIDE_PLAYER else -1.0
                    f.x += direction * f.move_speed * delta
                    last_step = self.footstep_at.get(f.uid, -10.0)
                    if self.match_time - last_step >= 0.75:
                        self.footstep_at[f.uid] = self.match_time
                        self._spawn_fx("footfall")
                elif f.cooldown <= 0.0:
                    self._fire(f, target)
            else:
                target = self._acquire_target(f)
                if target is not None and f.cooldown <= 0.0:
                    self._fire(f, target)
        for f in finished:
            self._remove(f)

    def _base_retaliate(self, base: Fighter) -> None:
        if base.cooldown > 0.0:
            return
        best: Fighter | None = None
        best_gap = math.inf
        for e in list(self.entities):
            if e.kind == "base" or not e.alive or e.side == base.side:
                continue
            gap = abs(e.x - base.x) - (e.radius + base.radius)
            if gap <= base.attack_range and gap < best_gap:
                best_gap = gap
                best = e
        if best is not None:
            base.cooldown = base.attack_interval
            self._apply_damage(base.side, best, base.damage, 0.0, base.attack_type)

    def _acquire_target(self, f: Fighter) -> Fighter | None:
        best: Fighter | None = None
        best_gap = math.inf
        for e in self.entities:
            if e.side == f.side or not e.alive:
                continue
            gap = abs(e.x - f.x) - (e.radius + f.radius)
            if gap <= f.attack_range and gap < best_gap:
                best_gap = gap
                best = e
        return best

    def _fire(self, attacker: Fighter, target: Fighter) -> None:
        attacker.cooldown = attacker.attack_interval
        if attacker.projectile:
            self._spawn_fx("muzzle")
            self.projectiles.append(
                Projectile(
                    side=attacker.side,
                    x=attacker.x,
                    speed=max(attacker.projectile_speed, 200.0),
                    damage=attacker.damage,
                    splash=attacker.splash_radius,
                    attack_type=attacker.attack_type,
                    target=target,
                )
            )
        else:
            self._spawn_fx("dust")
            self._apply_damage(
                attacker.side, target, attacker.damage, attacker.splash_radius, attacker.attack_type
            )

    def _tick_projectiles(self, delta: float) -> None:
        done: list[Projectile] = []
        for p in self.projectiles:
            if not p.target.alive:
                done.append(p)
                continue
            direction = 1.0 if p.x < p.target.x else -1.0
            p.x += direction * p.speed * delta
            if abs(p.target.x - p.x) <= 10.0 or direction * (p.x - p.target.x) > 0.0:
                self._apply_damage(p.side, p.target, p.damage, p.splash, p.attack_type)
                done.append(p)
        for p in done:
            self.fading_trails.append({"t": 0.0, "life": 0.12})
            self.projectiles.remove(p)

    def _tick_pending_specials(self, delta: float) -> None:
        for entry in list(self.pending_specials):
            entry.timer -= delta
            if entry.timer <= 0.0:
                self._resolve_special_strikes(entry.side, entry.row, entry.positions)
                self.pending_specials.remove(entry)

    def _tick_fading_trails(self, delta: float) -> None:
        kept = []
        for entry in self.fading_trails:
            entry["t"] += delta
            if entry["t"] < entry["life"]:
                kept.append(entry)
        self.fading_trails = kept

    def _tick_floating(self, delta: float) -> None:
        kept = []
        for entry in self.floating:
            entry["t"] += delta
            if entry["t"] <= 0.9:
                kept.append(entry)
        self.floating = kept

    def _tick_effects(self, delta: float) -> None:
        kept = []
        for entry in self.effects:
            entry["t"] += delta
            if entry["t"] < entry["life"]:
                kept.append(entry)
        self.effects = kept

    def _tick_smoke(self) -> None:
        if self.ended:
            return
        for side in SIDES:
            base = self.bases[side]
            if base.health / max(1.0, base.max_health) < 0.75:
                if self.match_time - self.smoke_at.get(side, -10.0) > 0.85:
                    self.smoke_at[side] = self.match_time
                    self._spawn_fx("smoke")
            for turret in self.turrets_of(side):
                if turret.health / max(1.0, turret.max_health) < 0.75:
                    key = f"turret{turret.uid}"
                    if self.match_time - self.smoke_at.get(key, -10.0) > 0.85:
                        self.smoke_at[key] = self.match_time
                        self._spawn_fx("smoke")

    def _apply_damage(
        self, attacker_side: int, target: Fighter, amount: float, splash: float, attack_type: str
    ) -> None:
        if not target.alive:
            return
        scaled = amount * self.attack_multiplier(attack_type, target.armor_class)
        dealt = min(scaled, target.health)
        target.health -= scaled
        xp_per_pt = float(
            self.balance.get("economy", {}).get("damage_experience_per_point", 0.5)
        )
        econ = self.economy[attacker_side]
        dealt_xp = dealt * xp_per_pt
        econ["experience"] += dealt_xp
        econ["combat_experience"] = float(econ.get("combat_experience", 0.0)) + dealt_xp
        econ["damage_dealt"] += dealt
        if target.kind == "unit":
            target.hurt_timer = 0.28
            self.floating.append({"t": 0.0, "kind": "dmg"})
        else:
            target.hurt_timer = 0.12
            self._spawn_fx("structure")
        if splash > 0.0:
            for e in list(self.entities):
                if e is target or not e.alive or e.side == attacker_side:
                    continue
                if abs(e.x - target.x) <= splash + e.radius:
                    sec = scaled * 0.6
                    sec_dealt = min(sec, e.health)
                    e.health -= sec
                    sec_xp = sec_dealt * xp_per_pt
                    econ["experience"] += sec_xp
                    econ["combat_experience"] = float(econ.get("combat_experience", 0.0)) + sec_xp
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
            self._end_match(killer_side)
            return
        econ_cfg = self.balance.get("economy", {})
        bounty = target.bounty * float(econ_cfg.get("kill_bounty_multiplier", 1.0))
        cap = float(econ_cfg.get("supply_cap", 900))
        killer_econ = self.economy[killer_side]
        killer_econ["supplies"] = min(cap, float(killer_econ["supplies"]) + bounty)
        kill_xp = target.bounty * float(econ_cfg.get("kill_experience_fraction", 0.6))
        killer_econ["experience"] += kill_xp
        killer_econ["combat_experience"] = float(
            killer_econ.get("combat_experience", 0.0)) + kill_xp
        killer_econ["kills"] += 1
        if killer_side == SIDE_PLAYER and (bounty > 0 or kill_xp > 0):
            self.floating.append({"t": 0.0, "kind": "reward"})
        self.economy[target.side]["units_lost"] += 1
        if target.kind == "unit":
            self._spawn_fx("debris")
            target.death_timer = 0.0
        else:
            self._remove(target)

    def _remove(self, f: Fighter) -> None:
        self.footstep_at.pop(f.uid, None)
        self.smoke_at.pop(f"turret{f.uid}", None)
        if f in self.entities:
            self.entities.remove(f)

    def _tick_attrition(self, delta: float) -> None:
        cfg = self.balance.get("match", {}).get("attrition", {})
        rate = float(cfg.get("base_decay_fraction_per_second", 0.0))
        if rate <= 0.0 or self.match_time < float(cfg.get("starts_after_seconds", 0.0)):
            return
        p_base = self.bases[SIDE_PLAYER]
        e_base = self.bases[SIDE_ENEMY]
        p_after = p_base.health - p_base.max_health * rate * delta
        e_after = e_base.health - e_base.max_health * rate * delta
        if p_after <= 0.0 or e_after <= 0.0:
            if p_base.health / p_base.max_health <= e_base.health / e_base.max_health:
                p_base.health = 0.0
            else:
                e_base.health = 0.0
            return
        p_base.health = p_after
        e_base.health = e_after

    def _separate(self) -> None:
        for side in SIDES:
            units = self.units_of(side)
            n = len(units)
            for i in range(n):
                a = units[i]
                for j in range(i + 1, n):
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

    def _end_match(self, winner_side: int) -> None:
        if self.ended:
            return
        self.ended = True
        self.result = "victory" if winner_side == SIDE_PLAYER else "defeat"
        self.effects.clear()
        self.floating.clear()
        self.pending_specials.clear()
        self.fading_trails.clear()

    def _check_end(self) -> None:
        if self.ended:
            return
        for side in SIDES:
            if self.bases[side].health <= 0.0:
                self._end_match(SIDE_ENEMY if side == SIDE_PLAYER else SIDE_PLAYER)
                return
        limit = float(self.balance.get("match", {}).get("time_limit_seconds", 1200))
        if self.match_time >= limit:
            self.ended = True
            p_frac = self.bases[SIDE_PLAYER].health / self.bases[SIDE_PLAYER].max_health
            e_frac = self.bases[SIDE_ENEMY].health / self.bases[SIDE_ENEMY].max_health
            if abs(p_frac - e_frac) < 0.02:
                self.result = "draw"
            else:
                self.result = "victory" if p_frac > e_frac else "defeat"
            self.effects.clear()
            self.floating.clear()
            self.pending_specials.clear()
            self.fading_trails.clear()

    def _tick_ai(self, delta: float) -> None:
        interval = float(self.ai_cfg.get("think_interval_seconds", 0.75))
        for side in SIDES:
            if not self.ai_controlled.get(side, False):
                continue
            self.ai_timer[side] -= delta
            if self.ai_timer[side] > 0.0:
                continue
            self.ai_timer[side] = interval
            self._ai_decide(side)

    def _ai_pressure(self, side: int) -> int:
        foe = SIDE_ENEMY if side == SIDE_PLAYER else SIDE_PLAYER
        own_x = self.bases[side].x
        width = float(self.bounds.get("width", 2560))
        return sum(
            1
            for f in self.entities
            if f.side == foe and f.alive and f.kind != "base" and abs(f.x - own_x) < width * 0.35
        )

    def _ai_cluster(self, side: int, radius: float) -> int:
        foe = SIDE_ENEMY if side == SIDE_PLAYER else SIDE_PLAYER
        xs = [f.x for f in self.entities if f.side == foe and f.alive and f.kind != "base"]
        best = 0
        for a in xs:
            best = max(best, sum(1 for b in xs if abs(a - b) <= radius))
        return best

    def _ai_unit_score(self, side: int, unit_id: str) -> float:
        foe = SIDE_ENEMY if side == SIDE_PLAYER else SIDE_PLAYER
        row = self.units_by_id[unit_id]
        atk = str(row.get("attack_type", ""))
        arm = str(row.get("armor_class", ""))
        foe_units = self.units_of(foe)
        if not foe_units:
            return 1.0
        offence = 0.0
        defence = 0.0
        for f in foe_units:
            f_row = self.units_by_id[f.unit_id]
            offence += self.attack_multiplier(atk, str(f_row.get("armor_class", "")))
            incoming = self.attack_multiplier(str(f_row.get("attack_type", "")), arm)
            defence += 1.0 / max(incoming, 0.01)
        n = float(len(foe_units))
        score = (offence / n) * 0.55 + (defence / n) * 0.25
        role = str(row.get("role", ""))
        own_units = self.units_of(side)
        ranged_own = sum(
            1 for f in own_units if self.units_by_id[f.unit_id].get("role") in ("ranged", "siege")
        )
        front_own = sum(
            1 for f in own_units if self.units_by_id[f.unit_id].get("role") == "melee"
        )
        if role in ("ranged", "siege") and ranged_own * 2 <= front_own:
            score += 0.30
        foe_melee = sum(
            1 for f in foe_units if self.units_by_id[f.unit_id].get("role") == "melee"
        )
        foe_shoot = len(foe_units) - foe_melee
        if foe_melee * 5 >= len(foe_units) * 4 and role in ("ranged", "siege"):
            score += 0.25
        elif foe_shoot * 5 >= len(foe_units) * 4 and role == "melee":
            score += 0.25
        return score

    def _ai_decide(self, side: int) -> None:
        if self.ended:
            return
        if self.rng.random() < float(self.ai_cfg.get("hesitation_chance", 0.0)):
            return
        policy = str(self.ai_cfg.get("special_policy", "never"))
        if policy != "never" and self.can_use_special(side):
            if policy == "ready" or self._ai_cluster(
                side, float(self.special_of(side).get("radius", 150.0))
            ) >= 2:
                self.use_special(side)
                return
        army = len(self.units_of(side))
        min_army = int(self.ai_cfg.get("min_army_before_era_up", 3))
        threatened = self._ai_pressure(side) >= 2
        if not threatened and army >= min_army and self.can_advance_era(side):
            self.advance_era(side)
            return
        wants_turret = self.match_time > float(self.ai_cfg.get("turret_after_seconds", 120.0))
        if not wants_turret and threatened:
            wants_turret = self.match_time > float(
                self.ai_cfg.get("defensive_turret_seconds", 9999.0)
            )
        if wants_turret:
            max_turrets = int(self.ai_cfg.get("max_turrets", 2))
            if len(self.turrets_of(side)) < max_turrets and self.can_buy_turret(side):
                if float(self.economy[side]["supplies"]) >= float(
                    self.turret_row(side).get("cost", 0)
                ) * 1.6:
                    self.buy_turret(side)
                    return
        counter_aware = bool(self.ai_cfg.get("counter_aware", False))
        best_id = ""
        best_score = -1.0
        for unit_id in self.roster(side):
            if not self.can_train(side, unit_id):
                continue
            if not counter_aware:
                cost = float(self.units_by_id[unit_id].get("cost", 0))
                if cost > best_score:
                    best_score = cost
                    best_id = unit_id
                continue
            score = self._ai_unit_score(side, unit_id) + float(
                self.units_by_id[unit_id].get("cost", 0)
            ) * 0.0001
            if score > best_score:
                best_score = score
                best_id = unit_id
        if best_id:
            self.train_unit(side, best_id)

    def drive_basic_player(self) -> None:
        if self.ended:
            return
        if self.can_use_special(SIDE_PLAYER):
            self.use_special(SIDE_PLAYER)
        if self.can_advance_era(SIDE_PLAYER):
            self.advance_era(SIDE_PLAYER)
            return
        ordered = sorted(
            self.roster(SIDE_PLAYER),
            key=lambda uid: float(self.units_by_id[uid].get("cost", 0)),
            reverse=True,
        )
        for uid in ordered:
            if self.can_train(SIDE_PLAYER, uid):
                self.train_unit(SIDE_PLAYER, uid)
                return


# --- static GDScript leak hygiene checks ------------------------------------------------


def check_gdscript_leak_hygiene() -> list[tuple[bool, str, str]]:
    """Inspect real GDScript lifecycle paths for long-session leak regressions."""
    results: list[tuple[bool, str, str]] = []
    battle_path = SCRIPTS_DIR / "battle.gd"
    fx_path = SCRIPTS_DIR / "battle_fx.gd"
    if not battle_path.is_file() or not fx_path.is_file():
        return [(False, "GDScript source files exist for leak inspection", str(SCRIPTS_DIR))]

    battle_src = battle_path.read_text(encoding="utf-8")
    fx_src = fx_path.read_text(encoding="utf-8")

    remove_match = re.search(r"func _remove\(.*?\n(?:\t.*\n)*", battle_src)
    remove_body = remove_match.group(0) if remove_match else ""
    results.append((
        "_footstep_at.erase(" in remove_body,
        "battle.gd _remove() erases dead unit entries from _footstep_at (QA-07)",
        "missing _footstep_at.erase() in _remove()",
    ))
    results.append((
        "_smoke_at.erase(" in remove_body,
        "battle.gd _remove() erases removed turret entries from _smoke_at",
        "missing _smoke_at.erase() in _remove()",
    ))

    end_match = re.search(r"func _end_match\(.*?\n(?:\t.*\n)*", battle_src)
    end_body = end_match.group(0) if end_match else ""
    check_end_match = re.search(r"func _check_end\(.*?\n(?:\t.*\n)*", battle_src)
    check_end_body = check_end_match.group(0) if check_end_match else ""
    clears_end = all(
        token in end_body and token in check_end_body
        for token in ("_fx.clear()", "_clear_pending_specials()", "_clear_fading_trails()")
    )
    results.append((
        clears_end,
        "battle.gd clears FX, pending specials, and trails on both match-end paths (QA-06)",
        "missing cleanup call in _end_match() or _check_end()",
    ))
    results.append((
        "fx_max_live()" in fx_src and "queue_free()" in fx_src,
        "battle_fx.gd enforces fx_max_live cap and frees expired visual nodes",
        "missing fx_max_live() or queue_free() in battle_fx.gd",
    ))
    results.append((
        'p["node"].queue_free()' in battle_src and "node.queue_free()" in battle_src,
        "battle.gd frees completed projectile and fading trail nodes",
        "missing queue_free() in projectile or trail cleanup",
    ))
    results.append((
        "if not ended and state != \"sound\":" in battle_src
        and "if ended or state == \"sound\":" in battle_src,
        "battle.gd suppresses post-end structure smoke spawns",
        "missing ended guard before _spawn_effect(FX_SMOKE) in battle.gd",
    ))
    return results


# --- statistics helpers -----------------------------------------------------------------


def compute_tick_stats(timings_ms: list[float], batch_rates: list[float]) -> dict:
    count = len(timings_ms)
    if count == 0:
        return {
            "avg_tick_ms": 0.0,
            "p95_tick_ms": 0.0,
            "p99_tick_ms": 0.0,
            "max_tick_ms": 0.0,
            "avg_ticks_per_second": 0.0,
            "min_batch_ticks_per_second": 0.0,
            "p99_ticks_per_second": 0.0,
            "worst_ticks_per_second": 0.0,
            "early_avg_tick_ms": 0.0,
            "late_avg_tick_ms": 0.0,
            "tick_time_drift_ratio": 1.0,
        }
    total = sum(timings_ms)
    avg_ms = total / count
    bucket = max(1, count // 5)
    warm = timings_ms[bucket : min(count, bucket * 2)] or timings_ms[:bucket]
    late = timings_ms[count - bucket :]
    early_ms = sum(warm) / len(warm)
    late_ms = sum(late) / len(late)
    drift = late_ms / max(early_ms, 0.25)

    ordered = sorted(timings_ms)
    p95 = ordered[min(round(0.95 * (count - 1)), count - 1)]
    p99 = ordered[min(round(0.99 * (count - 1)), count - 1)]
    worst = ordered[-1]
    min_batch = min(batch_rates) if batch_rates else (1000.0 / max(avg_ms, 0.0001))
    return {
        "avg_tick_ms": round(avg_ms, 4),
        "p95_tick_ms": round(p95, 4),
        "p99_tick_ms": round(p99, 4),
        "max_tick_ms": round(worst, 4),
        "avg_ticks_per_second": round(1000.0 / max(avg_ms, 0.0001), 1),
        "min_batch_ticks_per_second": round(min_batch, 1),
        "p99_ticks_per_second": round(1000.0 / max(p99, 0.0001), 1),
        "worst_ticks_per_second": round(1000.0 / max(worst, 0.0001), 1),
        "early_avg_tick_ms": round(early_ms, 4),
        "late_avg_tick_ms": round(late_ms, 4),
        "tick_time_drift_ratio": round(drift, 2),
    }


def current_rss_mb() -> float | None:
    if resource is None:
        return None
    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # Linux reports KiB; macOS reports bytes.
    if sys.platform == "darwin":
        return round(usage / (1024.0 * 1024.0), 2)
    return round(usage / 1024.0, 2)


# --- runners ----------------------------------------------------------------------------


def run_godot_soak(
    godot_bin: str, duration: float, seed: int, difficulty: str, single_match: bool
) -> dict:
    cmd = [
        godot_bin,
        "--headless",
        "--path",
        str(ROOT / "game"),
        "--script",
        "res://tests/soak.gd",
        "--",
        f"--seed={seed}",
        f"--duration={duration}",
    ]
    if difficulty:
        cmd.append(f"--difficulty={difficulty}")
    if single_match:
        cmd.append("--single-match")

    flags = 0x08000000 if os.name == "nt" else 0
    wall_start = time.perf_counter()
    # Even short sessions must allow one full match, plus startup and teardown.
    limit = load_game_data()["balance"]["match"]["time_limit_seconds"]
    proc = subprocess.run(
        cmd,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        errors="replace",
        creationflags=flags,
        timeout=max(duration, float(limit) + 5.0) + 120.0,
    )
    wall_s = round(time.perf_counter() - wall_start, 2)

    lines = (proc.stdout or "").splitlines() + (proc.stderr or "").splitlines()
    engine_errors = [ln.strip() for ln in lines if GODOT_ERROR_RE.match(ln.strip())]
    engine_warnings = [ln.strip() for ln in lines if GODOT_WARN_RE.match(ln.strip())]

    parsed: dict = {}
    for ln in reversed(lines):
        stripped = ln.strip()
        if stripped.startswith("{") and '"suite"' in stripped:
            try:
                parsed = json.loads(stripped)
                break
            except json.JSONDecodeError:
                continue

    checks = int(parsed.get("checks", 0))
    failed = list(parsed.get("failed", []))
    if not parsed:
        failed.append(f"soak.gd emitted no JSON summary (exit={proc.returncode})")
    elif parsed.get("status") != "PASS" and not failed:
        failed.append("Godot did not report PASS")
    rows = parsed.get("matches", [])
    completed = [
        row for row in rows
        if isinstance(row, dict) and row.get("ended") is True
        and row.get("result") in ("victory", "defeat", "draw")
    ] if isinstance(rows, list) else []
    if not completed or completed != rows or len(completed) != parsed.get("matches_completed"):
        failed.append("Expected completed matches with valid results")
    parsed["matches"] = completed
    parsed["matches_completed"] = len(completed)
    parsed["rendered_fps"] = "NOT VERIFIED"
    if proc.returncode != 0 and not failed:
        failed.append(f"Godot exited with code {proc.returncode}")
    checks += 1
    if engine_errors:
        failed.append(f"Godot emitted {len(engine_errors)} error line(s)")

    parsed["suite"] = "soak"
    parsed["mode"] = "godot"
    parsed["wall_seconds"] = wall_s
    parsed["checks"] = checks
    parsed["failures"] = len(failed)
    parsed["failed"] = failed
    parsed["errors"] = engine_errors
    parsed["warnings_count"] = len(engine_warnings)
    parsed["status"] = "PASS" if not failed else "FAIL"
    parsed["manual_windows_step"] = WINDOWS_MANUAL_NOTE
    return parsed


def run_sim_soak(
    tables: dict, duration: float, seed: int, difficulty: str, single_match: bool
) -> dict:
    hz = max(1, int(tables["balance"].get("match", {}).get("fixed_timestep_hz", 60)))
    dt = 1.0 / float(hz)
    limit_seconds = float(
        tables["balance"].get("match", {}).get("time_limit_seconds", 1200.0)
    )
    pop_cap = int(tables["balance"].get("match", {}).get("population_cap", 12))
    max_turrets = int(tables["balance"].get("battlefield", {}).get("turret_max_slots", 3))
    fx_max_live = int(tables["balance"].get("fx", {}).get("max_live", 24))

    battle = SimBattle(tables=tables, seed=seed, difficulty_override=difficulty)
    timings_ms: list[float] = []
    batch_rates: list[float] = []
    window_ms = 0.0
    window_ticks = 0
    simulated_seconds = 0.0
    total_ticks = 0
    match_start = 0.0
    match_index = 0
    player_timer = 0.0
    matches: list[dict] = []
    sim_errors: list[str] = []
    post_end_fx_leaks = 0

    peak_entities = 0
    peak_projectiles = 0
    peak_effects = 0
    peak_floating = 0
    peak_footsteps = 0
    peak_smoke = 0

    tracemalloc.start()
    gc.collect()
    mem_early_kb: float | None = None
    wall_start = time.perf_counter()

    try:
        while True:
            if single_match and len(matches) >= 1:
                break
            if not single_match and simulated_seconds >= duration and len(matches) >= 1:
                break

            t0 = time.perf_counter_ns()
            battle.step(dt)
            elapsed_ms = (time.perf_counter_ns() - t0) / 1_000_000.0

            timings_ms.append(elapsed_ms)
            window_ms += elapsed_ms
            window_ticks += 1
            if window_ticks >= hz:
                batch_rates.append((window_ticks * 1000.0) / max(window_ms, 0.001))
                window_ms = 0.0
                window_ticks = 0

            simulated_seconds += dt
            total_ticks += 1

            # Sample heap after 10 simulated seconds of warm-up.
            if mem_early_kb is None and total_ticks >= hz * 10:
                gc.collect()
                cur_b, _ = tracemalloc.get_traced_memory()
                mem_early_kb = cur_b / 1024.0

            peak_entities = max(peak_entities, len(battle.entities))
            peak_projectiles = max(peak_projectiles, len(battle.projectiles))
            peak_effects = max(peak_effects, len(battle.effects))
            peak_floating = max(peak_floating, len(battle.floating))
            peak_footsteps = max(peak_footsteps, len(battle.footstep_at))
            peak_smoke = max(peak_smoke, len(battle.smoke_at))

            player_timer -= dt
            if player_timer <= 0.0 and not battle.ended:
                player_timer = PLAYER_ACTION_INTERVAL
                battle.drive_basic_player()

            if not battle.ended and max(
                battle.match_time, simulated_seconds - match_start
            ) >= limit_seconds + 5.0:
                sim_errors.append("match exceeded grace period without ending")
                break
            if battle.ended:
                if battle.result not in ("victory", "defeat", "draw"):
                    sim_errors.append(f"invalid match result: {battle.result!r}")
                    break
                fx_before = len(battle.effects) + len(battle.floating)
                for _ in range(5):
                    battle.step(dt)
                    battle._tick_smoke()
                fx_after = len(battle.effects) + len(battle.floating)
                if fx_after > fx_before:
                    post_end_fx_leaks += fx_after - fx_before
                p_hp = battle.bases[SIDE_PLAYER].health
                e_hp = battle.bases[SIDE_ENEMY].health
                kills = int(battle.economy[SIDE_PLAYER]["kills"]) + int(
                    battle.economy[SIDE_ENEMY]["kills"]
                )
                matches.append({
                    "seed": seed + match_index,
                    "result": battle.result,
                    "ended": battle.ended,
                    "seconds": round(battle.match_time, 2),
                    "player_era": int(battle.economy[SIDE_PLAYER]["era"]),
                    "enemy_era": int(battle.economy[SIDE_ENEMY]["era"]),
                    "kills": kills,
                    "ended_on_base": p_hp <= 0.0 or e_hp <= 0.0,
                    "decided_by_time_limit": battle.match_time >= limit_seconds,
                    "effects_at_end": len(battle.effects),
                    "floating_at_end": len(battle.floating),
                    "footstep_map_at_end": len(battle.footstep_at),
                    "smoke_map_at_end": len(battle.smoke_at),
                })
                if single_match or simulated_seconds >= duration:
                    break
                match_index += 1
                match_start = simulated_seconds
                battle.reset(seed + match_index)
                player_timer = 0.0
    except (KeyError, ValueError, ZeroDivisionError, IndexError, TypeError) as exc:
        sim_errors.append(f"{type(exc).__name__}: {exc}")

    wall_s = round(time.perf_counter() - wall_start, 2)
    end_effects = len(battle.effects)
    end_floating = len(battle.floating)
    end_footsteps = len(battle.footstep_at)
    end_smoke = len(battle.smoke_at)
    end_entities = len(battle.entities)

    # Clear simulation references before measuring retained heap growth.
    stats = compute_tick_stats(timings_ms, batch_rates)
    timings_ms.clear()
    batch_rates.clear()
    gc.collect()
    cur_end_b, peak_b = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    mem_late_kb = cur_end_b / 1024.0
    mem_early_kb = mem_late_kb if mem_early_kb is None else mem_early_kb
    mem_growth_kb = round(mem_late_kb - mem_early_kb, 2)

    checks = 0
    failed: list[str] = []

    def check(cond: bool, label: str, detail: str = "") -> None:
        nonlocal checks
        checks += 1
        if cond:
            print(f"ok    {label}")
        else:
            msg = label if not detail else f"{label} ({detail})"
            failed.append(msg)
            print(f"FAIL  {label}  {detail}")

    check(
        len(sim_errors) == 0,
        "soak simulation completed with zero runtime errors",
        str(sim_errors),
    )
    check(len(matches) >= 1, "soak completed at least one full default match", str(len(matches)))
    if not single_match:
        check(
            simulated_seconds >= duration,
            "soak reached target session duration",
            f"{simulated_seconds:.1f} / {duration:.1f} s",
        )
    check(
        stats["avg_ticks_per_second"] >= AVG_TPS_MIN,
        "soak average ticks/s meets 60 ticks/s prototype floor",
        f"{stats['avg_ticks_per_second']} ticks/s (avg {stats['avg_tick_ms']} ms)",
    )
    check(
        stats["min_batch_ticks_per_second"] >= BATCH_TPS_MIN,
        "soak tick batch minimum ticks/s meets 30 ticks/s prototype floor",
        f"{stats['min_batch_ticks_per_second']} ticks/s",
    )
    check(
        stats["p95_tick_ms"] <= P95_TICK_MS_MAX,
        "soak p95 tick time stays within 60 Hz tick budget",
        f"{stats['p95_tick_ms']} ms <= {P95_TICK_MS_MAX} ms",
    )
    check(
        stats["tick_time_drift_ratio"] <= DRIFT_RATIO_MAX,
        "soak tick time shows no severe late-match drift",
        f"x{stats['tick_time_drift_ratio']} <= x{DRIFT_RATIO_MAX}",
    )
    check(
        mem_growth_kb <= TRACEMALLOC_GROWTH_KB_MAX,
        "soak Python heap growth stays within prototype ceiling",
        f"{mem_growth_kb} KB <= {TRACEMALLOC_GROWTH_KB_MAX} KB",
    )
    check(
        peak_effects <= fx_max_live,
        "soak live FX count stays within balance.json fx.max_live ceiling",
        f"peak={peak_effects} max_live={fx_max_live}",
    )
    check(
        post_end_fx_leaks == 0,
        "soak spawns zero new FX or popups after match end",
        f"post_end_fx_leaks={post_end_fx_leaks}",
    )
    check(
        peak_entities <= pop_cap * 3 + max_turrets * 2 + 8,
        "soak live plus dying entities stay bounded by population cap",
        f"peak={peak_entities} cap={pop_cap}",
    )
    check(
        peak_footsteps <= peak_entities + 4 and end_footsteps <= end_entities + 4,
        "soak footstep timestamp map stays bounded by live entities",
        f"peak={peak_footsteps} end={end_footsteps} entities={end_entities}",
    )
    check(
        peak_smoke <= max_turrets * 2 + 4,
        "soak structure smoke map stays bounded by live structures",
        f"peak={peak_smoke} max_turrets={max_turrets * 2}",
    )

    static_hygiene = check_gdscript_leak_hygiene()
    for ok, label, detail in static_hygiene:
        check(ok, label, "" if ok else detail)

    return {
        "suite": "soak_sim",
        "mode": "sim",
        "measurement": "accelerated Python ticks",
        "rendered_fps": "NOT VERIFIED",
        "difficulty": battle.difficulty_id,
        "seed": seed,
        "target_seconds": duration,
        "simulated_seconds": round(simulated_seconds, 2),
        "total_ticks": total_ticks,
        "wall_seconds": wall_s,
        "matches_completed": len(matches),
        "matches": matches,
        "tick_throughput": stats,
        "leaks": {
            "tracemalloc_early_kb": round(mem_early_kb, 2),
            "tracemalloc_late_kb": round(mem_late_kb, 2),
            "tracemalloc_growth_kb": mem_growth_kb,
            "tracemalloc_peak_kb": round(peak_b / 1024.0, 2),
            "process_rss_mb": current_rss_mb(),
            "peak_entities": peak_entities,
            "peak_projectiles": peak_projectiles,
            "peak_effects": peak_effects,
            "peak_floating": peak_floating,
            "peak_footstep_map": peak_footsteps,
            "peak_smoke_map": peak_smoke,
            "end_live_entities": end_entities,
            "end_footstep_map": end_footsteps,
            "end_smoke_map": end_smoke,
            "end_effects": end_effects,
            "end_floating": end_floating,
            "post_end_fx_leaks": post_end_fx_leaks,
            "gdscript_static_leak_checks_passed": all(r[0] for r in static_hygiene),
        },
        "thresholds": {
            "avg_ticks_per_second_min": AVG_TPS_MIN,
            "min_batch_ticks_per_second_floor": BATCH_TPS_MIN,
            "p95_tick_ms_max": P95_TICK_MS_MAX,
            "tick_time_drift_ratio_max": DRIFT_RATIO_MAX,
            "tracemalloc_growth_kb_max": TRACEMALLOC_GROWTH_KB_MAX,
        },
        "errors": sim_errors,
        "warnings_count": 0,
        "checks": checks,
        "failures": len(failed),
        "failed": failed,
        "status": "PASS" if not failed else "FAIL",
        "manual_windows_step": WINDOWS_MANUAL_NOTE,
    }


def print_summary(payload: dict) -> None:
    perf = payload.get("perf", {})
    leaks = payload.get("leaks", {})
    print(f"{payload['suite']} {payload['status']} | rendered FPS: NOT VERIFIED")
    if not leaks:
        return
    print(
        f"difficulty={payload.get('difficulty')} simulated={payload.get('simulated_seconds')}s "
        f"matches={payload.get('matches_completed')} wall={payload.get('wall_seconds')}s"
    )
    if payload["mode"] == "godot":
        print(f"Headless SceneTree frames: {perf}")
    else:
        print(f"Accelerated Python tick throughput: {payload['tick_throughput']}")
    print(
        f"Peaks: entities={leaks.get('peak_entities')}  "
        f"projectiles={leaks.get('peak_projectiles')}  "
        f"effects={leaks.get('peak_effects')}  floating={leaks.get('peak_floating')}  "
        f"footstep_map={leaks.get('peak_footstep_map')}  smoke_map={leaks.get('peak_smoke_map')}"
    )
    if payload.get("mode") == "godot":
        print(
            f"Leaks: orphan_delta={leaks.get('orphan_nodes_delta')}  "
            f"static_mem_growth={leaks.get('memory_static_growth_mb')} MB"
        )
    else:
        print(
            f"Memory: heap_growth={leaks.get('tracemalloc_growth_kb')} KB  "
            f"peak_heap={leaks.get('tracemalloc_peak_kb')} KB  "
            f"rss={leaks.get('process_rss_mb')} MB"
        )
    print(
        f"Errors: {len(payload.get('errors', []))}  Warnings: {payload.get('warnings_count', 0)}  "
        f"Checks: {payload.get('checks', 0)}  Status: {payload.get('status')}"
    )
    print(f"Note: {payload.get('manual_windows_step')}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run a headless 10-15 minute default-match soak and perf check."
    )
    parser.add_argument(
        "--mode",
        choices=("auto", "godot", "sim"),
        default="auto",
        help="Execution backend (default: auto).",
    )
    parser.add_argument("--godot", default=None, help="Explicit path to Godot console binary.")
    parser.add_argument(
        "--duration",
        type=float,
        default=900.0,
        help="Session seconds (wall clock for Godot, simulated for sim, default 900).",
    )
    parser.add_argument("--seed", type=int, default=11, help="Base RNG seed (default: 11).")
    parser.add_argument(
        "--difficulty",
        default="",
        help="Difficulty tier id (default: balance.json difficulty.default).",
    )
    parser.add_argument(
        "--single-match",
        action="store_true",
        help="Stop after the first full default match resolves instead of soaking to --duration.",
    )
    parser.add_argument(
        "--report",
        default=None,
        help="Path to write JSON report (empty string disables writing).",
    )
    args = parser.parse_args()

    if args.mode == "sim":
        if args.report is None:
            args.report = str(DEFAULT_REPORT.with_name("_soak_sim.json"))
        tables = load_game_data()
        payload = run_sim_soak(
            tables, args.duration, args.seed, args.difficulty, args.single_match
        )

    else:
        if args.report is None:
            args.report = str(DEFAULT_REPORT)
        godot_bin = find_godot(args.godot)
        try:
            if not godot_bin:
                raise FileNotFoundError("Godot binary not found. Pass --godot.")
            payload = run_godot_soak(
                godot_bin, args.duration, args.seed, args.difficulty, args.single_match
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            timed_out = isinstance(exc, subprocess.TimeoutExpired)
            payload = {
                "suite": "soak", "mode": "godot",
                "status": "FAIL" if timed_out else "BLOCKED",
                "checks": 1, "failures": int(timed_out),
                "failed": [str(exc)] if timed_out else [], "errors": [str(exc)],
            }
    payload["rendered_fps"] = "NOT VERIFIED"
    print_summary(payload)
    if args.report:
        report_path = Path(args.report)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    # Emit one compact JSON line for run_suites.ps1 and CI parsers.
    print(json.dumps(payload))
    if payload["status"] == "BLOCKED":
        return 3
    return 0 if payload.get("status") == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
