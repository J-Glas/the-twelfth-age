// Port of tests/soak_perf.py SimBattle at PR branch b49afef (gate applied).
// Expects PyRandom in scope.

const SIDE_PLAYER = 0;
const SIDE_ENEMY = 1;
const SIDES = [SIDE_PLAYER, SIDE_ENEMY];
const PLAYER_ACTION_INTERVAL = 0.75;

class Fighter {
  kind: string; uid: number; unit_id: string; side: number; x: number; radius: number;
  health: number; max_health: number; damage: number; attack_range: number;
  attack_interval: number; move_speed: number; projectile: boolean; projectile_speed: number;
  splash_radius: number; attack_type: string; armor_class: string; bounty: number;
  movable: boolean; slot = -1; alive = true; cooldown = 0.0; hurt_timer = 0.0; death_timer = 0.0;
  constructor(init: any) { Object.assign(this, init); }
}
class Projectile {
  side: number; x: number; speed: number; damage: number; splash: number; attack_type: string; target: any;
  constructor(init: any) { Object.assign(this, init); }
}
class PendingSpecial {
  side: number; timer: number; row: any; positions: number[];
  constructor(init: any) { Object.assign(this, init); }
}

class SimBattle {
  tables: any; seed: number; difficulty_override = ""; player_ai = false;
  rng: PyRandom; fx_rng: PyRandom;
  balance: any; bounds: any; eras: any; units_by_id: any; structures_by_id: any;
  specials_by_id: any; combat_mults: any; difficulty_id = ""; tier: any; ai_cfg: any;
  entities: Fighter[] = []; bases: any = {}; economy: any = {}; projectiles: Projectile[] = [];
  pending_specials: PendingSpecial[] = []; fading_trails: any[] = []; effects: any[] = [];
  floating: any[] = []; footstep_at: any = {}; smoke_at: any = {};
  ai_timer: any = {}; ai_controlled: any = {};
  match_time = 0.0; ended = false; result = ""; next_uid = 1;
  fx_window_start = 0.0; fx_window_count = 0; fx_spawns = 0;

  constructor(tables: any, seed: number, difficulty_override = "", player_ai = false) {
    this.tables = tables; this.seed = seed;
    this.difficulty_override = difficulty_override; this.player_ai = player_ai;
    this.balance = tables.balance;
    this.bounds = this.balance.battlefield || {};
    this.eras = tables.ages.eras || [];
    this.units_by_id = {}; for (const r of tables.units.units || []) this.units_by_id[r.id] = r;
    this.structures_by_id = {}; for (const r of tables.structures.structures || []) this.structures_by_id[r.id] = r;
    this.specials_by_id = {}; for (const r of tables.specials.specials || []) this.specials_by_id[r.id] = r;
    this.combat_mults = (this.balance.combat || {}).multipliers || {};
    this._resolve_difficulty(this.difficulty_override);
    this.ai_cfg = Object.assign({}, this.balance.ai || {});
    Object.assign(this.ai_cfg, this.tier);
    this.reset(seed);
  }

  _resolve_difficulty(requested: string) {
    const diff = this.balance.difficulty || {};
    const tiers: any = {}; for (const t of diff.tiers || []) tiers[t.id] = t;
    let chosen = requested in tiers ? requested : (diff.default || "soldier");
    if (!(chosen in tiers) && Object.keys(tiers).length) chosen = Object.keys(tiers)[0];
    this.difficulty_id = chosen;
    this.tier = tiers[chosen] || {};
  }

