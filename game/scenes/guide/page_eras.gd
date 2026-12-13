extends HBoxContainer

## Field Guide - era guide. The ladder on the left; for the chosen era, what it costs to reach,
## what it gives (income, base pool, units, turret), what is new compared with the era before,
## and its strategic identity, all worked out from ages.json, units.json and structures.json.

const GuideText := preload("res://scripts/guide/guide_text.gd")
const GuideUI := preload("res://scripts/guide/guide_ui.gd")
const GuideMastery := preload("res://scripts/guide/guide_mastery.gd")
const ART := preload("res://scripts/art_library.gd")

var g
var _ladder: VBoxContainer
var _detail: VBoxContainer
var _group := ButtonGroup.new()
var _buttons: Array = []


func build(guide) -> void:
	g = guide
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	add_theme_constant_override("separation", 16)
	_ladder = GuideUI.column(6)
	_ladder.name = "Ladder"
	_ladder.custom_minimum_size = Vector2(300, 0)
	_ladder.size_flags_horizontal = Control.SIZE_FILL
	add_child(_ladder)
	_ladder.add_child(GuideUI.kicker(GuideText.t("era.ladder")))
	for i in range(g.catalog.era_count()):
		var e: Dictionary = g.catalog.era(i)
		var b := Button.new()
		b.name = "Era_%d" % i
		b.toggle_mode = true
		b.button_group = _group
		b.focus_mode = Control.FOCUS_ALL
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.custom_minimum_size = Vector2(0, 56)
		b.add_theme_font_size_override("font_size", 15)
		var cost := GuideText.t("era.start") if i == 0 else GuideText.t("era.advance",
			{"xp": e["advance_experience"]})
		b.text = "%d   %s\n      %s" % [i + 1, GuideText.era_name(e), cost]
		b.pressed.connect(func() -> void: show_era(i))
		_ladder.add_child(b)
		_buttons.append(b)
	var right := GuideUI.scroll()
	right.name = "DetailScroll"
	add_child(right)
	var margin := MarginContainer.new()
	margin.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	margin.add_theme_constant_override("margin_right", 12)
	right.add_child(margin)
	_detail = GuideUI.column(10)
	_detail.name = "Detail"
	margin.add_child(_detail)
	show_era(clampi(int(g.state["era"]), 0, max(0, g.catalog.era_count() - 1)))


func initial_focus() -> Control:
	var at := int(g.state["era"])
	return _buttons[at] if at < _buttons.size() else null


