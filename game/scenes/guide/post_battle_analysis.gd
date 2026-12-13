extends Control

## Post-Battle Educational Analysis screen (player-experience lane, Phase D).
##
## Displays measured match data from `Battle.snapshot()`, inferred tactical takeaways with
## direct Field Guide lesson links, and explicit telemetry boundaries. Strictly read-only
## and educational; can run standalone or embedded over Guided Practice.

signal closed

const GuideText := preload("res://scripts/guide/guide_text.gd")
const GuideUI := preload("res://scripts/guide/guide_ui.gd")
const GuideCatalog := preload("res://scripts/guide/guide_catalog.gd")
const PostBattleAnalyzer := preload("res://scripts/guide/post_battle_analyzer.gd")
const FieldGuideScript := preload("res://scenes/guide/field_guide.gd")
const FIELD_GUIDE_SCENE := "res://scenes/guide/field_guide.tscn"
const MENU_SCENE := "res://scenes/main_menu.tscn"

static var pending_report: Dictionary = {}
static var return_scene: String = MENU_SCENE

var embedded: bool = false
var report: Dictionary = {}
var _frame: Control = null


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	theme = GuideUI.theme()
	GuideText.ensure_loaded()
	if report.is_empty() and not pending_report.is_empty():
		report = pending_report.duplicate(true)
		pending_report = {}
	var bg := ColorRect.new()
	bg.color = Color(0.05, 0.055, 0.075, 0.96 if embedded else 1.0)
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	bg.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(bg)
	_build()


func load_report(new_report: Dictionary) -> void:
	report = new_report.duplicate(true)
	if is_inside_tree():
		_build()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_ESCAPE:
			_close()
			get_viewport().set_input_as_handled()


