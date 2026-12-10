extends CanvasLayer

const UI := preload("res://scripts/ui_theme.gd")

## The heads-up display. It reads the battle, never writes to it except through the
## battle's own public API, so the HUD cannot invent a rule the simulation does not have.
##
## Every status carries a text label as well as a colour (REQ-C04, REQ-D03): the team
## legend says "you" and "enemy" in words, and a refused purchase prints its reason
## instead of only flashing red.
##
## The recruitment bar is built from cards and not from bare buttons (REQ-I03): each card
## states the unit's name, its cost, its role as characters and the key that trains it, and
## an unavailable card carries the reason the battle's own can_train() gave.
##
## The two moments a match has are presented rather than reported (REQ-I04): an era advance
## is announced by a banner that names the era, quotes its blurb and takes itself away, and
## the end of a match is a panel that states the outcome, the era reached, the units trained
## and the match time next to both ways out. Neither covers the field while the match runs.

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
var _focused_card: RosterCard
var _roster_scroll: ScrollContainer
var _roster_row: HBoxContainer
## The recruitment cards of the era on show, in roster order. The bar is rebuilt when the era
## changes and the cards are re-asked every frame, so a card never states a price the player
## has already been charged or a reason that has stopped being true (REQ-I03).
var _cards: Array = []
var _roster_era: int = -1
var _end_panel: Control
var _end_label: Label
## What the match came to, under the verdict: a player who has just won or lost reads the era
## reached, the units trained and the match time in the same place as the outcome (REQ-I04).
var _end_summary: Label
## The era announcement (REQ-I04): its own timer, so it hides itself without a dismissal and
## without stopping the clock the match runs on.
var _era_banner: Control
var _era_banner_title: Label
var _era_banner_blurb: Label
var _era_banner_timer: float = 0.0
var _notice_timer: float = 0.0
## The pause sheet: the one place a player can slow the presentation down. It is a display
## panel, not a rule, so it offers the visual settings and nothing that changes the match.
var _pause_sheet: Control
var _pause_buttons: Dictionary = {}
var _player_accent: ColorRect
var _enemy_accent: ColorRect
## The CVD-safe team cue, inline in each base's health header: a blue square/shield for the
## player and an orange triangle/chevron for the enemy, so the side reads from a shape and not
## from a hue. Built from the delivered chrome when it is staged, drawn otherwise (REQ-I02).
var _player_badge: Control
var _enemy_badge: Control


## A square or a triangle painted in the team colour, used only when the delivered badge art
## is not staged. It is a fallback for the same cue, never a second, competing one.
class TeamBadge:
	extends Control
	var colour: Color = Color.WHITE
	var shape: String = "square"

	func _ready() -> void:
		custom_minimum_size = Vector2(18, 18)
		size = Vector2(18, 18)
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		queue_redraw()

	func _draw() -> void:
		var ink := Color(0.02, 0.022, 0.03, 0.92)
		var rect := Rect2(Vector2(1, 1), size - Vector2(2, 2))
		if shape == "square":
			draw_rect(rect, colour, true)
			draw_rect(rect, ink, false, 2.0)
		else:
			var tri := PackedVector2Array([Vector2(size.x * 0.5, rect.position.y),
				Vector2(rect.end.x, rect.end.y), Vector2(rect.position.x, rect.end.y)])
			draw_colored_polygon(tri, colour)
			draw_polyline(PackedVector2Array([tri[0], tri[1], tri[2], tri[0]]), ink, 2.0)
var _player_base_bar: ProgressBar
var _enemy_base_bar: ProgressBar


func _ready() -> void:
	_build()
	battle.match_ended.connect(_on_match_ended)
	battle.refused.connect(_on_refused)
	battle.era_advanced.connect(_on_era_advanced)


