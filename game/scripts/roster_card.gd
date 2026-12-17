extends VBoxContainer
class_name RosterCard

const UI := preload("res://scripts/ui_theme.gd")
const Pixel := preload("res://scripts/pixel_chrome.gd")

## One entry of the recruitment bar, in the Age of War 1 shape (BETA_DECISIONS, "Pixel HUD &
## Cards"): a framed face, shortcut, price and a concise blocker badge. A player reads who they
## can buy, what it costs and why it is unavailable in one glance across the era's cards.
##
## What the card keeps and does not show: the unit's name, its role and the state the battle
## reports are all held here and all kept current, because the tooltip, the bar's status line
## and the accessibility checks read them. They are not printed on the card face.
##
## The card holds no rule of its own: the cost comes from `game/data`, and the reason comes from
## `Battle.can_train()`, which the HUD passes in on every refresh. A card that decided
## affordability for itself would be a second opinion about the rules, which is what D52 exists
## to prevent.

const INFO_FONT_SIZE := 13
const PRICE_FONT_SIZE := 18
## The height one row of cards takes, and the face inside it. The face is 32 px because the
## portraits are drawn at 64 px and read at half - the density the units themselves use - and
## the row is 40 px so the plate around it still shows a frame on every side.
const CARD_HEIGHT := 52.0
const TOUCH_CARD_HEIGHT := 72.0
const SLOT_SIZE := Vector2(44, 44)
const GOLD_ICON_PX := 20

const READY_COLOUR := Color(0.62, 0.65, 0.72)
const BLOCKED_COLOUR := Color(1.0, 0.72, 0.36)
## The price reads as gold in every era: the coin mark beside it is the same picture, and the
## number is the era plate's own ink so it stays legible on all three.
const PRICE_COLOUR := Color(1.0, 0.88, 0.55)
## Gold gets a stronger amber only when it is the blocker. Every other blocker keeps the normal
## price ink and carries a word badge, so colour is never the only signal (issue #232).
const GOLD_BLOCKED_COLOUR := Color(1.0, 0.66, 0.32)
const REASON_COLOUR := Color(1.0, 0.82, 0.45)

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
## The name, the role and the state in words. Held, kept current and deliberately not shown on
## the card face: the tooltip and the bar's status line read it (BETA_DECISIONS).
var info_label: Label
var info_row: HBoxContainer
## The framed face beside the price, and the era whose frame it is wearing.
var _slot: PanelContainer
var _era: String = ""
var _slot_painted: bool = false
var _touch: bool = false
var _shortcut_badge: Label
var _price_badge: Label
var _reason_badge: Label

var _blurb: String = ""
var _name: String = ""
## True while the pointer or the keyboard is asking about this card, so the face carries the
## era accent's focus ring and the status line's description has a visibly marked card.
var _active: bool = false


func setup(row: Dictionary, shortcut_text: String, role_key: String, glyph: String,
		role_name: String = "", touch: bool = false) -> void:
	unit_id = String(row.get("id", ""))
	shortcut = shortcut_text
	cost = int(row.get("cost", 0))
	_touch = touch
	role_id = role_key
	role_label = role_name if role_name != "" else role_key
	role_glyph = glyph
	_name = String(row.get("name", unit_id))
	name = "Card_%s" % unit_id
	_blurb = String(row.get("blurb", ""))
	add_theme_constant_override("separation", 0)

	# A face and a price: who the card buys, and what it costs. The slot is drawn whether or
	# not a portrait exists, so a card is never a bare plate, and the role's own mark stands in
	# the frame until the unit's portrait is staged.
	var line := HBoxContainer.new()
	line.name = "Line"
	line.add_theme_constant_override("separation", 6)
	# Centred, because the bar gives three cards a capped width: a face and a price hugging
	# the left edge of a 400 px plate reads as a broken card.
	line.alignment = BoxContainer.ALIGNMENT_CENTER
	add_child(line)
	_slot = PanelContainer.new()
	_slot.name = "PortraitSlot"
	_slot.custom_minimum_size = Vector2(60, 60) if touch else SLOT_SIZE
	_slot.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var face := _face_texture(unit_id)
	if face != null:
		var picture := TextureRect.new()
		picture.name = "Face"
		picture.texture = face
		picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		picture.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		# Nearest neighbour: the portraits are drawn at 64 px and read at 30, and a smooth
		# resample turns a hand-drawn figure into a smudge (REQ-L05).
		picture.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		picture.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_slot.add_child(picture)
	line.add_child(_slot)

	button = Button.new()
	button.name = "Buy"
	button.custom_minimum_size = Vector2(0, TOUCH_CARD_HEIGHT if touch else CARD_HEIGHT)
	button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	line.add_child(button)
	apply_badges(button, shortcut, cost, touch)
	_shortcut_badge = button.get_node("ShortcutKeycap") as Label
	_price_badge = button.get_node("CostBadge") as Label
	_reason_badge = _badge(button, "ReasonBadge", "", 15 if _touch else 12,
		Vector2(6, 38) if _touch else Vector2(6, 28),
		Vector2(-12, 26) if _touch else Vector2(-12, 20))
	_reason_badge.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_reason_badge.add_theme_color_override("font_color", REASON_COLOUR)
	_reason_badge.add_theme_stylebox_override("normal", Pixel.slice("btn_normal_9slice",
		"btn_neutral", Vector4(5, 1, 5, 1), Color(0.24, 0.19, 0.08)))
	_reason_badge.visible = false
	button.tooltip_text = _tooltip("")

	# The name, the role and the state stay held and stay current, and stay off the card face:
	# the bar's tooltip strip prints them for the card under the pointer or the focus.
	info_row = HBoxContainer.new()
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
	# Icon plus price only (BETA_DECISIONS): the row exists for the checks and the tooltip and
	# is never drawn, in either card shape.
	info_row.visible = false

	# The plate is painted last, when the slot and the button both exist: a card that painted
	# its frame before its own button was built left the button on the theme's padding.
	set_era("")


