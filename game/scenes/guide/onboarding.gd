extends Control

## First-battle briefing (player-experience lane): an optional, skippable, replayable
## walk through the actual rules of a match, one short step at a time.
##
## Each step is a title, two or three sentences, an optional "Tell me more" and an
## illustration built from the real game: the real battlefield plates and structures, the
## real unit portraits, the real recruitment cards (`RosterCard`) and numbers read from
## game/data through `GuideCatalog`. Nothing here simulates a battle; the last step hands over
## to the guided practice, which is the real battle with a coach on top.
##
## Keyboard: Enter / Space press the focused button (Next is focused on every step), Page
## Down / Page Up step forward and back, the recruitment step's cards answer their own keys,
## Escape skips the briefing.

signal closed

const GuideCatalog := preload("res://scripts/guide/guide_catalog.gd")
const GuideText := preload("res://scripts/guide/guide_text.gd")
const GuideUI := preload("res://scripts/guide/guide_ui.gd")
const GuideMastery := preload("res://scripts/guide/guide_mastery.gd")
const ART := preload("res://scripts/art_library.gd")
const CONTENT := "res://data/guide/guide_content.json"
const MENU_SCENE := "res://scenes/main_menu.tscn"
const GUIDE_SCENE := "res://scenes/guide/field_guide.tscn"
const PRACTICE_SCENE := "res://scenes/guide/practice.tscn"
# Battle controls only: R advances the era during a match (restart lives on the
# result screen's button), so the chart must not list R twice with two meanings.
const KEYS := ["R", "Q", "E", "B", "Space", "V", "Esc"]
const ACTIONS := [
	"ctl.advance", "ctl.q", "ctl.e", "ctl.b", "ctl.space", "ctl.v", "ctl.esc",
]

## Where Skip and "Back to main menu" lead when the briefing is its own scene.
static var return_scene: String = MENU_SCENE
## The step to open on, used when the field guide sends the player back to the last step.
static var resume_step: int = -1

var embedded: bool = false
var catalog: RefCounted
var facts: Dictionary = {}
var step: int = 0
var show_more: bool = false

var _steps: Array = []
var _frame: Control = null
var _next: Button = null
var _demo_supplies: float = 0.0
var _demo_cards: Array = []
var _demo_log: Label = null
var _demo_label: Label = null
var _demo_lane: HBoxContainer = null
var _earn: float = 0.0
var _earn_label: Label = null
var _earn_bar: Control = null


static func step_ids() -> Array:
	if not FileAccess.file_exists(CONTENT):
		return []
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(CONTENT))
	if typeof(parsed) != TYPE_DICTIONARY:
		return []
	return parsed.get("onboarding", [])


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	theme = GuideUI.theme()
	GuideText.ensure_loaded()
	catalog = GuideCatalog.create()
	facts = catalog.facts() if catalog.ok() else {}
	_steps = step_ids()
	_demo_supplies = float(facts.get("starting_supplies", 0.0))
	var background := ColorRect.new()
	background.color = Color(0.05, 0.055, 0.075)
	background.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(background)
	var keyart := ART.menu_keyart()
	if keyart != null:
		var plate := TextureRect.new()
		plate.texture = keyart
		plate.set_anchors_preset(Control.PRESET_FULL_RECT)
		plate.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		plate.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		plate.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		plate.modulate = Color(0.25, 0.26, 0.32, 1.0)
		plate.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(plate)
	var start := resume_step
	resume_step = -1
	go_to(start if start >= 0 else 0)


func step_count() -> int:
	return _steps.size()


func current_id() -> String:
	return String(_steps[step]) if step >= 0 and step < _steps.size() else ""


func go_to(index: int) -> void:
	if _steps.is_empty():
		_build_failure()
		return
	step = clampi(index, 0, _steps.size() - 1)
	show_more = false
	if current_id() == "ready":
		GuideMastery.shared().record_onboarding_completed()
	_build()


func next() -> void:
	if step < _steps.size() - 1:
		go_to(step + 1)


func back() -> void:
	if step > 0:
		go_to(step - 1)


