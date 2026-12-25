extends RefCounted

## Standalone educational Player Mastery model & scoped persistence (player-experience lane, Phase C).
##
## Tracks purely educational progress: onboarding completion, guided practice objectives,
## studied eras, read strategy lessons, unit comparisons, and derived learning milestones.
##
## Explicitly NOT gameplay progression: grants zero currencies, rewards, unlocks, or combat
## modifiers. Persists exclusively to `user://guide_mastery.json` (overridable for tests)
## with schema versioning, v1->v2 migration, corruption recovery, and clean reset.

const SCHEMA_VERSION := 2
## This script's own path, declared once: three `load()` calls with the same literal made
## the file a "duplicated load" finding, and a path typed three times is three chances
## to type it wrong.
const SELF_PATH := "res://scripts/guide/guide_mastery.gd"

const DEFAULT_PATH := "user://guide_mastery.json"
const MAX_PROFILE_BYTES := 64 * 1024
const MILESTONE_IDS := [
	"briefing",
	"practice_basics",
	"practice_all",
	"era_scholar",
	"strategist",
	"comparator",
]

static var _shared: RefCounted = null
static var _shared_path: String = DEFAULT_PATH

var storage_path: String = DEFAULT_PATH
var persistence_enabled: bool = true
var last_error: String = ""
var migrated_from: int = 0
var state: Dictionary = {}


static func shared() -> RefCounted:
	if _shared == null:
		var script: GDScript = load(SELF_PATH)
		_shared = script.new()
		_shared.storage_path = _shared_path
		_shared.load_from_disk()
	return _shared


static func configure_shared(path: String, enable_persistence: bool = true) -> RefCounted:
	_shared_path = path
	var script: GDScript = load(SELF_PATH)
	_shared = script.new()
	_shared.storage_path = path
	_shared.persistence_enabled = enable_persistence
	_shared.load_from_disk()
	return _shared


static func reset_shared() -> void:
	_shared = null
	_shared_path = DEFAULT_PATH


static func create(path: String = "", enable_persistence: bool = false) -> RefCounted:
	var script: GDScript = load(SELF_PATH)
	var inst = script.new()
	inst.storage_path = path if path != "" else DEFAULT_PATH
	inst.persistence_enabled = enable_persistence
	if enable_persistence and path != "":
		inst.load_from_disk()
	else:
		inst.state = inst.default_state()
	return inst


func _init() -> void:
	state = default_state()


func default_state() -> Dictionary:
	return {
		"schema_version": SCHEMA_VERSION,
		"onboarding_completed": false,
		"onboarding_replays": 0,
		"practice_runs": 0,
		"practice_goals": {},
		"lessons_read": [],
		"eras_studied": [],
		"units_compared": 0,
		"glossary_visited": false,
	}


func load_from_disk() -> bool:
	last_error = ""
	migrated_from = 0
	if not persistence_enabled or storage_path == "" or not FileAccess.file_exists(storage_path):
		state = default_state()
		return true
	var file := FileAccess.open(storage_path, FileAccess.READ)
	if file == null:
		last_error = "cannot read mastery file"
		state = default_state()
		return false
	var data := file.get_buffer(MAX_PROFILE_BYTES + 1)
	file.close()
	if data.size() > MAX_PROFILE_BYTES:
		last_error = "mastery file exceeds size limit"
		state = default_state()
		return false
	var raw := data.get_string_from_utf8()
	if raw.strip_edges() == "":
		last_error = "empty mastery file"
		state = default_state()
		return false
	var json := JSON.new()
	if json.parse(raw) != OK:
		last_error = "invalid JSON (line %d)" % json.get_error_line()
		state = default_state()
		return false
	if typeof(json.data) != TYPE_DICTIONARY:
		last_error = "mastery root is not an object"
		state = default_state()
		return false
	var loaded: Dictionary = json.data
	var ver := int(loaded.get("schema_version", 0))
	if ver == 1:
		state = _migrate_v1(loaded)
		migrated_from = 1
		save_to_disk()
		return true
	if ver != SCHEMA_VERSION:
		last_error = "unsupported schema_version: %s" % str(loaded.get("schema_version", "missing"))
		state = default_state()
		return false
	state = _sanitize(loaded)
	return true


