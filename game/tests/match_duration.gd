extends "res://tests/test_harness.gd"

## Headless pacing measurement of the default match with a reachability check
## for release screenshots. No specific timing or balance target is asserted.
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/match_duration.gd
##
## It plays the tier a new match starts on (the data's declared default) with the same naive
## floor-of-human-play script and on the same seeds the difficulty suite measures, so the
## numbers here and the `default_tier` block there are readings of the same match. The
## battle itself records the three moments - match start, first era-1 reach, match end -
## on its own sim clock (snapshot()["durations"]); this suite plays the match headless and
## publishes those timestamps and the two durations derived from them (era-1 time, total
## time) in its JSON line under "durations". tests/duration_check.py runs this suite and
## prints the report.

const BATTLE_SCENE := preload("res://scenes/battle.tscn")

## One simulated step: the step the game itself runs at, so a scripted player and the AI see
## the same clock a player does.
const DT := 1.0 / 60.0

## How often the scripted player acts. A human does not click sixty times a second.
const PLAYER_INTERVAL := 0.75

## The seeds the difficulty suite measures the default tier on, so the two suites' rows are
## directly comparable.
const CAPTURE_SEED := 37
const SEEDS := [11, 23, CAPTURE_SEED]

## The brief's pace target, published next to the measurement and deliberately not asserted:
## the default match is measured at 4.6-5.2 minutes today and the target is 10-15.
const PACING_TARGET_SECONDS := [600.0, 900.0]

var _started := false
## The published duration report, added to the suite's JSON line.
var durations: Dictionary = {}


func _process(_delta: float) -> bool:
	# The suites run on the first frame rather than in _initialize(): nodes added during
	# _initialize are not sent NOTIFICATION_READY, so a scene instantiated there has no
	# built children and the match would not be the real one.
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	var data := GameData.shared()
	check(data.ok(), "the game data loads", str(data.errors))
	if not data.ok():
		_report()
		return
	var tier_id := data.difficulty_default()
	check(tier_id != "", "the default difficulty tier is declared", tier_id)

	var rows: Array = []
	for seed_value in SEEDS:
		var row := _play_default_match(tier_id, int(seed_value))
		rows.append(row)
		var d: Dictionary = row["durations"]
		var total := float(d.get("total_seconds", -1.0))
		var era_one := float(d.get("era_one_seconds", -1.0))
		check(bool(d.get("ended", false)),
			"pacing the default match reaches its own ending", "seed %d" % seed_value)
		check(float(d.get("started_at_seconds", -1.0)) == 0.0 and total > 0.0,
			"pacing the match start and end timestamps were recorded",
			"seed %d start=%f end=%f" % [seed_value, float(d.get("started_at_seconds", -1.0)),
				float(d.get("ended_at_seconds", -1.0))])
		check(era_one < 0.0 or (era_one >= 0.0 and era_one <= total),
			"pacing the era-1 time lies inside the match",
			"seed %d era_one=%f total=%f" % [seed_value, era_one, total])

	_check_era_one(tier_id)
	var era_one_values := _column(rows, "era_one_seconds")
	var total_values := _column(rows, "total_seconds")
	var what := "the default match played headless: match start, first era-1 reach and match " \
		+ "end on the simulation's own clock, with the derived era-1 time and total time"
	durations = {
		"what": what,
		"tier": tier_id,
		"seeds": SEEDS,
		"rows": rows,
		"era_one_seconds_min": _min_of(era_one_values),
		"era_one_seconds_max": _max_of(era_one_values),
		"era_one_seconds_mean": _mean_of(era_one_values),
		"total_seconds_min": _min_of(total_values),
		"total_seconds_max": _max_of(total_values),
		"total_seconds_mean": _mean_of(total_values),
		"pacing_target_seconds": PACING_TARGET_SECONDS,
	}

	_report()


func _report() -> void:
	var summary_line := summary("match_duration")
	if not durations.is_empty():
		summary_line["durations"] = durations
	print(JSON.stringify(summary_line))
	quit(0 if failures.is_empty() else 1)


func _start_match(tier_id: String, seed_value: int) -> Battle:
	var battle := BATTLE_SCENE.instantiate() as Battle
	battle.setup({"seed": seed_value, "no_hud": true, "player_ai": false,
		"enemy_ai": true, "show_effects": false, "audio": false, "difficulty": tier_id})
	root.add_child(battle)
	return battle


