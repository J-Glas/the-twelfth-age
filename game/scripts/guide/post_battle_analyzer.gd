extends RefCounted

## Isolated Post-Battle Educational Analysis (player-experience lane, Phase D).
##
## Produces a structured educational debrief using ONLY exposed Battle snapshot data
## (`Battle.snapshot()`) and optional read-only PracticeCoach observations. Never modifies
## simulation state and never fabricates telemetry.
##
## Every finding is explicitly separated into:
## - `measured`: direct numbers from `Battle.snapshot()` (and observed coach events if present)
## - `inferred`: tactical takeaways derived transparently from those measured numbers
## - `not_measured`: explicit telemetry boundaries that `Battle.snapshot()` does not expose

const NOT_MEASURED_KEYS := [
	"pba.limit.per_unit",
	"pba.limit.era_times",
	"pba.limit.damage_split",
	"pba.limit.supply_waste",
]


static func analyze_battle(battle: Node, coach: RefCounted = null, facts: Dictionary = {}) -> Dictionary:
	if battle == null or not is_instance_valid(battle) or not battle.has_method("snapshot"):
		return _empty_report("pba.err.no_battle")
	var snap = battle.snapshot()
	if typeof(snap) != TYPE_DICTIONARY:
		return _empty_report("pba.err.bad_snapshot")
	var coach_info := {}
	if coach != null:
		coach_info = {
			"done_count": coach.done.size() if coach.get("done") != null else 0,
			"goals_total": coach.goals.size() if coach.get("goals") != null else 0,
			"missed_goals": coach.missed_goals() if coach.has_method("missed_goals") else [],
			"mistake_counts": coach.mistake_counts.duplicate() if coach.get("mistake_counts") != null else {},
		}
	return analyze_snapshot(snap, coach_info, facts)


