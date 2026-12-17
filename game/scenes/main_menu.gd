extends Control

# preload, not the global class name: a freshly added script is not in the global class
# cache until the editor rescans, and a missing class name is a hard parse error.
const SELFTEST := preload("res://scripts/selftest.gd")
const FATAL := preload("res://scripts/fatal_data.gd")
const UI := preload("res://scripts/ui_theme.gd")
const ART := preload("res://scripts/art_library.gd")
const AUDIO := preload("res://scripts/audio_director.gd")
const PREFS := preload("res://scripts/presentation_settings.gd")

## Main menu. Its only job is to get the player into a match, and to be honest about what
## this build is: a prototype whose art is partly provisional.

const DATA_FAILURE := "The game data could not be read, so a match cannot start."

## The menu's own sound. The pack carries cursor cues for exactly this surface, and a menu that
## says nothing when it is pressed reads as a menu that did not register the press (REQ-L06).
var _audio: AudioDirector
var _settings_path: String = PREFS.FILE_PATH
## The line under the tier buttons that states the chosen tier in words.
var _difficulty_note: Label
var _settings_sheet: PanelContainer
var _settings_backdrop: ColorRect
var _master_slider: HSlider
var _master_value: Label
## Every volume channel's slider and percent label, keyed by its preference name
## ("master_volume", "sfx_volume", "ambience_volume", "music_volume").
var _volume_sliders: Dictionary = {}
var _volume_values: Dictionary = {}
var _mute_button: Button
var _fullscreen_button: Button
var _fullscreen: bool = false
var _muted: bool = false
var _master_volume: float = 1.0
var _smoke_pending: bool = false
var _smoke_exit_code: int = -1

const BLUE := Color(0.42, 0.64, 1.0)
const ORANGE := Color(1.0, 0.66, 0.32)
const INK := Color(0.92, 0.93, 0.96)
const DIM := Color(0.60, 0.63, 0.70)


func _ready() -> void:
	## The exported build proves itself through the shipped code path, not through a test
	## harness that is excluded from the pack (see game/scripts/selftest.gd).
	if SELFTEST.requested():
		var code: int = SELFTEST.run(get_tree())
		get_tree().quit(code)
		return
	if SELFTEST.smoke_requested():
		_smoke_pending = true
		return
	anchor_right = 1.0
	anchor_bottom = 1.0
	# REQ-H05: no readable data, no menu. A Play button would lead into a battlefield that
	# cannot be built, which is the failure the data error is supposed to end.
	if not GameData.shared().ok():
		_refuse_start()
		return
	_load_preferences()
	_audio = AUDIO.new()
	_audio.name = "MenuAudio"
	PREFS.apply_audio(_audio, PREFS.read(_settings_path))
	add_child(_audio)
	_audio.start_music("menu")
	_build()
	PREFS.apply_fullscreen(_fullscreen)


func _process(_delta: float) -> void:
	if _smoke_exit_code >= 0:
		get_tree().quit(_smoke_exit_code)
		return
	if _smoke_pending:
		_smoke_pending = false
		_smoke_exit_code = SELFTEST.run_smoke(get_tree())


