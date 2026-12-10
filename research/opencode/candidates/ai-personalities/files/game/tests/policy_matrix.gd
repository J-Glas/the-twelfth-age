extends SceneTree

## Opponent policy profiles, measured in the real game (Priority 1 evidence).
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/policy_matrix.gd -- --seeds=3 [--quick]
##
## It instantiates the real battle scene and steps the real `step()`, so the
## numbers are about the game a player runs. Four sections:
##
## 1. Backward compatibility: the "shipped" profile and the default (no profile)
##    must play the same seeded match - the patch changes nothing until a
##    profile is selected.
## 2. The contested opening: a scripted melee rush (the exploit the playtesting
##    lab measured: the shipped AI's base falls at ~61 s) against every profile.
## 3. Distinguishability: each profile's own behaviour against the shipped
##    reference - era timing, turrets, upgrades, composition, decision mix.
## 4. Fairness: every ordered profile pair over the seed pool (skipped by
##    --quick).
##
## Exit code 0 means every check passed; 1 means at least one failed. The JSON
## summary carries the measured rows either way, because the rows are evidence
## even when a bar is not met.

const DT := 1.0 / 60.0
const POOL := ["aggressive", "defensive", "economic", "adaptive", "balanced"]
const RUSH_UNIT := "prehistoric_melee"

var failures: Array = []
var checks: int = 0
var seed_count: int = 3
var quick := false


var _started := false


func _process(_delta: float) -> bool:
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--seeds="):
			seed_count = int(arg.split("=")[1])
		if arg == "--quick":
			quick = true

	print("policy_matrix: seeds=%d quick=%s" % [seed_count, str(quick)])
	_test_shipped_profile_matches_default()
	var rush: Dictionary = await _test_rush_table()
	var behaviour: Dictionary = await _test_behaviour_rows()
	var matrix := {}
	if not quick:
		matrix = await _test_pool_matrix()

	const EXPECTED_MIN_CHECKS := 6
	if checks < EXPECTED_MIN_CHECKS:
		failures.append("only %d of at least %d checks ran" % [checks, EXPECTED_MIN_CHECKS])

	var summary := {
		"suite": "policy_matrix",
		"checks": checks,
		"failures": failures.size(),
		"failed": failures,
		"status": "PASS" if failures.is_empty() else "FAIL",
	}
	if not rush.is_empty():
		summary["rush"] = rush
	if not behaviour.is_empty():
		summary["behaviour"] = behaviour
	if not matrix.is_empty():
		summary["matrix"] = matrix
	print(JSON.stringify(summary))
	quit(0 if failures.is_empty() else 1)


func check(condition: bool, label: String, detail: String = "") -> void:
	checks += 1
	if condition:
		print("ok    ", label)
	else:
		failures.append(label if detail == "" else "%s (%s)" % [label, detail])
		print("FAIL  ", label, "  ", detail)


# --- harness ------------------------------------------------------------------------------


func new_battle(options: Dictionary = {}) -> Battle:
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var node := scene.instantiate()
	var battle := node as Battle
	var opts := {"no_hud": true, "player_ai": false, "enemy_ai": false, "seed": 1}
	opts.merge(options, true)
	battle.setup(opts)
	root.add_child(battle)
	return battle


func run_to_end(battle: Battle, limit: float) -> Dictionary:
	## Step the real match to its end (or a hard limit) and return the closing
	## telemetry: duration, result, per-side era/turrets/upgrades and the first
	## era-advance time, sampled from the live match.
	var first_era := {Battle.SIDE_PLAYER: -1.0, Battle.SIDE_ENEMY: -1.0}
	var last_era := {Battle.SIDE_PLAYER: battle.era_index(Battle.SIDE_PLAYER),
		Battle.SIDE_ENEMY: battle.era_index(Battle.SIDE_ENEMY)}
	var guard := int(limit / DT) + 8
	while not battle.ended and guard > 0:
		battle.step(DT)
		guard -= 1
		for side in Battle.SIDES:
			if battle.era_index(side) != last_era[side]:
				last_era[side] = battle.era_index(side)
				if first_era[side] < 0.0:
					first_era[side] = battle.match_time
	var out := {
		"result": battle.result,
		"duration": snappedf(battle.match_time, 0.01),
		"player_base": snappedf(battle.base_of(Battle.SIDE_PLAYER).health
			/ maxf(1.0, battle.base_of(Battle.SIDE_PLAYER).max_health), 0.001),
		"enemy_base": snappedf(battle.base_of(Battle.SIDE_ENEMY).health
			/ maxf(1.0, battle.base_of(Battle.SIDE_ENEMY).max_health), 0.001),
	}
	for side in Battle.SIDES:
		var key := "player" if side == Battle.SIDE_PLAYER else "enemy"
		out["%s_era" % key] = battle.era_index(side)
		out["%s_first_era" % key] = snappedf(maxf(0.0, first_era[side]), 0.01)
		out["%s_turrets" % key] = battle.turrets_of(side).size()
		out["%s_upgrades" % key] = int(battle.economy[side].get("base_upgrades", 0))
		var policy = battle._ai_policies.get(side, null)
		out["%s_decisions" % key] = policy.decisions.duplicate() if policy != null else {}
	return out