func _build() -> void:
	_root = Control.new()
	_root.name = "Root"
	_root.anchor_right = 1.0
	_root.anchor_bottom = 1.0
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	# One visual language for the whole interface: the same ink-outlined plates the menu uses,
	# so the playable screen stops looking like a developer panel (REQ-L05).
	_root.theme = UI.build()
	add_child(_root)

	# The status strip: one row per side, each with its team's accent bar and a real health
	# bar under the numbers. A base's state is the thing a player checks most often, and two
	# numbers separated by a slash are not a bar.
	var top := PanelContainer.new()
	top.name = "StatusStrip"
	top.position = Vector2(12, 10)
	top.custom_minimum_size = Vector2(700, 0)
	var top_box := VBoxContainer.new()
	top_box.add_theme_constant_override("separation", 4)
	top.add_child(top_box)

	var player_row := HBoxContainer.new()
	player_row.add_theme_constant_override("separation", 8)
	top_box.add_child(player_row)
	_player_badge = _team_badge(player_row, Battle.SIDE_PLAYER, BLUE)
	_player_accent = _accent_bar(player_row, BLUE)
	var player_stack := VBoxContainer.new()
	player_stack.add_theme_constant_override("separation", 3)
	player_row.add_child(player_stack)
	_player_info = _label(player_stack, "", BLUE, 16)
	_player_base_bar = _health_bar(player_stack, BLUE)

	var enemy_row := HBoxContainer.new()
	enemy_row.add_theme_constant_override("separation", 8)
	top_box.add_child(enemy_row)
	_enemy_badge = _team_badge(enemy_row, Battle.SIDE_ENEMY, ORANGE)
	_enemy_accent = _accent_bar(enemy_row, ORANGE)
	var enemy_stack := VBoxContainer.new()
	enemy_stack.add_theme_constant_override("separation", 3)
	enemy_row.add_child(enemy_stack)
	_enemy_info = _label(enemy_stack, "", ORANGE, 16)
	_enemy_base_bar = _health_bar(enemy_stack, ORANGE)

	_timer = _label(top_box, "", INK, 14)
	# The team cue belongs with the status it explains, not plastered across the sky the
	# playtest complained about: one short line inside the status panel. The onboarding that
	# used to be shouted over the field now lives in the Player Experience guide (REQ-L01).
	var legend := _label(top_box,
		"Legend: YOU are blue, from the left; the ENEMY is orange, from the right.",
		DIM, 12)
	legend.name = "Legend"
	legend.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	legend.custom_minimum_size = Vector2(676, 0)
	_root.add_child(top)
	top.reset_size()

	_bottom_bar()
	_pause_sheet = _build_pause_sheet()
	_end_panel = _build_end_panel()
	_era_banner = _build_era_banner()


func _team_badge(parent: Node, side: int, colour: Color) -> Control:
	## The delivered badge (batch06c) when it staged, the drawn shape otherwise; either way the
	## node carries `shape` on its meta so a test can assert the cue without a pixel.
	var shape := "square" if side == Battle.SIDE_PLAYER else "triangle"
	var file := "blue_shield" if side == Battle.SIDE_PLAYER else "orange_chevron"
	var path := "res://assets/ui/chrome/team_badge_%s.png" % file
	var node: Control
	if ResourceLoader.exists(path):
		var tex := TextureRect.new()
		tex.texture = load(path) as Texture2D
		tex.custom_minimum_size = Vector2(18, 18)
		tex.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		tex.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		tex.mouse_filter = Control.MOUSE_FILTER_IGNORE
		node = tex
	else:
		var badge := TeamBadge.new()
		badge.colour = colour
		badge.shape = shape
		node = badge
	node.name = "TeamBadge"
	node.set_meta("shape", shape)
	parent.add_child(node)
	return node


## The shape each base's header carries, for the geometry suite to read back: "square" for the
## player, "triangle" for the enemy, never a bare colour (REQ-I02).
func team_cue_shape(side: int) -> String:
	var node: Control = _player_badge if side == Battle.SIDE_PLAYER else _enemy_badge
	return String(node.get_meta("shape", "")) if node != null else ""


func _accent_bar(parent: Node, colour: Color) -> ColorRect:
	## A 4 px spine down the side of a status row: the team colour, in a shape as well as a
	## hue, and never the only thing that says which side a row belongs to.
	var bar := ColorRect.new()
	bar.color = colour
	bar.custom_minimum_size = Vector2(4, 0)
	parent.add_child(bar)
	return bar


func _health_bar(parent: Node, colour: Color) -> ProgressBar:
	var bar := ProgressBar.new()
	bar.custom_minimum_size = Vector2(420, 7)
	bar.show_percentage = false
	bar.max_value = 100.0
	bar.value = 100.0
	var back := StyleBoxFlat.new()
	back.bg_color = Color(0.05, 0.055, 0.075)
	back.set_corner_radius_all(2)
	var fill := StyleBoxFlat.new()
	fill.bg_color = colour.darkened(0.15)
	fill.set_corner_radius_all(2)
	bar.add_theme_stylebox_override("background", back)
	bar.add_theme_stylebox_override("fill", fill)
	parent.add_child(bar)
	return bar


