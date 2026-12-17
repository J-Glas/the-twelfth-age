extends SceneTree

## Issue #238 evidence probe: isolated mega travel plus default-tier scripted matches.
## Run headless:
##   godot --headless --path game --script res://tests/mega_movement_probe.gd

const DT := 1.0 / 60.0
const MEGA_IDS: Array[String] = ["cyber_brute", "orbital_colossus", "titan_walker"]
const MATCH_SEEDS: Array[int] = [11, 23, 37]
const PLAYER_INTERVAL := 0.75

var _started := false


func _process(_delta: float) -> bool:
	if not _started:
		_started = true
		_run()
	return false


func _new_battle(seed_value: int, enemy_ai: bool) -> Battle:
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var battle := scene.instantiate() as Battle
	battle.setup({"seed": seed_value, "no_hud": true, "player_ai": false,
		"enemy_ai": enemy_ai, "show_effects": false,
		"difficulty": GameData.shared().difficulty_default()})
	root.add_child(battle)
	return battle


func _run() -> void:
	var arrivals: Array = []
	for unit_id in MEGA_IDS:
		var battle := _new_battle(7, false)
		var unit := battle.spawn_unit_at(Battle.SIDE_PLAYER, unit_id,
			float(battle.data.balance["battlefield"]["player_spawn_x"]))
		var base := battle.base_of(Battle.SIDE_ENEMY)
		unit.health = 1.0e9
		unit.max_health = 1.0e9
		base.health = 1.0e9
		base.max_health = 1.0e9
		var midpoint := battle.lane_width() * 0.5
		var midpoint_at := -1.0
		var base_at := -1.0
		while battle.match_time < 300.0 and unit.alive:
			battle.step(DT)
			if midpoint_at < 0.0 and unit.x >= midpoint:
				midpoint_at = battle.match_time
			var gap := absf(base.x - unit.x) - (base.radius + unit.radius)
			if gap <= unit.attack_range:
				base_at = battle.match_time
				break
		arrivals.append({
			"unit_id": unit_id,
			"move_speed": unit.move_speed,
			"stride_length": unit.stride_length,
			"midline_seconds": snappedf(midpoint_at, 0.01),
			"base_range_seconds": snappedf(base_at, 0.01),
			"arrived": base_at > 0.0,
		})
		battle.free()

	var matches: Array = []
	for seed_value in MATCH_SEEDS:
		var battle := _new_battle(seed_value, true)
		var timer := 0.0
		var mega := {}
		for unit_id in MEGA_IDS:
			mega[unit_id] = {"spawned": false, "midline": false,
				"fought": false, "base_target": false}
		var limit := float(battle.data.balance["match"]["time_limit_seconds"]) + 30.0
		while not battle.ended and battle.match_time < limit:
			battle.step(DT)
			timer -= DT
			if timer <= 0.0 and not battle.ended:
				_drive_player(battle)
				timer = PLAYER_INTERVAL
			for fighter in battle.entities:
				if fighter.kind != "unit" or not mega.has(fighter.unit_id):
					continue
				var row: Dictionary = mega[fighter.unit_id]
				row["spawned"] = true
				var midpoint := battle.lane_width() * 0.5
				var reached: bool = fighter.x >= midpoint if fighter.side == Battle.SIDE_PLAYER \
					else fighter.x <= midpoint
				row["midline"] = bool(row["midline"] or reached)
				row["fought"] = bool(row["fought"] or fighter.target != null)
				row["base_target"] = bool(row["base_target"]
					or (fighter.target != null and fighter.target.kind == "base"))
		var ended_on_base := battle.ended and (
			battle.base_of(Battle.SIDE_PLAYER).health <= 0.0
			or battle.base_of(Battle.SIDE_ENEMY).health <= 0.0)
		matches.append({
			"seed": seed_value,
			"tier": battle.data.difficulty_default(),
			"result": battle.result,
			"seconds": snappedf(battle.match_time, 0.01),
			"ended_on_base": ended_on_base,
			"player_era": battle.era_index(Battle.SIDE_PLAYER),
			"enemy_era": battle.era_index(Battle.SIDE_ENEMY),
			"mega": mega,
		})
		battle.free()

	var report := {
		"suite": "issue238_mega_movement",
		"what": "isolated spawn-to-enemy-base travel and default-tier scripted match outcomes",
		"arrivals": arrivals,
		"matches": matches,
	}
	print(JSON.stringify(report))
	var ok := true
	for row in arrivals:
		ok = ok and bool(row["arrived"])
	for row in matches:
		ok = ok and bool(row["ended_on_base"])
	quit(0 if ok else 1)


func _drive_player(battle: Battle) -> void:
	if bool(battle.can_use_special(Battle.SIDE_PLAYER)["ok"]):
		battle.use_special(Battle.SIDE_PLAYER)
	if bool(battle.can_advance_era(Battle.SIDE_PLAYER)["ok"]):
		battle.advance_era(Battle.SIDE_PLAYER)
		return
	var roster: Array = battle.data.roster(battle.era_index(Battle.SIDE_PLAYER)).duplicate()
	roster.sort_custom(func(a, b) -> bool:
		return float(battle.data.unit(String(a)).get("cost", 0)) \
			> float(battle.data.unit(String(b)).get("cost", 0)))
	for unit_id in roster:
		if bool(battle.can_train(Battle.SIDE_PLAYER, String(unit_id))["ok"]):
			battle.train_unit(Battle.SIDE_PLAYER, String(unit_id))
			return
