extends SceneTree

## Interactive issue #232 evidence capture. Run only through the -Interactive Python harness.

var _state := "gold_short"
var _out := "reports/screenshots/issue232_gold_short.png"
var _battle: Battle
var _frame := 0
var _saving := false


func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--state="):
			_state = arg.split("=")[1]
		elif arg.begins_with("--out="):
			_out = arg.split("=")[1]


func _process(_delta: float) -> bool:
	if _saving:
		return false
	_frame += 1
	if _frame == 1:
		if DisplayServer.get_name() == "headless":
			push_error("Issue #232 capture requires a rendering display")
			quit(1)
			return true
		root.gui_disable_input = true
		seed(232)
		_battle = (load("res://scenes/battle.tscn") as PackedScene).instantiate() as Battle
		_battle.setup({"seed": 232, "no_hud": false, "player_ai": false,
			"enemy_ai": false, "reduced_motion": true,
			"settings_path": "res://tests/_issue232_capture_prefs.json"})
		root.add_child(_battle)
		_battle.set_process(false)
		_battle.hud.set_process(false)
		_battle.hud._dismiss_first_run_hint()
		_battle.hud._refresh()
		_prepare_state()
		_battle.hud._refresh()
		_validate_layout()
		return false
	if _frame == 3:
		_saving = true
		await RenderingServer.frame_post_draw
		var image := root.get_texture().get_image()
		var path := ProjectSettings.globalize_path("res://").path_join("../").path_join(_out)
		path = path.simplify_path()
		if image == null or image.is_empty() or image.save_png(path) != OK:
			push_error("Could not save " + path)
			quit(1)
			return true
		print("captured %s state=%s (%dx%d)" % [path, _state, image.get_width(), image.get_height()])
		quit()
	return false


func _prepare_state() -> void:
	var card: RosterCard = _battle.hud.roster_cards()[0]
	match _state:
		"gold_short":
			_battle.economy[Battle.SIDE_PLAYER]["supplies"] = float(card.cost) - 1.0
		"gold_ready":
			_battle.economy[Battle.SIDE_PLAYER]["supplies"] = float(card.cost)
		"queue_full":
			_battle.economy[Battle.SIDE_PLAYER]["supplies"] = 10000.0
			for _index in range(_battle.queue_capacity()):
				_battle.train_unit(Battle.SIDE_PLAYER, card.unit_id)
		"population_full":
			_battle.economy[Battle.SIDE_PLAYER]["supplies"] = 10000.0
			while _battle.population(Battle.SIDE_PLAYER) < _battle.population_cap() - 1:
				_battle.spawn_unit_at(Battle.SIDE_PLAYER, card.unit_id, 320.0)
			_battle.train_unit(Battle.SIDE_PLAYER, card.unit_id)
		"reinforce_blocked":
			_battle.economy[Battle.SIDE_PLAYER]["supplies"] = 0.0
		"reinforce_success":
			var base = _battle.base_of(Battle.SIDE_PLAYER)
			base.health = base.max_health - 10.0
			_battle.economy[Battle.SIDE_PLAYER]["supplies"] = \
				_battle.base_upgrade_cost(Battle.SIDE_PLAYER) + 250.0
			_battle.hud.handle_key_code(KEY_B)
		"ab_original", "ab_candidate":
			_spawn_ab_lineup()
			if _state == "ab_candidate":
				_apply_candidate()
	if _state.begins_with("ab_"):
		_battle.set_camera_x(_battle.camera_min()
			+ (_battle.camera_max() - _battle.camera_min()) * 0.35)
	else:
		_battle.set_camera_x(_battle.camera_min())
	_battle._apply_camera()


func _spawn_ab_lineup() -> void:
	var roster: Array = _battle.data.roster(0)
	for index in range(roster.size()):
		var unit_id := String(roster[index])
		_battle.spawn_unit_at(Battle.SIDE_PLAYER, unit_id, 430.0 + index * 95.0)
		_battle.spawn_unit_at(Battle.SIDE_ENEMY, unit_id, 890.0 + index * 95.0)


func _apply_candidate() -> void:
	var root_path := ProjectSettings.globalize_path("res://").path_join("../")
	var background := _battle._background
	var field := _texture(root_path, "assets/issue232_candidate/stone_age/field_stone_age_2px.png")
	var mid := _texture(root_path, "assets/issue232_candidate/stone_age/mid_stone_age_2px.png")
	var ground := _texture(root_path, "assets/issue232_candidate/stone_age/ground_stone_age_2px.png")
	if field == null or mid == null or ground == null:
		push_error("Issue #232 candidate textures are missing")
		quit(1)
		return
	for sprite in background._art_field_group.get_children():
		if sprite is Sprite2D:
			sprite.texture = field
			sprite.scale = Vector2(2, 2)
	for sprite in background._art_mid_group.get_children():
		if sprite is Sprite2D:
			sprite.texture = mid
			sprite.scale = Vector2(2, 2)
	background._art_mid_group.position.y = 340.0
	background._art_ground.texture = ground
	background._art_ground.scale = Vector2(2, 2)


func _texture(root_path: String, relative: String) -> Texture2D:
	var image := Image.load_from_file(root_path.path_join(relative))
	if image == null or image.is_empty():
		return null
	return ImageTexture.create_from_image(image)


func _validate_layout() -> void:
	var view := Rect2(Vector2.ZERO, Vector2(1280, 720))
	var bar := _battle.hud.find_child("BottomBar", true, false) as Control
	var reinforce := _battle.hud.find_child("ReinforceButton", true, false) as Button
	if bar == null or reinforce == null or not bar.get_global_rect().encloses(reinforce.get_global_rect()):
		push_error("Reinforce button is outside the bottom bar")
		quit(1)
		return
	for card in _battle.hud.roster_cards():
		for node_name in ["ShortcutKeycap", "CostBadge", "ReasonBadge"]:
			var badge := card.find_child(node_name, true, false) as Control
			if badge != null and badge.visible and not view.encloses(badge.get_global_rect()):
				push_error("Card badge is outside the viewport: " + node_name)
				quit(1)
				return
