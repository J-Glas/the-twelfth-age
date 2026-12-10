extends VBoxContainer
class_name RosterCard

const UI := preload("res://scripts/ui_theme.gd")

## One entry of the recruitment bar (REQ-I03). The card states what the unit costs, what it
## is for and which key trains it before the player spends anything, and when the purchase is
## not legal it says why instead of only greying out.
##
## The card holds no rule of its own: the cost, the role and the shortcut come from
## `game/data`, and the reason comes from `Battle.can_train()`, which the HUD passes in on
## every refresh. A card that decided affordability for itself would be a second opinion
## about the rules, which is what D52 exists to prevent.
##
## What it holds instead of a rule is a face: a framed slot with the unit's portrait in it, or
## the role's own delivered mark when the portrait is not staged yet, drawn with the era's
## border around it. A bar of nine grey text buttons is a menu; a bar of framed portraits is a
## roster.

const INFO_FONT_SIZE := 11
const COMPACT_FONT_SIZE := 12
## One row of compact cards, and the height a full card and a compact one each take. A compact
## card is the bar's answer to nine units in a panel that may not grow: it keeps the shortcut,
## the name and the price on one line, and leaves the role and the state to the bar's tooltip
## strip, which already prints both for the card under the pointer or the focus.
const COMPACT_HEIGHT := 24.0
const FULL_HEIGHT := 52.0
## The face plate. A full card has room for a portrait at a size a player can recognise; a
## compact card has room for the mark alone.
const SLOT_SIZE := Vector2(28, 28)
const SLOT_SIZE_COMPACT := Vector2(20, 20)

const READY_COLOUR := Color(0.62, 0.65, 0.72)
const BLOCKED_COLOUR := Color(1.0, 0.72, 0.36)

## The digits and letters a shortcut may be made of, in the order the keyboard lays them
## out: KEY_0..KEY_9 and KEY_A..KEY_Z are consecutive, so an index is a key code.
const DIGITS := "0123456789"
const LETTERS := "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

var unit_id: String = ""
## The key this card answers to, as declared in balance.json.
var shortcut: String = ""
## The price in supplies, straight from the unit row.
var cost: int = 0
## melee, ranged or siege, as the data defines it.
var role_id: String = ""
## What the card prints for the role. The id is a data key (`siege`); the label is the word a
## player reads, which the spec calls Heavy (docs/GAME_DESIGN_SPEC.md §2, REQ-I03).
var role_label: String = ""
## The role as characters, so it reads without an image and without colour.
var role_glyph: String = ""
## Empty while the purchase is legal; the battle's own reason while it is not.
var reason: String = ""

var button: Button
var info_label: Label
## The framed face beside the name, and the era whose border the frame is wearing.
var _slot: PanelContainer
var _era: String = ""
var _slot_painted: bool = false
## True for the two-row bar's cards, which carry their own tighter plate (see set_era).
var _compact: bool = false

var _blurb: String = ""


func setup(row: Dictionary, shortcut_text: String, role_key: String, glyph: String,
		compact: bool = false, role_name: String = "") -> void:
	unit_id = String(row.get("id", ""))
	shortcut = shortcut_text
	cost = int(row.get("cost", 0))
	role_id = role_key
	role_label = role_name if role_name != "" else role_key
	role_glyph = glyph
	name = "Card_%s" % unit_id
	# The provisional-art marker and its tooltip sentence are gone from gameplay: the disclosure
	# that a cycle is still PROVISIONAL belongs on the pause sheet with the other statements
	# about what this build is, not stamped onto every free card's tooltip.
	var marker := ""
	_blurb = String(row.get("blurb", ""))

	# A face beside the price: a player learns the roster by sight as well as by name. The slot
	# is drawn whether or not a portrait exists, so a card is never a bare text button, and the
	# role's own mark stands in the frame until the unit's portrait is staged.
	var line := HBoxContainer.new()
	line.name = "Line"
	line.add_theme_constant_override("separation", 6)
	add_child(line)
	_slot = PanelContainer.new()
	_slot.name = "PortraitSlot"
	_slot.custom_minimum_size = SLOT_SIZE_COMPACT if compact else SLOT_SIZE
	_slot.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var face := _face_texture(unit_id)
	if face != null:
		var picture := TextureRect.new()
		picture.name = "Face"
		picture.texture = face
		picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		picture.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		# Nearest neighbour: the portraits are drawn at 64 px and read at 28, and a smooth
		# resample turns a hand-drawn figure into a smudge (REQ-L05).
		picture.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		picture.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_slot.add_child(picture)
	line.add_child(_slot)
	button = Button.new()
	button.name = "Buy"
	button.text = "%s  %s  %d%s" % [shortcut, String(row.get("name", unit_id)), cost, marker]
	# The card's role must stay readable from its characters alone (REQ-I03), so the face is a
	# plate beside the words and never the thing the words are attached to.
	button.tooltip_text = _blurb
	if compact:
		_compact = true
		# One line, smaller type, smaller face: the row has to hold five of these inside the
		# width a single full card used to take across six.
		button.add_theme_font_size_override("font_size", COMPACT_FONT_SIZE)
		button.custom_minimum_size = Vector2(0, COMPACT_HEIGHT)
		custom_minimum_size = Vector2(custom_minimum_size.x, COMPACT_HEIGHT)
	# The button fills the card, so the shortcut, the name and the price sit inside the plate
	# the player clicks instead of hugging its left edge with the rest of the card dead space.
	button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	line.add_child(button)

	# The role as a delivered mark beside its word, never a raw ASCII arrow ("->", "><") typed
	# into a label. The word stays, so the card still reads with no image and no colour.
	var info_row := HBoxContainer.new()
	info_row.name = "InfoRow"
	info_row.add_theme_constant_override("separation", 4)
	add_child(info_row)
	var role_icon := _role_icon()
	if role_icon != null:
		info_row.add_child(role_icon)
	info_label = Label.new()
	info_label.name = "Info"
	info_label.add_theme_font_size_override("font_size", INFO_FONT_SIZE)
	info_label.add_theme_color_override("font_color", READY_COLOUR)
	info_label.text = role_label
	info_row.add_child(info_label)
	if compact:
		# The role and the state are still held and still kept current - the strip and the
		# tooltip read them - but a two-line card does not fit in a bar that has to show nine
		# units without covering the ground line.
		info_row.visible = false
	# The plate is painted last, when the slot, the button and the compact shape all exist: a
	# card that painted its frame before its own button was built left the button on the
	# theme's 8 px padding, which is what grew a 24 px row to 31 px.
	set_era("")


