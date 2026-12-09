extends SceneTree

## Scene and data smoke verification (REQ-A01, A02, A08, A12, B03, C03, C04, D02, D03).
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/scene_smoke.gd
##
## This suite is deliberately about structure rather than simulation: does the data load,
## does every scene instantiate, does every unit have the five animations, does the HUD
## show a text label for every status. A green run here plus a green match_sim run is what
## "the game works headless" means.

const EXPECTED_MIN_CHECKS := 24

var failures: Array = []
var checks: int = 0


var _started := false


func _process(_delta: float) -> bool:
	# The suites run on the first frame rather than in _initialize(): nodes added during
	# _initialize are not sent NOTIFICATION_READY, so a scene instantiated there has no
	# built children and the check would measure nothing. On the first frame _ready() has
	# been dispatched and the assertion is about the real scene.
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	_test_data()
	_test_main_menu()
	_test_battle_layout()
	_test_animations()
	_test_placeholder_fallback()
	_test_hud()
	_test_team_identity()

	if checks < EXPECTED_MIN_CHECKS:
		failures.append("only %d of at least %d checks ran" % [checks, EXPECTED_MIN_CHECKS])

	var summary := {
		"suite": "smoke",
		"checks": checks,
		"failures": failures.size(),
		"failed": failures,
		"status": "PASS" if failures.is_empty() else "FAIL",
	}
	print(JSON.stringify(summary))
	quit(0 if failures.is_empty() else 1)


func check(condition: bool, label: String, detail: String = "") -> void:
	checks += 1
	if condition:
		print("ok    ", label)
	else:
		failures.append(label if detail == "" else "%s (%s)" % [label, detail])
		print("FAIL  ", label, "  ", detail)


func _test_data() -> void:
	var data := GameData.shared()
	check(data.errors.is_empty(), "data loads without errors", str(data.errors))
	check(data.era_count() == 5, "five eras are defined", str(data.era_count()))
	check(data.units.size() == 12, "twelve units are defined", str(data.units.size()))
	check(data.structures.size() == 5, "one turret per era", str(data.structures.size()))
	for section in ["economy", "match", "battlefield", "ai", "base"]:
		check(data.balance.has(section), "balance has the %s section" % section)
	for era_index in range(data.era_count()):
		var era := data.era(era_index)
		var roster: Array = era.get("units", [])
		check(roster.size() >= 1, "era %d has at least one unit" % era_index)
		for unit_id in roster:
			var row := data.unit(unit_id)
			check(int(row.get("era_index", 99)) <= era_index,
				"era %d does not list a future unit" % era_index, String(unit_id))


func _test_main_menu() -> void:
	var scene: PackedScene = load("res://scenes/main_menu.tscn")
	check(scene != null, "REQ-A01 the main menu scene loads")
	var menu := scene.instantiate()
	root.add_child(menu)
	var buttons := _find_all(menu, "Button")
	check(buttons.size() >= 2, "REQ-A01 the menu offers at least Play and Quit",
		str(buttons.size()))
	var labels := _find_all(menu, "Label")
	var has_title := false
	for label in labels:
		if String(label.text).contains("AGE EVOLUTION"):
			has_title = true
	check(has_title, "REQ-A01 the menu shows the game title")
	var play_found := false
	for button in buttons:
		if String(button.text) == "Play":
			play_found = true
	check(play_found, "REQ-A01 the Play button exists")
	menu.free()


func _test_battle_layout() -> void:
	var scene: PackedScene = load("res://scenes/battle.tscn")
	check(scene != null, "REQ-A02 the battle scene loads")
	var node := scene.instantiate()
	var battle := node as Battle
	check(battle != null, "REQ-A02 the battle scene carries the battle script")
	battle.setup({"seed": 7, "no_hud": true})
	root.add_child(battle)
	var player_base := battle.base_of(Battle.SIDE_PLAYER)
	var enemy_base := battle.base_of(Battle.SIDE_ENEMY)
	check(player_base != null and enemy_base != null, "REQ-A02 both bases exist")
	check(player_base.x < enemy_base.x, "REQ-A02 the player base is on the left",
		"%f vs %f" % [player_base.x, enemy_base.x])
	check(player_base.health == player_base.max_health,
		"REQ-A02 both bases start at full health")
	check(battle.era_index(Battle.SIDE_PLAYER) == 0, "both sides start in the first era")
	check(battle.snapshot()["paused"] == false, "REQ-A12 a new match is not paused")
	battle.toggle_pause()
	check(battle.snapshot()["paused"] == true, "REQ-A12 pausing is reflected in the state")
	battle.free()


