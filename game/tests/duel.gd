extends SceneTree

## Duel harness: every unit against every unit, as a committed matrix (REQ-G02, REQ-G04,
## task T-G02).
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
## `game/data/`; and no dominance judgement lives here. This suite produces the matrix and
## asserts that the matrix is complete, stable, reproducible and recorded, plus the two
## quantities REQ-G04 names of it. Judging whether a matchup is too lopsided is T-G03's job,
## and keeping the two apart is what stops a balance change from looking like a broken
## instrument.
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

var failures: Array = []
var checks: int = 0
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
	check(units.size() == 12, "REQ-G02 the roster that defines the pairings is loaded",
		str(units.size()))
	check(duels.size() == pairing_count, "REQ-G02 every pairing was played",
		"%d of %d" % [duels.size(), pairing_count])
	check(pairing_count == 144, "REQ-G02 the matrix holds 144 pairings", str(pairing_count))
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
	# than asserted as a balance wish: at least four pairs where the cheaper unit wins. How
	# large a counter may be before it is a design bug belongs to T-G03.
	var counters := int(matrix["summary"]["cheaper_beats_dearer"])
	check(counters >= 4, "REQ-G04 the cheaper unit beats the dearer one in at least four pairs",
		str(counters))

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
	for row in units:
		cost[String(row["id"])] = float(row.get("cost", 0))
	var counters: Array = []
	var seen := {}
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
				"winner_cost": cost[winner],
				"loser_cost": cost[loser],
				"cost_ratio": snappedf(cost[loser] / max(cost[winner], 0.001), 0.01),
				"seconds": duel["seeds"][0]["seconds"],
			})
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

	return {
		"pairings": duels.size(),
		"resolved": resolved,
		"mutual_destruction": draws,
		"unresolved": timeouts,
		"unstable": unstable,
		"cheaper_beats_dearer": counters.size(),
		"lane_swap_contradictions": contradictions.size(),
		"shortest_seconds": snappedf(shortest, 0.01),
		"longest_seconds": snappedf(longest, 0.01),
		"scoreboard": scoreboard,
		"counter": counters,
		"disputed": contradictions,
	}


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
	return FileAccess.get_file_as_string("res://data/units.json").sha256_text()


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

func check(condition: bool, label: String, detail: String = "") -> void:
	checks += 1
	if condition:
		print("ok    ", label)
	else:
		failures.append(label if detail == "" else "%s (%s)" % [label, detail])
		print("FAIL  ", label, "  ", detail)
