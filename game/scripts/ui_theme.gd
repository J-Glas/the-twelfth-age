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

## The three era themes (REQ-L05, M4c). The interface is re-dressed when the player's era
## changes, and the three are deliberately different kinds of plate rather than three tints of
## one: a chiselled stone slab for the mythic dawn, a thin iron frame with a gold hairline for
## the arcane empire, a flat slate panel cut by a cyan spine for the orbital age.
##
## The order is the order of `game/data/ages.json`, so an era index is a key. Only chrome is
## themed: the team colours (blue is you, orange is the enemy) stay fixed, because they are a
## rule the player learns once and must not have to relearn in era three.
const ERA_ORDER := ["mythic_dawn", "arcane_empire", "orbital"]

const PALETTES := {
	"mythic_dawn": {
		"name": "Mythic Dawn",
		"ink": Color(0.94, 0.90, 0.82),
		"dim": Color(0.71, 0.66, 0.56),
		"panel_bg": Color(0.113, 0.098, 0.078, 0.96),
		"panel_border": Color(0.55, 0.41, 0.25),
		"well_bg": Color(0.086, 0.074, 0.058, 0.98),
		"hover_bg": Color(0.19, 0.165, 0.13),
		"accent": Color(0.75, 0.54, 0.29),
		"accent_dim": Color(0.44, 0.33, 0.19),
		"border_width": 3,
		"corner": 0,
		"spine": 0,
	},
	"arcane_empire": {
		"name": "Arcane Empire",
		"ink": Color(0.93, 0.90, 0.98),
		"dim": Color(0.62, 0.60, 0.72),
		"panel_bg": Color(0.078, 0.082, 0.110, 0.96),
		"panel_border": Color(0.28, 0.32, 0.42),
		"well_bg": Color(0.055, 0.058, 0.082, 0.98),
		"hover_bg": Color(0.13, 0.14, 0.19),
		"accent": Color(0.85, 0.70, 0.29),
		"accent_dim": Color(0.47, 0.39, 0.16),
		"border_width": 2,
		"corner": 2,
		"spine": 0,
	},
	"orbital": {
		"name": "Orbital Sci-Fi",
		"ink": Color(0.87, 0.95, 0.98),
		"dim": Color(0.56, 0.65, 0.70),
		"panel_bg": Color(0.055, 0.078, 0.098, 0.96),
		"panel_border": Color(0.18, 0.26, 0.31),
		"well_bg": Color(0.035, 0.055, 0.070, 0.98),
		"hover_bg": Color(0.09, 0.14, 0.17),
		"accent": Color(0.28, 0.85, 0.91),
		"accent_dim": Color(0.14, 0.42, 0.46),
		"border_width": 1,
		"corner": 0,
		"spine": 4,
	},
}


static func era_keys() -> Array:
	## The eras this theme knows, in the order the eras are climbed.
	return ERA_ORDER


static func era_key(index: int) -> String:
	## The era theme an era index wears. Out-of-range falls to the first, so a HUD built
	## before the data loads is still dressed.
	if index < 0 or index >= ERA_ORDER.size():
		return String(ERA_ORDER[0])
	return String(ERA_ORDER[index])


static func palette(era: String) -> Dictionary:
	## The colours and the plate shape of one era. A caller that draws without going through
	## `build()` - a HUD accent bar, an era cue - reads them from here, so nothing recolours
	## the interface from a second table.
	return PALETTES.get(era, PALETTES[ERA_ORDER[0]])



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


## The plate one era's interface is built from. `spine` is a thicker leading border, which is
## what makes the orbital age read as a slate panel with a cyan edge rather than as a third
## grey box: the shape changes with the era, not only the hue.
static func era_panel_box(p: Dictionary) -> StyleBoxFlat:
	var box := ink_box(Color(p["panel_bg"]), Color(p["panel_border"]),
		int(p["border_width"]), int(p["corner"]))
	if int(p.get("spine", 0)) > 0:
		box.border_width_left = int(p["spine"])
		box.border_color = Color(p["panel_border"])
	return box


