extends HBoxContainer

## Field Guide - unit encyclopedia. A searchable, filterable, sortable list on the left and
## the selected unit's entry on the right: its numbers, the strengths and limitations the
## data gives it against the units fielded beside it, when it is worth buying, and a
## side-by-side comparison with any other unit.

const GuideText := preload("res://scripts/guide/guide_text.gd")
const GuideUI := preload("res://scripts/guide/guide_ui.gd")
const GuideMastery := preload("res://scripts/guide/guide_mastery.gd")

var g
var _list: VBoxContainer
var _detail: VBoxContainer
var _count: Label
var _search: LineEdit
var _group := ButtonGroup.new()
var _buttons: Dictionary = {}


func build(guide) -> void:
	g = guide
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	add_theme_constant_override("separation", 16)

	var left := GuideUI.column(8)
	left.name = "ListColumn"
	left.custom_minimum_size = Vector2(380, 0)
	left.size_flags_horizontal = Control.SIZE_FILL
	add_child(left)

	_search = LineEdit.new()
	_search.name = "Search"
	_search.placeholder_text = GuideText.t("filter.search")
	_search.text = String(g.state["search"])
	_search.clear_button_enabled = true
	_search.text_changed.connect(func(text: String) -> void:
		g.state["search"] = text
		refresh_list())
	left.add_child(_search)

	var filters := GuideUI.row(6)
	left.add_child(filters)
	var eras: Array = [[GuideText.t("filter.era_all"), -1]]
	for i in range(g.catalog.era_count()):
		eras.append([GuideText.era_name(g.catalog.era(i)), i])
	var era_option := GuideUI.option(eras, int(g.state["era_filter"]), func(id: int) -> void:
		g.state["era_filter"] = id
		refresh_list())
	era_option.name = "EraFilter"
	era_option.tooltip_text = GuideText.t("filter.era")
	era_option.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	filters.add_child(era_option)
	var roles: Array = g.catalog.roles()
	var role_items: Array = [[GuideText.t("filter.role_all"), 0]]
	for i in range(roles.size()):
		role_items.append(["%s %s" % [g.catalog.data.role_glyph(roles[i]),
			GuideText.t("role." + String(roles[i]))], i + 1])
	var role_option := GuideUI.option(role_items, roles.find(g.state["role_filter"]) + 1,
		func(id: int) -> void:
			g.state["role_filter"] = String(roles[id - 1]) if id > 0 else ""
			refresh_list())
	role_option.name = "RoleFilter"
	role_option.tooltip_text = GuideText.t("filter.role")
	role_option.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	filters.add_child(role_option)

	var sorting := GuideUI.row(6)
	left.add_child(sorting)
	sorting.add_child(GuideUI.label(GuideText.t("sort.label"), 13, GuideUI.DIM))
	var metrics: Array = g.catalog.UNIT_METRICS
	var sort_items: Array = [[GuideText.t("sort.default"), 0]]
	var current_sort := 0
	for i in range(metrics.size()):
		sort_items.append([GuideText.t("metric." + String(metrics[i]["key"])), i + 1])
		if metrics[i]["key"] == g.state["sort"]:
			current_sort = i + 1
	var sort_option := GuideUI.option(sort_items, current_sort, func(id: int) -> void:
		g.state["sort"] = String(metrics[id - 1]["key"]) if id > 0 else ""
		refresh_list())
	sort_option.name = "Sort"
	sort_option.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	sorting.add_child(sort_option)
	var order := Button.new()
	order.name = "Order"
	order.focus_mode = Control.FOCUS_ALL
	order.text = GuideText.t("order.desc" if g.state["desc"] else "order.asc")
	order.pressed.connect(func() -> void:
		g.state["desc"] = not bool(g.state["desc"])
		order.text = GuideText.t("order.desc" if g.state["desc"] else "order.asc")
		refresh_list())
	sorting.add_child(order)

	_count = GuideUI.label("", 12, GuideUI.DIM)
	_count.name = "Count"
	left.add_child(_count)
	var list_scroll := GuideUI.scroll()
	list_scroll.name = "ListScroll"
	left.add_child(list_scroll)
	_list = GuideUI.column(4)
	_list.name = "List"
	list_scroll.add_child(_list)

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

	refresh_list()
	show_unit(String(g.state["unit"]))


func initial_focus() -> Control:
	return _search


func role_names() -> Dictionary:
	var names := {}
	for role in g.catalog.roles():
		names[role] = GuideText.t("role." + String(role))
	return names


func localized_search_names() -> Dictionary:
	var names := {}
	for id in g.catalog.unit_ids():
		names[id] = GuideText.unit_name(g.catalog.unit(id))
	for i in range(g.catalog.era_count()):
		names["era:" + str(i)] = GuideText.era_name(g.catalog.era(i))
	return names


