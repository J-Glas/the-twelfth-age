// Main: runs the three unittest modules against PR b49afef content and reports verdicts.
// Eval order: rng, core, simbattle, balancesim, main.

async function runAll() {
  const tables = await loadGameData();
  const results: any[] = [];
  results.push(runPassiveXpTests(tables));
  results.push(runPacingTests(tables));

  // tests.test_ai_pacing
  const ai: any = { module: "tests.test_ai_pacing", tests: [] };
  // test_attrition_window
  try {
    const match = tables.balance.match;
    const attrition = match.attrition;
    const start = attrition.starts_after_seconds;
    const rate = attrition.base_decay_fraction_per_second;
    if (!(start >= 600)) throw new Error("starts_after_seconds " + start + " < 600");
    if (!(rate > 0)) throw new Error("rate " + rate);
    const end = start + 1 / rate;
    if (!(end > match.double_gold.starts_after_seconds)) throw new Error(`end ${end} <= double_gold ${match.double_gold.starts_after_seconds}`);
    if (!(end <= match.time_limit_seconds)) throw new Error(`end ${end} > limit ${match.time_limit_seconds}`);
    ai.tests.push({ name: "DefaultAIPacingTest.test_attrition_window", result: "PASS", detail: `attrition end=${end.toFixed(2)}s` });
  } catch (e: any) { ai.tests.push({ name: "DefaultAIPacingTest.test_attrition_window", result: "FAIL", err: String(e.message) }); }

  // simulate() from test_ai_pacing
  const simulate = (tablesArg: any, seed: number) => {
    const battle = new SimBattle(tablesArg, seed, "", false);
    const match = battle.balance.match;
    const hz = match.fixed_timestep_hz;
    const first: any = {};
    let timer = 0.0;
    const dt = 1 / hz;
    for (let i = 0; i < match.time_limit_seconds * hz; i++) {
      battle.step(dt);
      timer -= dt;
      if (timer <= 0 && !battle.ended) {
        battle.drive_basic_player();
        timer = PLAYER_ACTION_INTERVAL;
      }
      for (const side of [0, 1]) {
        const state = battle.economy[side];
        if (!(side in first) && state.era === 1) first[side] = battle.match_time;
      }
      if (battle.ended) break;
    }
    return { first, end: battle.match_time, result: battle.result };
  };

  // test_default_ai_match
  const seedDetails: any[] = [];
  let defaultAiPass = true;
  for (const seed of [11, 23, 37, 41, 59]) {
    try {
      const { first, end, result } = simulate(tables, seed);
      const times: any = {};
      for (const k of Object.keys(first)) times[k] = Math.round(first[k] * 100) / 100;
      seedDetails.push({ seed, result, end: Math.round(end * 100) / 100, era1: times });
      const keys = Object.keys(first).map(Number).sort();
      const countOk = keys.length === 2 && keys[0] === 0 && keys[1] === 1;
      const resultOk = ["victory", "defeat"].includes(result);
      const orderOk = Object.values(first).every((t: any) => 0 < t && t < end);
      const bandOk = 600 <= end && end <= 900;
      if (!(resultOk && countOk && orderOk && bandOk)) {
        defaultAiPass = false;
        throw new Error(`seed ${seed}: result=${result} era1=${JSON.stringify(times)} end=${end.toFixed(2)} resultOk=${resultOk} countOk=${countOk} orderOk=${orderOk} band600_900=${bandOk}`);
      }
    } catch (e: any) {
      defaultAiPass = false;
      seedDetails.push({ seed, error: String(e.message) });
    }
  }
  ai.tests.push({
    name: "DefaultAIPacingTest.test_default_ai_match",
    result: defaultAiPass ? "PASS" : "FAIL",
    detail: "seeds 11,23,37,41,59",
    seeds: seedDetails,
    err: defaultAiPass ? undefined : "one or more seeds failed (see seeds[]); assertions: result in (victory,defeat), both sides reach era 1, 0<era1<end, 600<=end<=900",
  });

  // simulate_ai_mirror_first_advances + test_issue236_ai_mirror_first_era_is_not_too_fast
  const ISSUE236_SEEDS = [1000, 1001];
  const MIN_FIRST_ERA = 120.0;
  const mirrorDetails: any[] = [];
  let issue236Pass = true;
  for (const seed of ISSUE236_SEEDS) {
    try {
      const battle = new BalanceSimulation(tables, seed, { player_policy: "ai", enemy_policy: "ai", player_ai: true, enemy_ai: true });
      const limit = parseFloat(battle.data.balance.match.time_limit_seconds);
      for (let i = 0; i < Math.floor(limit / DT); i++) {
        battle.step(DT);
        if ([0, 1].every((side) => battle.sides[side].era_index >= 1) || battle.ended) break;
      }
      const first: any = {};
      for (const side of [0, 1]) if (battle.era_one_at[side] >= 0.0) first[side] = battle.era_one_at[side];
      const times: any = {};
      for (const k of Object.keys(first)) times[k] = Math.round(first[k] * 100) / 100;
      mirrorDetails.push({ seed, era1: times, ended: battle.ended, end_reason: battle.end_reason });
      const keys = Object.keys(first).map(Number).sort();
      const countOk = keys.length === 2 && keys[0] === 0 && keys[1] === 1;
      const allOk = Object.values(first).every((t: any) => t >= MIN_FIRST_ERA);
      if (!(countOk && allOk)) {
        issue236Pass = false;
        throw new Error(`seed ${seed}: era1=${JSON.stringify(times)} countOk=${countOk} all>=120=${allOk}`);
      }
    } catch (e: any) {
      issue236Pass = false;
      mirrorDetails.push({ seed, error: String(e.message) });
    }
  }
  ai.tests.push({
    name: "DefaultAIPacingTest.test_issue236_ai_mirror_first_era_is_not_too_fast",
    result: issue236Pass ? "PASS" : "FAIL",
    detail: `AI mirror seeds ${ISSUE236_SEEDS.join(",")}; assert each side first Era 1 >= ${MIN_FIRST_ERA}s`,
    seeds: mirrorDetails,
    err: issue236Pass ? undefined : "one or more seeds below 120s or missing a side (see seeds[])",
  });
  results.push(ai);

  // unittest-style summary
  let ran = 0, failed = 0, skipped = 0;
  const lines: string[] = [];
  for (const mod of results) {
    for (const t of mod.tests) {
      ran++;
      if (t.result === "FAIL") failed++;
      if (t.result === "SKIP") skipped++;
      lines.push(`${t.result === "PASS" ? "PASS" : t.result === "SKIP" ? "SKIP" : "FAIL"}  ${mod.module}.${t.name}${t.detail ? "  -- " + t.detail : ""}${t.err ? "  !! " + t.err : ""}`);
    }
  }
  const summary = {
    ran, failed, skipped,
    ok: failed === 0,
    verdict: failed === 0 ? `OK (ran=${ran}, skipped=${skipped})` : `FAILED (ran=${ran}, failures=${failed}, skipped=${skipped})`,
    lines,
    results,
  };
  return summary;
}
