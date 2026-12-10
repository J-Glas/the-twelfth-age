extends RefCounted
class_name UITheme

## The interface's one visual language (REQ-L05).
##
## The prototype's HUD and menu were built from Godot's default controls, which is why they
## looked like a debug panel: grey boxes, system blue buttons, no hierarchy. This file is the
## fix, kept in one place so the menu, the bar, the pause sheet and the end panel cannot drift
## apart. It builds a `Theme` in code — no image is needed and nothing here depends on a
## downloaded font — and it borrows its colours from the palette the battlefield already uses.
##
## Rules it follows:
##  * one ink outline per panel, the same 2 px the sprites wear;
##  * flat fills, no gradients and no glossy highlight, matching the art direction;
##  * the accent colours are the team colours, so a blue button means the player and an orange
##    one means the enemy everywhere in the interface;
##  * every interactive element also states its action in words, so colour is never the cue.

const INK := Color(0.93, 0.94, 0.97)
const DIM := Color(0.66, 0.69, 0.77)
const BLUE := Color(0.42, 0.64, 1.0)
const ORANGE := Color(1.0, 0.66, 0.32)
const PANEL_BG := Color(0.075, 0.082, 0.11, 0.96)
const PANEL_BORDER := Color(0.24, 0.26, 0.34)
const WELL_BG := Color(0.055, 0.06, 0.085, 0.98)
const HOVER_BG := Color(0.13, 0.145, 0.19)


static func ink_box(fill: Color, border: Color, border_width: int = 2,
		radius: int = 3) -> StyleBoxFlat:
	var box := StyleBoxFlat.new()
	box.bg_color = fill
	box.border_color = border
	box.set_border_width_all(border_width)
	box.set_corner_radius_all(radius)
	box.content_margin_left = 12.0
	box.content_margin_right = 12.0
	box.content_margin_top = 8.0
	box.content_margin_bottom = 8.0
	return box


## The delivered chrome (batch06c) when it is staged, and the code-drawn box when it is not.
## A missing 9-slice must never leave a control unstyled, so every caller gets a StyleBox.
static func _chrome_slice(name: String, margin: int) -> StyleBoxTexture:
	var path := "res://assets/ui/chrome/%s.png" % name
	if not ResourceLoader.exists(path):
		return null
	var texture := load(path) as Texture2D
	if texture == null:
		return null
	var box := StyleBoxTexture.new()
	box.texture = texture
	box.texture_margin_left = margin
	box.texture_margin_right = margin
	box.texture_margin_top = margin
	box.texture_margin_bottom = margin
	box.content_margin_left = 14.0
	box.content_margin_right = 14.0
	box.content_margin_top = 7.0
	box.content_margin_bottom = 7.0
	return box


static func _button_box(slice_name: String, fill: Color, border: Color,
		radius: int = 3) -> StyleBox:
	var slice := _chrome_slice(slice_name, 12)
	if slice != null:
		return slice
	var flat := ink_box(fill, border, 2, radius)
	flat.content_margin_left = 14.0
	flat.content_margin_right = 14.0
	flat.content_margin_top = 7.0
	flat.content_margin_bottom = 7.0
	return flat


static func build() -> Theme:
	var theme := Theme.new()
	var panel_box: StyleBox = _chrome_slice("panel_hud_9slice", 16)
	if panel_box == null:
		panel_box = ink_box(PANEL_BG, PANEL_BORDER)
	theme.set_stylebox("panel", "PanelContainer", panel_box)
	theme.set_stylebox("panel", "Panel", panel_box)

	theme.set_stylebox("normal", "Button",
		_button_box("btn_normal_9slice", Color(0.11, 0.12, 0.16), PANEL_BORDER))
	theme.set_stylebox("hover", "Button",
		_button_box("btn_hover_9slice", HOVER_BG, BLUE.darkened(0.25)))
	theme.set_stylebox("pressed", "Button",
		_button_box("btn_pressed_9slice", Color(0.055, 0.06, 0.085), BLUE))
	theme.set_stylebox("focus", "Button", ink_box(Color(0, 0, 0, 0), BLUE.lightened(0.15), 2, 3))
	theme.set_stylebox("disabled", "Button",
		_button_box("btn_disabled_9slice", Color(0.085, 0.09, 0.115), Color(0.19, 0.2, 0.25)))

	theme.set_color("font_color", "Button", INK)
	theme.set_color("font_hover_color", "Button", Color.WHITE)
	theme.set_color("font_pressed_color", "Button", BLUE.lightened(0.35))
	theme.set_color("font_disabled_color", "Button", Color(0.45, 0.47, 0.53))
	theme.set_font_size("font_size", "Button", 15)

	theme.set_color("font_color", "Label", INK)
	theme.set_font_size("font_size", "Label", 15)

	# The recruitment row scrolls once the final era unlocks, and a scrollbar nobody can see
	# leaves a clipped card as the only hint that the bar continues. The track and the grabber
	# are therefore drawn a little thicker and lighter than the panel they sit on.
	theme.set_stylebox("scroll", "HScrollBar", ink_box(Color(0.16, 0.18, 0.24), Color(0, 0, 0, 0), 0, 3))
	theme.set_stylebox("grabber", "HScrollBar", ink_box(BLUE.lightened(0.15), Color(0, 0, 0, 0), 0, 3))
	theme.set_stylebox("grabber_highlight", "HScrollBar",
		ink_box(BLUE.lightened(0.4), Color(0, 0, 0, 0), 0, 3))
	theme.set_constant("separation", "VBoxContainer", 6)
	theme.set_constant("separation", "HBoxContainer", 8)
	return theme


static func outline(label: Label, size: int, colour: Color = INK, outline: int = 6) -> Label:
	## The display face: the default font at display size with a heavy ink outline, which is
	## what a title reads as here without shipping a font we do not have the rights to.
	label.add_theme_font_size_override("font_size", size)
	label.add_theme_color_override("font_color", colour)
	label.add_theme_constant_override("outline_size", outline)
	label.add_theme_color_override("font_outline_color", Color(0.02, 0.022, 0.03, 0.92))
	label.add_theme_color_override("font_shadow_color", Color(0.02, 0.022, 0.03, 0.55))
	label.add_theme_constant_override("shadow_offset_x", 2)
	label.add_theme_constant_override("shadow_offset_y", 3)
	return label


static func accent_button(button: Button, colour: Color) -> Button:
	## The one action a screen is for: a filled plate in the team colour, still with its own
	## ink border so it sits in the same drawing as everything else.
	var normal := ink_box(colour.darkened(0.55), colour.darkened(0.2), 2, 3)
	var hover := ink_box(colour.darkened(0.45), colour, 2, 3)
	button.add_theme_stylebox_override("normal", normal)
	button.add_theme_stylebox_override("hover", hover)
	button.add_theme_stylebox_override("pressed", ink_box(colour.darkened(0.65), colour.lightened(0.2), 2, 3))
	button.add_theme_color_override("font_color", Color(1, 1, 1))
	button.add_theme_font_size_override("font_size", 20)
	return button