# Keep the pacing rows unchanged. In a separate match, hold era 1 until every
# new purchase has appeared on the field, then resume the usual player.
func _check_era_one(tier_id: String) -> void:
	var battle := _start_match(tier_id, CAPTURE_SEED)
	var side := Battle.SIDE_PLAYER
	var era := battle.data.era(1)
	var pending: Array = era["units"].duplicate()
	var required := battle.era_advance_experience(side)
	var limit := int(float(battle.data.balance["match"]["time_limit_seconds"]) / DT)
	var timer := 0.0
	check(battle.era_index(side) == 0 and battle.experience(side) < required
		and not battle.can_advance_era(side)["ok"], "player starts below the XP gate")
	for id in pending:
		check(battle.can_train(side, id)["reason"] == "era locked", "%s starts locked" % id)
	for _tick in range(limit):
		if battle.ended or battle.era_index(side) != 0:
			break
		timer = _step_default_match(battle, timer)
	var xp := battle.experience(side)
	check(battle.era_index(side) == 1 and xp >= required, "earned XP enables era 1")
	print("ERA_CHECK seed %d player 0->%d t=%.2f xp=%.2f required=%.2f" % [
		CAPTURE_SEED, battle.era_index(side), battle.match_time, xp, required])
	check(battle.base_of(side).max_health == float(era["base_health"]), "base upgrades")
	var spawned := {}
	var turret := false
	for _tick in range(limit):
		if battle.ended or (turret and spawned.size() == era["units"].size()):
			break
		battle.step(DT)
		if not pending.is_empty():
			if battle.can_train(side, pending.front())["ok"]:
				check(battle.train_unit(side, pending.pop_front()), "era 1 order accepted")
		elif not turret and battle.can_buy_turret(side)["ok"]:
			check(battle.buy_turret(side), "era 1 turret purchased")
			for building in battle.turrets_of(side):
				turret = turret or building.unit_id == era["turret"]
			check(turret, "era 1 turret mounted")
			if not turret:
				break
		for unit in battle.units_of(side):
			if unit.unit_id in era["units"]:
				spawned[unit.unit_id] = true
	check(turret and spawned.size() == era["units"].size(), "era 1 purchases spawned",
		str(spawned.keys()))
	for _tick in range(limit):
		if battle.ended:
			break
		timer = _step_default_match(battle, timer)
	check(battle.experience(side) > xp, "combat awards XP after advance")
	check(battle.ended and battle.result in ["victory", "defeat"] and (
		battle.base_of(side).health <= 0 or battle.base_of(Battle.SIDE_ENEMY).health <= 0),
		"era 1 match ends by base destruction")
	print("ERA_CHECK spawned=%s turret=%s xp=%.2f result=%s t=%.2f" % [
		spawned.keys(), turret, battle.experience(side), battle.result, battle.match_time])
	battle.free()


func _play_default_match(tier_id: String, seed_value: int) -> Dictionary:
	## One whole match on the default tier, the player driven by the same naive script the
	## difficulty suite uses: fire the special when it is ready, climb when it may, train the
	## dearest unit it can pay for. The durations come from the battle's own instrumentation,
	## not from this script's stopwatch, so they are the ones a player's match records too.
	var battle := _start_match(tier_id, seed_value)
	var limit_seconds := float(battle.data.balance.get("match", {}).get("time_limit_seconds", 600.0))
	var limit := limit_seconds + 30.0
	var timer := 0.0
	var steps := 0
	var checkpoint := 1
	while not battle.ended and float(steps) * DT < limit:
		timer = _step_default_match(battle, timer)
		steps += 1
		if seed_value == CAPTURE_SEED and checkpoint <= 2 and not battle.ended:
			if not is_nan(_checkpoint_camera_x(battle, checkpoint)):
				checkpoint += 1
	if seed_value == CAPTURE_SEED:
		check(checkpoint == 3, "release match reaches both checkpoints before ending",
			"seed %d next checkpoint %d" % [seed_value, checkpoint])
	var snap := battle.snapshot()
	var row := {
		"seed": seed_value,
		"tier": tier_id,
		"result": snap["result"],
		"durations": snap["durations"],
	}
	battle.free()
	return row


# NAN means the next screenshot is not due yet.
func _checkpoint_camera_x(battle: Battle, checkpoint: int) -> float:
	if checkpoint == 1 and battle.era_index(Battle.SIDE_PLAYER) >= 1:
		return battle.lane_width() * 0.5
	if checkpoint == 2:
		for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
			var base := battle.base_of(side)
			if base.health <= base.max_health * 0.5:
				return base.x
	return NAN


func _step_default_match(battle: Battle, timer: float) -> float:
	battle.step(DT)
	timer -= DT
	if timer > 0.0 or battle.ended:
		return timer
	if bool(battle.can_use_special(Battle.SIDE_PLAYER)["ok"]):
		battle.use_special(Battle.SIDE_PLAYER)
	if bool(battle.can_advance_era(Battle.SIDE_PLAYER)["ok"]):
		battle.advance_era(Battle.SIDE_PLAYER)
	else:
		_train_first_affordable(battle)
	return PLAYER_INTERVAL


func _train_first_affordable(battle: Battle) -> bool:
	## The naive player's whole strategy: walk the roster and train the dearest unit it can
	## pay for, which is what a player does after reading the cards once.
	var roster := battle.data.roster(battle.era_index(Battle.SIDE_PLAYER))
	if roster.is_empty():
		return false
	var order := roster.duplicate()
	order.sort_custom(func(a, b) -> bool:
		return float(battle.data.unit(String(a)).get("cost", 0)) \
			> float(battle.data.unit(String(b)).get("cost", 0)))
	for unit_id in order:
		if bool(battle.can_train(Battle.SIDE_PLAYER, String(unit_id))["ok"]):
			battle.train_unit(Battle.SIDE_PLAYER, String(unit_id))
			return true
	return false


func _column(rows: Array, key: String) -> Array:
	var values: Array = []
	for row in rows:
		values.append(float(row["durations"][key]))
	return values


func _min_of(values: Array) -> float:
	var best := -1.0
	for value in values:
		if best < 0.0 or float(value) < best:
			best = float(value)
	return best


func _max_of(values: Array) -> float:
	var worst := -1.0
	for value in values:
		worst = maxf(worst, float(value))
	return worst


func _mean_of(values: Array) -> float:
	if values.is_empty():
		return -1.0
	var total := 0.0
	for value in values:
		total += float(value)
	return snappedf(total / float(values.size()), 0.01)