func _build() -> void:
	## The menu is the game's cover: the generated key art fills the screen, a shade keeps the
	## left third readable, and the title sits on it as a display plate rather than as a label
	## in the top-left of a grey box. Everything on it is also stated in words, so the screen
	## still works if a plate ever fails to load (REQ-L05).
	theme = UI.build()

	var background := ColorRect.new()
	background.color = Color(0.05, 0.055, 0.075)
	background.anchor_right = 1.0
	background.anchor_bottom = 1.0
	add_child(background)

	var keyart := ART.menu_keyart()
	if keyart != null:
		var plate := TextureRect.new()
		plate.name = "KeyArt"
		plate.texture = keyart
		plate.anchor_right = 1.0
		plate.anchor_bottom = 1.0
		plate.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		plate.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		plate.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		plate.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(plate)
		# A horizontal shade under the text: the artwork stays visible on the right, and the
		# left third keeps a contrast a 15 px line can be read against.
		var shade := TextureRect.new()
		shade.name = "Shade"
		var gradient := Gradient.new()
		# The shade holds its full strength across the column the words occupy and only then
		# fades out: a linear ramp was already half transparent where the last paragraph ends,
		# so the key art's silhouettes read through the sentence (REQ-L05).
		gradient.offsets = PackedFloat32Array([0.0, 0.62, 1.0])
		gradient.set_color(0, Color(0.02, 0.022, 0.03, 0.94))
		gradient.set_color(1, Color(0.02, 0.022, 0.03, 0.86))
		gradient.set_color(2, Color(0.02, 0.022, 0.03, 0.0))
		var ramp := GradientTexture2D.new()
		ramp.gradient = gradient
		ramp.fill_from = Vector2(0.0, 0.5)
		ramp.fill_to = Vector2(1.0, 0.5)
		ramp.width = 512
		ramp.height = 8
		shade.texture = ramp
		shade.anchor_bottom = 1.0
		shade.offset_right = 900.0
		shade.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		shade.stretch_mode = TextureRect.STRETCH_SCALE
		shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(shade)

	var box := VBoxContainer.new()
	box.name = "MenuColumn"
	box.position = Vector2(96, 120)
	box.custom_minimum_size = Vector2(560, 0)
	box.add_theme_constant_override("separation", 10)
	add_child(box)

	var kicker := Label.new()
	kicker.name = "Kicker"
	kicker.text = "TWELVE ERAS  ·  ONE LANE  ·  ONE BASE LEFT STANDING"
	kicker.add_theme_font_size_override("font_size", 13)
	kicker.add_theme_color_override("font_color", ORANGE)
	box.add_child(kicker)

	var title := UI.outline(Label.new(), 60)
	title.text = ProjectSettings.get_setting("application/config/name")
	title.add_theme_constant_override("outline_size", 10)
	box.add_child(title)

	var rule := ColorRect.new()
	rule.color = Color(0.42, 0.64, 1.0, 0.75)
	rule.custom_minimum_size = Vector2(180, 3)
	box.add_child(rule)

	var subtitle := Label.new()
	subtitle.text = "A side-view war of eras. Train, advance, and take the far base."
	subtitle.add_theme_font_size_override("font_size", 18)
	subtitle.add_theme_color_override("font_color", INK)
	box.add_child(subtitle)

	var blurb := Label.new()
	blurb.text = ("You hold the left base (blue). The enemy holds the right (orange).\n"
		+ "Supplies trickle in; kills add a bounty. Advance through twelve eras to\n"
		+ "unlock stronger units. Destroy the enemy base to win.")
	blurb.add_theme_font_size_override("font_size", 15)
	blurb.add_theme_color_override("font_color", DIM)
	box.add_child(blurb)

	var spacer := Control.new()
	spacer.custom_minimum_size = Vector2(0, 10)
	box.add_child(spacer)

	_build_difficulty_row(box)

	var spacer2 := Control.new()
	spacer2.custom_minimum_size = Vector2(0, 10)
	box.add_child(spacer2)

	var play := Button.new()
	play.text = "Play"
	play.custom_minimum_size = Vector2(260, 54)
	UI.accent_button(play, BLUE)
	# A committed choice, which is the pack's own word for starting a match.
	play.pressed.connect(func() -> void:
		_ui("confirm")
		_start_match())
	_cue_on_hover(play)
	box.add_child(play)

	# Quit and the licence notice share a row: the notice has to be reachable from the menu
	# (REQ-H03) without pushing the honest "prototype build" note off the panel.
	var actions := HBoxContainer.new()
	actions.add_theme_constant_override("separation", 12)
	box.add_child(actions)

	var quit := Button.new()
	quit.text = "Quit"
	quit.custom_minimum_size = Vector2(110, 40)
	quit.pressed.connect(func() -> void:
		_ui("click")
		get_tree().quit())
	_cue_on_hover(quit)
	actions.add_child(quit)

	var settings_btn := Button.new()
	settings_btn.name = "SettingsButton"
	settings_btn.text = "Settings"
	settings_btn.custom_minimum_size = Vector2(140, 40)
	settings_btn.pressed.connect(func() -> void:
		_ui("click")
		_toggle_settings())
	_cue_on_hover(settings_btn)
	actions.add_child(settings_btn)

	# Player-experience lane: the field guide and the first-battle briefing are standalone
	# scenes; these two buttons are their only hook into the menu.
	var learn := HBoxContainer.new()
	learn.add_theme_constant_override("separation", 12)
	box.add_child(learn)
	box.move_child(learn, actions.get_index())
	for entry in [["How to play", "res://scenes/guide/onboarding.tscn"],
			["Field guide", "res://scenes/guide/field_guide.tscn"]]:
		var b := Button.new()
		b.text = entry[0]
		b.custom_minimum_size = Vector2(186, 40)
		var target: String = entry[1]
		b.pressed.connect(func() -> void:
			_ui("click")
			get_tree().change_scene_to_file(target))
		_cue_on_hover(b)
		learn.add_child(b)

	var credits := Button.new()
	credits.text = "Credits & Licences"
	credits.custom_minimum_size = Vector2(220, 40)
	credits.pressed.connect(func() -> void:
		_ui("click")
		_open_credits())
	_cue_on_hover(credits)
	actions.add_child(credits)

	# The small print lives in the footer, not at the end of the column: the column is already
	# as tall as the screen, and two more lines under the Credits button were drawn behind the
	# footer panel instead of above it (REQ-L05). The footer is measured from the bottom edge
	# and holds both lines, wrapped, so neither can be cut off by the window.
	var footer := PanelContainer.new()
	footer.name = "Footer"
	footer.anchor_top = 1.0
	footer.anchor_bottom = 1.0
	footer.offset_top = -48.0
	footer.offset_left = 0.0
	footer.offset_right = 900.0
	add_child(footer)
	var footer_lines := VBoxContainer.new()
	footer_lines.name = "FooterLines"
	footer_lines.add_theme_constant_override("separation", 2)
	footer.add_child(footer_lines)
	var legend := Label.new()
	legend.name = "Legend"
	legend.text = ("Team identity: blue from the left with round unit badges, orange from "
		+ "the right with diamond badges and labelled HUD markers — never colour alone.")
	legend.add_theme_font_size_override("font_size", 12)
	legend.add_theme_color_override("font_color", DIM)
	legend.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	footer_lines.add_child(legend)
	var note := Label.new()
	note.name = "PrototypeNote"
	# The footer is a screen a player reads, so it states the art's status in words and names
	# no pipeline file. Which manifest flags a cycle is a fact for the tools, not for the menu.
	note.text = ("Prototype build. Art: " + _art_summary())
	note.add_theme_font_size_override("font_size", 12)
	note.add_theme_color_override("font_color", Color(0.55, 0.58, 0.66))
	note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	footer_lines.add_child(note)
	_settings_sheet = _build_settings_sheet()


