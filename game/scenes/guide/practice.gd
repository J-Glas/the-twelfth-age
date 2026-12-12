extends Node

## Guided practice (player-experience lane): the real battle against the standard AI, with an
## intelligent read-only coach panel that tracks beginner goals, detects common mistakes,
## explains refused actions, and gives recovery hints without touching battle rules or AI.
##
## Every key and button of the HUD works as usual, Escape included. F1 folds/restores the
## coach. All coach buttons use FOCUS_NONE so keyboard focus never leaves the battle HUD.

const GuideCatalog := preload("res://scripts/guide/guide_catalog.gd")
const GuideText := preload("res://scripts/guide/guide_text.gd")
const GuideUI := preload("res://scripts/guide/guide_ui.gd")
const GuideMastery := preload("res://scripts/guide/guide_mastery.gd")
const PracticeCoach := preload("res://scripts/guide/practice_coach.gd")
const PostBattleAnalyzer := preload("res://scripts/guide/post_battle_analyzer.gd")
const ANALYSIS_SCENE := "res://scenes/guide/post_battle_analysis.tscn"
const CONTENT := "res://data/guide/guide_content.json"
const BATTLE_SCENE := "res://scenes/battle.tscn"
const MENU_SCENE := "res://scenes/main_menu.tscn"
const POLL_SECONDS := 0.25
const COACH_LAYER := 5

## Where "End practice" leads.
static var return_scene: String = MENU_SCENE

var battle: Node = null
var catalog: RefCounted
var coach: RefCounted
var facts: Dictionary = {}
var goals: Array = []
var done: Dictionary = {}
var collapsed: bool = false
var dismissed: bool = false

var _layer: CanvasLayer
var _panel: PanelContainer
var _body: VBoxContainer
var _poll: float = 0.0
var _side: int = 0


func _ready() -> void:
	GuideText.ensure_loaded()
	catalog = GuideCatalog.create()
	facts = catalog.facts() if catalog.ok() else {}
	goals = _goal_ids()
	coach = PracticeCoach.new()
	coach.setup(goals)
	done = coach.done
	var packed: PackedScene = load(BATTLE_SCENE)
	battle = packed.instantiate()
	battle.name = "Battle"
	add_child(battle)
	_side = int(battle.get("SIDE_PLAYER")) if battle.get("SIDE_PLAYER") != null else 0
	if battle.has_signal("match_ended"):
		battle.match_ended.connect(func(match_result: String) -> void:
			GuideMastery.shared().record_practice_run()
			coach.on_match_ended(match_result, facts, catalog, battle, _side)
			_rebuild())
	if battle.has_signal("refused"):
		battle.refused.connect(func(refused_side: int, reason: String) -> void:
			if coach.on_refused(refused_side, reason, _side, battle, catalog, facts):
				_rebuild())
	_layer = CanvasLayer.new()
	_layer.name = "Coach"
	_layer.layer = COACH_LAYER
	add_child(_layer)
	coach.refresh_advice(battle, catalog, facts, _side)
	_rebuild()


static func _goal_ids() -> Array:
	if not FileAccess.file_exists(CONTENT):
		return []
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(CONTENT))
	if typeof(parsed) != TYPE_DICTIONARY:
		return []
	return parsed.get("practice_goals", [])


func _process(delta: float) -> void:
	_poll -= delta
	if _poll > 0.0 or battle == null or not is_instance_valid(battle):
		return
	_poll = POLL_SECONDS
	var prev_done := done.keys()
	if coach.poll(battle, catalog, facts, _side):
		for gid in done.keys():
			if not prev_done.has(gid):
				GuideMastery.shared().record_practice_goal(String(gid))
		_rebuild()


func goal_met(goal: String) -> bool:
	return coach.goal_met(goal, battle, catalog, _side)


func next_goal() -> String:
	return coach.next_goal()


func toggle() -> void:
	if dismissed:
		dismissed = false
		collapsed = false
	else:
		collapsed = not collapsed
	coach.collapsed = collapsed
	coach.dismissed = dismissed
	_rebuild()


func dismiss_coach() -> void:
	dismissed = true
	collapsed = true
	coach.dismissed = true
	coach.collapsed = true
	_rebuild()


func restart_practice() -> void:
	if battle != null and is_instance_valid(battle) and battle.has_method("restart"):
		battle.restart()
		coach.reset()
		coach.refresh_advice(battle, catalog, facts, _side)
		_rebuild()


func end_practice() -> void:
	var target := return_scene
	return_scene = MENU_SCENE
	get_tree().change_scene_to_file(target)


