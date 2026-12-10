extends RefCounted

## Read-only intelligent coach for Guided Practice (player-experience lane, Phase B).
##
## Observes the real `Battle` node through its public read-only API and signals. Never mutates
## battle state, never alters AI or rules, and never blocks player input.
##
## Produces at most one active coaching message at a time using a strict priority order so
## hints never contradict each other, with cooldowns and repeat caps to prevent nag loops.

const GuideText := preload("res://scripts/guide/guide_text.gd")

const PROGRESSIVE_DELAY := 15.0
const REFUSAL_WINDOW := 6.0
const MISTAKE_COOLDOWN := 20.0
const RECOVERY_COOLDOWN := 25.0
const MAX_REPEAT := 2
const SUPPLY_CAP_THRESHOLD := 0.92
const IDLE_ATTACK_SECONDS := 8.0
const LOW_BASE_FRACTION := 0.50

var goals: Array = []
var done: Dictionary = {}
var result: String = ""

## UI visibility flags owned by the coach state.
var collapsed: bool = false
var dismissed: bool = false

## Diagnostics & anti-repetition state (read-only observations).
var active_goal_id: String = ""
var goal_elapsed: float = 0.0
var last_match_time: float = 0.0
var active_advice_key: String = ""
var active_advice_kind: String = "goal"  # "result", "recovery", "refusal", "mistake", "goal", "done"
var active_advice_text: String = ""
var recovery_banner_text: String = ""
var mistake_counts: Dictionary = {}
var _mistake_cooldown_until: Dictionary = {}
var _active_mistake_key: String = ""
var _active_mistake_until: float = 0.0
var _refusal_key: String = ""
var _refusal_until: float = 0.0
var _low_base_count: int = 0
var _low_base_until: float = 0.0


func setup(goal_ids: Array) -> void:
	goals = goal_ids.duplicate()
	reset()


func reset() -> void:
	done.clear()
	result = ""
	active_goal_id = String(goals[0]) if not goals.is_empty() else ""
	goal_elapsed = 0.0
	last_match_time = 0.0
	active_advice_key = ""
	active_advice_kind = "goal"
	active_advice_text = ""
	recovery_banner_text = ""
	mistake_counts.clear()
	_mistake_cooldown_until.clear()
	_active_mistake_key = ""
	_active_mistake_until = 0.0
	_refusal_key = ""
	_refusal_until = 0.0
	_low_base_count = 0
	_low_base_until = 0.0


func next_goal() -> String:
	for goal in goals:
		if not done.has(goal):
			return String(goal)
	return ""


func missed_goals() -> Array:
	var out: Array = []
	for goal in goals:
		if not done.has(goal):
			out.append(String(goal))
	return out


func progress_fraction() -> float:
	if goals.is_empty():
		return 1.0
	return float(done.size()) / float(goals.size())


func on_match_ended(match_result: String, facts: Dictionary, catalog: RefCounted, battle: Node, side: int) -> void:
	result = match_result
	refresh_advice(battle, catalog, facts, side)


func on_refused(refused_side: int, reason: String, player_side: int, battle: Node,
		catalog: RefCounted, facts: Dictionary) -> bool:
	if refused_side != player_side or result != "":
		return false
	var key := _classify_refusal(reason)
	if key == "":
		return false
	var now := float(battle.get("match_time")) if battle != null and is_instance_valid(battle) else last_match_time
	_refusal_key = key
	_refusal_until = now + REFUSAL_WINDOW
	refresh_advice(battle, catalog, facts, player_side)
	return true


func _classify_refusal(reason: String) -> String:
	var low := reason.to_lower()
	if low.contains("population"):
		return "pr.refusal.population"
	if low.contains("experience") or low.contains("xp"):
		return "pr.refusal.experience"
	if low.contains("suppl"):
		return "pr.refusal.supplies"
	if low.contains("slot") or low.contains("turret"):
		return "pr.refusal.turret_slots"
	if low.contains("final") or low.contains("max") or low.contains("era"):
		return "pr.refusal.era"
	return "pr.refusal.generic"