func _build_failure() -> void:
	if _frame != null:
		_frame.queue_free()
	var box := GuideUI.column(10)
	box.position = Vector2(80, 80)
	box.custom_minimum_size = Vector2(800, 0)
	add_child(box)
	_frame = box
	box.add_child(GuideUI.body(GuideText.t("data.error"), 16, GuideUI.WARN))
	var leave := GuideUI.button(GuideText.t("ob.menu"), skip, Vector2(260, 44))
	leave.name = "Skip"
	box.add_child(leave)
	if is_inside_tree():
		GuideUI.focus_later(leave)


func _build() -> void:
	if _frame != null:
		remove_child(_frame)
		_frame.queue_free()
	_demo_cards.clear()
	_earn_label = null
	_earn_bar = null
	if not catalog.ok():
		_frame = null
		_build_failure()
		return
	var id := current_id()
	var margin := MarginContainer.new()
	margin.name = "Frame"
	margin.set_anchors_preset(Control.PRESET_FULL_RECT)
	margin.add_theme_constant_override("margin_left", 48)
	margin.add_theme_constant_override("margin_right", 48)
	margin.add_theme_constant_override("margin_top", 22)
	margin.add_theme_constant_override("margin_bottom", 18)
	add_child(margin)
	_frame = margin
	var root := GuideUI.column(12)
	margin.add_child(root)

	var header := GuideUI.row(12)
	root.add_child(header)
	var titles := VBoxContainer.new()
	titles.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	titles.add_theme_constant_override("separation", 2)
	header.add_child(titles)
	titles.add_child(GuideUI.kicker(GuideText.t("ob.title")))
	var progress := GuideUI.label(GuideText.t("ob.step", {"n": step + 1, "total": _steps.size()}), 14, GuideUI.DIM)
	progress.name = "Progress"
	titles.add_child(progress)
	var dots := GuideUI.row(4)
	dots.name = "Dots"
	titles.add_child(dots)
	for i in range(_steps.size()):
		# Done, current and upcoming differ by shape as well as by colour.
		var mark := "■" if i < step else ("◆" if i == step else "□")
		dots.add_child(GuideUI.label(mark, 14, GuideUI.BLUE if i <= step else GuideUI.DIM))
	var language := GuideUI.button("%s: %s" % [GuideText.t("lang.label"), GuideText.t("lang.name." + GuideText.language)],
		_toggle_language, Vector2(0, 38))
	language.name = "Language"
	header.add_child(language)
	var skip_button := GuideUI.button(GuideText.t("ob.skip"), skip, Vector2(0, 38))
	skip_button.name = "Skip"
	header.add_child(skip_button)

	var panel := PanelContainer.new()
	panel.name = "Card"
	panel.add_theme_stylebox_override("panel", GuideUI.UI.ink_box(GuideUI.CARD_BG, GuideUI.UI.PANEL_BORDER, 2, 6))
	root.add_child(panel)
	var inner := GuideUI.row(24)
	panel.add_child(inner)
	var text := GuideUI.column(10)
	text.name = "Text"
	text.custom_minimum_size = Vector2(430, 0)
	text.size_flags_stretch_ratio = 0.8
	inner.add_child(text)
	var title := GuideUI.heading(GuideText.t("ob.%s.title" % id, facts), 34)
	title.name = "StepTitle"
	text.add_child(title)
	text.add_child(GuideUI.body(GuideText.t("ob.%s.body" % id, facts), 17))
	var more_key := "ob.%s.more" % id
	if GuideText.has_key(more_key):
		var more := GuideUI.body(GuideText.t(more_key, facts), 15, GuideUI.DIM)
		more.name = "More"
		more.visible = show_more
		var toggle := Button.new()
		toggle.name = "MoreToggle"
		toggle.text = GuideText.t("ob.less" if show_more else "ob.more")
		toggle.focus_mode = Control.FOCUS_ALL
		toggle.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
		toggle.pressed.connect(func() -> void:
			show_more = not show_more
			more.visible = show_more
			toggle.text = GuideText.t("ob.less" if show_more else "ob.more"))
		text.add_child(toggle)
		text.add_child(more)
	var art := GuideUI.column(10)
	art.name = "Illustration"
	art.size_flags_stretch_ratio = 1.2
	inner.add_child(art)
	_illustrate(id, art)

	var filler := Control.new()
	filler.size_flags_vertical = Control.SIZE_EXPAND_FILL
	filler.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(filler)
	var nav := GuideUI.row(12)
	nav.name = "Nav"
	root.add_child(nav)
	var back_button := GuideUI.button(GuideText.t("ob.back"), back, Vector2(160, 44))
	back_button.name = "Back"
	back_button.disabled = step == 0
	nav.add_child(back_button)
	var spacer := Control.new()
	spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	nav.add_child(spacer)
	_next = null
	if id == "ready":
		var replay := GuideUI.button(GuideText.t("ob.replay"), func() -> void: go_to(0), Vector2(0, 44))
		replay.name = "Replay"
		nav.add_child(replay)
		var menu := GuideUI.button(GuideText.t("ob.menu"), skip, Vector2(0, 44))
		menu.name = "Menu"
		nav.add_child(menu)
		var guide := GuideUI.button(GuideText.t("ob.guide"), open_guide, Vector2(0, 44))
		guide.name = "Guide"
		nav.add_child(guide)
		var practice := GuideUI.button(GuideText.t("ob.practice"), start_practice, Vector2(280, 48))
		practice.name = "Practice"
		GuideUI.UI.accent_button(practice, GuideUI.BLUE)
		nav.add_child(practice)
		_next = practice
	else:
		var next_button := GuideUI.button(GuideText.t("ob.next"), next, Vector2(200, 48))
		next_button.name = "Next"
		GuideUI.UI.accent_button(next_button, GuideUI.BLUE)
		nav.add_child(next_button)
		_next = next_button
	if is_inside_tree():
		GuideUI.focus_later(_next)


