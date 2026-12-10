extends VBoxContainer
class_name RosterCard

## One entry of the recruitment bar (REQ-I03). The card states what the unit costs, what it
## is for and which key trains it before the player spends anything, and when the purchase is
## not legal it says why instead of only greying out.
##
## The card holds no rule of its own: the cost, the role and the shortcut come from
## `game/data`, and the reason comes from `Battle.can_train()`, which the HUD passes in on
## every refresh. A card that decided affordability for itself would be a second opinion
## about the rules, which is what D52 exists to prevent.

const INFO_FONT_SIZE := 11
const COMPACT_FONT_SIZE := 12
## One row of compact cards, and the height a full card and a compact one each take. A compact
## card is the bar's answer to nine units in a panel that may not grow: it keeps the shortcut,
## the name and the price on one line, and leaves the role and the state to the bar's tooltip
## strip, which already prints both for the card under the pointer or the focus.
const COMPACT_HEIGHT := 24.0
const FULL_HEIGHT := 52.0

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
## The role as characters, so it reads without an image and without colour.
var role_glyph: String = ""
## Empty while the purchase is legal; the battle's own reason while it is not.
var reason: String = ""

var button: Button
var info_label: Label

var _blurb: String = ""


func setup(row: Dictionary, shortcut_text: String, role_: String, glyph: String,
		provisional: bool, compact: bool = false) -> void:
	unit_id = String(row.get("id", ""))
	shortcut = shortcut_text
	cost = int(row.get("cost", 0))
	role_id = role_
	role_glyph = glyph
	name = "Card_%s" % unit_id
	# The provisional-art marker and its tooltip sentence are gone from gameplay: the disclosure
	# that a cycle is still PROVISIONAL belongs on the pause sheet with the other statements
	# about what this build is, not stamped onto every free card's tooltip.
	var marker := ""
	_blurb = String(row.get("blurb", ""))

	# A face beside the price: a player learns the roster by sight as well as by name. The
	# portrait is optional by construction - without one the card is exactly what it was.
	var line := HBoxContainer.new()
	line.name = "Line"
	line.add_theme_constant_override("separation", 6)
	add_child(line)
	button = Button.new()
	button.name = "Buy"
	button.text = "%s  %s  %d%s" % [shortcut, String(row.get("name", unit_id)), cost, marker]
	button.tooltip_text = _blurb
	# The portrait rides as the button's own icon, not as a separate image node: the card's role
	# must stay readable from its characters alone (REQ-I03), and a decorative frame beside the
	# text would be a second thing a player has to decode.
	var portrait := _portrait(unit_id)
	if portrait != null:
		button.icon = portrait
		button.expand_icon = true
		button.add_theme_constant_override("icon_max_width", 30)
		button.alignment = HORIZONTAL_ALIGNMENT_LEFT
	if compact:
		# One line, smaller type, smaller face: the row has to hold five of these inside the
		# width a single full card used to take across six.
		button.add_theme_font_size_override("font_size", COMPACT_FONT_SIZE)
		button.add_theme_constant_override("icon_max_width", 16)
		button.custom_minimum_size = Vector2(0, COMPACT_HEIGHT)
		custom_minimum_size = Vector2(custom_minimum_size.x, COMPACT_HEIGHT)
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
	info_label.text = role_id
	info_row.add_child(info_label)
	if compact:
		# The role and the state are still held and still kept current - the strip and the
		# tooltip read them - but a two-line card does not fit in a bar that has to show nine
		# units without covering the ground line.
		info_row.visible = false


func set_reason(reason_text: String, ready_text: String) -> void:
	## The state the battle reports, in words. Called on every refresh, so it only touches the
	## label when the wording actually changed.
	reason = reason_text
	var state := reason_text if reason_text != "" else ready_text
	var text := "%s  ·  %s" % [role_id, state]
	if info_label.text != text:
		info_label.text = text
		info_label.add_theme_color_override("font_color",
			BLOCKED_COLOUR if reason_text != "" else READY_COLOUR)
	button.disabled = reason_text != ""
	button.tooltip_text = _blurb if reason_text == "" else \
		"%s\nUnavailable: %s" % [_blurb, reason_text]


func is_available() -> bool:
	return reason == ""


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


func _portrait(unit_id_: String) -> Texture2D:
	## The generated portrait for this unit, or nothing. Loaded through the resource system so
	## a pack without the file still builds a card.
	var path := "res://assets/ui/portraits/%s.png" % unit_id_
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
