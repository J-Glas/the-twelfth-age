extends ScrollContainer

## Field Guide - Player Mastery (player-experience lane, Phase C).
##
## Personal educational progress tracker: learning milestones, completed tutorial & practice
## objectives, discovered strategic concepts, recommended lessons, and replayable goals.
## Strictly educational — no combat rewards, currencies, or unlocks.

const GuideText := preload("res://scripts/guide/guide_text.gd")
const GuideUI := preload("res://scripts/guide/guide_ui.gd")
const GuideMastery := preload("res://scripts/guide/guide_mastery.gd")
const CONTENT := "res://data/guide/guide_content.json"
const PRACTICE_SCENE := "res://scenes/guide/practice.tscn"
const ONBOARDING_SCENE := "res://scenes/guide/onboarding.tscn"

var g
var mastery: RefCounted
var _root: VBoxContainer
var _first_focus: Control = null
var _confirm_reset: bool = false


func build(guide) -> void:
	g = guide
	mastery = GuideMastery.shared()
	horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	size_flags_horizontal = Control.SIZE_EXPAND_FILL
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	follow_focus = false
	var margin := MarginContainer.new()
	margin.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	margin.add_theme_constant_override("margin_right", 12)
	add_child(margin)
	_root = GuideUI.column(12)
	_root.name = "MasteryRoot"
	margin.add_child(_root)
	_rebuild()


func initial_focus() -> Control:
	return _first_focus


func _manifest() -> Dictionary:
	if not FileAccess.file_exists(CONTENT):
		return {}
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(CONTENT))
	return parsed if typeof(parsed) == TYPE_DICTIONARY else {}