func play_match(options: Dictionary, limit: float) -> Dictionary:
	var battle := new_battle(options)
	var row := run_to_end(battle, limit)
	battle.free()
	# One frame per match: deferred frees (queue_free from effects, projectiles,
	# removed bodies) flush between matches. Without this, sixty synchronous
	# matches in a single frame loop accumulate pending callbacks on freed
	# objects and the engine dies on an access violation.
	await process_frame
	return row


# --- 1. the shipped profile is the default behaviour -------------------------------------


func _test_shipped_profile_matches_default() -> void:
	var limit := float(600.0)
	var defaults: Dictionary = await play_match({"player_ai": true, "enemy_ai": true, "seed": 7}, limit)
	var named: Dictionary = await play_match({"player_ai": true, "enemy_ai": true, "seed": 7,
		"player_profile": "shipped", "enemy_profile": "shipped"}, limit)
	check(defaults["result"] == named["result"] and
		absf(float(defaults["duration"]) - float(named["duration"])) < 0.001,
		"compat the shipped profile plays the default match identically",
		"%s/%s vs %s/%s" % [defaults["result"], defaults["duration"],
			named["result"], named["duration"]])
	check(defaults["player_decisions"].is_empty()
		and defaults["enemy_decisions"].is_empty(),
		"compat the default match runs the inline policy, not a profile object")
	var missing: Dictionary = await play_match({"player_ai": true, "enemy_ai": true, "seed": 7,
		"enemy_profile": "no_such_profile"}, limit)
	check(missing["result"] == defaults["result"] and
		absf(float(missing["duration"]) - float(defaults["duration"])) < 0.001,
		"compat a missing profile row falls back to the shipped behaviour",
		"%s/%s vs %s/%s" % [missing["result"], missing["duration"],
			defaults["result"], defaults["duration"]])


# --- 2. the contested opening -------------------------------------------------------------


## The scripted melee rush: every coin becomes the cheapest club, nothing else is
## ever bought. This is the essence of the search champion the playtesting lab
## measured (12/12 at 61.7 s against the shipped AI) and its game-side repro.
class RushScript:
	var decisions: Dictionary = {}
	var last_reason := ""

	func think_interval_multiplier() -> float:
		return 0.75 / 0.75

	func hesitation_multiplier() -> float:
		return 1.0

	func decide(battle: Battle, side: int) -> void:
		if battle.ended:
			return
		if battle.can_train(side, "prehistoric_melee")["ok"]:
			if battle.train_unit(side, "prehistoric_melee"):
				last_reason = "train prehistoric_melee"
				decisions["train"] = int(decisions.get("train", 0)) + 1
		else:
			last_reason = "wait"


func _test_rush_table() -> Dictionary:
	var rows := {}
	var limit := float(620.0)
	for pid in POOL + ["shipped"]:
		var wins := 0
		var durations: Array = []
		var enemy_base_left := 0.0
		for s in range(1, seed_count + 1):
			var battle := new_battle({"seed": s, "player_ai": true, "enemy_ai": true,
				"player_profile": "shipped", "enemy_profile": pid})
			# The rush is a script, not an ai.json row: drive the player side with
			# it directly, through the same policy hook a profile uses.
			var rush := RushScript.new()
			battle.ai_controlled[Battle.SIDE_PLAYER] = true
			battle._ai_policies[Battle.SIDE_PLAYER] = rush
			battle._ai_profile_names[Battle.SIDE_PLAYER] = "rush_script"
			var row := run_to_end(battle, limit)
			if row["result"] == "victory":
				wins += 1
			durations.append(float(row["duration"]))
			enemy_base_left = maxf(enemy_base_left, float(row["enemy_base"]))
			battle.free()
			await process_frame
		durations.sort()
		rows[pid] = {
			"wins": wins, "n": seed_count,
			"median_duration": durations[durations.size() / 2],
			"enemy_base_best": enemy_base_left,
		}
		print("rush vs %-10s champion %d/%d  med %.1f s  enemy base best %.2f"
			% [pid, wins, seed_count, rows[pid]["median_duration"], enemy_base_left])
	# The measured defect: the shipped AI loses its base inside ~61 s. Every
	# profile in the pool must contest the opening, which is the package's
	# headline claim. The bar is deliberately the shipped defect's own scale:
	# surviving past 300 s means the opening is contested rather than conceded.
	for pid in POOL:
		check(rows[pid]["median_duration"] >= 300.0,
			"PT-R01 the %s profile contests the opening past 300 s" % pid,
			"median %.1f s" % rows[pid]["median_duration"])
	check(rows["shipped"]["median_duration"] < 300.0,
		"baseline the shipped policy still concedes the opening (the defect this package fixes)",
		"median %.1f s" % rows["shipped"]["median_duration"])
	return rows


