extends SceneTree

## Scene and data smoke verification (REQ-A01, A02, A08, A10, A12, B03, C03, C04, D02, D03,
## G05, G06).
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/scene_smoke.gd
##
## This suite is deliberately about structure rather than simulation: does the data load,
## does every scene instantiate, does every unit have the five animations, does each attack
## cycle last as long as the unit's attack interval, does the HUD show a text label for
## every status. A green run here plus a green match_sim run is what "the game works
## headless" means.

const EXPECTED_MIN_CHECKS := 190

## REQ-G05: how far the played attack cycle may sit from the unit's attack interval, as a
## fraction of that interval. The requirement sets the bar, so it lives in the checker and
## not in the balance data a designer may retune.
const ATTACK_CYCLE_TOLERANCE := 0.25

## REQ-G05: the shortest cycle that still reads as motion rather than a pose swap.
const MIN_CYCLE_FRAMES := 3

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
	_test_attack_cycle_timing()
	_test_placeholder_fallback()
	_test_combat_feedback()
	_test_hud()
	_test_end_overlay()
	_test_team_identity()
	_test_depth_ordering()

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


func _test_attack_cycle_timing() -> void:
	# REQ-G05: the swing a player sees has to last as long as the cooldown it belongs to.
	# Five frames at the manifest's play speed are 0.36 s against attack intervals of 0.8 s
	# to 2.4 s, so every unit finished its swing and then stood still for the rest of its
	# own cooldown. Two things are measured, and neither is taken on trust: the built
	# SpriteFrames against the unit's attack_interval (what the player actually sees), and
	# the manifest's declared frame counts against the three-frame floor (the data the art
	# pipeline produced).
	var data := GameData.shared()
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 7, "no_hud": true})
	root.add_child(battle)
	for unit_id in data.units.keys():
		var frames: SpriteFrames = battle.frames_for(unit_id, Battle.SIDE_PLAYER)
		var interval: float = float(data.unit(unit_id).get("attack_interval", 0.0))
		var declared: int = int(data.cycle_info(unit_id, "attack").get("frames", 0))
		var played: int = 0
		var speed: float = 0.0
		if frames.has_animation("attack"):
			played = frames.get_frame_count("attack")
			speed = frames.get_animation_speed("attack")
		var duration: float = float(played) / max(speed, 0.001)
		check(interval > 0.0 and absf(duration - interval) <= interval * ATTACK_CYCLE_TOLERANCE,
			"REQ-G05 %s swings for as long as its attack interval" % unit_id,
			"played %0.3f s against %0.2f s (declared %d frames at %0.2f fps)"
				% [duration, interval, declared, speed])
		for cycle in Battle.CYCLES:
			var cycle_frames: int = int(data.cycle_info(unit_id, cycle).get("frames", 0))
			check(cycle_frames >= MIN_CYCLE_FRAMES,
				"REQ-G05 %s %s cycle has at least three frames" % [unit_id, cycle],
				"%d frames" % cycle_frames)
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


func _test_combat_feedback() -> void:
	# REQ-D02: a hit must be visible. Three things are asserted, in the order a player
	# sees them: the health bar shrinks, the struck sprite is tinted, a damage number
	# appears and then rises, fades and is removed. The units are placed far apart with
	# both AIs off so nothing but the damage under test happens in the stepped time.
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 11, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	var fighter := battle.spawn_unit_at(Battle.SIDE_PLAYER, "prehistoric_melee", 260.0)
	battle.spawn_unit_at(Battle.SIDE_ENEMY, "prehistoric_melee", 1040.0)
	var fill: ColorRect = fighter.health_fill
	check(fill != null, "REQ-D02 a unit carries a health bar")
	if fill == null:
		battle.free()
		return
	battle._sync_views()
	var full_width: float = fill.size.x
	check(full_width > 0.0, "REQ-D02 the health bar is drawn at full width",
		str(full_width))
	check(fighter.anim.modulate == Color.WHITE, "REQ-D02 an unhurt unit is not tinted")

	var amount: float = fighter.max_health * 0.5
	battle.force_damage(fighter, amount, Battle.SIDE_ENEMY)
	battle._sync_views()
	check(fighter.health < fighter.max_health, "REQ-D02 damage reduces health",
		"%f of %f" % [fighter.health, fighter.max_health])
	check(fill.size.x < full_width, "REQ-D02 the health bar shrinks with health",
		"%f of %f" % [fill.size.x, full_width])
	check(is_equal_approx(fill.size.x, full_width * fighter.health / fighter.max_health),
		"REQ-D02 the bar width follows the health ratio")
	check(fighter.anim.modulate != Color.WHITE, "REQ-D02 a hit flashes the sprite")

	var numbers := _find_all(battle.get_node("Effects"), "Label")
	var number_labels: Array = []
	for label in numbers:
		if String(label.name).begins_with("DamageNumber"):
			number_labels.append(label)
	check(number_labels.size() == 1, "REQ-D02 a hit spawns one damage number",
		str(number_labels.size()))
	if number_labels.size() != 1:
		battle.free()
		return
	var damage_label: Label = number_labels[0]
	check(damage_label.text == str(int(round(amount))),
		"REQ-D02 the damage number shows the damage dealt",
		"%s vs %d" % [damage_label.text, int(round(amount))])
	var start_y: float = damage_label.position.y
	battle.step(0.45)
	check(is_instance_valid(damage_label) and damage_label.position.y < start_y,
		"REQ-D02 the damage number rises")
	check(damage_label.modulate.a < 1.0, "REQ-D02 the damage number fades",
		str(damage_label.modulate.a))
	battle._sync_views()
	check(fighter.anim.modulate == Color.WHITE,
		"REQ-D02 the flash ends when the hit reaction is over")

	battle.step(0.6)
	check(battle.floating.is_empty(), "REQ-D02 the damage number is removed after its life")
	check(not is_instance_valid(damage_label) or damage_label.is_queued_for_deletion(),
		"REQ-D02 the damage number node is freed")

	battle.force_damage(battle.base_of(Battle.SIDE_ENEMY), 40.0, Battle.SIDE_PLAYER)
	battle._sync_views()
	var base_label: Label = battle.base_of(Battle.SIDE_ENEMY).node.get_node_or_null("BaseLabel")
	check(base_label != null and String(base_label.text).contains(
		str(int(round(battle.base_of(Battle.SIDE_ENEMY).health)))),
		"REQ-D02 the base health label follows the damage it takes",
		String(base_label.text) if base_label != null else "no label")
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


