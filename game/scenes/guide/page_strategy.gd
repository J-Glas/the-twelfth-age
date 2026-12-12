extends HBoxContainer

## Field Guide - strategy lessons. Short, standalone lessons on the decisions a match asks
## for. Each lesson's numbers - and its calculators - are worked out live from the game data
## (and, for base reinforcement, from the battle's own price rule), so the advice cannot go
## stale when the balance changes. Every lesson ends with what the advice cannot know.

const GuideText := preload("res://scripts/guide/guide_text.gd")
const GuideUI := preload("res://scripts/guide/guide_ui.gd")
const GuideMastery := preload("res://scripts/guide/guide_mastery.gd")
const CONTENT := "res://data/guide/guide_content.json"
const REINFORCE_ROWS := 5

var g
var _detail: VBoxContainer
var _widget: VBoxContainer
var _group := ButtonGroup.new()
var _buttons: Dictionary = {}
var _lessons: Array = []


static func lesson_ids() -> Array:
	if not FileAccess.file_exists(CONTENT):
		return []
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(CONTENT))
	if typeof(parsed) != TYPE_DICTIONARY:
		return []
	return parsed.get("lessons", [])


func build(guide) -> void:
	g = guide
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	add_theme_constant_override("separation", 16)
	_lessons = lesson_ids()
	if float(g.state["calc_supplies"]) < 0.0:
		g.state["calc_supplies"] = float(g.facts.get("starting_supplies", 0.0))
	var left := GuideUI.column(6)
	left.name = "Lessons"
	left.custom_minimum_size = Vector2(300, 0)
	left.size_flags_horizontal = Control.SIZE_FILL
	add_child(left)
	left.add_child(GuideUI.kicker(GuideText.t("strategy.lessons")))
	for i in range(_lessons.size()):
		var id := String(_lessons[i])
		var b := Button.new()
		b.name = "Lesson_" + id
		b.toggle_mode = true
		b.button_group = _group
		b.focus_mode = Control.FOCUS_ALL
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.custom_minimum_size = Vector2(0, 44)
		b.text = "%d   %s" % [i + 1, GuideText.t("lesson.%s.title" % id)]
		b.pressed.connect(func() -> void: show_lesson(id))
		left.add_child(b)
		_buttons[id] = b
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
	var start := String(g.state["lesson"])
	show_lesson(start if _lessons.has(start) else (String(_lessons[0]) if not _lessons.is_empty() else ""))


func initial_focus() -> Control:
	return _buttons.get(String(g.state["lesson"]), null)


func show_lesson(id: String) -> void:
	GuideUI.clear(_detail)
	if id == "":
		return
	g.state["lesson"] = id
	GuideMastery.shared().record_lesson_read(id)
	if _buttons.has(id):
		(_buttons[id] as Button).set_pressed_no_signal(true)
	var title := GuideUI.heading(GuideText.t("lesson.%s.title" % id), 30)
	title.name = "LessonTitle"
	_detail.add_child(title)
	_detail.add_child(GuideUI.body(GuideText.t("lesson.%s.body" % id, g.facts), 15))
	_widget = GuideUI.column(8)
	_widget.name = "Widget"
	_detail.add_child(_widget)
	match id:
		"economy":
			_economy()
		"timing":
			_timing()
		"turrets":
			_turrets()
		"advance":
			_advance()
		"reinforce":
			_reinforce()
		"stats":
			_stats()
	var limit := GuideUI.card(_detail, GuideText.t("strategy.limit"), GuideUI.CARD_BG, GuideUI.WARN.darkened(0.45))
	limit.name = "Limit"
	limit.add_child(GuideUI.body(GuideText.t("lesson.%s.limit" % id, g.facts), 14, GuideUI.DIM))