static func analyze_snapshot(snap: Dictionary, coach_info: Dictionary = {}, facts: Dictionary = {}) -> Dictionary:
	if snap.is_empty() or not snap.has("sides"):
		return _empty_report("pba.err.bad_snapshot")
	var sides = snap.get("sides", {})
	if typeof(sides) != TYPE_DICTIONARY or not sides.has("player") or not sides.has("enemy"):
		return _empty_report("pba.err.bad_snapshot")
	var p: Dictionary = sides["player"]
	var e: Dictionary = sides["enemy"]
	var result_str := String(snap.get("result", ""))
	if result_str == "":
		result_str = "in_progress"
	var duration := float(snap.get("time", 0.0))
	var p_trained := int(p.get("trained", 0))
	var p_kills := int(p.get("kills", 0))
	var p_lost := int(p.get("lost", 0))
	var e_trained := int(e.get("trained", 0))
	var e_kills := int(e.get("kills", 0))
	var e_lost := int(e.get("lost", 0))
	var p_era := int(p.get("era", 0))
	var e_era := int(e.get("era", 0))
	var p_supplies := float(p.get("supplies", 0.0))
	var e_supplies := float(e.get("supplies", 0.0))
	var p_xp := float(p.get("experience", 0.0))
	var e_xp := float(e.get("experience", 0.0))
	var p_turrets := int(p.get("turrets", 0))
	var e_turrets := int(e.get("turrets", 0))
	var p_hp := int(p.get("base_health", 0))
	var p_max_hp := maxi(1, int(p.get("base_max_health", 1)))
	var e_hp := int(e.get("base_health", 0))
	var e_max_hp := maxi(1, int(e.get("base_max_health", 1)))

	var measured := {
		"duration_s": duration,
		"result": result_str,
		"ended": bool(snap.get("ended", false)),
		"player": {
			"era": p_era,
			"era_name": String(p.get("era_name", "")),
			"base_health": p_hp,
			"base_max_health": p_max_hp,
			"base_hp_fraction": float(p_hp) / float(p_max_hp),
			"trained": p_trained,
			"kills": p_kills,
			"lost": p_lost,
			"surviving": int(p.get("units", 0)),
			"turrets": p_turrets,
			"supplies": p_supplies,
			"experience": p_xp,
		},
		"enemy": {
			"era": e_era,
			"era_name": String(e.get("era_name", "")),
			"base_health": e_hp,
			"base_max_health": e_max_hp,
			"base_hp_fraction": float(e_hp) / float(e_max_hp),
			"trained": e_trained,
			"kills": e_kills,
			"lost": e_lost,
			"surviving": int(e.get("units", 0)),
			"turrets": e_turrets,
			"supplies": e_supplies,
			"experience": e_xp,
		},
		"coach": coach_info,
	}

	var inferred: Array = []
	var supply_cap := float(facts.get("supply_cap", 2000.0))

	# 1. Era progression comparison
	if p_era < e_era:
		inferred.append({
			"id": "era_behind",
			"severity": "warn",
			"title_key": "pba.inf.era_behind.title",
			"body_key": "pba.inf.era_behind.body",
			"vars": {"player_era": p_era + 1, "enemy_era": e_era + 1},
			"lesson": "advance",
		})
	elif p_era > e_era:
		inferred.append({
			"id": "era_ahead",
			"severity": "good",
			"title_key": "pba.inf.era_ahead.title",
			"body_key": "pba.inf.era_ahead.body",
			"vars": {"player_era": p_era + 1, "enemy_era": e_era + 1},
			"lesson": "advance",
		})

	# 2. Unspent supplies banking at match end
	if result_str == "defeat" and p_supplies >= max(120.0, supply_cap * 0.15):
		inferred.append({
			"id": "unspent_supplies",
			"severity": "warn",
			"title_key": "pba.inf.unspent.title",
			"body_key": "pba.inf.unspent.body",
			"vars": {"supplies": int(round(p_supplies))},
			"lesson": "economy",
		})

	# 3. Low recruitment volume
	if p_trained == 0:
		inferred.append({
			"id": "no_units",
			"severity": "warn",
			"title_key": "pba.inf.no_units.title",
			"body_key": "pba.inf.no_units.body",
			"vars": {},
			"lesson": "timing",
		})
	elif p_lost > 0 and float(p_kills) / float(p_lost) < 0.75 and p_lost >= 3:
		inferred.append({
			"id": "unfavorable_trades",
			"severity": "warn",
			"title_key": "pba.inf.bad_trades.title",
			"body_key": "pba.inf.bad_trades.body",
			"vars": {"kills": p_kills, "lost": p_lost},
			"lesson": "attack_defend",
		})
	elif p_kills >= 4 and (p_lost == 0 or float(p_kills) / float(p_lost) >= 1.5):
		inferred.append({
			"id": "favorable_trades",
			"severity": "good",
			"title_key": "pba.inf.good_trades.title",
			"body_key": "pba.inf.good_trades.body",
			"vars": {"kills": p_kills, "lost": p_lost},
			"lesson": "attack_defend",
		})

	# 4. Turret usage on defeat
	if result_str == "defeat" and p_turrets == 0 and duration >= 30.0:
		inferred.append({
			"id": "no_turrets",
			"severity": "info",
			"title_key": "pba.inf.no_turrets.title",
			"body_key": "pba.inf.no_turrets.body",
			"vars": {},
			"lesson": "turrets",
		})

	# 5. Time-limit stalemate
	if result_str == "time_limit":
		inferred.append({
			"id": "time_limit",
			"severity": "info",
			"title_key": "pba.inf.time_limit.title",
			"body_key": "pba.inf.time_limit.body",
			"vars": {"player_hp": p_hp, "enemy_hp": e_hp},
			"lesson": "attack_defend",
		})

	# 6. Observed coach mistakes (measured during guided practice)
	var mistakes: Dictionary = coach_info.get("mistake_counts", {})
	if int(mistakes.get("unprotected_ranged", 0)) > 0:
		inferred.append({
			"id": "coach_ranged",
			"severity": "warn",
			"title_key": "pba.inf.coach_ranged.title",
			"body_key": "pba.inf.coach_ranged.body",
			"vars": {"count": int(mistakes["unprotected_ranged"])},
			"lesson": "attack_defend",
		})
	if int(mistakes.get("supply_cap", 0)) > 0:
		inferred.append({
			"id": "coach_cap",
			"severity": "warn",
			"title_key": "pba.inf.coach_cap.title",
			"body_key": "pba.inf.coach_cap.body",
			"vars": {"count": int(mistakes["supply_cap"])},
			"lesson": "economy",
		})

	# Fallback positive insight if victory with no warnings
	if inferred.is_empty():
		inferred.append({
			"id": "steady_match",
			"severity": "good" if result_str == "victory" else "info",
			"title_key": "pba.inf.steady.title",
			"body_key": "pba.inf.steady.body",
			"vars": {"trained": p_trained, "kills": p_kills},
			"lesson": "stats",
		})

	# Build deduplicated recommended lessons (up to 3), prioritizing warnings first
	var recs: Array = []
	var seen := {}
	for pass_sev in ["warn", "info", "good"]:
		for item in inferred:
			if String(item["severity"]) != pass_sev:
				continue
			var lid := String(item["lesson"])
			if lid != "" and not seen.has(lid):
				seen[lid] = true
				recs.append({"lesson": lid, "reason_key": String(item["title_key"])})
			if recs.size() >= 3:
				break
		if recs.size() >= 3:
			break

	return {
		"ok": true,
		"error_key": "",
		"result": result_str,
		"measured": measured,
		"inferred": inferred,
		"not_measured": NOT_MEASURED_KEYS.duplicate(),
		"recommended_lessons": recs,
	}


static func _empty_report(error_key: String) -> Dictionary:
	return {
		"ok": false,
		"error_key": error_key,
		"result": "unknown",
		"measured": {},
		"inferred": [],
		"not_measured": NOT_MEASURED_KEYS.duplicate(),
		"recommended_lessons": [],
	}