func refresh_list() -> void:
	GuideUI.clear(_list)
	_buttons.clear()
	var ids: Array = g.catalog.query(int(g.state["era_filter"]), String(g.state["role_filter"]),
		String(g.state["search"]), String(g.state["sort"]), bool(g.state["desc"]), role_names(),
		localized_search_names())
	_count.text = GuideText.t("units.count", {"shown": ids.size(), "total": g.catalog.unit_ids().size()})
	if ids.is_empty():
		var none := GuideUI.body(GuideText.t("units.none"), 14, GuideUI.DIM)
		none.name = "Empty"
		_list.add_child(none)
		return
	for id in ids:
		var u: Dictionary = g.catalog.unit(id)
		var b := Button.new()
		b.name = "Unit_" + String(id)
		b.toggle_mode = true
		b.button_group = _group
		b.focus_mode = Control.FOCUS_ALL
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.custom_minimum_size = Vector2(0, 52)
		var shown := _shown_value(id)
		b.text = "%s\n%s %s  ·  %s%s" % [GuideText.unit_name(u), u["glyph"], GuideText.t("role." + String(u["role"])),
			GuideText.era_name_for_unit(u, g.catalog), shown]
		b.add_theme_font_size_override("font_size", 14)
		var face: Texture2D = g.catalog.portrait(id)
		if face != null:
			b.icon = face
			b.expand_icon = true
			b.add_theme_constant_override("icon_max_width", 40)
		b.set_pressed_no_signal(id == g.state["unit"])
		b.pressed.connect(func() -> void: show_unit(id))
		_list.add_child(b)
		_buttons[id] = b


func _shown_value(id: String) -> String:
	## The list shows the sorted-by number beside each unit, so the order explains itself.
	var key := String(g.state["sort"])
	if key == "" or key == "cost":
		return "  ·  " + GuideUI.metric_text("cost", g.catalog.metric(id, "cost"))
	return "  ·  %s %s" % [GuideText.t("metric." + key), GuideUI.metric_text(key, g.catalog.metric(id, key))]


func list_ids() -> Array:
	return _buttons.keys()


func show_unit(id: String) -> void:
	GuideUI.clear(_detail)
	var u: Dictionary = g.catalog.unit(id)
	if u.is_empty():
		var ids: Array = g.catalog.unit_ids()
		if ids.is_empty():
			return
		id = String(ids[0])
		u = g.catalog.unit(id)
		if u.is_empty():
			return
	g.state["unit"] = id
	if _buttons.has(id):
		(_buttons[id] as Button).set_pressed_no_signal(true)

	var head := GuideUI.row(14)
	head.name = "Head"
	_detail.add_child(head)
	head.add_child(GuideUI.portrait(g.catalog.portrait(id), 112, String(u["glyph"])))
	var titles := GuideUI.column(4)
	head.add_child(titles)
	titles.add_child(GuideUI.kicker(GuideText.t("detail.unlock", {"era": GuideText.era_name_for_unit(u, g.catalog)})))
	var name_label := GuideUI.heading(GuideText.unit_name(u), 30)
	name_label.name = "UnitName"
	titles.add_child(name_label)
	var chips := GuideUI.row(6)
	titles.add_child(chips)
	chips.add_child(GuideUI.chip("%s %s" % [u["glyph"], GuideText.t("role." + String(u["role"]))], GuideUI.INK))
	chips.add_child(GuideUI.chip(GuideUI.metric_text("cost", u["cost"]), GuideUI.BLUE))
	if bool(u["provisional"]):
		chips.add_child(GuideUI.chip("~ " + GuideText.t("detail.provisional"), GuideUI.DIM))
	var blurb := GuideText.unit_blurb(u)
	if blurb != "":
		titles.add_child(GuideUI.body(blurb, 14, GuideUI.DIM))
	titles.add_child(GuideUI.body(GuideText.t("role.desc." + String(u["role"])), 14))

	var stats := GuideUI.card(_detail, GuideText.t("detail.stats"))
	stats.name = "Stats"
	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 14)
	grid.add_theme_constant_override("v_separation", 4)
	stats.add_child(grid)
	for m in g.catalog.UNIT_METRICS:
		var key := String(m["key"])
		var title := GuideUI.label(GuideText.t("metric." + key), 14, GuideUI.DIM)
		title.custom_minimum_size = Vector2(220, 0)
		if GuideText.has_key("metric.hint." + key):
			title.tooltip_text = GuideText.t("metric.hint." + key)
			title.mouse_filter = Control.MOUSE_FILTER_PASS
		grid.add_child(title)
		var top: float = g.catalog.metric_max(key)
		grid.add_child(GuideUI.bar(g.catalog.metric(id, key) / top if top > 0.0 else 0.0, GuideUI.BLUE, 170))
		grid.add_child(GuideUI.label(GuideUI.metric_text(key, g.catalog.metric(id, key)), 14))

	var traits: Dictionary = g.catalog.traits(id)
	var pair := GuideUI.row(10)
	_detail.add_child(pair)
	var good := GuideUI.card(pair, GuideText.t("detail.strengths"), GuideUI.CARD_BG, GuideUI.GOOD.darkened(0.4))
	good.name = "Strengths"
	_trait_lines(good, traits["strengths"], "strength", "▲", GuideUI.GOOD, "detail.none_strengths")
	var bad := GuideUI.card(pair, GuideText.t("detail.limits"), GuideUI.CARD_BG, GuideUI.WARN.darkened(0.4))
	bad.name = "Limits"
	_trait_lines(bad, traits["limits"], "limit", "▼", GuideUI.WARN, "detail.none_limits")

	var when := GuideUI.card(_detail, GuideText.t("detail.situations"))
	when.name = "Situations"
	for key in g.catalog.situations(id):
		when.add_child(GuideUI.body("• " + GuideText.t("situation." + String(key)), 14))
	when.add_child(GuideUI.body(GuideText.t("detail.derived_note",
		{"peers": g.catalog.peers(id).size(), "era": GuideText.era_name_for_unit(u, g.catalog)}), 12, GuideUI.DIM))

	_build_compare(id)