  reset(seed: number) {
    this.seed = seed;
    this.rng = new PyRandom(seed);
    this.fx_rng = new PyRandom(seed ^ 0x5EEDF00D);
    this.entities = []; this.bases = {}; this.economy = {}; this.projectiles = [];
    this.pending_specials = []; this.fading_trails = []; this.effects = []; this.floating = [];
    this.footstep_at = {}; this.smoke_at = {};
    this.match_time = 0.0; this.ended = false; this.result = ""; this.next_uid = 1;
    this.fx_window_start = 0.0; this.fx_window_count = 0; this.fx_spawns = 0;
    this.ai_timer = { [SIDE_PLAYER]: 0.0, [SIDE_ENEMY]: 0.0 };
    this.ai_controlled = { [SIDE_PLAYER]: this.player_ai, [SIDE_ENEMY]: true };
    const start_era = parseInt(this.balance.match?.starting_era ?? 0);
    const start_supplies = parseFloat(this.balance.economy?.starting_supplies ?? 150);
    const match_cfg = this.balance.match || {};
    const combat_cfg = this.balance.combat || {};
    const def_atk = String(combat_cfg.default_attack_type ?? "neutral");
    const def_arm = String(combat_cfg.default_armor_class ?? "neutral");
    for (const side of SIDES) {
      this.economy[side] = {
        supplies: start_supplies, experience: 0.0,
        combat_experience: 0.0, // PR b49afef: Issue #236 gate tracking
        era: start_era, queue: [], kills: 0, units_lost: 0,
        damage_dealt: 0.0, special_cooldown: 0.0, specials_fired: 0,
      };
      const era_row = this.eras[start_era];
      const base_hp = parseFloat(era_row.base_health ?? 1500);
      const base_x = parseFloat(this.bounds[side === SIDE_PLAYER ? "player_base_x" : "enemy_base_x"] ?? (side === SIDE_PLAYER ? 120 : 2440));
      const base = new Fighter({
        kind: "base", uid: this._alloc_uid(), unit_id: "", side, x: base_x,
        radius: parseFloat(this.bounds.base_radius ?? 70),
        health: base_hp, max_health: base_hp,
        damage: parseFloat(match_cfg.base_retaliation_damage ?? 14),
        attack_range: parseFloat(match_cfg.base_retaliation_range ?? 100),
        attack_interval: parseFloat(match_cfg.base_retaliation_interval ?? 1.2),
        move_speed: 0.0, projectile: false, projectile_speed: 0.0, splash_radius: 0.0,
        attack_type: def_atk, armor_class: def_arm, bounty: 0.0, movable: false,
      });
      this.bases[side] = base;
      this.entities.push(base);
    }
  }

  _alloc_uid(): number { const u = this.next_uid; this.next_uid += 1; return u; }