static func apply_badges(target: Button, shortcut_text: String, price: int,
		touch: bool = false) -> void:
	## Two different objects, not one mixed string: a small square keycap at the upper
	## left and a wide gold cost plate at the lower right. The hidden button text keeps
	## assistive/test reads semantic without drawing a second copy beneath the badges.
	target.text = "[%s]  %d" % [shortcut_text, price]
	var coin := "res://assets/ui/icons/icon_cost.png"
	if ResourceLoader.exists(coin):
		target.icon = load(coin) as Texture2D
		target.expand_icon = true
		target.add_theme_constant_override("icon_max_width", GOLD_ICON_PX)
	for state in ["normal", "hover", "pressed", "disabled"]:
		target.add_theme_color_override("font_%s_color" % state, Color(0, 0, 0, 0))
		target.add_theme_color_override("icon_%s_color" % state, Color(0, 0, 0, 0))
	target.add_theme_stylebox_override("normal",
		Pixel.slice("btn_normal_9slice", "btn_neutral", Vector4.ZERO))
	target.add_theme_stylebox_override("hover",
		Pixel.slice("btn_hover_9slice", "btn_neutral", Vector4.ZERO))
	target.add_theme_stylebox_override("pressed",
		Pixel.slice("btn_pressed_9slice", "btn_neutral", Vector4.ZERO))
	var keycap := Label.new()
	keycap.name = "ShortcutKeycap"
	keycap.text = shortcut_text
	keycap.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	keycap.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	keycap.mouse_filter = Control.MOUSE_FILTER_IGNORE
	keycap.add_theme_font_size_override("font_size", 15 if touch else 12)
	keycap.add_theme_color_override("font_color", UI.BLUE)
	keycap.add_theme_stylebox_override("normal",
		Pixel.slice("bar_fill_9slice", "bar_fill", Vector4.ZERO, Color(0.10, 0.16, 0.25)))
	keycap.position = Vector2(6, 6) if touch else Vector2(6, 4)
	keycap.size = Vector2(30, 24) if touch else Vector2(24, 18)
	keycap.tooltip_text = "Keyboard shortcut: %s" % shortcut_text
	target.add_child(keycap)
	var badge := Label.new()
	badge.name = "CostBadge"
	badge.text = "%dg" % price
	badge.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	badge.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	badge.mouse_filter = Control.MOUSE_FILTER_IGNORE
	badge.add_theme_font_size_override("font_size", 16 if touch else 13)
	badge.add_theme_color_override("font_color", PRICE_COLOUR)
	badge.add_theme_stylebox_override("normal",
		Pixel.slice("btn_normal_9slice", "btn_neutral", Vector4(5, 1, 5, 1),
			Color(0.24, 0.19, 0.08)))
	badge.position = Vector2(42, 6) if touch else Vector2(42, 4)
	badge.size = Vector2(62, 24) if touch else Vector2(58, 18)
	badge.tooltip_text = "Unit cost: %d gold" % price
	target.add_child(badge)


func _badge(parent: Control, node_name: String, text: String, font_size: int,
		at: Vector2, badge_size: Vector2) -> Label:
	var label := Label.new()
	label.name = node_name
	label.text = text
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	label.clip_text = true
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_color", PRICE_COLOUR)
	label.add_theme_stylebox_override("normal", Pixel.slice("btn_normal_9slice",
		"btn_neutral", Vector4(5, 1, 5, 1), Color(0.10, 0.16, 0.25)))
	if badge_size.x < 0.0:
		label.anchor_right = 1.0
		label.offset_left = at.x
		label.offset_right = badge_size.x
		label.offset_top = at.y
		label.offset_bottom = at.y + badge_size.y
	else:
		label.position = at
		label.size = badge_size
	parent.add_child(label)
	return label