func _bottom_bar() -> void:
	var panel := PanelContainer.new()
	var panel_y: float = float(battle.data.balance.get("battlefield", {}).get(
		"hud_bottom_panel_y", 620))
	var panel_h: float = float(battle.data.balance.get("battlefield", {}).get(
		"hud_bottom_panel_height", 100))
	panel.position = Vector2(0, panel_y)
	panel.size = Vector2(1280, panel_h)
	var column := VBoxContainer.new()
	# Tight rows: the status line is the third row and the panel is only
	# hud_bottom_panel_height tall, so the separation is trimmed rather than letting the bar
	# grow past the bottom of the screen and cover the lane it must not cover (REQ-L05).
	column.add_theme_constant_override("separation", 2)
	panel.add_child(column)

	var actions := HBoxContainer.new()
	column.add_child(actions)
	var advance_button := _button(actions, "Advance era (E)", _advance_era, "icon_era")
	advance_button.tooltip_text = ("Spend supplies and experience to reach the next era. "
		+ "The whole field is re-dressed for it, and both sides see the new era.")
	var turret_button := _button(actions, "Build turret (T)", _buy_turret)
	turret_button.tooltip_text = ("Place a defensive turret in front of your base. It fires "
		+ "on the nearest enemy in range and counts toward your population.")
	var base_button := _button(actions, "Reinforce base (B)", _upgrade_base, "icon_reinforce")
	base_button.tooltip_text = ("Raise the base health pool. It raises the ceiling; it does "
		+ "not repair the damage the base has already taken.")
	_button(actions, "Pause (Space)", func() -> void: battle.toggle_pause())
	_button(actions, "Effects (V)", func() -> void: _toggle_effects())
	_button(actions, "Restart (R)", func() -> void: battle.restart())
	_button(actions, "Menu (Esc)", func() -> void: _to_menu())

	# The roster grows as eras unlock, and a card is wider than a plain button was: the row
	# scrolls sideways rather than wrapping a card out of the panel, so the twelfth unit of
	# the final era is still reachable instead of being clipped away by the bar's height.
	var section: Dictionary = battle.data.recruitment()
	var card_height: float = float(section.get("card_min_height", 52))
	_roster_scroll = ScrollContainer.new()
	_roster_scroll.name = "RosterScroll"
	_roster_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	_roster_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_roster_scroll.custom_minimum_size = Vector2(0, card_height)
	# The row follows keyboard focus. Without this a player who recruits with the keyboard
	# moves the focus to a card that is scrolled out of the bar's one visible row and can no
	# longer see which card the next Enter will buy (REQ-B03, REQ-I03). Found by reading the
	# Codex UI studio's seven-viewport geometry suite, which is the only place it was checked.
	_roster_scroll.follow_focus = true
	column.add_child(_roster_scroll)

	_roster_row = HBoxContainer.new()
	_roster_row.name = "RosterRow"
	_roster_row.add_theme_constant_override("separation", 6)
	_roster_scroll.add_child(_roster_row)

	# The status line: the one place that answers "what am I pointing at" and "why was that
	# refused". It is bounded inside this panel, so it can never draw raw white text over the
	# units it is describing (the playtest's overlapping info line). It replaces the loose
	# notice that used to float at y = 548, across the lane.
	_notice = _label(column, "", Color(1.0, 0.85, 0.4), 12)
	_notice.name = "StatusLine"
	_notice.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_notice.custom_minimum_size = Vector2(1256, 0)
	_notice.clip_text = true
	_notice.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(panel)


