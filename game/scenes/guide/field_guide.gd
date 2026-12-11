extends Control

## The Field Guide (player-experience lane): unit encyclopedia, era guide, strategy lessons
## and glossary in one screen, in English or German.
##
## Standalone and read-only. It opens as its own scene, reads the game data through
## `GuideCatalog`, and changes nothing outside itself; leaving it returns to `return_scene`
## (the main menu by default) or, when it was added as a child overlay with `embedded = true`,
## emits `closed` and frees itself. Wiring it into the main menu is a separate, documented
## patch (docs/player_experience/integration/), not something this scene does.
##
## Keyboard: Page Up / Page Down (or Ctrl+Tab) switch tabs, Tab and the arrow keys move
## between controls, Enter or Space activates, Escape goes back.

signal closed

const GuideCatalog := preload("res://scripts/guide/guide_catalog.gd")
const GuideText := preload("res://scripts/guide/guide_text.gd")
const GuideUI := preload("res://scripts/guide/guide_ui.gd")
const ART := preload("res://scripts/art_library.gd")
const PAGES := {
	"units": preload("res://scenes/guide/page_units.gd"),
	"eras": preload("res://scenes/guide/page_eras.gd"),
	"strategy": preload("res://scenes/guide/page_strategy.gd"),
	"mastery": preload("res://scenes/guide/page_mastery.gd"),
	"glossary": preload("res://scenes/guide/page_glossary.gd"),
}
const TABS := ["units", "eras", "strategy", "mastery", "glossary"]
const MENU_SCENE := "res://scenes/main_menu.tscn"
const ONBOARDING_SCENE := "res://scenes/guide/onboarding.tscn"

## Where Back leads when the guide is its own scene.
static var return_scene: String = MENU_SCENE
## A request to open on a given tab or unit, set by a scene that links into the guide
## (the onboarding's "Open the field guide"). Consumed on open.
static var pending: Dictionary = {}

## True when the guide was added as an overlay instead of replacing the current scene.
var embedded: bool = false
var catalog: RefCounted
var facts: Dictionary = {}
var state: Dictionary = {}

var _page: Control = null
var _page_host: Control = null
var _tab_buttons: Dictionary = {}
var _frame: Control = null


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	theme = GuideUI.theme()
	GuideText.ensure_loaded()
	catalog = GuideCatalog.create()
	facts = catalog.facts() if catalog.ok() else {}
	_default_state()
	for key in pending.keys():
		state[key] = pending[key]
	pending = {}
	_build()


func _default_state() -> void:
	var ids: Array = catalog.unit_ids()
	state = {
		"tab": "units",
		"unit": String(ids[0]) if not ids.is_empty() else "",
		"compare": "",
		"era_filter": -1,
		"role_filter": "",
		"search": "",
		"sort": "",
		"desc": false,
		"era": 0,
		"lesson": "economy",
		"calc_era": 0,
		"calc_supplies": -1.0,
		"glossary": "",
	}


func _build() -> void:
	var background := ColorRect.new()
	background.name = "Background"
	background.color = Color(0.05, 0.055, 0.075)
	background.set_anchors_preset(Control.PRESET_FULL_RECT)
	background.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(background)
	var keyart := ART.menu_keyart()
	if keyart != null:
		var plate := TextureRect.new()
		plate.name = "KeyArt"
		plate.texture = keyart
		plate.set_anchors_preset(Control.PRESET_FULL_RECT)
		plate.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		plate.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		plate.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		plate.modulate = Color(0.22, 0.23, 0.29, 1.0)
		plate.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(plate)
	_build_frame()


