extends RefCounted

## Building blocks for the player guide's screens (player-experience lane).
##
## The guide is drawn in the game's own visual language: it starts from `UITheme.build()` -
## the same ink-outlined flat panels, the same team accents - and only adds the controls the
## battle HUD never needed (text fields, drop-downs, sliders, scroll bars) plus a visible
## focus ring on every one of them, because the guide is meant to be usable from the keyboard.
##
## Colour is never the only cue here either: side A of a comparison is blue *and* marked ■,
## side B is orange *and* marked ▲, a role is written as its glyph and its name, and a bar
## always carries its number.

const UI := preload("res://scripts/ui_theme.gd")
const GuideText := preload("res://scripts/guide/guide_text.gd")

const INK := UI.INK
const DIM := UI.DIM
const BLUE := UI.BLUE
const ORANGE := UI.ORANGE
const GOOD := Color(0.55, 0.85, 0.6)
const WARN := Color(1.0, 0.72, 0.36)
const CARD_BG := Color(0.095, 0.104, 0.138, 0.97)
const BAR_BG := Color(0.16, 0.175, 0.23)

const MARK_A := "■"
const MARK_B := "▲"


static func theme() -> Theme:
	var t: Theme = UI.build()
	var focus := UI.ink_box(Color(0, 0, 0, 0), BLUE.lightened(0.25), 2, 3)
	for kind in ["Button", "OptionButton", "LineEdit", "HSlider", "CheckBox", "ItemList"]:
		t.set_stylebox("focus", kind, focus)
	var field := UI.ink_box(UI.WELL_BG, UI.PANEL_BORDER, 2, 3)
	field.content_margin_top = 6.0
	field.content_margin_bottom = 6.0
	t.set_stylebox("normal", "LineEdit", field)
	t.set_color("font_color", "LineEdit", INK)
	t.set_color("font_placeholder_color", "LineEdit", Color(0.5, 0.53, 0.6))
	t.set_font_size("font_size", "LineEdit", 15)
	for state in ["normal", "hover", "pressed", "disabled"]:
		# The base theme draws buttons as pixel 9-slices, so the copy is a `StyleBox` and not a
		# flat one: the guide's drop-downs must wear the same plate as every other button.
		var source := t.get_stylebox(state, "Button") as StyleBox
		if source == null:
			continue
		var box: StyleBox = source.duplicate()
		box.content_margin_top = 5.0
		box.content_margin_bottom = 5.0
		t.set_stylebox(state, "OptionButton", box)
	t.set_color("font_color", "OptionButton", INK)
	t.set_font_size("font_size", "OptionButton", 14)
	t.set_stylebox("panel", "PopupMenu", UI.ink_box(UI.PANEL_BG, UI.PANEL_BORDER))
	t.set_stylebox("hover", "PopupMenu", UI.ink_box(UI.HOVER_BG, BLUE.darkened(0.25), 1, 2))
	t.set_color("font_color", "PopupMenu", INK)
	t.set_font_size("font_size", "PopupMenu", 14)
	t.set_stylebox("scroll", "VScrollBar", UI.ink_box(Color(0.14, 0.15, 0.2), Color(0, 0, 0, 0), 0, 2))
	t.set_stylebox("grabber", "VScrollBar", UI.ink_box(Color(0.32, 0.35, 0.44), Color(0, 0, 0, 0), 0, 2))
	t.set_stylebox("grabber_highlight", "VScrollBar",
		UI.ink_box(Color(0.42, 0.46, 0.57), Color(0, 0, 0, 0), 0, 2))
	t.set_stylebox("grabber_pressed", "VScrollBar", UI.ink_box(BLUE.darkened(0.2), Color(0, 0, 0, 0), 0, 2))
	t.set_stylebox("slider", "HSlider", UI.ink_box(BAR_BG, Color(0, 0, 0, 0), 0, 2))
	t.set_stylebox("grabber_area", "HSlider", UI.ink_box(BLUE.darkened(0.3), Color(0, 0, 0, 0), 0, 2))
	t.set_stylebox("grabber_area_highlight", "HSlider", UI.ink_box(BLUE, Color(0, 0, 0, 0), 0, 2))
	return t


static func label(text: String, size: int = 15, colour: Color = INK) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", colour)
	return l


static func body(text: String, size: int = 15, colour: Color = INK) -> Label:
	## Wrapping text that takes the width it is given. The minimum width is kept small on
	## purpose: a long sentence must wrap, never push its panel off the screen.
	var l := label(text, size, colour)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	l.custom_minimum_size = Vector2(80, 0)
	return l


static func heading(text: String, size: int = 24, colour: Color = INK) -> Label:
	var l: Label = UI.outline(Label.new(), size, colour, 5)
	l.text = text
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	l.custom_minimum_size = Vector2(80, 0)
	return l


static func kicker(text: String) -> Label:
	return label(text.to_upper(), 12, ORANGE)


static func card(parent: Node, title: String = "", fill: Color = CARD_BG,
		border: Color = UI.PANEL_BORDER) -> VBoxContainer:
	## An ink-outlined panel added to `parent`; returns the column to fill.
	var panel := PanelContainer.new()
	panel.add_theme_stylebox_override("panel", UI.ink_box(fill, border, 2, 4))
	panel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	parent.add_child(panel)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 6)
	panel.add_child(box)
	if title != "":
		box.add_child(label(title.to_upper(), 12, ORANGE))
	return box