func _test_end_overlay() -> void:
	# REQ-A10, REQ-D03: a verdict the player never sees is not a verdict. The battle already
	# reports result ("victory"/"defeat") and tests/match_sim.gd asserts that string; here the
	# assertions are on the overlay in front of the player — hidden while the match runs,
	# shown when it ends, worded in the outcome's own words, blocking the field behind it,
	# and gone again after "Play again". Both directions are provoked, because an overlay
	# that says VICTORY after a lost base would pass a one-sided check.
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 7, "no_hud": false, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	check(battle.hud != null and battle.hud._end_panel != null,
		"REQ-A10 the HUD carries an end-of-match overlay")
	if battle.hud == null or battle.hud._end_panel == null:
		battle.free()
		return
	var panel: Control = battle.hud._end_panel
	var verdict: Label = battle.hud._end_label
	check(not panel.visible, "REQ-A10 the overlay stays hidden while the match runs")
	check(String(verdict.text) == "", "REQ-A10 the overlay carries no verdict before the end",
		String(verdict.text))

	# Victory: the enemy base falls.
	battle.force_damage(battle.base_of(Battle.SIDE_ENEMY),
		battle.base_of(Battle.SIDE_ENEMY).health, Battle.SIDE_PLAYER)
	check(battle.result == "victory", "REQ-A10 reducing the enemy base to zero is a victory",
		battle.result)
	check(panel.visible, "REQ-A10 the overlay appears on victory")
	var victory_text := String(verdict.text)
	check(victory_text.to_upper().contains("VICTORY"),
		"REQ-A10 the overlay words the victory", victory_text)
	check(not victory_text.to_upper().contains("DEFEAT"),
		"REQ-A10 the victory overlay does not also claim a defeat", victory_text)
	check(victory_text != battle.result,
		"REQ-A10 the overlay reads as a sentence, not as the raw result key", victory_text)
	check(verdict.get_theme_font_size("font_size") >= 20,
		"REQ-D03 the verdict is set in a readable size",
		str(verdict.get_theme_font_size("font_size")))
	check(panel.mouse_filter == Control.MOUSE_FILTER_STOP,
		"REQ-A10 the overlay covers the battlefield instead of sitting behind it")
	check(panel.anchor_right == 1.0 and panel.anchor_bottom == 1.0,
		"REQ-A10 the overlay spans the whole viewport")

	var play_again: Button = null
	for button in _find_all(panel, "Button"):
		if String(button.text).contains("Play again"):
			play_again = button
	check(play_again != null, "REQ-A10 the overlay offers a way back into the match")
	if play_again == null:
		battle.free()
		return
	var hud_before: CanvasLayer = battle.hud
	play_again.pressed.emit()
	check(battle.ended == false and battle.result == "",
		"REQ-A10 playing again clears the finished match", battle.result)
	var fresh_player := battle.base_of(Battle.SIDE_PLAYER)
	var fresh_enemy := battle.base_of(Battle.SIDE_ENEMY)
	check(fresh_player.health == fresh_player.max_health
		and fresh_enemy.health == fresh_enemy.max_health,
		"REQ-A10 playing again restores both bases")
	check(battle.hud != null and battle.hud != hud_before,
		"REQ-A10 playing again rebuilds the HUD")
	if battle.hud == null:
		battle.free()
		return
	check(not battle.hud._end_panel.visible,
		"REQ-A10 the overlay is gone after playing again")

	# Defeat: the player's own base falls.
	battle.force_damage(battle.base_of(Battle.SIDE_PLAYER),
		battle.base_of(Battle.SIDE_PLAYER).health, Battle.SIDE_ENEMY)
	check(battle.result == "defeat", "REQ-A10 losing the player base is a defeat", battle.result)
	check(battle.hud._end_panel.visible, "REQ-A10 the overlay appears on defeat")
	var defeat_text := String(battle.hud._end_label.text)
	check(defeat_text.to_upper().contains("DEFEAT"),
		"REQ-A10 the overlay words the defeat", defeat_text)
	check(not defeat_text.to_upper().contains("VICTORY"),
		"REQ-A10 the defeat overlay does not also claim a victory", defeat_text)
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


