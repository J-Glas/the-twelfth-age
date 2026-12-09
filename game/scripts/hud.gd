extends CanvasLayer

## The heads-up display. It reads the battle, never writes to it except through the
## battle's own public API, so the HUD cannot invent a rule the simulation does not have.
##
## Every status carries a text label as well as a colour (REQ-C04, REQ-D03): the team
## legend says "you" and "enemy" in words, and a refused purchase prints its reason
## instead of only flashing red.

const BLUE := Color(0.42, 0.64, 1.0)
const ORANGE := Color(1.0, 0.66, 0.32)
const INK := Color(0.92, 0.93, 0.96)
const DIM := Color(0.62, 0.65, 0.72)

var battle: Battle = null

var _root: Control
var _player_info: Label
var _enemy_info: Label
var _timer: Label
var _notice: Label
var _button_row: HFlowContainer
var _roster_era: int = -1
var _end_panel: Control
var _end_label: Label
var _notice_timer: float = 0.0


func _ready() -> void:
	_build()
	battle.match_ended.connect(_on_match_ended)
	battle.refused.connect(_on_refused)


func _build() -> void:
	_root = Control.new()
	_root.name = "Root"
	_root.anchor_right = 1.0
	_root.anchor_bottom = 1.0
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)

	var top := PanelContainer.new()
	top.position = Vector2(12, 10)
	top.custom_minimum_size = Vector2(660, 0)
	var top_box := VBoxContainer.new()
	top_box.add_theme_constant_override("separation", 2)
	top.add_child(top_box)
	_player_info = _label(top_box, "", BLUE, 16)
	_enemy_info = _label(top_box, "", ORANGE, 16)
	_timer = _label(top_box, "", INK, 15)
	_root.add_child(top)
	top.reset_size()

	var legend := _label(_root,
		"Legend: YOU are blue and come from the left; ENEMY is orange and comes from the right. "
		+ "Every unit also carries a ground ring and a badge, so colour is never the only cue.",
		DIM, 13)
	legend.position = Vector2(14, 104)
	legend.custom_minimum_size = Vector2(900, 0)
	legend.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	legend.size = Vector2(980, 36)

	_bottom_bar()
	_end_panel = _build_end_panel()
	_notice = _label(_root, "", Color(1.0, 0.85, 0.4), 15)
	_notice.position = Vector2(24, 560)
	_notice.size = Vector2(700, 24)


func _bottom_bar() -> void:
	var panel := PanelContainer.new()
	var panel_y: float = float(battle.data.balance.get("battlefield", {}).get(
		"hud_bottom_panel_y", 620))
	var panel_h: float = float(battle.data.balance.get("battlefield", {}).get(
		"hud_bottom_panel_height", 100))
	panel.position = Vector2(0, panel_y)
	panel.size = Vector2(1280, panel_h)
	var column := VBoxContainer.new()
	panel.add_child(column)

	var actions := HBoxContainer.new()
	column.add_child(actions)
	_button(actions, "Advance era (E)", _advance_era)
	_button(actions, "Build turret (T)", _buy_turret)
	_button(actions, "Reinforce base (B)", _upgrade_base)
	_button(actions, "Pause (Space)", func() -> void: battle.toggle_pause())
	_button(actions, "Effects (V)", func() -> void: _toggle_effects())
	_button(actions, "Restart (R)", func() -> void: battle.restart())
	_button(actions, "Menu (Esc)", func() -> void: _to_menu())

	_button_row = HFlowContainer.new()
	column.add_child(_button_row)
	var marker_note := Label.new()
	marker_note.name = "ProvisionalNote"
	marker_note.text = "~ marked units use provisional art; their human review is still pending."
	marker_note.add_theme_font_size_override("font_size", 11)
	marker_note.add_theme_color_override("font_color", DIM)
	column.add_child(marker_note)
	_root.add_child(panel)


func _build_end_panel() -> Control:
	var panel := ColorRect.new()
	panel.color = Color(0.03, 0.03, 0.05, 0.82)
	panel.anchor_right = 1.0
	panel.anchor_bottom = 1.0
	panel.visible = false
	panel.mouse_filter = Control.MOUSE_FILTER_STOP
	var box := VBoxContainer.new()
	box.position = Vector2(440, 280)
	box.size = Vector2(400, 160)
	_end_label = _label(box, "", INK, 34)
	_button(box, "Play again (R)", func() -> void: battle.restart())
	_button(box, "Back to menu (Esc)", func() -> void: _to_menu())
	panel.add_child(box)
	_root.add_child(panel)
	return panel


func _label(parent: Node, text: String, colour: Color, size: int) -> Label:
	var label := Label.new()
	label.text = text
	label.add_theme_color_override("font_color", colour)
	label.add_theme_font_size_override("font_size", size)
	parent.add_child(label)
	return label


func _button(parent: Node, text: String, action: Callable) -> Button:
	var button := Button.new()
	button.text = text
	button.pressed.connect(action)
	parent.add_child(button)
	return button


func _process(delta: float) -> void:
	if battle == null:
		return
	if _notice_timer > 0.0:
		_notice_timer -= delta
		if _notice_timer <= 0.0:
			_notice.text = ""
	_refresh()
	_handle_keys()


