extends Control

## Credits and licences (REQ-H03).
##
## The text is not repeated in code: it is read from `res://THIRD_PARTY_NOTICES.txt`, the
## same file the export packs (game/export_presets.cfg, include_filter) and the same file a
## player finds next to the executable's data. A copy pasted into a script would drift from
## the notice the release actually ships, and this screen would then be a claim rather than
## a view of the artefact.
##
## If the file is not in the pack the screen says so. A blank panel would hide exactly the
## packaging defect this screen exists to make impossible to miss.

const NOTICES := "res://THIRD_PARTY_NOTICES.txt"
const UI := preload("res://scripts/ui_theme.gd")
const ART := preload("res://scripts/art_library.gd")
const AUDIO := preload("res://scripts/audio_director.gd")
const PREFS := preload("res://scripts/presentation_settings.gd")

const BLUE := Color(0.42, 0.64, 1.0)
const INK := Color(0.92, 0.93, 0.96)
const DIM := Color(0.60, 0.63, 0.70)

var _audio: AudioDirector
var _settings_path: String = PREFS.FILE_PATH


func _ready() -> void:
	anchor_right = 1.0
	anchor_bottom = 1.0
	_build()


func _build() -> void:
	theme = UI.build()
	var background := ColorRect.new()
	background.color = Color(0.06, 0.07, 0.10)
	background.anchor_right = 1.0
	background.anchor_bottom = 1.0
	add_child(background)

	# The menu's key art, dimmed: one screen of this game should not look like a different
	# game. Dimming rather than tinting keeps thirteen-pixel body text readable on top of it.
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
		plate.modulate = Color(0.30, 0.31, 0.38, 1.0)
		plate.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(plate)

	var title := UI.outline(Label.new(), 36)
	title.text = "CREDITS & LICENCES"
	title.position = Vector2(120, 44)
	add_child(title)

	var subtitle := Label.new()
	subtitle.text = "The third-party notice that ships with this build, shown from the packaged file."
	subtitle.position = Vector2(120, 96)
	subtitle.add_theme_font_size_override("font_size", 14)
	subtitle.add_theme_color_override("font_color", DIM)
	add_child(subtitle)

	# RichTextLabel scrolls its own text; wrapping it in a ScrollContainer made the label
	# collapse to a narrow minimum width and broke the lines in the middle of sentences.
	var body := RichTextLabel.new()
	body.name = "Notices"
	body.text = _notices_text()
	body.position = Vector2(120, 132)
	body.size = Vector2(1040, 470)
	body.scroll_active = true
	body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	body.add_theme_font_size_override("normal_font_size", 13)
	body.add_theme_color_override("default_color", INK)
	add_child(body)

	var back := Button.new()
	back.text = "Back"
	back.position = Vector2(120, 626)
	back.custom_minimum_size = Vector2(160, 40)
	back.add_theme_color_override("font_color", BLUE)
	# The same two cues the menu uses, from a director of this screen's own: the pack's word
	# for a dismissed menu is "back", and a screen reached from the menu should sound like it.
	back.pressed.connect(func() -> void:
		_ui("back")
		_to_menu())
	back.mouse_entered.connect(func() -> void: _ui("hover"))
	add_child(back)


func _ui(cue: String) -> void:
	if _audio == null:
		_audio = AUDIO.new()
		_audio.name = "MenuAudio"
		var preferences: Dictionary = PREFS.read(_settings_path)
		_audio.set_master_volume(float(preferences.get("master_volume", _audio.master_volume)))
		_audio.set_sfx_volume(float(preferences.get(
			"sfx_volume", _audio.sfx_volume)))
		add_child(_audio)
	_audio.play(cue)


## The notice as it is packaged. A missing file is reported as a packaging defect instead
## of being papered over with an empty string.
func _notices_text() -> String:
	if not FileAccess.file_exists(NOTICES):
		return ("%s is missing from this build. The build therefore does not carry the Godot "
			+ "MIT notice it must; that is a packaging defect, report it and do not ship the "
			+ "build.") % NOTICES
	var handle := FileAccess.open(NOTICES, FileAccess.READ)
	if handle == null:
		return "%s could not be opened (error %d)." % [NOTICES, FileAccess.get_open_error()]
	var text := handle.get_as_text()
	handle.close()
	if text.strip_edges() == "":
		return "%s is in the build but empty." % NOTICES
	return text


func _to_menu() -> void:
	get_tree().change_scene_to_file("res://scenes/main_menu.tscn")


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
		_to_menu()