func _build_difficulty_row(parent: Control) -> void:
	## The five tiers of docs/GAME_DESIGN_SPEC.md §3, as five named buttons - not a slider and
	## not a number, because "Nightmare" tells a player what they are choosing and "4" does
	## not. The chosen tier is held in `Battle.selected_difficulty`, which the battlefield
	## reads as its default; the choice is echoed underneath so the menu states it in words as
	## well as in the pressed button (REQ-L05).
	var data := GameData.shared()
	var tiers: Array = data.difficulty_tiers()
	if tiers.is_empty():
		return
	var heading := Label.new()
	heading.text = "Difficulty"
	heading.add_theme_font_size_override("font_size", 13)
	heading.add_theme_color_override("font_color", DIM)
	parent.add_child(heading)

	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	parent.add_child(row)
	if Battle.selected_difficulty == "":
		Battle.selected_difficulty = data.difficulty_default()
	var buttons: Array = []
	for tier in tiers:
		var id := String(tier.get("id", ""))
		var label := String(tier.get("name", ""))
		var button := Button.new()
		button.text = label
		button.name = "Difficulty_%s" % id
		button.custom_minimum_size = Vector2(0, 34)
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		button.toggle_mode = true
		button.button_pressed = id == Battle.selected_difficulty
		button.tooltip_text = _difficulty_blurb(tier)
		button.pressed.connect(func() -> void:
			_choose_difficulty(id, buttons)
			_ui("click"))
		_cue_on_hover(button)
		row.add_child(button)
		buttons.append([id, button])

	_difficulty_note = Label.new()
	_difficulty_note.name = "DifficultyNote"
	_difficulty_note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_difficulty_note.custom_minimum_size = Vector2(420, 0)
	_difficulty_note.add_theme_font_size_override("font_size", 13)
	_difficulty_note.add_theme_color_override("font_color", DIM)
	parent.add_child(_difficulty_note)
	_state_difficulty_note()