# --- 3. distinguishability ------------------------------------------------------------------


func _test_behaviour_rows() -> Dictionary:
	var rows := {}
	var limit := float(620.0)
	for pid in POOL + ["shipped"]:
		var first_era: Array = []
		var turrets: Array = []
		var upgrades: Array = []
		var decisions: Dictionary = {}
		for s in range(1, maxi(2, seed_count)):
			var row: Dictionary = await play_match({"seed": s, "player_ai": true, "enemy_ai": true,
				"player_profile": "shipped", "enemy_profile": pid}, limit)
			first_era.append(float(row["enemy_first_era"]))
			turrets.append(int(row["enemy_turrets"]))
			upgrades.append(int(row["enemy_upgrades"]))
			for key in row["enemy_decisions"]:
				decisions[key] = decisions.get(key, 0) + int(row["enemy_decisions"][key])
		first_era.sort()
		rows[pid] = {
			"first_era_median": first_era[first_era.size() / 2],
			"turrets_median": turrets[turrets.size() / 2],
			"upgrades_median": upgrades[upgrades.size() / 2],
			"decisions": decisions,
		}
		print("behaviour %-10s first era %6.1f s  turrets %d  upgrades %d  %s"
			% [pid, rows[pid]["first_era_median"], rows[pid]["turrets_median"],
			rows[pid]["upgrades_median"], str(decisions)])
	# Distinguishability: no two profiles may agree on all three observable
	# axis points (era timing, turret count, upgrade count). Composition detail
	# lives in the JSON for the report to read.
	for i in range(POOL.size()):
		for j in range(i + 1, POOL.size()):
			var a: Dictionary = rows[POOL[i]]
			var b: Dictionary = rows[POOL[j]]
			var same: bool = a["first_era_median"] == b["first_era_median"] \
				and a["turrets_median"] == b["turrets_median"] \
				and a["upgrades_median"] == b["upgrades_median"]
			check(not same,
				"distinguish %s and %s differ in the game" % [POOL[i], POOL[j]],
				"era %s/%s turrets %s/%s upgrades %s/%s" % [
					a["first_era_median"], b["first_era_median"],
					a["turrets_median"], b["turrets_median"],
					a["upgrades_median"], b["upgrades_median"]])
	return rows


# --- 4. fairness ----------------------------------------------------------------------------


func _test_pool_matrix() -> Dictionary:
	var matrix := {}
	var limit := float(620.0)
	for a in POOL:
		for b in POOL:
			if a == b:
				continue
			var wins := 0
			var draws := 0
			var durations: Array = []
			for s in range(1, maxi(2, seed_count)):
				var row: Dictionary = await play_match({"seed": s, "player_ai": true, "enemy_ai": true,
					"player_profile": a, "enemy_profile": b}, limit)
				if row["result"] == "victory":
					wins += 1
				elif row["result"] == "draw":
					draws += 1
				durations.append(float(row["duration"]))
			durations.sort()
			matrix["%s_vs_%s" % [a, b]] = {
				"wins": wins, "draws": draws,
				"n": maxi(2, seed_count),
				"median_duration": durations[durations.size() / 2],
			}
	for a in POOL:
		var total := 0
		var games := 0
		for b in POOL:
			if a == b:
				continue
			total += int(matrix["%s_vs_%s" % [a, b]]["wins"])
			games += int(matrix["%s_vs_%s" % [a, b]]["n"])
		print("pool %-10s %d/%d vs the pool" % [a, total, games])
		check(float(total) / float(games) <= 0.65,
			"fair the %s profile stays under 65 %% of decided wins vs the pool" % a,
			"%d/%d" % [total, games])
	return matrix
