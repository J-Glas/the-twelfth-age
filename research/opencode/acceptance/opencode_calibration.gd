extends SceneTree

## Calibration probe: run the shipped AI against itself on fixed seeds and print a compact
## result per seed. Compare with the simulator's LegacyPolicy runs, not with a candidate.
##
##   ..\age-evolution\tools\godot\Godot_v4.7.2-stable_win64_console.exe --headless ^
##       --path game --script res://tests/opencode_calibration.gd

var started := false


func _process(_delta: float) -> bool:
	if not started:
		started = true
		_run()
	return false


func _run() -> void:
	var rows: Array = []
	for seed in [1, 2, 3, 4, 5]:
		var scene: PackedScene = load("res://scenes/battle.tscn")
		var battle = scene.instantiate()
		battle.setup({"seed": seed, "no_hud": true, "player_ai": true, "enemy_ai": true})
		root.add_child(battle)
		var guard := 0
		while not battle.ended and guard < 620 * 60:
			battle.step(1.0 / 60.0)
			guard += 1
		var snap: Dictionary = battle.snapshot()
		rows.append({
			"seed": seed,
			"result": battle.result,
			"duration": snap["time"],
			"ended_by": snap.get("ended_by", ""),
			"player_era": snap["sides"]["player"]["era"],
			"enemy_era": snap["sides"]["enemy"]["era"],
			"player_units": snap["sides"]["player"]["units"],
			"enemy_units": snap["sides"]["enemy"]["units"],
			"player_base": snap["sides"]["player"]["base_health"],
			"enemy_base": snap["sides"]["enemy"]["base_health"],
		})
		battle.free()
	print(JSON.stringify({"suite": "opencode_calibration", "rows": rows}))
	quit(0)
