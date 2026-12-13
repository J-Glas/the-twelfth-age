extends RefCounted
class_name UITheme

const Pixel := preload("res://scripts/pixel_chrome.gd")

## The interface's one visual language (REQ-L05).
##
## The prototype's HUD and menu were built from Godot's default controls, which is why they
## looked like a debug panel: grey boxes, system blue buttons, no hierarchy. This file is the
## fix, kept in one place so the menu, the bar, the pause sheet and the end panel cannot drift
## apart. It builds a `Theme` in code and it borrows its colours from the palette the
## battlefield already uses.
##
## The plates themselves are pixel-art 9-slices from `PixelChrome` (BETA_DECISIONS, "Pixel HUD &
## Cards"): a blocked stone wall for the mythic dawn, an iron frame with a gold hairline for the
## arcane empire, a slate panel cut by a cyan spine for the orbital age. Nothing in a battle
## interface is drawn as a flat rounded box any more - a smooth rectangle in a pixel-art game is
## the defect this replaced - and this file owns no plate colour of its own, because a colour
## copied here beside the picture would be a second source of truth for the same plate.
##
## Rules it follows:
##  * one drawn frame per plate, the same chunky outline the sprites wear;
##  * the accent colours are the team colours, so a blue button means the player and an orange
##    one means the enemy everywhere in the interface;
##  * every interactive element also states its action in words, so colour is never the cue.

const INK := Color(0.93, 0.94, 0.97)
const DIM := Color(0.66, 0.69, 0.77)
const BLUE := Color(0.42, 0.64, 1.0)
const ORANGE := Color(1.0, 0.66, 0.32)
## Kept for the guide's own cards and fields, which are not era plates: the guide is read
## between matches, in the delivered neutral chrome.
const PANEL_BG := Color(0.075, 0.082, 0.11, 0.96)
const PANEL_BORDER := Color(0.24, 0.26, 0.34)
const WELL_BG := Color(0.055, 0.06, 0.085, 0.98)
const HOVER_BG := Color(0.13, 0.145, 0.19)

## The three era themes (REQ-L05, M4c). The interface is re-dressed when the player's era
## changes, and the three are deliberately different kinds of plate rather than three tints of
## one; the plate shape lives in the drawn chrome, and what stays here is only what no picture
## carries - the ink a label is written in and the accent that marks a side.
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
		"accent": Color(0.77, 0.55, 0.29),
		"accent_dim": Color(0.44, 0.31, 0.17),
	},
	"arcane_empire": {
		"name": "Arcane Empire",
		"ink": Color(0.93, 0.90, 0.98),
		"dim": Color(0.62, 0.60, 0.72),
		"accent": Color(0.87, 0.72, 0.31),
		"accent_dim": Color(0.50, 0.41, 0.17),
	},
	"orbital": {
		"name": "Orbital Sci-Fi",
		"ink": Color(0.87, 0.95, 0.98),
		"dim": Color(0.56, 0.65, 0.70),
		"accent": Color(0.28, 0.85, 0.92),
		"accent_dim": Color(0.12, 0.38, 0.41),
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
	## The ink and the accent of one era. A caller that draws without going through `build()`
	## - a HUD accent bar, an era cue - reads them from here, so nothing recolours the
	## interface from a second table.
	return PALETTES.get(era, PALETTES[ERA_ORDER[0]])


static func ink_box(fill: Color, border: Color, border_width: int = 2,
		radius: int = 3) -> StyleBoxFlat:
	## A flat ink box, kept for the guide's own cards, fields and sliders. It is deliberately
	## not used by the battle interface: `PixelChrome` draws every plate there, because a
	## smooth rounded rectangle beside hand-drawn pixel art reads as a debug overlay.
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


static func build(era: String = "") -> Theme:
	## The interface's theme. With an era it is that era's plate; without one it is the
	## delivered neutral chrome, which is what the menu and the credits wear between matches.
	## The battle HUD always passes an era, so what a player sees around the lane changes when
	## the era does (REQ-L05).
	var theme := Theme.new()
	var p: Dictionary = palette(era) if era != "" else {}

	var plate := Pixel.panel(era)
	if plate != null:
		theme.set_stylebox("panel", "PanelContainer", plate)
		theme.set_stylebox("panel", "Panel", plate)

	var ink: Color = Color(p["ink"]) if era != "" else INK
	var accent: Color = Color(p["accent"]) if era != "" else BLUE

	for state in ["normal", "hover", "pressed", "disabled"]:
		var box := Pixel.button(era, state)
		if box != null:
			theme.set_stylebox(state, "Button", box)
	var ring := Pixel.focus_ring(accent)
	if ring != null:
		theme.set_stylebox("focus", "Button", ring)

	theme.set_color("font_color", "Button", ink)
	theme.set_color("font_hover_color", "Button", Color.WHITE)
	theme.set_color("font_pressed_color", "Button", accent.lightened(0.35))
	theme.set_color("font_disabled_color", "Button", Color(0.45, 0.47, 0.53))
	theme.set_font_size("font_size", "Button", 15)

	theme.set_color("font_color", "Label", ink)
	theme.set_font_size("font_size", "Label", 15)

	# The recruitment bar no longer scrolls, but the sheet's settings grids and any future
	# list still do, and a scrollbar nobody can see leaves a clipped row as the only hint.
	var track := Pixel.well(era)
	var grabber := Pixel.bar_fill(accent.darkened(0.15))
	if track != null:
		theme.set_stylebox("scroll", "HScrollBar", track)
		theme.set_stylebox("grabber", "HScrollBar", grabber)
		var lit := Pixel.bar_fill(accent.lightened(0.25))
		theme.set_stylebox("grabber_highlight", "HScrollBar", lit)
		theme.set_stylebox("slider", "HSlider", track)
		theme.set_stylebox("grabber_area", "HSlider", grabber)
		theme.set_stylebox("grabber_area_highlight", "HSlider", lit)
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
	## The one action a screen is for, still drawn as a pixel plate: the neutral chrome's
	## normal plate tinted to the action's colour, with the accent plate on hover.
	var pad := Vector4(16, 8, 16, 8)
	var normal := Pixel.slice("btn_normal_9slice", "btn_neutral", pad, colour.darkened(0.25))
	var hover := Pixel.slice("btn_hover_9slice", "btn_neutral", pad, colour.lightened(0.15))
	var pressed := Pixel.slice("btn_pressed_9slice", "btn_neutral", pad, colour.darkened(0.45))
	if normal != null:
		button.add_theme_stylebox_override("normal", normal)
		button.add_theme_stylebox_override("hover", hover)
		button.add_theme_stylebox_override("pressed", pressed)
	button.add_theme_color_override("font_color", Color(1, 1, 1))
	button.add_theme_font_size_override("font_size", 20)
	return button