func _build_pause_sheet() -> Control:
	## Paused is a screen, not a word appended to the clock. It carries the way back into the
	## match, the two ways out, and the settings a player might want (REQ-L04, REQ-L06).
	##
	## Two columns, because the first version was a single stack that measured 530 px tall on a
	## 720 px field and laid its last row over the action bar underneath. The layout dump in
	## reports/phase05/ui_layout_battle_paused.png is what showed it; a sheet that covers the
	## controls it is describing is not a sheet.
	var panel := PanelContainer.new()
	panel.name = "PauseSheet"
	panel.position = Vector2(376, 96)
	panel.custom_minimum_size = Vector2(528, 0)
	panel.visible = false
	var column := VBoxContainer.new()
	column.name = "Column"
	column.add_theme_constant_override("separation", 6)
	panel.add_child(column)

	var title := UI.outline(Label.new(), 34)
	title.text = "PAUSED"
	column.add_child(title)
	var note := _label(column, "The clock is stopped. Nothing is spent while it is.", DIM, 13)
	note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	# A wrapping label with no width wraps to one character per line: the panel then measures
	# 1300 px tall and hangs off the screen. The width is the sheet's own.
	note.custom_minimum_size = Vector2(496, 0)

	var actions := HBoxContainer.new()
	actions.name = "Actions"
	actions.add_theme_constant_override("separation", 6)
	column.add_child(actions)
	_button(actions, "Resume (Space)", func() -> void:
		# Closing the sheet is the pack's "a menu is dismissed", and it is the one control that
		# says so without a word (REQ-L06).
		_ui_sound("back")
		battle.toggle_pause())
	_button(actions, "Restart (R)", func() -> void: battle.restart())
	_button(actions, "Menu (Esc)", func() -> void: _to_menu())

	var rule := ColorRect.new()
	rule.color = Color(0.24, 0.26, 0.34)
	rule.custom_minimum_size = Vector2(0, 2)
	column.add_child(rule)

	var presentation := _label(column, "PRESENTATION", DIM, 12)
	presentation.add_theme_color_override("font_color", Color(0.72, 0.75, 0.82))
	var toggles := GridContainer.new()
	toggles.name = "Toggles"
	toggles.columns = 2
	toggles.add_theme_constant_override("h_separation", 6)
	toggles.add_theme_constant_override("v_separation", 6)
	column.add_child(toggles)
	_pause_buttons["shake"] = _button(toggles, "", _toggle_shake)
	_pause_buttons["flash"] = _button(toggles, "", _toggle_flash)
	_pause_buttons["trails"] = _button(toggles, "", _toggle_trails)
	_pause_buttons["effects"] = _button(toggles, "", _toggle_effects)
	_pause_buttons["motion"] = _button(toggles, "", _toggle_reduced_motion, "icon_reduced_motion")
	_pause_buttons["motion"].tooltip_text = (
		"Stops camera shake and animation blending. Unit movement remains visible.")

	var sounds := _label(column, "SOUND", DIM, 12)
	sounds.add_theme_color_override("font_color", Color(0.72, 0.75, 0.82))
	var volumes := GridContainer.new()
	volumes.name = "Volumes"
	volumes.columns = 2
	volumes.add_theme_constant_override("h_separation", 6)
	volumes.add_theme_constant_override("v_separation", 6)
	column.add_child(volumes)
	_pause_buttons["master"] = _button(volumes, "", _cycle_master, "icon_audio_mute")
	_pause_buttons["sfx"] = _button(volumes, "", _cycle_sfx)
	_pause_buttons["ambience"] = _button(volumes, "", _cycle_ambience)
	_pause_buttons["music"] = _button(volumes, "", _cycle_music)

	# The provisional-art stamp is gone from the running game. Provenance did not disappear:
	# it lives where it is authoritative (game/assets/art_manifest.json, units_manifest.json)
	# instead of as a line of developer text on a settings sheet.
	_refresh_pause_buttons()
	_root.add_child(panel)
	return panel


func _refresh_pause_buttons() -> void:
	## Read back from the battle, so a sheet opened again states what is true now instead of
	## what the last click thought it was.
	if _pause_buttons.is_empty():
		return
	_pause_buttons["shake"].text = "Screen shake: %s" % ("on" if battle.shake_enabled else "off")
	_pause_buttons["flash"].text = "Hit flashes: %s" % ("on" if battle.flash_enabled else "off")
	_pause_buttons["trails"].text = "Shot trails: %s" % ("on" if battle.trail_enabled else "off")
	_pause_buttons["effects"].text = "Dust and debris: %s" % ("on" if battle.show_effects else "off")
	_pause_buttons["motion"].text = "Reduce motion: %s" % (
		"on" if battle.reduced_motion else "off")
	var sound: AudioDirector = battle.audio()
	if sound != null:
		_pause_buttons["master"].text = "Master volume: %d%%" % int(
			round(sound.master_volume * 100.0))
		_pause_buttons["sfx"].text = "Effects volume: %d%%" % int(round(sound.sfx_volume * 100.0))
		_pause_buttons["ambience"].text = "Ambience volume: %d%%" % int(
			round(sound.ambience_volume * 100.0))
		_pause_buttons["music"].text = "Music volume: %d%%" % int(round(sound.music_volume * 100.0))


