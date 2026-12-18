// Core: data loading (PR branch b49afef content = crunch + balance.json gate key),
// tests.test_passive_xp data tests, tests.test_pacing.
// Expects PyRandom and tools in scope (eval order).

const ROOT = "/opt/agentops/work/trees/task-575";

async function loadJson(rel: string): Promise<any> {
  const r: any = await tools.file_system.read_file({ path: ROOT + "/" + rel });
  return JSON.parse(r.content);
}

async function loadGameData(): Promise<any> {
  const tables: any = {};
  for (const name of ["balance", "ages", "units", "structures", "specials"]) {
    tables[name] = await loadJson("game/data/" + name + ".json");
  }
  // PR #260 (b49afef) adds this key to game/data/balance.json; everything else identical to crunch.
  tables.balance.economy.combat_experience_cap_fraction = 0.3;
  return tables;
}

const BASE_THRESHOLDS = [0, 70, 165, 285, 445, 650, 890, 1175, 1500, 1865, 2270, 2730];

function runPassiveXpTests(tables: any): any {
  const out: any = { module: "tests.test_passive_xp", tests: [] };
  const eras = tables.ages.eras;
  const balance = tables.balance;
  // test_increments_exactly_double_merged_crunch
  try {
    const got = eras.map((e: any) => e.advance_experience);
    if (got.length !== BASE_THRESHOLDS.length) throw new Error("length " + got.length);
    if (got[0] !== 0) throw new Error("got[0] " + got[0]);
    for (let i = 0; i < BASE_THRESHOLDS.length - 1; i++) {
      const want = 2 * (BASE_THRESHOLDS[i + 1] - BASE_THRESHOLDS[i]);
      if (got[i + 1] - got[i] !== want) throw new Error(`increment ${i}: ${got[i+1]-got[i]} vs ${want}`);
    }
    out.tests.push({ name: "ThresholdDataTest.test_increments_exactly_double_merged_crunch", result: "PASS" });
  } catch (e: any) { out.tests.push({ name: "ThresholdDataTest.test_increments_exactly_double_merged_crunch", result: "FAIL", err: String(e.message) }); }
  // test_passive_rate_is_data_driven_floor
  try {
    const rate = balance.economy.passive_experience_per_second;
    if (typeof rate !== "number" || !(rate > 0)) throw new Error("rate missing");
    const first = eras[1].advance_experience;
    const t = first / rate;
    if (!(t >= 150.0)) throw new Error(`passive-only first era-up ${t.toFixed(1)}s < 150`);
    if (!(t <= 190.0)) throw new Error(`passive-only first era-up ${t.toFixed(1)}s > 190`);
    out.tests.push({ name: "ThresholdDataTest.test_passive_rate_is_data_driven_floor", result: "PASS", detail: `passive-only first era ${t.toFixed(2)}s (rate=${rate}, first_threshold=${first})` });
  } catch (e: any) { out.tests.push({ name: "ThresholdDataTest.test_passive_rate_is_data_driven_floor", result: "FAIL", err: String(e.message) }); }
  // test_ai_experience_scale_is_explicit_and_monotone
  try {
    const tiers = balance.difficulty.tiers;
    const scales = tiers.map((t: any) => t.experience_scale);
    if (scales.some((s: any) => s === undefined || s === null)) throw new Error("missing experience_scale");
    const sorted = [...scales].sort((a: any, b: any) => a - b);
    if (JSON.stringify(scales) !== JSON.stringify(sorted)) throw new Error("not monotone: " + JSON.stringify(scales));
    out.tests.push({ name: "ThresholdDataTest.test_ai_experience_scale_is_explicit_and_monotone", result: "PASS", detail: "scales=" + JSON.stringify(scales) });
  } catch (e: any) { out.tests.push({ name: "ThresholdDataTest.test_ai_experience_scale_is_explicit_and_monotone", result: "FAIL", err: String(e.message) }); }
  // test_passive_rate_is_a_floor_not_a_shortcut_over_the_ladder
  try {
    const rate = balance.economy.passive_experience_per_second;
    const limit = balance.match.time_limit_seconds;
    const total = rate * limit;
    if (!(total < eras[eras.length - 1].advance_experience)) throw new Error(`passive-only total ${total} would buy final era`);
    out.tests.push({ name: "ThresholdDataTest.test_passive_rate_is_a_floor_not_a_shortcut_over_the_ladder", result: "PASS", detail: `total_passive=${total}, final=${eras[eras.length-1].advance_experience}` });
  } catch (e: any) { out.tests.push({ name: "ThresholdDataTest.test_passive_rate_is_a_floor_not_a_shortcut_over_the_ladder", result: "FAIL", err: String(e.message) }); }
  // PassiveBehaviourTest.test_passive_xp_probe -> skipped without a Godot binary (tools/ has no godot dir, no GODOT env)
  out.tests.push({ name: "PassiveBehaviourTest.test_passive_xp_probe", result: "SKIP", detail: "no Godot binary (engine half skipped, not failed)" });
  return out;
}