func set_reason(reason_text: String, ready_text: String) -> void:
	## The state the battle reports, in words. Called on every refresh, so it only touches the
	## label when the wording actually changed.
	reason = reason_text
	var state := reason_text if reason_text != "" else ready_text
	var text := "%s  ·  %s" % [role_label, state]
	if info_label.text != text:
		info_label.text = text
		info_label.add_theme_color_override("font_color",
			BLOCKED_COLOUR if reason_text != "" else READY_COLOUR)
	button.disabled = reason_text != ""
	button.tooltip_text = _blurb if reason_text == "" else \
		"%s\nUnavailable: %s" % [_blurb, reason_text]


func is_available() -> bool:
	return reason == ""


func set_era(era: String) -> void:
	## The frame around the face is the era's plate (REQ-L05): a stone border in the mythic
	## dawn, an iron one with a gold inner edge in the arcane empire, a slate one in the orbital
	## age. A card keeps its own rules and changes only the plate it is drawn on.
	if era == _era and _slot_painted:
		return
	_era = era
	_slot_painted = true
	if _slot == null:
		return
	var p := UI.palette(era)
	var box := StyleBoxFlat.new()
	box.bg_color = Color(p["well_bg"])
	box.border_color = Color(p["accent_dim"])
	box.set_border_width_all(maxi(1, int(p.get("border_width", 2)) - 1))
	box.set_corner_radius_all(int(p.get("corner", 0)))
	box.content_margin_left = 1.0
	box.content_margin_right = 1.0
	box.content_margin_top = 1.0
	box.content_margin_bottom = 1.0
	_slot.add_theme_stylebox_override("panel", box)
	if _compact:
		_paint_compact_button(p)


func _paint_compact_button(p: Dictionary) -> void:
	## A compact card is 24 px tall, and the theme's own button padding (8 px above and below
	## the label) is taller than that on its own: the card grew to 31 px, two rows of them
	## pushed the bar's tooltip strip off the bottom of the screen, and the panel clipped the
	## last row. So the compact button carries its own plate - the era's colours, the era's
	## border, 3 px of padding instead of 8 - which is 21 px of content in a 24 px row.
	if button == null:
		return
	var accent := Color(p["accent"])
	var border := Color(p["panel_border"])
	var well := Color(p["well_bg"])
	var width: int = maxi(1, int(p.get("border_width", 2)) - 1)
	var radius := int(p.get("corner", 0))
	var normal := UI.ink_box(well, border, width, radius)
	normal.content_margin_top = 3.0
	normal.content_margin_bottom = 3.0
	var hover := UI.ink_box(Color(p["hover_bg"]), accent.darkened(0.2), width, radius)
	hover.content_margin_top = 3.0
	hover.content_margin_bottom = 3.0
	var pressed := UI.ink_box(well.darkened(0.35), accent, width, radius)
	pressed.content_margin_top = 3.0
	pressed.content_margin_bottom = 3.0
	button.add_theme_stylebox_override("normal", normal)
	button.add_theme_stylebox_override("hover", hover)
	button.add_theme_stylebox_override("pressed", pressed)


func _face_texture(unit_key: String) -> Texture2D:
	## The unit's portrait, or the role's delivered mark standing in for it, or nothing. Both
	## are looked up through the resource system, so a pack missing either still builds a card
	## with an empty plate rather than failing.
	var portrait := _portrait(unit_key)
	if portrait != null:
		return portrait
	var path := "res://assets/ui/icons/icon_%s.png" % role_id
	if ResourceLoader.exists(path):
		return load(path) as Texture2D
	return null


func _role_icon() -> TextureRect:
	## The role's delivered mark (batch06's icon_melee / icon_ranged / icon_siege), or nothing
	## when that generation of the glyph set is not staged. A missing mark falls back to the
	## word alone, which is already on the card.
	var path := "res://assets/ui/icons/icon_%s.png" % role_id
	if not ResourceLoader.exists(path):
		return null
	var rect := TextureRect.new()
	rect.name = "RoleIcon"
	rect.texture = load(path) as Texture2D
	rect.custom_minimum_size = Vector2(14, 14)
	rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return rect


func _portrait(unit_key: String) -> Texture2D:
	## The generated portrait for this unit, or nothing. Loaded through the resource system so
	## a pack without the file still builds a card.
	var path := "res://assets/ui/portraits/%s.png" % unit_key
	if not ResourceLoader.exists(path):
		return null
	return load(path) as Texture2D


static func keycode_for(shortcut_text: String) -> int:
	## The key a card answers to, from the declaration in the data. -1 for anything that is
	## not a single key, so a typo costs one shortcut instead of binding something else.
	var text := shortcut_text.to_upper()
	if text.length() != 1:
		return -1
	if DIGITS.contains(text):
		return KEY_0 + DIGITS.find(text)
	if LETTERS.contains(text):
		return KEY_A + LETTERS.find(text)
	return -1
