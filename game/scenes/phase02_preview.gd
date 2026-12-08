extends Node2D

## Phase 02 visual comparison preview.
##
## Left: AI-generated frame animation (8-frame walk from the same reference).
## Right: the reusable Skeleton2D rig driven by a JSON animation preset.
## Both are shown at 48 / 64 / 96 / 128 px character height, at several speeds,
## in blue and orange team variants, with frame stepping, so the two approaches
## can be judged at gameplay resolution instead of at generation resolution.
##
## Keys: 1-4 size, Q/W/E animation, B/O team, [ ] speed, SPACE pause,
##       LEFT/RIGHT frame step, C toggles side-by-side, S saves a PNG.
##
## Capture (for the report artefacts):
##   godot --path game res://scenes/phase02_preview.tscn -- --capture=rig --anim=walk --frames=8 --out=../reports/_rigcap

const RIG_PATH := "res://data/rigs/humanoid_side.json"
const SkeletalRigScript = preload("res://scripts/skeletal_rig.gd")
const ANIM_NODE := {
	"walk": "walk8", "idle": "idle4", "attack": "attack5",
}
const ANIM_FRAMES := {"walk": 8, "idle": 4, "attack": 5}
const CHAR_UNIT := 192.0        # authored height of the AI frames (normalised)
const RIG_UNIT := 184.0         # authored height of the skeletal rig (hip -78, head top -184)
const AI_GROUND_IN_CELL := 250.0
const AI_CELL := 256.0

var sizes := [48, 64, 96, 128]
var speeds := [0.25, 0.5, 1.0, 2.0]
var size_index := 1
var speed_index := 2
var anims := ["walk", "idle", "attack"]
var anim_index := 0
var team := "blue"
var paused := false
var frame_step_hold := false
var side_by_side := true

var ai_sprite: Sprite2D
var rig
var ai_frames: Array = []
var ai_clock := 0.0
var hud: Label
var ground: Line2D

var capture_mode := ""
var capture_out := "user://capture"
var capture_frames := 0


func _ready() -> void:
	var args := _parse_args(OS.get_cmdline_user_args())
	capture_mode = args.get("capture", "")
	if capture_mode != "":
		_run_capture(args)
		return

	_build_world()
	_build_hud()
	_apply_selection()


func _parse_args(list: PackedStringArray) -> Dictionary:
	var out := {}
	for a in list:
		var s := String(a)
		if s.begins_with("--") and s.contains("="):
			var kv := s.substr(2).split("=", true, 1)
			out[kv[0]] = kv[1]
	return out


func _build_world() -> void:
	var bg: ColorRect = ColorRect.new()
	bg.color = Color(0.93, 0.91, 0.87)
	bg.size = Vector2(1280, 720)
	bg.z_index = -20
	add_child(bg)

	ground = Line2D.new()
	ground.default_color = Color(0.55, 0.5, 0.44)
	ground.width = 2.0
	ground.add_point(Vector2(40, 620))
	ground.add_point(Vector2(1240, 620))
	add_child(ground)

	ai_sprite = Sprite2D.new()
	ai_sprite.centered = false
	add_child(ai_sprite)

	rig = SkeletalRigScript.new()
	rig.name = "SkeletalRig"
	add_child(rig)
	rig.build(RIG_PATH, team)
	if not rig.warnings.is_empty():
		print("rig warnings: ", rig.warnings)


func _build_hud() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	hud = Label.new()
	hud.position = Vector2(24, 16)
	hud.add_theme_color_override("font_color", Color(0.15, 0.13, 0.11))
	hud.text = ""
	layer.add_child(hud)
	var bg: ColorRect = ColorRect.new()
	bg.color = Color(0.93, 0.91, 0.87)
	bg.size = Vector2(1280, 60)
	bg.z_index = -1
	layer.add_child(bg)
	bg.position = Vector2(0, 0)


func _load_ai_frames() -> void:
	ai_frames = []
	var name: String = ANIM_NODE.get(anims[anim_index], "walk8")
	var dir := "res://assets/phase02/ai_anim/%s" % name
	for i in ANIM_FRAMES.get(anims[anim_index], 8):
		var p := "%s/%s_%02d.png" % [dir, name, i]
		if ResourceLoader.exists(p):
			ai_frames.append(load(p))
	ai_clock = 0.0
	if not ai_frames.is_empty():
		ai_sprite.texture = ai_frames[0]
	rig.set_preset(anims[anim_index])


func _apply_selection() -> void:
	_load_ai_frames()
	rig.badge.visible = true
	rig.playing = not paused
	rig.speed_multiplier = speeds[speed_index]
	var s: float = float(sizes[size_index]) / CHAR_UNIT
	ai_sprite.scale = Vector2(s, s)
	rig.scale = Vector2.ONE * (float(sizes[size_index]) / RIG_UNIT)
	ai_sprite.position = Vector2(320 - AI_CELL * 0.5 * s, 620 - AI_GROUND_IN_CELL * s)
	rig.position = Vector2(900, 620)
	ai_sprite.visible = true
	rig.visible = side_by_side or capture_mode == "rig"
	if not side_by_side:
		ai_sprite.visible = false
		rig.position = Vector2(640, 620)
	_update_hud()


func _update_hud() -> void:
	if hud == null:
		return
	hud.text = "Phase 02 comparison   |   %s   %d px   speed %.2fx   team %s   %s\n1-4 size   Q/W/E anim   B/O team   [ ] speed   SPACE pause   LEFT/RIGHT step   C layout   S save png" % [
		anims[anim_index], sizes[size_index], speeds[speed_index], team,
		"paused" if paused else "playing"]