func set_reason(reason_text: String, ready_text: String, available_gold := -1.0,
		population := -1, population_cap := -1) -> void:
	## The state the battle reports. Called on every refresh, so it only touches the label and
	## the tooltip when the wording actually changed. The badge formats the battle's reason; it
	## never decides whether the purchase is legal.
	reason = reason_text
	var state := reason_text if reason_text != "" else ready_text
	var text := "%s  ·  %s" % [role_label, state]
	if info_label.text != text:
		info_label.text = text
		info_label.add_theme_color_override("font_color",
			BLOCKED_COLOUR if reason_text != "" else READY_COLOUR)
	button.disabled = reason_text != ""
	button.tooltip_text = _tooltip(reason_text)
	var face_reason := ""
	match reason_text:
		"not enough supplies":
			var missing := maxi(1, ceili(cost - maxf(available_gold, 0.0)))
			face_reason = "-%dg" % missing
		"queue full":
			face_reason = "QUEUE FULL"
		"population full":
			face_reason = "POP %d/%d" % [population, population_cap]
		"era locked":
			face_reason = "ERA LOCKED"
		"paused":
			face_reason = "PAUSED"
		"match over":
			face_reason = "MATCH OVER"
		_:
			face_reason = reason_text.to_upper()
	_reason_badge.text = face_reason
	_reason_badge.visible = reason_text != ""
	_price_badge.add_theme_color_override("font_color",
		GOLD_BLOCKED_COLOUR if reason_text == "not enough supplies" else PRICE_COLOUR)


func _tooltip(reason_text: String) -> String:
	## Everything the card face no longer prints. The price and the name in words, the role,
	## and - when the purchase is refused - the battle's own reason, with the plain words for
	## what the reason means and what to do about it (issue #17).
	var text := "%s  —  %s gold  ·  %s" % [_name, cost, role_label]
	if _blurb != "":
		text += "\n" + _blurb
	if reason_text != "":
		text += "\nUnavailable: %s — %s" % [reason_text, explain_reason(reason_text)]
	return text


static func explain_reason(reason: String) -> String:
	## The battle's refusal reasons are rule keys ("population full"); a first-time player
	## needs the sentence. The key stays in the message beside the explanation, so the
	## battle's own wording is never contradicted, only unpacked (issue #17).
	match reason:
		"not enough supplies":
			return "wait for income or a kill bounty, or buy something cheaper"
		"queue full":
			return "the five training slots are full - click a queue slot to cancel and refund"
		"population full":
			return "your army is at the population cap - wait for a slot or spend on a turret or reinforce"
		"era locked":
			return "this unit unlocks in a later era - advance with R once your experience is enough"
		"not enough experience":
			return "deal damage in a fight to earn experience, then press R"
		"final era":
			return "there is no further era to advance to"
		"recharging":
			return "the special is still cooling down"
		"no special in this era":
			return "this era has no era special"
		"match over":
			return "the match has ended - restart or return to the menu"
		"paused":
			return "resume with Esc before spending"
		_:
			return "not available right now"


func is_available() -> bool:
	return reason == ""


func set_active(active: bool) -> void:
	## The card the player is asking about - under the pointer or holding keyboard focus -
	## gets the era accent's focus ring on its face, so the status line's description points at
	## a visibly marked card instead of at a row of identical prices (issue #17). The ring
	## is hollow, so the portrait stays visible under it.
	if _active == active:
		return
	_active = active
	_paint_slot()


func _paint_slot() -> void:
	## The face's frame: the era's slot plate normally, the accent focus ring while the card
	## is the one being asked about. One painter, so an era change repainting the frame cannot
	## silently drop the highlight.
	if _slot == null:
		return
	var accent: Color = UI.palette(_era).get("accent", Color.WHITE)
	var box := Pixel.focus_ring(accent) if _active else Pixel.slot(_era)
	if box != null:
		_slot.add_theme_stylebox_override("panel", box)


func set_era(era: String) -> void:
	## The frames are the era's plate (REQ-L05): a blocked stone frame in the mythic dawn, an
	## iron one with a gold rim in the arcane empire, a slate one with a cyan edge in the orbital
	## age. A card keeps its own rules and changes only the plate it is drawn on.
	if era == _era and _slot_painted:
		return
	_era = era
	_slot_painted = true
	if _slot == null:
		return
	_paint_slot()
	_paint_button()


func _paint_button() -> void:
	## The card is one row tall, so its button carries the era's own 9-slice with 3 px of
	## vertical padding instead of the theme's 5: a card that grew past its row would push the
	## bar's status line off the bottom of the panel.
	if button == null:
		return
	for state in ["normal", "hover", "pressed", "disabled"]:
		var box := Pixel.button(_era, state, true)
		if box != null:
			button.add_theme_stylebox_override(state, box)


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
	## when that generation of the glyph set is not staged.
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