func _toggle_shake() -> void:
	battle.shake_enabled = not battle.shake_enabled
	_refresh_pause_buttons()
	_persist_preferences()


func _toggle_flash() -> void:
	battle.flash_enabled = not battle.flash_enabled
	_refresh_pause_buttons()
	_persist_preferences()


func _toggle_reduced_motion() -> void:
	battle.set_reduced_motion(not battle.reduced_motion)
	_refresh_pause_buttons()
	_persist_preferences()


func _cycle_master() -> void:
	var sound: AudioDirector = battle.audio()
	if sound == null:
		return
	var steps := [0.0, 0.25, 0.5, 0.75, 1.0]
	var next: float = float(steps[0])
	for step in steps:
		if step > sound.master_volume + 0.01:
			next = step
			break
	sound.set_master_volume(next)
	_refresh_pause_buttons()
	_persist_preferences()


func _cycle_sfx() -> void:
	## Four steps, not a slider: a prototype is played with a keyboard, and a stepped value is
	## readable in the button's own label.
	var sound: AudioDirector = battle.audio()
	if sound == null:
		return
	var steps := [0.0, 0.35, 0.7, 1.0]
	var current := sound.sfx_volume
	var next: float = float(steps[0])
	for step in steps:
		if step > current + 0.01:
			next = step
			break
	sound.set_sfx_volume(next)
	sound.play("click", 0.0)
	_refresh_pause_buttons()
	_persist_preferences()


func _cycle_ambience() -> void:
	var sound: AudioDirector = battle.audio()
	if sound == null:
		return
	var steps := [0.0, 0.2, 0.35, 0.6]
	var current := sound.ambience_volume
	var next: float = float(steps[0])
	for step in steps:
		if step > current + 0.01:
			next = step
			break
	sound.set_ambience_volume(next)
	_refresh_pause_buttons()
	_persist_preferences()


func _cycle_music() -> void:
	## The themes ship at zero: a track nobody has heard yet should not open over a match.
	var sound: AudioDirector = battle.audio()
	if sound == null:
		return
	var steps := [0.0, 0.15, 0.3, 0.5]
	var current := sound.music_volume
	var next: float = float(steps[0])
	for step in steps:
		if step > current + 0.01:
			next = step
			break
	sound.set_music_volume(next)
	_refresh_pause_buttons()
	_persist_preferences()


func _toggle_trails() -> void:
	battle.trail_enabled = not battle.trail_enabled
	_refresh_pause_buttons()
	_persist_preferences()


func _persist_preferences() -> void:
	if not battle.save_preferences():
		_notice.text = "Settings could not be saved. Your changes apply to this match."
		_notice_timer = 3.0


func _build_end_panel() -> Control:
	# The verdict is the headline; under it the match reports what it cost. The panel is
	# hidden and covers nothing while the match runs, which is what keeps the field playable
	# to the last second (REQ-I04).
	var panel := ColorRect.new()
	panel.name = "EndPanel"
	panel.color = Color(0.03, 0.03, 0.05, 0.86)
	panel.anchor_right = 1.0
	panel.anchor_bottom = 1.0
	panel.visible = false
	panel.mouse_filter = Control.MOUSE_FILTER_STOP
	var sheet := PanelContainer.new()
	sheet.name = "EndSheet"
	sheet.position = Vector2(330, 196)
	sheet.custom_minimum_size = Vector2(620, 0)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 10)
	sheet.add_child(box)
	panel.add_child(sheet)
	_end_label = UI.outline(Label.new(), 40)
	box.add_child(_end_label)
	_end_summary = _label(box, "", DIM, 17)
	_end_summary.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_end_summary.custom_minimum_size = Vector2(560, 0)
	_button(box, "Play again (R)", func() -> void: battle.restart())
	_button(box, "Back to menu (Esc)", func() -> void: _to_menu())
	_root.add_child(panel)
	return panel


func _build_era_banner() -> Control:
	# A banner and not a modal: it ignores the mouse and holds no button, so a player who is
	# mid-fight when their era turns over keeps playing underneath it (REQ-I04).
	var panel := PanelContainer.new()
	panel.name = "EraBanner"
	panel.position = Vector2(340, 150)
	panel.size = Vector2(600, 92)
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.visible = false
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 4)
	panel.add_child(column)
	_era_banner_title = _label(column, "", INK, 26)
	_era_banner_blurb = _label(column, "", DIM, 15)
	_era_banner_blurb.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_era_banner_blurb.custom_minimum_size = Vector2(560, 0)
	_root.add_child(panel)
	return panel