func _migrate_v1(old: Dictionary) -> Dictionary:
	## Migrates schema v1 (flat array `goals`) to v2 (counted dict `practice_goals`).
	var out := default_state()
	out["onboarding_completed"] = bool(old.get("onboarding_completed", false))
	out["onboarding_replays"] = max(0, int(old.get("onboarding_replays", 0)))
	out["practice_runs"] = max(0, int(old.get("practice_runs", 0)))
	var old_goals = old.get("goals", [])
	if typeof(old_goals) == TYPE_ARRAY:
		for g in old_goals:
			var gid := String(g)
			if gid != "":
				out["practice_goals"][gid] = 1
	var old_lessons = old.get("lessons", old.get("lessons_read", []))
	if typeof(old_lessons) == TYPE_ARRAY:
		for l in old_lessons:
			var lid := String(l)
			if lid != "" and not (out["lessons_read"] as Array).has(lid):
				(out["lessons_read"] as Array).append(lid)
	out["units_compared"] = max(0, int(old.get("units_compared", 0)))
	out["glossary_visited"] = bool(old.get("glossary_visited", false))
	return out


func _sanitize(raw: Dictionary) -> Dictionary:
	var out := default_state()
	out["onboarding_completed"] = bool(raw.get("onboarding_completed", false))
	out["onboarding_replays"] = max(0, int(raw.get("onboarding_replays", 0)))
	out["practice_runs"] = max(0, int(raw.get("practice_runs", 0)))
	var pg = raw.get("practice_goals", {})
	if typeof(pg) == TYPE_DICTIONARY:
		for k in (pg as Dictionary).keys():
			var count := int((pg as Dictionary)[k])
			if count > 0:
				out["practice_goals"][String(k)] = count
	var lr = raw.get("lessons_read", [])
	if typeof(lr) == TYPE_ARRAY:
		for l in (lr as Array):
			var s := String(l)
			if s != "" and not (out["lessons_read"] as Array).has(s):
				(out["lessons_read"] as Array).append(s)
	var es = raw.get("eras_studied", [])
	if typeof(es) == TYPE_ARRAY:
		for e in (es as Array):
			var idx := int(e)
			if idx >= 0 and not (out["eras_studied"] as Array).has(idx):
				(out["eras_studied"] as Array).append(idx)
	out["units_compared"] = max(0, int(raw.get("units_compared", 0)))
	out["glossary_visited"] = bool(raw.get("glossary_visited", false))
	return out


func save_to_disk() -> bool:
	if not persistence_enabled or storage_path == "":
		return true
	var file := FileAccess.open(storage_path, FileAccess.WRITE)
	if file == null:
		last_error = "cannot write mastery file"
		return false
	file.store_string(JSON.stringify(state, "  ") + "\n")
	file.close()
	return true


func reset_progress() -> void:
	last_error = ""
	migrated_from = 0
	state = default_state()
	save_to_disk()


# --- recording educational events -----------------------------------------------------------

func record_onboarding_completed() -> void:
	if bool(state["onboarding_completed"]):
		state["onboarding_replays"] = int(state["onboarding_replays"]) + 1
	else:
		state["onboarding_completed"] = true
	save_to_disk()


func record_practice_goal(goal_id: String) -> void:
	if goal_id == "":
		return
	var pg: Dictionary = state["practice_goals"]
	pg[goal_id] = int(pg.get(goal_id, 0)) + 1
	save_to_disk()


func record_practice_run() -> void:
	state["practice_runs"] = int(state["practice_runs"]) + 1
	save_to_disk()


func record_lesson_read(lesson_id: String) -> void:
	if lesson_id == "":
		return
	var lr: Array = state["lessons_read"]
	if not lr.has(lesson_id):
		lr.append(lesson_id)
		save_to_disk()