func poll(battle: Node, catalog: RefCounted, facts: Dictionary, side: int) -> bool:
	## Polls read-only battle state. Returns true if the coach UI should rebuild.
	if battle == null or not is_instance_valid(battle):
		return false
	if bool(battle.get("data_failed")):
		return false
	var now := float(battle.get("match_time"))
	var battle_result := String(battle.get("result")) if battle.get("result") != null else ""
	var restarted := now + 0.001 < last_match_time or (result != "" and battle_result == "")
	if restarted:
		reset()
		last_match_time = now
		refresh_advice(battle, catalog, facts, side)
		return true

	var dt := maxf(0.0, now - last_match_time)
	last_match_time = now
	var is_paused := bool(battle.get("paused"))
	if not is_paused and result == "":
		goal_elapsed += dt

	var changed := false
	for goal in goals:
		if not done.has(goal) and goal_met(String(goal), battle, catalog, side):
			done[goal] = true
			changed = true

	var ng := next_goal()
	if ng != active_goal_id:
		active_goal_id = ng
		goal_elapsed = 0.0
		changed = true

	if ng == "":
		_active_mistake_key = ""
		_active_mistake_until = 0.0
	elif result == "" and not is_paused:
		_evaluate_mistakes(battle, catalog, facts, side, now)

	var prev_key := active_advice_key
	var prev_text := active_advice_text
	var prev_rec := recovery_banner_text
	refresh_advice(battle, catalog, facts, side)
	if active_advice_key != prev_key or active_advice_text != prev_text or recovery_banner_text != prev_rec:
		changed = true
	return changed


func goal_met(goal: String, battle: Node, catalog: RefCounted, side: int) -> bool:
	if battle == null or not is_instance_valid(battle):
		return false
	var econ: Dictionary = (battle.economy.get(side, {}) as Dictionary) if battle.economy is Dictionary else {}
	match goal:
		"train":
			# An order counts. A unit is built from a five-slot queue before it walks (spec §3),
			# and a tutorial that only ticks once the build finishes teaches patience, not
			# recruitment.
			return (not battle.units_of(side).is_empty()
					or int(econ.get("units_trained", 0)) > 0
					or not (battle.queue_of(side) as Array).is_empty())
		"ranged":
			for f in battle.units_of(side):
				if catalog != null and String(catalog.unit(String(f.unit_id)).get("role", "")) in ["ranged", "siege"]:
					return true
			for entry in battle.queue_of(side):
				var queued := String((entry as Dictionary).get("unit_id", ""))
				if catalog != null and String(catalog.unit(queued).get("role", "")) in ["ranged", "siege"]:
					return true
			return false
		"experience":
			return float(battle.experience(side)) > 0.0
		"turret":
			return not battle.turrets_of(side).is_empty()
		"reinforce":
			return int(econ.get("base_upgrades", 0)) > 0
		"advance":
			return int(battle.era_index(side)) > 0
	return false


func _evaluate_mistakes(battle: Node, catalog: RefCounted, facts: Dictionary, side: int, now: float) -> void:
	var enemy_side := int(battle.SIDE_ENEMY) if battle.get("SIDE_ENEMY") != null else (1 - side)
	var player_units: Array = battle.units_of(side)
	var enemy_units: Array = battle.units_of(enemy_side)
	var supplies := float(battle.supplies(side))
	var cap := float(facts.get("supply_cap", 1000.0))
	var pop := int(battle.population(side))
	var pop_cap := int(battle.population_cap())
	var player_era := int(battle.era_index(side))
	var enemy_era := int(battle.era_index(enemy_side))
	var econ: Dictionary = (battle.economy.get(side, {}) as Dictionary) if battle.economy is Dictionary else {}
	var base_upgrades := int(econ.get("base_upgrades", 0))
	var ng := next_goal()

	# Urgent low-base recovery check
	var player_base = battle.base_of(side) if battle.has_method("base_of") else null
	if player_base != null and float(player_base.max_health) > 0.0:
		var hp_frac := float(player_base.health) / float(player_base.max_health)
		if hp_frac > 0.0 and hp_frac < LOW_BASE_FRACTION and _low_base_count < MAX_REPEAT and now >= _low_base_until:
			_low_base_count += 1
			_low_base_until = now + RECOVERY_COOLDOWN
			_trigger_mistake("low_base", now, 8.0)
			return

	# Priority-ordered beginner mistake detectors (skip any that contradict current goal)
	if enemy_era > player_era and battle.has_method("can_advance_era"):
		var adv_check: Dictionary = battle.can_advance_era(side)
		if bool(adv_check.get("ok", false)) and _can_show_mistake("falling_behind_era", now):
			_trigger_mistake("falling_behind_era", now, 10.0)
			return

	if now >= IDLE_ATTACK_SECONDS and player_units.is_empty() and not enemy_units.is_empty():
		var cheapest_cost := float(facts.get("cheapest_cost", 50.0))
		if supplies >= cheapest_cost and _can_show_mistake("idle_under_attack", now):
			_trigger_mistake("idle_under_attack", now, 10.0)
			return

	if pop >= pop_cap and pop_cap > 0 and supplies >= float(facts.get("first_turret_cost", 120.0)):
		if _can_show_mistake("pop_cap_full", now):
			_trigger_mistake("pop_cap_full", now, 10.0)
			return

	if cap > 0.0 and supplies >= cap * SUPPLY_CAP_THRESHOLD:
		if _can_show_mistake("supply_cap", now):
			_trigger_mistake("supply_cap", now, 10.0)
			return

	if not player_units.is_empty() and not enemy_units.is_empty() and catalog != null:
		var has_melee := false
		var has_ranged := false
		for f in player_units:
			var role := String(catalog.unit(String(f.unit_id)).get("role", ""))
			if role == "melee":
				has_melee = true
			elif role in ["ranged", "siege"]:
				has_ranged = true
		if has_ranged and not has_melee and _can_show_mistake("unprotected_ranged", now):
			_trigger_mistake("unprotected_ranged", now, 10.0)
			return

	if base_upgrades > 0 and player_era == 0 and ng != "reinforce" and done.has("reinforce") and not done.has("advance"):
		if _can_show_mistake("reinforce_before_advance", now):
			_trigger_mistake("reinforce_before_advance", now, 10.0)
			return