func _build() -> void:
	if _frame != null:
		remove_child(_frame)
		_frame.queue_free()
	var margin := MarginContainer.new()
	margin.name = "AnalysisFrame"
	margin.set_anchors_preset(Control.PRESET_FULL_RECT)
	for side in ["left", "right"]:
		margin.add_theme_constant_override("margin_" + side, 36)
	margin.add_theme_constant_override("margin_top", 20)
	margin.add_theme_constant_override("margin_bottom", 16)
	add_child(margin)
	_frame = margin

	var root := GuideUI.column(10)
	margin.add_child(root)

	# Header
	var header := GuideUI.row(12)
	root.add_child(header)
	var titles := GuideUI.column(2)
	header.add_child(titles)
	titles.add_child(GuideUI.kicker(GuideText.t("pba.kicker")))
	var title := GuideUI.heading(GuideText.t("pba.title"), 30)
	title.name = "AnalysisTitle"
	titles.add_child(title)
	var lang_btn := GuideUI.button("%s: %s" % [GuideText.t("lang.label"),
		GuideText.t("lang.name." + GuideText.language)], _toggle_language, Vector2(0, 38))
	lang_btn.name = "Language"
	header.add_child(lang_btn)
	var close_btn := GuideUI.button(GuideText.t("nav.close" if embedded else "nav.back"),
		_close, Vector2(0, 38))
	close_btn.name = "Close"
	header.add_child(close_btn)

	var scroll := GuideUI.scroll()
	root.add_child(scroll)
	var body := GuideUI.column(12)
	body.name = "AnalysisBody"
	scroll.add_child(body)

	if not bool(report.get("ok", false)):
		var err_card := GuideUI.card(body, GuideText.t("pba.unavailable"), GuideUI.CARD_BG, GuideUI.WARN)
		err_card.name = "ErrorCard"
		var err_key := String(report.get("error_key", "pba.err.no_battle"))
		err_card.add_child(GuideUI.body(GuideText.t(err_key), 15, GuideUI.WARN))
		close_btn.grab_focus()
		return

	var measured: Dictionary = report["measured"]
	var p: Dictionary = measured["player"]
	var e: Dictionary = measured["enemy"]
	var res_str := String(report["result"])
	var res_color: Color = GuideUI.BLUE
	if res_str == "victory":
		res_color = GuideUI.GOOD
	elif res_str == "defeat":
		res_color = GuideUI.WARN

	# Verdict banner
	var cat := GuideCatalog.create()
	var p_era_lbl := String(p["era_name"])
	if cat.ok() and not cat.era(int(p["era"])).is_empty():
		p_era_lbl = GuideText.era_name(cat.era(int(p["era"])))
	var e_era_lbl := String(e["era_name"])
	if cat.ok() and not cat.era(int(e["era"])).is_empty():
		e_era_lbl = GuideText.era_name(cat.era(int(e["era"])))
	var verdict := GuideUI.card(body, GuideText.t("pba.verdict." + res_str), GuideUI.CARD_BG, res_color)
	verdict.name = "VerdictCard"
	verdict.add_child(GuideUI.body(GuideText.t("pba.duration", {
		"seconds": int(round(float(measured["duration_s"]))),
		"player_era": p_era_lbl,
		"enemy_era": e_era_lbl,
	}), 14, GuideUI.DIM))

	# 1. MEASURED section
	var meas_card := GuideUI.card(body, GuideText.t("pba.section.measured"), GuideUI.CARD_BG, GuideUI.BLUE.darkened(0.35))
	meas_card.name = "MeasuredCard"
	var meas_head := GuideUI.row(8)
	meas_head.add_child(GuideUI.chip(GuideText.t("pba.badge.measured"), GuideUI.BLUE))
	meas_head.add_child(GuideUI.body(GuideText.t("pba.measured_note"), 13, GuideUI.DIM))
	meas_card.add_child(meas_head)

	var grid := GridContainer.new()
	grid.columns = 3
	grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	grid.add_theme_constant_override("h_separation", 18)
	grid.add_theme_constant_override("v_separation", 6)
	meas_card.add_child(grid)
	_grid_row(grid, GuideText.t("pba.col.metric"), GuideText.t("pba.col.player"),
		GuideText.t("pba.col.enemy"), GuideUI.DIM)
	_grid_row(grid, GuideText.t("pba.row.era"),
		"%s (%d)" % [p_era_lbl, int(p["era"]) + 1],
		"%s (%d)" % [e_era_lbl, int(e["era"]) + 1])
	_grid_row(grid, GuideText.t("pba.row.base_hp"),
		"%d / %d" % [p["base_health"], p["base_max_health"]],
		"%d / %d" % [e["base_health"], e["base_max_health"]])
	_grid_row(grid, GuideText.t("pba.row.trained"), str(p["trained"]), str(e["trained"]))
	_grid_row(grid, GuideText.t("pba.row.kills"), str(p["kills"]), str(e["kills"]))
	_grid_row(grid, GuideText.t("pba.row.lost"), str(p["lost"]), str(e["lost"]))
	_grid_row(grid, GuideText.t("pba.row.turrets"), str(p["turrets"]), str(e["turrets"]))
	_grid_row(grid, GuideText.t("pba.row.supplies"),
		GuideText.num(float(p["supplies"]), 0), GuideText.num(float(e["supplies"]), 0))
	_grid_row(grid, GuideText.t("pba.row.experience"),
		GuideText.num(float(p["experience"]), 0), GuideText.num(float(e["experience"]), 0))

	# 2. INFERRED section
	var inf_card := GuideUI.card(body, GuideText.t("pba.section.inferred"), GuideUI.CARD_BG, GuideUI.ORANGE.darkened(0.35))
	inf_card.name = "InferredCard"
	var inf_head := GuideUI.row(8)
	inf_head.add_child(GuideUI.chip(GuideText.t("pba.badge.inferred"), GuideUI.ORANGE))
	inf_head.add_child(GuideUI.body(GuideText.t("pba.inferred_note"), 13, GuideUI.DIM))
	inf_card.add_child(inf_head)
	var first_focus: Control = null
	for item in report["inferred"]:
		var sev := String(item["severity"])
		var col: Color = GuideUI.GOOD if sev == "good" else (GuideUI.WARN if sev == "warn" else GuideUI.BLUE)
		var row := GuideUI.row(10)
		row.name = "Insight_" + String(item["id"])
		inf_card.add_child(row)
		var mark := "✓" if sev == "good" else ("!" if sev == "warn" else "i")
		var severity_mark := GuideUI.label("%s %s" % [mark, GuideText.t("pba.severity." + sev)],
			14, col)
		severity_mark.name = "SeverityMark"
		row.add_child(severity_mark)
		var info := GuideUI.column(2)
		row.add_child(info)
		info.add_child(GuideUI.label(GuideText.t(String(item["title_key"]), item["vars"]), 15, col))
		info.add_child(GuideUI.body(GuideText.t(String(item["body_key"]), item["vars"]), 13, GuideUI.INK))
		var lid := String(item.get("lesson", ""))
		if lid != "":
			var btn := GuideUI.button(GuideText.t("pba.open_lesson"), func() -> void:
				_open_lesson(lid), Vector2(140, 34))
			btn.name = "LessonLink_" + lid
			row.add_child(btn)
			if first_focus == null:
				first_focus = btn

	# 3. NOT MEASURED (telemetry limits)
	var lim_card := GuideUI.card(body, GuideText.t("pba.section.limits"))
	lim_card.name = "LimitsCard"
	var lim_head := GuideUI.row(8)
	lim_head.add_child(GuideUI.chip(GuideText.t("pba.badge.not_measured"), GuideUI.DIM))
	lim_head.add_child(GuideUI.body(GuideText.t("pba.limits_note"), 13, GuideUI.DIM))
	lim_card.add_child(lim_head)
	for key in report["not_measured"]:
		lim_card.add_child(GuideUI.body("• " + GuideText.t(String(key)), 13, GuideUI.DIM))

	(first_focus if first_focus != null else close_btn).grab_focus()


func _grid_row(grid: GridContainer, a: String, b: String, c: String, color: Color = GuideUI.INK) -> void:
	var la := GuideUI.label(a, 14, color)
	la.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	grid.add_child(la)
	var lb := GuideUI.label(b, 14, GuideUI.BLUE if color == GuideUI.INK else color)
	lb.custom_minimum_size = Vector2(150, 0)
	grid.add_child(lb)
	var lc := GuideUI.label(c, 14, GuideUI.ORANGE if color == GuideUI.INK else color)
	lc.custom_minimum_size = Vector2(150, 0)
	grid.add_child(lc)


func _open_lesson(lesson_id: String) -> void:
	FieldGuideScript.pending = {"tab": "strategy", "lesson": lesson_id}
	if embedded:
		var packed: PackedScene = load(FIELD_GUIDE_SCENE)
		var overlay := packed.instantiate()
		overlay.embedded = true
		add_child(overlay)
	else:
		FieldGuideScript.return_scene = return_scene
		get_tree().change_scene_to_file(FIELD_GUIDE_SCENE)


func _toggle_language() -> void:
	GuideText.set_language(GuideText.next_language())
	_build()


func _close() -> void:
	if embedded:
		closed.emit()
		queue_free()
	else:
		get_tree().change_scene_to_file(return_scene)