func _rebuild() -> void:
	if _panel != null:
		_layer.remove_child(_panel)
		_panel.queue_free()
	_panel = PanelContainer.new()
	_panel.name = "CoachPanel"
	_panel.theme = GuideUI.theme()
	var border := GuideUI.WARN.darkened(0.15) if coach.active_advice_kind in ["recovery", "mistake", "refusal"] \
		else GuideUI.BLUE.darkened(0.3)
	_panel.add_theme_stylebox_override("panel", GuideUI.UI.ink_box(Color(0.075, 0.082, 0.11, 0.93), border, 2, 4))
	_panel.anchor_left = 1.0
	_panel.anchor_right = 1.0
	_panel.offset_right = -14.0
	_panel.offset_left = -168.0 if dismissed else -336.0
	_panel.offset_top = 14.0
	_panel.mouse_filter = Control.MOUSE_FILTER_STOP
	_layer.add_child(_panel)
	_body = GuideUI.column(4)
	_panel.add_child(_body)

	if dismissed:
		var restore := _small_button(GuideText.t("pr.show"), toggle)
		restore.name = "Restore"
		_body.add_child(restore)
		return

	var head := GuideUI.row(6)
	_body.add_child(head)
	var title := GuideUI.label(GuideText.t("pr.title"), 12, GuideUI.ORANGE)
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	head.add_child(title)
	var fold := _small_button(GuideText.t("pr.show" if collapsed else "pr.hide"), toggle)
	fold.name = "Fold"
	head.add_child(fold)
	if not collapsed:
		var dismiss_btn := _small_button(GuideText.t("pr.dismiss"), dismiss_coach)
		dismiss_btn.name = "Dismiss"
		head.add_child(dismiss_btn)
	if collapsed:
		return

	var second := GuideUI.row(6)
	_body.add_child(second)
	var progress := GuideUI.label(
		GuideText.t("pr.progress", {"done": done.size(), "total": goals.size()}), 12, GuideUI.DIM)
	progress.name = "Progress"
	progress.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	second.add_child(progress)
	var restart_btn := _small_button(GuideText.t("pr.restart"), restart_practice)
	restart_btn.name = "Restart"
	second.add_child(restart_btn)
	var end := _small_button(GuideText.t("pr.end"), end_practice)
	end.name = "End"
	second.add_child(end)

	var tint: Color = GuideUI.GOOD if done.size() >= goals.size() else GuideUI.BLUE
	var bar := GuideUI.bar(coach.progress_fraction(), tint, 304.0, 6.0)
	bar.name = "ProgressBar"
	_body.add_child(bar)

	var active_goal := next_goal()
	for goal in goals:
		var gid := String(goal)
		var met := done.has(gid)
		var is_next := (not met and gid == active_goal)
		var line := GuideUI.row(6)
		line.name = "Goal_" + gid
		var mark := "☑" if met else ("▶" if is_next else "☐")
		var mark_colour: Color = GuideUI.GOOD if met else (GuideUI.BLUE if is_next else GuideUI.DIM)
		line.add_child(GuideUI.label(mark, 14, mark_colour))
		var lbl := GuideUI.label(GuideText.t("pr.goal." + gid), 13, GuideUI.DIM if met else GuideUI.INK)
		lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		line.add_child(lbl)
		_body.add_child(line)

	var badge_key: String = "pr.badge." + String(coach.active_advice_kind)
	var badge_colour: Color = GuideUI.GOOD if String(coach.active_advice_kind) == "done" \
		else (GuideUI.WARN if String(coach.active_advice_kind) in ["mistake", "recovery", "refusal"] else GuideUI.ORANGE)
	var badge := GuideUI.label(GuideText.t(badge_key), 11, badge_colour)
	badge.name = "AdviceBadge"
	_body.add_child(badge)

	var hint_colour: Color = GuideUI.WARN if String(coach.active_advice_kind) in ["mistake", "recovery", "refusal"] \
		else (GuideUI.GOOD if String(coach.active_advice_kind) == "done" else GuideUI.BLUE.lightened(0.2))
	var hint := GuideUI.body(String(coach.active_advice_text), 12, hint_colour)
	hint.name = "Hint"
	_body.add_child(hint)

	if String(coach.recovery_banner_text) != "":
		var rec := GuideUI.body(String(coach.recovery_banner_text), 12, GuideUI.WARN)
		rec.name = "Recovery"
		_body.add_child(rec)

	if String(coach.result) != "":
		var analysis_btn := _small_button(GuideText.t("pr.analysis"), open_analysis)
		analysis_btn.name = "OpenAnalysis"
		_body.add_child(analysis_btn)


func open_analysis() -> Control:
	if _layer.get_node_or_null("PostBattleAnalysis") != null:
		return _layer.get_node("PostBattleAnalysis")
	var packed: PackedScene = load(ANALYSIS_SCENE)
	var overlay: Control = packed.instantiate()
	overlay.name = "PostBattleAnalysis"
	overlay.embedded = true
	overlay.load_report(PostBattleAnalyzer.analyze_battle(battle, coach, facts))
	_layer.add_child(overlay)
	return overlay


func _small_button(text: String, action: Callable) -> Button:
	# Not focusable: the HUD's keys must keep working while the coach is on screen.
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_size_override("font_size", 12)
	b.pressed.connect(action)
	return b


func hint_text() -> String:
	var hint := _body.get_node_or_null("Hint") as Label if _body != null else null
	return hint.text if hint != null else ""


func recovery_text() -> String:
	var rec := _body.get_node_or_null("Recovery") as Label if _body != null else null
	return rec.text if rec != null else ""


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and (event as InputEventKey).keycode == KEY_F1:
		get_viewport().set_input_as_handled()
		toggle()
