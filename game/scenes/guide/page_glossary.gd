extends VBoxContainer

## Field Guide - glossary. Every term the game and the guide use, searchable in the current
## language. The numbers inside the definitions are read from the game data.

const GuideText := preload("res://scripts/guide/guide_text.gd")
const GuideUI := preload("res://scripts/guide/guide_ui.gd")
const GuideMastery := preload("res://scripts/guide/guide_mastery.gd")
const CONTENT := "res://data/guide/guide_content.json"

var g
var _search: LineEdit
var _count: Label
var _grid: GridContainer
var _terms: Array = []


static func term_ids() -> Array:
	if not FileAccess.file_exists(CONTENT):
		return []
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(CONTENT))
	if typeof(parsed) != TYPE_DICTIONARY:
		return []
	return parsed.get("glossary", [])


func build(guide) -> void:
	g = guide
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	add_theme_constant_override("separation", 8)
	_terms = term_ids()
	GuideMastery.shared().record_glossary_visited()
	var top := GuideUI.row(10)
	add_child(top)
	_search = LineEdit.new()
	_search.name = "Search"
	_search.placeholder_text = GuideText.t("glossary.search")
	_search.custom_minimum_size = Vector2(380, 0)
	_search.clear_button_enabled = true
	_search.text = String(g.state["glossary"])
	_search.text_changed.connect(func(text: String) -> void:
		g.state["glossary"] = text
		refresh())
	top.add_child(_search)
	_count = GuideUI.label("", 13, GuideUI.DIM)
	_count.name = "Count"
	top.add_child(_count)
	var scroll := GuideUI.scroll()
	scroll.name = "Scroll"
	add_child(scroll)
	var margin := MarginContainer.new()
	margin.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	margin.add_theme_constant_override("margin_right", 12)
	scroll.add_child(margin)
	_grid = GridContainer.new()
	_grid.name = "Terms"
	_grid.columns = 2
	_grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_grid.add_theme_constant_override("h_separation", 10)
	_grid.add_theme_constant_override("v_separation", 10)
	margin.add_child(_grid)
	refresh()


func initial_focus() -> Control:
	return _search


func visible_terms() -> Array:
	var needle := String(g.state["glossary"]).strip_edges().to_lower()
	var out: Array = []
	for id in _terms:
		var title := GuideText.t("glossary.%s.title" % id)
		var text := GuideText.t("glossary.%s.body" % id, g.facts)
		if needle == "" or title.to_lower().contains(needle) or text.to_lower().contains(needle):
			out.append(id)
	return out


func refresh() -> void:
	GuideUI.clear(_grid)
	var shown := visible_terms()
	_count.text = GuideText.t("glossary.count", {"n": shown.size()})
	if shown.is_empty():
		var none := GuideUI.body(GuideText.t("glossary.none"), 14, GuideUI.DIM)
		none.name = "Empty"
		_grid.add_child(none)
		return
	for id in shown:
		var box := GuideUI.card(_grid, "")
		box.get_parent().name = "Term_" + String(id)
		box.add_child(GuideUI.label(GuideText.t("glossary.%s.title" % id), 17))
		box.add_child(GuideUI.body(GuideText.t("glossary.%s.body" % id, g.facts), 14, GuideUI.DIM))