# --- illustrations -----------------------------------------------------------------------

func _illustrate(id: String, box: VBoxContainer) -> void:
	match id:
		"objective":
			box.add_child(_lane(String(catalog.era(0)["id"]), true))
		"supplies":
			_supplies(box)
		"recruit":
			_recruit(box)
		"roles":
			_roles(box)
		"combat":
			box.add_child(_lane(String(catalog.era(0)["id"]), false))
		"experience":
			_experience(box)
		"eras":
			_eras(box)
		"turrets":
			_turrets(box)
		"victory":
			_victory(box)
		"controls":
			_controls(box)
		"ready":
			_ready_goals(box)


func _lane(era_id: String, bases_only: bool) -> Control:
	## The battlefield from the side: the real era plate, the two real bases (the enemy's
	## mirrored, as the battle draws it), and - for the combat step - real unit portraits in the
	## order a sound army stands: ranged behind melee.
	var holder := GuideUI.picture(ART.field_plate(era_id), 300, GuideText.t("era.no_art"))
	holder.name = "Lane"
	var overlay := Control.new()
	overlay.set_anchors_preset(Control.PRESET_FULL_RECT)
	overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	holder.add_child(overlay)
	var shade := ColorRect.new()
	shade.color = Color(0.02, 0.022, 0.03, 0.35)
	shade.set_anchors_preset(Control.PRESET_FULL_RECT)
	overlay.add_child(shade)
	for side in [0, 1]:
		var base := TextureRect.new()
		base.texture = ART.structure("base", era_id)
		base.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		base.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT
		base.flip_h = side == 1
		base.anchor_left = 0.0 if side == 0 else 1.0
		base.anchor_right = base.anchor_left
		base.anchor_top = 1.0
		base.anchor_bottom = 1.0
		base.offset_left = 8.0 if side == 0 else -128.0
		base.offset_right = base.offset_left + 120.0
		base.offset_top = -160.0
		base.offset_bottom = -30.0
		overlay.add_child(base)
		var tag := GuideUI.chip(GuideText.t("demo.lane.you" if side == 0 else "demo.lane.enemy"),
			GuideUI.BLUE if side == 0 else GuideUI.ORANGE)
		tag.anchor_left = base.anchor_left
		tag.anchor_right = base.anchor_left
		tag.anchor_top = 1.0
		tag.anchor_bottom = 1.0
		tag.offset_left = 10.0 if side == 0 else -150.0
		tag.offset_top = -28.0
		overlay.add_child(tag)
	if bases_only:
		var goal := GuideUI.heading(GuideText.t("demo.lane.goal"), 22, GuideUI.BLUE)
		goal.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		goal.anchor_left = 0.3
		goal.anchor_right = 0.7
		goal.anchor_top = 0.4
		overlay.add_child(goal)
		return holder
	var melee := _first_of_role("melee")
	var ranged := _first_of_role("ranged")
	var order := [[ranged, 0, 0.18], [melee, 0, 0.32], [melee, 1, 0.58], [ranged, 1, 0.72]]
	for item in order:
		if String(item[0]) == "":
			continue
		var face: Texture2D = catalog.portrait(item[0])
		var u: Dictionary = catalog.unit(item[0])
		var colour: Color = GuideUI.BLUE if item[1] == 0 else GuideUI.ORANGE
		var tile := GuideUI.portrait(face, 72, String(u["glyph"]), colour)
		var image := tile.get_node_or_null("Portrait") as TextureRect
		if image != null:
			image.flip_h = item[1] == 1
		tile.anchor_left = float(item[2])
		tile.anchor_right = tile.anchor_left
		tile.anchor_top = 0.42
		tile.anchor_bottom = 0.42
		overlay.add_child(tile)
		var mark := GuideUI.label("%s %s" % [GuideUI.MARK_A if item[1] == 0 else GuideUI.MARK_B, u["glyph"]], 13, colour)
		mark.anchor_left = tile.anchor_left
		mark.anchor_right = tile.anchor_left
		mark.anchor_top = 0.42
		mark.anchor_bottom = 0.42
		mark.offset_top = 78.0
		overlay.add_child(mark)
	return holder


