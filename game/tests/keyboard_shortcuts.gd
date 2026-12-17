extends "res://tests/test_harness.gd"

## Crunch 2026-12-16 keyboard contract: one key per action, and the in-game help is
## generated from that same map. Run headlessly:
##   godot --headless --path game --script res://tests/keyboard_shortcuts.gd

const Shortcuts := preload("res://scripts/keyboard_shortcuts.gd")
const Onboarding := preload("res://scenes/guide/onboarding.gd")
const GuideText := preload("res://scripts/guide/guide_text.gd")
const BATTLE_SCENE := preload("res://scenes/battle.tscn")

var _started := false


func _process(_delta: float) -> bool:
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	_test_bindings()
	_test_hud_dispatch()
	_test_speed_controls()
	await _test_help_matches_bindings()
	print(JSON.stringify(summary("keyboard_shortcuts")))
	quit(0 if failures.is_empty() else 1)


func _labels_text(node: Node) -> String:
	var text := ""
	if node is Label:
		text += String(node.text) + "\n"
	for child in node.get_children():
		text += _labels_text(child)
	return text


func _test_bindings() -> void:
	var expected := {
		"train_1": KEY_1, "train_2": KEY_2, "train_3": KEY_3, "train_4": KEY_4,
		"turret_1": KEY_Q, "turret_2": KEY_W, "turret_3": KEY_T, "sell": KEY_E,
		"speed_down": KEY_MINUS, "speed_up": KEY_EQUAL,
		"pause": KEY_SPACE, "advance": KEY_ENTER,
		"reinforce": KEY_B, "effects": KEY_V, "fullscreen": KEY_F11,
	}
	var bindings: Dictionary = Shortcuts.bindings()
	check(bindings == expected, "crunch keyboard map is exactly the accepted contract", str(bindings))
	var data := GameData.shared()
	check(Array(data.recruitment().get("shortcut_keys", [])) == ["1", "2", "3", "4"],
		"crunch recruitment data declares the four unit keys")
	check(Array(data.recruitment().get("turret_shortcut_keys", [])) == ["Q", "W", "T"],
		"crunch recruitment data declares the three turret keys")
	var owners := {}
	for action in bindings:
		var code: int = bindings[action]
		check(not owners.has(code), "crunch action %s has a key no other action uses" % action,
			"shared with %s" % str(owners.get(code, "")))
		owners[code] = action
	for removed in [KEY_R]:
		check(not owners.has(removed), "crunch obsolete key %s has no action" % removed, str(owners))


