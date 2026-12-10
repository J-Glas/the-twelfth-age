extends SceneTree

## Rendered screenshots of the player guide's screens (player-experience lane).
##
## Needs a renderer, so it runs with a window - on a build machine inside a virtual display
## (Xvfb), never on the owner's desktop:
##
##   xvfb-run -a -s "-screen 0 1920x1080x24" $GODOT --path game --resolution 1280x720 \
##       --rendering-driver opengl3 --script res://tests/guide_capture.gd \
##       -- --out=reports/player_experience/screens/1280x720
##
## Arguments:
##   --out=DIR      output directory, relative to the project's parent directory
##   --only=NAME    capture one shot only (names below)

const SHOTS := [
	"guide_units", "guide_units_compare", "guide_units_filtered", "guide_eras", "guide_strategy_economy",
	"guide_strategy_reinforce", "guide_strategy_turrets", "guide_mastery", "guide_mastery_de",
	"guide_glossary", "guide_units_de", "guide_eras_de",
	"onboarding_objective", "onboarding_supplies", "onboarding_recruit", "onboarding_roles", "onboarding_controls",
	"onboarding_turrets", "onboarding_ready", "onboarding_recruit_de", "practice",
	"post_battle_analysis", "post_battle_analysis_de",
]
const GuideText := preload("res://scripts/guide/guide_text.gd")
const GuideMastery := preload("res://scripts/guide/guide_mastery.gd")
const PostBattleAnalyzer := preload("res://scripts/guide/post_battle_analyzer.gd")

var _out := "reports/player_experience/screens"
var _only := ""
var _queue: Array = []
var _current: Node = null
var _wait := 0
var _name := ""


func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--out="):
			_out = arg.split("=")[1]
		elif arg.begins_with("--only="):
			_only = arg.split("=")[1]
	_queue = SHOTS.duplicate() if _only == "" else [_only]
	var dir := ProjectSettings.globalize_path("res://").path_join("../").path_join(_out).simplify_path()
	DirAccess.make_dir_recursive_absolute(dir)
	_out = dir


func _process(_delta: float) -> bool:
	if _wait > 0:
		_wait -= 1
		if _wait == 0:
			_save()
		return false
	if _current != null:
		_current.queue_free()
		_current = null
		return false
	if _queue.is_empty():
		return true
	_name = String(_queue.pop_front())
	_build(_name)
	_wait = 12 if _name == "practice" else 4
	return false


func _save() -> void:
	var image := root.get_texture().get_image()
	var path := _out.path_join(_name + ".png")
	var error := image.save_png(path)
	print("%s %s (%dx%d)" % ["captured" if error == OK else "FAILED", path, image.get_width(), image.get_height()])


func _build(shot: String) -> void:
	GuideText.ensure_loaded()
	GuideText.set_language("de" if shot.ends_with("_de") else "en")
	if shot.begins_with("guide"):
		var guide: Control = load("res://scenes/guide/field_guide.tscn").instantiate()
		var tab := shot.trim_prefix("guide_").trim_suffix("_de").get_slice("_", 0)
		root.add_child(guide)
		_current = guide
		match shot.trim_suffix("_de"):
			"guide_units_compare":
				guide.state["unit"] = "arcane_paladin"
				guide.state["compare"] = "arcane_automaton"
				guide.show_tab("units")
				var scroll: ScrollContainer = guide.find_child("DetailScroll", true, false)
				scroll.set_deferred("scroll_vertical", 100000)
			"guide_units_filtered":
				guide.state["role_filter"] = "ranged"
				guide.state["sort"] = "dps"
				guide.state["desc"] = true
				guide.state["unit"] = "orbital_railgun"
				guide.show_tab("units")
			"guide_eras":
				guide.state["era"] = 2
				guide.show_tab("eras")
			"guide_strategy_economy":
				guide.state["lesson"] = "economy"
				guide.show_tab("strategy")
			"guide_strategy_reinforce":
				guide.state["lesson"] = "reinforce"
				guide.show_tab("strategy")
			"guide_strategy_turrets":
				guide.state["lesson"] = "turrets"
				guide.state["calc_era"] = 2
				guide.show_tab("strategy")
			"guide_mastery":
				GuideMastery.configure_shared("user://capture_mastery.json", false)
				GuideMastery.shared().reset_progress()
				GuideMastery.shared().record_onboarding_completed()
				GuideMastery.shared().record_practice_goal("train")
				GuideMastery.shared().record_practice_goal("ranged")
				GuideMastery.shared().record_practice_goal("experience")
				GuideMastery.shared().record_lesson_read("economy")
				GuideMastery.shared().record_lesson_read("timing")
				GuideMastery.shared().record_era_studied(0)
				GuideMastery.shared().record_era_studied(1)
				GuideMastery.shared().record_unit_compared()
				guide.show_tab("mastery")
			"guide_glossary":
				guide.show_tab("glossary")
			_:
				guide.show_tab(tab)
		return
	if shot.begins_with("post_battle_analysis"):
		var pba: Control = load("res://scenes/guide/post_battle_analysis.tscn").instantiate()
		var sample_snap := {
			"time": 112.0, "ended": true, "result": "defeat",
			"sides": {
				"player": {"era": 0, "era_name": "Stone Age", "supplies": 340.0, "experience": 85.0,
					"units": 0, "turrets": 0, "trained": 7, "kills": 3, "lost": 7,
					"base_health": 0, "base_max_health": 1200},
				"enemy": {"era": 1, "era_name": "Classical Age", "supplies": 120.0, "experience": 210.0,
					"units": 4, "turrets": 1, "trained": 10, "kills": 7, "lost": 3,
					"base_health": 1040, "base_max_health": 1800},
			},
		}
		pba.load_report(PostBattleAnalyzer.analyze_snapshot(sample_snap, {"mistake_counts": {"unprotected_ranged": 2}}))
		root.add_child(pba)
		_current = pba
		return
	if shot.begins_with("onboarding"):
		var step := shot.trim_prefix("onboarding_").trim_suffix("_de")
		var ob: Control = load("res://scenes/guide/onboarding.tscn").instantiate()
		root.add_child(ob)
		_current = ob
		ob.go_to(ob.step_ids().find(step))
		return
	if shot == "practice":
		var practice: Node = load("res://scenes/guide/practice.tscn").instantiate()
		root.add_child(practice)
		_current = practice