func _first_of_role(role: String) -> String:
	for id in catalog.era(0)["trainable"]:
		if catalog.unit(id)["role"] == role:
			return String(id)
	return ""


func _supplies(box: VBoxContainer) -> void:
	var card := GuideUI.card(box, GuideText.t("era.income"))
	_earn = 0.0
	var cost := float(facts.get("cheapest_cost", 1.0))
	_earn_label = GuideUI.label(GuideText.t("demo.earning", {"n": 0.0, "cost": cost}), 22)
	_earn_label.name = "Earning"
	card.add_child(_earn_label)
	_earn_bar = GuideUI.bar(0.0, GuideUI.BLUE, 460, 16)
	card.add_child(_earn_bar)
	var ladder := GuideUI.card(box, GuideText.t("era.ladder"))
	var top := float(facts.get("last_income", 1.0))
	for i in range(catalog.era_count()):
		var e: Dictionary = catalog.era(i)
		var line := GuideUI.row(10)
		var name_label := GuideUI.label(GuideText.era_name(e), 14, GuideUI.DIM)
		name_label.custom_minimum_size = Vector2(150, 0)
		line.add_child(name_label)
		line.add_child(GuideUI.bar(float(e["supply_per_second"]) / top if top > 0 else 0.0, GuideUI.BLUE, 220))
		line.add_child(GuideUI.label(GuideText.t("era.income_value", {"n": e["supply_per_second"]}), 14))
		ladder.add_child(line)


func _process(delta: float) -> void:
	if _earn_label == null or not is_instance_valid(_earn_label):
		return
	var cost := float(facts.get("cheapest_cost", 1.0))
	var rate := float(facts.get("first_income", 1.0))
	_earn += rate * delta
	if _earn >= cost + rate * 1.5:
		_earn = 0.0
	var shown := minf(_earn, cost)
	if _earn >= cost:
		_earn_label.text = GuideText.t("demo.ready", {"name": facts.get("cheapest_unit", "")})
	else:
		_earn_label.text = GuideText.t("demo.earning", {"n": floorf(shown), "cost": cost})
	var fill := _earn_bar.get_child(0) as ColorRect
	fill.size.x = _earn_bar.custom_minimum_size.x * clampf(shown / cost if cost > 0 else 0.0, 0.0, 1.0)