func _label(parent: Node, text: String, colour: Color, size: int) -> Label:
	var label := Label.new()
	label.text = text
	label.add_theme_color_override("font_color", colour)
	label.add_theme_font_size_override("font_size", size)
	parent.add_child(label)
	return label


func _button(parent: Node, text: String, action: Callable, icon_name: String = "") -> Button:
	var button := Button.new()
	button.text = text
	# An icon where one exists, never instead of the word: the label still says what the action
	# does, so the icon is a faster read and not the only read (REQ-L05).
	if icon_name != "":
		var path := "res://assets/ui/icons/%s.png" % icon_name
		if ResourceLoader.exists(path):
			button.icon = load(path) as Texture2D
			button.expand_icon = true
			button.add_theme_constant_override("icon_max_width", 20)
	button.pressed.connect(action)
	# A pointer going over a control is quiet by design in the pack (-10 dB on the UI trim),
	# and it is the difference between a sheet that answers and a sheet that waits.
	button.mouse_entered.connect(func() -> void: _ui_sound("hover"))
	parent.add_child(button)
	return button


func _ui_sound(cue: String) -> void:
	## One place for the interface's own cues, so a button added later cannot forget it.
	if battle == null:
		return
	var sound: AudioDirector = battle.audio()
	if sound != null:
		sound.play(cue)


func _process(delta: float) -> void:
	if battle == null:
		return
	if _notice_timer > 0.0:
		_notice_timer -= delta
	if _era_banner_timer > 0.0:
		_era_banner_timer -= delta
		if _era_banner_timer <= 0.0:
			_era_banner.visible = false
	_refresh()
	_handle_keys()


func _handle_keys() -> void:
	if Input.is_action_just_pressed("ui_cancel"):
		_to_menu()
		return
	if _just_pressed("space", KEY_SPACE):
		battle.toggle_pause()
	# The shortcuts are the ones the cards print, so the key a player reads on a card is the
	# key that trains it (REQ-I03): both come from the same declaration in balance.json.
	for card in _cards:
		var code := RosterCard.keycode_for(card.shortcut)
		if code >= 0 and _just_pressed("shortcut_%s" % card.shortcut, code):
			_train(card.unit_id)
	if _just_pressed("e", KEY_E):
		_advance_era()
	if _just_pressed("t", KEY_T):
		_buy_turret()
	if _just_pressed("b", KEY_B):
		_upgrade_base()
	if _just_pressed("r", KEY_R):
		battle.restart()
	if _just_pressed("v", KEY_V):
		_toggle_effects()


var _key_state: Dictionary = {}


func _just_pressed(name: String, code: int) -> bool:
	## True on the frame the key goes down, so holding a key trains one unit and not a stream
	## of them.
	var down := Input.is_key_pressed(code)
	var was := bool(_key_state.get(name, false))
	_key_state[name] = down
	return down and not was