// tests/test_pacing.py simulate() + PacingTest.test_default_waves
function pacingSimulate(tables: any): any {
  const balance = tables.balance;
  const economy = balance.economy, match = balance.match;
  const difficulty = balance.difficulty;
  const tier = difficulty.tiers.find((t: any) => t.id === difficulty.default);
  const eras = tables.ages.eras;
  const units: any = {};
  for (const u of tables.units.units) units[u.id] = u;
  const field = balance.battlefield;
  const distance = field.enemy_spawn_x - field.player_spawn_x;
  const decay = match.attrition;
  const gold = [economy.starting_supplies, economy.starting_supplies];
  const xp = [0.0, 0.0];
  const age = [match.starting_era, match.starting_era];
  const hp = [eras[age[0]].base_health, eras[age[0]].base_health];
  const ready = [0.0, 0.0];
  const waves: any[] = [[], []];
  let first: number | null = null;
  const defeat = (side: number, unit: any) => {
    xp[side] += unit.health * economy.damage_experience_per_point;
    xp[side] += unit.bounty * economy.kill_experience_fraction;
    gold[side] += unit.bounty * economy.kill_bounty_multiplier;
  };
  for (let second = 1; second <= match.time_limit_seconds; second++) {
    for (const side of [0, 1]) {
      const scale = side === 0 ? 1.0 : tier.income_scale;
      const xpScale = side === 0 ? 1.0 : (tier.experience_scale !== undefined ? tier.experience_scale : scale);
      if (age[side] + 1 < eras.length && xp[side] >= eras[age[side] + 1].advance_experience) {
        age[side] += 1;
        if (side === 0 && age[side] === 1) first = second;
      }
      const era = eras[age[side]];
      xp[side] += (economy.passive_experience_per_second || 0.0) * xpScale;
      if (second >= decay.starts_after_seconds) {
        hp[side] -= era.base_health * decay.base_decay_fraction_per_second;
      }
      gold[side] += era.supply_per_second * scale;
      const wave = era.units.map((k: string) => units[k]);
      const cost = wave.reduce((s: number, u: any) => s + u.cost, 0);
      if (gold[side] >= cost && second >= ready[side]) {
        gold[side] -= cost;
        ready[side] = second + cost * economy.build_seconds_per_cost;
        const travel = distance / Math.min(...wave.map((u: any) => u.move_speed));
        waves[side].push([ready[side], travel, wave]);
      }
    }
    if (waves.every((q: any[]) => q.length > 0 && q[0][0] + q[0][1] / 2 <= second)) {
      for (let side = 0; side < 2; side++) {
        for (const unit of waves[side].shift()[2]) defeat(1 - side, unit);
      }
    }
    for (let side = 0; side < 2; side++) {
      const queue = waves[side];
      if (queue.length > 0 && queue[0][0] + queue[0][1] <= second) {
        for (const unit of queue.shift()[2]) {
          const hits = Math.ceil(unit.health / match.base_retaliation_damage);
          const lifetime = (hits - 1) * match.base_retaliation_interval;
          const damage = Math.ceil(lifetime / unit.attack_interval) * unit.damage;
          hp[1 - side] -= damage;
          xp[side] += damage * economy.damage_experience_per_point;
          defeat(1 - side, unit);
        }
      }
    }
    if (Math.min(hp[0], hp[1]) <= 0) return { first, end: second };
  }
  throw new Error("match reached time limit");
}

function runPacingTests(tables: any): any {
  const out: any = { module: "tests.test_pacing", tests: [] };
  try {
    const { first, end } = pacingSimulate(tables);
    const okNotNone = first !== null;
    const okOrder = okNotNone && 0 < first && first < end;
    const okBand = 600 <= end && end <= 900;
    const pass = okNotNone && okOrder && okBand;
    out.tests.push({
      name: "PacingTest.test_default_waves",
      result: pass ? "PASS" : "FAIL",
      detail: `Scripted waves: era 1 at ${first}s, base fell at ${end}s`,
      err: pass ? undefined : `first=${first}, end=${end}, 0<first<end=${okOrder}, 600<=end<=900=${okBand}`,
    });
  } catch (e: any) {
    out.tests.push({ name: "PacingTest.test_default_waves", result: "FAIL", err: String(e.message) });
  }
  return out;
}
