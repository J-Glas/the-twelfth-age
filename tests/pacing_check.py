"""Headless match-pacing verification harness mirroring game/scripts/battle.gd (issue #25).

Reads canonical data from `game/data/*.json` (no hard-coded balance values) and runs
deterministic 60 Hz simulations to verify:

  1. Simulator fidelity: exact 3600-step trajectory SHA-256 match against
     `docs/GOLDEN_MATCH.json` (REQ-G01, REQ-G08).
  2. Centralized pacing config in `game/data/balance.json` targeting 10-15 minutes.
  3. Default-tier (`veteran`) matches reach Era 1 partway through and resolve on a
     destroyed base inside the 10-15 minute (600-900 s) band across:
     - AI-vs-AI mirror (`match_sim.gd` seeds 1..5)
     - Default-tier `basic` player (`difficulty.gd` seeds 11, 23, 37)
     - Default-tier era-saving player (seeds 11, 23, 37)
  4. Progression and completion guards (`match_sim.gd`, `difficulty.gd`,
     `opencode_acceptance.gd`, `opencode_probe.gd`).

Run:
    python3 tests/pacing_check.py
Exit code 0 means every check passed; 1 means at least one failed.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "game" / "data"

SIDE_PLAYER = 0
SIDE_ENEMY = 1
SIDES = (SIDE_PLAYER, SIDE_ENEMY)

DT = 1.0 / 60.0
PLAYER_INTERVAL = 0.75
PACING_MIN_SECONDS = 600.0
PACING_MAX_SECONDS = 900.0
FUN_MINIMUM_LOSSES = 10
COMPLETION_GUARD_SECONDS = 620.0

MASK64 = (1 << 64) - 1
MASK32 = (1 << 32) - 1
PCG_MULT = 6364136223846793005
PCG_DEFAULT_INC = 1442695040888963407


class GodotRNG:
    """PCG32 generator matching Godot 4's RandomNumberGenerator."""

    __slots__ = ("state", "inc")

    def __init__(self, seed_value: int = 1) -> None:
        self.state = 0
        self.inc = 0
        self.seed(seed_value)

    def seed(self, seed_value: int) -> None:
        initstate = seed_value & MASK64
        initseq = PCG_DEFAULT_INC & MASK64
        self.state = 0
        self.inc = ((initseq << 1) | 1) & MASK64
        self._rand_u32()
        self.state = (self.state + initstate) & MASK64
        self._rand_u32()

    def _rand_u32(self) -> int:
        oldstate = self.state
        self.state = (oldstate * PCG_MULT + self.inc) & MASK64
        xorshifted = (((oldstate >> 18) ^ oldstate) >> 27) & MASK32
        rot = (oldstate >> 59) & 31
        return ((xorshifted >> rot) | (xorshifted << ((-rot) & 31))) & MASK32

    def randf(self) -> float:
        return self._rand_u32() / 4294967296.0


class GameDataSim:
    """Read-only view over game/data/*.json mirroring game/scripts/game_data.gd."""

    def __init__(self, data_dir: Path = DATA) -> None:
        self.balance: dict[str, Any] = json.loads(
            (data_dir / "balance.json").read_text(encoding="utf-8")
        )
        self.eras: list[dict[str, Any]] = json.loads(
            (data_dir / "ages.json").read_text(encoding="utf-8")
        )["eras"]
        self.unit_rows: list[dict[str, Any]] = json.loads(
            (data_dir / "units.json").read_text(encoding="utf-8")
        )["units"]
        self.structure_rows: list[dict[str, Any]] = json.loads(
            (data_dir / "structures.json").read_text(encoding="utf-8")
        )["structures"]
        self.specials_data: dict[str, Any] = json.loads(
            (data_dir / "specials.json").read_text(encoding="utf-8")
        )
        self.units: dict[str, dict[str, Any]] = {row["id"]: row for row in self.unit_rows}
        self.structures: dict[str, dict[str, Any]] = {row["id"]: row for row in self.structure_rows}
        self._rosters: dict[int, list[str]] = {}
        self._mult_cache: dict[tuple[str, str], float] = {}
        self._precompute()

    def _precompute(self) -> None:
        for idx in range(len(self.eras)):
            ids = [row["id"] for row in self.unit_rows if int(row.get("era_index", 99)) <= idx]
            ids.sort(key=lambda u: int(self.unit(u).get("cost", 0)), reverse=True)
            self._rosters[idx] = ids
        combat = self.combat()
        default_atk = str(combat.get("default_attack_type", ""))
        default_arm = str(combat.get("default_armor_class", ""))
        multipliers = combat.get("multipliers", {})
        for atk in list(combat.get("attack_types", [])) + [""]:
            resolved_atk = atk if atk != "" else default_atk
            row = multipliers.get(resolved_atk, {})
            for arm in list(combat.get("armor_classes", [])) + [""]:
                resolved_arm = arm if arm != "" else default_arm
                val = row.get(resolved_arm) if isinstance(row, dict) else None
                self._mult_cache[(atk, arm)] = float(val) if isinstance(val, (int, float)) else 1.0

    def era_count(self) -> int:
        return len(self.eras)

    def era(self, idx: int) -> dict[str, Any]:
        if 0 <= idx < len(self.eras):
            return self.eras[idx]
        return {}

    def unit(self, uid: str) -> dict[str, Any]:
        return self.units.get(uid, {})

    def roster(self, era_idx: int) -> list[str]:
        return self._rosters.get(era_idx, [])

    def unit_role(self, unit_id: str) -> str:
        row = self.unit(unit_id)
        role = str(row.get("role", ""))
        siege = float(self.balance.get("recruitment", {}).get("siege_splash_radius", 0.0))
        if role == "" or role == "melee" or siege <= 0.0:
            return role
        if float(row.get("splash_radius", 0.0)) < siege:
            return role
        return "siege"

    def special_for_era(self, era_idx: int) -> dict[str, Any]:
        found: dict[str, Any] = {}
        for row in self.specials_data.get("specials", []):
            if int(row.get("era_index", 99)) <= era_idx:
                found = row
        return found

    def turret_for_era(self, era_idx: int) -> dict[str, Any]:
        row = self.era(era_idx)
        return self.structures.get(str(row.get("turret", "")), {})

    def difficulty_tiers(self) -> list[dict[str, Any]]:
        return self.balance.get("difficulty", {}).get("tiers", [])

    def difficulty_tier(self, tid: str) -> dict[str, Any]:
        for row in self.difficulty_tiers():
            if str(row.get("id", "")) == tid:
                return row
        return {}

    def difficulty_default(self) -> str:
        return str(self.balance.get("difficulty", {}).get("default", ""))

    def combat(self) -> dict[str, Any]:
        return self.balance.get("combat", {})

    def default_attack_type(self) -> str:
        return str(self.combat().get("default_attack_type", ""))

    def attack_multiplier(self, attack_type: str, armor_class: str) -> float:
        cached = self._mult_cache.get((attack_type, armor_class))
        if cached is not None:
            return cached
        return 1.0


