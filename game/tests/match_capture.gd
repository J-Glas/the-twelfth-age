extends "res://tests/match_duration.gd"

## Render one default-tier match using the pacing suite's player and simulation clock.
var _battle: Battle
var _timer := 0.0
var _paths := PackedStringArray()
var _checkpoint := 0
var _drawing := false


func _process(_delta: float) -> bool:
	if _drawing:
		return false
	if _battle == null:
		_paths = OS.get_cmdline_user_args()
		if _paths.size() != 3 or DisplayServer.get_name() == "headless":
			push_error("Match capture requires a rendering display and three output paths")
			quit(1)
			return false
		root.gui_disable_input = true
		seed(37)
		_battle = BATTLE_SCENE.instantiate() as Battle
		_battle.setup({"seed": 37, "player_ai": false, "enemy_ai": true,
			"difficulty": GameData.shared().difficulty_default(), "show_effects": false})
		root.add_child(_battle)
		_battle.set_process(false)
		_battle.set_process_unhandled_input(false)
		_capture(_battle.camera_min())
		return false

	# Yield regularly so the renderer can update animations and retire queued nodes.
	for tick in range(15):
		_timer = _step_default_match(_battle, _timer)
		if _battle.ended:
			push_error("Match ended before checkpoint %d" % _checkpoint)
			quit(1)
			return false
		var era := _battle.era_index(Battle.SIDE_PLAYER)
		if _checkpoint == 1 and era == 1:
			_capture(_battle.lane_width() * 0.5)
			return false
		if _checkpoint == 2 and era >= 2:
			for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
				var base := _battle.base_of(side)
				if base.health <= base.max_health * 0.5:
					_capture(base.x)
					return false
	_battle._sync_views()
	return false


func _capture(camera_x: float) -> void:
	_drawing = true
	_battle.set_camera_x(camera_x)
	_battle._sync_views()
	_battle._refresh_structure_damage()
	_battle.hud._refresh()
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	var path := _paths[_checkpoint]
	if image == null or image.is_empty() or image.save_png(path) != OK:
		push_error("Could not save " + path)
		quit(1)
		return
	print("captured %s at %.2fs, player era %d" % [
		path, _battle.match_time, _battle.era_index(Battle.SIDE_PLAYER)])
	_checkpoint += 1
	if _checkpoint == _paths.size():
		quit()
	else:
		_drawing = false