func _recruit(box: VBoxContainer) -> void:
	_demo_label = GuideUI.label("", 18)
	_demo_label.name = "DemoSupplies"
	box.add_child(_demo_label)
	var cards := HFlowContainer.new()
	cards.name = "Cards"
	cards.add_theme_constant_override("h_separation", 10)
	cards.add_theme_constant_override("v_separation", 8)
	box.add_child(cards)
	var recruitment: Dictionary = catalog.data.recruitment()
	var keys: Array = recruitment.get("shortcut_keys", [])
	var roster: Array = catalog.data.roster(0)
	for i in range(roster.size()):
		var id := String(roster[i])
		var row: Dictionary = catalog.data.unit(id)
		var card := RosterCard.new()
		var role_key: String = catalog.data.unit_role(id)
		card.setup(row, String(keys[i]) if i < keys.size() else "", role_key,
			catalog.data.role_glyph(role_key), catalog.data.role_label(role_key))
		cards.add_child(card)
		card.button.focus_mode = Control.FOCUS_ALL
		card.button.pressed.connect(func() -> void: demo_train(id))
		_demo_cards.append(card)
	_demo_lane = GuideUI.row(4)
	_demo_lane.name = "DemoLane"
	_demo_lane.custom_minimum_size = Vector2(0, 52)
	box.add_child(_demo_lane)
	_demo_log = GuideUI.body("", 14, GuideUI.DIM)
	_demo_log.name = "DemoLog"
	box.add_child(_demo_log)
	var refill := GuideUI.button(GuideText.t("demo.refill"), func() -> void:
		_demo_supplies = float(facts.get("starting_supplies", 0.0))
		GuideUI.clear(_demo_lane)
		_demo_log.text = ""
		_refresh_demo(), Vector2(0, 34))
	refill.name = "Refill"
	refill.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	box.add_child(refill)
	box.add_child(GuideUI.body(GuideText.t("demo.note"), 12, GuideUI.DIM))
	_refresh_demo()


func demo_train(id: String) -> bool:
	## The demonstration's purchase: the real card, the real price, a pretend wallet. It
	## checks only the price - the battle's other refusals (population, era) cannot arise
	## among the starting era's cards on an empty field.
	var u: Dictionary = catalog.unit(id)
	if u.is_empty():
		return false
	if _demo_supplies < float(u["cost"]):
		_demo_log.text = GuideText.t("demo.refused", {"name": GuideText.unit_name(u), "reason": GuideText.t("demo.reason")})
		return false
	_demo_supplies -= float(u["cost"])
	_demo_log.text = GuideText.t("demo.trained", {"name": GuideText.unit_name(u), "cost": u["cost"]})
	if _demo_lane.get_child_count() < 8:
		_demo_lane.add_child(GuideUI.portrait(catalog.portrait(id), 48, String(u["glyph"])))
	_refresh_demo()
	return true


func demo_supplies() -> float:
	return _demo_supplies


func _refresh_demo() -> void:
	if _demo_label == null or not is_instance_valid(_demo_label):
		return
	_demo_label.text = GuideText.t("demo.supplies", {"n": _demo_supplies})
	var ready := String(catalog.data.recruitment().get("available_text", ""))
	for card in _demo_cards:
		card.set_reason("" if _demo_supplies >= float(card.cost) else GuideText.t("demo.reason"), ready)


func _roles(box: VBoxContainer) -> void:
	for role in catalog.roles():
		var card := GuideUI.card(box, "")
		card.get_parent().name = "Role_" + String(role)
		var line := GuideUI.row(12)
		card.add_child(line)
		var glyph := GuideUI.heading(catalog.data.role_glyph(role), 26, GuideUI.BLUE)
		glyph.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
		glyph.custom_minimum_size = Vector2(50, 0)
		line.add_child(glyph)
		var text := GuideUI.column(2)
		line.add_child(text)
		text.add_child(GuideUI.label(GuideText.t("role." + String(role)), 17))
		text.add_child(GuideUI.body(GuideText.t("role.desc." + String(role)), 14, GuideUI.DIM))
		var faces := GuideUI.row(4)
		line.add_child(faces)
		var shown := 0
		for id in catalog.query(-1, String(role)):
			if shown >= 3:
				break
			var tile := GuideUI.portrait(catalog.portrait(id), 44, catalog.data.role_glyph(role))
			tile.tooltip_text = GuideText.unit_name(catalog.unit(id))
			faces.add_child(tile)
			shown += 1


func _experience(box: VBoxContainer) -> void:
	var card := GuideUI.card(box, GuideText.t("glossary.experience.title"))
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", 16)
	card.add_child(grid)
	grid.add_child(GuideUI.label(GuideText.t("metric.damage"), 15, GuideUI.DIM))
	grid.add_child(GuideUI.label("× %s" % GuideText.num(float(facts.get("damage_xp", 0.0))), 17))
	grid.add_child(GuideUI.label(GuideText.t("glossary.bounty.title"), 15, GuideUI.DIM))
	grid.add_child(GuideUI.label("× %s" % GuideText.pct(float(facts.get("kill_xp_pct", 0.0)) / 100.0), 17))
	_era_steps(box, 2)