@dataclass(slots=True)
class Fighter:
    kind: str = "unit"
    uid: int = 0
    unit_id: str = ""
    side: int = 0
    x: float = 0.0
    radius: float = 28.0
    health: float = 1.0
    max_health: float = 1.0
    damage: float = 0.0
    attack_range: float = 0.0
    attack_interval: float = 1.0
    move_speed: float = 0.0
    projectile: bool = False
    projectile_speed: float = 0.0
    splash_radius: float = 0.0
    attack_type: str = ""
    armor_class: str = ""
    bounty: float = 0.0
    alive: bool = True
    cooldown: float = 0.0
    state: str = "advance"
    target: Fighter | None = None
    hurt_timer: float = 0.0
    death_timer: float = 0.0
    movable: bool = False
    slot: int = -1


class BattleSim:
    """Headless deterministic battle mirroring game/scripts/battle.gd."""

    def __init__(self, data: GameDataSim, options: dict[str, Any] | None = None) -> None:
        self.data = data
        self.entities: list[Fighter] = []
        self.bases: dict[int, Fighter] = {}
        self.economy: dict[int, dict[str, Any]] = {}
        self.projectiles: list[dict[str, Any]] = []
        self.pending_specials: list[dict[str, Any]] = []
        self.match_time: float = 0.0
        self.paused: bool = False
        self.ended: bool = False
        self.result: str = ""
        self.ai_controlled: dict[int, bool] = {SIDE_PLAYER: False, SIDE_ENEMY: True}
        self.difficulty_id: str = ""
        self._ai_timer: dict[int, float] = {SIDE_PLAYER: 0.0, SIDE_ENEMY: 0.0}
        self._next_uid: int = 1
        self._rng = GodotRNG(1)
        self._bounds: dict[str, Any] = {}
        self.era_reached_at: dict[int, dict[int, float]] = {
            SIDE_PLAYER: {0: 0.0},
            SIDE_ENEMY: {0: 0.0},
        }
        # Cached balance fields read every tick
        self._supply_cap: float = 1800.0
        self._time_limit: float = 600.0
        self._attrition_start: float = 360.0
        self._attrition_rate: float = 0.005
        self._ai_interval: float = 0.75
        self._xp_per_dmg: float = 0.5
        self._kill_bounty_mult: float = 1.0
        self._kill_xp_frac: float = 0.6
        self._field_width: float = 2560.0
        self._ai_cfg_cached: dict[str, Any] = {}
        self._income_mult: tuple[float, float] = (1.0, 1.0)
        self.setup(options or {})

    def setup(self, options: dict[str, Any]) -> None:
        bal = self.data.balance
        self._bounds = bal.get("battlefield", {})
        self._field_width = float(self._bounds.get("width", 1280))
        econ = bal.get("economy", {})
        self._supply_cap = float(econ.get("supply_cap", 900))
        self._xp_per_dmg = float(econ.get("damage_experience_per_point", 0.5))
        self._kill_bounty_mult = float(econ.get("kill_bounty_multiplier", 1.0))
        self._kill_xp_frac = float(econ.get("kill_experience_fraction", 0.6))
        match_cfg = bal.get("match", {})
        self._time_limit = float(match_cfg.get("time_limit_seconds", 600))
        attr_cfg = match_cfg.get("attrition", {})
        self._attrition_start = float(attr_cfg.get("starts_after_seconds", 0.0))
        self._attrition_rate = float(attr_cfg.get("base_decay_fraction_per_second", 0.0))
        self._ai_interval = float(bal.get("ai", {}).get("think_interval_seconds", 0.75))

        self._rng.seed(int(options.get("seed", 1)))
        wanted = str(options.get("difficulty", ""))
        if not self.data.difficulty_tier(wanted):
            wanted = self.data.difficulty_default()
        self.difficulty_id = wanted
        tier = self.data.difficulty_tier(wanted)
        self._ai_cfg_cached = dict(bal.get("ai", {}))
        self._ai_cfg_cached.update(tier)

        self.match_time = 0.0
        self.paused = False
        self.ended = False
        self.result = ""
        self._next_uid = 1
        self.entities.clear()
        self.bases.clear()
        self.economy.clear()
        self.projectiles.clear()
        self.pending_specials.clear()
        self._ai_timer = {SIDE_PLAYER: 0.0, SIDE_ENEMY: 0.0}
        self.ai_controlled = {
            SIDE_PLAYER: bool(options.get("player_ai", False)),
            SIDE_ENEMY: bool(options.get("enemy_ai", True)),
        }
        scale = float(tier.get("income_scale", 1.0))
        self._income_mult = (
            scale if self.ai_controlled[SIDE_PLAYER] else 1.0,
            scale if self.ai_controlled[SIDE_ENEMY] else 1.0,
        )
        self.era_reached_at = {SIDE_PLAYER: {0: 0.0}, SIDE_ENEMY: {0: 0.0}}
        for side in SIDES:
            self._build_side(side)

    def _build_side(self, side: int) -> None:
        match_cfg = self.data.balance.get("match", {})
        era_idx = int(match_cfg.get("starting_era", 0))
        era = self.data.era(era_idx)
        self.economy[side] = {
            "supplies": float(self.data.balance.get("economy", {}).get("starting_supplies", 150)),
            "experience": 0.0,
            "era_index": era_idx,
            "base_upgrades": 0,
            "turrets_bought": 0,
            "units_trained": 0,
            "queue": [],
            "special_cooldown": 0.0,
            "specials_fired": 0,
            "units_lost": 0,
            "kills": 0,
            "damage_dealt": 0.0,
        }
        base = Fighter(
            kind="base",
            side=side,
            uid=self._next_uid,
            x=float(
                self._bounds.get("player_base_x" if side == SIDE_PLAYER else "enemy_base_x", 92)
            ),
            radius=float(self._bounds.get("base_radius", 70)),
            max_health=float(era.get("base_health", 1800)),
            health=float(era.get("base_health", 1800)),
            attack_range=float(match_cfg.get("base_retaliation_range", 70)),
            damage=float(match_cfg.get("base_retaliation_damage", 12)),
            attack_interval=float(match_cfg.get("base_retaliation_interval", 1.6)),
            attack_type=self.data.default_attack_type(),
            armor_class=str(self.data.combat().get("default_armor_class", "")),
            alive=True,
        )
        self._next_uid += 1
        self.bases[side] = base
        self.entities.append(base)

    def lane_width(self) -> float:
        return max(self._field_width, 1.0)

    def supplies(self, side: int) -> float:
        return float(self.economy[side]["supplies"])

    def experience(self, side: int) -> float:
        return float(self.economy[side]["experience"])

    def era_index(self, side: int) -> int:
        return int(self.economy[side]["era_index"])

    def units_of(self, side: int) -> list[Fighter]:
        return [e for e in self.entities if e.kind == "unit" and e.side == side and e.alive]

    def turrets_of(self, side: int) -> list[Fighter]:
        return [e for e in self.entities if e.kind == "turret" and e.side == side and e.alive]

    def population(self, side: int) -> int:
        return sum(1 for e in self.entities if e.side == side and e.alive and e.kind != "base")

    def population_cap(self) -> int:
        return int(self.data.balance.get("match", {}).get("population_cap", 12))

    def queue_capacity(self) -> int:
        return int(self.data.balance.get("economy", {}).get("queue_slots", 5))

    def build_seconds(self, unit_id: str) -> float:
        row = self.data.unit(unit_id)
        if "build_seconds" in row:
            return max(0.1, float(row["build_seconds"]))
        per_cost = float(self.data.balance.get("economy", {}).get("build_seconds_per_cost", 0.08))
        return max(0.1, float(row.get("cost", 10)) * per_cost)

    def _next_era_available(self, side: int) -> bool:
        return self.era_index(side) + 1 < self.data.era_count()

    def _era_advance_cost(self, side: int) -> float:
        if not self._next_era_available(side):
            return -1.0
        return float(self.data.era(self.era_index(side) + 1).get("advance_cost", 0))

    def era_advance_experience(self, side: int) -> float:
        if not self._next_era_available(side):
            return -1.0
        return float(self.data.era(self.era_index(side) + 1).get("advance_experience", 0))

    def can_train(self, side: int, unit_id: str) -> bool:
        row = self.data.unit(unit_id)
        if not row:
            return False
        if int(row.get("era_index", 0)) > self.era_index(side):
            return False
        if self.supplies(side) < float(row.get("cost", 0)):
            return False
        q = self.economy[side]["queue"]
        if len(q) >= self.queue_capacity():
            return False
        if self.population(side) + len(q) >= self.population_cap():
            return False
        return not (self.ended or self.paused)

    def train_unit(self, side: int, unit_id: str) -> bool:
        if not self.can_train(side, unit_id):
            return False
        row = self.data.unit(unit_id)
        self.economy[side]["supplies"] -= float(row["cost"])
        self.economy[side]["queue"].append(
            {
                "unit_id": unit_id,
                "cost": float(row["cost"]),
                "elapsed": 0.0,
                "build_seconds": self.build_seconds(unit_id),
            }
        )
        return True

    def can_advance_era(self, side: int) -> bool:
        if not self._next_era_available(side):
            return False
        if self.supplies(side) < self._era_advance_cost(side):
            return False
        if self.experience(side) < self.era_advance_experience(side):
            return False
        return not (self.ended or self.paused)

    def advance_era(self, side: int) -> bool:
        if not self.can_advance_era(side):
            return False
        self.economy[side]["supplies"] -= self._era_advance_cost(side)
        new_era = self.era_index(side) + 1
        self.economy[side]["era_index"] = new_era
        self.era_reached_at[side][new_era] = self.match_time
        era = self.data.era(new_era)
        base = self.bases[side]
        new_max = float(era.get("base_health", base.max_health))
        heal_fraction = float(self.data.balance.get("base", {}).get("era_advance_heal_fraction", 1.0))
        missing = max(0.0, new_max - base.health)
        base.max_health = new_max
        base.health = min(new_max, base.health + missing * heal_fraction)
        return True

    def base_upgrade_cost(self, side: int) -> float:
        section = self.data.balance.get("base", {})
        base_cost = float(section.get("upgrade_cost_base", 90))
        growth = float(section.get("upgrade_cost_growth", 1.6))
        bought = int(self.economy[side]["base_upgrades"])
        return round(base_cost * (growth**bought) + self.era_index(side) * base_cost * 0.5)

    def upgrade_base(self, side: int) -> bool:
        if self.ended or self.paused:
            return False
        cost = self.base_upgrade_cost(side)
        if self.supplies(side) < cost:
            return False
        self.economy[side]["supplies"] -= cost
        self.economy[side]["base_upgrades"] += 1
        base = self.bases[side]
        fraction = float(self.data.balance.get("base", {}).get("upgrade_health_fraction", 0.15))
        gained = base.max_health * fraction
        base.max_health += gained
        base.health = min(base.max_health, base.health + gained * 2.0)
        return True

    def turret_row(self, side: int) -> dict[str, Any]:
        return self.data.turret_for_era(self.era_index(side))

    def _free_turret_slot(self, side: int) -> int:
        taken = {e.slot for e in self.entities if e.kind == "turret" and e.side == side and e.alive}
        slots = int(self._bounds.get("turret_max_slots", 3))
        for i in range(slots):
            if i not in taken:
                return i
        return -1

    def _turret_mount_x(self, side: int, slot: int) -> float:
        base_x = float(
            self._bounds.get("player_base_x" if side == SIDE_PLAYER else "enemy_base_x", 92)
        )
        direction = 1.0 if side == SIDE_PLAYER else -1.0
        offset = float(self._bounds.get("turret_slot_offset", 44))
        spacing = float(self._bounds.get("turret_slot_spacing", 28))
        return base_x + direction * (offset - spacing * float(slot))

    def can_buy_turret(self, side: int) -> bool:
        row = self.turret_row(side)
        if not row or self.ended or self.paused:
            return False
        if self._free_turret_slot(side) < 0:
            return False
        q = self.economy[side]["queue"]
        if len(q) >= self.queue_capacity():
            return False
        if self.population(side) + len(q) >= self.population_cap():
            return False
        return self.supplies(side) >= float(row.get("cost", 0))

    def buy_turret(self, side: int) -> bool:
        if not self.can_buy_turret(side):
            return False
        row = self.turret_row(side)
        self.economy[side]["supplies"] -= float(row["cost"])
        self.economy[side]["turrets_bought"] += 1
        slot = self._free_turret_slot(side)
        f = Fighter(
            kind="turret",
            unit_id=str(row.get("id", "")),
            side=side,
            uid=self._next_uid,
            slot=slot,
            x=self._turret_mount_x(side, slot),
            radius=float(self._bounds.get("turret_radius", 30)),
            max_health=float(row.get("health", 200)),
            health=float(row.get("health", 200)),
            damage=float(row.get("damage", 10)),
            attack_range=float(row.get("attack_range", 160)),
            attack_interval=float(row.get("attack_interval", 1.5)),
            projectile=True,
            projectile_speed=float(row.get("projectile_speed", 420)),
            attack_type=str(row.get("attack_type", "")),
            armor_class=str(row.get("armor_class", "")),
            bounty=float(row.get("cost", 70)) * 0.4,
            movable=False,
        )
        self._next_uid += 1
        self.entities.append(f)
        return True

    def special_of(self, side: int) -> dict[str, Any]:
        return self.data.special_for_era(self.era_index(side))

    def can_use_special(self, side: int) -> bool:
        row = self.special_of(side)
        if not row or self.ended or self.paused:
            return False
        if float(self.economy[side]["special_cooldown"]) > 0.0:
            return False
        return self.supplies(side) >= float(row.get("cost", 0.0))

    def use_special(self, side: int) -> bool:
        if not self.can_use_special(side):
            return False
        row = self.special_of(side)
        self.economy[side]["supplies"] -= float(row.get("cost", 0.0))
        self.economy[side]["special_cooldown"] = float(row.get("cooldown", 0.0))
        self.economy[side]["specials_fired"] += 1
        positions = self._compute_special_positions(side, row)
        if side == SIDE_ENEMY:
            self.pending_specials.append(
                {
                    "side": side,
                    "row": row,
                    "positions": positions,
                    "timer": 0.65,
                }
            )
            return True
        self._resolve_special_strikes(side, row, positions)
        return True

    def _compute_special_positions(self, side: int, row: dict[str, Any]) -> list[float]:
        enemy = SIDE_ENEMY if side == SIDE_PLAYER else SIDE_PLAYER
        strikes = max(1, int(row.get("strikes", 1)))
        radius = float(row.get("radius", 150.0))
        low = float(
            self._bounds.get("player_spawn_x" if enemy == SIDE_PLAYER else "enemy_spawn_x", 0.0)
        )
        high = low
        for f in self.entities:
            if f.side == enemy and f.alive and f.kind != "base":
                if f.x < low:
                    low = f.x
                if f.x > high:
                    high = f.x
        span = max(high - low, radius)
        positions: list[float] = []
        for idx in range(strikes):
            share = 0.5 if strikes == 1 else float(idx) / float(strikes - 1)
            positions.append(low + span * (0.25 + share * 0.5))
        return positions

    def _resolve_special_strikes(
        self, side: int, row: dict[str, Any], positions: list[float]
    ) -> None:
        enemy = SIDE_ENEMY if side == SIDE_PLAYER else SIDE_PLAYER
        radius = float(row.get("radius", 150.0))
        damage = float(row.get("damage", 0.0))
        for at in positions:
            for f in list(self.entities):
                if f.side != enemy or not f.alive:
                    continue
                if abs(f.x - at) > radius:
                    continue
                self._apply_damage(side, f, damage)

    def _tick_pending_specials(self, delta: float) -> None:
        if not self.pending_specials:
            return
        for entry in list(self.pending_specials):
            entry["timer"] -= delta
            if entry["timer"] <= 0.0:
                self._resolve_special_strikes(
                    int(entry["side"]), entry["row"], entry["positions"]
                )
                if entry in self.pending_specials:
                    self.pending_specials.remove(entry)

    def step(self, delta: float) -> None:
        if self.ended or self.paused:
            return
        self.match_time += delta
        self._tick_economy(delta)
        self._tick_queue(delta)
        self._tick_ai(delta)
        self._tick_fighters(delta)
        self._tick_projectiles(delta)
        self._tick_pending_specials(delta)
        self._tick_attrition(delta)
        self._separate()
        self._check_end()

    def _tick_economy(self, delta: float) -> None:
        cap = self._supply_cap
        eras = self.data.eras
        mults = self._income_mult
        econ = self.economy
        for side in SIDES:
            e = econ[side]
            rate = float(eras[e["era_index"]].get("supply_per_second", 5.0)) * mults[side]
            sup = e["supplies"] + rate * delta
            e["supplies"] = cap if sup > cap else sup
            cd = e["special_cooldown"] - delta
            e["special_cooldown"] = cd if cd > 0.0 else 0.0

    def _tick_queue(self, delta: float) -> None:
        econ = self.economy
        for side in SIDES:
            q = econ[side]["queue"]
            if not q:
                continue
            entry = q[0]
            elapsed = entry["elapsed"] + delta
            entry["elapsed"] = elapsed
            if elapsed < entry["build_seconds"]:
                continue
            q.pop(0)
            econ[side]["units_trained"] += 1
            self._spawn_unit(side, entry["unit_id"])

    def _spawn_unit(self, side: int, unit_id: str) -> Fighter:
        row = self.data.unit(unit_id)
        f = Fighter(
            kind="unit",
            unit_id=unit_id,
            side=side,
            uid=self._next_uid,
            x=float(
                self._bounds.get(
                    "player_spawn_x" if side == SIDE_PLAYER else "enemy_spawn_x", 150
                )
            ),
            radius=float(self._bounds.get("unit_radius", 34)),
            max_health=float(row.get("health", 100)),
            health=float(row.get("health", 100)),
            damage=float(row.get("damage", 10)),
            attack_range=float(row.get("attack_range", 6)),
            attack_interval=float(row.get("attack_interval", 1.2)),
            move_speed=float(row.get("move_speed", 50)),
            projectile=bool(row.get("projectile", False)),
            projectile_speed=float(row.get("projectile_speed", 400)),
            splash_radius=float(row.get("splash_radius", 0)),
            attack_type=str(row.get("attack_type", "")),
            armor_class=str(row.get("armor_class", "")),
            bounty=float(row.get("bounty", 0)),
            movable=True,
            state="advance",
        )
        self._next_uid += 1
        self.entities.append(f)
        return f

    def spawn_unit_at(self, side: int, unit_id: str, x: float) -> Fighter:
        f = self._spawn_unit(side, unit_id)
        f.x = x
        return f

    def _tick_fighters(self, delta: float) -> None:
        finished: list[Fighter] = []
        high_x = self._field_width - 50.0
        for f in list(self.entities):
            if f.kind == "base":
                cd = f.cooldown - delta
                f.cooldown = cd if cd > 0.0 else 0.0
                ht = f.hurt_timer - delta
                f.hurt_timer = ht if ht > 0.0 else 0.0
                if f.cooldown <= 0.0:
                    self._base_retaliate(f)
                continue
            if not f.alive:
                if f.kind == "unit":
                    f.death_timer += delta
                    if f.death_timer > 1.4:
                        finished.append(f)
                continue
            cd = f.cooldown - delta
            f.cooldown = cd if cd > 0.0 else 0.0
            ht = f.hurt_timer - delta
            f.hurt_timer = ht if ht > 0.0 else 0.0
            if f.movable:
                target = self._acquire_target(f)
                f.target = target
                if target is None:
                    f.state = "advance"
                    nx = f.x + (f.move_speed * delta if f.side == SIDE_PLAYER else -f.move_speed * delta)
                    if nx < 50.0:
                        nx = 50.0
                    elif nx > high_x:
                        nx = high_x
                    f.x = nx
                elif f.cooldown <= 0.0:
                    f.state = "attack"
                    self._fire(f, target)
                else:
                    f.state = "hold"
            else:
                target = self._acquire_target(f)
                f.target = target
                if target is not None and f.cooldown <= 0.0:
                    self._fire(f, target)
        for f in finished:
            if f in self.entities:
                self.entities.remove(f)

    def _base_retaliate(self, base: Fighter) -> None:
        best = None
        best_gap = math.inf
        bx = base.x
        br = base.radius
        bside = base.side
        brange = base.attack_range
        for e in list(self.entities):
            if e.kind == "base" or not e.alive or e.side == bside:
                continue
            gap = abs(e.x - bx) - (e.radius + br)
            if gap <= brange and gap < best_gap:
                best = e
                best_gap = gap
        if best is not None:
            base.cooldown = base.attack_interval
            self._apply_damage(bside, best, base.damage, 0.0, base.attack_type)

    def _acquire_target(self, self_ref: Fighter) -> Fighter | None:
        best = None
        best_gap = math.inf
        sx = self_ref.x
        sr = self_ref.radius
        sside = self_ref.side
        srange = self_ref.attack_range
        for e in self.entities:
            if not e.alive or e.side == sside:
                continue
            gap = abs(e.x - sx) - (e.radius + sr)
            if gap > srange:
                continue
            score = gap if e.kind == "base" else gap - 1.0
            if score < best_gap:
                best = e
                best_gap = score
        return best

    def _fire(self, attacker: Fighter, target: Fighter) -> None:
        attacker.cooldown = attacker.attack_interval
        if attacker.projectile:
            self.projectiles.append(
                {
                    "side": attacker.side,
                    "x": attacker.x,
                    "target": target,
                    "speed": attacker.projectile_speed,
                    "damage": attacker.damage,
                    "attack_type": attacker.attack_type,
                    "splash": attacker.splash_radius,
                }
            )
        else:
            self._apply_damage(attacker.side, target, attacker.damage, 0.0, attacker.attack_type)

    def _tick_projectiles(self, delta: float) -> None:
        if not self.projectiles:
            return
        done = []
        for p in self.projectiles:
            target: Fighter | None = p["target"]
            if target is None or not target.alive:
                done.append(p)
                continue
            px = p["x"]
            tx = target.x
            direction = 1.0 if px < tx else -1.0
            px += direction * p["speed"] * delta
            p["x"] = px
            if abs(tx - px) <= 10.0 or direction * (px - tx) > 0.0:
                self._apply_damage(
                    p["side"], target, p["damage"], p["splash"], p["attack_type"]
                )
                done.append(p)
        for p in done:
            self.projectiles.remove(p)

    def _apply_damage(
        self,
        attacker_side: int,
        target: Fighter,
        amount: float,
        splash: float = 0.0,
        attack_type: str = "",
    ) -> None:
        if target is None or not target.alive:
            return
        scaled = amount * self.data.attack_multiplier(attack_type, target.armor_class)
        dealt = scaled if scaled < target.health else target.health
        target.health -= scaled
        xp_per_point = self._xp_per_dmg
        if attacker_side in self.economy:
            ae = self.economy[attacker_side]
            ae["experience"] += dealt * xp_per_point
            ae["damage_dealt"] += dealt
        target.hurt_timer = 0.28 if target.kind == "unit" else 0.12
        if splash > 0.0:
            tx = target.x
            for e in list(self.entities):
                if e is target or not e.alive or e.side == attacker_side:
                    continue
                if abs(e.x - tx) <= splash + e.radius:
                    secondary = scaled * 0.6
                    secondary_dealt = secondary if secondary < e.health else e.health
                    e.health -= secondary
                    if attacker_side in self.economy:
                        self.economy[attacker_side]["experience"] += secondary_dealt * xp_per_point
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
        if killer_side in self.economy:
            ke = self.economy[killer_side]
            bounty = target.bounty * self._kill_bounty_mult
            sup = ke["supplies"] + bounty
            ke["supplies"] = self._supply_cap if sup > self._supply_cap else sup
            ke["experience"] += target.bounty * self._kill_xp_frac
            ke["kills"] += 1
        if target.side in self.economy:
            self.economy[target.side]["units_lost"] += 1
        if target.kind == "unit":
            target.death_timer = 0.0
        elif target in self.entities:
            self.entities.remove(target)

    def _tick_attrition(self, delta: float) -> None:
        rate = self._attrition_rate
        if rate <= 0.0 or self.match_time < self._attrition_start:
            return
        player = self.bases[SIDE_PLAYER]
        enemy = self.bases[SIDE_ENEMY]
        player_after = player.health - player.max_health * rate * delta
        enemy_after = enemy.health - enemy.max_health * rate * delta
        if player_after <= 0.0 or enemy_after <= 0.0:
            if player.health / player.max_health <= enemy.health / enemy.max_health:
                player.health = 0.0
            else:
                enemy.health = 0.0
            return
        player.health = player_after
        enemy.health = enemy_after

    def _separate(self) -> None:
        for side in SIDES:
            lst = [e for e in self.entities if e.kind == "unit" and e.side == side and e.alive]
            n = len(lst)
            for i in range(n):
                a = lst[i]
                for j in range(i + 1, n):
                    b = lst[j]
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
        self.pending_specials.clear()

    def _check_end(self) -> None:
        if self.ended:
            return
        if self.bases[SIDE_PLAYER].health <= 0.0:
            self._end_match(SIDE_ENEMY)
            return
        if self.bases[SIDE_ENEMY].health <= 0.0:
            self._end_match(SIDE_PLAYER)
            return
        if self.match_time >= self._time_limit:
            self.ended = True
            pf = self.bases[SIDE_PLAYER].health / self.bases[SIDE_PLAYER].max_health
            ef = self.bases[SIDE_ENEMY].health / self.bases[SIDE_ENEMY].max_health
            if abs(pf - ef) < 0.02:
                self.result = "draw"
            else:
                self.result = "victory" if pf > ef else "defeat"
            self.pending_specials.clear()

    def _tick_ai(self, delta: float) -> None:
        interval = self._ai_interval
        for side in SIDES:
            if not self.ai_controlled[side]:
                continue
            self._ai_timer[side] -= delta
            if self._ai_timer[side] > 0.0:
                continue
            self._ai_timer[side] = interval
            self._ai_decide(side)

    def _ai_pressure(self, side: int) -> int:
        foe = SIDE_ENEMY if side == SIDE_PLAYER else SIDE_PLAYER
        own_x = float(
            self._bounds.get("player_base_x" if side == SIDE_PLAYER else "enemy_base_x", 92)
        )
        thresh = self.lane_width() * 0.35
        return sum(
            1
            for f in self.entities
            if f.side == foe and f.alive and f.kind != "base" and abs(f.x - own_x) < thresh
        )

    def _ai_cluster(self, side: int, radius: float) -> int:
        foe = SIDE_ENEMY if side == SIDE_PLAYER else SIDE_PLAYER
        xs = [f.x for f in self.entities if f.side == foe and f.alive and f.kind != "base"]
        best = 0
        for a in xs:
            group = sum(1 for b in xs if abs(a - b) <= radius)
            if group > best:
                best = group
        return best

    def _ai_wants_special(self, side: int, cfg: dict[str, Any]) -> bool:
        policy = str(cfg.get("special_policy", "never"))
        if policy == "never" or not self.can_use_special(side):
            return False
        if policy == "ready":
            return True
        radius = float(self.special_of(side).get("radius", 150.0))
        return self._ai_cluster(side, radius) >= 2

    def _ai_role_counts(self, side: int) -> dict[str, dict[str, int]]:
        counts: dict[str, dict[str, int]] = {"own": {}, "foe": {}}
        for f in self.entities:
            if not f.alive or f.kind != "unit":
                continue
            bucket = counts["own"] if f.side == side else counts["foe"]
            role = self.data.unit_role(f.unit_id)
            bucket[role] = bucket.get(role, 0) + 1
        return counts

    def _ai_unit_score(self, side: int, unit_id: str) -> float:
        foe = SIDE_ENEMY if side == SIDE_PLAYER else SIDE_PLAYER
        row = self.data.unit(unit_id)
        attack = str(row.get("attack_type", ""))
        armor = str(row.get("armor_class", ""))
        offence = 0.0
        defence = 0.0
        seen = 0
        for f in self.entities:
            if f.side != foe or not f.alive or f.kind != "unit":
                continue
            foe_row = self.data.unit(f.unit_id)
            offence += self.data.attack_multiplier(attack, str(foe_row.get("armor_class", "")))
            incoming = self.data.attack_multiplier(str(foe_row.get("attack_type", "")), armor)
            defence += 1.0 / max(incoming, 0.01)
            seen += 1
        if seen == 0:
            return 1.0
        score = (offence / seen) * 0.55 + (defence / seen) * 0.25
        counts = self._ai_role_counts(side)
        own = counts["own"]
        their = counts["foe"]
        role = self.data.unit_role(unit_id)
        ranged_own = own.get("ranged", 0) + own.get("siege", 0)
        front_own = own.get("melee", 0)
        if role in ("ranged", "siege") and ranged_own * 2 <= front_own:
            score += 0.30
        foe_total = sum(their.values())
        if foe_total > 0:
            foe_melee = their.get("melee", 0)
            foe_shooting = their.get("ranged", 0) + their.get("siege", 0)
            if foe_melee * 5 >= foe_total * 4 and role in ("ranged", "siege"):
                score += 0.25
            elif foe_shooting * 5 >= foe_total * 4 and role == "melee":
                score += 0.25
        return score

    def _ai_decide(self, side: int) -> None:
        if self.ended:
            return
        cfg = self._ai_cfg_cached
        if self._rng.randf() < float(cfg.get("hesitation_chance", 0.0)):
            return
        army = len(self.units_of(side))
        min_army = int(cfg.get("min_army_before_era_up", 3))
        next_cost = self._era_advance_cost(side)
        reserve = 0.0
        threatened = self._ai_pressure(side) >= 2

        if self._ai_wants_special(side, cfg):
            self.use_special(side)
            return

        if next_cost > 0.0 and not threatened:
            if (
                self.can_advance_era(side)
                and army >= min_army
                and self.supplies(side) >= next_cost * float(cfg.get("era_up_supply_ratio", 1.5))
            ):
                self.advance_era(side)
                return
            next_xp = self.era_advance_experience(side)
            if self.experience(side) >= next_xp and army >= min_army:
                reserve = next_cost

        turret_timer = float(cfg.get("turret_after_seconds", 120.0))
        defensive_timer = float(cfg.get("defensive_turret_seconds", 9999.0))
        wants_turret = self.match_time > turret_timer
        if not wants_turret and self._ai_pressure(side) >= 2:
            wants_turret = self.match_time > defensive_timer
        if wants_turret:
            max_turrets = int(cfg.get("max_turrets", 2))
            if len(self.turrets_of(side)) < max_turrets and self.can_buy_turret(side):
                if self.supplies(side) - reserve >= float(self.turret_row(side).get("cost", 0)) * 1.6:
                    self.buy_turret(side)
                    return

        counter_aware = bool(cfg.get("counter_aware", False))
        best_id = ""
        best_score = -1.0
        for unit_id in self.data.roster(self.era_index(side)):
            row = self.data.unit(unit_id)
            if self.supplies(side) - reserve < float(row.get("cost", 0)):
                continue
            if not self.can_train(side, unit_id):
                continue
            if not counter_aware:
                best_id = unit_id
                break
            score = self._ai_unit_score(side, unit_id) + float(row.get("cost", 0)) * 0.0001
            if score > best_score:
                best_score = score
                best_id = unit_id
        if best_id:
            self.train_unit(side, best_id)

    def state_lines(self) -> list[str]:
        lines = [
            f"time={self.match_time:.4f} ended={'true' if self.ended else 'false'} "
            f"result={self.result} paused={'true' if self.paused else 'false'}"
        ]
        for side in SIDES:
            e = self.economy[side]
            lines.append(
                f"side={side} era={self.era_index(side)} supplies={self.supplies(side):.4f} "
                f"xp={self.experience(side):.4f} upgrades={int(e['base_upgrades'])} "
                f"turrets_bought={int(e['turrets_bought'])} trained={int(e['units_trained'])} "
                f"lost={int(e['units_lost'])} kills={int(e['kills'])} "
                f"damage={float(e['damage_dealt']):.4f} cooldown={float(e['special_cooldown']):.4f} "
                f"specials={int(e['specials_fired'])}"
            )
        for side in SIDES:
            for idx, entry in enumerate(self.economy[side]["queue"]):
                lines.append(
                    f"queue side={side} index={idx} unit={entry['unit_id']} "
                    f"elapsed={float(entry['elapsed']):.4f} total={float(entry['build_seconds']):.4f}"
                )
        for f in self.entities:
            lines.append(
                f"entity uid={f.uid} kind={f.kind} unit={f.unit_id} side={f.side} "
                f"x={f.x:.4f} hp={f.health:.4f} max_hp={f.max_health:.4f} cd={f.cooldown:.4f} "
                f"state={f.state} alive={'true' if f.alive else 'false'}"
            )
        for p in self.projectiles:
            target = p["target"]
            lines.append(
                f"projectile side={int(p['side'])} x={float(p['x']):.4f} "
                f"damage={float(p['damage']):.4f} target_uid={target.uid if target is not None else -1}"
            )
        return lines

    def state_fingerprint(self) -> str:
        return hashlib.sha256("\n".join(self.state_lines()).encode("utf-8")).hexdigest()


