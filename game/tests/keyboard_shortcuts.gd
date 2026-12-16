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
		"turret_1": KEY_Q, "turret_2": KEY_W, "turret_3": KEY_E,
		"speed_down": KEY_MINUS, "speed_up": KEY_EQUAL,
		"pause": KEY_SPACE, "advance": KEY_ENTER,
		"reinforce": KEY_B, "effects": KEY_V, "fullscreen": KEY_F11,
	}
	var bindings: Dictionary = Shortcuts.bindings()
	check(bindings == expected, "crunch keyboard map is exactly the accepted contract", str(bindings))
	var data := GameData.shared()
	check(Array(data.recruitment().get("shortcut_keys", [])) == ["1", "2", "3", "4"],
		"crunch recruitment data declares the four unit keys")
	check(Array(data.recruitment().get("turret_shortcut_keys", [])) == ["Q", "W", "E"],
		"crunch recruitment data declares the three turret keys")
	var owners := {}
	for action in bindings:
		var code: int = bindings[action]
		check(not owners.has(code), "crunch action %s has a key no other action uses" % action,
			"shared with %s" % str(owners.get(code, "")))
		owners[code] = action
	for removed in [KEY_R, KEY_T]:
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
		if action == "speed_down" or action == "speed_up":
			continue
		if action.begins_with("turret_"):
			battle.hud._turret_unlock_ms = 0
		check(battle.hud.handle_key_code(int(bindings[action])),
			"crunch HUD accepts %s" % action)
	check(battle.turrets_of(Battle.SIDE_PLAYER).size() == 3,
		"crunch Q/W/E buy the three declared turrets", str(battle.turrets_of(Battle.SIDE_PLAYER)))
	battle.hud.handle_key_code(KEY_ENTER)
	battle.free()
	var hud_source := FileAccess.get_file_as_string("res://scripts/hud.gd")
	check(hud_source.contains('battle.call("set_game_speed", next_speed)'),
		"crunch HUD delegates speed changes to Battle.set_game_speed")


func _test_help_matches_bindings() -> void:
	var rows: Array = Shortcuts.help_rows()
	var listed := {}
	for row in rows:
		for action in row["actions"]:
			check(not listed.has(action), "crunch help lists %s once" % action)
			listed[action] = row["key"]
	for action in ["train_1", "train_2", "train_3", "train_4", "turret_1", "turret_2",
			"turret_3", "speed_down", "speed_up", "pause", "advance"]:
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
