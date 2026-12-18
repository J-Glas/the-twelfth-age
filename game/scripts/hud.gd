extends CanvasLayer
class_name BattleHud

const UI := preload("res://scripts/ui_theme.gd")
const Pixel := preload("res://scripts/pixel_chrome.gd")
const PREFS := preload("res://scripts/presentation_settings.gd")
const EraSym := preload("res://scripts/era_symbols.gd")
const GuideText := preload("res://scripts/guide/guide_text.gd")
const Shortcuts := preload("res://scripts/keyboard_shortcuts.gd")
const HudText := preload("res://scripts/hud_text.gd")

## The heads-up display. It reads the battle, never writes to it except through the
## battle's own public API, so the HUD cannot invent a rule the simulation does not have.
##
## Every status carries a text label as well as a colour (REQ-C04, REQ-D03): each status row
## names its side in words ("YOU", "ENEMY") beside the shape that stands for it, and a refused
## purchase prints its reason instead of only flashing red. There is no legend sentence under
## the strip: the words are on the rows they describe, where they are read.
##
## The recruitment bar is built from cards and not from bare buttons (REQ-I03): each card
## states the unit's name, its cost, its role as characters and the key that trains it, and
## an unavailable card carries the reason the battle's own can_train() gave.
##
## The two moments a match has are presented rather than reported (REQ-I04): an era advance is
## announced by a one-line band across the top edge that takes itself away, with a sound cue and
## a line in the event log beside it, and the end of a match is a panel that states the outcome,
## the era reached, the units trained and the match time next to both ways out. Neither covers
## the field while the match runs.
##
## The plate around all of it is the era's (REQ-L05): three themes - stone and bronze, iron and
## arcane gold, slate and cyan - swapped the moment the player's era changes, so the interface
## ages with the army instead of staying a grey panel from the first minute to the last.

const BLUE := Color(0.42, 0.64, 1.0)
const ORANGE := Color(1.0, 0.66, 0.32)
const INK := Color(0.92, 0.93, 0.96)
const DIM := Color(0.62, 0.65, 0.72)

## The width the bar has inside the panel, the gap between two cards, and the widest a card may
## grow. The numbers are geometry, not rules - a card that clips at the panel edge is the defect
## this exists to remove. Crunch 2026-12-16 fits an era's four icon-and-price cards on one row;
## the cap stops the cards from stretching into banners.
const ROSTER_WIDTH := 1256.0
const ROSTER_GAP := 6
const ROSTER_MAX_COLUMNS := 4
const ROSTER_CARD_WIDTH_MAX := 260.0

## The era cue: one line across the very top edge, 20 px tall, shown for the seconds the data
## declares. The 68 px box it replaces stood in the upper lane and carried the era's blurb; a
## match read under a text box is not a match (spec §4, REQ-I04). The top row of the interface
## starts below it so the cue can never overlap the strip that carries the numbers.
const REPEAT_GUARD_MS := 400
const ERA_CUE_HEIGHT := 20.0
const TOP_EDGE_Y := 26.0

## The first-run hint (issue #17): one short line on the era cue that names the goal and the
## controls a new player needs first. It is shown once on a fresh profile and then remembered,
## so it reuses the existing one-line band instead of adding a screen or a box over the lane.
const FIRST_RUN_HINT_SECONDS := 12.0
const FIRST_RUN_HINT := ("GOAL: destroy the enemy base  ·  1-4 train  ·  Q/W/T turret  ·  "
	+ "E sell  ·  Space pause  ·  Enter era  ·  +/- speed  ·  A/D pan")
const HINT_SEEN_KEY := "battle_hint_seen"

## English fallbacks stay beside the calls so a missing localization still reads as a
## sentence rather than a key. The JSON table supplies the same copy in German.
const SELL_TURRET_TOOLTIP := ("Choose a mounted turret to sell for a 50% gold refund. "
	+ "Key E.")
const SELL_NO_TURRET := "No turret is mounted right now."

## Where the lane overview strip starts, and how much room the corner row may take before it
## shortens the strip. Both are geometry: the strip reports the camera, so it must neither run
## under the match controls nor disappear when an ability is named at length.
const OVERVIEW_LEFT := 600.0

## Touch/Android HUD variant (owner feedback 2026-12-15): no keyboard hotkey labels,
## bigger cards and targets, compact status strip. Desktop keeps hotkeys. The
## --touch-hud user arg lets the capture harness render this variant on desktop.
static func touch_ui() -> bool:
	return OS.has_feature("android") or OS.has_feature("ios") \
		or "--touch-hud" in OS.get_cmdline_user_args()

var battle: Battle = null

var _root: Control
var _player_info: Label
var _enemy_info: Label
var _timer: Label
var _difficulty_badge: Label
## The top-right row of match controls, kept so it can be re-aligned once its contents have
## measured themselves (a button's width is not known until its text is set).
var _corner: HBoxContainer
## The top-left status strip, kept so the overview strip can start after its measured width
## instead of a fixed left edge that era progress can grow past (issue #17).
var _status_strip: PanelContainer
var _notice: Label
var _focused_card: RosterCard
## The card under the pointer, so a mouse read explains a unit the way keyboard focus does.
var _hovered_card: RosterCard
var _roster_scroll: ScrollContainer
var _roster_row: GridContainer
## The current era's three turret choices (issue #170), rebuilt with the roster on every
## era change and refreshed every frame like the unit cards. Each button buys its own
## turret variant directly, the way a unit card trains its unit.
var _turret_row: HBoxContainer
var _turret_buttons: Array = []
## The recruitment cards of the era on show, in roster order. The bar is rebuilt when the era
## changes and the cards are re-asked every frame, so a card never states a price the player
## has already been charged or a reason that has stopped being true (REQ-I03).
var _cards: Array = []
var _roster_era: int = -1
var _end_panel: Control
var _end_label: Label
## What the match came to, under the verdict: a player who has just won or lost reads the era
## reached, the units trained and the match time in the same place as the outcome (REQ-I04).
var _end_summary: Label
## The era announcement (REQ-I04): its own timer, so it hides itself without a dismissal and
## without stopping the clock the match runs on.
var _era_cue: Control
var _era_cue_label: Label
var _era_cue_timer: float = 0.0
var _era_cue_warning: bool = false
## True while the cue is showing the first-run hint rather than an era announcement.
var _first_run_hint_active: bool = false
## The era-up celebration (issue #235): the player's big centred banner and the
## smaller enemy warning. Both ignore the mouse, so the match plays on underneath,
## and both take themselves away when their data-declared timer expires.
var _era_banner: PanelContainer
var _era_banner_title: Label
var _era_banner_sub: Label
var _era_banner_icon: TextureRect
var _era_banner_timer: float = 0.0
var _era_banner_elapsed: float = 0.0
var _era_banner_era: int = -1
var _era_warning: PanelContainer
var _era_warning_label: Label
var _era_warning_icon: TextureRect
var _era_warning_timer: float = 0.0
## The persistent era display: symbol + name + x/12 on each status row, prominent
## for the player and smaller (but readable) for the enemy (issue #235).
var _player_era_icon: TextureRect
var _player_era_chip: Label
var _enemy_era_icon: TextureRect
var _enemy_era_chip: Label
var _notice_timer: float = 0.0
## True once the one-shot attrition warning has been shown for this match (issue #17).
var _attrition_warned: bool = false
var _gold_flash_timer: float = 0.0
var _accent_flash_timer: float = 0.0
## The event log (REQ-I04): the last few announcements the match made, one line each,
## newest on top, in the upper HUD margin below the overview and corner controls. Four
## compact lines fit in the 58 px zone from y=52 through the open lane's 110 px clearance
## boundary. Long lines ellipsize inside that zone instead of growing across the screen.
const EVENT_LOG_LINES := 4
const EVENT_LOG_HEIGHT := 58.0
var _event_log: VBoxContainer
var _event_entries: Array = []
## The era plate the interface is currently wearing, as the key `UITheme` knows. Empty until
## the first theme is applied, which is what makes the first application unconditional.
var _theme_era: String = ""
## The pause sheet: the one place a player can slow the presentation down. It is a display
## panel, not a rule, so it offers the visual settings and nothing that changes the match.
var _pause_sheet: Control
var _pause_backdrop: Control
var _pause_buttons: Dictionary = {}
var _master_slider: HSlider
var _volume_sliders: Dictionary = {}
var _volume_labels: Dictionary = {}
## The scroll-speed slider (issue #234), built beside the volume sliders in the pause sheet.
var _scroll_speed_slider: HSlider
var _scroll_speed_label: Label
var _scroll_speed_name: Label
var _bottom_bar_panel: PanelContainer
var _era_button: Button
var _turret_button: Button
var _sell_turret_button: Button
var _base_button: Button
var _sell_mode: Control
var _sell_mode_list: VBoxContainer
var _sell_mode_buttons: Array = []
var _sell_mode_open: bool = false
var _sell_mode_resume_processing: bool = true
var _sell_mode_highlight: Battle.Fighter = null
var _player_accent: ColorRect
var _enemy_accent: ColorRect
## The CVD-safe team cue, inline in each base's health header: a blue square/shield for the
## player and an orange triangle/chevron for the enemy, so the side reads from a shape and not
## from a hue. Built from the delivered chrome when it is staged, drawn otherwise (REQ-I02).
var _player_badge: Control
var _enemy_badge: Control


## A square or a triangle painted in the team colour, used only when the delivered badge art
## is not staged. It is a fallback for the same cue, never a second, competing one.
## The class is named `BadgeWidget`, not `TeamBadge`, because `TeamBadge` is the name of the
## global helper in `team_badge.gd` that owns the team colours. An inner class with that name
## hides the global one and the project fails to parse ("Class "TeamBadge" hides a global
## script class"). The node the widget is added to keeps the name "TeamBadge": the node name
## is read by the geometry suites, and the node name is not the class name.
class BadgeWidget:
	extends Control
	var colour: Color = Color.WHITE
	var shape: String = "square"

	func _ready() -> void:
		custom_minimum_size = Vector2(18, 18)
		size = Vector2(18, 18)
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		queue_redraw()

	func _draw() -> void:
		var ink := Color(0.02, 0.022, 0.03, 0.92)
		var rect := Rect2(Vector2(1, 1), size - Vector2(2, 2))
		if shape == "square":
			draw_rect(rect, colour, true)
			draw_rect(rect, ink, false, 2.0)
		else:
			var tri := PackedVector2Array([Vector2(size.x * 0.5, rect.position.y),
				Vector2(rect.end.x, rect.end.y), Vector2(rect.position.x, rect.end.y)])
			draw_colored_polygon(tri, colour)
			draw_polyline(PackedVector2Array([tri[0], tri[1], tri[2], tri[0]]), ink, 2.0)
var _player_base_bar: ProgressBar
var _enemy_base_bar: ProgressBar
## The experience bar under the player's line: the share of the next era's XP threshold
## already banked, so era progress reads at a glance instead of only as the "XP x/y" text
## (issue #17). It wears the era's accent, the same plate language as the health bars.
var _xp_bar: ProgressBar
var _enemy_xp_bar: ProgressBar
## The match controls in the top-right corner: the speed toggle and the pause button. Both are
## presentation, and neither changes a rule.
var _speed_button: Button
var _speed_down_button: Button
var _speed_up_button: Button
var _pause_button: Button
## The era special, with its charge painted across the button.
var _special_button: Button
## The five queue slots and the caption above them. The slots are rebuilt with the bar; only
## their contents change as orders are placed, built and cancelled.
var _queue_row: HBoxContainer
var _queue_slots: Array = []
var _era_unlock_ms := 0
var _turret_unlock_ms := 0
var _queue_caption: Label
## The lane overview: where the view is in a field wider than the window.
var _overview: Overview


func _ready() -> void:
	_build()
	battle.match_ended.connect(_on_match_ended)
	battle.refused.connect(_on_refused)
	battle.era_advanced.connect(_on_era_advanced)
	battle.base_upgraded.connect(_on_base_upgraded)
	battle.special_telegraphed.connect(_on_special_telegraphed)
	battle.special_fired.connect(_on_special_fired)
	PREFS.apply_fullscreen(battle.fullscreen)