def run_golden_match(data: GameDataSim) -> dict[str, Any]:
    scenario = json.loads((DATA / "golden_match_scenario.json").read_text(encoding="utf-8"))
    golden = json.loads((ROOT / "docs" / "GOLDEN_MATCH.json").read_text(encoding="utf-8"))
    dt = float(scenario["step_seconds"])
    by_step: dict[int, list[dict[str, Any]]] = {}
    for entry in scenario["actions"]:
        by_step.setdefault(int(entry["step"]), []).append(entry)
    battle = BattleSim(data, {"seed": int(scenario["seed"]), "player_ai": False, "enemy_ai": False})
    trace = hashlib.sha256()
    for step_idx in range(int(scenario["steps"])):
        for entry in by_step.get(step_idx, []):
            side = SIDE_PLAYER if entry["side"] == "player" else SIDE_ENEMY
            act = entry["action"]
            rec: dict[str, Any] = {
                "action": act,
                "ok": False,
                "side": entry["side"],
                "step": int(entry["step"]),
            }
            if act == "train":
                rec["unit"] = str(entry["unit"])
                rec["ok"] = battle.train_unit(side, rec["unit"])
            elif act == "advance_era":
                rec["ok"] = battle.advance_era(side)
            elif act == "upgrade_base":
                rec["ok"] = battle.upgrade_base(side)
            elif act == "buy_turret":
                rec["ok"] = battle.buy_turret(side)
            rec["era_after"] = battle.era_index(side)
            rec_json = json.dumps(rec, sort_keys=True, separators=(",", ":"))
            trace.update(f"action {rec_json}\n".encode("utf-8"))
        trace.update((f"step={step_idx}\n" + "\n".join(battle.state_lines()) + "\n").encode("utf-8"))
        battle.step(dt)
    final_fp = battle.state_fingerprint()
    trace.update(("final\n" + "\n".join(battle.state_lines()) + "\n").encode("utf-8"))
    full_fp = trace.hexdigest()
    return {
        "full_match": full_fp == golden["fingerprint"],
        "final_match": final_fp == golden["final_state_fingerprint"],
        "full_fp": full_fp,
        "golden_full_fp": golden["fingerprint"],
    }