func show_era(index: int) -> void:
	GuideUI.clear(_detail)
	var e: Dictionary = g.catalog.era(index)
	if e.is_empty():
		return
	g.state["era"] = index
	GuideMastery.shared().record_era_studied(index)
	if index < _buttons.size():
		(_buttons[index] as Button).set_pressed_no_signal(true)

	_detail.add_child(GuideUI.kicker("%d / %d" % [index + 1, g.catalog.era_count()]))
	var title := GuideUI.heading(GuideText.era_name(e), 32)
	title.name = "EraName"
	_detail.add_child(title)
	_detail.add_child(GuideUI.picture(ART.field_plate(String(e["id"])), 150, GuideText.t("era.no_art")))
	var e_blurb := GuideText.era_blurb(e)
	if e_blurb != "":
		_detail.add_child(GuideUI.body(e_blurb, 15, GuideUI.DIM))

	var tiles := GuideUI.row(10)
	tiles.name = "Tiles"
	_detail.add_child(tiles)
	_tile(tiles, GuideText.t("era.income"), GuideText.t("era.income_value", {"n": e["supply_per_second"]}))
	_tile(tiles, GuideText.t("era.base_health"), GuideText.num(e["base_health"]))
	var tile_turret: Dictionary = e["turret"]
	if not tile_turret.is_empty():
		_tile(tiles, GuideText.t("era.turret"), "◆ " + GuideText.turret_name(tile_turret))

	var pair := GuideUI.row(10)
	_detail.add_child(pair)
	var identity := GuideUI.card(pair, GuideText.t("era.identity"))
	identity.name = "Identity"
	var mix: Dictionary = g.catalog.era_role_mix(index)
	var parts: PackedStringArray = []
	for role in mix.keys():
		parts.append("%d × %s %s" % [mix[role], g.catalog.data.role_glyph(role), GuideText.t("role." + String(role))])
	if not parts.is_empty():
		identity.add_child(GuideUI.body(GuideText.t("era.identity.roles", {"mix": ", ".join(parts)}), 14))
	var new_units: Array = e["new_units"]
	if not new_units.is_empty():
		var cheap: String = new_units[0]
		var dear: String = new_units[0]
		for id in new_units:
			if g.catalog.metric(id, "cost") < g.catalog.metric(cheap, "cost"):
				cheap = id
			if g.catalog.metric(id, "cost") > g.catalog.metric(dear, "cost"):
				dear = id
		identity.add_child(GuideUI.body(GuideText.t("era.identity.cheap",
			{"name": GuideText.unit_name(g.catalog.unit(cheap)), "cost": g.catalog.metric(cheap, "cost")}), 14))
		if dear != cheap:
			identity.add_child(GuideUI.body(GuideText.t("era.identity.dear",
				{"name": GuideText.unit_name(g.catalog.unit(dear)), "cost": g.catalog.metric(dear, "cost")}), 14))
	var reach: String = g.catalog.best_unit_for(index, "attack_range")
	var tough: String = g.catalog.best_unit_for(index, "health")
	if reach != "":
		identity.add_child(GuideUI.body(GuideText.t("era.identity.reach",
			{"name": GuideText.unit_name(g.catalog.unit(reach)), "range": g.catalog.metric(reach, "attack_range")}), 14))
	if tough != "":
		identity.add_child(GuideUI.body(GuideText.t("era.identity.tough",
			{"name": GuideText.unit_name(g.catalog.unit(tough)), "health": g.catalog.metric(tough, "health")}), 14))

	var progress := GuideUI.card(pair, GuideText.t("era.progress"))
	progress.name = "Progress"
	if index == 0:
		progress.add_child(GuideUI.body(GuideText.t("era.progress.first"), 14))
	else:
		progress.add_child(GuideUI.body(GuideText.t("era.progress.xp",
			{"xp": e["advance_experience"]}), 14))
		if float(e["income_gain"]) > 0.0:
			progress.add_child(GuideUI.body(GuideText.t("era.progress.income",
				{"gain": e["income_gain"]}), 14))
		progress.add_child(GuideUI.body(GuideText.t("era.progress.base",
			{"gain": e["base_health_gain"], "health": e["base_health"],
			"heal": GuideText.pct(float(g.facts.get("era_heal_pct", 0.0)) / 100.0)}), 14))
	if index + 1 < g.catalog.era_count():
		var next: Dictionary = g.catalog.era(index + 1)
		progress.add_child(GuideUI.body(GuideText.t("era.progress.next",
			{"name": GuideText.era_name(next),
				"xp": next["advance_experience"]}), 14, GuideUI.BLUE))
	else:
		progress.add_child(GuideUI.body(GuideText.t("era.progress.final"), 14, GuideUI.DIM))

	var units := GuideUI.card(_detail, GuideText.t("era.new_units"))
	units.name = "NewUnits"
	var strip := HFlowContainer.new()
	strip.add_theme_constant_override("h_separation", 8)
	strip.add_theme_constant_override("v_separation", 8)
	units.add_child(strip)
	for id in new_units:
		var u: Dictionary = g.catalog.unit(id)
		var b := Button.new()
		b.name = "Open_" + String(id)
		b.focus_mode = Control.FOCUS_ALL
		b.text = "%s\n%s %s · %s" % [GuideText.unit_name(u), u["glyph"], GuideText.t("role." + String(u["role"])),
			GuideUI.metric_text("cost", u["cost"])]
		b.tooltip_text = GuideText.t("era.unit_open", {"name": GuideText.unit_name(u)})
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.custom_minimum_size = Vector2(250, 56)
		var face: Texture2D = g.catalog.portrait(id)
		if face != null:
			b.icon = face
			b.expand_icon = true
			b.add_theme_constant_override("icon_max_width", 44)
		b.pressed.connect(func() -> void: g.open_unit(id))
		strip.add_child(b)
	units.add_child(GuideUI.body(
		GuideText.t("era.trainable", {"count": (e["trainable"] as Array).size()}), 13, GuideUI.DIM))

	# The era's three turret choices (issue #170), the default first - the same choice
	# the battle bar offers, never another era's turret.
	var turret_choices: Array = e.get("turrets", [])
	if turret_choices.is_empty() and not (e["turret"] as Dictionary).is_empty():
		turret_choices = [e["turret"]]
	for choice_index in range(turret_choices.size()):
		var t: Dictionary = turret_choices[choice_index]
		if t.is_empty():
			continue
		var turret := GuideUI.card(_detail, GuideText.t("era.turret"))
		turret.name = "Turret" if choice_index == 0 else "Turret%d" % (choice_index + 1)
		var line := GuideUI.row(12)
		turret.add_child(line)
		var image := GuideUI.picture(ART.structure("turret", String(e["id"])), 96, "—")
		image.custom_minimum_size = Vector2(96, 96)
		image.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
		line.add_child(image)
		var text := GuideUI.column(4)
		line.add_child(text)
		text.add_child(GuideUI.label(GuideText.turret_name(t), 18))
		text.add_child(GuideUI.body(GuideText.t("era.turret_stats", {"dps": snappedf(t["dps"], 0.1),
			"range": t["attack_range"], "health": t["health"], "cost": t["cost"]}), 14))
		var t_blurb := GuideText.turret_blurb(t)
		if t_blurb != "":
			text.add_child(GuideUI.body(t_blurb, 13, GuideUI.DIM))


func _tile(parent: Node, title: String, value: String) -> void:
	var box := GuideUI.card(parent, title)
	box.add_child(GuideUI.label(value, 18))
