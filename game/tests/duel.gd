extends "res://tests/test_harness.gd"

## Duel harness: every unit against every unit, as a committed matrix (REQ-G02, REQ-G03,
## REQ-G04, tasks T-G02 and T-G03).
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/duel.gd
##
## It plays the real `Battle` with both AIs switched off and one unit on each side, so what
## it measures is the combat rules a player sees, not a model of them. Every pairing of the
## roster is played on both sides of the lane, three times, and the result is written to
## `reports/duel_matrix.json`: that file is the instrument every later balance decision is
## read from (T-G03 dominance checks, T-G08 tuning).
##
## What is deliberately absent: the duel window (90 s) and the seed count (3) are the
## acceptance parameters of REQ-G02, not game tuning, so they are constants here and not in
## `game/data/`. The suite first asserts that the matrix is complete, stable, reproducible
## and recorded, and then judges it: the dominance ceiling (REQ-G03) and the counter count
## (REQ-G04) are read from `game/data/balance.json` under `duel`, never from constants in
## this file, because they are design numbers a person retunes, not measurements.
##
## The judgement is made from the matrix this run just produced, not from the file on disk:
## a matrix regenerated before it is judged cannot be stale, and a stale matrix beside a
## changed `units.json` would otherwise hide a dominance bug behind an old measurement.
##
## Exit code 0 means every check passed; 1 means at least one failed and the failures are
## printed in the JSON line.

const DT := 1.0 / 60.0
const DUEL_SECONDS := 90.0
const SEEDS: Array = [1000, 1001, 1002]

## Both units start this far from the middle of the lane and walk into each other, so the
## duel includes the approach: reach and speed are part of the matchup, not a handicap
## applied afterwards.
const APPROACH_OFFSET := 150.0

## The committed artefact, one level above the Godot project, next to the other evidence.
const MATRIX_RELATIVE_PATH := "../reports/duel_matrix.json"

var _started := false