static func build(era: String = "") -> Theme:
	## The interface's theme. With an era it is that era's plate; without one it is the
	## delivered chrome, which is what the menu and the credits wear between matches. The
	## battle HUD always passes an era, so what a player sees around the lane changes when the
	## era does (REQ-L05).
	var theme := Theme.new()
	var p: Dictionary = palette(era) if era != "" else {}
	var panel_box: StyleBox = _chrome_slice("panel_hud_9slice", 16) if era == "" else null
	if panel_box == null:
		panel_box = era_panel_box(p) if era != "" else ink_box(PANEL_BG, PANEL_BORDER)
	theme.set_stylebox("panel", "PanelContainer", panel_box)
	theme.set_stylebox("panel", "Panel", panel_box)

	var ink: Color = Color(p["ink"]) if era != "" else INK
	var border: Color = Color(p["panel_border"]) if era != "" else PANEL_BORDER
	var well: Color = Color(p["well_bg"]) if era != "" else Color(0.11, 0.12, 0.16)
	var hover: Color = Color(p["hover_bg"]) if era != "" else HOVER_BG
	var accent: Color = Color(p["accent"]) if era != "" else BLUE
	var radius: int = int(p.get("corner", 3)) if era != "" else 3
	var width: int = int(p.get("border_width", 2)) if era != "" else 2

	var normal_box: StyleBox
	var hover_box: StyleBox
	var pressed_box: StyleBox
	var disabled_box: StyleBox
	if era == "":
		normal_box = _button_box("btn_normal_9slice", well, border)
		hover_box = _button_box("btn_hover_9slice", hover, accent.darkened(0.25))
		pressed_box = _button_box("btn_pressed_9slice", Color(0.055, 0.06, 0.085), accent)
		disabled_box = _button_box("btn_disabled_9slice", Color(0.085, 0.09, 0.115),
			Color(0.19, 0.2, 0.25))
	else:
		normal_box = ink_box(well, border, width, radius)
		hover_box = ink_box(hover, accent.darkened(0.2), width, radius)
		pressed_box = ink_box(well.darkened(0.35), accent, width, radius)
		disabled_box = ink_box(well.darkened(0.2), Color(0.16, 0.18, 0.21), width, radius)
	theme.set_stylebox("normal", "Button", normal_box)
	theme.set_stylebox("hover", "Button", hover_box)
	theme.set_stylebox("pressed", "Button", pressed_box)
	theme.set_stylebox("focus", "Button",
		ink_box(Color(0, 0, 0, 0), accent.lightened(0.15), 2, radius))
	theme.set_stylebox("disabled", "Button", disabled_box)

	theme.set_color("font_color", "Button", ink)
	theme.set_color("font_hover_color", "Button", Color.WHITE)
	theme.set_color("font_pressed_color", "Button", accent.lightened(0.35))
	theme.set_color("font_disabled_color", "Button", Color(0.45, 0.47, 0.53))
	theme.set_font_size("font_size", "Button", 15)

	theme.set_color("font_color", "Label", ink)
	theme.set_font_size("font_size", "Label", 15)

	# The recruitment bar no longer scrolls, but the sheet's settings grids and any future
	# list still do, and a scrollbar nobody can see leaves a clipped row as the only hint.
	theme.set_stylebox("scroll", "HScrollBar",
		ink_box(accent.darkened(0.55), Color(0, 0, 0, 0), 0, 3))
	theme.set_stylebox("grabber", "HScrollBar", ink_box(accent, Color(0, 0, 0, 0), 0, 3))
	theme.set_stylebox("grabber_highlight", "HScrollBar",
		ink_box(accent.lightened(0.25), Color(0, 0, 0, 0), 0, 3))
	theme.set_constant("separation", "VBoxContainer", 6)
	theme.set_constant("separation", "HBoxContainer", 8)
	theme.default_font = pixel_font(theme.default_font)
	return theme


static func pixel_font(source: Font) -> Font:
	## Crisp type (REQ-L05). The interface is drawn for a 1280x720 canvas and read at integer
	## scale, so the font must not be resampled smoothly: the project already switches the
	## default font's antialiasing and subpixel positioning off in `project.godot`, and this
	## applies the same to whatever font a Theme is handed, so a later `Theme.default_font`
	## cannot reintroduce the blur the settings removed.
	var font := source
	if font == null:
		return null
	var file := font as FontFile
	if file != null:
		file.antialiasing = TextServer.FONT_ANTIALIASING_NONE
		file.subpixel_positioning = TextServer.SUBPIXEL_POSITIONING_DISABLED
		file.hinting = TextServer.HINTING_NONE
		file.generate_mipmaps = false
	return font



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