func _build() -> void:
	_root = Control.new()
	_root.name = "Root"
	_root.anchor_right = 1.0
	_root.anchor_bottom = 1.0
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	# Nearest neighbour for everything the overlay draws, stated here as well as in the project
	# settings: the plates are 9-slices of a 20-48 px picture stretched across the screen, and a
	# smooth filter would turn every drawn frame into a blur of itself (T-005).
	_root.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	# One visual language for the whole interface, dressed in the era the match is in: the same
	# ink-outlined plates the menu uses, so the playable screen stops looking like a developer
	# panel, and a different plate in each of the three ages (REQ-L05).
	_root.theme = UI.build(UI.era_key(0))
	add_child(_root)

	# The status strip: one row per side, each with its team's accent bar and a real health
	# bar under the numbers. A base's state is the thing a player checks most often, and two
	# numbers separated by a slash are not a bar.
	# The resource strip (top left): one compact row per side, a team badge, and a base bar.
	# Three numbers and a bar - the Age of War 1 shape - because the metadata about a battle
	# belongs at its edge and never on it.
	var top := PanelContainer.new()
	top.name = "StatusStrip"
	top.position = Vector2(10, 8.0 if touch_ui() else TOP_EDGE_Y)
	top.custom_minimum_size = Vector2(560 if touch_ui() else 660, 0)
	var top_box := VBoxContainer.new()
	top_box.add_theme_constant_override("separation", 2)
	top.add_child(top_box)

	var player_row := HBoxContainer.new()
	player_row.add_theme_constant_override("separation", 6)
	top_box.add_child(player_row)
	_player_badge = _team_badge(player_row, Battle.SIDE_PLAYER, BLUE)
	_player_accent = _accent_bar(player_row, BLUE)
	var player_stack := VBoxContainer.new()
	player_stack.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	player_stack.add_theme_constant_override("separation", 2)
	player_row.add_child(player_stack)
	var player_chip_row := _era_chip_row(player_stack, "PlayerEraChipRow")
	_player_era_icon = _era_chip_icon(player_chip_row, 28.0)
	_player_era_chip = _label(player_chip_row, "", BLUE, 17)
	_player_era_chip.name = "PlayerEraChip"
	_player_era_chip.tooltip_text = ("Your current era: its symbol, its name and how far "
		+ "up the twelve-era ladder you have climbed.")
	_player_era_chip.mouse_filter = Control.MOUSE_FILTER_PASS
	_player_info = _label(player_stack, "", BLUE, 17 if touch_ui() else 15)
	_player_info.tooltip_text = ("Your era (current of total), gold, army size and base "
		+ "health. The thin bar under this line is your experience toward the next era.")
	# Godot 4 Labels default to MOUSE_FILTER_IGNORE and never answer a hover, so a tooltip
	# set on one is invisible until the label is told to pass the pointer through (the guide
	# does the same for its tooltip labels).
	_player_info.mouse_filter = Control.MOUSE_FILTER_PASS
	_player_base_bar = _health_bar(player_stack, BLUE)
	_xp_bar = _xp_progress_bar(player_stack)

	var enemy_row := HBoxContainer.new()
	enemy_row.add_theme_constant_override("separation", 6)
	top_box.add_child(enemy_row)
	_enemy_badge = _team_badge(enemy_row, Battle.SIDE_ENEMY, ORANGE)
	_enemy_accent = _accent_bar(enemy_row, ORANGE)
	var enemy_stack := VBoxContainer.new()
	enemy_stack.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	enemy_stack.add_theme_constant_override("separation", 2)
	enemy_row.add_child(enemy_stack)
	var enemy_chip_row := _era_chip_row(enemy_stack, "EnemyEraChipRow")
	_enemy_era_icon = _era_chip_icon(enemy_chip_row, 22.0)
	_enemy_era_chip = _label(enemy_chip_row, "", ORANGE, 13)
	_enemy_era_chip.name = "EnemyEraChip"
	_enemy_era_chip.tooltip_text = "The enemy's current era, shown smaller than yours but readable at a glance."
	_enemy_era_chip.mouse_filter = Control.MOUSE_FILTER_PASS
	_enemy_info = _label(enemy_stack, "", ORANGE, 17 if touch_ui() else 15)
	_enemy_info.tooltip_text = "The enemy's era, gold, experience, army size and base health. The thin bar under this line is the enemy experience toward their next era."
	_enemy_info.mouse_filter = Control.MOUSE_FILTER_PASS
	_enemy_base_bar = _health_bar(enemy_stack, ORANGE)
	_enemy_xp_bar = _xp_progress_bar(enemy_stack, ORANGE)
	_enemy_xp_bar.name = "EnemyXpBar"
	# The team cue is the words "YOU" and "ENEMY" on the two rows plus the square and the
	# triangle beside them (REQ-I02, REQ-L01). A separate legend sentence under the strip said
	# the same thing a second time and took a line of the field to say it; it is gone, and the
	# words it carried live on the rows they describe.
	# The active difficulty, as a third line of the status strip. It is a fact about the match
	# rather than a status that changes, so it is the dimmest text in the strip and it carries
	# the tier's own name from the data (spec §3, REQ-L05). It lives here because the corner is
	# a measured row of controls and a badge with a variable-width name pushed the Pause button
	# past the right edge of the screen.
	_difficulty_badge = _label(top_box, "", DIM, 13)
	_difficulty_badge.visible = not touch_ui()
	_difficulty_badge.name = "DifficultyBadge"
	_difficulty_badge.tooltip_text = "The difficulty this match runs at."
	_difficulty_badge.mouse_filter = Control.MOUSE_FILTER_PASS
	_root.add_child(top)
	top.add_theme_stylebox_override("panel", Pixel.hud_panel(_theme_era))
	top.reset_size()
	_status_strip = top

	# The clock and the match controls (top right). The clock is a corner readout, not a
	# sentence: the rules it used to describe are on the buttons that act on them.
	var corner := HBoxContainer.new()
	corner.name = "CornerControls"
	corner.add_theme_constant_override("separation", 6)
	corner.alignment = BoxContainer.ALIGNMENT_END
	# Right-aligned against the screen edge, not pinned at a fixed x: five controls plus the
	# difficulty badge are wider than the gap that used to be there, and the Pause button was
	# being drawn past the right edge (REQ-L05). The overview strip ends where this begins.
	# The era special: one button, its cooldown painted as a fill across the button itself, so
	# a player reads "not yet" without a number. It sits in the corner with the other match
	# controls and never over the lane (spec §4).
	_special_button = Button.new()
	_special_button.name = "SpecialButton"
	# A fixed width with clipping text: the button names an ability the data file chose
	# ("Solar Cataclysm" is the longest), and a name that widens the button widens the whole
	# corner row into the Pause button. Clipping keeps the row's width a property of the HUD.
	_special_button.custom_minimum_size = Vector2(260, 44) if touch_ui() else Vector2(184, 26)
	_special_button.clip_text = not touch_ui()
	_special_button.focus_mode = Control.FOCUS_NONE
	_special_button.pressed.connect(func() -> void: _use_special())
	var special_fill := ColorRect.new()
	special_fill.name = "Charge"
	special_fill.color = Color(0.42, 0.64, 1.0, 0.28)
	special_fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	special_fill.position = Vector2(2, 2)
	special_fill.size = Vector2(0, 26)
	_special_button.add_child(special_fill)
	_special_button.set_meta("fill", special_fill)
	# Added in _bottom_bar(): era/special/sell/upgrade group at the bottom right (AoW1).
	_timer = _label(corner, "", INK, 16)
	_timer.tooltip_text = "Match time. Pauses do not run the clock."
	_timer.mouse_filter = Control.MOUSE_FILTER_PASS
	_timer.custom_minimum_size = Vector2(52, 0)
	_timer.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_speed_down_button = _button(corner, "[-]", func() -> void: _adjust_speed(-1))
	_speed_down_button.name = "SpeedDown"
	_speed_down_button.tooltip_text = "Slow down by 0.25x. Minimum 1.00x. Shortcut minus."
	_speed_button = _button(corner, "1.00x", func() -> void: _cycle_speed(),
		"icon_attack_speed")
	_speed_button.name = "SpeedReadout"
	_speed_button.custom_minimum_size = Vector2(58, 0)
	_speed_button.tooltip_text = ("Change playback speed from 1.00x to 4.00x in 0.25 steps. "
		+ "Keys - and +. The simulation rules are the same at every speed.")
	_speed_up_button = _button(corner, "[+]", func() -> void: _adjust_speed(1))
	_speed_up_button.name = "SpeedUp"
	_speed_up_button.tooltip_text = "Speed up by 0.25x. Maximum 4.00x. Shortcut plus."
	_pause_button = _button(corner, "Pause [Space]", func() -> void: battle.toggle_pause())
	_pause_button.tooltip_text = ("Stop the clock. Nothing moves and nothing is decided while "
		+ "the match is paused; the pause sheet opens with the settings. Key Space.")
	_root.add_child(corner)
	corner.reset_size()
	_corner = corner
	_place_corner()

	# The lane overview: a thin strip in the bottom frame showing where the view is in a field
	# twice the window's width, and the two bases as marks on it. Clicking it jumps the view.
	# It lives in the HUD, not over the field, because the field is exactly what it must not
	# cover (spec §4).
	_overview = Overview.new()
	_overview.name = "Overview"
	_overview.position = Vector2(OVERVIEW_LEFT, TOP_EDGE_Y + 4.0)
	_overview.size = Vector2(380, 14)
	_overview.battle = battle
	_overview.mouse_filter = Control.MOUSE_FILTER_STOP
	_overview.tooltip_text = "Where you are looking. Click anywhere on this strip to move the " \
		+ "view there."
	_overview.pressed = func(fraction: float) -> void: goto_overview_fraction(fraction)
	_root.add_child(_overview)

	_bottom_bar()
	_sell_mode = _build_sell_mode()
	# Transient announcements sit below the modal layers, so pause can remove their
	# pixels completely rather than merely covering them with a translucent panel.
	_era_cue = _build_era_cue()
	_era_banner = _build_era_banner()
	_era_warning = _build_era_warning()
	_event_log = _build_event_log()
	_pause_backdrop = _build_pause_backdrop()
	_pause_sheet = _build_pause_sheet()
	_end_panel = _build_end_panel()
	_apply_era_theme()
	_maybe_show_first_run_hint()
	if get_tree() != null and get_tree().root != null:
		get_tree().root.size_changed.connect(_on_viewport_resized)


func _team_badge(parent: Node, side: int, colour: Color) -> Control:
	## The delivered badge (batch06c) when it staged, the drawn shape otherwise; either way the
	## node carries `shape` on its meta so a test can assert the cue without a pixel.
	var shape := "square" if side == Battle.SIDE_PLAYER else "triangle"
	var file := "blue_shield" if side == Battle.SIDE_PLAYER else "orange_chevron"
	var path := "res://assets/ui/chrome/team_badge_%s.png" % file
	var node: Control
	if ResourceLoader.exists(path):
		var tex := TextureRect.new()
		tex.texture = load(path) as Texture2D
		tex.custom_minimum_size = Vector2(18, 18)
		tex.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		tex.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		tex.mouse_filter = Control.MOUSE_FILTER_IGNORE
		node = tex
	else:
		var badge := BadgeWidget.new()
		badge.colour = colour
		badge.shape = shape
		node = badge
	node.name = "TeamBadge"
	node.set_meta("shape", shape)
	parent.add_child(node)
	return node


## The shape each base's header carries, for the geometry suite to read back: "square" for the
## player, "triangle" for the enemy, never a bare colour (REQ-I02).
func team_cue_shape(side: int) -> String:
	var node: Control = _player_badge if side == Battle.SIDE_PLAYER else _enemy_badge
	return String(node.get_meta("shape", "")) if node != null else ""


func _accent_bar(parent: Node, colour: Color) -> ColorRect:
	## A 4 px spine down the side of a status row: the team colour, in a shape as well as a
	## hue, and never the only thing that says which side a row belongs to.
	var bar := ColorRect.new()
	bar.color = colour
	bar.custom_minimum_size = Vector2(4, 0)
	parent.add_child(bar)
	return bar


func _health_bar(parent: Node, colour: Color) -> ProgressBar:
	## A base's health, drawn as a pixel plate: the era's well behind it and a bar fill tinted
	## to the team's colour in front. No flat box anywhere - a smooth rounded sliver beside
	## hand-drawn pixel art is the thing this whole surface was rebuilt to remove (T-005).
	var bar := ProgressBar.new()
	bar.custom_minimum_size = Vector2(420, 6 if touch_ui() else 9)
	bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	bar.show_percentage = false
	bar.max_value = 100.0
	bar.value = 100.0
	var back := Pixel.well(_theme_era)
	if back != null:
		bar.add_theme_stylebox_override("background", back)
	var fill := Pixel.bar_fill(colour.darkened(0.1))
	if fill != null:
		bar.add_theme_stylebox_override("fill", fill)
	parent.add_child(bar)
	return bar


func _xp_progress_bar(parent: Node, colour: Color = Color(0, 0, 0, 0)) -> ProgressBar:
	## The experience-toward-next-era bar: a slimmer sibling of the base health bar, in the
	## era's accent, so the XP threshold of PR #29's XP-only advance reads as a fill and not
	## only as the "XP x/y" text on the info line. It reads the battle's own
	## era_advance_experience() and never re-decides the rule.
	var bar := ProgressBar.new()
	bar.name = "XpBar"
	bar.custom_minimum_size = Vector2(420, 4 if touch_ui() else 6)
	bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	bar.show_percentage = false
	bar.max_value = 100.0
	bar.value = 0.0
	bar.mouse_filter = Control.MOUSE_FILTER_PASS
	var back := Pixel.well(_theme_era)
	if back != null:
		bar.add_theme_stylebox_override("background", back)
	var fill_colour := colour if colour.a > 0.0 else Color(UI.palette(_theme_era)["accent"])
	var fill := Pixel.bar_fill(fill_colour)
	if fill != null:
		bar.add_theme_stylebox_override("fill", fill)
	parent.add_child(bar)
	return bar


func _viewport_size() -> Vector2:
	## Actual canvas size under stretch aspect "expand": wider/taller than 1280x720 in
	## fullscreen, never letterboxed. All chrome placement reads this, not a fixed 1280.
	if is_inside_tree():
		var measured := get_viewport().get_visible_rect().size
		if measured.x > 0.0 and measured.y > 0.0:
			return measured
	return Vector2(1280, 720)


func contains_screen_point(pos: Vector2) -> bool:
	## True when `pos` (viewport coordinates) is over a placed HUD region that owns the
	## pointer (issue #234): the bottom bar, the status strip, the corner controls and the
	## lane overview, plus the pause and end sheets while they are visible. The battle asks
	## this before a click-drag may start, so a press on any of these trains, clicks or
	## slides instead of panning. Panel-level rectangles only: they are placed explicitly
	## by _place_bottom_bar/_place_corner, so they answer even before container layout.
	var rects: Array[Rect2] = []
	if _bottom_bar_panel != null and is_instance_valid(_bottom_bar_panel):
		rects.append(_bottom_bar_panel.get_global_rect())
	if _status_strip != null and is_instance_valid(_status_strip):
		rects.append(_status_strip.get_global_rect())
	if _corner != null and is_instance_valid(_corner):
		rects.append(_corner.get_global_rect())
	if _overview != null and is_instance_valid(_overview):
		rects.append(_overview.get_global_rect())
	if _pause_sheet != null and is_instance_valid(_pause_sheet) and _pause_sheet.visible:
		rects.append(_pause_sheet.get_global_rect())
	if _end_panel != null and is_instance_valid(_end_panel) and _end_panel.visible:
		rects.append(_end_panel.get_global_rect())
	for rect in rects:
		if rect.has_point(pos):
			return true
	return false


func _place_corner() -> void:
	## Right-align the match controls against the actual right edge; the overview strip
	## fills the gap between the status strip and the corner, at any viewport width.
	if _corner == null or not is_instance_valid(_corner):
		return
	_corner.reset_size()
	var view := _viewport_size()
	var overview_left := OVERVIEW_LEFT
	if _status_strip != null and is_instance_valid(_status_strip):
		_status_strip.reset_size()
		overview_left = maxf(OVERVIEW_LEFT,
			_status_strip.position.x + _status_strip.size.x + 12.0)
	var right := view.x - 10.0
	var x := maxf(overview_left + 40.0, right - _corner.size.x)
	_corner.position = Vector2(x, 8.0 if touch_ui() else TOP_EDGE_Y)
	if _overview != null and is_instance_valid(_overview):
		_overview.position = Vector2(overview_left, TOP_EDGE_Y + 4.0)
		_overview.size = Vector2(maxf(0.0, x - 16.0 - overview_left), 14.0)
	if _event_log != null and is_instance_valid(_event_log):
		_event_log.position = Vector2(overview_left, TOP_EDGE_Y + 26.0)
		_event_log.size = Vector2(maxf(0.0, view.x - 12.0 - overview_left),
			EVENT_LOG_HEIGHT)


func _on_viewport_resized() -> void:
	_place_corner()
	_place_bottom_bar()


func _place_bottom_bar() -> void:
	## Pin the bottom bar to the actual viewport bottom, full width, right now.
	## Anchors alone only resolve on the next container/layout pass, so a bar
	## built or resized this frame could still read (and briefly draw) at stale
	## geometry; stating position/size explicitly keeps the status line inside
	## the bar at any fullscreen size.
	if _bottom_bar_panel == null or not is_instance_valid(_bottom_bar_panel):
		return
	var view := _viewport_size()
	var panel_h := -_bottom_bar_panel.offset_top
	if panel_h <= 0.0:
		panel_h = battle.hud_panel_box().y
	_bottom_bar_panel.offset_left = 0.0
	_bottom_bar_panel.offset_right = 0.0
	_bottom_bar_panel.offset_top = -panel_h
	_bottom_bar_panel.offset_bottom = 0.0
	if _bottom_bar_panel.get_child_count() > 0:
		var column := _bottom_bar_panel.get_child(0) as Control
		if column != null:
			column.position = Vector2.ZERO
			column.size = Vector2(view.x, panel_h)
	if _notice != null and is_instance_valid(_notice):
		_notice.position = Vector2(0.0, panel_h - 14.0)
		_notice.size = Vector2(view.x, 14.0)