func _era_picker(parent: Node, key: String, on_change: Callable, last_offset: int = 0) -> OptionButton:
	var items: Array = []
	for i in range(g.catalog.era_count() - last_offset):
		items.append([GuideText.era_name(g.catalog.era(i)), i])
	var picker := GuideUI.option(items, int(g.state[key]), func(i: int) -> void:
		g.state[key] = i
		on_change.call())
	picker.name = "EraPicker"
	var line := GuideUI.row(8)
	line.add_child(GuideUI.label(GuideText.t("calc.era"), 14, GuideUI.DIM))
	line.add_child(picker)
	parent.add_child(line)
	return picker


func _rebuild_widget() -> void:
	show_lesson(String(g.state["lesson"]))


# --- economy: what one sum of supplies buys ---------------------------------------------

func _economy() -> void:
	var box := GuideUI.card(_widget, "")
	box.name = "Calculator"
	_era_picker(box, "calc_era", _rebuild_widget)
	var supplies := float(g.state["calc_supplies"])
	var readout := GuideUI.label(GuideText.t("calc.supplies", {"n": supplies}), 17)
	readout.name = "Readout"
	box.add_child(readout)
	var slider := HSlider.new()
	slider.name = "Supplies"
	slider.min_value = 0.0
	slider.max_value = float(g.facts.get("supply_cap", 1000.0))
	slider.step = 10.0
	slider.value = supplies
	slider.focus_mode = Control.FOCUS_ALL
	slider.custom_minimum_size = Vector2(0, 24)
	box.add_child(slider)
	var lines := GuideUI.column(3)
	lines.name = "Lines"
	box.add_child(lines)
	slider.value_changed.connect(func(value: float) -> void:
		g.state["calc_supplies"] = value
		readout.text = GuideText.t("calc.supplies", {"n": value})
		_economy_lines(lines, value))
	_economy_lines(lines, supplies)


func economy_lines(supplies: float) -> Array:
	## The calculator's figures, as data, for the tests: one entry per option.
	var era_index := int(g.state["calc_era"])
	var out: Array = []
	for row in g.catalog.affordable(era_index, supplies):
		out.append(row)
	return out


func _economy_lines(lines: VBoxContainer, supplies: float) -> void:
	GuideUI.clear(lines)
	var era_index := int(g.state["calc_era"])
	for row in economy_lines(supplies):
		var u: Dictionary = g.catalog.unit(row["id"])
		var line := GuideUI.row(8)
		var count := GuideUI.label("%s %s" % [u["glyph"], GuideText.t("calc.buys",
			{"count": row["count"], "name": GuideText.unit_name(u), "cost": row["cost"]})], 14)
		count.custom_minimum_size = Vector2(380, 0)
		line.add_child(count)
		var top := float(g.facts.get("population_cap", 1))
		line.add_child(GuideUI.bar(float(row["count"]) / top if top > 0 else 0.0, GuideUI.BLUE, 160))
		lines.add_child(line)
	var t: Dictionary = g.catalog.era(era_index).get("turret", {})
	if not t.is_empty() and float(t["cost"]) > 0.0:
		lines.add_child(GuideUI.label("◆ " + GuideText.t("calc.turret", {"count": int(floor(supplies / float(t["cost"]))),
			"name": GuideText.turret_name(t), "cost": t["cost"]}), 14))
	if era_index + 1 < g.catalog.era_count():
		var next: Dictionary = g.catalog.era(era_index + 1)
		var cost := float(next["advance_cost"])
		var key := "calc.advance_ready" if supplies >= cost else "calc.advance"
		lines.add_child(GuideUI.label("▶ " + GuideText.t(key, {
			"pct": GuideText.pct(minf(1.0, supplies / cost) if cost > 0 else 1.0),
			"cost": cost, "xp": next["advance_experience"]}), 14, GuideUI.BLUE))
	else:
		lines.add_child(GuideUI.label("▶ " + GuideText.t("calc.final"), 14, GuideUI.DIM))
	var reinforce: Array = g.catalog.base_upgrade_costs(era_index, 1)
	if not reinforce.is_empty():
		lines.add_child(GuideUI.label("✚ " + GuideText.t("calc.reinforce", {"cost": reinforce[0]}), 14))