func _test_hud_dispatch() -> void:
	var battle := (BATTLE_SCENE as PackedScene).instantiate() as Battle
	battle.setup({"seed": 454, "no_hud": false, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 10000.0
	battle.hud._turret_unlock_ms = 0
	var bindings: Dictionary = Shortcuts.bindings()
	for action in bindings:
		# The separate speed-core suite owns the ladder; this suite owns key dispatch.
		if action == "speed_down" or action == "speed_up" or action == "sell":
			continue
		if action.begins_with("turret_"):
			battle.hud._turret_unlock_ms = 0
		check(battle.hud.handle_key_code(int(bindings[action])),
			"crunch HUD accepts %s" % action)
	check(battle.turrets_of(Battle.SIDE_PLAYER).size() == 3,
		"crunch Q/W/T buy the three declared turrets", str(battle.turrets_of(Battle.SIDE_PLAYER)))
	if battle.paused:
		battle.toggle_pause()
	var supplies_before := battle.supplies(Battle.SIDE_PLAYER)
	battle.hud.handle_key_code(KEY_E)
	check(battle.hud.sell_mode_open()
		and battle.turrets_of(Battle.SIDE_PLAYER).size() == 3
		and is_equal_approx(battle.supplies(Battle.SIDE_PLAYER), supplies_before),
		"issue-244 E opens sell mode without selling")
	battle.hud.handle_key_code(KEY_E)
	check(not battle.hud.sell_mode_open(), "issue-244 E cancels sell mode")
	battle.hud.handle_key_code(KEY_ENTER)
	battle.free()


func _test_speed_controls() -> void:
	var battle := (BATTLE_SCENE as PackedScene).instantiate() as Battle
	battle.setup({"seed": 455, "no_hud": false, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	check(battle.hud.handle_key_code(KEY_MINUS), "crunch HUD accepts speed down")
	check(is_equal_approx(battle.time_scale, 1.0), "crunch speed down clamps at 1.00x")
	for step in range(1, 13):
		check(battle.hud.handle_key_code(KEY_EQUAL), "crunch HUD accepts speed up step %d" % step)
		var expected := 1.0 + float(step) * 0.25
		check(is_equal_approx(battle.time_scale, expected),
			"crunch speed up reaches %.2fx" % expected, str(battle.time_scale))
		check(battle.hud._speed_button.text == "%.2fx" % expected,
			"crunch speed button displays %.2fx" % expected)
	check(battle.hud.handle_key_code(KEY_EQUAL), "crunch speed up clamps at 4.00x")
	check(is_equal_approx(battle.time_scale, 4.0), "crunch speed up remains 4.00x")
	battle.hud._speed_button.pressed.emit()
	check(is_equal_approx(battle.time_scale, 1.0), "crunch speed button wraps 4.00x to 1.00x")
	check(battle.hud._speed_button.text == "1.00x", "crunch speed button displays wrapped 1.00x")
	battle.set_game_speed(4.0)
	for step in range(12, 0, -1):
		check(battle.hud.handle_key_code(KEY_MINUS), "crunch HUD accepts speed down step %d" % step)
		check(is_equal_approx(battle.time_scale, float(step + 3) * 0.25),
			"crunch speed down reaches %.2fx" % (float(step + 3) * 0.25), str(battle.time_scale))
	battle.hud.handle_key_code(KEY_MINUS)
	check(is_equal_approx(battle.time_scale, 1.0), "crunch speed down remains 1.00x")
	battle.set_game_speed(2.13)
	check(is_equal_approx(battle.time_scale, 2.25),
		"crunch speed setter snaps to quarter steps", str(battle.time_scale))
	battle.set_game_speed(0.1)
	check(is_equal_approx(battle.time_scale, 1.0), "crunch speed setter clamps the lower bound")
	battle.set_game_speed(9.0)
	check(is_equal_approx(battle.time_scale, 4.0), "crunch speed setter clamps the upper bound")
	battle.free()


func _test_help_matches_bindings() -> void:
	var rows: Array = Shortcuts.help_rows()
	var listed := {}
	for row in rows:
		for action in row["actions"]:
			check(not listed.has(action), "crunch help lists %s once" % action)
			listed[action] = row["key"]
	for action in ["train_1", "train_2", "train_3", "train_4", "turret_1", "turret_2",
			"turret_3", "sell", "speed_down", "speed_up", "pause", "advance"]:
		check(listed.has(action), "crunch help lists action %s" % action, str(listed))

	GuideText.set_language("en")
	var onboarding := Onboarding.new()
	root.add_child(onboarding)
	onboarding.step = Onboarding.step_ids().find("controls")
	onboarding._build()
	var grid := onboarding._frame.find_child("Keys", true, false) as GridContainer
	check(grid != null, "crunch onboarding has a controls grid")
	if grid != null:
		var text := _labels_text(grid)
		for row in rows:
			check(text.contains(String(row["key"])), "crunch help prints key %s" % row["key"])
			check(text.contains(String(GuideText.t(String(row["text_id"]))).strip_edges()),
				"crunch help prints action %s" % row["text_id"])
	onboarding.queue_free()
	await process_frame
	GuideText.set_language("de")
	onboarding = Onboarding.new()
	root.add_child(onboarding)
	onboarding.step = Onboarding.step_ids().find("controls")
	onboarding._build()
	grid = onboarding._frame.find_child("Keys", true, false) as GridContainer
	check(grid != null, "crunch German onboarding has a controls grid")
	if grid != null:
		var text := _labels_text(grid)
		for row in rows:
			check(text.contains(String(row["key"])), "crunch German help prints key %s" % row["key"])
	onboarding.queue_free()
	await process_frame