func _bottom_bar() -> void:
	## Age-of-War-1 bottom bar, edge to edge at any viewport width: queue left, the
	## era/special/sell/upgrade decisions grouped right, unit cards [1][2][3] and turret
	## cards [Q][W][E] filling the whole recruitment row with no empty gaps.
	var panel := PanelContainer.new()
	panel.name = "BottomBar"
	panel.add_theme_stylebox_override("panel", Pixel.hud_panel(_theme_era))
	var panel_box := battle.hud_panel_box()
	var panel_h: float = 104.0 if touch_ui() else panel_box.y
	# Anchored, not fixed 1280x720 geometry: full width, pinned to the bottom edge, so
	# fullscreen expand shows no side gaps and the bar never floats off the bottom.
	panel.anchor_left = 0.0
	panel.anchor_right = 1.0
	panel.anchor_top = 1.0
	panel.anchor_bottom = 1.0
	panel.offset_left = 0.0
	panel.offset_right = 0.0
	panel.offset_top = -panel_h
	panel.offset_bottom = 0.0
	_bottom_bar_panel = panel
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 2)
	panel.add_child(column)

	var actions := HBoxContainer.new()
	actions.name = "Actions"
	actions.add_theme_constant_override("separation", 6)
	column.add_child(actions)
	_queue_caption = _label(actions, "QUEUE", DIM, 12)
	_queue_caption.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_queue_row = HBoxContainer.new()
	_queue_row.name = "QueueRow"
	_queue_row.add_theme_constant_override("separation", 3)
	actions.add_child(_queue_row)
	_queue_slots.clear()
	for slot in range(battle.queue_capacity()):
		_queue_slots.append(_build_queue_slot(slot))
	var effects_button := _button(actions, "Effects" if touch_ui() else "Effects [V]", func() -> void: _toggle_effects())
	effects_button.tooltip_text = ("Turn the smoke, dust, sparks and damage numbers on or off. "
		+ "The fighting itself is unchanged either way. Key V.")
	var menu_button := _button(actions, "Match menu", func() -> void: battle.toggle_pause())
	menu_button.tooltip_text = "Pause to restart or leave this match. Space resumes play."
	var spacer := Control.new()
	spacer.name = "ActionSpacer"
	spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	actions.add_child(spacer)
	# Right group: the AoW1 evolve/special corner.
	_era_button = _button(actions, "Era" if touch_ui() else "Era [Enter]", _advance_era, "icon_era")
	# The era symbol is pinned left so the (long) READY/XP face can never push it
	# off the button; `_refresh_era_button` swaps in the next era's glyph (issue #235).
	_era_button.icon_alignment = HORIZONTAL_ALIGNMENT_LEFT
	_era_button.clip_text = true
	if not touch_ui():
		_era_button.custom_minimum_size = Vector2(204, 26)
	_era_button.tooltip_text = ("Reach the experience threshold to advance to the next era. "
		+ "Experience comes from fighting and trickles in over time, so the bank is not touched. Unlocks that era's "
		+ "units and turrets, clears earlier-era units on the field (both sides) and "
		+ "refunds their queued orders, and raises your base health pool. "
		+ "Built turrets stay standing. Key Enter.")
	if _special_button != null:
		actions.add_child(_special_button)
	_sell_turret_button = _button(actions,
		HudText.t("sell.button_touch" if touch_ui() else "sell.button"), _sell_turret)
	_sell_turret_button.tooltip_text = HudText.t_or("sell.tooltip", SELL_TURRET_TOOLTIP)
	_base_button = _button(actions, "Reinforce", _upgrade_base, "icon_reinforce")
	_base_button.name = "ReinforceButton"
	_base_button.custom_minimum_size = Vector2(210, 38)
	_base_button.add_theme_font_size_override("font_size", 11)
	_base_button.tooltip_text = ("Raise the base health pool and restore some of the base's "
		+ "current health. Each reinforcement costs more than the last. Key B.")

	var section: Dictionary = battle.data.recruitment()
	var card_height: float = maxf(float(section.get("card_min_height", 52)),
		RosterCard.CARD_HEIGHT)
	if touch_ui():
		card_height = RosterCard.TOUCH_CARD_HEIGHT
	_roster_scroll = ScrollContainer.new()
	_roster_scroll.name = "RosterScroll"
	_roster_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_roster_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_roster_scroll.custom_minimum_size = Vector2(0, card_height)
	_roster_scroll.follow_focus = true
	_roster_scroll.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_roster_scroll.size_flags_stretch_ratio = 1.0
	var recruitment_row := HBoxContainer.new()
	recruitment_row.name = "RecruitmentRow"
	recruitment_row.add_theme_constant_override("separation", 10)
	recruitment_row.size_flags_vertical = Control.SIZE_EXPAND_FILL
	column.add_child(recruitment_row)
	recruitment_row.add_child(_roster_scroll)
	_turret_row = HBoxContainer.new()
	_turret_row.name = "TurretRow"
	_turret_row.add_theme_constant_override("separation", 6)
	_turret_row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_turret_row.size_flags_stretch_ratio = 1.0
	recruitment_row.add_child(_turret_row)
	_roster_row = GridContainer.new()
	_roster_row.name = "RosterRow"
	_roster_row.add_theme_constant_override("h_separation", ROSTER_GAP)
	_roster_row.add_theme_constant_override("v_separation", 2)
	_roster_row.columns = 3
	_roster_row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_roster_scroll.add_child(_roster_row)

	if touch_ui():
		# Age-of-War-1 shape on touch: one compact bottom row. Queue, unit cards,
		# turret choices, era, special, sell and reinforce sit side by side as
		# near-square buttons with the cost on the button; the desktop actions
		# row (Effects/Match menu) folds into the pause sheet.
		actions.visible = false
		_queue_caption.visible = false
		_queue_row.reparent(recruitment_row)
		recruitment_row.move_child(_queue_row, 0)
		for btn in [_era_button, _special_button, _sell_turret_button, _base_button]:
			btn.reparent(recruitment_row)
			btn.custom_minimum_size = Vector2(92, RosterCard.TOUCH_CARD_HEIGHT)
			btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			btn.add_theme_font_size_override("font_size", 15)
			btn.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_notice = _label(column, "", Color(1.0, 0.85, 0.4), 12)
	_notice.name = "StatusLine"
	_notice.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_notice.custom_minimum_size = Vector2(0, 14)
	_notice.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_notice.clip_text = true
	_notice.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(panel)
	_place_bottom_bar()


func _build_sell_mode() -> Control:
	## A modal choice sheet. It never owns a refund rule: every row asks the battle
	## for its quote, and pressing a row sells that exact mounted turret.
	var layer := Control.new()
	layer.name = "SellMode"
	layer.anchor_left = 0.0
	layer.anchor_top = 0.0
	layer.anchor_right = 1.0
	layer.anchor_bottom = 1.0
	layer.mouse_filter = Control.MOUSE_FILTER_STOP
	layer.visible = false
	var shade := ColorRect.new()
	shade.name = "Shade"
	shade.anchor_right = 1.0
	shade.anchor_bottom = 1.0
	shade.color = Color(0.015, 0.02, 0.03, 0.62)
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer.add_child(shade)
	var panel := PanelContainer.new()
	panel.name = "SellModePanel"
	panel.anchor_left = 0.5
	panel.anchor_right = 0.5
	panel.anchor_top = 0.5
	panel.anchor_bottom = 0.5
	panel.offset_left = -330.0
	panel.offset_right = 330.0
	panel.offset_top = -225.0
	panel.offset_bottom = 225.0
	panel.mouse_filter = Control.MOUSE_FILTER_STOP
	layer.add_child(panel)
	var column := VBoxContainer.new()
	column.name = "Column"
	column.add_theme_constant_override("separation", 8)
	panel.add_child(column)
	var title := UI.outline(Label.new(), 26)
	title.name = "Title"
	title.text = HudText.t("sell.title")
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	column.add_child(title)
	var rule := _label(column, HudText.t("sell.rule"), DIM, 14)
	rule.name = "Rule"
	rule.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var choose := _label(column, HudText.t("sell.choose"), DIM, 13)
	choose.name = "Choose"
	choose.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_sell_mode_list = VBoxContainer.new()
	_sell_mode_list.name = "Entries"
	_sell_mode_list.add_theme_constant_override("separation", 8)
	column.add_child(_sell_mode_list)
	var cancel := _button(column, HudText.t("sell.cancel"), _close_sell_mode)
	cancel.name = "CancelButton"
	cancel.custom_minimum_size = Vector2(0, 34)
	_root.add_child(layer)
	return layer


## The lane overview strip. It draws the field as one bar, the two bases as marks, and the
## window the camera shows as a lit box, and it turns a click into a camera position. It reads
## the battle and never writes a rule: `set_camera_x` is the only thing a click does.
class Overview extends Control:
	var battle: Battle = null
	var pressed: Callable

	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
		queue_redraw()

	func _process(_delta: float) -> void:
		if battle != null:
			queue_redraw()

	func _gui_input(event: InputEvent) -> void:
		var click := event as InputEventMouseButton
		if click != null and click.pressed and click.button_index == MOUSE_BUTTON_LEFT:
			var size_x: float = maxf(size.x, 1.0)
			var fraction := clampf(click.position.x / size_x, 0.0, 1.0)
			if pressed.is_valid():
				pressed.call(fraction)
			accept_event()
			return
		var motion := event as InputEventMouseMotion
		if motion != null and (motion.button_mask & MOUSE_BUTTON_MASK_LEFT) != 0:
			var size_x: float = maxf(size.x, 1.0)
			var fraction := clampf(motion.position.x / size_x, 0.0, 1.0)
			if pressed.is_valid():
				pressed.call(fraction)
			accept_event()

	func _draw() -> void:
		if battle == null:
			return
		var ink := Color(0.04, 0.045, 0.06, 0.92)
		var frame := Color(0.42, 0.44, 0.52, 0.9)
		draw_rect(Rect2(Vector2.ZERO, size), ink, true)
		draw_rect(Rect2(Vector2.ZERO, size), frame, false, 1.0)
		var width := battle.lane_width()
		# The two bases, as their own colours: the lane reads as a line between two doors.
		for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
			var base = battle.base_of(side)
			if base == null:
				continue
			var x: float = clampf(base.x / width, 0.0, 1.0) * size.x
			var colour: Color = BLUE if side == Battle.SIDE_PLAYER else ORANGE
			draw_rect(Rect2(Vector2(x - 2.0, 1.0), Vector2(4.0, size.y - 2.0)), colour, true)
		# The window the camera shows.
		var span := battle.camera_max() - battle.camera_min()
		var view_share: float = 1.0 if span <= 0.0 else clampf(battle.view_width() / width, 0.0, 1.0)
		var start: float = clampf(battle.camera_fraction(), 0.0, 1.0) * (1.0 - view_share)
		var window_rect := Rect2(Vector2(start * size.x, 2.0),
			Vector2(maxf(view_share * size.x, 8.0), size.y - 4.0))
		draw_rect(window_rect, Color(1.0, 1.0, 1.0, 0.18), true)
		draw_rect(window_rect, Color(1.0, 1.0, 1.0, 0.55), false, 1.0)


func goto_overview_fraction(fraction: float) -> void:
	## A click on the overview, as a camera position: 0 is the player's end, 1 the enemy's.
	battle.set_camera_x(battle.camera_min()
		+ (battle.camera_max() - battle.camera_min()) * clampf(fraction, 0.0, 1.0))


func _build_queue_slot(index: int) -> Button:
	## One slot of the five-slot training queue. A slot is a button, so a click cancels that
	## order and refunds it - the interaction the spec asks for - and it paints the share of
	## its build that is done, so the head of the queue is legible without a number.
	##
	## The slot holds no rule: what it shows comes from `battle.snapshot()`, and what it does
	## is `battle.cancel_queued()`. A slot that decided for itself whether a cancel was legal
	## would be a second opinion about the rules.
	var slot := Button.new()
	slot.name = "QueueSlot%d" % index
	slot.custom_minimum_size = Vector2(30, 26)
	slot.focus_mode = Control.FOCUS_NONE
	slot.clip_text = true
	slot.set_meta("slot", index)
	slot.tooltip_text = "An empty queue slot. Queued units are built here, one at a time, " \
		+ "in the order you ordered them."
	var fill := ColorRect.new()
	fill.name = "Progress"
	fill.color = INK
	fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	fill.position = Vector2(2, 20)
	fill.size = Vector2(0, 4)
	slot.add_child(fill)
	slot.set_meta("fill", fill)
	# Capture the displayed order on mouse down. Training can finish before release.
	slot.gui_input.connect(func(event: InputEvent) -> void:
		if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
			slot.set_meta("pressed_order", -1 if event.double_click else slot.get_meta("order_id", -1))
	)
	# Bind the order on press in case training completes before release.
	slot.button_down.connect(func() -> void:
		var orders: Array = battle.queue_of(Battle.SIDE_PLAYER)
		if index < orders.size():
			slot.set_meta("pressed_order", orders[index]["order_id"])
	)
	slot.pressed.connect(func() -> void: _cancel_queued(slot, index))
	_queue_row.add_child(slot)
	return slot


func _cancel_queued(slot: Button, index: int) -> void:
	if not slot.has_meta("pressed_order"):
		return
	var order_id := int(slot.get_meta("pressed_order", -1))
	slot.set_meta("pressed_order", -1)
	var now := Time.get_ticks_msec()
	if now < int(slot.get_meta("unlock_ms", 0)):
		return
	if order_id >= 0 and battle.cancel_queued(Battle.SIDE_PLAYER, index, order_id):
		slot.set_meta("unlock_ms", now + REPEAT_GUARD_MS)
		_ui_sound("click")
		_refresh_queue_slots()


func on_queue_changed() -> void:
	## Called by the battle the moment the queue changes, so a slot never shows an order that
	## has already been cancelled or a price that has already been paid.
	if _queue_slots.is_empty():
		return
	_refresh_queue_slots()


func _refresh_queue_slots(rows = null) -> void:
	if _queue_slots.is_empty():
		return
	# `rows` is the queue the caller's snapshot already built: `_refresh` runs every frame and
	# must not pay for a second `battle.snapshot()` (two side dictionaries and four unit-list
	# arrays each call) just to paint the queue strip. Callers without a snapshot pass nothing.
	if rows == null:
		rows = (battle.snapshot()["sides"]["player"].get("queue", []) as Array)
	var queue_rows: Array = rows
	if _queue_caption != null:
		var full := queue_rows.size() >= _queue_slots.size()
		_queue_caption.text = "QUEUE FULL" if full else "QUEUE %d/%d" % [
			queue_rows.size(), _queue_slots.size()]
		_queue_caption.add_theme_color_override("font_color", ORANGE if full else DIM)
	for index in range(_queue_slots.size()):
		var slot: Button = _queue_slots[index]
		var fill: ColorRect = slot.get_meta("fill")
		if index >= queue_rows.size():
			slot.text = ""
			slot.disabled = true
			slot.tooltip_text = "An empty queue slot. Queued units are built here, one at a " \
				+ "time, in the order you ordered them."
			fill.size = Vector2(0, 4)
			continue
		var row: Dictionary = queue_rows[index]
		slot.set_meta("order_id", row["order_id"])
		var unit := battle.data.unit(String(row.get("unit_id", "")))
		slot.disabled = false
		slot.text = "%d" % (index + 1) if String(unit.get("name", "")) == "" \
			else String(unit.get("name", "")).substr(0, 1)
		var progress := float(row.get("progress", 0.0))
		var role := battle.data.role_label(battle.data.unit_role(String(row.get("unit_id", ""))))
		slot.tooltip_text = ("%s (%s) - %d%% built. Click to cancel and refund %d gold."
			% [String(unit.get("name", row.get("unit_id", ""))), role,
				int(round(progress * 100.0)), int(round(float(row.get("cost", 0.0))))])
		fill.size = Vector2(maxf(0.0, 26.0 * progress), 4)
		fill.color = BLUE.lerp(INK, 0.35)