# --- timing: seconds of income per unit -----------------------------------------------------

func _timing() -> void:
	var box := GuideUI.card(_widget, "")
	_era_picker(box, "calc_era", _rebuild_widget)
	var era_index := int(g.state["calc_era"])
	var income := float(g.catalog.era(era_index)["supply_per_second"])
	var grid := _table(box, [GuideText.t("col.unit"), GuideText.t("col.role"), GuideText.t("col.cost"),
		GuideText.t("col.wait")])
	var ids: Array = g.catalog.era(era_index)["trainable"]
	ids = ids.duplicate()
	ids.sort_custom(func(a, b) -> bool: return g.catalog.metric(a, "cost") < g.catalog.metric(b, "cost"))
	var slowest := 0.0
	for id in ids:
		slowest = maxf(slowest, g.catalog.metric(id, "cost") / income if income > 0 else 0.0)
	for id in ids:
		var u: Dictionary = g.catalog.unit(id)
		var seconds: float = u["cost"] / income if income > 0 else 0.0
		grid.add_child(GuideUI.label(GuideText.unit_name(u), 14))
		grid.add_child(GuideUI.label("%s %s" % [u["glyph"], GuideText.t("role." + String(u["role"]))], 14, GuideUI.DIM))
		grid.add_child(GuideUI.label(GuideUI.metric_text("cost", u["cost"]), 14))
		var cell := GuideUI.row(6)
		cell.add_child(GuideUI.bar(seconds / slowest if slowest > 0 else 0.0, GuideUI.BLUE, 140))
		cell.add_child(GuideUI.label(GuideText.num(seconds, 1) + " s", 14))
		grid.add_child(cell)


# --- turrets: a turret against the units beside it --------------------------------------------

func _turrets() -> void:
	var box := GuideUI.card(_widget, "")
	_era_picker(box, "calc_era", _rebuild_widget)
	var era_index := int(g.state["calc_era"])
	var grid := _table(box, [GuideText.t("col.unit"), GuideText.t("col.cost"), GuideText.t("col.dps100"),
		GuideText.t("col.hp_supply"), GuideText.t("col.reach")])
	var t: Dictionary = g.catalog.era(era_index).get("turret", {})
	if not t.is_empty():
		_value_row(grid, "◆ " + GuideText.t("turret.row", {"name": GuideText.turret_name(t)}), t, GuideUI.ORANGE)
	for id in g.catalog.era(era_index)["trainable"]:
		var u: Dictionary = g.catalog.unit(id)
		_value_row(grid, "%s %s" % [u["glyph"], GuideText.unit_name(u)], u, GuideUI.INK)


func _value_row(grid: GridContainer, title: String, row: Dictionary, colour: Color) -> void:
	grid.add_child(GuideUI.label(title, 14, colour))
	grid.add_child(GuideUI.label(GuideUI.metric_text("cost", row["cost"]), 14))
	grid.add_child(GuideUI.label(GuideText.num(row["dps_per_100_supply"], 1), 14))
	grid.add_child(GuideUI.label(GuideText.num(row["health_per_supply"], 1), 14))
	grid.add_child(GuideUI.label(GuideUI.metric_text("attack_range", row["attack_range"]), 14))


# --- advance: one era step --------------------------------------------------------------------