def play_player_match(data: GameDataSim, tier_id: str, seed_value: int, policy: str) -> dict[str, Any]:
    """Play a deterministic match matching difficulty.gd (`basic`, `spam`) or `saving`."""
    battle = BattleSim(
        data,
        {"seed": seed_value, "player_ai": False, "enemy_ai": True, "difficulty": tier_id},
    )
    timer = 0.0
    steps = 0
    limit = float(data.balance["match"]["time_limit_seconds"]) + 30.0
    while not battle.ended and steps * DT < limit:
        battle.step(DT)
        steps += 1
        timer -= DT
        if timer > 0.0:
            continue
        timer = PLAYER_INTERVAL
        if battle.ended:
            break
        if policy == "spam":
            roster = data.roster(battle.era_index(SIDE_PLAYER))
            if roster and battle.can_train(SIDE_PLAYER, roster[0]):
                battle.train_unit(SIDE_PLAYER, roster[0])
            continue
        if policy == "saving":
            if battle.can_advance_era(SIDE_PLAYER):
                battle.advance_era(SIDE_PLAYER)
                continue
            reserve = 0.0
            next_cost = battle._era_advance_cost(SIDE_PLAYER)
            next_xp = battle.era_advance_experience(SIDE_PLAYER)
            if (
                next_cost > 0.0
                and battle.experience(SIDE_PLAYER) >= next_xp
                and len(battle.units_of(SIDE_PLAYER)) >= 3
            ):
                reserve = next_cost
            if battle.can_use_special(SIDE_PLAYER) and (
                battle.supplies(SIDE_PLAYER) - reserve
                >= float(battle.special_of(SIDE_PLAYER).get("cost", 0.0))
            ):
                battle.use_special(SIDE_PLAYER)
            for uid in data.roster(battle.era_index(SIDE_PLAYER)):
                if (
                    battle.supplies(SIDE_PLAYER) - reserve >= float(data.unit(uid)["cost"])
                    and battle.can_train(SIDE_PLAYER, uid)
                ):
                    battle.train_unit(SIDE_PLAYER, uid)
                    break
            continue
        # basic (identical to game/tests/difficulty.gd)
        if battle.can_use_special(SIDE_PLAYER):
            battle.use_special(SIDE_PLAYER)
        if battle.can_advance_era(SIDE_PLAYER):
            battle.advance_era(SIDE_PLAYER)
            continue
        for uid in data.roster(battle.era_index(SIDE_PLAYER)):
            if battle.can_train(SIDE_PLAYER, uid):
                battle.train_unit(SIDE_PLAYER, uid)
                break
    return {
        "tier": tier_id,
        "policy": policy,
        "seed": seed_value,
        "result": battle.result,
        "ended": battle.ended,
        "seconds": round(steps * DT, 2),
        "player_base": round(battle.bases[SIDE_PLAYER].health),
        "enemy_base": round(battle.bases[SIDE_ENEMY].health),
        "on_base": battle.bases[SIDE_PLAYER].health <= 0.0 or battle.bases[SIDE_ENEMY].health <= 0.0,
        "player_era": battle.era_index(SIDE_PLAYER),
        "enemy_era": battle.era_index(SIDE_ENEMY),
        "player_era1_at": round(battle.era_reached_at[SIDE_PLAYER].get(1, -1.0), 1),
        "enemy_era1_at": round(battle.era_reached_at[SIDE_ENEMY].get(1, -1.0), 1),
        "player_lost": int(battle.economy[SIDE_PLAYER]["units_lost"]),
        "enemy_lost": int(battle.economy[SIDE_ENEMY]["units_lost"]),
    }


