extends "res://tests/test_harness.gd"

## Headless smoke of one full default match with both sides AI-driven (issue #10 smoke half).
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/ai_match_smoke.gd
##
## It instantiates the real battle scene with a fixed seed, lets both AIs play the default
## difficulty tier and calls the real `step()` in a tight loop: no frames are rendered or
## awaited, so the whole match - up to the 18-minute hard ceiling - runs at CPU speed instead
## of wall-clock speed (the accelerated time scale of the smoke). While it runs, the suite
## records era transitions and the combat counters, and asserts the smoke properties: the
## match reaches its own end state (or the target game-minute) with a reported result, at
## least one era transition happened and combat happened. Exit code 0 means every check
## passed; the one JSON line carries the evidence (seed, result, simulated seconds, eras,
## counters, wall milliseconds) that tests/test_ai_match_smoke.py folds into the release log.

const BATTLE_SCENE := preload("res://scenes/battle.tscn")

## One simulated step: the step the game itself runs at, so both AIs see the same clock a
## player's match runs on.
const DT := 1.0 / 60.0

## Fixed seed: the smoke must play the same match on every host.
const SEED := 12345

## The target game-minute a smoke pass falls back to when no base falls: the match's own hard
## ceiling from game/data/balance.json (match.time_limit_seconds, 1080 s = 18 min).
const TARGET_GAME_MINUTES := 18.0

var _started := false


func _process(_delta: float) -> bool:
	# The suites run on the first frame rather than in _initialize(): nodes added during
	# _initialize are not sent NOTIFICATION_READY, so a scene instantiated there has no
	# built children and the match would not be the real one.
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	var seed_value := SEED
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--seed="):
			seed_value = int(arg.split("=")[1])
	print("ai_match_smoke: seed=%d (both sides AI, default tier)" % seed_value)

	var data := GameData.shared()
	check(data.ok(), "the game data loads", str(data.errors))
	var tier_id := data.difficulty_default()
	check(tier_id != "", "the default difficulty tier is declared", tier_id)
	if not data.ok() or tier_id == "":
		_report(seed_value, tier_id, {})
		return

	var battle := BATTLE_SCENE.instantiate() as Battle
	battle.setup({"seed": seed_value, "no_hud": true, "player_ai": true, "enemy_ai": true,
		"show_effects": false, "audio": false, "difficulty": tier_id})
	root.add_child(battle)
	var limit := float(battle.data.balance.get("match", {}).get("time_limit_seconds", 1080.0))
	var target := minf(TARGET_GAME_MINUTES * 60.0, limit)

	# The accelerated part: the real step() in a tight loop with no frame waits, so a full
	# match runs in a fraction of the wall clock a playable run takes.
	var eras := {Battle.SIDE_PLAYER: 0, Battle.SIDE_ENEMY: 0}
	var transitions := 0
	var guard := 0
	var max_steps := int((limit + 120.0) / DT)
	var wall_start := Time.get_ticks_msec()
	while not battle.ended and guard < max_steps:
		battle.step(DT)
		guard += 1
		for side in Battle.SIDES:
			var era := battle.era_index(side)
			if era > int(eras[side]):
				transitions += 1
				eras[side] = era
	var wall_ms := Time.get_ticks_msec() - wall_start

	var snap := battle.snapshot()
	var time := float(snap["time"])
	var result := String(snap["result"])
	var player: Dictionary = snap["sides"]["player"]
	var enemy: Dictionary = snap["sides"]["enemy"]
	var trained := int(player["trained"]) + int(enemy["trained"])
	var kills := int(player["kills"]) + int(enemy["kills"])
	var lost := int(player["lost"]) + int(enemy["lost"])

	check(battle.ended or time >= target,
		"the match reaches its end state or the target game-minute",
		"ended=%s time=%.2fs target=%.2fs" % [str(battle.ended), time, target])
	check(not battle.ended or result != "", "an ended match reports a result", result)
	check(transitions > 0, "the match runs through at least one era transition",
		"transitions=%d" % transitions)
	check(trained > 0 and kills > 0, "combat happened (units trained and units killed)",
		"trained=%d kills=%d lost=%d" % [trained, kills, lost])

	var evidence := {
		"result": result,
		"ended": battle.ended,
		"match_time_seconds": snappedf(time, 0.01),
		"time_limit_seconds": limit,
		"target_game_minutes": snappedf(target / 60.0, 0.01),
		"era_transitions": transitions,
		"era_by_side": {
			"player": int(eras[Battle.SIDE_PLAYER]),
			"enemy": int(eras[Battle.SIDE_ENEMY]),
		},
		"trained": trained,
		"kills": kills,
		"lost": lost,
		"per_side": {
			"player": _side_evidence(player),
			"enemy": _side_evidence(enemy),
		},
		"steps": guard,
		"wall_ms": wall_ms,
	}
	battle.queue_free()
	await process_frame
	await process_frame
	_report(seed_value, tier_id, evidence)


func _side_evidence(side: Dictionary) -> Dictionary:
	return {
		"era": int(side.get("era", 0)),
		"trained": int(side.get("trained", 0)),
		"kills": int(side.get("kills", 0)),
		"lost": int(side.get("lost", 0)),
		"base_health": int(side.get("base_health", 0)),
	}


func _report(seed_value: int, tier_id: String, evidence: Dictionary) -> void:
	var line := summary("ai_match_smoke")
	line["seed"] = seed_value
	line["tier"] = tier_id
	line["evidence"] = evidence
	print(JSON.stringify(line))
	quit(0 if failures.is_empty() else 1)