## The cards on the bar, in roster order. The smoke suite reads them to hold every era's
## roster to REQ-I03 without re-deriving the bar in the checker.
func roster_cards() -> Array:
	return _cards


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
	_refresh_pause_buttons()
	_persist_preferences()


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
	_timer.text = "Match time %d:%02d   ·   era advance needs %s supplies" % [
		int(snap["time"]) / 60, int(snap["time"]) % 60, _supplies_for_era()]
	if _player_base_bar != null:
		_player_base_bar.value = 100.0 * clampf(
			float(player["base_health"]) / maxf(float(player["base_max_health"]), 0.001), 0.0, 1.0)
	if _enemy_base_bar != null:
		_enemy_base_bar.value = 100.0 * clampf(
			float(enemy["base_health"]) / maxf(float(enemy["base_max_health"]), 0.001), 0.0, 1.0)
	if _pause_sheet != null:
		_pause_sheet.visible = snap["paused"] and not _end_panel.visible
	if snap["paused"]:
		_timer.text += "  PAUSED"
	if battle.era_index(Battle.SIDE_PLAYER) != _roster_era:
		_rebuild_roster()
	_refresh_cards()
	_show_focus_hint()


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
	## One card per unlocked unit, in the order the roster sells them. Everything the card
	## prints is data: the name and the cost from units.json, the role and its glyph from
	## balance.json's recruitment section, the shortcut from the declaration there so no two
	## cards on the bar share a key (REQ-I03).
	_roster_era = battle.era_index(Battle.SIDE_PLAYER)
	_focused_card = null
	for child in _roster_row.get_children():
		_roster_row.remove_child(child)
		child.queue_free()
	_cards.clear()
	var section: Dictionary = battle.data.recruitment()
	var card_width: float = float(section.get("card_min_width", 132))
	var roster := battle.data.roster(_roster_era)
	var slot := 0
	for unit_id in roster:
		var row := battle.data.unit(unit_id)
		var role_id := battle.data.unit_role(unit_id)
		var card := RosterCard.new()
		card.custom_minimum_size = Vector2(card_width, 0)
		card.setup(row, battle.data.shortcut_for_slot(slot), role_id,
			battle.data.role_glyph(role_id), battle.data.is_provisional(unit_id))
		var chosen: String = unit_id
		card.button.pressed.connect(func() -> void: _train(chosen))
		card.button.focus_entered.connect(func() -> void: _set_focused_card(card))
		card.button.focus_exited.connect(func() -> void: _clear_focused_card(card))
		_roster_row.add_child(card)
		_cards.append(card)
		slot += 1
	_refresh_cards()


func _set_focused_card(card: RosterCard) -> void:
	_focused_card = card
	_show_focus_hint()


func _clear_focused_card(card: RosterCard) -> void:
	if _focused_card == card:
		_focused_card = null
		_show_focus_hint()


func _show_focus_hint() -> void:
	if _notice == null or _notice_timer > 0.0:
		return
	var hint := ""
	if not battle.paused and not _end_panel.visible and is_instance_valid(_focused_card) \
			and _focused_card.button.has_focus():
		var detail := _focused_card.button.tooltip_text.replace("\n", "  ")
		hint = "%s  |  %s  |  %s" % [
			_focused_card.button.text, _focused_card.role_id, detail]
	if _notice.text != hint:
		_notice.text = hint


func _refresh_cards() -> void:
	## What the battle says about each purchase right now. The reason is the battle's own
	## wording from can_train(), so a card can never explain a refusal the rules do not make.
	var ready_text := String(battle.data.recruitment().get("available_text", "ready"))
	for card in _cards:
		var check := battle.can_train(Battle.SIDE_PLAYER, card.unit_id)
		card.set_reason(String(check["reason"]), ready_text)


func _on_refused(_side: int, reason: String) -> void:
	_notice.text = "Refused: %s" % reason
	_notice_timer = 2.5
	var sound: AudioDirector = battle.audio()
	if sound != null:
		sound.play("denied", 0.0)


func _on_era_advanced(side: int, era_index: int) -> void:
	## The era that was reached, in its own words: the name and the blurb come from
	## ages.json, so the announcement and the ladder cannot drift apart (REQ-I04). Both sides
	## are announced, because an enemy who has moved up an era is something the player has to
	## be told before the next wave arrives.
	var era := battle.data.era(era_index)
	if era.is_empty():
		return
	var reached := "You have reached the %s"
	if side != Battle.SIDE_PLAYER:
		reached = "The enemy has reached the %s"
	_era_banner_title.text = reached % String(era.get("name", "next era"))
	_era_banner_blurb.text = String(era.get("blurb", ""))
	_era_banner.visible = true
	_era_banner_timer = float(battle.data.presentation().get("era_banner_seconds", 2.0))


func _on_match_ended(result: String) -> void:
	_end_panel.visible = true
	var wording := {
		"victory": "VICTORY — the enemy base has fallen.",
		"defeat": "DEFEAT — your base has fallen.",
		"draw": "DRAW — time ran out with both bases standing.",
	}
	_end_label.text = String(wording.get(result, result))
	var snap := battle.snapshot()
	var player: Dictionary = snap["sides"]["player"]
	var seconds := int(snap["time"])
	_end_summary.text = "Era reached: %s (era %d of %d)\nUnits trained: %d\nMatch time %d:%02d" % [
		String(player["era_name"]), int(player["era"]) + 1, battle.data.era_count(),
		int(player.get("trained", 0)), seconds / 60, seconds % 60]


func _to_menu() -> void:
	get_tree().change_scene_to_file("res://scenes/main_menu.tscn")