func _process(delta: float) -> void:
	if capture_mode != "":
		return
	if not paused and not ai_frames.is_empty():
		var n: int = ai_frames.size()
		var fps: float = 10.0 * float(speeds[speed_index])
		ai_clock += delta * fps
		var idx: int = int(ai_clock) % n
		ai_sprite.texture = ai_frames[idx]
	elif not ai_frames.is_empty():
		if ai_sprite.texture == null:
			ai_sprite.texture = ai_frames[0]
	rig.playing = not paused


func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventKey) or not event.pressed:
		return
	var k: int = event.keycode
	match k:
		KEY_1: size_index = 0
		KEY_2: size_index = 1
		KEY_3: size_index = 2
		KEY_4: size_index = 3
		KEY_Q: anim_index = 0
		KEY_W: anim_index = 1
		KEY_E: anim_index = 2
		KEY_B: _set_team("blue")
		KEY_O: _set_team("orange")
		KEY_BRACKETLEFT: speed_index = maxi(0, speed_index - 1)
		KEY_BRACKETRIGHT: speed_index = mini(speeds.size() - 1, speed_index + 1)
		KEY_SPACE: paused = not paused; rig.playing = not paused
		KEY_C: side_by_side = not side_by_side
		KEY_LEFT: _step_frame(-1)
		KEY_RIGHT: _step_frame(1)
		KEY_S: _save_png("user://phase02_preview.png")
		_: return
	_apply_selection()


func _set_team(t: String) -> void:
	team = t
	rig.queue_free()
	rig = SkeletalRigScript.new()
	rig.name = "SkeletalRig"
	add_child(rig)
	rig.build(RIG_PATH, team)
	rig.set_preset(anims[anim_index])


func _step_frame(dir: int) -> void:
	paused = true
	rig.playing = false
	var n: int = int(ANIM_FRAMES.get(anims[anim_index], 8))
	var cur: int = rig.frame_count() - 1
	var pos: float = rig.time / maxf(0.001, rig.animation_length()) * float(rig.frame_count())
	rig.set_frame((int(floor(pos)) + dir + n) % n)
	if not ai_frames.is_empty():
		ai_clock = fmod(float(ai_clock) + float(dir), float(ai_frames.size()))
		if ai_clock < 0.0:
			ai_clock += float(ai_frames.size())
		ai_sprite.texture = ai_frames[int(ai_clock) % ai_frames.size()]


func _save_png(path: String) -> void:
	await RenderingServer.frame_post_draw
	var img: Image = get_viewport().get_texture().get_image()
	img.save_png(path)
	print("saved ", path, " ", img.get_size())


func _run_capture(args: Dictionary) -> void:
	capture_out = String(args.get("out", "user://rigcap"))
	if capture_mode == "screen":
		await _capture_screen(args)
		return
	capture_frames = int(args.get("frames", "8"))
	anim_index = anims.find(String(args.get("anim", "walk")))
	if anim_index < 0:
		anim_index = 0
	team = String(args.get("team", "blue"))
	DirAccess.make_dir_recursive_absolute(capture_out)

	await get_tree().process_frame

	ground = Line2D.new()
	ground.default_color = Color(0.55, 0.5, 0.44)
	ground.width = 2.0
	ground.add_point(Vector2(0, 600))
	ground.add_point(Vector2(1280, 600))
	add_child(ground)

	var bg: ColorRect = ColorRect.new()
	bg.color = Color(0.93, 0.91, 0.87)
	bg.size = Vector2(1280, 720)
	bg.z_index = -10
	add_child(bg)

	if capture_mode == "rig":
		rig = SkeletalRigScript.new()
		add_child(rig)
		rig.build(RIG_PATH, team)
		rig.set_preset(anims[anim_index])
		rig.playing = false
		rig.position = Vector2(640, 600)
	else:
		ai_sprite = Sprite2D.new()
		ai_sprite.centered = false
		add_child(ai_sprite)
		_load_ai_frames_for_capture()

	var n: int = capture_frames if capture_frames > 0 else 8
	for i in n:
		if capture_mode == "rig":
			rig.set_frame(i)
		else:
			ai_sprite.texture = ai_frames[i % ai_frames.size()]
		await RenderingServer.frame_post_draw
		await RenderingServer.frame_post_draw
		var img2: Image = get_viewport().get_texture().get_image()
		img2.save_png("%s/%s_%s_%02d.png" % [capture_out, capture_mode, anims[anim_index], i])
		print("captured frame ", i)
	print("capture done: ", capture_out)
	get_tree().quit()


func _capture_screen(args: Dictionary) -> void:
	_build_world()
	_build_hud()
	_apply_selection()
	size_index = 2
	anim_index = anims.find(String(args.get("anim", "walk")))
	if anim_index < 0:
		anim_index = 0
	speed_index = speeds.find(1.0)
	_apply_selection()
	paused = true
	for i in 2:
		await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var img: Image = get_viewport().get_texture().get_image()
	DirAccess.make_dir_recursive_absolute(capture_out)
	img.save_png("%s/preview_%s.png" % [capture_out, anims[anim_index]])
	print("screenshot saved")
	get_tree().quit()


func _load_ai_frames_for_capture() -> void:
	ai_frames = []
	var name: String = ANIM_NODE.get(anims[anim_index], "walk8")
	for i in ANIM_FRAMES.get(anims[anim_index], 8):
		var p := "res://assets/phase02/ai_anim/%s/%s_%02d.png" % [name, name, i]
		if ResourceLoader.exists(p):
			ai_frames.append(load(p))
	ai_sprite.scale = Vector2.ONE
	ai_sprite.position = Vector2(640 - AI_CELL * 0.5, 600 - AI_GROUND_IN_CELL)
