extends RefCounted

## The interface's chrome, as pixel-art 9-slice plates (BETA_DECISIONS, "Pixel HUD & Cards").
##
## A flat filled rectangle with a corner radius - the smooth `StyleBox` the prototype drew around
## every control - is the one thing a pixel-art interface must not be: no matter what colour it
## is given it is a modern box. This file is the replacement. Every plate here is a small PNG drawn pixel by pixel by
## `pipelines/phase10_hud_pixel.py` and stretched as a nine-slice, so a panel is a blocked stone
## wall, an iron frame with a gold hairline, or a slate plate cut by a cyan spine - three shapes
## and not three tints of one box.
##
## Two rules it keeps:
##  * every plate comes through the sanctioned sync (`assets/phase10` -> `game/assets`), so no
##    PNG is ever drawn here or copied by hand;
##  * a plate that is missing leaves the control on the fallback plate below instead of
##    unstyled, and the fallback is itself a 9-slice and never a flat filled box.
##
## Textures are sampled nearest-neighbour because the project's default filter is
## `TEXTURE_FILTER_NEAREST` (asserted by `game/tests/scene_smoke.gd`); a scaled pixel plate read
## through a smooth filter is a smudge of its own frame.

const CHROME := "res://assets/ui/chrome/"

## The 9-slice texture margin of each plate family, in pixels. The same numbers are written in
## `assets/phase10/phase10_manifest.json -> margins`, and a plate whose margin no longer matches
## its drawing stretches its frame into its face.
const MARGIN := {
	"panel": 16,
	"well": 8,
	"slot": 6,
	"band": 6,
	"btn": 8,
	"bar_fill": 4,
	"focus_ring": 6,
}

## The delivered batch06c chrome, used by the menus and the guide and as the fallback when an
## era plate is not staged.
const NEUTRAL_PANEL := "panel_hud_9slice"
const NEUTRAL_MARGIN := 16

## One texture per file, loaded once. A 9-slice asks for the same picture dozens of times per
## frame it is built, and `load()` is not free.
static var _textures: Dictionary = {}


static func texture(file: String) -> Texture2D:
	## The plate picture, or null. Cached, and never a hard failure: a build without the
	## staged chrome still runs.
	if _textures.has(file):
		return _textures[file]
	var path := CHROME + file + ".png"
	var picture: Texture2D = null
	if ResourceLoader.exists(path):
		picture = load(path) as Texture2D
	_textures[file] = picture
	return picture


static func slice(file: String, family: String, content: Vector4,
		modulate: Color = Color.WHITE) -> StyleBoxTexture:
	## One 9-slice of a plate, or null when the picture is not staged. `content` is the
	## control's padding inside the frame, as (left, top, right, bottom).
	var picture := texture(file)
	if picture == null:
		return null
	var box := StyleBoxTexture.new()
	box.texture = picture
	var margin: int = int(MARGIN.get(family, NEUTRAL_MARGIN))
	box.texture_margin_left = float(margin)
	box.texture_margin_right = float(margin)
	box.texture_margin_top = float(margin)
	box.texture_margin_bottom = float(margin)
	box.content_margin_left = content.x
	box.content_margin_top = content.y
	box.content_margin_right = content.z
	box.content_margin_bottom = content.w
	box.modulate_color = modulate
	return box


static func panel(era: String) -> StyleBoxTexture:
	## The plate a HUD panel wears: the era's own, or the delivered neutral plate between
	## matches (the menu, the credits) and for an era whose plate is not staged.
	if era == "":
		return slice(NEUTRAL_PANEL, "panel_neutral", Vector4(16, 9, 16, 9))
	var box := slice("panel_%s_9slice" % era, "panel", Vector4(14, 8, 14, 8))
	return box if box != null else panel("")


static func hud_panel(era: String) -> StyleBoxTexture:
	## The battle chrome uses the delivered pixel plate with a cool slate wash and a
	## tighter content inset. This leaves room for four recruitment cards without
	## letting the bottom bar grow into the battlefield.
	var box := slice(NEUTRAL_PANEL, "panel_neutral", Vector4(10, 5, 10, 5),
		Color(0.58, 0.72, 0.82))
	return box if box != null else panel(era)


static func well(era: String) -> StyleBoxTexture:
	## The inset a bar, a slot or a value sits in: darker than the plate, lit on its bottom
	## edge, so the strip reads as carved into the panel rather than painted on it.
	if era == "":
		return slice("bar_fill_9slice", "bar_fill", Vector4(3, 2, 3, 2),
			Color(0.11, 0.12, 0.16))
	var box := slice("well_%s_9slice" % era, "well", Vector4(4, 3, 4, 3))
	return box if box != null else well("")


static func slot(era: String) -> StyleBoxTexture:
	## The frame around a unit's face on a recruitment card, in the era's accent.
	if era == "":
		return slice("bar_fill_9slice", "bar_fill", Vector4(2, 2, 2, 2),
			Color(0.075, 0.082, 0.11))
	var box := slice("slot_%s_9slice" % era, "slot", Vector4(2, 2, 2, 2))
	return box if box != null else slot("")


static func band(era: String, accent: Color) -> StyleBoxTexture:
	## The one-line era announcement: a wash of the era's accent with its lit bottom edge. The
	## picture is white-ish where the wash is thin, so the colour is the caller's.
	if era == "":
		return slice("bar_fill_9slice", "bar_fill", Vector4(10, 1, 10, 1), accent)
	return slice("band_%s_9slice" % era, "band", Vector4(10, 1, 10, 1))


static func button(era: String, state: String, compact: bool = false) -> StyleBoxTexture:
	## One button state. `compact` trims the vertical padding to what a 24 px card can hold:
	## the theme's own 6 px above and below the label is taller than the row it sits in.
	var content := Vector4(10, 3, 10, 3) if compact else Vector4(11, 5, 11, 5)
	if era == "":
		var neutral := slice("btn_%s_9slice" % state, "btn_neutral", content)
		return neutral if neutral != null else slice("btn_normal_9slice", "btn_neutral", content)
	var box := slice("btn_%s_%s_9slice" % [state, era], "btn", content)
	return box if box != null else button("", state, compact)


static func bar_fill(colour: Color) -> StyleBoxTexture:
	## A bar fill: one white plate tinted to the team's colour, so blue-for-you and
	## orange-for-the-enemy stays a rule and not a second set of textures.
	return slice("bar_fill_9slice", "bar_fill", Vector4(0, 0, 0, 0), colour)


static func focus_ring(accent: Color) -> StyleBoxTexture:
	## Keyboard focus as an outline with a hollow centre: a focused control is framed, not
	## re-filled, so the label under it stays legible in its own colour.
	return slice("focus_ring_9slice", "focus_ring", Vector4(2, 2, 2, 2), accent)