func _process(_delta: float) -> bool:
	# Same reason as the other suites: only after the first frame has been dispatched does an
	# added scene have its children, and the assertion must be about a real battlefield.
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	var units: Array = GameData.shared().unit_rows
	var pairing_count := units.size() * units.size()
	print("duel: %d units, %d pairings, %d seeds, %d s window"
		% [units.size(), pairing_count, SEEDS.size(), int(DUEL_SECONDS)])

	var duels: Array = []
	var runs := 0
	var timeouts := 0
	var base_damaged := 0
	for a_row in units:
		for b_row in units:
			var duel := _play_pairing(String(a_row["id"]), String(b_row["id"]))
			duels.append(duel)
			runs += int(duel["runs"])
			timeouts += int(duel["timeouts"])
			base_damaged += int(duel["runs_with_base_damage"])

	var matrix := _build_matrix(units, duels)
	var digest := _write_matrix(matrix)

	# --- the instrument ------------------------------------------------------------------
	check(units.size() == 9, "REQ-G02 the roster that defines the pairings is loaded",
		str(units.size()))
	check(duels.size() == pairing_count, "REQ-G02 every pairing was played",
		"%d of %d" % [duels.size(), pairing_count])
	check(pairing_count == 81, "REQ-G02 the matrix holds 81 pairings", str(pairing_count))
	check(runs == pairing_count * SEEDS.size(),
		"REQ-G02 every pairing was played once per seed",
		"%d of %d" % [runs, pairing_count * SEEDS.size()])

	# --- resolution (REQ-G02) -----------------------------------------------------------
	# A duel resolves when one unit is left standing or both fall in the same step. A run
	# that reaches the end of the window with two survivors is not a stalemate the rules
	# produced, it is a matchup the window cannot decide, and it is reported as such.
	var unresolved: Array = []
	for duel in duels:
		if int(duel["timeouts"]) > 0:
			unresolved.append("%s vs %s" % [duel["a"], duel["b"]])
	check(unresolved.is_empty(), "REQ-G02 every duel resolves inside the window",
		"%d of %d runs: %s" % [timeouts, runs, ", ".join(unresolved.slice(0, 5))])

	# Both bases are out of reach for a duel fought in the middle of the lane. If one takes
	# damage, the harness is measuring a unit plus its base, and the matrix is wrong.
	check(base_damaged == 0, "REQ-G02 the duels are unit against unit, not base against base",
		"%d runs with base damage" % base_damaged)

	# --- stability across seeds (REQ-G02) ------------------------------------------------
	# Combat here has no randomness (the RNG only jitters the floating damage numbers), so
	# three seeds must agree. A disagreement means something in the step is secretly
	# order- or time-dependent, which would make every later balance reading meaningless.
	var unstable: Array = []
	for duel in duels:
		if not bool(duel["stable"]):
			unstable.append("%s vs %s: %s" % [duel["a"], duel["b"],
				", ".join(PackedStringArray(duel["seed_outcomes"]))])
	check(unstable.is_empty(), "REQ-G02 the winner is stable across three seeds",
		"%d unstable: %s" % [unstable.size(), ", ".join(unstable.slice(0, 5))])

	# The same matchup, played with the two units on opposite sides of the lane, has to
	# produce the same winner. Reported by name so a counterexample is readable.
	check(int(matrix["summary"]["lane_swap_contradictions"]) == 0,
		"REQ-G02 the lane side does not decide the winner",
		str(matrix["summary"]["disputed"].slice(0, 3)))

	# --- the artefact (REQ-G04) ----------------------------------------------------------
	var recorded := _read_matrix()
	check(not recorded.is_empty(), "REQ-G04 the matrix is recorded in reports/",
		_matrix_path())
	check(int(recorded.get("pairings", -1)) == pairing_count,
		"REQ-G04 the recorded matrix holds every pairing",
		str(recorded.get("pairings", -1)))
	check(int(recorded.get("runs", -1)) == runs,
		"REQ-G04 the recorded matrix holds every run", str(recorded.get("runs", -1)))
	check(int(recorded.get("duels", []).size()) == duels.size(),
		"REQ-G04 the recorded matrix lists every duel",
		"%d of %d" % [int(recorded.get("duels", []).size()), duels.size()])
	# The matrix is pinned to the data it was measured from. A tuned units.json with a stale
	# matrix beside it is a lie about the current balance, so the run fails instead.
	check(String(recorded.get("units_sha256", "")) == _units_sha256(),
		"REQ-G04 the recorded matrix was measured from the current units.json",
		"recorded %s, now %s" % [recorded.get("units_sha256", ""), _units_sha256()])
	check(int(recorded.get("summary", {}).get("cheaper_beats_dearer", -1))
			== int(matrix["summary"]["cheaper_beats_dearer"]),
		"REQ-G04 the recorded matrix carries the counter list",
		"%s vs %s" % [recorded.get("summary", {}).get("cheaper_beats_dearer", -1),
			matrix["summary"]["cheaper_beats_dearer"]])

	# REQ-G04 also states a quantity of its own, and it is counted from the matrix rather
	# than asserted as a balance wish: at least four pairs where the cheaper unit wins.
	var counters := int(matrix["summary"]["cheaper_beats_dearer"])
	check(counters >= 4, "REQ-G04 the cheaper unit beats the dearer one in at least four pairs",
		str(counters))

	# --- the thresholds are data, not constants (REQ-G03, REQ-G04) -----------------------
	var config: Dictionary = GameData.shared().balance.get("duel", {})
	var ceiling := float(config.get("dominance_ceiling", -1.0))
	check(ceiling > 0.0 and ceiling < 1.0,
		"REQ-G03 the dominance ceiling is a number in balance.json",
		"duel.dominance_ceiling = %s" % str(config.get("dominance_ceiling", "missing")))
	var floor_pairs := int(config.get("counter_pairs_minimum", 0))
	# REQ-G04 fixes the floor at four. The data may raise that bar for a later roster and may
	# never lower it, so the requirement's own number is asserted here in code.
	check(floor_pairs >= 4, "REQ-G04 the data does not lower the counter floor below four",
		str(floor_pairs))
	check(counters >= floor_pairs, "REQ-G04 the matrix meets the counter floor in balance.json",
		"%d of %d" % [counters, floor_pairs])

	# A counter is structural when more than one era has an answer to a question. Four
	# counters supplied by one unit is not a counter roster, it is the dominant unit REQ-G03
	# forbids, read through the other requirement.
	check(int(matrix["summary"]["counter_eras"]) >= 2,
		"REQ-G04 the counters come from more than one era, not from one unit",
		str(matrix["summary"]["counter_eras"]))

	# --- dominance (REQ-G03) -------------------------------------------------------------
	# A unit is dominant when its cost-weighted matchups go its way against melee and ranged
	# opponents alike: that is the unit a player always buys, and no roster survives it. One
	# matchup scores the result (1 win, 0.5 mutual destruction, 0 loss) scaled by
	# min(1, opponent cost / own cost), so beating something cheaper earns little and beating
	# something dearer earns full credit; the fair value of a score is 0.5, not 0. The whole
	# table is written into the matrix, because a ceiling nobody can see the distance to is a
	# verdict without evidence.
	var dominance: Dictionary = matrix["summary"]["dominance"]
	print("dominance: ceiling %.2f, per unit melee / ranged" % ceiling)
	for row in units:
		var id := String(row["id"])
		var scores: Dictionary = dominance["scores"].get(id, {"melee": 0.0, "ranged": 0.0})
		print("  %-22s %-7s %5.3f / %5.3f" % [id, String(row["role"]),
			float(scores["melee"]), float(scores["ranged"])])
	check(int(dominance["scored_units"]) == units.size(),
		"REQ-G03 every unit in the roster is scored", str(dominance["scored_units"]))
	for row in units:
		var id := String(row["id"])
		if not dominance["scores"].has(id):
			continue
		var scores: Dictionary = dominance["scores"][id]
		check(not (float(scores["melee"]) > ceiling and float(scores["ranged"]) > ceiling),
			"REQ-G03 %s is not dominant against melee and ranged opponents at once" % id,
			"melee %.3f, ranged %.3f, ceiling %.2f"
				% [float(scores["melee"]), float(scores["ranged"]), ceiling])
	# The strictest reading of "strictly dominant" is a unit nobody in the whole roster
	# beats, and the cost-weighted score cannot see it: sweeping cheap opponents is worth
	# little there. A sweep is allowed only for the dearest unit in the roster, where it is
	# what the player paid for. A cheaper unit that sweeps is a unit the roster has no
	# answer to.
	check(dominance["sweep_violations"].is_empty(),
		"REQ-G03 the only unit nobody beats is the dearest one",
		str(dominance["unbeaten"]) + " " + str(dominance["sweep_violations"]))
	# A ceiling nothing can trip measures nothing. The metric and the sweep rule are
	# exercised on synthetic rosters before they are trusted with the real one, and the
	# fourth role gets its own falsification case.
	_self_test_dominance(ceiling)
	_self_test_siege_dominance(ceiling)

	check(String(recorded.get("summary", {}).get("dominance", {}).get("worst", {}).get("id", ""))
			== String(dominance["worst"]["id"]),
		"REQ-G03 the recorded matrix carries the dominance table",
		"%s vs %s" % [str(dominance["worst"]["id"]),
			str(recorded.get("summary", {}).get("dominance", {}).get("worst", {}).get("id", ""))])

	# --- winrate and time-to-kill (issue #5) ---------------------------------------------
	# The table the balance decision is read from, checked as a ledger instead of trusted as a
	# printout. Every duel has one winner and one loser, so a table whose wins and losses do
	# not add up has quietly lost or duplicated a row - and every reading taken from it would
	# be wrong in a way no screenshot would show.
	var playtest: Dictionary = matrix["summary"]["playtest"]
	var table: Array = playtest.get("units", [])
	check(table.size() == units.size(),
		"REQ-G02 the playtest table lists every unit", "%d of %d" % [table.size(), units.size()])
	var matchups_per_unit := (units.size() - 1) * 2
	var wins := 0
	var losses := 0
	var draws := 0
	var outside: Array = []
	var short: Array = []
	for row in table:
		var id := String(row["id"])
		wins += int(row["wins"])
		losses += int(row["losses"])
		draws += int(row["draws"])
		if float(row["winrate"]) < 0.0 or float(row["winrate"]) > 1.0:
			outside.append(id)
		if int(row["matchups"]) != matchups_per_unit \
				or int(row["ttk"]["runs"]) != matchups_per_unit * SEEDS.size():
			short.append("%s: %d matchups, %d ttk runs"
				% [id, int(row["matchups"]), int(row["ttk"]["runs"])])
	check(wins == losses, "REQ-G02 the winrate ledger balances",
		"%d wins, %d losses" % [wins, losses])
	check(wins + losses + draws == units.size() * matchups_per_unit,
		"REQ-G02 every matchup of every unit is in the winrate ledger",
		"%d of %d" % [wins + losses + draws, units.size() * matchups_per_unit])
	check(outside.is_empty(), "REQ-G02 every winrate is a fraction",
		", ".join(PackedStringArray(outside)))
	check(short.is_empty(), "REQ-G02 every unit met the whole roster from both sides",
		", ".join(PackedStringArray(short.slice(0, 4))))
	var era_rows: Array = playtest.get("eras", [])
	check(era_rows.size() == 3, "REQ-G02 the playtest table is read per era too",
		str(era_rows.size()))
	var era_units := 0
	var era_shapes: Array = []
	for row in era_rows:
		era_units += int(row["units"])
		var ledger_matchups := int(row["cross_era"]["matchups"]) \
			+ int(row["intra_era"]["matchups"])
		if ledger_matchups != int(row["units"]) * matchups_per_unit:
			era_shapes.append("era %d: %d of %d"
				% [int(row["era_index"]), ledger_matchups,
					int(row["units"]) * matchups_per_unit])
	check(era_units == units.size(), "REQ-G02 every unit belongs to exactly one era",
		"%d of %d" % [era_units, units.size()])
	check(era_shapes.is_empty(), "REQ-G02 each era row holds the matchups of its own units",
		", ".join(PackedStringArray(era_shapes)))

	print("playtest: %-24s %-6s %-3s %2s %2s %2s  %-6s %6s %6s"
		% ["unit", "role", "era", "W", "L", "D", "rate", "ttk med", "ttk max"])
	for row in table:
		print("  %-24s %-6s %-3d %2d %2d %2d  %6.3f %6.2f %6.2f" % [
			String(row["id"]), String(row["role"]), int(row["era_index"]),
			int(row["wins"]), int(row["losses"]), int(row["draws"]),
			float(row["winrate"]), float(row["ttk"]["median"]), float(row["ttk"]["max"])])
	for row in era_rows:
		print("  era %d: %d units, cross-era rate %.3f, intra-era rate %.3f, ttk median %.2f"
			% [int(row["era_index"]), int(row["units"]), float(row["cross_era"]["winrate"]),
				float(row["intra_era"]["winrate"]), float(row["ttk"]["median"])])

	# --- reproducibility of the instrument itself ---------------------------------------
	# A matrix nobody can reproduce is an anecdote. Four pairings are replayed after the run
	# and must land on exactly the same outcome and the same resolution second.
	var replays: Array = _replay_probes(units)
	var reproduced := 0
	for probe in replays:
		var again := _play_duel(String(probe["a"]), String(probe["b"]), int(probe["seed"]))
		if again["outcome"] == probe["outcome"] and is_equal_approx(float(again["seconds"]),
				float(probe["seconds"])):
			reproduced += 1
	check(reproduced == replays.size(),
		"REQ-G02 replaying a duel reproduces it exactly",
		"%d of %d" % [reproduced, replays.size()])

	var summary: Dictionary = matrix["summary"]
	print(JSON.stringify({
		"suite": "duel",
		"checks": checks,
		"failures": failures.size(),
		"failed": failures,
		"status": "PASS" if failures.is_empty() else "FAIL",
		"matrix": {
			"path": MATRIX_RELATIVE_PATH.trim_prefix("../"),
			"sha256": digest,
			"pairings": pairing_count,
			"runs": runs,
			"units": units.size(),
			"seeds": SEEDS,
			"duel_seconds": DUEL_SECONDS,
		},
		"summary": summary,
	}))
	quit(0 if failures.is_empty() else 1)