func record_era_studied(era_index: int) -> void:
	if era_index < 0:
		return
	var es: Array = state["eras_studied"]
	if not es.has(era_index):
		es.append(era_index)
		save_to_disk()


func record_unit_compared() -> void:
	state["units_compared"] = int(state["units_compared"]) + 1
	save_to_disk()


func record_glossary_visited() -> void:
	if not bool(state["glossary_visited"]):
		state["glossary_visited"] = true
		save_to_disk()


# --- queries & recommendations --------------------------------------------------------------

func goal_completed(goal_id: String) -> bool:
	return int((state["practice_goals"] as Dictionary).get(goal_id, 0)) > 0


func goal_count(goal_id: String) -> int:
	return int((state["practice_goals"] as Dictionary).get(goal_id, 0))


func lesson_read(lesson_id: String) -> bool:
	return (state["lessons_read"] as Array).has(lesson_id)


func milestones(total_goals: int = 6, total_eras: int = 5) -> Array:
	var goals_done := (state["practice_goals"] as Dictionary).size()
	var lessons_done := (state["lessons_read"] as Array).size()
	var eras_done := (state["eras_studied"] as Array).size()
	return [
		{"id": "briefing", "done": bool(state["onboarding_completed"])},
		{"id": "practice_basics", "done": goals_done >= min(3, total_goals)},
		{"id": "practice_all", "done": total_goals > 0 and goals_done >= total_goals},
		{"id": "era_scholar", "done": total_eras > 0 and eras_done >= total_eras},
		{"id": "strategist", "done": lessons_done >= 4},
		{"id": "comparator", "done": int(state["units_compared"]) >= 1},
	]


func summary(total_goals: int = 6, total_lessons: int = 8, total_eras: int = 5) -> Dictionary:
	var ms := milestones(total_goals, total_eras)
	var ms_done := 0
	for m in ms:
		if bool(m["done"]):
			ms_done += 1
	var goals_done: int = min((state["practice_goals"] as Dictionary).size(), total_goals)
	var lessons_done: int = min((state["lessons_read"] as Array).size(), total_lessons)
	var eras_done: int = min((state["eras_studied"] as Array).size(), total_eras)
	var denom := float(ms.size() + total_goals + total_lessons)
	var frac := float(ms_done + goals_done + lessons_done) / denom if denom > 0.0 else 0.0
	return {
		"milestones_done": ms_done,
		"milestones_total": ms.size(),
		"goals_done": goals_done,
		"goals_total": total_goals,
		"lessons_done": lessons_done,
		"lessons_total": total_lessons,
		"eras_done": eras_done,
		"eras_total": total_eras,
		"overall_fraction": clampf(frac, 0.0, 1.0),
	}


func recommended_lessons(all_lessons: Array, limit: int = 3) -> Array:
	## Recommends lessons based on uncompleted practice goals first, then unread lessons.
	var out: Array = []
	var seen: Dictionary = {}
	var goal_map := [
		["train", "economy", "mastery.rec.train"],
		["ranged", "attack_defend", "mastery.rec.ranged"],
		["experience", "timing", "mastery.rec.experience"],
		["turret", "turrets", "mastery.rec.turret"],
		["reinforce", "reinforce", "mastery.rec.reinforce"],
		["advance", "advance", "mastery.rec.advance"],
	]
	for pair in goal_map:
		if out.size() >= limit:
			break
		var gid := String(pair[0])
		var lid := String(pair[1])
		if not goal_completed(gid) and all_lessons.has(lid) and not seen.has(lid):
			seen[lid] = true
			out.append({"lesson": lid, "reason": String(pair[2])})
	for lid_raw in all_lessons:
		if out.size() >= limit:
			break
		var lid := String(lid_raw)
		if not lesson_read(lid) and not seen.has(lid):
			seen[lid] = true
			out.append({"lesson": lid, "reason": "mastery.rec.unread"})
	return out
