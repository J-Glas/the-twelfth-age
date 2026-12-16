extends "res://tests/test_harness.gd"

## Focused web-HUD regression for the 2026-12-16 crunch.
## godot --headless --path game --script res://tests/hud_crunch_check.gd

var _geometry: Array = []
var _resolution := Vector2i.ZERO


func _initialize() -> void:
	_run()


func _run() -> void:
	check(BattleHud.ROSTER_MAX_COLUMNS >= 4, "HUD roster supports four unit columns")
	for resolution in [Vector2i(1280, 720), Vector2i(1920, 1080)]:
		await _check_resolution(resolution)
	await _check_card_semantics()
	await _check_four_card_roster()
	await _check_speed_controls()
	_check_speed_restart()
	await _check_live_key_contract()
	print("HUD_GEOMETRY ", JSON.stringify(_geometry))
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--out="):
			var file := FileAccess.open(argument.substr(6), FileAccess.WRITE)
			if file == null:
				printerr("cannot write HUD geometry: " + argument.substr(6))
				failures.append("geometry output could not be written")
			else:
				file.store_string(JSON.stringify({"geometry": _geometry}, "\t"))
				file.close()
	print(JSON.stringify(summary("hud_crunch")))
	quit(0 if failures.is_empty() else 1)


func _check_resolution(resolution: Vector2i) -> void:
	_resolution = resolution
	# Headless windows cannot be resized reliably. A SubViewport is the actual canvas
	# the web build sizes, so measure the same anchors at each required pixel size.
	var canvas := SubViewport.new()
	canvas.size = resolution
	root.add_child(canvas)
	await process_frame
	var battle = (load("res://scenes/battle.tscn") as PackedScene).instantiate() as Node
	battle.setup({"seed": 472, "no_hud": false, "player_ai": false, "enemy_ai": false})
	canvas.add_child(battle)
	for _frame in range(4):
		await process_frame
	battle.set_process(false)
	battle.hud.set_process(false)
	battle.hud._refresh()
	await process_frame
	_check_bounds(battle.hud, Rect2(Vector2.ZERO, Vector2(resolution)))
	_check_bounds(battle.hud.find_child("BottomBar", true, false), Rect2(Vector2.ZERO, Vector2(resolution)))
	var corner := battle.hud.find_child("CornerControls", true, false) as Control
	var status := battle.hud.find_child("StatusStrip", true, false) as Control
	check(corner != null and status != null and not corner.get_global_rect().intersects(status.get_global_rect()),
		"HUD %s top controls do not overlap" % resolution)
	check(corner != null and corner.get_global_rect().end.x <= resolution.x,
		"HUD %s right controls stay in viewport" % resolution)
	for name in ["RosterScroll", "TurretRow", "QueueRow"]:
		var node := battle.hud.find_child(name, true, false) as Control
		check(node != null and node.get_global_rect().end.x <= resolution.x,
			"HUD %s %s stays in viewport" % [resolution, name])
	battle.free()
	canvas.free()
	await process_frame


func _check_bounds(node: Node, viewport: Rect2) -> void:
	if node is Control:
		var control := node as Control
		if control.is_visible_in_tree():
			var rect := control.get_global_rect()
			_geometry.append({"viewport": [_resolution.x, _resolution.y],
				"path": str(control.get_path()), "rect": [rect.position.x, rect.position.y,
				rect.size.x, rect.size.y]})
			check(viewport.encloses(rect), "HUD %s is inside viewport" % control.get_path(),
				str(rect))
	for child in node.get_children():
		_check_bounds(child, viewport)


