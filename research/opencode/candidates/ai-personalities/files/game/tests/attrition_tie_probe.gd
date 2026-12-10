extends SceneTree

## PT-R07 game-side probe: who falls when attrition meets an exact tie?
##
## Run (unpatched and patched trees, same seeds):
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/attrition_tie_probe.gd -- --seeds=12
##
## The scenario is the honest minimal case for the tie rule: both sides passive,
## no units, both bases untouched. Attrition starts at its data-declared time and
## decays both pools equally, so the falling step arrives with exactly equal
## fractions - the one state where the shipped `<=` comparison resolves the match
## by lane position. The probe records which side's base fell, per seed, and
## asserts nothing: it is a measurement, and the patch that fixes PT-R07 is the
## one that turns a 12/12 player-side column into a seeded coin flip.

const DT := 1.0 / 60.0

var _started := false


func _process(_delta: float) -> bool:
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	var seed_count := 12
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--seeds="):
			seed_count = int(arg.split("=")[1])
	var rows: Array = []
	var player_fell := 0
	var enemy_fell := 0
	for s in range(1, seed_count + 1):
		var scene: PackedScene = load("res://scenes/battle.tscn")
		var node := scene.instantiate()
		var battle := node as Battle
		battle.setup({"seed": s, "no_hud": true, "player_ai": false,
			"enemy_ai": false})
		root.add_child(battle)
		var limit := float(battle.data.balance.get("match", {}).get(
			"time_limit_seconds", 600)) + 20.0
		var guard := int(limit / DT) + 8
		while not battle.ended and guard > 0:
			battle.step(DT)
			guard -= 1
		var who := "none"
		if battle.result == "defeat":
			who = "player"
			player_fell += 1
		elif battle.result == "victory":
			who = "enemy"
			enemy_fell += 1
		rows.append({
			"seed": s,
			"who_fell": who,
			"duration": snappedf(battle.match_time, 0.01),
		})
		battle.free()
	print(JSON.stringify({
		"what": "which side's base falls when attrition meets an exact tie, "
			+ "per seed, both sides passive and untouched",
		"seeds": seed_count,
		"player_fell": player_fell,
		"enemy_fell": enemy_fell,
		"rows": rows,
	}))
	quit(0)