func _use_special() -> void:
	if battle.use_special(Battle.SIDE_PLAYER):
		var row := battle.special_of(Battle.SIDE_PLAYER)
		_notice.text = "Fired: %s" % String(row.get("name", "era special"))
		_notice_timer = 2.0
		_ui_sound("era")
		_refresh()


func _refresh_special() -> void:
	## The button states the ability's own name and how much of its charge is left. When the
	## era has no ability the button is not drawn at all, rather than drawn dead: a control that
	## can never work is a lie about what the era can do.
	if _special_button == null:
		return
	var row := battle.special_of(Battle.SIDE_PLAYER)
	if row.is_empty():
		_special_button.visible = false
		return
	_special_button.visible = true
	var ready := battle.special_ready(Battle.SIDE_PLAYER)
	var special_name := String(row.get("name", "Special"))
	var check := battle.can_use_special(Battle.SIDE_PLAYER)
	var is_ok := bool(check["ok"])
	if is_ok:
		_special_button.text = special_name
	elif ready >= 1.0:
		_special_button.text = "%s (%dg)" % [special_name, int(row.get("cost", 0))]
	else:
		_special_button.text = "%s %d%%" % [special_name, int(ready * 100.0)]
	_special_button.disabled = not is_ok
	_special_button.tooltip_text = ("%s - %d gold, %.0f second cooldown. %s Mouse or tap." % [
		special_name, int(row.get("cost", 0)), float(row.get("cooldown", 0.0)),
		String(row.get("blurb", ""))])
	var fill: ColorRect = _special_button.get_meta("fill")
	if fill != null:
		fill.size = Vector2(maxf(0.0, (_special_button.size.x - 4.0) * ready), 22.0)
		if is_ok:
			var pulse := 0.45 if battle.reduced_motion \
				else lerpf(0.35, 0.65, 0.5 + 0.5 * sin(float(Time.get_ticks_msec()) * 0.006))
			fill.color.a = pulse
		else:
			fill.color.a = 0.28


func game_speed() -> float:
	return battle.game_speed()


func set_game_speed(value: float) -> void:
	battle.call("set_game_speed", value)
	_refresh_speed_controls()


func _refresh_speed_controls() -> void:
	if _speed_button != null:
		_speed_button.text = "%.2fx" % battle.time_scale
	if _speed_down_button != null:
		_speed_down_button.disabled = battle.time_scale <= 1.0
	if _speed_up_button != null:
		_speed_up_button.disabled = battle.time_scale >= 4.0


func _cycle_speed() -> void:
	if battle.time_scale >= 4.0:
		set_game_speed(1.0)
	else:
		_adjust_speed(1)


func _adjust_speed(direction: int) -> void:
	## Presentation only: Battle.set_game_speed owns clamping and the 0.25-step ladder.
	set_game_speed(battle.time_scale + float(direction) * 0.25)
	_ui_sound("click")


func _build_pause_backdrop() -> Control:
	## A modal layer between the match HUD and pause sheet. The event log and cue are
	## hidden while paused, so even translucent text cannot bleed through the sheet.
	var backdrop := ColorRect.new()
	backdrop.name = "PauseBackdrop"
	backdrop.color = Color(0.015, 0.02, 0.03, 0.88)
	backdrop.anchor_right = 1.0
	backdrop.anchor_bottom = 1.0
	backdrop.mouse_filter = Control.MOUSE_FILTER_STOP
	backdrop.visible = false
	_root.add_child(backdrop)
	return backdrop


func _build_pause_sheet() -> Control:
	## Paused is a screen, not a word appended to the clock. It carries the way back into the
	## match, the two ways out, and the settings a player might want (REQ-L04, REQ-L06).
	##
	## Two columns, because the first version was a single stack that measured 530 px tall on a
	## 720 px field and laid its last row over the action bar underneath. The layout dump in
	## reports/phase05/ui_layout_battle_paused.png is what showed it; a sheet that covers the
	## controls it is describing is not a sheet.
	var panel := PanelContainer.new()
	panel.name = "PauseSheet"
	# Centred horizontally at any viewport width; top-anchored so it clears the bottom bar.
	panel.anchor_left = 0.5
	panel.anchor_right = 0.5
	panel.offset_left = -320.0
	panel.offset_right = 320.0
	panel.offset_top = 44.0
	panel.custom_minimum_size = Vector2(640, 0)
	panel.visible = false
	var column := VBoxContainer.new()
	column.name = "Column"
	column.add_theme_constant_override("separation", 5)
	panel.add_child(column)

	var title := UI.outline(Label.new(), 28)
	title.text = "PAUSED"
	column.add_child(title)
	var note := _label(column, "The clock is stopped. Nothing is spent while it is.", DIM, 14)
	note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	# A wrapping label with no width wraps to one character per line: the panel then measures
	# 1300 px tall and hangs off the screen. The width is the sheet's own.
	note.custom_minimum_size = Vector2(600, 0)

	var actions := HBoxContainer.new()
	actions.name = "Actions"
	actions.add_theme_constant_override("separation", 6)
	column.add_child(actions)
	_button(actions, "Resume (Space)", func() -> void:
		# Closing the sheet is the pack's "a menu is dismissed", and it is the one control that
		# says so without a word (REQ-L06).
		_ui_sound("back")
		battle.toggle_pause())
	_button(actions, "Restart", func() -> void: battle.restart())
	_button(actions, "Main menu", func() -> void: _to_menu())

	var keys_hint := _label(column,
		"Keys: 1-4 Train | Q/W/T Turret | E Sell | +/- Speed | Space Pause | Enter Era\n"
		+ "B Reinforce | V Effects | A/D Pan | F11 Full",
		DIM, 13)
	# The pause help mirrors the canonical keyboard map used for dispatch and onboarding.
	keys_hint.name = "KeysHint"

	var rule := ColorRect.new()
	rule.color = Color(0.24, 0.26, 0.34)
	rule.custom_minimum_size = Vector2(0, 2)
	column.add_child(rule)

	var presentation := _label(column, "PRESENTATION", DIM, 13)
	presentation.add_theme_color_override("font_color", Color(0.72, 0.75, 0.82))
	var toggles := GridContainer.new()
	toggles.name = "Toggles"
	toggles.columns = 3
	toggles.add_theme_constant_override("h_separation", 6)
	toggles.add_theme_constant_override("v_separation", 5)
	column.add_child(toggles)
	_pause_buttons["shake"] = _button(toggles, "", _toggle_shake)
	_pause_buttons["flash"] = _button(toggles, "", _toggle_flash)
	_pause_buttons["trails"] = _button(toggles, "", _toggle_trails)
	_pause_buttons["effects"] = _button(toggles, "", _toggle_effects)
	_pause_buttons["motion"] = _button(toggles, "", _toggle_reduced_motion, "icon_reduced_motion")
	_pause_buttons["motion"].tooltip_text = (
		"Stops camera shake and animation blending. Unit movement remains visible.")
	_pause_buttons["fullscreen"] = _button(toggles, "", _toggle_fullscreen)

	var sounds := _label(column, "SOUND", DIM, 13)
	sounds.add_theme_color_override("font_color", Color(0.72, 0.75, 0.82))
	# Four real sliders, each 0-100%. The old cycle buttons capped music at 50% and
	# ambience at 60%; a slider states its full range on its face.
	var volumes := GridContainer.new()
	volumes.name = "Volumes"
	volumes.columns = 2
	volumes.add_theme_constant_override("h_separation", 14)
	volumes.add_theme_constant_override("v_separation", 6)
	column.add_child(volumes)
	_add_volume_slider(volumes, "master", "Master")
	_add_volume_slider(volumes, "sfx", "SFX")
	_add_volume_slider(volumes, "ambience", "Ambience")
	_add_volume_slider(volumes, "music", "Music")
	_master_slider = _volume_sliders.get("master") as HSlider
	var mute_row := HBoxContainer.new()
	mute_row.name = "MuteRow"
	column.add_child(mute_row)
	_pause_buttons["mute"] = _button(mute_row, "", _toggle_mute)

	# Camera scroll speed (issue #234), next to the volume sliders: 25%-400%, live-applied
	# to the touchpad pan gesture and the wheel, percent label, persisted through the same
	# preference path as the volumes. The name is the guide's DE/EN word for the setting.
	var scroll_row := HBoxContainer.new()
	scroll_row.name = "ScrollRow"
	scroll_row.add_theme_constant_override("separation", 6)
	column.add_child(scroll_row)
	_scroll_speed_name = _label(scroll_row, _scroll_speed_name_text(), INK, 14)
	_scroll_speed_name.name = "ScrollSpeedName"
	_scroll_speed_name.custom_minimum_size = Vector2(170, 0)
	_scroll_speed_slider = HSlider.new()
	_scroll_speed_slider.name = "ScrollSpeedSlider"
	_scroll_speed_slider.min_value = PREFS.SCROLL_SPEED_MIN
	_scroll_speed_slider.max_value = PREFS.SCROLL_SPEED_MAX
	_scroll_speed_slider.step = 0.05
	_scroll_speed_slider.custom_minimum_size = Vector2(120, 0)
	_scroll_speed_slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll_row.add_child(_scroll_speed_slider)
	_scroll_speed_label = _label(scroll_row, "", INK, 14)
	_scroll_speed_label.name = "ScrollSpeedValue"
	_scroll_speed_label.custom_minimum_size = Vector2(48, 0)
	_scroll_speed_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_scroll_speed_slider.value_changed.connect(func(val: float) -> void:
		battle.set_scroll_speed(val)
		_refresh_scroll_speed_label()
		_persist_preferences())
	_scroll_speed_slider.drag_ended.connect(func(_changed: bool) -> void:
		_ui_sound("click")
		_persist_preferences())

	# The provisional-art stamp is gone from the running game. Provenance did not disappear:
	# it lives where it is authoritative (game/assets/art_manifest.json, units_manifest.json)
	# instead of as a line of developer text on a settings sheet.
	_refresh_pause_buttons()
	_root.add_child(panel)
	return panel


func _add_volume_slider(parent: Node, key: String, title: String) -> void:
	## One labelled 0-100% volume slider: live apply, live percent label, persisted
	## through the existing preference path on every change.
	var row := HBoxContainer.new()
	row.name = "%sRow" % title
	row.add_theme_constant_override("separation", 6)
	row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	parent.add_child(row)
	var name_label := _label(row, title, INK, 14)
	name_label.custom_minimum_size = Vector2(78, 0)
	var slider := HSlider.new()
	slider.name = "%sSlider" % title
	slider.min_value = 0.0
	slider.max_value = 1.0
	slider.step = 0.01
	slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	slider.custom_minimum_size = Vector2(120, 0)
	row.add_child(slider)
	var value_label := _label(row, "0%", INK, 14)
	value_label.name = "%sValue" % title
	value_label.custom_minimum_size = Vector2(48, 0)
	value_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_volume_sliders[key] = slider
	_volume_labels[key] = value_label
	_pause_buttons[key] = value_label
	var channel := key
	slider.value_changed.connect(func(val: float) -> void:
		var sound: AudioDirector = battle.audio()
		if sound == null:
			return
		match channel:
			"master":
				sound.set_master_volume(clampf(val, 0.0, 1.0))
			"sfx":
				sound.set_sfx_volume(clampf(val, 0.0, 1.0))
			"ambience":
				sound.set_ambience_volume(clampf(val, 0.0, 1.0))
			"music":
				sound.set_music_volume(clampf(val, 0.0, 1.0))
		_refresh_volume_labels()
		_persist_preferences())
	slider.drag_ended.connect(func(_changed: bool) -> void:
		_ui_sound("click")
		_persist_preferences())


func _scroll_speed_name_text() -> String:
	## The slider's name in the guide's current language (issue #234): the guide strings are
	## the project's one DE/EN table, and ensure_loaded() picks the OS language on first use.
	GuideText.ensure_loaded()
	return GuideText.t_or("settings.scroll_speed", "Scroll speed")


func _refresh_scroll_speed_label() -> void:
	if _scroll_speed_label == null or battle == null or not is_instance_valid(battle):
		return
	GuideText.ensure_loaded()
	_scroll_speed_label.text = GuideText.pct(battle.scroll_speed)


func _refresh_volume_labels() -> void:
	var sound: AudioDirector = battle.audio()
	if sound == null:
		return
	var values := {
		"master": sound.master_volume, "sfx": sound.sfx_volume,
		"ambience": sound.ambience_volume, "music": sound.music_volume,
	}
	for key in values:
		if _volume_labels.has(key):
			(_volume_labels[key] as Label).text = "%d%%" % int(round(float(values[key]) * 100.0))



func _refresh_pause_buttons() -> void:
	## Read back from the battle, so a sheet opened again states what is true now instead of
	## what the last click thought it was.
	if _pause_buttons.is_empty():
		return
	_pause_buttons["shake"].text = "Screen shake: %s" % ("on" if battle.shake_enabled else "off")
	_pause_buttons["flash"].text = "Hit flashes: %s" % ("on" if battle.flash_enabled else "off")
	_pause_buttons["trails"].text = "Shot trails: %s" % ("on" if battle.trail_enabled else "off")
	_pause_buttons["effects"].text = "Dust and debris: %s" % ("on" if battle.show_effects else "off")
	_pause_buttons["motion"].text = "Reduce motion: %s" % (
		"on" if battle.reduced_motion else "off")
	_pause_buttons["fullscreen"].text = "Fullscreen: %s" % (
		"on" if battle.fullscreen else "off")
	var sound: AudioDirector = battle.audio()
	if sound != null:
		var values := {
			"master": sound.master_volume, "sfx": sound.sfx_volume,
			"ambience": sound.ambience_volume, "music": sound.music_volume,
		}
		for key in values:
			if _volume_sliders.has(key):
				(_volume_sliders[key] as HSlider).set_value_no_signal(float(values[key]))
		_refresh_volume_labels()
		_pause_buttons["mute"].text = "Mute: %s" % ("on" if sound.is_muted() else "off")
	if _scroll_speed_slider != null:
		_scroll_speed_slider.set_value_no_signal(battle.scroll_speed)
	if _scroll_speed_name != null:
		_scroll_speed_name.text = _scroll_speed_name_text()
	_refresh_scroll_speed_label()


func _toggle_shake() -> void:
	battle.shake_enabled = not battle.shake_enabled
	_refresh_pause_buttons()
	_persist_preferences()


func _toggle_flash() -> void:
	battle.flash_enabled = not battle.flash_enabled
	_refresh_pause_buttons()
	_persist_preferences()


func _toggle_reduced_motion() -> void:
	battle.set_reduced_motion(not battle.reduced_motion)
	_refresh_pause_buttons()
	_persist_preferences()