func _check_card_semantics() -> void:
	var battle = (load("res://scenes/battle.tscn") as PackedScene).instantiate() as Node
	battle.setup({"seed": 473, "no_hud": false, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	await process_frame
	var card = battle.hud.roster_cards()[0]
	var badge := card.find_child("CostBadge", true, false) as Control
	var keycap := card.find_child("ShortcutKeycap", true, false) as Control
	check(badge != null and keycap != null, "unit card separates cost badge and shortcut keycap")
	if badge != null and keycap != null:
		check(not badge.get_global_rect().intersects(keycap.get_global_rect()),
			"cost badge and shortcut keycap do not overlap")
		check(badge.get_global_rect().position.y != keycap.get_global_rect().position.y,
			"cost badge and shortcut keycap use distinct positions")
		check(badge.size.x > keycap.size.x, "cost badge and shortcut keycap use distinct shapes")
		check((badge as Label).text.contains(str(card.cost)), "cost badge labels the price")
		check((keycap as Label).text == card.shortcut, "keycap labels only the shortcut")
	battle.free()


func _check_four_card_roster() -> void:
	# Exercise the real rebuild path with a fourth synthetic row, without changing
	# the canonical data files or leaving the shared singleton mutated.
	var canvas := SubViewport.new()
	canvas.size = Vector2i(1280, 720)
	root.add_child(canvas)
	var battle = (load("res://scenes/battle.tscn") as PackedScene).instantiate() as Node
	battle.setup({"seed": 475, "no_hud": false, "player_ai": false, "enemy_ai": false})
	canvas.add_child(battle)
	await process_frame
	var source: Dictionary = battle.data.unit_rows[0].duplicate(true)
	source["id"] = "synthetic_fourth"
	source["name"] = "Synthetic Fourth"
	battle.data.unit_rows.append(source)
	var keys: Array = battle.data.recruitment()["shortcut_keys"]
	keys.append("4")
	battle.hud._rebuild_roster()
	for _frame in range(3):
		await process_frame
	check(battle.hud.roster_cards().size() == 4, "HUD rebuild lays out four unit cards")
	_check_bounds(battle.hud._roster_scroll, Rect2(0, 0, 1280, 720))
	keys.pop_back()
	battle.data.unit_rows.pop_back()
	battle.free()
	canvas.free()


func _check_speed_controls() -> void:
	var battle = (load("res://scenes/battle.tscn") as PackedScene).instantiate() as Node
	battle.setup({"seed": 474, "no_hud": false, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	await process_frame
	var up := battle.hud.find_child("SpeedUp", true, false) as Button
	var down := battle.hud.find_child("SpeedDown", true, false) as Button
	check(up != null and down != null, "HUD exposes explicit speed up/down controls")
	if up != null and down != null:
		for _step in range(13):
			up.pressed.emit()
		check(is_equal_approx(float(battle.hud.game_speed()), 4.0), "speed up clamps at 4.00")
		check(is_equal_approx(battle.time_scale, 4.0), "speed up sets battle.time_scale to 4.00")
		down.pressed.emit()
		check(is_equal_approx(float(battle.hud.game_speed()), 3.75), "speed down uses a 0.25 step")
		check(is_equal_approx(battle.time_scale, 3.75), "speed down sets battle.time_scale to 3.75")
		for _step in range(20):
			down.pressed.emit()
		check(is_equal_approx(float(battle.hud.game_speed()), 1.0), "speed down clamps at 1.00")
		check(is_equal_approx(battle.time_scale, 1.0), "speed down sets battle.time_scale to 1.00")
	battle.free()


func _check_speed_restart() -> void:
	var battle := (load("res://scenes/battle.tscn") as PackedScene).instantiate() as Battle
	battle.setup({"seed": 476, "no_hud": false, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	battle.hud.set_game_speed(2.5)
	check(is_equal_approx(battle.time_scale, 2.5), "speed control changes battle.time_scale")
	check(is_equal_approx(float(battle.hud.game_speed()), battle.time_scale),
		"HUD game_speed reads battle.time_scale")
	check((battle.hud.find_child("SpeedReadout", true, false) as Button).text == "2.50x",
		"speed readout shows the changed battle.time_scale")
	battle.restart()
	battle.hud._refresh()
	check(is_equal_approx(battle.time_scale, 1.0), "restart resets battle.time_scale to 1.00")
	check(is_equal_approx(float(battle.hud.game_speed()), battle.time_scale),
		"HUD game_speed resynchronizes after restart")
	check((battle.hud.find_child("SpeedReadout", true, false) as Button).text == "1.00x",
		"HUD speed readout resynchronizes after restart")
	battle.free()


func _check_live_key_contract() -> void:
	var battle := (load("res://scenes/battle.tscn") as PackedScene).instantiate() as Battle
	battle.setup({"seed": 477, "no_hud": false, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	await process_frame
	battle.set_process(false)
	battle.hud.set_process(false)
	check(BattleHud.FIRST_RUN_HINT.contains("1-3 train")
		and BattleHud.FIRST_RUN_HINT.contains("Q/W/T turret")
		and BattleHud.FIRST_RUN_HINT.contains("Space special")
		and BattleHud.FIRST_RUN_HINT.contains("R era")
		and BattleHud.FIRST_RUN_HINT.contains("Esc pause"), "first-run hint uses canonical controls")
	var keys_hint := battle.hud.find_child("KeysHint", true, false) as Label
	check(keys_hint != null and keys_hint.text.contains("1-3 Train")
		and keys_hint.text.contains("Q/W/T Turret") and keys_hint.text.contains("Space Special")
		and keys_hint.text.contains("R Era") and keys_hint.text.contains("Esc Pause"),
		"pause-sheet key hint uses canonical controls")
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 10000.0
	battle.economy[Battle.SIDE_PLAYER]["experience"] = 10000.0

	var queued_before := battle.queue_of(Battle.SIDE_PLAYER).size()
	for code in [KEY_1, KEY_2, KEY_3]:
		await _press_key(battle.hud, code)
	check(battle.queue_of(Battle.SIDE_PLAYER).size() == queued_before + 3,
		"live keys 1/2/3 train the three era units")
	battle.economy[Battle.SIDE_PLAYER]["queue"].clear()

	for slot in range(3):
		battle.hud._turret_unlock_ms = 0
		await _press_key(battle.hud, [KEY_Q, KEY_W, KEY_T][slot])
		check(battle.turrets_of(Battle.SIDE_PLAYER).size() == slot + 1,
			"live key %s buys turret choice %d" % [["Q", "W", "T"][slot], slot])

	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 200.0
	var supplies_before := battle.supplies(Battle.SIDE_PLAYER)
	await _press_key(battle.hud, KEY_E)
	check(battle.turrets_of(Battle.SIDE_PLAYER).size() == 2,
		"live E sells the oldest mounted turret")
	check(battle.supplies(Battle.SIDE_PLAYER) > supplies_before, "live E refunds turret gold")

	battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 2300.0)
	battle.economy[Battle.SIDE_PLAYER]["special_cooldown"] = 0.0
	await _press_key(battle.hud, KEY_SPACE)
	check(battle.special_ready(Battle.SIDE_PLAYER) < 0.05,
		"live Space fires the era special without pausing")
	check(not battle.paused, "live Space leaves the match running")

	var era_before := battle.era_index(Battle.SIDE_PLAYER)
	check(bool(battle.can_advance_era(Battle.SIDE_PLAYER)["ok"]), "live-key scenario can advance the era",
		str(battle.can_advance_era(Battle.SIDE_PLAYER)))
	await _press_key(battle.hud, KEY_R)
	check(battle.era_index(Battle.SIDE_PLAYER) == era_before + 1, "live R advances the era")
	await _press_key(battle.hud, KEY_ESCAPE)
	check(battle.paused, "live Esc pauses the match")
	await _press_key(battle.hud, KEY_ESCAPE)
	check(not battle.paused, "live Esc resumes the match")

	var enter := InputEventKey.new()
	enter.keycode = KEY_ENTER
	enter.physical_keycode = KEY_ENTER
	enter.pressed = true
	battle.hud._input(enter)
	check(battle.get_viewport().is_input_handled(), "Enter shortcut is consumed before focused buttons")
	battle.free()


func _press_key(hud: BattleHud, code: Key) -> void:
	var event := InputEventKey.new()
	event.keycode = code
	event.physical_keycode = code
	event.pressed = true
	Input.parse_input_event(event)
	await process_frame
	hud._handle_keys()
	event.pressed = false
	Input.parse_input_event(event)
	await process_frame
	hud._handle_keys()