def play_ai_mirror(data: GameDataSim, seed_value: int) -> dict[str, Any]:
    """Play an AI-vs-AI mirror on the default tier matching match_sim.gd."""
    battle = BattleSim(data, {"seed": seed_value, "player_ai": True, "enemy_ai": True})
    limit = float(data.balance["match"]["time_limit_seconds"])
    max_steps = int((limit + 120.0) * 60.0)
    guard = 0
    while not battle.ended and guard < max_steps:
        battle.step(DT)
        guard += 1
    return {
        "seed": seed_value,
        "result": battle.result,
        "ended": battle.ended,
        "seconds": round(battle.match_time, 2),
        "on_base": battle.bases[SIDE_PLAYER].health <= 0.0 or battle.bases[SIDE_ENEMY].health <= 0.0,
        "at_limit": battle.match_time >= limit,
        "player_era": battle.era_index(SIDE_PLAYER),
        "enemy_era": battle.era_index(SIDE_ENEMY),
        "player_era1_at": round(battle.era_reached_at[SIDE_PLAYER].get(1, -1.0), 1),
        "enemy_era1_at": round(battle.era_reached_at[SIDE_ENEMY].get(1, -1.0), 1),
    }


def main() -> int:
    failures: list[str] = []
    checks = 0

    def check(condition: bool, label: str, detail: str = "") -> None:
        nonlocal checks
        checks += 1
        if condition:
            print(f"ok    {label}" + (f"  ({detail})" if detail else ""))
        else:
            failures.append(label if not detail else f"{label} ({detail})")
            print(f"FAIL  {label}  {detail}")

    data = GameDataSim()
    bal = data.balance
    match_cfg = bal.get("match", {})
    attr_cfg = match_cfg.get("attrition", {})
    default_tier_id = data.difficulty_default()

    # 1. Centralized pacing config checks
    check(
        "10-15" in str(match_cfg.get("_about", "")),
        "balance.json match._about documents the 10-15 minute pacing target",
    )
    time_limit = float(match_cfg.get("time_limit_seconds", 0))
    attr_start = float(attr_cfg.get("starts_after_seconds", 0))
    check(
        time_limit > PACING_MAX_SECONDS,
        "time_limit_seconds exceeds the 15-minute pacing ceiling",
        f"{time_limit:.0f}s",
    )
    check(
        PACING_MIN_SECONDS <= attr_start <= PACING_MAX_SECONDS,
        "attrition starts inside the 10-15 minute band",
        f"{attr_start:.0f}s",
    )
    check(default_tier_id == "veteran", "default difficulty tier is veteran", default_tier_id)

    # Ladder monotonicity check matching difficulty.gd
    tiers = data.difficulty_tiers()
    monotone = True
    prev: tuple[float, float, float, int, int] | None = None
    for tier in tiers:
        cur = (
            float(tier.get("hesitation_chance", 0.0)),
            float(tier.get("think_interval_seconds", 0.0)),
            float(tier.get("income_scale", 1.0)),
            int(tier.get("max_turrets", 0)),
            int(tier.get("min_army_before_era_up", 0)),
        )
        if prev is not None and (
            cur[0] > prev[0]
            or cur[1] > prev[1]
            or cur[2] < prev[2]
            or cur[3] < prev[3]
            or cur[4] > prev[4]
        ):
            monotone = False
        prev = cur
    check(monotone, "difficulty ladder remains strictly monotone")

    # 2. Golden match fidelity check (REQ-G01, REQ-G08)
    golden = run_golden_match(data)
    check(
        golden["full_match"],
        "REQ-G08 full 3600-step trajectory matches docs/GOLDEN_MATCH.json",
        golden["full_fp"][:12],
    )
    check(
        golden["final_match"],
        "REQ-G08 final state matches docs/GOLDEN_MATCH.json",
    )

    # 3. Splash XP guard (opencode_probe.gd XP-01)
    xp_probe = BattleSim(data, {"seed": 4242, "player_ai": False, "enemy_ai": False})
    xp_probe.spawn_unit_at(SIDE_PLAYER, "arcane_alchemist", 400.0)
    primary = xp_probe.spawn_unit_at(SIDE_ENEMY, "mythic_hoplite", 480.0)
    secondary = xp_probe.spawn_unit_at(SIDE_ENEMY, "mythic_hoplite", 500.0)
    secondary.health = 10.0
    before_xp = xp_probe.experience(SIDE_PLAYER)
    xp_probe._apply_damage(SIDE_PLAYER, primary, 100.0, 55.0)
    gained_xp = xp_probe.experience(SIDE_PLAYER) - before_xp
    check(gained_xp <= 63.4, "XP-01 splash XP stays within opencode_probe bound", f"{gained_xp:.1f} <= 63.4")

    # 4. Completion guards (match_sim.gd & opencode_acceptance.gd < 620s)
    passive = BattleSim(data, {"seed": 12345, "player_ai": False, "enemy_ai": True})
    guard = 0
    while not passive.ended and guard < int(COMPLETION_GUARD_SECONDS * 60):
        passive.step(DT)
        guard += 1
    check(
        passive.ended and passive.result == "defeat",
        "AI defeats passive player inside 620s guard",
        f"{passive.match_time:.1f}s ({passive.result})",
    )

    ai800 = BattleSim(data, {"seed": 12345, "player_ai": True, "enemy_ai": True})
    ai800.economy[SIDE_PLAYER]["supplies"] = 800.0
    guard = 0
    while not ai800.ended and guard < int(COMPLETION_GUARD_SECONDS * 60):
        ai800.step(DT)
        guard += 1
    check(
        ai800.ended,
        "AI-vs-AI with 800 starting supplies finishes inside 620s guard",
        f"{ai800.match_time:.1f}s ({ai800.result})",
    )

    # 5. Default-tier pacing: AI-vs-AI mirror (match_sim.gd seeds 1..5)
    ai_rows = [play_ai_mirror(data, s) for s in (1, 2, 3, 4, 5)]
    ai_secs = [r["seconds"] for r in ai_rows]
    check(
        all(r["ended"] and r["on_base"] and not r["at_limit"] and r["result"] != "draw" for r in ai_rows),
        "default AI-vs-AI mirror seeds 1..5 all end on a destroyed base before time limit",
        str(ai_secs),
    )
    check(
        all(PACING_MIN_SECONDS <= r["seconds"] <= PACING_MAX_SECONDS for r in ai_rows),
        "default AI-vs-AI mirror seeds 1..5 all finish in 10-15 min (600-900s)",
        f"{min(ai_secs):.1f}s - {max(ai_secs):.1f}s",
    )
    check(
        all(r["player_era"] >= 1 and r["enemy_era"] >= 1 for r in ai_rows),
        "default AI-vs-AI mirror seeds 1..5 both reach Era 1 partway through",
        f"p1={[r['player_era1_at'] for r in ai_rows]}, e1={[r['enemy_era1_at'] for r in ai_rows]}",
    )

    # 6. Default-tier pacing: difficulty.gd basic player (seeds 11, 23, 37)
    vet_basic = [play_player_match(data, default_tier_id, s, "basic") for s in (11, 23, 37)]
    vb_secs = [r["seconds"] for r in vet_basic]
    check(
        all(r["ended"] and r["on_base"] for r in vet_basic),
        "default-tier basic matches (seeds 11, 23, 37) end on a destroyed base",
        str(vb_secs),
    )
    check(
        all(PACING_MIN_SECONDS <= r["seconds"] <= PACING_MAX_SECONDS for r in vet_basic),
        "default-tier basic matches (seeds 11, 23, 37) finish in 10-15 min (600-900s)",
        f"{min(vb_secs):.1f}s - {max(vb_secs):.1f}s",
    )
    check(
        all(max(r["player_era"], r["enemy_era"]) >= 1 for r in vet_basic),
        "default-tier basic matches reach Era 1 partway through",
        f"enemy_era1_at={[r['enemy_era1_at'] for r in vet_basic]}",
    )
    check(
        all(min(r["player_lost"], r["enemy_lost"]) >= FUN_MINIMUM_LOSSES for r in vet_basic),
        "default-tier basic matches have active combat on both sides",
        str([(r["player_lost"], r["enemy_lost"]) for r in vet_basic]),
    )

    # 7. Default-tier pacing: era-saving player (seeds 11, 23, 37)
    vet_saving = [play_player_match(data, default_tier_id, s, "saving") for s in (11, 23, 37)]
    vs_secs = [r["seconds"] for r in vet_saving]
    check(
        all(r["ended"] and r["on_base"] for r in vet_saving),
        "default-tier era-saving matches end on a destroyed base",
        str(vs_secs),
    )
    check(
        all(PACING_MIN_SECONDS <= r["seconds"] <= PACING_MAX_SECONDS for r in vet_saving),
        "default-tier era-saving matches finish in 10-15 min (600-900s)",
        f"{min(vs_secs):.1f}s - {max(vs_secs):.1f}s",
    )
    check(
        all(r["player_era"] >= 1 and r["enemy_era"] >= 1 for r in vet_saving),
        "default-tier era-saving matches reach Era 1 on both sides partway through",
        f"p1={[r['player_era1_at'] for r in vet_saving]}, e1={[r['enemy_era1_at'] for r in vet_saving]}",
    )

    # 8. Difficulty ladder progression checks (difficulty.gd)
    init_rows = [play_player_match(data, "initiate", s, "basic") for s in (11, 23, 37)]
    gm_basic = [play_player_match(data, "grandmaster", s, "basic") for s in (11, 23, 37)]
    gm_spam = [play_player_match(data, "grandmaster", s, "spam") for s in (11, 23, 37)]
    tac_spam = [play_player_match(data, "tactician", s, "spam") for s in (11, 23, 37)]

    check(
        all(r["result"] == "victory" for r in init_rows),
        "REQ-G04 Initiate is beatable by basic play",
        f"{sum(r['result'] == 'victory' for r in init_rows)} of 3",
    )
    check(
        all(r["result"] != "victory" for r in gm_basic),
        "REQ-G04 Grandmaster is not beaten by basic play",
        f"{sum(r['result'] == 'victory' for r in gm_basic)} of 3",
    )
    check(
        all(r["ended"] and r["result"] != "victory" for r in gm_spam),
        "REQ-G04 one-role spam does not beat Grandmaster",
        f"{sum(r['result'] == 'victory' for r in gm_spam)} of 3",
    )
    check(
        all(r["ended"] and r["result"] != "victory" for r in tac_spam),
        "REQ-G04 one-role spam does not beat Tactician",
        f"{sum(r['result'] == 'victory' for r in tac_spam)} of 3",
    )

    summary = {
        "suite": "pacing",
        "checks": checks,
        "failures": len(failures),
        "failed": failures,
        "status": "PASS" if not failures else "FAIL",
        "timings": {
            "ai_vs_ai_seconds": ai_secs,
            "veteran_basic_seconds": vb_secs,
            "veteran_saving_seconds": vs_secs,
            "passive_seconds": round(passive.match_time, 2),
            "ai_vs_ai_800_seconds": round(ai800.match_time, 2),
        },
    }
    print(json.dumps(summary))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