static func chip(text: String, colour: Color = DIM) -> PanelContainer:
	var panel := PanelContainer.new()
	var box := UI.ink_box(Color(0.06, 0.065, 0.09), colour.darkened(0.2), 1, 8)
	box.content_margin_left = 8.0
	box.content_margin_right = 8.0
	box.content_margin_top = 2.0
	box.content_margin_bottom = 2.0
	panel.add_theme_stylebox_override("panel", box)
	panel.add_child(label(text, 12, colour))
	panel.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	return panel


static func button(text: String, on_press: Callable, min_size: Vector2 = Vector2.ZERO) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = min_size
	b.focus_mode = Control.FOCUS_ALL
	b.pressed.connect(on_press)
	return b


static func scroll() -> ScrollContainer:
	var s := ScrollContainer.new()
	s.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	s.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	s.size_flags_vertical = Control.SIZE_EXPAND_FILL
	s.follow_focus = true
	return s


static func column(separation: int = 10) -> VBoxContainer:
	var box := VBoxContainer.new()
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", separation)
	return box


static func row(separation: int = 8) -> HBoxContainer:
	var box := HBoxContainer.new()
	box.add_theme_constant_override("separation", separation)
	return box


static func portrait(texture: Texture2D, side: float, glyph: String, colour: Color = BLUE) -> Control:
	## A unit's face, or - when the file is missing - its role glyph on an ink plate, so the
	## entry still has a recognisable mark instead of an empty hole.
	var frame := PanelContainer.new()
	var box := UI.ink_box(UI.WELL_BG, colour.darkened(0.25), 2, 4)
	box.set_content_margin_all(2.0)
	frame.add_theme_stylebox_override("panel", box)
	frame.custom_minimum_size = Vector2(side, side)
	frame.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	frame.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	if texture != null:
		var image := TextureRect.new()
		image.name = "Portrait"
		image.texture = texture
		image.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		image.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		frame.add_child(image)
	else:
		var mark := label(glyph, int(side * 0.36), colour)
		mark.name = "Fallback"
		mark.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		mark.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		frame.add_child(mark)
	return frame


static func bar(fraction: float, colour: Color, width: float = 160.0, height: float = 10.0) -> Control:
	## A horizontal measure. Always placed beside the number it draws.
	var back := Panel.new()
	back.add_theme_stylebox_override("panel", UI.ink_box(BAR_BG, Color(0, 0, 0, 0), 0, 2))
	back.custom_minimum_size = Vector2(width, height)
	back.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	var fill := ColorRect.new()
	fill.color = colour
	fill.position = Vector2.ZERO
	fill.size = Vector2(width * clampf(fraction, 0.0, 1.0), height)
	fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	back.add_child(fill)
	return back


static func picture(texture: Texture2D, height: float, fallback: String) -> Control:
	## An illustration that may be missing: the image when it loads, a captioned plate when it
	## does not, at the same size either way so the layout never jumps.
	var holder := PanelContainer.new()
	var box := UI.ink_box(UI.WELL_BG, UI.PANEL_BORDER, 2, 4)
	box.set_content_margin_all(0.0)
	holder.add_theme_stylebox_override("panel", box)
	holder.custom_minimum_size = Vector2(0, height)
	holder.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	holder.clip_contents = true
	if texture != null:
		var image := TextureRect.new()
		image.texture = texture
		image.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		image.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		image.mouse_filter = Control.MOUSE_FILTER_IGNORE
		holder.add_child(image)
	else:
		var note := label(fallback, 13, DIM)
		note.name = "Fallback"
		note.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		note.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		holder.add_child(note)
	return holder


static func option(items: Array, selected: int, on_select: Callable) -> OptionButton:
	## A drop-down of [label, id] pairs.
	var o := OptionButton.new()
	o.focus_mode = Control.FOCUS_ALL
	for i in range(items.size()):
		o.add_item(String(items[i][0]), int(items[i][1]))
	var at := -1
	for i in range(o.item_count):
		if o.get_item_id(i) == selected:
			at = i
	o.select(max(0, at))
	o.item_selected.connect(func(index: int) -> void: on_select.call(o.get_item_id(index)))
	return o


static func metric_text(key: String, value: float) -> String:
	## A unit number as the player reads it: localised digits plus its unit, if it has one.
	var decimals := -1
	if key in ["dps", "health_per_supply", "dps_per_100_supply"]:
		decimals = 1
	elif key == "attack_interval":
		decimals = 2
	var suffix := GuideText.t("suffix." + key) if GuideText.has_key("suffix." + key) else ""
	return GuideText.num(value, decimals) + suffix


static func focus_later(control: Control) -> void:
	## Focus a control once the frame's rebuild is over. Checked again at that moment: a screen
	## that was rebuilt twice in one frame must not focus a control that has already left.
	var target: WeakRef = weakref(control)
	(func() -> void:
		var c := target.get_ref() as Control
		if c != null and c.is_inside_tree() and c.is_visible_in_tree():
			c.grab_focus()).call_deferred()


static func clear(node: Node) -> void:
	for child in node.get_children():
		node.remove_child(child)
		child.queue_free()
