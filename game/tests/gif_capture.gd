extends SceneTree

## -Interactive MP4 capture for the PR #202 gameplay preview (preview/<head>.mp4).
##
## A headless run has no rasteriser, so this harness only runs windowed: the
## explicit -Interactive pass of tests/release_screenshots.py (non-headless,
## --fixed-fps 60) rather than a --headless CI run. It builds the real battle
## scene, spawns a mixed Stone Age lineup on both sides near the lane centre
## so contact, ranged attacks and hit effects happen within seconds, saves
## one PNG every --every engine frames for --seconds of match time, and fires
## the player's meteor special part-way through (--special-at engine frame)
## so strikes and hit FX are on screen. Both side AIs stay off and era XP is
## cleared each frame, so the era, background and camera stay put for the
## whole capture; assemble the PNGs into preview/<head>.mp4 with FFmpeg.
## --unit-id=<id> instead isolates one unit in its own era for movement evidence.
##
## Run (PowerShell, Windows Godot console):
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --path game --fixed-fps 60 \
##       --resolution 1280x720 --windowed --position -4000,-4000 \
##       --script res://tests/gif_capture.gd -- \
##       --outdir=<abs-or-rel-frame-dir> --every=2 --seconds=6 --special-at=270

var _battle: Battle = null
var _started := false
var _drawing := false
var _frame := 0
var _captured := 0
var _every := 8
var _total_frames := 480
var _special_at := 360
var _special_done := false
var _outdir := ""
var _center_camera := 0.0
var _unit_id := ""


func _process(_delta: float) -> bool:
	if _drawing:
		return false
	if not _started:
		return _start()
	_frame += 1
	for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
		if _battle.era_index(side) >= 0:
			_battle.economy[side]["experience"] = 0.0
	if not _special_done and _special_at >= 0 and _frame >= _special_at:
		_special_done = true
		_battle.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
		_battle.economy[Battle.SIDE_PLAYER]["special_cooldown"] = 0.0
		var fired: bool = _battle.use_special(Battle.SIDE_PLAYER)
		print("gif special fired at frame %d: %s" % [_frame, str(fired)])
	if _frame % _every == 0:
		_capture()
	return false


func _start() -> bool:
	var seconds := 8.0
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--outdir="):
			_outdir = arg.split("=", true, 1)[1]
		elif arg.begins_with("--every="):
			_every = maxi(1, int(arg.split("=")[1]))
		elif arg.begins_with("--seconds="):
			seconds = float(arg.split("=")[1])
		elif arg.begins_with("--special-at="):
			_special_at = int(arg.split("=")[1])
		elif arg.begins_with("--unit-id="):
			_unit_id = arg.split("=", true, 1)[1]
	_total_frames = int(seconds * 60.0)
	if _outdir == "" or DisplayServer.get_name() == "headless":
		push_error("MP4 capture requires a rendering display and --outdir")
		quit(1)
		return false
	DirAccess.make_dir_recursive_absolute(_outdir)
	root.gui_disable_input = true
	seed(4)
	var packed: PackedScene = load("res://scenes/battle.tscn")
	_battle = packed.instantiate() as Battle
	_battle.setup({"seed": 4, "player_ai": false, "enemy_ai": false, "no_hud": false})
	root.add_child(_battle)
	_started = true
	var center := _battle.lane_width() * 0.5
	_center_camera = _battle.camera_min() + (_battle.camera_max() - _battle.camera_min()) * 0.5
	if _unit_id != "":
		var target_era := int(_battle.data.unit(_unit_id).get("era_index", 0))
		for side in Battle.SIDES:
			while _battle.era_index(side) < target_era:
				_battle.economy[side]["experience"] = _battle.era_advance_experience(side)
				if not _battle.advance_era(side):
					break
		_battle.spawn_unit_at(Battle.SIDE_PLAYER, _unit_id, center - 220.0)
	else:
		var lineup := [["club_bearer", 140.0], ["stone_slinger", 250.0], ["cave_brute", 360.0]]
		for entry in lineup:
			_battle.spawn_unit_at(Battle.SIDE_PLAYER, str(entry[0]), center - float(entry[1]))
			_battle.spawn_unit_at(Battle.SIDE_ENEMY, str(entry[0]), center + float(entry[1]))
	_battle.set_camera_x(_center_camera)
	_battle._apply_camera()
	print("gif capture started: center=%0.1f camera=%0.1f frames=%d every=%d" % [
		center, _center_camera, _total_frames, _every])
	return false


func _capture() -> void:
	_drawing = true
	_battle.set_camera_x(_center_camera)
	_battle._apply_camera()
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	var path := "%s/frame_%04d.png" % [_outdir, _captured]
	if image == null or image.is_empty() or image.save_png(path) != OK:
		push_error("MP4 capture could not save " + path)
		quit(1)
		return
	_captured += 1
	_drawing = false
	if _frame >= _total_frames:
		print("gif capture done: %d frames" % _captured)
		quit()