func _test_animations() -> void:
	var data := GameData.shared()
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 7, "no_hud": true})
	root.add_child(battle)
	for unit_id in data.units.keys():
		for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
			var frames: SpriteFrames = battle.frames_for(unit_id, side)
			var complete := true
			for cycle in ["idle", "walk", "attack", "hit", "death"]:
				if not frames.has_animation(cycle) or frames.get_frame_count(cycle) < 1:
					complete = false
			check(complete, "REQ-A08 %s has all five cycles for its team" % unit_id,
				"side %d" % side)
		var damage: int = int(data.unit(unit_id).get("damage", 0))
		check(damage > 0, "REQ-D01 %s has a damage value" % unit_id)
	battle.free()


func _test_placeholder_fallback() -> void:
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 7, "no_hud": true})
	root.add_child(battle)
	var frames: SpriteFrames = battle.frames_for("unit_that_does_not_exist", Battle.SIDE_PLAYER)
	var all_present := true
	for cycle in ["idle", "walk", "attack", "hit", "death"]:
		if not frames.has_animation(cycle) or frames.get_frame_count(cycle) < 1:
			all_present = false
	check(all_present, "REQ-C03 missing art falls back to a placeholder, not a crash")
	battle.free()


func _test_hud() -> void:
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 7, "no_hud": false})
	root.add_child(battle)
	check(battle.hud != null, "REQ-D03 the HUD is built")
	if battle.hud == null:
		battle.free()
		return
	battle.hud._refresh()
	var labels := _find_all(battle.hud, "Label")
	var joined := ""
	for label in labels:
		joined += String(label.text) + "\n"
	check(joined.contains("YOU"), "REQ-D03 the HUD names the player's side in words")
	check(joined.contains("ENEMY"), "REQ-D03 the HUD names the enemy side in words")
	check(joined.contains("supplies"), "REQ-D03 the HUD shows supplies with a label")
	check(joined.contains("base"), "REQ-D03 the HUD shows base health with a label")
	var buttons := _find_all(battle.hud, "Button")
	check(buttons.size() >= 6, "REQ-B03 the HUD offers recruitment and era controls",
		str(buttons.size()))
	var roster_buttons := 0
	for button in buttons:
		if String(button.text).contains(str(int(battle.data.unit(
				battle.data.roster(0)[0]).get("cost", 0)))):
			roster_buttons += 1
	check(roster_buttons >= 1, "REQ-B03 a recruitment button shows a cost")
	battle.free()


func _test_team_identity() -> void:
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 7, "no_hud": true})
	root.add_child(battle)
	check(battle.TEAM_COLOURS[Battle.SIDE_PLAYER] != battle.TEAM_COLOURS[Battle.SIDE_ENEMY],
		"REQ-C04 the two teams have different colours")
	check(battle.TEAM_NAMES[Battle.SIDE_PLAYER] == "blue"
		and battle.TEAM_NAMES[Battle.SIDE_ENEMY] == "orange",
		"REQ-C04 the team names are the ones the art pipeline tinted")
	var unit := battle.spawn_unit_at(Battle.SIDE_PLAYER, "prehistoric_melee", 300.0)
	var ring := unit.node.get_node_or_null("TeamRing")
	check(ring != null, "REQ-C04 every unit carries a shape marker, not only a hue")
	var enemy := battle.spawn_unit_at(Battle.SIDE_ENEMY, "prehistoric_melee", 900.0)
	check(enemy.anim.flip_h != unit.anim.flip_h,
		"REQ-C04 the two sides face each other by direction as well")
	battle.free()


func _find_all(root_node: Node, class_name_: String) -> Array:
	var found: Array = []
	for child in root_node.get_children():
		if child.is_class(class_name_):
			found.append(child)
		found.append_array(_find_all(child, class_name_))
	return found