func _cycle_master() -> void:
	var sound: AudioDirector = battle.audio()
	if sound == null:
		return
	var steps := [0.0, 0.25, 0.5, 0.75, 1.0]
	var next: float = float(steps[0])
	for step in steps:
		if step > sound.master_volume + 0.01:
			next = step
			break
	sound.set_master_volume(next)
	_refresh_pause_buttons()
	_persist_preferences()


func _cycle_sfx() -> void:
	## Four steps, not a slider: a prototype is played with a keyboard, and a stepped value is
	## readable in the button's own label.
	var sound: AudioDirector = battle.audio()
	if sound == null:
		return
	var steps := [0.0, 0.25, 0.5, 0.75, 1.0]
	var current := sound.sfx_volume
	var next: float = float(steps[0])
	for step in steps:
		if step > current + 0.01:
			next = step
			break
	sound.set_sfx_volume(next)
	sound.play("click", 0.0)
	_refresh_pause_buttons()
	_persist_preferences()


func _cycle_ambience() -> void:
	var sound: AudioDirector = battle.audio()
	if sound == null:
		return
	var steps := [0.0, 0.25, 0.5, 0.75, 1.0]
	var current := sound.ambience_volume
	var next: float = float(steps[0])
	for step in steps:
		if step > current + 0.01:
			next = step
			break
	sound.set_ambience_volume(next)
	_refresh_pause_buttons()
	_persist_preferences()


func _cycle_music() -> void:
	var sound: AudioDirector = battle.audio()
	if sound == null:
		return
	var steps := [0.0, 0.25, 0.5, 0.75, 1.0]
	var current := sound.music_volume
	var next: float = float(steps[0])
	for step in steps:
		if step > current + 0.01:
			next = step
			break
	sound.set_music_volume(next)
	_refresh_pause_buttons()
	_persist_preferences()


func _toggle_trails() -> void:
	battle.trail_enabled = not battle.trail_enabled
	_refresh_pause_buttons()
	_persist_preferences()


func _toggle_fullscreen() -> void:
	battle.fullscreen = not battle.fullscreen
	PREFS.apply_fullscreen(battle.fullscreen)
	_refresh_pause_buttons()
	_persist_preferences()


func _toggle_mute() -> void:
	var sound: AudioDirector = battle.audio()
	if sound == null:
		return
	sound.set_muted(not sound.is_muted())
	_refresh_pause_buttons()
	_persist_preferences()


func _persist_preferences() -> void:
	if not battle.save_preferences():
		_notice.text = "Settings could not be saved. Your changes apply to this match."
		_notice_timer = 3.0


func _build_end_panel() -> Control:
	# The verdict is the headline; under it the match reports what it cost. The panel is
	# hidden and covers nothing while the match runs, which is what keeps the field playable
	# to the last second (REQ-I04).
	var panel := ColorRect.new()
	panel.name = "EndPanel"
	panel.color = Color(0.03, 0.03, 0.05, 0.86)
	panel.anchor_right = 1.0
	panel.anchor_bottom = 1.0
	panel.visible = false
	panel.mouse_filter = Control.MOUSE_FILTER_STOP
	var sheet := PanelContainer.new()
	sheet.name = "EndSheet"
	sheet.anchor_left = 0.5
	sheet.anchor_right = 0.5
	sheet.anchor_top = 0.5
	sheet.anchor_bottom = 0.5
	sheet.offset_left = -310.0
	sheet.offset_right = 310.0
	sheet.offset_top = -170.0
	sheet.offset_bottom = 170.0
	sheet.custom_minimum_size = Vector2(620, 0)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 10)
	sheet.add_child(box)
	panel.add_child(sheet)
	_end_label = UI.outline(Label.new(), 40)
	box.add_child(_end_label)
	_end_summary = _label(box, "", DIM, 17)
	_end_summary.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_end_summary.custom_minimum_size = Vector2(560, 0)
	_button(box, "Restart (Play again)", func() -> void: battle.restart())
	_button(box, "Main menu", func() -> void: _to_menu())
	_root.add_child(panel)
	return panel


func _build_era_cue() -> Control:
	## One line across the top edge, and nothing else (REQ-I04, spec §4). It ignores the mouse
	## and holds no button, so a player who is mid-fight when their era turns over keeps
	## playing underneath it; it is 20 px tall and lives above the status strip, so there is no
	## frame of the match it covers.
	var panel := PanelContainer.new()
	panel.name = "EraCue"
	panel.anchor_left = 0.0
	panel.anchor_right = 1.0
	panel.offset_left = 0.0
	panel.offset_right = 0.0
	panel.offset_top = 0.0
	panel.offset_bottom = ERA_CUE_HEIGHT
	panel.custom_minimum_size = Vector2(0, ERA_CUE_HEIGHT)
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.visible = false
	# Its own plate rather than the panel theme's: the interface plate carries 8 px of padding
	# and this band is 20 px tall, and the cue's colour is the era's accent, which is the one
	# thing about it that changes when the era does. The plate is drawn, not filled - a wash of
	# the era's accent with a lit bottom edge (T-005).
	var box := Pixel.band("", Color(0.75, 0.54, 0.29))
	if box != null:
		panel.add_theme_stylebox_override("panel", box)
	var strip := HBoxContainer.new()
	strip.name = "CueRow"
	strip.alignment = BoxContainer.ALIGNMENT_CENTER
	strip.add_theme_constant_override("separation", 8)
	panel.add_child(strip)
	_era_cue_label = _label(strip, "", INK, 13)
	_era_cue_label.name = "EraCueText"
	_era_cue_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_root.add_child(panel)
	return panel


func _era_chip_row(parent: Node, row_name: String) -> HBoxContainer:
	## One persistent era row: the era's symbol beside its "ERA x/12 · name" chip.
	var row := HBoxContainer.new()
	row.name = row_name
	row.add_theme_constant_override("separation", 6)
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(row)
	return row


func _era_chip_icon(parent: Node, pixels: float) -> TextureRect:
	## The era symbol at chip size: nearest-filtered pixel art, never blocking input.
	var icon := TextureRect.new()
	icon.custom_minimum_size = Vector2(pixels, pixels)
	icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	icon.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(icon)
	return icon


func _build_era_banner() -> PanelContainer:
	## The player's era-up celebration (issue #235): a big centred plate — large era
	## symbol, era number and English name, German name and the unlocked special
	## beneath. It replaces the 20 px cue line for the player's own advance: an era
	## gained is an achievement, not a footnote. Every control ignores the mouse, so
	## training, panning and fighting pass straight through it while it is up.
	var panel := PanelContainer.new()
	panel.name = "EraBanner"
	panel.anchor_left = 0.5
	panel.anchor_right = 0.5
	panel.anchor_top = 0.5
	panel.anchor_bottom = 0.5
	panel.offset_left = -310.0
	panel.offset_right = 310.0
	panel.offset_top = -115.0
	panel.offset_bottom = 35.0
	panel.custom_minimum_size = Vector2(620, 150)
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.visible = false
	var row := HBoxContainer.new()
	row.name = "BannerRow"
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 18)
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_child(row)
	_era_banner_icon = TextureRect.new()
	_era_banner_icon.name = "EraBannerIcon"
	_era_banner_icon.custom_minimum_size = Vector2(96, 96)
	_era_banner_icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_era_banner_icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_era_banner_icon.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_era_banner_icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(_era_banner_icon)
	var column := VBoxContainer.new()
	column.name = "BannerText"
	column.alignment = BoxContainer.ALIGNMENT_CENTER
	column.add_theme_constant_override("separation", 6)
	column.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(column)
	_era_banner_title = UI.outline(Label.new(), 30)
	_era_banner_title.name = "EraBannerTitle"
	_era_banner_title.mouse_filter = Control.MOUSE_FILTER_IGNORE
	column.add_child(_era_banner_title)
	_era_banner_sub = _label(column, "", INK, 16)
	_era_banner_sub.name = "EraBannerSub"
	_era_banner_sub.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(panel)
	return panel


func _build_era_warning() -> PanelContainer:
	## The enemy era-up warning (issue #235): smaller than the player's banner, marked
	## by a triangle shape and the word ENEMY — blue/orange only, never a red/green
	## distinction — under the corner controls where no HUD widget lives.
	var panel := PanelContainer.new()
	panel.name = "EraWarning"
	panel.anchor_left = 1.0
	panel.anchor_right = 1.0
	panel.offset_left = -470.0
	panel.offset_right = -10.0
	# Below the corner controls and below the event log (which ends near y=105),
	# so the warning never sits on another HUD element.
	panel.offset_top = 118.0
	panel.offset_bottom = 174.0
	panel.custom_minimum_size = Vector2(460, 56)
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.visible = false
	panel.set_meta("shape", "triangle")
	panel.set_meta("accent", ORANGE)
	var warn_box := Pixel.band("", ORANGE)
	if warn_box != null:
		panel.add_theme_stylebox_override("panel", warn_box)
	var row := HBoxContainer.new()
	row.name = "WarningRow"
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 8)
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_child(row)
	_era_warning_icon = TextureRect.new()
	_era_warning_icon.name = "EraWarningIcon"
	_era_warning_icon.custom_minimum_size = Vector2(36, 36)
	_era_warning_icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_era_warning_icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_era_warning_icon.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_era_warning_icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(_era_warning_icon)
	_era_warning_label = _label(row, "", Color(1.0, 0.97, 0.92), 18)
	_era_warning_label.name = "EraWarningText"
	_era_warning_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(panel)
	return panel


func era_banner_duration(era_index: int) -> float:
	## How long the celebration stays up, from the data: the late-ages spectacle
	## (ages 10-12) lingers longer than a standard era-up.
	var pres: Dictionary = battle.data.presentation()
	if EraSym.is_late(era_index):
		return float(pres.get("era_banner_late_seconds",
			pres.get("era_banner_seconds", 3.2)))
	return float(pres.get("era_banner_seconds", 2.5))


func _show_era_banner(era_index: int) -> void:
	if _era_banner == null or battle == null:
		return
	var era: Dictionary = battle.data.era(era_index)
	if era.is_empty():
		return
	var late := EraSym.is_late(era_index)
	_era_banner_era = era_index
	_era_banner_title.text = "ERA %d/%d — %s" % [era_index + 1, battle.data.era_count(),
		String(era.get("name", "")).to_upper()]
	var sub := EraSym.name_de(era_index)
	var unlocked := String(battle.special_of(Battle.SIDE_PLAYER).get("name", ""))
	if unlocked != "":
		sub = "%s   ·   %s UNLOCKED" % [sub, unlocked.to_upper()]
	_era_banner_sub.text = sub
	_era_banner_icon.texture = EraSym.texture(era_index)
	var icon_px := 128.0 if late else 96.0
	_era_banner_icon.custom_minimum_size = Vector2(icon_px, icon_px)
	var width := 700.0 if late else 620.0
	var height := 190.0 if late else 150.0
	_era_banner.custom_minimum_size = Vector2(width, height)
	_era_banner.offset_left = -width * 0.5
	_era_banner.offset_right = width * 0.5
	_era_banner.offset_top = -height * 0.5 - 40.0
	_era_banner.offset_bottom = height * 0.5 - 40.0
	var plate := Pixel.panel(UI.era_key(era_index))
	if plate != null:
		_era_banner.add_theme_stylebox_override("panel", plate)
	_era_banner_title.add_theme_color_override("font_color",
		EraSym.accent_color(era_index).lightened(0.35))
	_era_banner_sub.add_theme_color_override("font_color", INK)
	_era_banner_timer = era_banner_duration(era_index)
	_era_banner_elapsed = 0.0
	_era_banner.pivot_offset = Vector2(width, height) * 0.5
	if battle.reduced_motion:
		_era_banner.scale = Vector2.ONE
		_era_banner_icon.modulate = Color.WHITE
	else:
		_era_banner.scale = Vector2.ONE * 0.72
		_era_banner_icon.modulate = Color(1.35, 1.3, 1.15)
	_era_banner.visible = true


func _show_era_warning(era_index: int) -> void:
	if _era_warning == null or battle == null:
		return
	var era: Dictionary = battle.data.era(era_index)
	if era.is_empty():
		return
	_era_warning_label.text = "ENEMY ERA UP — %d/%d %s" % [era_index + 1,
		battle.data.era_count(), String(era.get("name", "")).to_upper()]
	_era_warning_icon.texture = EraSym.warning_texture()
	_era_warning_timer = float(battle.data.presentation().get("era_warning_seconds", 2.0))
	_era_warning.visible = true


func _update_era_chips(player: Dictionary, enemy: Dictionary) -> void:
	## Both persistent chips follow their own side's era (issue #235): the glanceable
	## "which era is each side in" answer, beside the detailed status lines.
	if _player_era_chip != null:
		_player_era_chip.text = "ERA %d/%d · %s" % [int(player["era"]) + 1,
			battle.data.era_count(), String(player["era_name"])]
	if _player_era_icon != null:
		_player_era_icon.texture = EraSym.texture(int(player["era"]))
	if _enemy_era_chip != null:
		_enemy_era_chip.text = "ERA %d/%d · %s" % [int(enemy["era"]) + 1,
			battle.data.era_count(), String(enemy["era_name"])]
	if _enemy_era_icon != null:
		_enemy_era_icon.texture = EraSym.texture(int(enemy["era"]))


func _tick_era_banner(delta: float) -> void:
	## The celebration's clock: scale-in with a settling overshoot and a glow on the
	## symbol, stilled completely under reduced motion (issue #235).
	if _era_banner == null or _era_banner_timer <= 0.0:
		return
	_era_banner_elapsed += delta
	_era_banner.pivot_offset = _era_banner.size * 0.5
	if battle.reduced_motion:
		_era_banner.scale = Vector2.ONE
		if _era_banner_icon != null:
			_era_banner_icon.modulate = Color.WHITE
	else:
		var progress := clampf(_era_banner_elapsed / 0.35, 0.0, 1.0)
		var factor: float
		if progress < 0.7:
			factor = lerpf(0.72, 1.08, progress / 0.7)
		else:
			factor = lerpf(1.08, 1.0, (progress - 0.7) / 0.3)
		_era_banner.scale = Vector2.ONE * factor
		if _era_banner_icon != null:
			var glow := 0.5 + 0.5 * sin(_era_banner_elapsed * 6.0)
			_era_banner_icon.modulate = Color.WHITE.lerp(Color(1.35, 1.3, 1.1), glow)


func _build_event_log() -> VBoxContainer:
	## A capped, mouse-transparent HUD zone in the upper margin. _place_corner() owns
	## its responsive rectangle; clipping is only for overlong individual lines, which
	## end in an ellipsis rather than growing into other HUD elements.
	var box := VBoxContainer.new()
	box.name = "EventLog"
	box.add_theme_constant_override("separation", 0)
	box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	box.clip_contents = true
	box.custom_minimum_size = Vector2(0, EVENT_LOG_HEIGHT)
	_root.add_child(box)
	return box