func _choose_difficulty(id: String, buttons: Array) -> void:
	## One choice at a time: pressing a tier clears the others rather than leaving two buttons
	## pressed and the note describing one of them.
	Battle.selected_difficulty = id
	for entry in buttons:
		var button: Button = entry[1]
		button.button_pressed = String(entry[0]) == id
	_state_difficulty_note()


func _state_difficulty_note() -> void:
	if _difficulty_note == null:
		return
	var tier := GameData.shared().difficulty_tier(Battle.selected_difficulty)
	var blurb := _difficulty_blurb(tier)
	var hazard := ""
	if float(tier.get("hesitation_chance", 0.0)) <= 0.05:
		hazard = " Nothing about it is left to chance." if OS.get_locale_language() != "de" \
			else " Hier bleibt nichts dem Zufall überlassen."
	_difficulty_note.text = "%s: %s%s" % [String(tier.get("name", "")),
		blurb, hazard]


func _difficulty_blurb(tier: Dictionary) -> String:
	if OS.get_locale_language() == "de" and not String(tier.get("blurb_de", "")).is_empty():
		return String(tier["blurb_de"])
	return String(tier.get("blurb", ""))


func _art_summary() -> String:
	var data := GameData.shared()
	var accepted := 0
	var total := 0
	for unit_id in data.units.keys():
		for cycle in ["idle", "walk", "attack", "hit", "death"]:
			var status := data.review_status(unit_id, cycle)
			if status == "MISSING":
				continue
			total += 1
			if status == "ACCEPTED":
				accepted += 1
	return "%d of %d unit cycles human-accepted, the rest provisional." % [accepted, total]


func _cue_on_hover(control: Control) -> void:
	## The cursor cue, on the pointer only. Keyboard focus moves between controls too, and a
	## cue fired from focus would answer a key the player has not pressed yet.
	control.mouse_entered.connect(func() -> void: _ui("hover"))


func _ui(cue: String) -> void:
	_audio.play(cue)


func _load_preferences() -> void:
	var preferences: Dictionary = PREFS.read(_settings_path)
	_master_volume = float(preferences.get("master_volume", 1.0))
	_muted = bool(preferences.get("muted", false))
	_fullscreen = bool(preferences.get("fullscreen", false))


func _save_preferences() -> bool:
	# Merge over the stored profile so battle presentation flags survive a menu save, and
	# write all four channels: SFX/ambience set here must be what battle and credits read.
	var merged: Dictionary = PREFS.read(_settings_path)
	if _audio != null:
		_master_volume = _audio.master_volume
		merged["master_volume"] = _audio.master_volume
		merged["sfx_volume"] = _audio.sfx_volume
		merged["ambience_volume"] = _audio.ambience_volume
		merged["music_volume"] = _audio.music_volume
	else:
		merged["master_volume"] = _master_volume
	merged["muted"] = _muted
	merged["fullscreen"] = _fullscreen
	return PREFS.write(merged, _settings_path)