func _rebuild() -> void:
	GuideUI.clear(_root)
	_first_focus = null
	var manifest := _manifest()
	var goals: Array = manifest.get("practice_goals", [])
	var lessons: Array = manifest.get("lessons", [])
	var eras_total: int = g.catalog.era_count() if g != null and g.catalog != null else 5
	var sum: Dictionary = mastery.summary(goals.size(), lessons.size(), eras_total)

	# Header & educational scope note
	var head := GuideUI.row(12)
	_root.add_child(head)
	var titles := GuideUI.column(4)
	head.add_child(titles)
	var title := GuideUI.heading(GuideText.t("mastery.title"), 28)
	title.name = "MasteryTitle"
	titles.add_child(title)
	titles.add_child(GuideUI.body(GuideText.t("mastery.subtitle"), 14, GuideUI.DIM))

	# Overall progress bar + tiles
	var overview := GuideUI.card(_root, GuideText.t("mastery.progress_title"))
	overview.name = "Overview"
	var pct_row := GuideUI.row(10)
	overview.add_child(pct_row)
	var overall_bar := GuideUI.bar(float(sum["overall_fraction"]), GuideUI.BLUE, 320.0, 12.0)
	overall_bar.name = "OverallBar"
	pct_row.add_child(overall_bar)
	pct_row.add_child(GuideUI.label(GuideText.pct(float(sum["overall_fraction"])), 16, GuideUI.BLUE))

	var tiles := GuideUI.row(10)
	overview.add_child(tiles)
	_tile(tiles, GuideText.t("mastery.stat.milestones"), "%d / %d" % [sum["milestones_done"], sum["milestones_total"]])
	_tile(tiles, GuideText.t("mastery.stat.goals"), "%d / %d" % [sum["goals_done"], sum["goals_total"]])
	_tile(tiles, GuideText.t("mastery.stat.lessons"), "%d / %d" % [sum["lessons_done"], sum["lessons_total"]])
	_tile(tiles, GuideText.t("mastery.stat.eras"), "%d / %d" % [sum["eras_done"], sum["eras_total"]])

	# Recommended lessons
	var recs: Array = mastery.recommended_lessons(lessons, 3)
	var rec_card := GuideUI.card(_root, GuideText.t("mastery.recommended"), GuideUI.CARD_BG, GuideUI.BLUE.darkened(0.35))
	rec_card.name = "Recommended"
	if recs.is_empty():
		rec_card.add_child(GuideUI.body(GuideText.t("mastery.all_done"), 14, GuideUI.GOOD))
	else:
		for item in recs:
			var lid := String(item["lesson"])
			var row := GuideUI.row(10)
			rec_card.add_child(row)
			var info := GuideUI.column(2)
			row.add_child(info)
			info.add_child(GuideUI.label(GuideText.t("lesson.%s.title" % lid), 15))
			info.add_child(GuideUI.body(GuideText.t(String(item["reason"])), 13, GuideUI.DIM))
			var open_btn := GuideUI.button(GuideText.t("mastery.open_lesson"), func() -> void:
				if g != null and g.has_method("open_lesson"):
					g.open_lesson(lid), Vector2(140, 34))
			open_btn.name = "Rec_" + lid
			row.add_child(open_btn)
			if _first_focus == null:
				_first_focus = open_btn

	# Two-column body: Milestones & Practice Checklist
	var cols := GuideUI.row(12)
	_root.add_child(cols)

	var ms_card := GuideUI.card(cols, GuideText.t("mastery.milestones"))
	ms_card.name = "Milestones"
	for m in mastery.milestones(goals.size(), eras_total):
		var mid := String(m["id"])
		var done_flag := bool(m["done"])
		var line := GuideUI.row(8)
		line.name = "Milestone_" + mid
		line.add_child(GuideUI.label("☑" if done_flag else "☐", 15, GuideUI.GOOD if done_flag else GuideUI.DIM))
		var col := GuideUI.column(1)
		line.add_child(col)
		col.add_child(GuideUI.label(GuideText.t("mastery.ms.%s.title" % mid), 14, GuideUI.GOOD if done_flag else GuideUI.INK))
		col.add_child(GuideUI.body(GuideText.t("mastery.ms.%s.desc" % mid), 12, GuideUI.DIM))
		ms_card.add_child(line)

	var goals_card := GuideUI.card(cols, GuideText.t("mastery.checklist"))
	goals_card.name = "Checklist"
	for goal in goals:
		var gid := String(goal)
		var count: int = mastery.goal_count(gid)
		var done_flag := count > 0
		var line := GuideUI.row(8)
		line.name = "GoalCheck_" + gid
		line.add_child(GuideUI.label("☑" if done_flag else "☐", 15, GuideUI.GOOD if done_flag else GuideUI.DIM))
		var lbl := GuideUI.label(GuideText.t("pr.goal." + gid), 14, GuideUI.INK if done_flag else GuideUI.DIM)
		lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		line.add_child(lbl)
		if count > 0:
			line.add_child(GuideUI.chip("×%d" % count, GuideUI.BLUE))
		goals_card.add_child(line)

	# Action bar: replayable goals + reset with confirmation
	var actions := GuideUI.row(10)
	actions.name = "Actions"
	_root.add_child(actions)
	if g != null and not bool(g.embedded):
		var replay_ob := GuideUI.button(GuideText.t("mastery.replay_briefing"), func() -> void:
			get_tree().change_scene_to_file(ONBOARDING_SCENE), Vector2(0, 38))
		replay_ob.name = "ReplayBriefing"
		actions.add_child(replay_ob)
		if _first_focus == null:
			_first_focus = replay_ob
		var start_pr := GuideUI.button(GuideText.t("mastery.start_practice"), func() -> void:
			get_tree().change_scene_to_file(PRACTICE_SCENE), Vector2(0, 38))
		start_pr.name = "StartPractice"
		GuideUI.UI.accent_button(start_pr, GuideUI.BLUE)
		actions.add_child(start_pr)

	var spacer := Control.new()
	spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	actions.add_child(spacer)

	if not _confirm_reset:
		var reset_btn := GuideUI.button(GuideText.t("mastery.reset"), func() -> void:
			_confirm_reset = true
			_rebuild(), Vector2(0, 38))
		reset_btn.name = "ResetProgress"
		actions.add_child(reset_btn)
		if _first_focus == null:
			_first_focus = reset_btn
	else:
		var confirm_btn := GuideUI.button(GuideText.t("mastery.reset_confirm"), func() -> void:
			mastery.reset_progress()
			_confirm_reset = false
			_rebuild(), Vector2(0, 38))
		confirm_btn.name = "ConfirmReset"
		GuideUI.UI.accent_button(confirm_btn, GuideUI.ORANGE)
		actions.add_child(confirm_btn)
		var cancel_btn := GuideUI.button(GuideText.t("mastery.reset_cancel"), func() -> void:
			_confirm_reset = false
			_rebuild(), Vector2(0, 38))
		cancel_btn.name = "CancelReset"
		actions.add_child(cancel_btn)
		if _first_focus == null:
			_first_focus = cancel_btn


func _tile(parent: Node, title: String, value: String) -> void:
	var box := GuideUI.card(parent, title)
	box.add_child(GuideUI.label(value, 18))