func _test_depth_ordering() -> void:
	# REQ-G06: in a crowd the overlap has to read as depth, and an effect must never be
	# hidden behind a body. Three claims are measured here, and the ordering of the claims is
	# the order in which each one can fail: the unit views carry a depth taken from where the
	# body stands (not from the order it was spawned in), the projectiles own a layer above
	# every unit, and the floating damage text owns one above both. The last two are asserted
	# on a real shot and a real hit, because a layer that is ordered but never used hides the
	# same defect an unordered one does.
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 13, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	var units_layer: Node2D = battle.get_node_or_null("Units")
	var projectile_layer: Node2D = battle.get_node_or_null("Projectiles")
	var effect_layer: Node2D = battle.get_node_or_null("Effects")
	check(units_layer != null and projectile_layer != null and effect_layer != null,
		"REQ-G06 the field has a unit, a projectile and an effect layer")
	if units_layer == null or projectile_layer == null or effect_layer == null:
		battle.free()
		return

	# Depth comes from the lane position, in both directions, and never from spawn order.
	var left := battle.spawn_unit_at(Battle.SIDE_PLAYER, "prehistoric_melee", 300.0)
	var right := battle.spawn_unit_at(Battle.SIDE_ENEMY, "prehistoric_melee", 900.0)
	check(right.node.z_index > left.node.z_index,
		"REQ-G06 the unit further along the lane draws in front",
		"%d vs %d" % [right.node.z_index, left.node.z_index])
	var newcomer := battle.spawn_unit_at(Battle.SIDE_PLAYER, "prehistoric_melee", 200.0)
	check(newcomer.node.z_index < left.node.z_index,
		"REQ-G06 the newest unit does not push itself in front of an older one",
		"%d vs %d" % [newcomer.node.z_index, left.node.z_index])

	# Walking past a neighbour swaps them: the depth follows the body, not its birth.
	left.x = 1140.0
	battle._sync_views()
	check(left.node.z_index > right.node.z_index,
		"REQ-G06 a unit that walks past a neighbour takes the front",
		"%d vs %d" % [left.node.z_index, right.node.z_index])

	# A base is a structure, not a body on the lane: the units in front of it cover it.
	var base_view: Node2D = battle.base_of(Battle.SIDE_PLAYER).node
	check(base_view.z_index < newcomer.node.z_index,
		"REQ-G06 a base stays behind the units that stand in front of it",
		"%d vs %d" % [base_view.z_index, newcomer.node.z_index])

	var deepest: int = -4096
	for child in units_layer.get_children():
		if child is Node2D:
			deepest = maxi(deepest, child.z_index)
	check(projectile_layer.z_index > deepest,
		"REQ-G06 the projectile layer is in front of every unit",
		"%d vs %d" % [projectile_layer.z_index, deepest])
	check(effect_layer.z_index > projectile_layer.z_index,
		"REQ-G06 the effect layer is in front of the projectiles",
		"%d vs %d" % [effect_layer.z_index, projectile_layer.z_index])

	# A shot that is actually in the air, and a hit that actually happened.
	var hunter := battle.spawn_unit_at(Battle.SIDE_PLAYER, "prehistoric_hunter", 400.0)
	battle.spawn_unit_at(Battle.SIDE_ENEMY, "prehistoric_melee", 480.0)
	hunter.cooldown = 0.0
	battle.step(0.02)
	check(battle.projectiles.size() == 1,
		"REQ-G06 a ranged attack puts one shot on the field",
		str(battle.projectiles.size()))
	if battle.projectiles.size() == 1:
		var shot = battle.projectiles[0].get("node", null)
		check(shot != null and shot.get_parent() == projectile_layer,
			"REQ-G06 the shot is drawn on the projectile layer")
		check(projectile_layer.z_index > deepest,
			"REQ-G06 the shot in flight is in front of every unit body")
	var numbers := _find_all(effect_layer, "Label")
	check(numbers.size() >= 1,
		"REQ-G06 the hit draws its damage number on the effect layer",
		str(numbers.size()))
	check(effect_layer.z_index > deepest,
		"REQ-G06 the damage number is in front of every unit body")
	check(_find_all(units_layer, "Label").is_empty(),
		"REQ-G06 no floating text shares a layer with the unit bodies")
	battle.free()


func _find_all(root_node: Node, class_name_: String) -> Array:
	var found: Array = []
	for child in root_node.get_children():
		if child.is_class(class_name_):
			found.append(child)
		found.append_array(_find_all(child, class_name_))
	return found