func _build_settings_sheet() -> PanelContainer:
	_settings_backdrop = ColorRect.new()
	_settings_backdrop.name = "SettingsBackdrop"
	_settings_backdrop.color = Color(0.03, 0.03, 0.05, 0.78)
	_settings_backdrop.anchor_right = 1.0
	_settings_backdrop.anchor_bottom = 1.0
	_settings_backdrop.mouse_filter = Control.MOUSE_FILTER_STOP
	_settings_backdrop.visible = false
	add_child(_settings_backdrop)

	var panel := PanelContainer.new()
	panel.name = "SettingsSheet"
	# Centred on the actual viewport, not pinned to a 1280x720 corner: the sheet stays in
	# the middle at wider aspect ratios and still fits 1280x720 with room to spare.
	panel.anchor_left = 0.5
	panel.anchor_top = 0.5
	panel.anchor_right = 0.5
	panel.anchor_bottom = 0.5
	panel.offset_left = -300.0
	panel.offset_right = 300.0
	panel.offset_top = -196.0
	panel.offset_bottom = 196.0
	panel.custom_minimum_size = Vector2(600, 0)
	panel.visible = false
	panel.visibility_changed.connect(func() -> void:
		if _settings_backdrop != null:
			_settings_backdrop.visible = panel.visible)
	var column := VBoxContainer.new()
	column.name = "Column"
	column.add_theme_constant_override("separation", 10)
	panel.add_child(column)

	var heading := UI.outline(Label.new(), 30)
	heading.text = "SETTINGS"
	column.add_child(heading)

	# Four channels, each a full 0-100% slider. Music used to be the only channel beside
	# master here, and its low default multiplied by master felt capped at half volume.
	for entry in [["master_volume", "Master volume", "MasterSlider", "MasterValue"],
			["sfx_volume", "SFX volume", "SfxSlider", "SfxValue"],
			["ambience_volume", "Ambience volume", "AmbienceSlider", "AmbienceValue"],
			["music_volume", "Music volume", "MusicSlider", "MusicValue"]]:
		_add_volume_row(column, entry[0], entry[1], entry[2], entry[3])

	var toggles := HBoxContainer.new()
	toggles.add_theme_constant_override("separation", 12)
	column.add_child(toggles)

	_mute_button = Button.new()
	_mute_button.name = "MuteButton"
	_mute_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_mute_button.pressed.connect(func() -> void:
		_muted = not _muted
		if _audio != null:
			_audio.set_muted(_muted)
		_refresh_settings_ui()
		_save_preferences()
		if not _muted:
			_ui("click"))
	_cue_on_hover(_mute_button)
	toggles.add_child(_mute_button)

	_fullscreen_button = Button.new()
	_fullscreen_button.name = "FullscreenButton"
	_fullscreen_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_fullscreen_button.pressed.connect(func() -> void:
		_ui("click")
		_toggle_fullscreen())
	_cue_on_hover(_fullscreen_button)
	toggles.add_child(_fullscreen_button)

	var close := Button.new()
	close.name = "CloseSettingsButton"
	close.text = "Close"
	close.custom_minimum_size = Vector2(140, 38)
	close.pressed.connect(func() -> void:
		_save_preferences()
		_ui("back")
		panel.visible = false)
	_cue_on_hover(close)
	column.add_child(close)

	add_child(panel)
	_refresh_settings_ui()
	return panel


func _channel_volume(key: String) -> float:
	if _audio == null:
		return _master_volume if key == "master_volume" else 0.0
	return float(_audio.get(key))


