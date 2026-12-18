// Port of scripts/balance_sim.py BalanceSimulation at PR branch b49afef (gate applied).
// Expects PyRandom in scope.

const DT = 1.0 / 60.0;

class BSFighter {
  uid: number; kind: string; unit_id: string; side: number; x: number; radius: number;
  health: number; max_health: number; damage: number; attack_range: number;
  attack_interval: number; move_speed: number; projectile: boolean; projectile_speed: number;
  splash_radius: number; attack_type: string; armor_class: string; preferred_target: string;
  kite_radius: number; bounty: number; alive = true; cooldown = 0.0; death_timer = 0.0; slot = -1;
  constructor(init: any) { Object.assign(this, init); }
}
class BSProjectile {
  side: number; x: number; target: BSFighter; attacker: BSFighter; speed: number; damage: number; attack_type: string; splash: number;
  constructor(init: any) { Object.assign(this, init); }
}
class BSPendingSpecial {
  side: number; row: any; positions: number[]; timer: number;
  constructor(init: any) { Object.assign(this, init); }
}
class BuildOrder {
  unit_id: string; cost: number; elapsed = 0.0; build_seconds: number;
  constructor(init: any) { Object.assign(this, init); }
}
class SideState {
  supplies: number; experience = 0.0; combat_experience = 0.0; // PR b49afef
  era_index = 0; base_upgrades = 0; turrets_bought = 0; units_trained = 0;
  queue: BuildOrder[] = []; special_cooldown = 0.0; specials_fired = 0;
  units_lost = 0; kills = 0; damage_dealt = 0.0; damage_taken = 0.0;
  trained_by_unit: any = {}; lost_by_unit: any = {}; kills_by_unit: any = {}; damage_by_unit: any = {};
  constructor(init: any) { Object.assign(this, init); }
}

class BalanceSimulation {
  data: any; seed: number; overrides: any;
  rng: PyRandom;
  starting_era: number; player_policy: string; enemy_policy: string;
  ai_controlled: any; forced_unit: string;
  time = 0.0; ended = false; result = ""; end_reason = "";
  entities: BSFighter[] = []; bases: any = {}; sides: SideState[] = [];
  projectiles: BSProjectile[] = []; pending_specials: BSPendingSpecial[] = [];
  ai_timers: any = { 0: 0.0, 1: 0.0 }; player_timer = 0.0;
  era_one_at: any; era_two_at: any; next_uid = 1;

  constructor(data: any, seed: number, opts: any = {}) {
    this.data = JSON.parse(JSON.stringify(data));
    this.overrides = opts.overrides || {};
    this.seed = seed;
    this.rng = new PyRandom(seed);
    this.starting_era = opts.starting_era ?? 0;
    this.player_policy = opts.player_policy ?? "dearest";
    this.enemy_policy = opts.enemy_policy ?? "ai";
    this.ai_controlled = { 0: !!opts.player_ai, 1: opts.enemy_ai !== undefined ? !!opts.enemy_ai : true };
    this.forced_unit = opts.forced_unit || "";
    this.era_one_at = { 0: this.starting_era >= 1 ? 0.0 : -1.0, 1: this.starting_era >= 1 ? 0.0 : -1.0 };
    this.era_two_at = { 0: this.starting_era >= 2 ? 0.0 : -1.0, 1: this.starting_era >= 2 ? 0.0 : -1.0 };
    this._setup();
  }

  _setup() {
    const balance = this.data.balance;
    const economy = balance.economy;
    const match = balance.match;
    const battlefield = balance.battlefield;
    const eras = this.data.ages.eras;
    for (const side of [0, 1]) {
      const era = eras[this.starting_era];
      this.sides.push(new SideState({
        supplies: parseFloat(economy.starting_supplies),
        era_index: this.starting_era,
      }));
      const base = new BSFighter({
        uid: this.next_uid, kind: "base", unit_id: "", side,
        x: parseFloat(battlefield[side === 0 ? "player_base_x" : "enemy_base_x"]),
        radius: parseFloat(battlefield.base_radius),
        health: parseFloat(era.base_health), max_health: parseFloat(era.base_health),
        damage: parseFloat(match.base_retaliation_damage),
        attack_range: parseFloat(match.base_retaliation_range),
        attack_interval: parseFloat(match.base_retaliation_interval),
        move_speed: 0.0, projectile: false, projectile_speed: 0.0, splash_radius: 0.0,
        attack_type: balance.combat.default_attack_type,
        armor_class: balance.combat.default_armor_class,
        preferred_target: "", kite_radius: 0.0, bounty: 0.0,
      });
      this.next_uid += 1;
      this.bases[side] = base;
      this.entities.push(base);
    }
  }