  attack_multiplier(attack_type: string, armor_class: string): number {
    const combat_cfg = this.balance.combat || {};
    const atk = attack_type || String(combat_cfg.default_attack_type ?? "neutral");
    const arm = armor_class || String(combat_cfg.default_armor_class ?? "neutral");
    return parseFloat((this.combat_mults[atk] || {})[arm] ?? 1.0);
  }
  population_cap(): number { return parseInt(this.balance.match?.population_cap ?? 12); }
  units_of(side: number): Fighter[] { return this.entities.filter(f => f.side === side && f.alive && f.kind === "unit"); }
  turrets_of(side: number): Fighter[] { return this.entities.filter(f => f.side === side && f.alive && f.kind === "turret"); }
  population(side: number): number { return this.units_of(side).length + this.economy[side].queue.length; }
  era_row(side: number): any {
    const idx = parseInt(this.economy[side].era);
    return this.eras[Math.min(Math.max(idx, 0), this.eras.length - 1)];
  }
  roster(side: number): string[] { return [...(this.era_row(side).units || [])]; }
  can_train(side: number, unit_id: string): boolean {
    if (this.ended || !(unit_id in this.units_by_id)) return false;
    if (!this.roster(side).includes(unit_id)) return false;
    const row = this.units_by_id[unit_id];
    const econ = this.economy[side];
    if (econ.queue.length >= parseInt(this.balance.economy?.queue_slots ?? 5)) return false;
    if (this.population(side) >= this.population_cap()) return false;
    return parseFloat(econ.supplies) >= parseFloat(row.cost ?? 0);
  }
  train_unit(side: number, unit_id: string): boolean {
    if (!this.can_train(side, unit_id)) return false;
    const row = this.units_by_id[unit_id];
    const cost = parseFloat(row.cost ?? 0);
    this.economy[side].supplies -= cost;
    const build_s = Math.max(0.35, cost * parseFloat(this.balance.economy?.build_seconds_per_cost ?? 0.09));
    this.economy[side].queue.push({ unit_id, remaining: build_s, total: build_s, cost });
    this._spawn_fx("recruit");
    return true;
  }
  // PR b49afef: gated experience
  _gated_experience(side: number, needed: number): number {
    const econ = this.economy[side];
    const cap_fraction = parseFloat(this.balance.economy?.combat_experience_cap_fraction ?? 1.0);
    let xp = parseFloat(econ.experience);
    if (cap_fraction < 1.0) {
      xp -= Math.max(0.0, parseFloat(econ.combat_experience ?? 0.0) - cap_fraction * needed);
    }
    return xp;
  }
  can_advance_era(side: number): boolean {
    if (this.ended) return false;
    const nxt = parseInt(this.economy[side].era) + 1;
    if (nxt >= this.eras.length) return false;
    const needed = parseFloat(this.eras[nxt].advance_experience ?? 0);
    return this._gated_experience(side, needed) >= needed;
  }
  advance_era(side: number): boolean {
    if (!this.can_advance_era(side)) return false;
    const nxt = parseInt(this.economy[side].era) + 1;
    this.economy[side].era = nxt;
    for (const entity of [...this.entities]) {
      if (entity.kind !== "unit" || !entity.alive) continue;
      const row = this.units_by_id[entity.unit_id] || {};
      if (parseInt(row.era_index ?? nxt) < nxt) {
        entity.alive = false; entity.health = 0.0;
        this.economy[entity.side].units_lost = parseInt(this.economy[entity.side].units_lost ?? 0) + 1;
        this.entities.splice(this.entities.indexOf(entity), 1);
      }
    }
    for (const other of [0, 1]) {
      const kept: any[] = [];
      for (const order of this.economy[other].queue) {
        const orow = this.units_by_id[String(order.unit_id)] || {};
        if (parseInt(orow.era_index ?? -1) < nxt) {
          this.economy[other].supplies = parseFloat(this.economy[other].supplies) + parseFloat(order.cost ?? 0);
        } else kept.push(order);
      }
      this.economy[other].queue = kept;
    }
    const era = this.eras[nxt];
    const base = this.bases[side];
    const new_max = parseFloat(era.base_health ?? base.max_health);
    const heal_frac = parseFloat(this.balance.base?.era_advance_heal_fraction ?? 0.0);
    const delta_max = Math.max(0.0, new_max - base.max_health);
    base.max_health = new_max;
    base.health = Math.min(new_max, base.health + delta_max + (new_max - base.health) * heal_frac);
    this._spawn_fx("recruit");
    return true;
  }
  special_of(side: number): any {
    const sid = String(this.era_row(side).special ?? "");
    return this.specials_by_id[sid] || {};
  }
  can_use_special(side: number): boolean {
    if (this.ended) return false;
    const row = this.special_of(side);
    if (!row || !Object.keys(row).length) return false;
    const econ = this.economy[side];
    if (parseFloat(econ.special_cooldown) > 0.0) return false;
    return parseFloat(econ.supplies) >= parseFloat(row.cost ?? 0);
  }
  use_special(side: number): boolean {
    if (!this.can_use_special(side)) return false;
    const row = this.special_of(side);
    this.economy[side].supplies -= parseFloat(row.cost ?? 0);
    this.economy[side].special_cooldown = parseFloat(row.cooldown ?? 30.0);
    this.economy[side].specials_fired += 1;
    const strikes = Math.max(1, parseInt(row.strikes ?? 2));
    const width = parseFloat(this.bounds.width ?? 2560);
    const [low, high] = side === SIDE_PLAYER ? [width * 0.45, width * 0.92] : [width * 0.08, width * 0.55];
    const positions = [];
    for (let i = 0; i < strikes; i++) positions.push(this.rng.uniform(low, high));
    const special_fx = (this.balance.fx || {}).era_special || {};
    const impact_at = parseFloat(special_fx.buildup_seconds ?? 1.5) + parseFloat(special_fx.descent_seconds ?? 2.5);
    this.pending_specials.push(new PendingSpecial({ side, timer: impact_at, row, positions }));
    return true;
  }
  _resolve_special_strikes(side: number, row: any, positions: number[]) {
    const radius = parseFloat(row.radius ?? 170.0);
    const dmg = parseFloat(row.damage ?? 95.0);
    for (const pos of positions) {
      for (let i = 0; i < 3; i++) this._spawn_fx("era_special", true);
      for (const target of [...this.entities]) {
        if (target.side === side || !target.alive || target.kind === "base") continue;
        if (Math.abs(target.x - pos) <= radius + target.radius) {
          this._apply_damage(side, target, dmg, 0.0, "neutral");
        }
      }
    }
  }
  turret_row(side: number): any {
    const tid = String(this.era_row(side).turret ?? "");
    return this.structures_by_id[tid] || {};
  }
  _free_turret_slot(side: number): number {
    const max_slots = parseInt(this.bounds.turret_max_slots ?? 3);
    const used = new Set(this.turrets_of(side).map(f => f.slot));
    for (let slot = 0; slot < max_slots; slot++) if (!used.has(slot)) return slot;
    return -1;
  }
  can_buy_turret(side: number): boolean {
    if (this.ended) return false;
    const row = this.turret_row(side);
    if (!row || !Object.keys(row).length || this._free_turret_slot(side) < 0) return false;
    return parseFloat(this.economy[side].supplies) >= parseFloat(row.cost ?? 0);
  }
  buy_turret(side: number): boolean {
    if (!this.can_buy_turret(side)) return false;
    const row = this.turret_row(side);
    this.economy[side].supplies -= parseFloat(row.cost ?? 0);
    const slot = this._free_turret_slot(side);
    const base_x = this.bases[side].x;
    const offset = parseFloat((this.bounds.turret_combat_offsets ?? [44, 16, -12])[slot]);
    const x = base_x + (side === SIDE_PLAYER ? offset : -offset);
    const turret = new Fighter({
      kind: "turret", uid: this._alloc_uid(), unit_id: String(row.id ?? ""), side, x,
      radius: parseFloat(this.bounds.turret_radius ?? 30),
      health: parseFloat(row.health ?? 200), max_health: parseFloat(row.health ?? 200),
      damage: parseFloat(row.damage ?? 10), attack_range: parseFloat(row.attack_range ?? 160),
      attack_interval: parseFloat(row.attack_interval ?? 1.5),
      move_speed: 0.0, projectile: true, projectile_speed: parseFloat(row.projectile_speed ?? 420),
      splash_radius: 0.0, attack_type: String(row.attack_type ?? ""), armor_class: String(row.armor_class ?? ""),
      bounty: parseFloat(row.cost ?? 70) * 0.4, movable: false, slot,
    });
    this.entities.push(turret);
    return true;
  }
  _spawn_fx(kind: string, guaranteed = false) {
    const fx_cfg = this.balance.fx || {};
    const max_live = Math.max(1, parseInt(fx_cfg.max_live ?? 24));
    if (this.effects.length >= max_live) return;
    if (!guaranteed) {
      if (this.match_time - this.fx_window_start >= 1.0) { this.fx_window_start = this.match_time; this.fx_window_count = 0; }
      const budget = Math.max(1, parseInt(fx_cfg.max_spawns_per_second ?? 18));
      if (this.fx_window_count >= budget) return;
      this.fx_window_count += 1;
    }
    const life = Math.max(0.01, parseFloat((fx_cfg[kind] || {}).lifetime_seconds ?? 0.4));
    this.effects.push({ kind, t: 0.0, life });
    this.fx_spawns += 1;
  }
  step(delta: number) {
    if (this.ended) return;
    this.match_time += delta;
    this._tick_economy(delta);
    this._tick_queue(delta);
    this._tick_ai(delta);
    this._tick_fighters(delta);
    this._tick_projectiles(delta);
    this._tick_pending_specials(delta);
    this._tick_fading_trails(delta);
    this._tick_floating(delta);
    this._tick_effects(delta);
    this._tick_smoke();
    this._tick_attrition(delta);
    this._separate();
    this._check_end();
  }
  _gold_multiplier(): number {
    const cfg = (this.balance.match || {}).double_gold || {};
    const mult = parseFloat(cfg.multiplier ?? 1.0);
    if (mult <= 1.0 || this.match_time < parseFloat(cfg.starts_after_seconds ?? 0.0)) return 1.0;
    return mult;
  }
  _income_multiplier(side: number): number {
    if (!this.ai_controlled[side]) return 1.0;
    return parseFloat(this.tier.income_scale ?? 1.0);
  }
  _experience_multiplier(side: number): number {
    if (!this.ai_controlled[side]) return 1.0;
    return parseFloat(this.tier.experience_scale ?? this.tier.income_scale ?? 1.0);
  }
  _tick_economy(delta: number) {
    const cap = parseFloat(this.balance.economy?.supply_cap ?? 900);
    const g_mult = this._gold_multiplier();
    const passive_xp = parseFloat(this.balance.economy?.passive_experience_per_second ?? 0.0);
    for (const side of SIDES) {
      let rate = parseFloat(this.era_row(side).supply_per_second ?? 5.0);
      rate *= this._income_multiplier(side) * g_mult;
      const econ = this.economy[side];
      econ.supplies = Math.min(cap, parseFloat(econ.supplies) + rate * delta);
      if (passive_xp > 0.0) {
        econ.experience = parseFloat(econ.experience) + passive_xp * this._experience_multiplier(side) * delta;
      }
      econ.special_cooldown = Math.max(0.0, parseFloat(econ.special_cooldown) - delta);
    }
  }
  _tick_queue(delta: number) {
    for (const side of SIDES) {
      const queue = this.economy[side].queue;
      if (!queue.length) continue;
      queue[0].remaining -= delta;
      if (queue[0].remaining <= 0.0) {
        const order = queue.shift();
        this._spawn_unit(side, String(order.unit_id));
      }
    }
  }
  _spawn_unit(side: number, unit_id: string) {
    const row = this.units_by_id[unit_id];
    const spawn_x = parseFloat(this.bounds[side === SIDE_PLAYER ? "player_spawn_x" : "enemy_spawn_x"] ?? (side === SIDE_PLAYER ? 200 : 2360));
    const fighter = new Fighter({
      kind: "unit", uid: this._alloc_uid(), unit_id, side, x: spawn_x,
      radius: parseFloat(this.bounds.unit_radius ?? 40),
      health: parseFloat(row.health ?? 100), max_health: parseFloat(row.health ?? 100),
      damage: parseFloat(row.damage ?? 10), attack_range: parseFloat(row.attack_range ?? 10),
      attack_interval: parseFloat(row.attack_interval ?? 1.2), move_speed: parseFloat(row.move_speed ?? 50),
      projectile: !!row.projectile, projectile_speed: parseFloat(row.projectile_speed ?? 0),
      splash_radius: parseFloat(row.splash_radius ?? 0), attack_type: String(row.attack_type ?? ""),
      armor_class: String(row.armor_class ?? ""), bounty: parseFloat(row.bounty ?? 10), movable: true,
    });
    this.entities.push(fighter);
  }
  _tick_fighters(delta: number) {
    const finished: Fighter[] = [];
    for (const f of [...this.entities]) {
      if (f.kind === "base") {
        f.cooldown = Math.max(0.0, f.cooldown - delta);
        f.hurt_timer = Math.max(0.0, f.hurt_timer - delta);
        this._base_retaliate(f);
        continue;
      }
      if (!f.alive) {
        if (f.kind === "unit") {
          f.death_timer += delta;
          if (f.death_timer > 1.4) finished.push(f);
        }
        continue;
      }
      f.cooldown = Math.max(0.0, f.cooldown - delta);
      f.hurt_timer = Math.max(0.0, f.hurt_timer - delta);
      if (f.movable) {
        const target = this._acquire_target(f);
        if (target === null) {
          const direction = f.side === SIDE_PLAYER ? 1.0 : -1.0;
          f.x += direction * f.move_speed * delta;
          const last_step = this.footstep_at[f.uid] ?? -10.0;
          if (this.match_time - last_step >= 0.75) {
            this.footstep_at[f.uid] = this.match_time;
            this._spawn_fx("footfall");
          }
        } else if (f.cooldown <= 0.0) {
          this._fire(f, target);
        }
      } else {
        const target = this._acquire_target(f);
        if (target !== null && f.cooldown <= 0.0) this._fire(f, target);
      }
    }
    for (const f of finished) this._remove(f);
  }
  _base_retaliate(base: Fighter) {
    if (base.cooldown > 0.0) return;
    let best: Fighter | null = null;
    let best_gap = Infinity;
    for (const e of [...this.entities]) {
      if (e.kind === "base" || !e.alive || e.side === base.side) continue;
      const gap = Math.abs(e.x - base.x) - (e.radius + base.radius);
      if (gap <= base.attack_range && gap < best_gap) { best_gap = gap; best = e; }
    }
    if (best !== null) {
      base.cooldown = base.attack_interval;
      this._apply_damage(base.side, best, base.damage, 0.0, base.attack_type);
    }
  }
  _acquire_target(f: Fighter): Fighter | null {
    let best: Fighter | null = null;
    let best_gap = Infinity;
    for (const e of this.entities) {
      if (e.side === f.side || !e.alive) continue;
      const gap = Math.abs(e.x - f.x) - (e.radius + f.radius);
      if (gap <= f.attack_range && gap < best_gap) { best_gap = gap; best = e; }
    }
    return best;
  }
  _fire(attacker: Fighter, target: Fighter) {
    attacker.cooldown = attacker.attack_interval;
    if (attacker.projectile) {
      this._spawn_fx("muzzle");
      this.projectiles.push(new Projectile({
        side: attacker.side, x: attacker.x, speed: Math.max(attacker.projectile_speed, 200.0),
        damage: attacker.damage, splash: attacker.splash_radius, attack_type: attacker.attack_type, target,
      }));
    } else {
      this._spawn_fx("dust");
      this._apply_damage(attacker.side, target, attacker.damage, attacker.splash_radius, attacker.attack_type);
    }
  }
  _tick_projectiles(delta: number) {
    const done: Projectile[] = [];
    for (const p of this.projectiles) {
      if (!p.target.alive) { done.push(p); continue; }
      const direction = p.x < p.target.x ? 1.0 : -1.0;
      p.x += direction * p.speed * delta;
      if (Math.abs(p.target.x - p.x) <= 10.0 || direction * (p.x - p.target.x) > 0.0) {
        this._apply_damage(p.side, p.target, p.damage, p.splash, p.attack_type);
        done.push(p);
      }
    }
    for (const p of done) {
      this.fading_trails.push({ t: 0.0, life: 0.12 });
      const idx = this.projectiles.indexOf(p);
      if (idx >= 0) this.projectiles.splice(idx, 1);
    }
  }
  _tick_pending_specials(delta: number) {
    for (const entry of [...this.pending_specials]) {
      entry.timer -= delta;
      if (entry.timer <= 0.0) {
        this._resolve_special_strikes(entry.side, entry.row, entry.positions);
        const idx = this.pending_specials.indexOf(entry);
        if (idx >= 0) this.pending_specials.splice(idx, 1);
      }
    }
  }
  _tick_fading_trails(delta: number) {
    this.fading_trails = this.fading_trails.filter(e => { e.t += delta; return e.t < e.life; });
  }
  _tick_floating(delta: number) {
    this.floating = this.floating.filter(e => { e.t += delta; return e.t <= 0.9; });
  }
  _tick_effects(delta: number) {
    this.effects = this.effects.filter(e => { e.t += delta; return e.t < e.life; });
  }
  _tick_smoke() {
    if (this.ended) return;
    for (const side of SIDES) {
      const base = this.bases[side];
      if (base.health / Math.max(1.0, base.max_health) < 0.75) {
        if (this.match_time - (this.smoke_at[side] ?? -10.0) > 0.85) {
          this.smoke_at[side] = this.match_time;
          this._spawn_fx("smoke");
        }
      }
      for (const turret of this.turrets_of(side)) {
        if (turret.health / Math.max(1.0, turret.max_health) < 0.75) {
          const key = `turret${turret.uid}`;
          if (this.match_time - (this.smoke_at[key] ?? -10.0) > 0.85) {
            this.smoke_at[key] = this.match_time;
            this._spawn_fx("smoke");
          }
        }
      }
    }
  }
  _apply_damage(attacker_side: number, target: Fighter, amount: number, splash: number, attack_type: string) {
    if (!target.alive) return;
    const scaled = amount * this.attack_multiplier(attack_type, target.armor_class);
    const dealt = Math.min(scaled, target.health);
    target.health -= scaled;
    const xp_per_pt = parseFloat(this.balance.economy?.damage_experience_per_point ?? 0.5);
    const econ = this.economy[attacker_side];
    const dealt_xp = dealt * xp_per_pt; // PR b49afef
    econ.experience += dealt_xp;
    econ.combat_experience = parseFloat(econ.combat_experience ?? 0.0) + dealt_xp; // PR b49afef
    econ.damage_dealt += dealt;
    if (target.kind === "unit") {
      target.hurt_timer = 0.28;
      this.floating.push({ t: 0.0, kind: "dmg" });
    } else {
      target.hurt_timer = 0.12;
      this._spawn_fx("structure");
    }
    if (splash > 0.0) {
      for (const e of [...this.entities]) {
        if (e === target || !e.alive || e.side === attacker_side) continue;
        if (Math.abs(e.x - target.x) <= splash + e.radius) {
          const sec = scaled * 0.6;
          const sec_dealt = Math.min(sec, e.health);
          e.health -= sec;
          const sec_xp = sec_dealt * xp_per_pt; // PR b49afef
          econ.experience += sec_xp;
          econ.combat_experience = parseFloat(econ.combat_experience ?? 0.0) + sec_xp; // PR b49afef
          if (e.health <= 0.0) this._kill(e, attacker_side);
        }
      }
    }
    if (target.health <= 0.0) this._kill(target, attacker_side);
  }
  _kill(target: Fighter, killer_side: number) {
    if (!target.alive) return;
    target.alive = false;
    target.health = 0.0;
    if (target.kind === "base") { this._end_match(killer_side); return; }
    const econ_cfg = this.balance.economy || {};
    const bounty = target.bounty * parseFloat(econ_cfg.kill_bounty_multiplier ?? 1.0);
    const cap = parseFloat(econ_cfg.supply_cap ?? 900);
    const killer_econ = this.economy[killer_side];
    killer_econ.supplies = Math.min(cap, parseFloat(killer_econ.supplies) + bounty);
    const kill_xp = target.bounty * parseFloat(econ_cfg.kill_experience_fraction ?? 0.6);
    killer_econ.experience += kill_xp;
    killer_econ.combat_experience = parseFloat(killer_econ.combat_experience ?? 0.0) + kill_xp; // PR b49afef
    killer_econ.kills += 1;
    if (killer_side === SIDE_PLAYER && (bounty > 0 || kill_xp > 0)) {
      this.floating.push({ t: 0.0, kind: "reward" });
    }
    this.economy[target.side].units_lost += 1;
    if (target.kind === "unit") {
      this._spawn_fx("debris");
      target.death_timer = 0.0;
    } else {
      this._remove(target);
    }
  }
  _remove(f: Fighter) {
    delete this.footstep_at[f.uid];
    delete this.smoke_at[`turret${f.uid}`];
    const idx = this.entities.indexOf(f);
    if (idx >= 0) this.entities.splice(idx, 1);
  }
  _tick_attrition(delta: number) {
    const cfg = (this.balance.match || {}).attrition || {};
    const rate = parseFloat(cfg.base_decay_fraction_per_second ?? 0.0);
    if (rate <= 0.0 || this.match_time < parseFloat(cfg.starts_after_seconds ?? 0.0)) return;
    const p_base = this.bases[SIDE_PLAYER];
    const e_base = this.bases[SIDE_ENEMY];
    const p_after = p_base.health - p_base.max_health * rate * delta;
    const e_after = e_base.health - e_base.max_health * rate * delta;
    if (p_after <= 0.0 || e_after <= 0.0) {
      if (p_base.health / p_base.max_health <= e_base.health / e_base.max_health) p_base.health = 0.0;
      else e_base.health = 0.0;
      return;
    }
    p_base.health = p_after;
    e_base.health = e_after;
  }
  _separate() {
    for (const side of SIDES) {
      const units = this.units_of(side);
      const n = units.length;
      for (let i = 0; i < n; i++) {
        const a = units[i];
        for (let j = i + 1; j < n; j++) {
          const b = units[j];
          const overlap = (a.radius + b.radius) - Math.abs(a.x - b.x);
          if (overlap <= 0.0) continue;
          const push = overlap * 0.5;
          if (a.x <= b.x) { a.x -= push; b.x += push; } else { a.x += push; b.x -= push; }
        }
      }
    }
  }
  _end_match(winner_side: number) {
    if (this.ended) return;
    this.ended = true;
    this.result = winner_side === SIDE_PLAYER ? "victory" : "defeat";
    this.effects = []; this.floating = []; this.pending_specials = []; this.fading_trails = [];
  }
  _check_end() {
    if (this.ended) return;
    for (const side of SIDES) {
      if (this.bases[side].health <= 0.0) {
        this._end_match(side === SIDE_PLAYER ? SIDE_ENEMY : SIDE_PLAYER);
        return;
      }
    }
    const limit = parseFloat(this.balance.match?.time_limit_seconds ?? 1200);
    if (this.match_time >= limit) {
      this.ended = true;
      const p_frac = this.bases[SIDE_PLAYER].health / this.bases[SIDE_PLAYER].max_health;
      const e_frac = this.bases[SIDE_ENEMY].health / this.bases[SIDE_ENEMY].max_health;
      if (Math.abs(p_frac - e_frac) < 0.02) this.result = "draw";
      else this.result = p_frac > e_frac ? "victory" : "defeat";
      this.effects = []; this.floating = []; this.pending_specials = []; this.fading_trails = [];
    }
  }
  _tick_ai(delta: number) {
    const interval = parseFloat(this.ai_cfg.think_interval_seconds ?? 0.75);
    for (const side of SIDES) {
      if (!this.ai_controlled[side]) continue;
      this.ai_timer[side] -= delta;
      if (this.ai_timer[side] > 0.0) continue;
      this.ai_timer[side] = interval;
      this._ai_decide(side);
    }
  }
  _ai_pressure(side: number): number {
    const foe = side === SIDE_PLAYER ? SIDE_ENEMY : SIDE_PLAYER;
    const own_x = this.bases[side].x;
    const width = parseFloat(this.bounds.width ?? 2560);
    return this.entities.filter(f => f.side === foe && f.alive && f.kind !== "base" && Math.abs(f.x - own_x) < width * 0.35).length;
  }
  _ai_cluster(side: number, radius: number): number {
    const foe = side === SIDE_PLAYER ? SIDE_ENEMY : SIDE_PLAYER;
    const xs = this.entities.filter(f => f.side === foe && f.alive && f.kind !== "base").map(f => f.x);
    let best = 0;
    for (const a of xs) best = Math.max(best, xs.filter(b => Math.abs(a - b) <= radius).length);
    return best;
  }
  _ai_unit_score(side: number, unit_id: string): number {
    const foe = side === SIDE_PLAYER ? SIDE_ENEMY : SIDE_PLAYER;
    const row = this.units_by_id[unit_id];
    const atk = String(row.attack_type ?? "");
    const arm = String(row.armor_class ?? "");
    const foe_units = this.units_of(foe);
    if (!foe_units.length) return 1.0;
    let offence = 0.0, defence = 0.0;
    for (const f of foe_units) {
      const f_row = this.units_by_id[f.unit_id];
      offence += this.attack_multiplier(atk, String(f_row.armor_class ?? ""));
      const incoming = this.attack_multiplier(String(f_row.attack_type ?? ""), arm);
      defence += 1.0 / Math.max(incoming, 0.01);
    }
    const n = foe_units.length;
    let score = (offence / n) * 0.55 + (defence / n) * 0.25;
    const role = String(row.role ?? "");
    const own_units = this.units_of(side);
    const ranged_own = own_units.filter(f => ["ranged", "siege"].includes(this.units_by_id[f.unit_id].role)).length;
    const front_own = own_units.filter(f => this.units_by_id[f.unit_id].role === "melee").length;
    if (["ranged", "siege"].includes(role) && ranged_own * 2 <= front_own) score += 0.30;
    const foe_melee = foe_units.filter(f => this.units_by_id[f.unit_id].role === "melee").length;
    const foe_shoot = foe_units.length - foe_melee;
    if (foe_melee * 5 >= foe_units.length * 4 && ["ranged", "siege"].includes(role)) score += 0.25;
    else if (foe_shoot * 5 >= foe_units.length * 4 && role === "melee") score += 0.25;
    return score;
  }
  _ai_decide(side: number) {
    if (this.ended) return;
    if (this.rng.random() < parseFloat(this.ai_cfg.hesitation_chance ?? 0.0)) return;
    const policy = String(this.ai_cfg.special_policy ?? "never");
    if (policy !== "never" && this.can_use_special(side)) {
      if (policy === "ready" || this._ai_cluster(side, parseFloat(this.special_of(side).radius ?? 150.0)) >= 2) {
        this.use_special(side);
        return;
      }
    }
    const army = this.units_of(side).length;
    const min_army = parseInt(this.ai_cfg.min_army_before_era_up ?? 3);
    const threatened = this._ai_pressure(side) >= 2;
    if (!threatened && army >= min_army && this.can_advance_era(side)) {
      this.advance_era(side);
      return;
    }
    let wants_turret = this.match_time > parseFloat(this.ai_cfg.turret_after_seconds ?? 120.0);
    if (!wants_turret && threatened) {
      wants_turret = this.match_time > parseFloat(this.ai_cfg.defensive_turret_seconds ?? 9999.0);
    }
    if (wants_turret) {
      const max_turrets = parseInt(this.ai_cfg.max_turrets ?? 2);
      if (this.turrets_of(side).length < max_turrets && this.can_buy_turret(side)) {
        if (parseFloat(this.economy[side].supplies) >= parseFloat(this.turret_row(side).cost ?? 0) * 1.6) {
          this.buy_turret(side);
          return;
        }
      }
    }
    const counter_aware = !!this.ai_cfg.counter_aware;
    let best_id = "";
    let best_score = -1.0;
    for (const unit_id of this.roster(side)) {
      if (!this.can_train(side, unit_id)) continue;
      if (!counter_aware) {
        const cost = parseFloat(this.units_by_id[unit_id].cost ?? 0);
        if (cost > best_score) { best_score = cost; best_id = unit_id; }
        continue;
      }
      const score = this._ai_unit_score(side, unit_id) + parseFloat(this.units_by_id[unit_id].cost ?? 0) * 0.0001;
      if (score > best_score) { best_score = score; best_id = unit_id; }
    }
    if (best_id) this.train_unit(side, best_id);
  }
  drive_basic_player() {
    if (this.ended) return;
    if (this.can_use_special(SIDE_PLAYER)) this.use_special(SIDE_PLAYER);
    if (this.can_advance_era(SIDE_PLAYER)) { this.advance_era(SIDE_PLAYER); return; }
    const ordered = [...this.roster(SIDE_PLAYER)].sort((a, b) => parseFloat(this.units_by_id[b].cost ?? 0) - parseFloat(this.units_by_id[a].cost ?? 0));
    for (const uid of ordered) {
      if (this.can_train(SIDE_PLAYER, uid)) { this.train_unit(SIDE_PLAYER, uid); return; }
    }
  }
}