func _handle_keys() -> void:
	if Input.is_action_just_pressed("ui_cancel"):
		_to_menu()
		return
	if Input.is_key_pressed(KEY_SPACE) and not _key_was_down("space"):
		battle.toggle_pause()
	for i in range(1, 7):
		var key := KEY_0 + i
		if Input.is_key_pressed(key) and not _key_was_down("num%d" % i):
			_train_slot(i - 1)
	if Input.is_key_pressed(KEY_E) and not _key_was_down("e"):
		_advance_era()
	if Input.is_key_pressed(KEY_T) and not _key_was_down("t"):
		_buy_turret()
	if Input.is_key_pressed(KEY_B) and not _key_was_down("b"):
		_upgrade_base()
	if Input.is_key_pressed(KEY_R) and not _key_was_down("r"):
		battle.restart()
	if Input.is_key_pressed(KEY_V) and not _key_was_down("v"):
		_toggle_effects()


var _key_state: Dictionary = {}


func _key_was_down(name: String) -> bool:
	var key_map := {
		"space": KEY_SPACE, "e": KEY_E, "t": KEY_T, "b": KEY_B, "r": KEY_R,
		"v": KEY_V,
	}
	for i in range(1, 7):
		key_map["num%d" % i] = KEY_0 + i
	var code: int = key_map.get(name, -1)
	if code < 0:
		return true
	var down := Input.is_key_pressed(code)
	var was := bool(_key_state.get(name, false))
	_key_state[name] = down
	return was


func _train_slot(index: int) -> void:
	var roster := battle.data.roster(battle.era_index(Battle.SIDE_PLAYER))
	if index >= 0 and index < roster.size():
		_train(roster[index])


## The simulation refuses every purchase while it is paused (REQ-H01), so the HUD does not
## send the command at all: a click on a frozen battlefield says why instead of spending
## supplies into a clock that is not running.
func _blocked_by_pause() -> bool:
	if not battle.paused:
		return false
	_notice.text = "Paused — press Space to resume before spending."
	_notice_timer = 2.5
	return true


func _train(unit_id: String) -> void:
	if _blocked_by_pause():
		return
	battle.train_unit(Battle.SIDE_PLAYER, unit_id)


## A display setting, and only a display setting: the simulation draws nothing from the
## effects' generator, so turning the effects off cannot change the match (REQ-H01). It
## covers the contact effects and the damage numbers together, because they are the same
## kind of thing to a player: what a hit looks like (REQ-I02).
func _toggle_effects() -> void:
	battle.show_effects = not battle.show_effects
	_notice.text = "Effects %s." % ("on" if battle.show_effects else "off")
	_notice_timer = 2.0


func _advance_era() -> void:
	if _blocked_by_pause():
		return
	battle.advance_era(Battle.SIDE_PLAYER)


func _buy_turret() -> void:
	if _blocked_by_pause():
		return
	battle.buy_turret(Battle.SIDE_PLAYER)


func _upgrade_base() -> void:
	if _blocked_by_pause():
		return
	battle.upgrade_base(Battle.SIDE_PLAYER)


func _refresh() -> void:
	var snap := battle.snapshot()
	var player: Dictionary = snap["sides"]["player"]
	var enemy: Dictionary = snap["sides"]["enemy"]
	_player_info.text = "YOU (blue)  %s  supplies %d  xp %d/%s  army %d/%d  base %d/%d" % [
		player["era_name"], int(player["supplies"]),
		int(player["experience"]), _xp_needed(), int(player["units"]),
		battle.population_cap(), int(player["base_health"]),
		int(player["base_max_health"])]
	_enemy_info.text = "ENEMY (orange)  %s  supplies %d  army %d  base %d/%d" % [
		enemy["era_name"], int(enemy["supplies"]), int(enemy["units"]),
		int(enemy["base_health"]), int(enemy["base_max_health"])]
	_timer.text = "Match time %d:%02d   era advance needs %s supplies" % [
		int(snap["time"]) / 60, int(snap["time"]) % 60, _supplies_for_era()]
	if snap["paused"]:
		_timer.text += "  PAUSED"
	if battle.era_index(Battle.SIDE_PLAYER) != _roster_era:
		_rebuild_roster()


func _supplies_for_era() -> String:
	var cost := battle.era_advance_cost(Battle.SIDE_PLAYER)
	if cost < 0.0:
		return "- (final era)"
	return str(int(cost))


func _xp_needed() -> String:
	var needed := battle.era_advance_experience(Battle.SIDE_PLAYER)
	if needed < 0.0:
		return "max"
	return str(int(needed))


func _rebuild_roster() -> void:
	_roster_era = battle.era_index(Battle.SIDE_PLAYER)
	for child in _button_row.get_children():
		child.queue_free()
	var roster := battle.data.roster(_roster_era)
	var slot := 1
	for unit_id in roster:
		var row := battle.data.unit(unit_id)
		var marker := "~" if battle.data.is_provisional(unit_id) else ""
		var text := "%d  %s  %d%s" % [slot, row.get("name", unit_id),
			int(row.get("cost", 0)), marker]
		var chosen: String = unit_id
		var button := _button(_button_row, text, func() -> void:
			_train(chosen))
		button.tooltip_text = String(row.get("blurb", "")) + (
			"  (art is provisional: human review pending)" if marker == "~" else "")
		slot += 1


func _on_refused(_side: int, reason: String) -> void:
	_notice.text = "Refused: %s" % reason
	_notice_timer = 2.5


func _on_match_ended(result: String) -> void:
	_end_panel.visible = true
	var wording := {
		"victory": "VICTORY — the enemy base has fallen.",
		"defeat": "DEFEAT — your base has fallen.",
		"draw": "DRAW — time ran out with both bases standing.",
	}
	_end_label.text = String(wording.get(result, result))


func _to_menu() -> void:
	get_tree().change_scene_to_file("res://scenes/main_menu.tscn")