func _log_event(text: String) -> void:
	## One line into the event log, stamped with the match clock and newest on top. The cap
	## trims the oldest line, so the log is a window on the last few moments, not a scroll.
	if _event_log == null or not is_instance_valid(_event_log):
		return
	var stamped := "%d:%02d  %s" % [int(battle.match_time) / 60, int(battle.match_time) % 60, text]
	var line := _label(_event_log, stamped, DIM, 10)
	line.name = "EventLine"
	line.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	line.clip_text = true
	line.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	# Newest on top in the container's visual order too, so what is drawn matches
	# _event_entries and the docstring.
	_event_log.move_child(line, 0)
	_event_entries.push_front(line)
	while _event_entries.size() > EVENT_LOG_LINES:
		var old: Control = _event_entries.pop_back()
		_event_log.remove_child(old)
		old.queue_free()


func _maybe_show_first_run_hint() -> void:
	## A fresh profile gets one line naming the goal and the controls, on the same cue band an
	## era announcement uses, so it covers no frame of the match. It is remembered after the
	## first time, so a returning player is not told the rules again.
	if _era_cue == null or _first_run_hint_seen():
		return
	_first_run_hint_active = true
	_era_cue_warning = false
	var box := Pixel.band("", Color(0.75, 0.54, 0.29))
	if box != null:
		_era_cue.add_theme_stylebox_override("panel", box)
	_era_cue_label.text = FIRST_RUN_HINT
	_era_cue.visible = true
	_era_cue_timer = FIRST_RUN_HINT_SECONDS


func _first_run_hint_seen() -> bool:
	return bool(PREFS.read(battle._settings_path).get(HINT_SEEN_KEY, false))


func _dismiss_first_run_hint() -> void:
	## Hide the hint early on the first key press and remember that it was seen. It is a no-op
	## once the cue belongs to an era announcement or an enemy warning.
	if not _first_run_hint_active:
		return
	_first_run_hint_active = false
	_era_cue.visible = false
	_era_cue.modulate.a = 1.0
	_era_cue_timer = 0.0
	_mark_first_run_hint_seen()


func _mark_first_run_hint_seen() -> void:
	if _first_run_hint_seen():
		return
	var prefs: Dictionary = PREFS.read(battle._settings_path)
	prefs[HINT_SEEN_KEY] = true
	PREFS.write(prefs, battle._settings_path)


func _apply_era_theme() -> void:
	## Swap the whole interface plate to the era the player has reached (REQ-L05). Three things
	## change and one does not: the panel plates, the borders and the accent colour follow the
	## era; the team colours stay blue for the player and orange for the enemy, because that is
	## a rule the player learned in the first minute.
	var era_total := maxi(battle.data.era_count(), 1)
	var theme_index := clampi(int(floor(3.0 * float(battle.era_index(Battle.SIDE_PLAYER))
		/ float(era_total))), 0, 2)
	var key := UI.era_key(theme_index)
	if key == _theme_era:
		return
	_theme_era = key
	_root.theme = UI.build(key)
	var p := UI.palette(key)
	if _era_cue != null and _era_cue.get_child_count() > 0:
		var box := Pixel.band(key, Color(p["accent"]))
		if box != null:
			_era_cue.add_theme_stylebox_override("panel", box)
	_place_corner()
	if _difficulty_badge != null:
		var tier := battle.difficulty()
		var name := String(tier.get("name", ""))
		_difficulty_badge.text = name
		_difficulty_badge.tooltip_text = ("The difficulty this match runs at: %s. %s"
			% [name, String(tier.get("blurb", ""))])
	if _notice != null:
		_notice.add_theme_color_override("font_color",
			Color(p["ink"]).lerp(ORANGE, 0.45))
	# The bars keep their team colour and take the era's well behind them, so the strip reads
	# as part of the same plate instead of as a bar from a previous age. The XP bar takes the
	# era's accent as its fill, so era progress wears the same plate language as everything else.
	var back := Pixel.well(key)
	for bar in [_player_base_bar, _enemy_base_bar, _xp_bar, _enemy_xp_bar]:
		if bar == null or back == null:
			continue
		bar.add_theme_stylebox_override("background", back)
	if _xp_bar != null:
		var xp_fill := Pixel.bar_fill(Color(p["accent"]))
		if xp_fill != null:
			_xp_bar.add_theme_stylebox_override("fill", xp_fill)
	if _special_button != null and _special_button.get_meta("fill") != null:
		var fill: ColorRect = _special_button.get_meta("fill")
		fill.color = Color(p["accent"], 0.28)
	# The cards are rebuilt on the same era change; the ones already on the bar take the new
	# accent now, so a rebuild and a re-dress can never be a frame apart.
	for card in _cards:
		card.set_era(key)


## The era plate the HUD is wearing, for the geometry suite to read back: an era theme that
## never changed would pass a test that only asked whether the overlay existed.
func era_theme_key() -> String:
	return _theme_era


func _label(parent: Node, text: String, colour: Color, size: int) -> Label:

	var label := Label.new()
	label.text = text
	label.add_theme_color_override("font_color", colour)
	label.add_theme_font_size_override("font_size", size)
	parent.add_child(label)
	return label


func _button(parent: Node, text: String, action: Callable, icon_name: String = "") -> Button:
	var button := Button.new()
	button.text = text
	if touch_ui():
		button.custom_minimum_size = Vector2(0, 44)
		button.add_theme_font_size_override("font_size", 17)
	# An icon where one exists, never instead of the word: the label still says what the action
	# does, so the icon is a faster read and not the only read (REQ-L05).
	if icon_name != "":
		var path := "res://assets/ui/icons/%s.png" % icon_name
		if ResourceLoader.exists(path):
			button.icon = load(path) as Texture2D
			button.expand_icon = true
			button.add_theme_constant_override("icon_max_width", 20)
	button.pressed.connect(action)
	# A pointer going over a control is quiet by design in the pack (-10 dB on the UI trim),
	# and it is the difference between a sheet that answers and a sheet that waits.
	button.mouse_entered.connect(func() -> void: _ui_sound("hover"))
	parent.add_child(button)
	return button


func _ui_sound(cue: String) -> void:
	## One place for the interface's own cues, so a button added later cannot forget it.
	if battle == null:
		return
	var sound: AudioDirector = battle.audio()
	if sound != null:
		sound.play(cue)


func _process(delta: float) -> void:
	if battle == null:
		return
	if _notice_timer > 0.0:
		_notice_timer -= delta
	if _gold_flash_timer > 0.0:
		_gold_flash_timer = maxf(0.0, _gold_flash_timer - delta)
	if _accent_flash_timer > 0.0:
		_accent_flash_timer = maxf(0.0, _accent_flash_timer - delta)
	if _era_cue_timer > 0.0 and not _era_cue_warning:
		_era_cue_timer -= delta
		if _era_cue_timer <= 0.0:
			_era_cue.visible = false
			_era_cue.modulate.a = 1.0
			_era_cue_warning = false
			_dismiss_first_run_hint()
	if _era_banner_timer > 0.0:
		_era_banner_timer -= delta
		_tick_era_banner(delta)
		if _era_banner_timer <= 0.0:
			_era_banner.visible = false
			_era_banner.scale = Vector2.ONE
			if _era_banner_icon != null:
				_era_banner_icon.modulate = Color.WHITE
			_era_banner_timer = 0.0
	if _era_warning_timer > 0.0:
		_era_warning_timer -= delta
		if _era_warning_timer <= 0.0:
			_era_warning.visible = false
			_era_warning_timer = 0.0
	# The announcement is the one moment the interface moves unasked: a slow pulse while the
	# band is up, stilled under reduced motion like every other pulse in the HUD (issue #17).
	if _era_cue != null and _era_cue.visible:
		var pulse := 1.0 if battle.reduced_motion \
			else lerpf(0.82, 1.0, 0.5 + 0.5 * sin(float(Time.get_ticks_msec()) * 0.008))
		_era_cue.modulate.a = pulse
	_refresh()
	_handle_keys()


func _input(event: InputEvent) -> void:
	# Space and Enter are polled below. Keep Godot's ui_accept from also pressing a focused button.
	if event is InputEventKey and battle != null and not battle.ended \
			and event.keycode in [KEY_SPACE, KEY_ENTER, KEY_KP_ENTER]:
		get_viewport().set_input_as_handled()


func _handle_keys() -> void:
	if _sell_mode_open:
		if _just_pressed("escape", KEY_ESCAPE):
			handle_key_code(KEY_ESCAPE)
			return
		if _just_pressed("sell", Shortcuts.BINDINGS["sell"]):
			handle_key_code(Shortcuts.BINDINGS["sell"])
			return
		for slot in range(3):
			var action := "train_%d" % (slot + 1)
			if _just_pressed(action, Shortcuts.BINDINGS[action]):
				handle_key_code(Shortcuts.BINDINGS[action])
				return
		return
	# One canonical map owns both polling and dispatch: a key cannot answer to two actions.
	for action in Shortcuts.BINDINGS:
		var code: int = Shortcuts.BINDINGS[action]
		if _just_pressed(action, code):
			handle_key_code(code)
			return


func handle_key_code(code: int) -> bool:
	if battle == null:
		return false
	_dismiss_first_run_hint()
	if _sell_mode_open:
		return _handle_sell_mode_key(code)
	if code == KEY_ESCAPE and battle.ended:
		_to_menu()
		return true
	if code == Shortcuts.BINDINGS["pause"]:
		battle.toggle_pause()
		_ui_sound("click" if battle.paused else "back")
		return true
	if code == Shortcuts.BINDINGS["advance"]:
		_advance_era()
		return true
	if code == Shortcuts.BINDINGS["speed_down"]:
		_adjust_speed(-1)
		return true
	if code == Shortcuts.BINDINGS["speed_up"]:
		_adjust_speed(1)
		return true
	if code == Shortcuts.BINDINGS["reinforce"]:
		_upgrade_base()
		return true
	if code == Shortcuts.BINDINGS["effects"]:
		_toggle_effects()
		return true
	if code == Shortcuts.BINDINGS["fullscreen"]:
		_toggle_fullscreen()
		return true
	if code == Shortcuts.BINDINGS["sell"]:
		_sell_turret()
		return true
	# Cards print the same 1-4 / Q-W-T declarations used by recruitment data. The map
	# fixes those keys; checking the live cards catches a data/help drift rather than
	# silently assigning a different action to a printed key.
	for slot in range(4):
		if code == Shortcuts.BINDINGS["train_%d" % (slot + 1)]:
			if slot < _cards.size():
				_train(_cards[slot].unit_id)
			return true
	for slot in range(3):
		if code == Shortcuts.BINDINGS["turret_%d" % (slot + 1)]:
			_buy_turret(slot)
			return true
	return false


func _handle_sell_mode_key(code: int) -> bool:
	if code == KEY_ESCAPE or code == Shortcuts.BINDINGS["sell"]:
		_close_sell_mode()
		return true
	for slot in range(3):
		if code == Shortcuts.BINDINGS["train_%d" % (slot + 1)]:
			_sell_slot(slot)
			return true
	return true


var _key_state: Dictionary = {}


func _just_pressed(name: String, code: int) -> bool:
	## True on the frame the key goes down, so holding a key trains one unit and not a stream
	## of them.
	var down := Input.is_key_pressed(code)
	var was := bool(_key_state.get(name, false))
	_key_state[name] = down
	return down and not was


## The cards on the bar, in roster order. The smoke suite reads them to hold every era's
## roster to REQ-I03 without re-deriving the bar in the checker.
func roster_cards() -> Array:
	return _cards


## The turret choice buttons on the bar, in the current era's declared order. The
## era-roster regression suite reads them the way it reads the unit cards, so the bar
## itself is held to "exactly three choices of this era" (issue #170).
func turret_buttons() -> Array:
	return _turret_buttons


func _rebuild_turrets() -> void:
	## One direct-buy button per turret choice of the player's current era (issue #170).
	## Rebuilt with the roster on an era change, so after an advance the buttons offer
	## only the new era's turrets while the ones already standing stay standing.
	if _turret_row == null:
		return
	for child in _turret_row.get_children():
		_turret_row.remove_child(child)
		child.queue_free()
	_turret_buttons.clear()
	_turret_button = null
	var choices := battle.data.turrets_for_era(battle.era_index(Battle.SIDE_PLAYER))
	for slot in range(choices.size()):
		var row: Dictionary = choices[slot]
		var turret_id := String(row.get("id", ""))
		var shortcut := battle.data.turret_shortcut_for_slot(slot)
		var chosen: int = slot
		var button := _button(_turret_row, "", func() -> void: _buy_turret(chosen))
		button.name = "TurretChoice_%s" % turret_id
		button.custom_minimum_size = Vector2(104, RosterCard.TOUCH_CARD_HEIGHT) if touch_ui() else Vector2(150, RosterCard.CARD_HEIGHT)
		RosterCard.apply_badges(button, shortcut, int(row.get("cost", 0)), touch_ui())
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		button.clip_text = true
		button.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		button.focus_mode = Control.FOCUS_NONE
		button.set_meta("turret_id", turret_id)
		button.set_meta("choice_index", slot)
		button.set_meta("shortcut", shortcut)
		var base_tip := ("%s - %d gold. %s Mounts on your base tower and fires on the "
			+ "nearest enemy in range. Key %s.") % [
				String(row.get("name", turret_id)), int(row.get("cost", 0)),
				String(row.get("blurb", "")), shortcut]
		button.set_meta("tooltip_base", base_tip)
		button.tooltip_text = base_tip
		_turret_buttons.append(button)
		if slot == 0:
			_turret_button = button
	_refresh_turret_buttons()


func _refresh_turret_buttons() -> void:
	## What the battle says about each turret purchase right now, from can_buy_turret():
	## a choice that cannot be bought is disabled and its tooltip carries the battle's
	## own reason, the turret twin of a greyed unit card.
	for slot in range(_turret_buttons.size()):
		var button: Button = _turret_buttons[slot]
		if button == null or not is_instance_valid(button):
			continue
		var check := battle.can_buy_turret(Battle.SIDE_PLAYER, slot)
		var ok := bool(check["ok"])
		button.disabled = not ok
		var tip := String(button.get_meta("tooltip_base", button.tooltip_text))
		if not ok:
			tip += "\nUnavailable: %s - %s" % [String(check["reason"]),
				RosterCard.explain_reason(String(check["reason"]))]
		if button.tooltip_text != tip:
			button.tooltip_text = tip


## The simulation refuses every purchase while it is paused (REQ-H01), so the HUD does not
## send the command at all: a click on a frozen battlefield says why instead of spending
## supplies into a clock that is not running.
func _blocked_by_pause() -> bool:
	if not battle.paused:
		return false
	_notice.text = "Paused — press Esc to resume before spending."
	_notice_timer = 2.5
	return true


func _train(unit_id: String) -> void:
	if _blocked_by_pause():
		return
	# A queued order answers at once (issue #17): the recruit sound only plays when the body
	# arrives at the field, so a click that spends gold without any reply reads as ignored.
	if battle.train_unit(Battle.SIDE_PLAYER, unit_id):
		var row := battle.data.unit(unit_id)
		var role := battle.data.role_label(battle.data.unit_role(unit_id))
		_notice.text = "Queued: %s (%s)" % [String(row.get("name", unit_id)), role]
		_notice_timer = 2.0
		_ui_sound("confirm")