func _era_steps(box: VBoxContainer, limit: int) -> void:
	var card_box := GuideUI.card(box, GuideText.t("era.ladder"))
	# Twelve era rows overflow the panel: scroll them inside the card, nav stays visible.
	var era_scroll := GuideUI.scroll()
	era_scroll.name = "EraStepsScroll"
	era_scroll.custom_minimum_size = Vector2(0, 300)
	era_scroll.size_flags_vertical = Control.SIZE_FILL
	card_box.add_child(era_scroll)
	var ladder := GuideUI.column(6)
	ladder.name = "EraSteps"
	era_scroll.add_child(ladder)
	for i in range(min(limit, catalog.era_count())):
		var e: Dictionary = catalog.era(i)
		var line := GuideUI.row(10)
		var thumb := GuideUI.picture(ART.field_plate(String(e["id"])), 44, "")
		thumb.custom_minimum_size = Vector2(96, 44)
		thumb.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
		line.add_child(thumb)
		var text := GuideUI.column(0)
		line.add_child(text)
		text.add_child(GuideUI.label("%d  %s" % [i + 1, GuideText.era_name(e)], 15))
		var cost := GuideText.t("era.start") if i == 0 else GuideText.t("demo.era_cost",
			{"xp": e["advance_experience"]})
		text.add_child(GuideUI.label("%s  ·  %s %s  ·  %s %s" % [cost, GuideText.num(e["supply_per_second"]), "/s",
			GuideText.num(e["base_health"]), "♥"], 13, GuideUI.DIM))
		ladder.add_child(line)


func _eras(box: VBoxContainer) -> void:
	_era_steps(box, catalog.era_count())


func _turrets(box: VBoxContainer) -> void:
	var t: Dictionary = catalog.era(0).get("turret", {})
	var card := GuideUI.card(box, GuideText.t("era.turret"))
	if not t.is_empty():
		var line := GuideUI.row(12)
		card.add_child(line)
		var image := GuideUI.picture(ART.structure("turret", String(catalog.era(0)["id"])), 110, "◆")
		image.custom_minimum_size = Vector2(110, 110)
		image.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
		line.add_child(image)
		var text := GuideUI.column(4)
		line.add_child(text)
		text.add_child(GuideUI.label("◆ " + GuideText.turret_name(t), 18))
		text.add_child(GuideUI.body(GuideText.t("era.turret_stats", {"dps": snappedf(t["dps"], 0.1),
			"range": t["attack_range"], "health": t["health"], "cost": t["cost"]}), 14))
	var reinforce := GuideUI.card(box, GuideText.t("glossary.reinforce.title"))
	reinforce.name = "Reinforce"
	for i in range(catalog.base_upgrade_costs(0, 3).size()):
		reinforce.add_child(GuideUI.label("✚ " + GuideText.t("reinforce.row",
			{"n": i + 1, "cost": catalog.base_upgrade_costs(0, 3)[i]}), 14))