func _advance() -> void:
	var box := GuideUI.card(_widget, "")
	if g.catalog.era_count() < 2:
		return
	if int(g.state["calc_era"]) >= g.catalog.era_count() - 1:
		g.state["calc_era"] = g.catalog.era_count() - 2
	var items: Array = []
	for i in range(g.catalog.era_count() - 1):
		items.append(["%s → %s" % [GuideText.era_name(g.catalog.era(i)), GuideText.era_name(g.catalog.era(i + 1))], i])
	var picker := GuideUI.option(items, int(g.state["calc_era"]), func(i: int) -> void:
		g.state["calc_era"] = i
		_rebuild_widget())
	picker.name = "StepPicker"
	box.add_child(picker)
	var from: Dictionary = g.catalog.era(int(g.state["calc_era"]))
	var to: Dictionary = g.catalog.era(int(g.state["calc_era"]) + 1)
	box.add_child(GuideUI.label(
		GuideText.t("advance.cost", {"cost": to["advance_cost"], "xp": to["advance_experience"]}), 16))
	box.add_child(GuideUI.label(
		GuideText.t("advance.income",
			{"from": from["supply_per_second"], "to": to["supply_per_second"]}), 14))
	box.add_child(GuideUI.label(GuideText.t("advance.health", {"from": from["base_health"], "to": to["base_health"]}), 14))
	if float(to.get("payback_seconds", 0.0)) > 0.0:
		box.add_child(GuideUI.label(GuideText.t("advance.payback", {"s": to["payback_seconds"]}), 14, GuideUI.BLUE))
	var names: PackedStringArray = []
	for id in to["new_units"]:
		names.append(GuideText.unit_name(g.catalog.unit(id)))
	var turret: Dictionary = to.get("turret", {})
	if not turret.is_empty():
		names.append("◆ " + GuideText.turret_name(turret))
	box.add_child(GuideUI.body(GuideText.t("advance.new", {"names": ", ".join(names)}), 14))


# --- reinforce: the price ladder, asked of the battle --------------------------------------

func _reinforce() -> void:
	var box := GuideUI.card(_widget, "")
	_era_picker(box, "calc_era", _rebuild_widget)
	var costs: Array = g.catalog.base_upgrade_costs(int(g.state["calc_era"]), REINFORCE_ROWS)
	var top := 0.0
	for c in costs:
		top = maxf(top, float(c))
	for i in range(costs.size()):
		var line := GuideUI.row(8)
		var text := GuideUI.label(GuideText.t("reinforce.row", {"n": i + 1, "cost": costs[i]}), 14)
		text.custom_minimum_size = Vector2(300, 0)
		line.add_child(text)
		line.add_child(GuideUI.bar(float(costs[i]) / top if top > 0 else 0.0, GuideUI.BLUE, 220))
		box.add_child(line)


# --- stats: damage per second in the first era ----------------------------------------------

func _stats() -> void:
	var box := GuideUI.card(_widget, "")
	_era_picker(box, "calc_era", _rebuild_widget)
	var grid := _table(box, [GuideText.t("col.unit"), GuideText.t("metric.damage"),
		GuideText.t("metric.attack_interval"), GuideText.t("metric.dps"), GuideText.t("metric.attack_range")])
	for id in g.catalog.era(int(g.state["calc_era"]))["trainable"]:
		var u: Dictionary = g.catalog.unit(id)
		grid.add_child(GuideUI.label("%s %s" % [u["glyph"], GuideText.unit_name(u)], 14))
		grid.add_child(GuideUI.label(GuideUI.metric_text("damage", u["damage"]), 14))
		grid.add_child(GuideUI.label(GuideUI.metric_text("attack_interval", u["attack_interval"]), 14))
		grid.add_child(GuideUI.label(GuideUI.metric_text("dps", u["dps"]), 14, GuideUI.BLUE))
		grid.add_child(GuideUI.label(GuideUI.metric_text("attack_range", u["attack_range"]), 14))


func _table(parent: Node, headers: Array) -> GridContainer:
	var grid := GridContainer.new()
	grid.name = "Table"
	grid.columns = headers.size()
	grid.add_theme_constant_override("h_separation", 22)
	grid.add_theme_constant_override("v_separation", 4)
	parent.add_child(grid)
	for h in headers:
		grid.add_child(GuideUI.label(String(h).to_upper(), 11, GuideUI.ORANGE))
	return grid