## A display setting, and only a display setting: the simulation draws nothing from the
## effects' generator, so turning the effects off cannot change the match (REQ-H01). It
## covers the contact effects and the damage numbers together, because they are the same
## kind of thing to a player: what a hit looks like (REQ-I02).
func _toggle_effects() -> void:
	battle.show_effects = not battle.show_effects
	_notice.text = "Effects %s." % ("on" if battle.show_effects else "off")
	_notice_timer = 2.0
	_refresh_pause_buttons()
	_persist_preferences()


func _advance_era() -> void:
	if _blocked_by_pause() or _accent_flash_timer > 0.0:
		return
	var now := Time.get_ticks_msec()
	if now >= _era_unlock_ms and battle.advance_era(Battle.SIDE_PLAYER):
		_era_unlock_ms = now + REPEAT_GUARD_MS


func _buy_turret(choice: int = 0) -> void:
	if _blocked_by_pause():
		return
	var now := Time.get_ticks_msec()
	if now >= _turret_unlock_ms and battle.buy_turret(Battle.SIDE_PLAYER, choice):
		_turret_unlock_ms = now + REPEAT_GUARD_MS


func sell_mode_open() -> bool:
	return _sell_mode_open


func sell_mode_entries() -> Array:
	return _sell_mode_buttons


func highlighted_turret() -> Battle.Fighter:
	return _sell_mode_highlight


func set_language(code: String) -> void:
	HudText.set_language(code)
	if _sell_mode != null:
		_sell_mode.get_node("SellModePanel/Column/Title").text = HudText.t("sell.title")
		_sell_mode.get_node("SellModePanel/Column/Rule").text = HudText.t("sell.rule")
		_sell_mode.get_node("SellModePanel/Column/Choose").text = HudText.t("sell.choose")
		_sell_mode.get_node("SellModePanel/Column/CancelButton").text = HudText.t("sell.cancel")
	if _sell_mode_open:
		_rebuild_sell_entries()
	_refresh()


func _sell_turret() -> void:
	if _sell_mode_open:
		_close_sell_mode()
	else:
		_open_sell_mode()


func _open_sell_mode() -> void:
	if _blocked_by_pause():
		return
	if battle.ended:
		_notice.text = "The match is over."
		_notice_timer = 2.0
		return
	var turrets := battle.turrets_of(Battle.SIDE_PLAYER)
	if turrets.is_empty():
		_notice.text = HudText.t_or("sell.no_turret", SELL_NO_TURRET)
		_notice_timer = 2.0
		return
	_sell_mode_open = true
	_sell_mode_resume_processing = battle.is_processing()
	battle.set_process(false)
	_sell_mode.visible = true
	_rebuild_sell_entries()
	if not _sell_mode_buttons.is_empty():
		_sell_mode_buttons[0].grab_focus()
	_ui_sound("click")


func _close_sell_mode() -> void:
	if not _sell_mode_open:
		return
	_sell_mode_open = false
	_sell_mode.visible = false
	battle.set_process(_sell_mode_resume_processing)
	_set_sell_highlight(null)
	_ui_sound("back")


func _sell_slot(slot: int) -> void:
	for button in _sell_mode_buttons:
		if int(button.get_meta("slot", -1)) == slot:
			_sell_entry(button)
			return


func _sell_entry(button: Button) -> void:
	var turret := button.get_meta("turret", null) as Battle.Fighter
	if turret == null:
		return
	var quote := battle.turret_sell_quote(Battle.SIDE_PLAYER, turret)
	if not bool(quote["ok"]):
		_notice.text = String(quote["reason"])
		_notice_timer = 2.0
		return
	var credited := float(quote["credited"])
	if battle.sell_turret(Battle.SIDE_PLAYER, turret):
		var row: Dictionary = battle.data.structures.get(turret.unit_id, {})
		_notice.text = HudText.t("sell.sold", {
			"name": String(row.get("name", turret.unit_id)), "gold": credited})
		_notice_timer = 2.0
		_close_sell_mode()
		_refresh()


func _set_sell_highlight(turret: Battle.Fighter) -> void:
	if _sell_mode_highlight == turret:
		return
	if _sell_mode_highlight != null and _sell_mode_highlight.sell_highlight != null \
			and is_instance_valid(_sell_mode_highlight.sell_highlight):
		_sell_mode_highlight.sell_highlight.visible = false
	_sell_mode_highlight = turret
	if turret != null and turret.sell_highlight != null \
			and is_instance_valid(turret.sell_highlight):
		turret.sell_highlight.visible = true


func _rebuild_sell_entries() -> void:
	for child in _sell_mode_list.get_children():
		_sell_mode_list.remove_child(child)
		child.queue_free()
	_sell_mode_buttons.clear()
	var turrets := battle.turrets_of(Battle.SIDE_PLAYER)
	turrets.sort_custom(func(a: Battle.Fighter, b: Battle.Fighter) -> bool: return a.slot < b.slot)
	for turret in turrets:
		var button := Button.new()
		button.name = "SellEntry%d" % (turret.slot + 1)
		button.custom_minimum_size = Vector2(0, 82)
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		button.alignment = HORIZONTAL_ALIGNMENT_LEFT
		button.add_theme_font_size_override("font_size", 16)
		button.icon = _sell_turret_icon(turret)
		button.expand_icon = true
		button.add_theme_constant_override("icon_max_width", 52)
		button.set_meta("turret", turret)
		button.set_meta("slot", turret.slot)
		button.pressed.connect(_sell_entry.bind(button))
		button.mouse_entered.connect(_set_sell_highlight.bind(turret))
		button.mouse_exited.connect(_clear_sell_highlight.bind(turret))
		button.focus_entered.connect(_set_sell_highlight.bind(turret))
		button.focus_exited.connect(_clear_sell_highlight.bind(turret))
		_sell_mode_list.add_child(button)
		_sell_mode_buttons.append(button)
	_refresh_sell_mode()


func _refresh_sell_mode() -> void:
	if not _sell_mode_open:
		return
	var turrets := battle.turrets_of(Battle.SIDE_PLAYER)
	turrets.sort_custom(func(a: Battle.Fighter, b: Battle.Fighter) -> bool: return a.slot < b.slot)
	if turrets.is_empty():
		_close_sell_mode()
		return
	if _sell_mode_highlight != null and not turrets.has(_sell_mode_highlight):
		_set_sell_highlight(null)
	var changed := turrets.size() != _sell_mode_buttons.size()
	if not changed:
		for index in range(turrets.size()):
			if _sell_mode_buttons[index].get_meta("turret", null) != turrets[index]:
				changed = true
				break
	if changed:
		_rebuild_sell_entries()
		return
	for button in _sell_mode_buttons:
		var turret := button.get_meta("turret", null) as Battle.Fighter
		button.text = _sell_entry_text(turret)


func _clear_sell_highlight(turret: Battle.Fighter) -> void:
	if _sell_mode_highlight == turret:
		_set_sell_highlight(null)


func _sell_entry_text(turret: Battle.Fighter) -> String:
	var row: Dictionary = battle.data.structures.get(turret.unit_id, {})
	var era_index := int(row.get("era_index", -1))
	var era: Dictionary = battle.data.era(era_index) if era_index >= 0 else {}
	var quote := battle.turret_sell_quote(Battle.SIDE_PLAYER, turret)
	var refund := HudText.t("sell.refund", {"gold": float(quote["credited"])})
	if float(quote["credited"]) < float(quote["refund"]):
		refund += " (%s)" % HudText.t("sell.capped")
	return "[%d] %s\n%s · %s\n%s" % [turret.slot + 1,
		String(row.get("name", turret.unit_id)), String(era.get("name", "")),
		HudText.t("sell.slot", {"slot": turret.slot + 1}), refund]


func _sell_turret_icon(turret: Battle.Fighter) -> Texture2D:
	var row: Dictionary = battle.data.structures.get(turret.unit_id, {})
	var art_era := String(row.get("art_era", ""))
	var path := "res://assets/structures/turret_%s.png" % art_era
	if art_era != "" and ResourceLoader.exists(path):
		return load(path) as Texture2D
	return null


func _upgrade_base() -> void:
	if _blocked_by_pause():
		return
	battle.upgrade_base(Battle.SIDE_PLAYER)


func _refresh() -> void:
	var snap := battle.snapshot()
	_refresh_speed_controls()
	var player: Dictionary = snap["sides"]["player"]
	var enemy: Dictionary = snap["sides"]["enemy"]
	# The experience reads as a fraction only while there is a next era to spend it on: at the
	# final era "1039/max" was a number with a word where a number belonged.
	var needed := _xp_needed()
	var xp := "XP %d" % int(player["experience"]) if needed == "" \
		else "XP %d/%s" % [int(player["experience"]), needed]
	var era_label := "%s %d/%d" % [player["era_name"], int(player["era"]) + 1,
		battle.data.era_count()]
	_player_info.text = ("YOU  %s   GOLD %d   %s   BASE %d/%d" % [
		era_label, int(player["supplies"]), xp, int(player["base_health"]),
		int(player["base_max_health"])]) if touch_ui() else \
		"YOU  %s    GOLD %d    %s    ARMY %d/%d    BASE %d/%d" % [
		era_label, int(player["supplies"]), xp, battle.population(Battle.SIDE_PLAYER),
		battle.population_cap(), int(player["base_health"]),
		int(player["base_max_health"])]
	_player_info.add_theme_color_override("font_color",
		BLUE.lerp(ORANGE, 0.85) if _gold_flash_timer > 0.0 else BLUE)
	_update_era_chips(player, enemy)
	var enemy_era_label := "%s %d/%d" % [enemy["era_name"], int(enemy["era"]) + 1,
		battle.data.era_count()]
	var enemy_needed := _xp_needed(Battle.SIDE_ENEMY)
	var enemy_xp := "XP %d" % int(enemy["experience"]) if enemy_needed == "" \
		else "XP %d/%s" % [int(enemy["experience"]), enemy_needed]
	_enemy_info.text = ("ENEMY  %s   GOLD %d   %s   BASE %d/%d" % [
		enemy_era_label, int(enemy["supplies"]), enemy_xp, int(enemy["base_health"]),
		int(enemy["base_max_health"])]) if touch_ui() else \
		"ENEMY  %s    GOLD %d    %s    ARMY %d/%d    BASE %d/%d" % [
		enemy_era_label, int(enemy["supplies"]), enemy_xp, battle.population(Battle.SIDE_ENEMY),
		battle.population_cap(), int(enemy["base_health"]),
		int(enemy["base_max_health"])]
	_refresh_era_button()
	_refresh_base_button()
	var current_turrets := int(player.get("turrets", 0))
	_refresh_turret_buttons()
	_refresh_sell_mode()
	if _sell_turret_button != null:
		_sell_turret_button.disabled = current_turrets <= 0 and not _sell_mode_open
		_sell_turret_button.text = HudText.t("sell.button_open") if _sell_mode_open \
			else HudText.t("sell.button_touch" if touch_ui() else "sell.button")
		var tip := HudText.t_or("sell.tooltip", SELL_TURRET_TOOLTIP)
		_sell_turret_button.tooltip_text = tip + ("" if current_turrets > 0 else " "
			+ HudText.t_or("sell.no_turret", "No turret is mounted right now."))
	if _player_accent != null:
		_player_accent.custom_minimum_size = Vector2(
			8.0 if _accent_flash_timer > 0.0 else 4.0, 0.0)
	# The clock alone. The line used to carry "era advance needs 420 supplies" beside it, which
	# is a rule the Advance button already states and a second thing to read over the field.
	_timer.text = "%d:%02d" % [int(snap["time"]) / 60, int(snap["time"]) % 60]
	if _player_base_bar != null:
		_player_base_bar.value = 100.0 * clampf(
			float(player["base_health"]) / maxf(float(player["base_max_health"]), 0.001), 0.0, 1.0)
	if _xp_bar != null:
		# The fill is the share of the next era's XP threshold already banked; at the final
		# era there is no threshold left, so the bar rests full instead of showing a number
		# with no meaning behind it.
		var needed_xp := battle.era_advance_experience(Battle.SIDE_PLAYER)
		var xp_now := float(player["experience"])
		if needed_xp < 0.0:
			_xp_bar.value = 100.0
			_xp_bar.tooltip_text = "Final era reached - there is no further era to advance to."
		else:
			_xp_bar.value = 100.0 * clampf(xp_now / maxf(needed_xp, 0.001), 0.0, 1.0)
			var next_era_name := String(battle.data.era(battle.era_index(Battle.SIDE_PLAYER)
				+ 1).get("name", "the next era"))
			_xp_bar.tooltip_text = ("Experience toward %s: %d/%d XP. The era advance costs "
				+ "experience only, not gold - press R or click the era button when the bar "
				+ "is full.") % [next_era_name, int(xp_now), int(needed_xp)]
	if _enemy_base_bar != null:
		_enemy_base_bar.value = 100.0 * clampf(
			float(enemy["base_health"]) / maxf(float(enemy["base_max_health"]), 0.001), 0.0, 1.0)
	if _enemy_xp_bar != null:
		var enemy_needed_xp := battle.era_advance_experience(Battle.SIDE_ENEMY)
		var enemy_xp_now := float(enemy["experience"])
		if enemy_needed_xp < 0.0:
			_enemy_xp_bar.value = 100.0
			_enemy_xp_bar.tooltip_text = "Enemy is in the final era."
		else:
			_enemy_xp_bar.value = 100.0 * clampf(
				enemy_xp_now / maxf(enemy_needed_xp, 0.001), 0.0, 1.0)
			_enemy_xp_bar.tooltip_text = "Enemy experience toward the next era: %d/%d XP." % [
				int(enemy_xp_now), int(enemy_needed_xp)]
	if _pause_sheet != null:
		var modal_pause: bool = snap["paused"] and not _end_panel.visible
		_pause_sheet.visible = modal_pause
		_pause_backdrop.visible = modal_pause
		_event_log.visible = not modal_pause and not _end_panel.visible
		_era_cue.visible = ((not modal_pause or _era_cue_warning)
			and not _end_panel.visible
			and (_era_cue_timer > 0.0 or _first_run_hint_active))
		# The opaque sheet crosses the top strip at 720p. Dimming alone would leave
		# half a status line at its edge, so the top clusters are removed in pause.
		_status_strip.visible = not modal_pause
		_overview.visible = not modal_pause
		_corner.visible = not modal_pause
		_pause_button.text = "Resume" if snap["paused"] else "Pause"
	if snap["paused"]:
		_timer.text += "  PAUSED"
	_place_corner()
	# The plate first, then the bar: the cards are built into the era's frame, so a new era
	# never shows a bar of cards in the previous era's colour for a frame.
	if battle.era_index(Battle.SIDE_PLAYER) != _roster_era:
		_apply_era_theme()
		_rebuild_roster()
	_apply_era_theme()
	_refresh_cards()
	# The queue rows come from the snapshot `_refresh` already built above.
	_refresh_queue_slots(player.get("queue", []))
	_refresh_special()
	_maybe_warn_attrition()
	_show_focus_hint()


func _maybe_warn_attrition() -> void:
	## From `match.attrition.starts_after_seconds` both bases crumble on their own. A player
	## who has never seen it reads that as the base being attacked, so the HUD says once,
	## in words, what the clock is now doing (issue #17).
	if _attrition_warned or battle.ended:
		return
	var cfg: Dictionary = battle.data.balance.get("match", {}).get("attrition", {})
	var starts_after := float(cfg.get("starts_after_seconds", 0.0))
	var rate := float(cfg.get("base_decay_fraction_per_second", 0.0))
	if rate <= 0.0 or starts_after <= 0.0:
		return
	if battle.match_time < starts_after:
		return
	_attrition_warned = true
	_notice.text = ("ATTRITION: both bases are crumbling on their own — push now and "
		+ "destroy the enemy base.")
	_notice_timer = 5.0