func _victory(box: VBoxContainer) -> void:
	var card := GuideUI.card(box, GuideText.t("glossary.time_limit.title"))
	var limit := float(facts.get("time_limit_s", 1.0))
	var attrition := float(facts.get("attrition_after_s", 0.0))
	var width := 460.0
	var track := Panel.new()
	track.custom_minimum_size = Vector2(width, 22)
	track.add_theme_stylebox_override("panel", GuideUI.UI.ink_box(GuideUI.BAR_BG, GuideUI.UI.PANEL_BORDER, 1, 2))
	card.add_child(track)
	if limit > 0 and attrition > 0 and attrition < limit:
		var zone := ColorRect.new()
		zone.color = GuideUI.WARN.darkened(0.35)
		zone.position = Vector2(width * attrition / limit, 2)
		zone.size = Vector2(width * (1.0 - attrition / limit) - 2, 18)
		track.add_child(zone)
	var marks := GuideUI.row(0)
	card.add_child(marks)
	var left := GuideUI.label("0:00", 13, GuideUI.DIM)
	left.custom_minimum_size = Vector2(width * attrition / limit if limit > 0 else 0.0, 0)
	marks.add_child(left)
	marks.add_child(GuideUI.label("▲ %d:%02d %s" % [int(attrition) / 60, int(attrition) % 60,
		GuideText.t("glossary.attrition.title")], 13, GuideUI.WARN))
	card.add_child(GuideUI.label("■ %d:%02d  %s" % [int(limit) / 60, int(limit) % 60,
		GuideText.t("glossary.time_limit.title")], 13, GuideUI.DIM))
	var bases := GuideUI.card(box, GuideText.t("glossary.base.title"))
	for side in [0, 1]:
		var line := GuideUI.row(10)
		var colour: Color = GuideUI.BLUE if side == 0 else GuideUI.ORANGE
		var tag := GuideUI.label("%s %s" % [GuideUI.MARK_A if side == 0 else GuideUI.MARK_B,
			GuideText.t("demo.lane.you" if side == 0 else "demo.lane.enemy")], 14, colour)
		tag.custom_minimum_size = Vector2(170, 0)
		line.add_child(tag)
		line.add_child(GuideUI.bar(0.62 if side == 0 else 0.0, colour, 260, 14))
		line.add_child(GuideUI.label("0 ♥" if side == 1 else "", 14, colour))
		bases.add_child(line)


func _controls(box: VBoxContainer) -> void:
	var card := GuideUI.card(box, "")
	var grid := GridContainer.new()
	grid.name = "Keys"
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", 16)
	grid.add_theme_constant_override("v_separation", 8)
	card.add_child(grid)
	grid.add_child(GuideUI.chip("%s … %s" % [facts.get("first_key", "?"), facts.get("last_key", "?")], GuideUI.INK))
	grid.add_child(GuideUI.label(GuideText.t("ctl.train", facts), 15))
	for i in range(KEYS.size()):
		grid.add_child(GuideUI.chip(String(KEYS[i]), GuideUI.INK))
		grid.add_child(GuideUI.label(GuideText.t(ACTIONS[i]), 15))


func _ready_goals(box: VBoxContainer) -> void:
	var card := GuideUI.card(box, GuideText.t("pr.title"))
	card.name = "Goals"
	var goals: Array = []
	if FileAccess.file_exists(CONTENT):
		var parsed = JSON.parse_string(FileAccess.get_file_as_string(CONTENT))
		if typeof(parsed) == TYPE_DICTIONARY:
			goals = parsed.get("practice_goals", [])
	for goal in goals:
		card.add_child(GuideUI.label("□  " + GuideText.t("pr.goal." + String(goal)), 16))
	card.add_child(GuideUI.body(GuideText.t("pr.note"), 13, GuideUI.DIM))


# --- leaving -------------------------------------------------------------------------------

func _toggle_language() -> void:
	GuideText.set_language(GuideText.next_language())
	var keep := show_more
	_build()
	show_more = keep
	var language := _frame.find_child("Language", true, false) as Button
	if language != null and is_inside_tree():
		GuideUI.focus_later(language)


func skip() -> void:
	if embedded:
		closed.emit()
		queue_free()
		return
	var target := return_scene
	return_scene = MENU_SCENE
	get_tree().change_scene_to_file(target)


func open_guide() -> void:
	if embedded:
		return
	var guide_script: GDScript = load("res://scenes/guide/field_guide.gd")
	guide_script.return_scene = "res://scenes/guide/onboarding.tscn"
	resume_step = step
	get_tree().change_scene_to_file(GUIDE_SCENE)


func start_practice() -> void:
	if embedded:
		return
	get_tree().change_scene_to_file(PRACTICE_SCENE)


func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventKey) or not event.pressed or event.echo:
		return
	var key := event as InputEventKey
	if key.keycode == KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		skip()
	elif key.keycode == KEY_PAGEDOWN:
		get_viewport().set_input_as_handled()
		next()
	elif key.keycode == KEY_PAGEUP:
		get_viewport().set_input_as_handled()
		back()
	elif not _demo_cards.is_empty():
		for card in _demo_cards:
			if RosterCard.keycode_for(card.shortcut) == key.keycode:
				get_viewport().set_input_as_handled()
				demo_train(card.unit_id)
				return
