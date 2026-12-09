extends SceneTree

## Capture a screenshot of a real, rendered frame (REQ-C04, D02, D03, E02).
##
## A headless run cannot produce this: it has no rasteriser, so `get_image()` returns
## nothing meaningful. This script runs with a window, advances the real battle simulation,
## lets the engine draw, and writes a PNG.
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --path game \
##       --script res://tests/capture.gd -- --scene=battle --out=reports/gameplay_screenshot.png --sim=45
##
## Arguments:
##   --scene=menu|credits|battle   which scene to capture (default: battle)
##   --out=PATH            output file, relative to the project's parent directory
##   --sim=SECONDS         simulated match time before the capture (default: 45)

var _target: String = "battle"
var _out: String = "reports/gameplay_screenshot.png"
var _sim_seconds: float = 45.0
var _frames: int = 0
var _battle: Battle = null


func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--scene="):
			_target = arg.split("=")[1]
		elif arg.begins_with("--out="):
			_out = arg.split("=")[1]
		elif arg.begins_with("--sim="):
			_sim_seconds = float(arg.split("=")[1])


func _process(_delta: float) -> bool:
	_frames += 1
	if _frames == 1:
		_build()
		return false
	if _frames == 3:
		# The engine has now drawn the built scene at least once.
		var image := root.get_texture().get_image()
		var path := ProjectSettings.globalize_path("res://").path_join("../").path_join(_out)
		path = path.simplify_path()
		var error := image.save_png(path)
		if error == OK:
			print("captured %s (%dx%d)" % [path, image.get_width(), image.get_height()])
		else:
			print("capture failed: error %d" % error)
		return true
	return false


func _build() -> void:
	if _target == "menu":
		var scene: PackedScene = load("res://scenes/main_menu.tscn")
		root.add_child(scene.instantiate())
		return
	if _target == "credits":
		var credits: PackedScene = load("res://scenes/credits.tscn")
		root.add_child(credits.instantiate())
		return
	var packed: PackedScene = load("res://scenes/battle.tscn")
	var node := packed.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 4, "player_ai": true, "enemy_ai": true, "no_hud": false})
	root.add_child(battle)
	_battle = battle
	# Advance the real simulation so the capture shows combat, not two bases staring at an
	# empty field. _process on the battle advances the state and syncs the views.
	var step := 1.0 / 60.0
	var elapsed := 0.0
	while elapsed < _sim_seconds and not battle.ended:
		battle._process(step)
		elapsed += step
	print("simulated %ss: %s" % [str(elapsed), JSON.stringify(battle.snapshot())])