func _build_frame() -> void:
	if _frame != null:
		remove_child(_frame)
		_frame.queue_free()
		_page = null
	_tab_buttons.clear()
	var margin := MarginContainer.new()
	margin.name = "Frame"
	margin.set_anchors_preset(Control.PRESET_FULL_RECT)
	for side in ["left", "right"]:
		margin.add_theme_constant_override("margin_" + side, 36)
	margin.add_theme_constant_override("margin_top", 18)
	margin.add_theme_constant_override("margin_bottom", 12)
	add_child(margin)
	_frame = margin
	var root := GuideUI.column(10)
	margin.add_child(root)

	var header := GuideUI.row(12)
	root.add_child(header)
	var titles := VBoxContainer.new()
	titles.add_theme_constant_override("separation", 0)
	titles.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	header.add_child(titles)
	titles.add_child(GuideUI.kicker(GuideText.t("app.kicker")))
	var title := GuideUI.heading(GuideText.t("app.title"), 34)
	title.name = "Title"
	titles.add_child(title)

	if not catalog.ok():
		header.add_child(_back_button())
		var card := GuideUI.card(root, "", GuideUI.CARD_BG, GuideUI.WARN)
		card.add_child(GuideUI.body(GuideText.t("data.error"), 16, GuideUI.WARN))
		for line in catalog.errors():
			card.add_child(GuideUI.body("• " + String(line), 13, GuideUI.DIM))
		_back_button_focus()
		return

	var tutorial := GuideUI.button(GuideText.t("nav.tutorial"), _open_onboarding, Vector2(0, 38))
	tutorial.name = "Tutorial"
	header.add_child(tutorial)
	var language := GuideUI.button("%s: %s" % [GuideText.t("lang.label"),
		GuideText.t("lang.name." + GuideText.language)], _toggle_language, Vector2(0, 38))
	language.name = "Language"
	language.tooltip_text = GuideText.t("lang.name." + GuideText.next_language())
	header.add_child(language)
	header.add_child(_back_button())

	var tabs := GuideUI.row(6)
	tabs.name = "Tabs"
	root.add_child(tabs)
	var group := ButtonGroup.new()
	for i in range(TABS.size()):
		var key: String = TABS[i]
		var b := Button.new()
		b.name = "Tab_" + key
		b.text = "%d  %s" % [i + 1, GuideText.t("tab." + key)]
		b.toggle_mode = true
		b.button_group = group
		b.custom_minimum_size = Vector2(170, 40)
		b.focus_mode = Control.FOCUS_ALL
		b.add_theme_font_size_override("font_size", 17)
		b.pressed.connect(func() -> void: show_tab(key))
		tabs.add_child(b)
		_tab_buttons[key] = b

	_page_host = MarginContainer.new()
	_page_host.name = "PageHost"
	_page_host.size_flags_vertical = Control.SIZE_EXPAND_FILL
	root.add_child(_page_host)

	var hint := GuideUI.label(GuideText.t("nav.hint"), 12, GuideUI.DIM)
	hint.name = "Hint"
	root.add_child(hint)
	var tab := String(state.get("tab", "units"))
	if not PAGES.has(tab):
		tab = "units"
	show_tab(tab, false)


func _back_button() -> Button:
	var back := GuideUI.button(GuideText.t("nav.back"), close, Vector2(0, 38))
	back.name = "Back"
	return back


func _back_button_focus() -> void:
	var back := _frame.find_child("Back", true, false) as Button
	if back != null and is_inside_tree():
		GuideUI.focus_later(back)


func show_tab(key: String, focus_page: bool = true) -> void:
	if not PAGES.has(key) or _page_host == null:
		return
	state["tab"] = key
	for k in _tab_buttons.keys():
		(_tab_buttons[k] as Button).set_pressed_no_signal(k == key)
	if _page != null:
		_page_host.remove_child(_page)
		_page.queue_free()
	_page = PAGES[key].new()
	_page.name = "Page_" + key
	_page_host.add_child(_page)
	_page.build(self)
	if focus_page and is_inside_tree():
		var target: Control = _page.initial_focus()
		if target != null:
			GuideUI.focus_later(target)
	elif is_inside_tree():
		GuideUI.focus_later((_tab_buttons[key] as Button))


func current_page() -> Control:
	return _page


func open_unit(id: String) -> void:
	## A link from elsewhere in the guide to one unit's entry. The filters are cleared so the
	## unit is guaranteed to be in the list it is selected from.
	state["unit"] = id
	state["era_filter"] = -1
	state["role_filter"] = ""
	state["search"] = ""
	show_tab("units")


func open_lesson(id: String) -> void:
	## A link from Mastery or Post-Battle Analysis directly to a strategy lesson.
	state["lesson"] = id
	show_tab("strategy")


func cycle_tab(step: int) -> void:
	var at := TABS.find(String(state.get("tab", "units")))
	show_tab(String(TABS[(at + step + TABS.size()) % TABS.size()]))


func _toggle_language() -> void:
	GuideText.set_language(GuideText.next_language())
	_build_frame()
	var language := _frame.find_child("Language", true, false) as Button
	if language != null and is_inside_tree():
		GuideUI.focus_later(language)


func _open_onboarding() -> void:
	if embedded:
		return
	get_tree().change_scene_to_file(ONBOARDING_SCENE)


func close() -> void:
	if embedded:
		closed.emit()
		queue_free()
		return
	var target := return_scene
	return_scene = MENU_SCENE
	get_tree().change_scene_to_file(target)


func _input(event: InputEvent) -> void:
	if not (event is InputEventKey) or not event.pressed or event.echo:
		return
	var key := event as InputEventKey
	if key.keycode == KEY_PAGEDOWN or (key.keycode == KEY_TAB and key.ctrl_pressed and not key.shift_pressed):
		cycle_tab(1)
		get_viewport().set_input_as_handled()
	elif key.keycode == KEY_PAGEUP or (key.keycode == KEY_TAB and key.ctrl_pressed and key.shift_pressed):
		cycle_tab(-1)
		get_viewport().set_input_as_handled()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo \
			and (event as InputEventKey).keycode == KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		close()