func _can_show_mistake(key: String, now: float) -> bool:
	if int(mistake_counts.get(key, 0)) >= MAX_REPEAT:
		return false
	if now < float(_mistake_cooldown_until.get(key, 0.0)):
		return false
	if _active_mistake_key != "" and now < _active_mistake_until:
		return false
	return true


func _trigger_mistake(key: String, now: float, duration: float) -> void:
	mistake_counts[key] = int(mistake_counts.get(key, 0)) + 1
	_mistake_cooldown_until[key] = now + MISTAKE_COOLDOWN
	_active_mistake_key = key
	_active_mistake_until = now + duration


func refresh_advice(battle: Node, catalog: RefCounted, facts: Dictionary, side: int) -> void:
	var params := _hint_params(battle, catalog, facts, side)
	var now := last_match_time
	recovery_banner_text = ""

	# 1. Match ended: show result message + missed-goal recovery banner if goals remain
	if result != "":
		active_advice_kind = "result"
		active_advice_key = "pr.result." + result
		active_advice_text = GuideText.t(active_advice_key) if GuideText.has_key(active_advice_key) else result
		var missed := missed_goals()
		if not missed.is_empty():
			var first_missed := String(missed[0])
			var rec_key := "pr.recover." + first_missed
			var rec_tip := GuideText.t(rec_key, params) if GuideText.has_key(rec_key) \
				else GuideText.t("pr.hint." + first_missed, params)
			recovery_banner_text = GuideText.t("pr.ended_missed", {
				"done": done.size(),
				"total": goals.size(),
				"tip": rec_tip,
			})
		return

	# 2. Recent refusal explanation
	if _refusal_key != "" and now <= _refusal_until:
		active_advice_kind = "refusal"
		active_advice_key = _refusal_key
		active_advice_text = GuideText.t(_refusal_key, params)
		return

	# 3. Active mistake / urgent low-base recovery
	if _active_mistake_key != "" and now <= _active_mistake_until:
		active_advice_kind = "recovery" if _active_mistake_key == "low_base" else "mistake"
		active_advice_key = "pr.mistake." + _active_mistake_key
		active_advice_text = GuideText.t(active_advice_key, params)
		return

	# 4. Active learning objective (progressive tier 0 -> tier 1 after PROGRESSIVE_DELAY)
	var ng := next_goal()
	if ng != "":
		active_advice_kind = "goal"
		var tier2_key := "pr.hint2." + ng
		if goal_elapsed >= PROGRESSIVE_DELAY and GuideText.has_key(tier2_key):
			active_advice_key = tier2_key
			active_advice_text = GuideText.t(tier2_key, params)
		else:
			active_advice_key = "pr.hint." + ng
			active_advice_text = GuideText.t(active_advice_key, params)
		return

	# 5. All objectives complete
	active_advice_kind = "done"
	active_advice_key = "pr.done"
	active_advice_text = GuideText.t("pr.done")


func _hint_params(battle: Node, catalog: RefCounted, facts: Dictionary, side: int) -> Dictionary:
	var params := facts.duplicate()
	params["glyph"] = catalog.data.role_glyph("ranged") if catalog != null and catalog.ok() else ""
	if catalog != null and catalog.ok() and catalog.era_count() > 1 and battle != null and is_instance_valid(battle):
		var era: int = int(battle.era_index(side)) + 1
		var row: Dictionary = catalog.era(min(era, catalog.era_count() - 1))
		params["cost"] = row.get("advance_cost", 0.0)
		params["xp"] = row.get("advance_experience", 0.0)
	return params