func _trait_lines(box: VBoxContainer, items: Array, kind: String, mark: String, colour: Color,
		none_key: String) -> void:
	if items.is_empty():
		box.add_child(GuideUI.body(GuideText.t(none_key), 14, GuideUI.DIM))
		return
	for item in items:
		var key := String(item["key"])
		var decimals := 1 if key in ["dps", "health_per_supply", "dps_per_100_supply"] else -1
		var text := GuideText.t("trait.%s.%s" % [kind, key], {"value": GuideText.num(float(item["value"]), decimals)})
		var line := GuideUI.row(6)
		line.add_child(GuideUI.label(mark, 14, colour))
		line.add_child(GuideUI.body(text, 14))
		box.add_child(line)


func _build_compare(id: String) -> void:
	var box := GuideUI.card(_detail, GuideText.t("detail.compare"))
	box.name = "Compare"
	var items: Array = [[GuideText.t("compare.none"), 0]]
	var ids: Array = g.catalog.unit_ids()
	var selected := 0
	for i in range(ids.size()):
		if ids[i] == id:
			continue
		items.append([GuideText.unit_name(g.catalog.unit(ids[i])), i + 1])
		if ids[i] == g.state["compare"]:
			selected = i + 1
	var picker := GuideUI.option(items, selected, func(choice: int) -> void:
		g.state["compare"] = String(ids[choice - 1]) if choice > 0 else ""
		if choice > 0:
			GuideMastery.shared().record_unit_compared()
		show_unit(id))
	picker.name = "ComparePicker"
	picker.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	picker.custom_minimum_size = Vector2(260, 0)
	box.add_child(picker)
	var other := String(g.state["compare"])
	if other == "" or other == id or g.catalog.unit(other).is_empty():
		return
	var a: Dictionary = g.catalog.unit(id)
	var b: Dictionary = g.catalog.unit(other)
	box.add_child(GuideUI.label(
		GuideText.t("compare.title", {"a": GuideText.unit_name(a), "b": GuideText.unit_name(b)}), 15))
	var grid := GridContainer.new()
	grid.name = "CompareTable"
	grid.columns = 4
	grid.add_theme_constant_override("h_separation", 18)
	grid.add_theme_constant_override("v_separation", 3)
	box.add_child(grid)
	grid.add_child(GuideUI.label("", 13))
	grid.add_child(GuideUI.label("%s A  %s" % [GuideUI.MARK_A, GuideText.unit_name(a)], 13, GuideUI.BLUE))
	grid.add_child(GuideUI.label("%s B  %s" % [GuideUI.MARK_B, GuideText.unit_name(b)], 13, GuideUI.ORANGE))
	grid.add_child(GuideUI.label("", 13))
	for r in g.catalog.compare(id, other):
		var key := String(r["key"])
		var winner := int(r["winner"])
		grid.add_child(GuideUI.label(GuideText.t("metric." + key), 13, GuideUI.DIM))
		grid.add_child(GuideUI.label(GuideUI.metric_text(key, r["a"]) + ("  ▲" if winner == -1 else ""), 13,
			GuideUI.BLUE if winner == -1 else GuideUI.INK))
		grid.add_child(GuideUI.label(GuideUI.metric_text(key, r["b"]) + ("  ▲" if winner == 1 else ""), 13,
			GuideUI.ORANGE if winner == 1 else GuideUI.INK))
		var verdict := GuideText.t("compare.neutral")
		if int(r["better"]) != 0:
			if winner == 0:
				verdict = GuideText.t("compare.even")
			else:
				verdict = "%s A" % GuideUI.MARK_A if winner == -1 else "%s B" % GuideUI.MARK_B
		grid.add_child(GuideUI.label(verdict, 13))
	box.add_child(GuideUI.body(GuideText.t("compare.legend"), 12, GuideUI.DIM))