# --- playing one duel -------------------------------------------------------------------

func _play_pairing(a_id: String, b_id: String) -> Dictionary:
	var runs: Array = []
	var timeouts := 0
	var base_damaged := 0
	for seed_value in SEEDS:
		var run := _play_duel(a_id, b_id, int(seed_value))
		runs.append(run)
		if String(run["outcome"]) == "timeout":
			timeouts += 1
		if bool(run["base_damage"]):
			base_damaged += 1
	var outcomes := PackedStringArray()
	for run in runs:
		outcomes.append(String(run["outcome"]))
	var first := outcomes[0]
	var stable := true
	for outcome in outcomes:
		if outcome != first:
			stable = false
	var winner := ""
	var loser := ""
	if first == "a":
		winner = a_id
		loser = b_id
	elif first == "b":
		winner = b_id
		loser = a_id
	return {
		"a": a_id,
		"b": b_id,
		"outcome": first if stable else "unstable",
		"winner": winner if stable else "",
		"loser": loser if stable else "",
		"stable": stable,
		"seed_outcomes": Array(outcomes),
		"timeouts": timeouts,
		"runs": runs.size(),
		"runs_with_base_damage": base_damaged,
		"seeds": runs,
	}


func _play_duel(a_id: String, b_id: String, seed_value: int) -> Dictionary:
	## One duel: one unit per side, no AI, no turrets, both bases untouched. It returns the
	## outcome and, because the number is evidence and not decoration, how long it took and
	## how much health the survivor had left.
	var battle := _new_battle(seed_value)
	var mid := float(battle.data.balance.get("battlefield", {}).get("width", 1280)) * 0.5
	var mine: Battle.Fighter = battle.spawn_unit_at(Battle.SIDE_PLAYER, a_id,
		mid - APPROACH_OFFSET)
	var theirs: Battle.Fighter = battle.spawn_unit_at(Battle.SIDE_ENEMY, b_id,
		mid + APPROACH_OFFSET)
	var base_health: Array = [battle.base_of(Battle.SIDE_PLAYER).health,
		battle.base_of(Battle.SIDE_ENEMY).health]

	var outcome := "timeout"
	var elapsed := 0.0
	var steps := int(round(DUEL_SECONDS / DT))
	while steps > 0:
		if battle.ended:
			# Only reachable if a base was damaged, which the check above forbids: name it
			# instead of reporting a duel result the battlefield did not produce.
			outcome = "ended"
			break
		battle.step(DT)
		elapsed += DT
		steps -= 1
		var a_alive := mine.alive
		var b_alive := theirs.alive
		if not a_alive and not b_alive:
			outcome = "draw"
			break
		if not a_alive:
			outcome = "b"
			break
		if not b_alive:
			outcome = "a"
			break

	var damaged := battle.base_of(Battle.SIDE_PLAYER).health < float(base_health[0]) \
		or battle.base_of(Battle.SIDE_ENEMY).health < float(base_health[1])
	var run := {
		"seed": seed_value,
		"outcome": outcome,
		"seconds": snappedf(elapsed, 0.01),
		"a_health": snappedf(max(mine.health, 0.0), 0.1),
		"b_health": snappedf(max(theirs.health, 0.0), 0.1),
		"a_max_health": snappedf(mine.max_health, 0.1),
		"b_max_health": snappedf(theirs.max_health, 0.1),
		"base_damage": damaged,
	}
	battle.free()
	return run