func _xp_needed(side: int = Battle.SIDE_PLAYER) -> String:
	## Empty at the final era, where there is no threshold left to name.
	var needed := battle.era_advance_experience(side)
	if needed < 0.0:
		return ""
	return str(int(needed))


func _refresh_base_button() -> void:
	## The label and tooltip quote the battle's own preview, while the disabled state follows
	## can_upgrade_base(); the HUD never re-derives affordability or the health formula.
	if _base_button == null:
		return
	var preview := battle.base_upgrade_preview(Battle.SIDE_PLAYER)
	var check := battle.can_upgrade_base(Battle.SIDE_PLAYER)
	var ok := bool(check["ok"])
	var key := "" if touch_ui() else " [B]"
	var face := "Reinforce%s\n%dg · Lv %d" % [key, int(round(float(preview["cost"]))),
		int(preview["level"])]
	var reason := String(check["reason"])
	if not ok:
		var short_reason := reason.to_upper()
		if reason == "not enough supplies":
			short_reason = "NEED %dg" % ceili(float(preview["cost"])
				- battle.supplies(Battle.SIDE_PLAYER))
		face += "\n" + short_reason
	_base_button.text = face
	_base_button.disabled = not ok
	_base_button.tooltip_text = ("Next level: Lv %d\nCost: %d gold\nMax HP gain: +%d\nHeal: +%d" % [
		int(preview["next_level"]), int(round(float(preview["cost"]))),
		int(round(float(preview["max_health_gain"]))), int(round(float(preview["heal"])))])
	if not ok:
		_base_button.tooltip_text += "\nUnavailable: %s — %s" % [reason,
			RosterCard.explain_reason(reason)]


func _refresh_era_button() -> void:
	## The button itself answers "can I advance and how close am I", so the state is on the
	## control and not only in a tooltip: disabled with the XP shortfall on its face while
	## the threshold is unmet, enabled and marked READY once it is met, and disabled and
	## marked MAX at the final era. The verdict comes from the battle's own
	## can_advance_era() and the price from era_advance_experience() - experience alone,
	## PR #29's XP-only advance - so the HUD reads the rule and never re-decides it.
	if _era_button == null:
		return
	var needed := battle.era_advance_experience(Battle.SIDE_PLAYER)
	# The button wears the same symbol language as the banner and the chips
	# (issue #235): the next era it would buy, or the final era's symbol at MAX.
	_era_button.icon = EraSym.texture(battle.era_index(Battle.SIDE_PLAYER)
		+ (0 if needed < 0.0 else 1))
	if needed < 0.0:
		_era_button.text = "Era MAX"
		_era_button.disabled = true
		_era_button.tooltip_text = ("You are in the final era; there is no further era to "
			+ "advance to.")
		return
	var next := battle.data.era(battle.era_index(Battle.SIDE_PLAYER) + 1)
	var next_name := String(next.get("name", "the next era"))
	_era_button.tooltip_text = ("Advance to %s at %d experience. Experience comes from "
		+ "fighting and trickles in over time, so the bank is not touched. Unlocks that era's units and turrets, "
		+ "clears earlier-era units on the field (both sides) and refunds their queued "
		+ "orders, and raises your base health pool. Built turrets stay standing. "
		+ "Key Enter.") % [next_name, int(needed)]
	var check := battle.can_advance_era(Battle.SIDE_PLAYER)
	var xp := int(battle.experience(Battle.SIDE_PLAYER))
	# The face says how close the experience is; the enabled state follows the battle's
	# verdict, so a paused or ended match greys a READY button instead of relabelling it.
	if xp >= int(needed):
		_era_button.text = "Advance READY" if touch_ui() else "Advance [Enter] READY"
	else:
		_era_button.text = ("Era %d/%d XP" % [xp, int(needed)]) if touch_ui() else "Era [Enter] %d/%d XP" % [xp, int(needed)]
	_era_button.disabled = not bool(check["ok"])


func _rebuild_roster() -> void:
	## One card per unlocked unit, in the order the roster sells them. Everything the card
	## prints is data: the name and the cost from units.json, the role and its glyph from
	## balance.json's recruitment section, the shortcut from the declaration there so no two
	## cards on the bar share a key (REQ-I03).
	_roster_era = battle.era_index(Battle.SIDE_PLAYER)
	_focused_card = null
	_hovered_card = null
	for child in _roster_row.get_children():
		_roster_row.remove_child(child)
		child.queue_free()
	_cards.clear()
	var section: Dictionary = battle.data.recruitment()
	var roster := battle.data.roster(_roster_era)
	# One row, always: the crunch 2026-12-16 era's four cards fit across the bar without
	# wrapping, without scrolling and without clipping a card at the panel edge
	# (BETA_DECISIONS, "Pixel HUD & Cards"). The width is the bar's divided by the roster,
	# capped so the cards do not stretch into banners.
	var columns: int = clampi(roster.size(), 1, ROSTER_MAX_COLUMNS)
	var rows: int = int(ceil(float(roster.size()) / float(maxi(columns, 1))))
	# Unit cards fill the left half of the full-width bar; turret cards fill the right.
	var card_width: float = 168.0 if touch_ui() else minf(ROSTER_CARD_WIDTH_MAX,
		(minf(ROSTER_WIDTH, _viewport_size().x * 0.5) * 0.5
			- float(columns - 1) * float(ROSTER_GAP)) / float(maxi(columns, 1)))
	_roster_row.columns = columns
	var card_height: float = _card_height(false)
	_roster_scroll.custom_minimum_size = Vector2(0, float(rows) * card_height
		+ float(rows - 1) * 2.0)
	var slot := 0
	for unit_id in roster:
		var row := battle.data.unit(unit_id)
		var role_id := battle.data.unit_role(unit_id)
		var card := RosterCard.new()
		card.custom_minimum_size = Vector2(card_width, 0)
		card.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		card.setup(row, battle.data.shortcut_for_slot(slot), role_id,
			battle.data.role_glyph(role_id), battle.data.role_label(role_id), touch_ui())
		card.set_era(_theme_era)
		var chosen: String = unit_id
		card.button.pressed.connect(func() -> void: _train(chosen))
		card.button.focus_entered.connect(func() -> void: _set_focused_card(card))
		card.button.focus_exited.connect(func() -> void: _clear_focused_card(card))
		card.button.mouse_entered.connect(func() -> void: _set_hovered_card(card))
		card.button.mouse_exited.connect(func() -> void: _clear_hovered_card(card))
		_roster_row.add_child(card)
		_cards.append(card)
		slot += 1
	_refresh_cards()
	# The turret choices are part of the same era offer, so they are rebuilt on the same
	# era change: after an advance the bar shows the new era's units and turrets together.
	_rebuild_turrets()


func _card_height(_compact: bool) -> float:
	## The height one row of cards takes. A card is one shape now - a face and a price - so the
	## row is as tall as a card and not as tall as the longest sentence a card used to print.
	return RosterCard.TOUCH_CARD_HEIGHT if touch_ui() else RosterCard.CARD_HEIGHT


func _set_focused_card(card: RosterCard) -> void:
	_focused_card = card
	_show_focus_hint()


func _clear_focused_card(card: RosterCard) -> void:
	if _focused_card == card:
		_focused_card = null
		_show_focus_hint()


func _set_hovered_card(card: RosterCard) -> void:
	_hovered_card = card
	_show_focus_hint()


func _clear_hovered_card(card: RosterCard) -> void:
	if _hovered_card == card:
		_hovered_card = null
		_show_focus_hint()


func _active_card() -> RosterCard:
	## The card a player is asking about: the one under the pointer if there is one, else the
	## one holding keyboard focus. Mouse and keyboard therefore explain a unit the same way.
	if is_instance_valid(_hovered_card):
		return _hovered_card
	if is_instance_valid(_focused_card) and _focused_card.button.has_focus():
		return _focused_card
	return null


func _show_focus_hint() -> void:
	# The card the hint describes is marked on its face (issue #17): one card carries the
	# era accent's ring, so the words in the status line and the picture on the bar agree.
	# This runs even while a notice owns the status line, so the ring follows the pointer
	# immediately instead of waiting out a "Queued:" message.
	var card := _active_card()
	var can_describe := not battle.paused and not _end_panel.visible and is_instance_valid(card)
	for c in _cards:
		c.set_active(can_describe and c == card)
	if _notice == null or _notice_timer > 0.0:
		return
	var hint := ""
	if can_describe:
		var detail := card.button.tooltip_text.replace("\n", "  ")
		# The role reads as the word a player knows (Melee, Ranged, Heavy - the spec's
		# vocabulary, issue #24), with the data key beside it; the card tooltip names both too.
		hint = "%s  |  %s (%s)  |  %s" % [card.button.text, card.role_label, card.role_id, detail]
	if _notice.text != hint:
		_notice.text = hint


func _refresh_cards() -> void:
	## What the battle says about each purchase right now. The reason is the battle's own
	## wording from can_train(), so a card can never explain a refusal the rules do not make.
	var ready_text := String(battle.data.recruitment().get("available_text", "ready"))
	for card in _cards:
		var check := battle.can_train(Battle.SIDE_PLAYER, card.unit_id)
		card.set_reason(String(check["reason"]), ready_text, battle.supplies(Battle.SIDE_PLAYER),
			battle.population(Battle.SIDE_PLAYER) + battle.queued_population(Battle.SIDE_PLAYER),
			battle.population_cap())


func _on_refused(_side: int, reason: String) -> void:
	## The status line keeps the battle's own reason key and adds what it means in plain words,
	## so a first refusal teaches the rule instead of naming a rule key (issue #17).
	if reason == "queue full":
		_notice.text = (
			"Refused: queue full (%d/%d) — click a queue slot to cancel and refund."
			% [_queue_slots.size(), _queue_slots.size()])
	else:
		_notice.text = "Refused: %s — %s" % [reason, RosterCard.explain_reason(reason)]
	if reason == "not enough supplies":
		_gold_flash_timer = 0.45
	_notice_timer = 2.5
	var sound: AudioDirector = battle.audio()
	if sound != null:
		sound.play("denied", 0.0)


func _on_base_upgraded(side: int, max_health_gain: float, heal: float) -> void:
	if side != Battle.SIDE_PLAYER:
		return
	_notice.text = "Base reinforced: +%d max HP, +%d healed." % [
		int(round(max_health_gain)), int(round(heal))]
	_notice_timer = 2.0
	_ui_sound("confirm")
	_refresh()


func _on_era_advanced(side: int, era_index: int) -> void:
	## The era that was reached, celebrated (issue #235, REQ-I04). The player's own
	## advance raises the big centred banner — era number and name, large symbol,
	## scale-in and glow, never blocking input — while an enemy advance raises only
	## the smaller triangle warning. The 20 px cue band now carries just the
	## first-run hint and incoming-special warnings. The blurb stays in the data and
	## off the field: four lines of text over the lane is what this replaced.
	var era := battle.data.era(era_index)
	if era.is_empty():
		return
	var era_title := String(era.get("name", "next era")).to_upper()
	if side == Battle.SIDE_PLAYER:
		_accent_flash_timer = 0.6
	_era_cue_warning = false
	_first_run_hint_active = false
	_era_cue.visible = false
	_era_cue_timer = 0.0
	# The cue wears the plate of the era it announces, so the announcement is also the moment
	# the interface changes.
	_theme_era = ""
	_apply_era_theme()
	if side == Battle.SIDE_PLAYER and _roster_row != null:
		# The new era's units and turrets are trainable from this instant (issue #170), so
		# the bar is rebuilt now rather than on the next refresh frame: a card from the
		# previous era must never outlive the advance that retired it.
		_rebuild_roster()
	if side == Battle.SIDE_PLAYER:
		_show_era_banner(era_index)
	else:
		_show_era_warning(era_index)
	# The same moment in the event log, so a player who looked away from the banner still
	# has the era on record. The sound cue is not played here: the battle's _spawn_era_change()
	# already plays the "era" cue - a second call this close would be swallowed by the cue's
	# 500 ms cooldown and would double-trigger the legacy fallback.
	var log_line := "Era reached: %s" % String(era.get("name", era_title))
	if side != Battle.SIDE_PLAYER:
		log_line = "Enemy era reached: %s" % String(era.get("name", era_title))
	_log_event(log_line)


func _on_special_telegraphed(side: int, special_id: String, _positions: Array) -> void:
	if side != Battle.SIDE_ENEMY:
		return
	var row := battle.data.special(special_id)
	var special_name := String(row.get("name", special_id)).to_upper()
	_era_cue_warning = true
	_first_run_hint_active = false
	var warn_box := Pixel.band("", ORANGE)
	if _era_cue != null and warn_box != null:
		_era_cue.add_theme_stylebox_override("panel", warn_box)
	_era_cue_label.text = "INCOMING ENEMY SPECIAL: %s" % special_name
	_era_cue.visible = true
	# The warning stays up for the whole build-up and descent (issue #237): it comes down
	# when the impact lands the damage, not after a fixed beat that left the last seconds
	# of the descent unannounced.
	_era_cue_timer = float(battle.special_cinematic_timing(side).get("impact_at", 4.0))


func _on_special_fired(side: int, _special_id: String) -> void:
	if side != Battle.SIDE_ENEMY or not _era_cue_warning:
		return
	_era_cue_warning = false
	_era_cue_timer = 0.0
	_era_cue.visible = false
	_era_cue.modulate.a = 1.0


func _on_match_ended(result: String) -> void:
	_close_sell_mode()
	_end_panel.visible = true
	var snap := battle.snapshot()
	var player: Dictionary = snap["sides"]["player"]
	var enemy: Dictionary = snap["sides"]["enemy"]
	# A match can also be decided at the time limit by the larger health share with both
	# bases standing, so the panel names a fall only when a base actually fell.
	var wording := {
		"victory": ("VICTORY — the enemy base has fallen."
			if float(enemy.get("base_health", 1.0)) <= 0.0
			else "VICTORY — your base had the larger health share at the time limit."),
		"defeat": ("DEFEAT — your base has fallen."
			if float(player.get("base_health", 1.0)) <= 0.0
			else "DEFEAT — the enemy base had the larger health share at the time limit."),
		"draw": "DRAW — time ran out with both bases standing.",
	}
	_end_label.text = String(wording.get(result, result))
	var seconds := int(snap["time"])
	var tier_name := String(battle.difficulty().get("name", battle.difficulty_id))
	_end_summary.text = (
		"Match time %d:%02d\n"
		+ "Era reached: %s (era %d of %d)\n"
		+ "Difficulty: %s\n"
		+ "Units killed: %d\n"
		+ "Units trained: %d"
	) % [
		seconds / 60, seconds % 60,
		String(player["era_name"]), int(player["era"]) + 1, battle.data.era_count(),
		tier_name,
		int(player.get("kills", 0)),
		int(player.get("trained", 0)),
	]


func _to_menu() -> void:
	get_tree().change_scene_to_file("res://scenes/main_menu.tscn")