func _add_volume_row(parent: Control, key: String, label_text: String,
		slider_name: String, value_name: String) -> void:
	## One labelled 0-100% slider. Moving it applies the level at once - menu music is
	## audible while dragging, SFX answers with a click on release, ambience (a battle
	## bed) takes the new level into the match - and persists it, so what the player
	## hears is what the next screen restores.
	var row := HBoxContainer.new()
	row.name = slider_name + "Row"
	row.add_theme_constant_override("separation", 10)
	parent.add_child(row)
	var label := Label.new()
	label.text = label_text
	label.custom_minimum_size = Vector2(150, 0)
	row.add_child(label)
	var slider := HSlider.new()
	slider.name = slider_name
	slider.min_value = 0.0
	slider.max_value = 1.0
	slider.step = 0.01
	slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	slider.tooltip_text = "%s, 0 to 100 percent" % label_text
	slider.set_value_no_signal(_channel_volume(key))
	slider.value_changed.connect(func(val: float) -> void:
		if _audio != null:
			_audio.call("set_" + key, clampf(val, 0.0, 1.0))
		if key == "master_volume":
			_master_volume = clampf(val, 0.0, 1.0)
		_refresh_settings_ui()
		_save_preferences())
	slider.drag_ended.connect(func(_changed: bool) -> void:
		_save_preferences()
		# Audible proof for the channels with no bed playing in the menu.
		if key in ["master_volume", "sfx_volume"] and not _muted:
			_ui("click"))
	row.add_child(slider)
	var value := Label.new()
	value.name = value_name
	value.custom_minimum_size = Vector2(52, 0)
	value.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	row.add_child(value)
	_volume_sliders[key] = slider
	_volume_values[key] = value
	if key == "master_volume":
		_master_slider = slider
		_master_value = value


func _refresh_settings_ui() -> void:
	for key in _volume_sliders:
		var slider: HSlider = _volume_sliders[key]
		var value: Label = _volume_values[key]
		var level := _channel_volume(key)
		slider.set_value_no_signal(level)
		value.text = "%d%%" % int(round(level * 100.0))
	if _mute_button != null:
		_mute_button.text = "Mute: %s" % ("on" if _muted else "off")
	if _fullscreen_button != null:
		_fullscreen_button.text = "Fullscreen: %s" % ("on" if _fullscreen else "off")


func open_settings() -> void:
	if _settings_sheet == null:
		return
	_refresh_settings_ui()
	_settings_sheet.visible = true


func _toggle_settings() -> void:
	if _settings_sheet == null:
		return
	if _settings_sheet.visible:
		_settings_sheet.visible = false
	else:
		open_settings()


func _toggle_fullscreen() -> void:
	_fullscreen = not _fullscreen
	PREFS.apply_fullscreen(_fullscreen)
	_refresh_settings_ui()
	_save_preferences()


func _refuse_start() -> void:
	## One screen, named, listing every file the loader could not use. Shown in place of the
	## menu so the only thing on offer is an honest reason and a way out.
	if get_node_or_null("FatalDataScreen") != null:
		return
	var screen: Control = FATAL.new()
	screen.show_failure(DATA_FAILURE, GameData.shared().errors)
	add_child(screen)


func _start_match() -> void:
	if not GameData.shared().ok():
		_refuse_start()
		return
	# The battlefield reads this static as the default tier, so the match the player starts is
	# the match the menu described. An empty choice falls back to the data's own default.
	if Battle.selected_difficulty == "":
		Battle.selected_difficulty = GameData.shared().difficulty_default()
	get_tree().change_scene_to_file("res://scenes/battle.tscn")


func _open_credits() -> void:
	get_tree().change_scene_to_file("res://scenes/credits.tscn")


func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventKey and event.pressed and not event.echo):
		return
	var key := event as InputEventKey
	if key.keycode == KEY_F11:
		_toggle_fullscreen()
		return
	if key.keycode == KEY_ESCAPE and _settings_sheet != null and _settings_sheet.visible:
		_save_preferences()
		_ui("back")
		_settings_sheet.visible = false
		return
	if key.keycode == KEY_ENTER and (_settings_sheet == null or not _settings_sheet.visible):
		_start_match()