  step(delta: number = DT) {
    if (this.ended) return;
    this.time += delta;
    this._tick_economy(delta);
    this._tick_queue(delta);
    this._tick_ai(delta);
    if (this.ended) return;
    this._tick_fighters(delta);
    if (this.ended) return;
    this._tick_projectiles(delta);
    if (this.ended) return;
    this._tick_pending_specials(delta);
    if (this.ended) return;
    this._tick_attrition(delta);
    this._separate();
    this._check_end();
  }

  _tick_economy(delta: number) {
    const balance = this.data.balance;
    const cap = parseFloat(balance.economy.supply_cap);
    const double = balance.match.double_gold || {};
    let gold_multiplier = 1.0;
    if (parseFloat(double.multiplier ?? 1.0) > 1.0 && this.time >= parseFloat(double.starts_after_seconds ?? Infinity)) {
      gold_multiplier = parseFloat(double.multiplier);
    }
    const passive_xp = parseFloat(balance.economy.passive_experience_per_second ?? 0.0);
    for (const side of [0, 1]) {
      const state = this.sides[side];
      const rate = parseFloat(this.data.ages.eras[state.era_index].supply_per_second);
      state.supplies = Math.min(cap, state.supplies + rate * this._income_multiplier(side) * gold_multiplier * delta);
      if (passive_xp > 0.0) {
        state.experience += passive_xp * this._experience_multiplier(side) * delta;
      }
      state.special_cooldown = Math.max(0.0, state.special_cooldown - delta);
    }
  }
  _income_multiplier(side: number): number {
    if (!this.ai_controlled[side]) return 1.0;
    return parseFloat(this._difficulty_tier().income_scale ?? 1.0);
  }
  _experience_multiplier(side: number): number {
    if (!this.ai_controlled[side]) return 1.0;
    const tier = this._difficulty_tier();
    return parseFloat(tier.experience_scale ?? tier.income_scale ?? 1.0);
  }
  _tick_queue(delta: number) {
    for (const side of [0, 1]) {
      const queue = this.sides[side].queue;
      if (!queue.length) continue;
      const head = queue[0];
      if (parseInt(this._unit(head.unit_id).era_index ?? -1) !== this.sides[side].era_index) {
        queue.shift();
        this.sides[side].supplies += parseFloat(head.cost);
        continue;
      }
      head.elapsed += delta;
      if (head.elapsed + 1e-12 < head.build_seconds) continue;
      queue.shift();
      this.sides[side].units_trained += 1;
      this._spawn_unit(side, head.unit_id);
    }
  }
  _tick_ai(delta: number) {
    const interval = parseFloat(this.data.balance.ai.think_interval_seconds);
    for (const side of [0, 1]) {
      if (!this.ai_controlled[side]) continue;
      this.ai_timers[side] -= delta;
      if (this.ai_timers[side] > 0.0) continue;
      this.ai_timers[side] = interval;
      this._ai_decide(side);
      if (this.ended) return;
    }
  }
  _ai_decide(side: number) {
    if (this.ended) return;
    const cfg: any = Object.assign({}, this.data.balance.ai);
    Object.assign(cfg, this._difficulty_tier());
    if (this.rng.random() < parseFloat(cfg.hesitation_chance ?? 0.0)) return;
    const army = this.entities.filter(e => e.kind === "unit" && e.side === side && e.alive).length;
    const threatened = this._ai_pressure(side) >= 2;
    if (this._ai_wants_special(side, cfg)) { this._use_special(side); return; }
    if (this._ai_special_pending(side, cfg)) return;
    if (this._next_era_available(side) && !threatened
        && this._can_advance_era(side).ok
        && army >= parseInt(cfg.min_army_before_era_up ?? 3)) {
      this._advance_era(side);
      return;
    }
    const turret_timer = parseFloat(cfg.turret_after_seconds ?? 120.0);
    const defensive_timer = parseFloat(cfg.defensive_turret_seconds ?? 9999.0);
    let wants_turret = this.time > turret_timer;
    if (!wants_turret && this._ai_pressure(side) >= 2) wants_turret = this.time > defensive_timer;
    if (wants_turret) {
      const max_turrets = parseInt(cfg.max_turrets ?? 2);
      if (this._turret_count(side) < max_turrets && this._can_buy_turret(side).ok) {
        const row = this._turret_row(side);
        if (this.sides[side].supplies >= parseFloat(row.cost) * 1.6) { this._buy_turret(side); return; }
      }
    }
    let best_id = "";
    let best_score = -1.0;
    const counter_aware = !!cfg.counter_aware;
    const roster = this._roster(this.sides[side].era_index);
    for (const unit_id of roster) {
      const row = this._unit(unit_id);
      if (this.sides[side].supplies < parseFloat(row.cost)) continue;
      if (!this._can_train(side, unit_id).ok) continue;
      if (!counter_aware) { best_id = unit_id; break; }
      const score = this._ai_unit_score(side, unit_id) + parseFloat(row.cost) * 0.0001;
      if (score > best_score) { best_score = score; best_id = unit_id; }
    }
    if (best_id) this._train_unit(side, best_id);
  }
  _ai_pressure(side: number): number {
    const battlefield = this.data.balance.battlefield;
    const own_x = parseFloat(battlefield[side === 0 ? "player_base_x" : "enemy_base_x"]);
    const width = parseFloat(battlefield.width);
    return this.entities.filter(e => e.side !== side && e.alive && e.kind !== "base" && Math.abs(e.x - own_x) < width * 0.35).length;
  }
  _ai_cluster(side: number, radius: number): number {
    const xs = this.entities.filter(e => e.side !== side && e.alive && e.kind !== "base").map(e => e.x);
    let best = 0;
    for (const x of xs) best = Math.max(best, xs.filter(o => Math.abs(x - o) <= radius).length);
    return best;
  }
  _ai_wants_special(side: number, cfg: any): boolean {
    const policy = String(cfg.special_policy ?? "never");
    if (policy === "never" || !this._can_use_special(side).ok) return false;
    if (policy === "ready") return true;
    return this._ai_cluster(side, parseFloat(this._special_row(side).radius ?? 150.0)) >= 2;
  }
  _ai_special_pending(side: number, cfg: any): boolean {
    if (String(cfg.special_policy ?? "never") !== "clustered") return false;
    const row = this._special_row(side);
    if (!row || !Object.keys(row).length || this.sides[side].special_cooldown > 0.0) return false;
    if (this.sides[side].supplies >= parseFloat(row.cost ?? 0.0)) return false;
    return this._ai_cluster(side, parseFloat(row.radius ?? 150.0) * 2.0) >= 2;
  }
  _ai_unit_score(side: number, unit_id: string): number {
    const row = this._unit(unit_id);
    const attack = String(row.attack_type ?? "");
    const armor = String(row.armor_class ?? "");
    let offence = 0.0, defence = 0.0, seen = 0;
    for (const entity of this.entities) {
      if (entity.side === side || !entity.alive || entity.kind !== "unit") continue;
      const foe = this._unit(entity.unit_id);
      offence += this._attack_multiplier(attack, String(foe.armor_class ?? ""));
      const incoming = this._attack_multiplier(String(foe.attack_type ?? ""), armor);
      defence += 1.0 / Math.max(incoming, 0.01);
      seen += 1;
    }
    if (seen === 0) return 1.0;
    let score = (offence / seen) * 0.55 + (defence / seen) * 0.25;
    const own: any = {};
    for (const e of this.entities) {
      if (e.side === side && e.alive && e.kind === "unit") {
        const r = this._unit(e.unit_id).role || "";
        own[r] = (own[r] || 0) + 1;
      }
    }
    const foeC: any = {};
    for (const e of this.entities) {
      if (e.side !== side && e.alive && e.kind === "unit") {
        const r = this._unit(e.unit_id).role || "";
        foeC[r] = (foeC[r] || 0) + 1;
      }
    }
    const role = String(row.role ?? "");
    const ranged_own = (own["ranged"] || 0) + (own["siege"] || 0);
    const front_own = own["melee"] || 0;
    if (["ranged", "siege"].includes(role) && ranged_own * 2 <= front_own) score += 0.30;
    const foe_total = Object.values(foeC).reduce((a: number, b: any) => a + b, 0);
    if (foe_total > 0) {
      const foe_melee = foeC["melee"] || 0;
      const foe_shooting = (foeC["ranged"] || 0) + (foeC["siege"] || 0);
      if (foe_melee * 5 >= foe_total * 4 && ["ranged", "siege"].includes(role)) score += 0.25;
      else if (foe_shooting * 5 >= foe_total * 4 && role === "melee") score += 0.25;
    }
    return score;
  }
  _tick_fighters(delta: number) {
    const finished: BSFighter[] = [];
    for (const entity of [...this.entities]) {
      if (entity.kind === "base") {
        entity.cooldown = Math.max(0.0, entity.cooldown - delta);
        this._base_retaliate(entity);
        continue;
      }
      if (!entity.alive) {
        if (entity.kind === "unit") {
          entity.death_timer += delta;
          if (entity.death_timer > 1.4) finished.push(entity);
        }
        continue;
      }
      entity.cooldown = Math.max(0.0, entity.cooldown - delta);
      if (entity.kind === "unit") this._unit_think(entity, delta);
      else this._turret_think(entity);
      if (this.ended) return;
    }
    for (const entity of finished) {
      const idx = this.entities.indexOf(entity);
      if (idx >= 0) this.entities.splice(idx, 1);
    }
  }
  _unit_think(entity: BSFighter, delta: number) {
    const target = this._acquire_target(entity);
    const threat = this._kite_threat(entity);
    if (threat !== null) {
      const direction = threat.x > entity.x ? -1.0 : 1.0;
      this._move(entity, delta, direction);
    } else if (target === null) {
      this._move(entity, delta);
      return;
    }
    if (target !== null && entity.cooldown <= 0.0) this._fire(entity, target);
  }
  _turret_think(entity: BSFighter) {
    const target = this._acquire_target(entity);
    if (target !== null && entity.cooldown <= 0.0) this._fire(entity, target);
  }
  _base_retaliate(base: BSFighter) {
    if (base.cooldown > 0.0) return;
    let best: BSFighter | null = null;
    let best_gap = Infinity;
    for (const entity of this.entities) {
      if (entity.kind === "base" || !entity.alive || entity.side === base.side) continue;
      const gap = Math.abs(entity.x - base.x) - (entity.radius + base.radius);
      if (gap <= base.attack_range && gap < best_gap) { best = entity; best_gap = gap; }
    }
    if (best !== null) {
      base.cooldown = base.attack_interval;
      this._apply_damage(base.side, best, base.damage, 0.0, base.attack_type);
    }
  }
  _move(entity: BSFighter, delta: number, direction = 0.0) {
    if (direction === 0.0) direction = entity.side === 0 ? 1.0 : -1.0;
    entity.x += direction * entity.move_speed * delta;
    const width = parseFloat(this.data.balance.battlefield.width);
    entity.x = Math.min(Math.max(entity.x, 50.0), width - 50.0);
  }
  _kite_threat(entity: BSFighter): BSFighter | null {
    if (entity.kite_radius <= 0.0) return null;
    let threat: BSFighter | null = null;
    let best_gap = Infinity;
    for (const other of this.entities) {
      if (!other.alive || other.side === entity.side) continue;
      const gap = Math.abs(other.x - entity.x) - (other.radius + entity.radius);
      if (gap <= entity.kite_radius && gap < best_gap) { threat = other; best_gap = gap; }
    }
    return threat;
  }
  _acquire_target(entity: BSFighter): BSFighter | null {
    let best: BSFighter | null = null;
    let best_score = Infinity;
    const preference_bonus = parseFloat(this.data.balance.combat.target_preference_bonus);
    for (const other of this.entities) {
      if (!other.alive || other.side === entity.side) continue;
      const gap = Math.abs(other.x - entity.x) - (other.radius + entity.radius);
      if (gap > entity.attack_range) continue;
      let weight = other.kind === "base" ? 0.0 : -1.0;
      if (other.kind !== "base" && entity.preferred_target && other.armor_class === entity.preferred_target) {
        weight -= preference_bonus;
        if (other.health < other.max_health) weight -= preference_bonus;
      }
      const score = gap + weight;
      if (score < best_score) { best = other; best_score = score; }
    }
    return best;
  }
  _fire(attacker: BSFighter, target: BSFighter) {
    attacker.cooldown = attacker.attack_interval;
    if (attacker.projectile) {
      this.projectiles.push(new BSProjectile({
        side: attacker.side, x: attacker.x, target, attacker,
        speed: attacker.projectile_speed, damage: attacker.damage,
        attack_type: attacker.attack_type, splash: attacker.splash_radius,
      }));
    } else {
      this._apply_damage(attacker.side, target, attacker.damage, 0.0, attacker.attack_type, attacker);
    }
  }
  _tick_projectiles(delta: number) {
    const done: BSProjectile[] = [];
    for (const projectile of this.projectiles) {
      const target = projectile.target;
      if (!target.alive) { done.push(projectile); continue; }
      const direction = projectile.x < target.x ? 1.0 : -1.0;
      projectile.x += direction * projectile.speed * delta;
      if (Math.abs(target.x - projectile.x) <= 10.0 || direction * (projectile.x - target.x) > 0.0) {
        this._apply_damage(projectile.side, target, projectile.damage, projectile.splash, projectile.attack_type, projectile.attacker);
        done.push(projectile);
        if (this.ended) break;
      }
    }
    for (const projectile of done) {
      const idx = this.projectiles.indexOf(projectile);
      if (idx >= 0) this.projectiles.splice(idx, 1);
    }
  }
  _tick_pending_specials(delta: number) {
    for (const pending of [...this.pending_specials]) {
      pending.timer -= delta;
      if (pending.timer > 0.0) continue;
      this._resolve_special(pending.side, pending.row, pending.positions);
      const idx = this.pending_specials.indexOf(pending);
      if (idx >= 0) this.pending_specials.splice(idx, 1);
      if (this.ended) return;
    }
  }
  _apply_damage(attacker_side: number, target: BSFighter, amount: number, splash = 0.0, attack_type = "", attacker: BSFighter | null = null) {
    if (!target.alive || target.kind === "turret") return;
    const scaled = amount * this._attack_multiplier(attack_type, target.armor_class);
    const dealt = Math.min(scaled, target.health);
    target.health -= scaled;
    const state = this.sides[attacker_side];
    const dealt_xp = dealt * parseFloat(this.data.balance.economy.damage_experience_per_point); // PR b49afef
    state.experience += dealt_xp;
    state.combat_experience += dealt_xp; // PR b49afef
    state.damage_dealt += dealt;
    this.sides[target.side].damage_taken += dealt;
    if (attacker !== null && attacker.kind === "unit") {
      state.damage_by_unit[attacker.unit_id] = (state.damage_by_unit[attacker.unit_id] || 0) + dealt;
    }
    if (splash > 0.0) {
      for (const other of [...this.entities]) {
        if (other === target || !other.alive || other.side === attacker_side || other.kind === "turret") continue;
        if (Math.abs(other.x - target.x) <= splash + other.radius) {
          const secondary = scaled * 0.6;
          const secondary_dealt = Math.min(secondary, other.health);
          other.health -= secondary;
          const secondary_xp = secondary_dealt * parseFloat(this.data.balance.economy.damage_experience_per_point); // PR b49afef
          state.experience += secondary_xp;
          state.combat_experience += secondary_xp; // PR b49afef
          state.damage_dealt += secondary_dealt;
          this.sides[other.side].damage_taken += secondary_dealt;
          if (attacker !== null && attacker.kind === "unit") {
            state.damage_by_unit[attacker.unit_id] = (state.damage_by_unit[attacker.unit_id] || 0) + secondary_dealt;
          }
          if (other.health <= 0.0) {
            this._kill(other, attacker_side, attacker);
            if (this.ended) return;
          }
        }
      }
    }
    if (target.health <= 0.0) this._kill(target, attacker_side, attacker);
  }
  _kill(target: BSFighter, killer_side: number, attacker: BSFighter | null = null) {
    if (!target.alive) return;
    target.alive = false;
    target.health = 0.0;
    if (target.kind === "base") { this._end_match(killer_side, "base_destroyed"); return; }
    const state = this.sides[killer_side];
    const bounty = target.bounty * parseFloat(this.data.balance.economy.kill_bounty_multiplier);
    const cap = parseFloat(this.data.balance.economy.supply_cap);
    state.supplies = Math.min(cap, state.supplies + bounty);
    const kill_xp = target.bounty * parseFloat(this.data.balance.economy.kill_experience_fraction); // PR b49afef tracked
    state.experience += kill_xp;
    state.combat_experience += kill_xp; // PR b49afef
    state.kills += 1;
    if (attacker !== null && attacker.kind === "unit") {
      state.kills_by_unit[attacker.unit_id] = (state.kills_by_unit[attacker.unit_id] || 0) + 1;
    }
    this.sides[target.side].units_lost += 1;
    if (target.kind === "unit") {
      this.sides[target.side].lost_by_unit[target.unit_id] = (this.sides[target.side].lost_by_unit[target.unit_id] || 0) + 1;
    } else if (target.kind === "turret") {
      const idx = this.entities.indexOf(target);
      if (idx >= 0) this.entities.splice(idx, 1);
    }
  }
  _end_match(winner_side: number, reason: string) {
    if (this.ended) return;
    this.ended = true;
    this.result = winner_side === 0 ? "victory" : "defeat";
    this.end_reason = reason;
  }
  _tick_attrition(delta: number) {
    const cfg = this.data.balance.match.attrition || {};
    const rate = parseFloat(cfg.base_decay_fraction_per_second ?? 0.0);
    if (rate <= 0.0 || this.time < parseFloat(cfg.starts_after_seconds ?? 0.0)) return;
    const player = this.bases[0];
    const enemy = this.bases[1];
    const player_after = player.health - player.max_health * rate * delta;
    const enemy_after = enemy.health - enemy.max_health * rate * delta;
    if (player_after <= 0.0 || enemy_after <= 0.0) {
      if (player.health / player.max_health <= enemy.health / enemy.max_health) {
        player.health = 0.0;
        this._end_match(1, "attrition");
      } else {
        enemy.health = 0.0;
        this._end_match(0, "attrition");
      }
      return;
    }
    player.health = player_after;
    enemy.health = enemy_after;
  }
  _separate() {
    for (const side of [0, 1]) {
      const units = this.entities.filter(e => e.kind === "unit" && e.side === side && e.alive);
      for (let i = 0; i < units.length; i++) {
        const first = units[i];
        for (let j = i + 1; j < units.length; j++) {
          const second = units[j];
          const overlap = (first.radius + second.radius) - Math.abs(first.x - second.x);
          if (overlap <= 0.0) continue;
          const push = overlap * 0.5;
          if (first.x <= second.x) { first.x -= push; second.x += push; }
          else { first.x += push; second.x -= push; }
        }
      }
    }
  }
  _check_end() {
    if (this.ended) return;
    for (const side of [0, 1]) {
      if (this.bases[side].health <= 0.0) { this._end_match(1 - side, "base_destroyed"); return; }
    }
    const limit = parseFloat(this.data.balance.match.time_limit_seconds);
    if (this.time >= limit) {
      const player_fraction = this.bases[0].health / this.bases[0].max_health;
      const enemy_fraction = this.bases[1].health / this.bases[1].max_health;
      this.ended = true;
      this.end_reason = "time_limit";
      if (Math.abs(player_fraction - enemy_fraction) < 0.02) this.result = "draw";
      else this.result = player_fraction > enemy_fraction ? "victory" : "defeat";
    }
  }
  _can_train(side: number, unit_id: string): any {
    const row = this._unit(unit_id);
    if (!row || !Object.keys(row).length) return { ok: false, reason: "unknown unit" };
    const state = this.sides[side];
    if (parseInt(row.era_index ?? 0) !== state.era_index) return { ok: false, reason: "era locked" };
    if (state.supplies < parseFloat(row.cost)) return { ok: false, reason: "not enough supplies" };
    if (state.queue.length >= parseInt(this.data.balance.economy.queue_slots)) return { ok: false, reason: "queue full" };
    if (this._population(side) + state.queue.length >= parseInt(this.data.balance.match.population_cap)) return { ok: false, reason: "population full" };
    if (this.ended) return { ok: false, reason: "match over" };
    return { ok: true, reason: "" };
  }
  _train_unit(side: number, unit_id: string): boolean {
    const check = this._can_train(side, unit_id);
    if (!check.ok) return false;
    const row = this._unit(unit_id);
    const state = this.sides[side];
    const cost = parseFloat(row.cost);
    state.supplies -= cost;
    const build_seconds = parseFloat(row.build_seconds ?? Math.max(0.1, cost * parseFloat(this.data.balance.economy.build_seconds_per_cost)));
    state.queue.push(new BuildOrder({ unit_id, cost, build_seconds }));
    return true;
  }
  _spawn_unit(side: number, unit_id: string): BSFighter {
    const row = this._unit(unit_id);
    const battlefield = this.data.balance.battlefield;
    const entity = new BSFighter({
      uid: this.next_uid, kind: "unit", unit_id, side,
      x: parseFloat(battlefield[side === 0 ? "player_spawn_x" : "enemy_spawn_x"]),
      radius: parseFloat(battlefield.unit_radius),
      health: parseFloat(row.health), max_health: parseFloat(row.health),
      damage: parseFloat(row.damage), attack_range: parseFloat(row.attack_range),
      attack_interval: parseFloat(row.attack_interval), move_speed: parseFloat(row.move_speed),
      projectile: !!row.projectile, projectile_speed: parseFloat(row.projectile_speed ?? 0.0),
      splash_radius: parseFloat(row.splash_radius ?? 0.0),
      attack_type: String(row.attack_type ?? ""), armor_class: String(row.armor_class ?? ""),
      preferred_target: String(row.preferred_target ?? ""), kite_radius: parseFloat(row.kite_radius ?? 0.0),
      bounty: parseFloat(row.bounty),
    });
    this.next_uid += 1;
    this.entities.push(entity);
    this.sides[side].trained_by_unit[unit_id] = (this.sides[side].trained_by_unit[unit_id] || 0) + 1;
    return entity;
  }
  _next_era_available(side: number): boolean {
    return this.sides[side].era_index + 1 < this.data.ages.eras.length;
  }
  // PR b49afef: gated experience
  _gated_experience(state: SideState, threshold: number): number {
    const cap_fraction = parseFloat(this.data.balance.economy.combat_experience_cap_fraction ?? 1.0);
    if (cap_fraction >= 1.0) return state.experience;
    return state.experience - Math.max(0.0, state.combat_experience - cap_fraction * threshold);
  }
  _can_advance_era(side: number): any {
    if (!this._next_era_available(side)) return { ok: false, reason: "final era" };
    const state = this.sides[side];
    const threshold = parseFloat(this.data.ages.eras[state.era_index + 1].advance_experience);
    if (this._gated_experience(state, threshold) < threshold) return { ok: false, reason: "not enough experience" };
    if (this.ended) return { ok: false, reason: "match over" };
    return { ok: true, reason: "" };
  }
  _advance_era(side: number): boolean {
    if (!this._can_advance_era(side).ok) return false;
    const state = this.sides[side];
    state.era_index += 1;
    if (state.era_index === 1 && this.era_one_at[side] < 0.0) this.era_one_at[side] = this.time;
    if (state.era_index === 2 && this.era_two_at[side] < 0.0) this.era_two_at[side] = this.time;
    for (const entity of [...this.entities]) {
      if (entity.kind !== "unit" || !entity.alive) continue;
      if (parseInt(this._unit(entity.unit_id).era_index ?? state.era_index) < state.era_index) {
        entity.alive = false;
        entity.health = 0.0;
        this.sides[entity.side].units_lost += 1;
        const idx = this.entities.indexOf(entity);
        if (idx >= 0) this.entities.splice(idx, 1);
      }
    }
    for (const other of [0, 1]) {
      const kept: BuildOrder[] = [];
      for (const order of this.sides[other].queue) {
        if (parseInt(this._unit(order.unit_id).era_index ?? -1) < state.era_index) {
          this.sides[other].supplies += parseFloat(order.cost);
        } else kept.push(order);
      }
      this.sides[other].queue = kept;
    }
    const base = this.bases[side];
    const new_max = parseFloat(this.data.ages.eras[state.era_index].base_health);
    const heal_fraction = parseFloat(this.data.balance.base.era_advance_heal_fraction);
    const missing = Math.max(0.0, new_max - base.health);
    base.max_health = new_max;
    base.health = Math.min(new_max, base.health + missing * heal_fraction);
    return true;
  }
  _special_row(side: number): any {
    const era_index = this.sides[side].era_index;
    for (const row of this.data.specials.specials) {
      if (parseInt(row.era_index) === era_index) return row;
    }
    return {};
  }
  _can_use_special(side: number): any {
    const row = this._special_row(side);
    if (!row || !Object.keys(row).length) return { ok: false, reason: "no special" };
    if (this.ended) return { ok: false, reason: "match over" };
    if (this.sides[side].special_cooldown > 0.0) return { ok: false, reason: "recharging" };
    if (this.sides[side].supplies < parseFloat(row.cost)) return { ok: false, reason: "not enough supplies" };
    return { ok: true, reason: "" };
  }
  _use_special(side: number): boolean {
    if (!this._can_use_special(side).ok) return false;
    const row = this._special_row(side);
    const state = this.sides[side];
    state.supplies -= parseFloat(row.cost);
    state.special_cooldown = parseFloat(row.cooldown);
    state.specials_fired += 1;
    const positions = this._compute_special_positions(side, row);
    const special_fx = (this.data.balance.fx || {}).era_special || {};
    const impact_at = parseFloat(special_fx.buildup_seconds ?? 1.5) + parseFloat(special_fx.descent_seconds ?? 2.5);
    this.pending_specials.push(new BSPendingSpecial({ side, row, positions, timer: impact_at }));
    return true;
  }
  _compute_special_positions(side: number, row: any): number[] {
    const enemy = 1 - side;
    const battlefield = this.data.balance.battlefield;
    let low = parseFloat(battlefield[enemy === 0 ? "player_spawn_x" : "enemy_spawn_x"]);
    let high = low;
    for (const entity of this.entities) {
      if (entity.side === enemy && entity.alive && entity.kind !== "base") {
        low = Math.min(low, entity.x);
        high = Math.max(high, entity.x);
      }
    }
    const radius = parseFloat(row.radius ?? 150.0);
    const span = Math.max(high - low, radius);
    const strikes = Math.max(1, parseInt(row.strikes ?? 1));
    const positions: number[] = [];
    for (let index = 0; index < strikes; index++) {
      const share = strikes === 1 ? 0.5 : index / (strikes - 1);
      positions.push(low + span * (0.25 + share * 0.5));
    }
    return positions;
  }
  _resolve_special(side: number, row: any, positions: number[]) {
    const enemy = 1 - side;
    const radius = parseFloat(row.radius ?? 150.0);
    const damage = parseFloat(row.damage ?? 0.0);
    for (const position of positions) {
      for (const entity of [...this.entities]) {
        if (entity.side !== enemy || !entity.alive) continue;
        if (Math.abs(entity.x - position) <= radius) {
          this._apply_damage(side, entity, damage);
          if (this.ended) return;
        }
      }
    }
  }
  _turret_row(side: number): any {
    const turret_id = this.data.ages.eras[this.sides[side].era_index].turret;
    return this.data.structures.structures.find((row: any) => row.id === turret_id);
  }
  _can_buy_turret(side: number): any {
    const row = this._turret_row(side);
    const state = this.sides[side];
    if (this._free_turret_slot(side) < 0) return { ok: false, reason: "turret slots full" };
    if (state.queue.length >= parseInt(this.data.balance.economy.queue_slots)) return { ok: false, reason: "queue full" };
    if (this._population(side) + state.queue.length >= parseInt(this.data.balance.match.population_cap)) return { ok: false, reason: "population full" };
    if (state.supplies < parseFloat(row.cost)) return { ok: false, reason: "not enough supplies" };
    if (this.ended) return { ok: false, reason: "match over" };
    return { ok: true, reason: "" };
  }
  _buy_turret(side: number, turret_id = ""): boolean {
    if (!this._can_buy_turret(side).ok) return false;
    const row = turret_id ? this.data.structures.structures.find((r: any) => r.id === turret_id) : this._turret_row(side);
    const state = this.sides[side];
    state.supplies -= parseFloat(row.cost);
    state.turrets_bought += 1;
    const battlefield = this.data.balance.battlefield;
    const base_x = parseFloat(battlefield[side === 0 ? "player_base_x" : "enemy_base_x"]);
    const enemy_base_x = parseFloat(battlefield[side === 0 ? "enemy_base_x" : "player_base_x"]);
    const direction = side === 0 ? 1.0 : -1.0;
    const slot = this._free_turret_slot(side);
    const combat_offsets = battlefield.turret_combat_offsets;
    const turret_x = base_x + direction * parseFloat(combat_offsets[slot]);
    const base_gap_cap = Math.abs(enemy_base_x - turret_x) - (parseFloat(battlefield.base_radius) + parseFloat(battlefield.turret_radius)) - 1.0;
    const entity = new BSFighter({
      uid: this.next_uid, kind: "turret", unit_id: String(row.id), side, x: turret_x,
      radius: parseFloat(battlefield.turret_radius),
      health: parseFloat(row.health), max_health: parseFloat(row.health),
      damage: parseFloat(row.damage),
      attack_range: Math.min(parseFloat(row.attack_range) * parseFloat(this.data.balance.combat.turret_range_multiplier), Math.max(base_gap_cap, 0.0)),
      attack_interval: parseFloat(row.attack_interval),
      move_speed: 0.0, projectile: true, projectile_speed: parseFloat(row.projectile_speed),
      splash_radius: 0.0, attack_type: String(row.attack_type), armor_class: String(row.armor_class),
      preferred_target: "", kite_radius: 0.0, bounty: parseFloat(row.cost) * 0.4, slot,
    });
    this.next_uid += 1;
    this.entities.push(entity);
    return true;
  }
  _free_turret_slot(side: number): number {
    const taken = new Set(this.entities.filter(e => e.kind === "turret" && e.side === side && e.alive).map(e => e.slot));
    const slots = parseInt(this.data.balance.battlefield.turret_max_slots);
    for (let slot = 0; slot < slots; slot++) if (!taken.has(slot)) return slot;
    return -1;
  }
  _population(side: number): number {
    return this.entities.filter(e => e.side === side && e.alive && (e.kind === "unit" || e.kind === "turret")).length;
  }
  _turret_count(side: number): number {
    return this.entities.filter(e => e.side === side && e.alive && e.kind === "turret").length;
  }
  _unit(unit_id: string): any {
    return this.data.units.units.find((row: any) => row.id === unit_id) || {};
  }
  _roster(era_index: number): string[] {
    return this.data.units.units
      .filter((row: any) => parseInt(row.era_index) === era_index)
      .map((row: any) => row.id)
      .sort((a: string, b: string) => parseFloat(this._unit(b).cost) - parseFloat(this._unit(a).cost));
  }
  _difficulty_tier(): any {
    const tier_id = this.data.balance.difficulty.default;
    return this.data.balance.difficulty.tiers.find((row: any) => row.id === tier_id);
  }
  _attack_multiplier(attack_type: string, armor_class: string): number {
    const combat = this.data.balance.combat;
    const attack = attack_type || combat.default_attack_type;
    const armor = armor_class || combat.default_armor_class;
    return parseFloat((combat.multipliers[attack] || {})[armor] ?? 1.0);
  }
}