func _new_battle(seed_value: int) -> Battle:
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var battle := scene.instantiate() as Battle
	# setup() before add_child: _ready() then sees a built world and does not rebuild it.
	battle.setup({"seed": seed_value, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	return battle


# --- the matrix -------------------------------------------------------------------------

func _build_matrix(units: Array, duels: Array) -> Dictionary:
	var roster: Array = []
	for row in units:
		roster.append({
			"id": row.get("id", ""),
			"name": row.get("name", ""),
			"role": row.get("role", ""),
			"era_index": int(row.get("era_index", 0)),
			"cost": row.get("cost", 0),
			"health": row.get("health", 0),
			"damage": row.get("damage", 0),
			"attack_range": row.get("attack_range", 0),
			"attack_interval": row.get("attack_interval", 0),
			"move_speed": row.get("move_speed", 0),
			"projectile": bool(row.get("projectile", false)),
		})

	return {
		"_about": "Unit-versus-unit duel matrix (REQ-G02, REQ-G04). One row per ordered "
			+ "pairing, one entry per seed inside it. Generated by game/tests/duel.gd and "
			+ "regenerated by the `duel` suite; never edited by hand. Every later balance "
			+ "decision is read from this file, so a stale matrix next to a changed "
			+ "units.json is treated as a failure, not as a nicety.",
		"generated_by": "game/tests/duel.gd",
		"units_source": "res://data/units.json",
		"units_sha256": _units_sha256(),
		"rules": {
			"step_seconds": DT,
			"duel_seconds": DUEL_SECONDS,
			"seeds": SEEDS,
			"approach_offset_pixels": APPROACH_OFFSET,
			"note": "One unit per side, both AIs off, no turrets, both bases out of reach.",
		},
		"units": roster,
		"pairings": duels.size(),
		"runs": _count_runs(duels),
		"duels": duels,
		"summary": _summarise(units, duels),
	}


func _summarise(units: Array, duels: Array) -> Dictionary:
	var resolved := 0
	var draws := 0
	var timeouts := 0
	var unstable := 0
	var longest := 0.0
	var shortest := -1.0
	for duel in duels:
		var outcome := String(duel["outcome"])
		if outcome == "unstable":
			unstable += 1
		elif outcome == "draw":
			draws += 1
			resolved += 1
		elif outcome == "timeout" or outcome == "ended":
			timeouts += 1
		else:
			resolved += 1
		for run in duel["seeds"]:
			var seconds := float(run["seconds"])
			longest = max(longest, seconds)
			shortest = seconds if shortest < 0.0 else min(shortest, seconds)

	# A counter is a pair where the cheaper unit wins. The pairing appears twice in the
	# matrix (a vs b and b vs a), so it is counted once, from the pair's own costs.
	var cost := {}
	var era_of := {}
	for row in units:
		cost[String(row["id"])] = float(row.get("cost", 0))
		era_of[String(row["id"])] = int(row.get("era_index", -1))
	var counters: Array = []
	var seen := {}
	var counter_eras: Array = []
	for duel in duels:
		var winner := String(duel["winner"])
		if winner == "":
			continue
		var loser := String(duel["loser"])
		if winner == loser:
			continue
		var pair: Array = [winner, loser]
		pair.sort()
		var key := "%s|%s" % [pair[0], pair[1]]
		if seen.has(key):
			continue
		seen[key] = true
		if cost[winner] < cost[loser]:
			counters.append({
				"winner": winner,
				"loser": loser,
				"winner_era": era_of.get(winner, -1),
				"winner_cost": cost[winner],
				"loser_cost": cost[loser],
				"cost_ratio": snappedf(cost[loser] / max(cost[winner], 0.001), 0.01),
				"seconds": duel["seeds"][0]["seconds"],
			})
			var winner_era: int = era_of.get(winner, -1)
			if not counter_eras.has(winner_era):
				counter_eras.append(winner_era)
	counters.sort_custom(func(x, y): return String(x["winner"]) < String(y["winner"]))

	var scoreboard := {}
	for row in units:
		scoreboard[String(row["id"])] = {"wins": 0, "losses": 0, "draws": 0}
	for duel in duels:
		if String(duel["a"]) == String(duel["b"]):
			continue
		var outcome := String(duel["outcome"])
		if outcome == "a":
			scoreboard[String(duel["a"])]["wins"] += 1
			scoreboard[String(duel["b"])]["losses"] += 1
		elif outcome == "b":
			scoreboard[String(duel["b"])]["wins"] += 1
			scoreboard[String(duel["a"])]["losses"] += 1
		elif outcome == "draw":
			scoreboard[String(duel["a"])]["draws"] += 1
			scoreboard[String(duel["b"])]["draws"] += 1

	# The lane is symmetric: the same unit starts on either side at the same distance from
	# the middle. A matchup that flips its winner when the two units swap sides is not a
	# matchup, it is a bug in the harness or in the rules, and every reading taken from this
	# matrix would inherit it.
	var winners := {}
	for duel in duels:
		if String(duel["winner"]) != "":
			winners["%s|%s" % [duel["a"], duel["b"]]] = String(duel["winner"])
	var contradictions: Array = []
	for duel in duels:
		var left := String(duel["a"])
		var right := String(duel["b"])
		if left == right or left > right:
			continue
		var forward: String = winners.get("%s|%s" % [left, right], "")
		var backward: String = winners.get("%s|%s" % [right, left], "")
		if forward != "" and backward != "" and forward != backward:
			contradictions.append({"a": left, "b": right, "legal": forward,
				"mirrored": backward})

	var outcomes_by_pair := {}
	for duel in duels:
		outcomes_by_pair["%s|%s" % [duel["a"], duel["b"]]] = String(duel["outcome"])
	var dominance := _dominance(units, outcomes_by_pair,
		float(GameData.shared().balance.get("duel", {}).get("dominance_ceiling", 0.0)))

	return {
		"pairings": duels.size(),
		"resolved": resolved,
		"mutual_destruction": draws,
		"unresolved": timeouts,
		"unstable": unstable,
		"cheaper_beats_dearer": counters.size(),
		"counter_eras": counter_eras.size(),
		"lane_swap_contradictions": contradictions.size(),
		"shortest_seconds": snappedf(shortest, 0.01),
		"longest_seconds": snappedf(longest, 0.01),
		"scoreboard": scoreboard,
		"counter": counters,
		"dominance": dominance,
		"disputed": contradictions,
		"playtest": _playtest(units, duels),
	}


func _playtest(units: Array, duels: Array) -> Dictionary:
	## Winrate and time-to-kill per unit and per era. The scoreboard above answers how often a
	## unit won; this answers how fast, which is the half of a balance picture a win count
	## cannot see: a 12-0 unit that needs 16 s to close every matchup is a different design
	## from one that needs 4 s, and a role that only wins slowly is a role that stalls a lane.
	##
	## Counted over ordered pairings only. A unit meets each of the other eight twice, once
	## from either side of the lane, and never itself: a mirror duel has no winner to credit
	## (the harness breaks the tie by spawn order), so counting it would invent a loss.
	##
	## A mutual destruction counts as half a win, the convention the dominance score already
	## uses, so a unit that trades itself for a dearer one is not reported as a loss.
	##
	## The time-to-kill of a run is the second at which one of the two units fell. It is the
	## duel's own clock, so it includes the approach: reach and move speed are part of how
	## fast a matchup resolves.
	var era_of := {}
	for row in units:
		era_of[String(row["id"])] = int(row.get("era_index", -1))

	var per_unit := {}
	var per_era := {}
	for row in units:
		var era_index := int(row.get("era_index", -1))
		per_unit[String(row["id"])] = {
			"wins": 0, "losses": 0, "draws": 0, "seconds": [],
			"cross": _empty_ledger(), "intra": _empty_ledger(),
		}
		if not per_era.has(era_index):
			per_era[era_index] = {
				"units": 0, "seconds": [],
				"cross": _empty_ledger(), "intra": _empty_ledger(),
			}
		per_era[era_index]["units"] = int(per_era[era_index]["units"]) + 1

	for duel in duels:
		var a := String(duel["a"])
		var b := String(duel["b"])
		if a == b or not per_unit.has(a) or not per_unit.has(b):
			continue
		var outcome := String(duel["outcome"])
		if outcome != "a" and outcome != "b" and outcome != "draw":
			continue
		var draw := outcome == "draw"
		var cross := int(era_of[a]) != int(era_of[b])
		var bucket := "cross" if cross else "intra"
		var era_a := int(era_of[a])
		var era_b := int(era_of[b])
		# Two ledgers per row, one for each unit and one for each era, filled from the same
		# outcome so no two tables can disagree about what happened in a duel.
		_tally(per_unit[a], outcome == "a", draw)
		_tally(per_unit[b], outcome == "b", draw)
		_tally(per_unit[a][bucket], outcome == "a", draw)
		_tally(per_unit[b][bucket], outcome == "b", draw)
		_tally(per_era[era_a][bucket], outcome == "a", draw)
		_tally(per_era[era_b][bucket], outcome == "b", draw)
		for run in duel["seeds"]:
			var seconds := float(run["seconds"])
			per_unit[a]["seconds"].append(seconds)
			per_unit[b]["seconds"].append(seconds)
			per_era[era_a]["seconds"].append(seconds)
			per_era[era_b]["seconds"].append(seconds)

	var roster: Array = []
	for row in units:
		var id := String(row["id"])
		var entry: Dictionary = per_unit[id]
		roster.append({
			"id": id,
			"role": row.get("role", ""),
			"era_index": int(era_of[id]),
			"cost": row.get("cost", 0),
			"wins": int(entry["wins"]),
			"losses": int(entry["losses"]),
			"draws": int(entry["draws"]),
			"matchups": int(entry["wins"]) + int(entry["losses"]) + int(entry["draws"]),
			"winrate": _winrate(entry),
			"cross_era_winrate": _winrate(entry["cross"]),
			"intra_era_winrate": _winrate(entry["intra"]),
			"ttk": _ttk(entry["seconds"]),
		})

	var eras: Array = []
	var era_indexes: Array = []
	for index in per_era:
		era_indexes.append(int(index))
	era_indexes.sort()
	for index in era_indexes:
		var row: Dictionary = per_era[index]
		eras.append({
			"era_index": int(index),
			"units": int(row["units"]),
			"cross_era": _ledger(row["cross"]),
			"intra_era": _ledger(row["intra"]),
			"ttk": _ttk(row["seconds"]),
		})

	return {
		"units": roster,
		"eras": eras,
	}


func _empty_ledger() -> Dictionary:
	return {"wins": 0, "losses": 0, "draws": 0}


func _tally(ledger: Dictionary, won: bool, draw: bool) -> void:
	if draw:
		ledger["draws"] = int(ledger["draws"]) + 1
	elif won:
		ledger["wins"] = int(ledger["wins"]) + 1
	else:
		ledger["losses"] = int(ledger["losses"]) + 1


func _matches(ledger: Dictionary) -> int:
	return int(ledger["wins"]) + int(ledger["losses"]) + int(ledger["draws"])


func _winrate(ledger: Dictionary) -> float:
	## Wins plus half of every mutual destruction, over the matchups the row was in. A row
	## nobody fought is 0.0 rather than a division by zero.
	var matchups := _matches(ledger)
	if matchups <= 0:
		return 0.0
	return snappedf((float(ledger["wins"]) + 0.5 * float(ledger["draws"])) / float(matchups),
		0.001)


func _ledger(ledger: Dictionary) -> Dictionary:
	return {
		"wins": int(ledger["wins"]),
		"losses": int(ledger["losses"]),
		"draws": int(ledger["draws"]),
		"matchups": _matches(ledger),
		"winrate": _winrate(ledger),
	}


func _ttk(seconds: Array) -> Dictionary:
	## The kill clock of one row: fastest, mean, median and slowest of the runs it was in.
	## Median beside mean because one duel that ran to the window would drag a mean and not a
	## median, and the point of the pair is to show when that has happened.
	if seconds.is_empty():
		return {"runs": 0, "min": 0.0, "mean": 0.0, "median": 0.0, "max": 0.0}
	var ordered: Array = seconds.duplicate()
	ordered.sort()
	var total := 0.0
	for value in ordered:
		total += float(value)
	var middle := ordered.size() / 2
	var median := float(ordered[middle])
	if ordered.size() % 2 == 0:
		median = (float(ordered[middle - 1]) + median) * 0.5
	return {
		"runs": ordered.size(),
		"min": snappedf(float(ordered[0]), 0.01),
		"mean": snappedf(total / float(ordered.size()), 0.01),
		"median": snappedf(median, 0.01),
		"max": snappedf(float(ordered[ordered.size() - 1]), 0.01),
	}


func _dominance(roster: Array, results: Dictionary, ceiling: float) -> Dictionary:
	## The cost-weighted matchup score of every unit, kept as a pure function of a roster and
	## a result table so the self-test can feed it a synthetic roster instead of the real one.
	## `results` maps "a|b" to the outcome from a's point of view: "a" won, "b" lost,
	## "draw" for mutual destruction.
	var cost := {}
	var role := {}
	var ids: Array = []
	for row in roster:
		var id := String(row["id"])
		ids.append(id)
		cost[id] = float(row.get("cost", 0.0))
		role[id] = String(row.get("role", "melee"))

	var scores := {}
	var violations: Array = []
	var unbeaten: Array = []
	var worst_id := ""
	var worst_gap := -1.0
	for id in ids:
		var total := {"melee": 0.0, "ranged": 0.0}
		var counted := {"melee": 0, "ranged": 0}
		var clean := true
		for other in ids:
			if other == id:
				continue
			var opponent_class := String(role[other])
			var outcome := String(results.get("%s|%s" % [id, other], "draw"))
			# Being unbeaten is a statement about the whole roster: a siege walker that only
			# the dearest unit answers still answers it, so siege opponents clear the flag
			# even though they contribute no score.
			if outcome != "a":
				clean = false
			if not total.has(opponent_class):
				continue
			var base := 0.5
			if outcome == "a":
				base = 1.0
			elif outcome == "b":
				base = 0.0
			var weight: float = minf(1.0, float(cost[other]) / maxf(float(cost[id]), 0.001))
			total[opponent_class] += base * weight
			counted[opponent_class] += 1
		var score := {"melee": 0.0, "ranged": 0.0}
		for key in ["melee", "ranged"]:
			if int(counted[key]) > 0:
				score[key] = snappedf(float(total[key]) / float(counted[key]), 0.001)
		scores[id] = score
		if clean and int(counted["melee"]) + int(counted["ranged"]) > 0:
			unbeaten.append(id)
		# A unit is only dominant when both classes go its way: dominating one half of the
		# roster leaves the other half as an answer, which is a counter, not a bug.
		var weakest: float = minf(float(score["melee"]), float(score["ranged"]))
		if weakest > ceiling:
			violations.append(id)
		if weakest > worst_gap:
			worst_gap = weakest
			worst_id = id

	var dearest := 0.0
	for id in ids:
		dearest = maxf(dearest, float(cost[id]))
	var sweep_violations: Array = []
	for id in unbeaten:
		if float(cost[id]) < dearest:
			sweep_violations.append({"id": id, "cost": cost[id], "dearest": dearest})

	var worst := {"id": worst_id, "melee": 0.0, "ranged": 0.0, "gap": snappedf(worst_gap, 0.001)}
	if scores.has(worst_id):
		worst["melee"] = float(scores[worst_id]["melee"])
		worst["ranged"] = float(scores[worst_id]["ranged"])
	return {
		"ceiling": ceiling,
		"metric": "result (win 1, mutual destruction 0.5, loss 0) x min(1, opponent cost /"
			+ " own cost), averaged over the opponents of each role",
		"rule": "a unit violates the ceiling when its score exceeds it against melee and"
			+ " against ranged opponents at once",
		"scored_units": scores.size(),
		"worst": worst,
		"violations": violations,
		"unbeaten": unbeaten,
		"sweep_violations": sweep_violations,
		"scores": scores,
	}


func _self_test_dominance(ceiling: float) -> void:
	## Synthetic rosters, so the metric and the sweep rule are proved to move before they are
	## trusted with the real one: a metric that always returned the same number would pass the
	## real roster silently.
	var roster: Array = [
		{"id": "cheap", "role": "melee", "cost": 10.0},
		{"id": "dear_melee", "role": "melee", "cost": 120.0},
		{"id": "dear_ranged", "role": "ranged", "cost": 140.0},
	]
	var sweep := {}
	var losses := {}
	var paid_sweep := {}
	for other in ["dear_melee", "dear_ranged"]:
		sweep["cheap|%s" % other] = "a"
		sweep["%s|cheap" % other] = "b"
		losses["cheap|%s" % other] = "b"
		losses["%s|cheap" % other] = "a"
	for other in ["dear_melee", "cheap"]:
		paid_sweep["dear_ranged|%s" % other] = "a"
		paid_sweep["%s|dear_ranged" % other] = "b"
	paid_sweep["cheap|dear_melee"] = "b"
	paid_sweep["dear_melee|cheap"] = "a"

	var undefeated := _dominance(roster, sweep, ceiling)
	check(undefeated["violations"].has("cheap"),
		"REQ-G03 a cheap unit that wins every matchup breaches the ceiling",
		str(undefeated["scores"].get("cheap", {})))
	check(undefeated["sweep_violations"].size() == 1
			and String(undefeated["sweep_violations"][0]["id"]) == "cheap",
		"REQ-G03 a cheap unit nobody beats is reported as a sweep", str(undefeated["unbeaten"]))
	var beaten := _dominance(roster, losses, ceiling)
	check(not beaten["violations"].has("cheap"),
		"REQ-G03 a cheap unit that loses every matchup is not called dominant",
		str(beaten["scores"].get("cheap", {})))
	check(beaten["sweep_violations"].is_empty(),
		"REQ-G03 a unit that loses every matchup is not reported as a sweep",
		str(beaten["unbeaten"]))
	var paid := _dominance(roster, paid_sweep, ceiling)
	check(paid["unbeaten"] == ["dear_ranged"] and paid["sweep_violations"].is_empty(),
		"REQ-G03 the dearest unit may beat every unit without being called dominant",
		str(paid["unbeaten"]))


func _self_test_siege_dominance(ceiling: float) -> void:
	## The synthetic siege falsification case (REQ-G03, T-G03). `_dominance` scores melee and
	## ranged opponents and nothing else, and a siege walker is the row that lives in that
	## hole. Three claims are made about it, and each one is written as the wrong
	## implementation it catches: the roster is arranged so the naive version of the very line
	## the claim is about is what fails.
	var roster: Array = [
		{"id": "cheap", "role": "melee", "cost": 10.0},
		{"id": "dear_melee", "role": "melee", "cost": 120.0},
		{"id": "dear_ranged", "role": "ranged", "cost": 140.0},
		{"id": "siege", "role": "siege", "cost": 90.0},
	]
	# The cheap melee unit beats every melee and ranged opponent and loses only to the siege
	# walker; the dearest unit beats everything; the siege walker beats both cheap units and
	# loses to the dearest one.
	var table := {
		"cheap|dear_melee": "a", "dear_melee|cheap": "b",
		"cheap|dear_ranged": "a", "dear_ranged|cheap": "b",
		"dear_melee|dear_ranged": "b", "dear_ranged|dear_melee": "a",
		"cheap|siege": "b", "siege|cheap": "a",
		"dear_melee|siege": "b", "siege|dear_melee": "a",
		"dear_ranged|siege": "a", "siege|dear_ranged": "b",
	}
	var sieged := _dominance(roster, table, ceiling)
	# 1. A siege opponent contributes no score, and it must still be able to end a streak. If
	#    the unbeaten flag were set after the role filter instead of before it, the cheap unit
	#    would be reported unbeaten here and the roster would be flagged as having no answer.
	check(not sieged["unbeaten"].has("cheap"),
		"REQ-G03 losing to a siege opponent ends an unbeaten streak",
		str(sieged["unbeaten"]))
	var swept_ids: Array = []
	for row in sieged["sweep_violations"]:
		swept_ids.append(String(row["id"]))
	# This is the claim that catches the bug: with the unbeaten flag set after the role filter,
	# the cheap unit would look unbeaten against the whole roster, it is cheaper than every other
	# unit, and the sweep rule would fire on a roster that has an answer to it.
	check(swept_ids.is_empty(),
		"REQ-G03 a roster with a siege walker raises no sweep, because the walker answers it",
		str(swept_ids))
	# 2. The score average is over melee and ranged opponents only: adding the siege walker to
	#    a roster must not move a single number. Catches a total that quietly grew a third key
	#    (or divided by a count that included the siege row), which would let one row shift
	#    every other unit's score.
	var without_siege := {
		"cheap|dear_melee": "a", "dear_melee|cheap": "b",
		"cheap|dear_ranged": "a", "dear_ranged|cheap": "b",
		"dear_melee|dear_ranged": "b", "dear_ranged|dear_melee": "a",
	}
	var plain := _dominance(roster.slice(0, 3), without_siege, ceiling)
	var unchanged := true
	for id in ["cheap", "dear_melee", "dear_ranged"]:
		for key in ["melee", "ranged"]:
			unchanged = unchanged and is_equal_approx(float(sieged["scores"][id][key]),
				float(plain["scores"][id][key]))
	check(unchanged, "REQ-G03 a siege opponent leaves every melee and ranged score unchanged",
		"%s vs %s" % [str(sieged["scores"]), str(plain["scores"])])
	# 3. A roster with nothing but siege walkers has no score to divide by: the walkers are
	#    not declared unbeaten off an empty average, and nobody is called dominant. Catches a
	#    missing denominator guard, which would report every siege unit as a sweep.
	var only_siege: Array = [
		{"id": "siege_a", "role": "siege", "cost": 90.0},
		{"id": "siege_b", "role": "siege", "cost": 110.0},
	]
	var empty := _dominance(only_siege,
		{"siege_a|siege_b": "a", "siege_b|siege_a": "b"}, ceiling)
	check(empty["unbeaten"].is_empty() and empty["violations"].is_empty()
			and empty["sweep_violations"].is_empty(),
		"REQ-G03 a roster of siege walkers alone declares no dominance at all",
		"unbeaten %s, violations %s" % [str(empty["unbeaten"]), str(empty["violations"])])


func _count_runs(duels: Array) -> int:
	var total := 0
	for duel in duels:
		total += int(duel["seeds"].size())
	return total


func _matrix_path() -> String:
	return ProjectSettings.globalize_path("res://").path_join(MATRIX_RELATIVE_PATH).simplify_path()


func _write_matrix(matrix: Dictionary) -> String:
	var text := JSON.stringify(matrix, "  ") + "\n"
	var file := FileAccess.open(_matrix_path(), FileAccess.WRITE)
	if file == null:
		failures.append("could not write %s" % _matrix_path())
		check(false, "REQ-G04 the matrix could be written", _matrix_path())
		return ""
	file.store_string(text)
	file.close()
	return text.sha256_text()


func _read_matrix() -> Dictionary:
	var path := _matrix_path()
	if not FileAccess.file_exists(path):
		return {}
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(path))
	return parsed if typeof(parsed) == TYPE_DICTIONARY else {}


func _units_sha256() -> String:
	## Canonicalised for the same reason as the golden scenario (fingerprint_scenario.gd): the
	## digest is recorded in the committed matrix, and a CRLF checkout would otherwise change a
	## number that is supposed to say "the roster is unchanged", not "this machine checked out".
	return FileAccess.get_file_as_string("res://data/units.json").replace("\r\n", "\n").sha256_text()


func _replay_probes(units: Array) -> Array:
	## Four fixed pairings replayed after the matrix is built: the first row against the last,
	## the first two rows, the first row against itself, and the second against the third.
	## Chosen by position in the data file so the probes follow the roster instead of pinning
	## ids in the code, and wide enough to cover an extreme, two neighbours and a mirror.
	var probes: Array = []
	if units.size() < 4:
		return probes
	for pair in [[0, units.size() - 1], [0, 1], [0, 0], [1, 2]]:
		var a_id := String(units[pair[0]]["id"])
		var b_id := String(units[pair[1]]["id"])
		var run := _play_duel(a_id, b_id, int(SEEDS[0]))
		probes.append({"a": a_id, "b": b_id, "seed": int(SEEDS[0]),
			"outcome": run["outcome"], "seconds": run["seconds"]})
	return probes


# --- helpers ----------------------------------------------------------------------------

