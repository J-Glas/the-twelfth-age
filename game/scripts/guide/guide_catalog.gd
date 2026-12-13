extends RefCounted

## The player guide's read-only view of the game data (player-experience lane).
##
## Everything the encyclopedia, the era guide, the lessons and the onboarding show is asked
## here, and everything here is read from `GameData` - the same loader the battle uses - or
## from the battle's own rule functions. Nothing is written back and no number is typed into
## this file: a balance change in game/data changes the guide the next time it opens.
##
## The derived facts (damage per second, value per supply, the relative strengths) are
## arithmetic on the data, stated as such in the guide's own text, so a player can check
## them against the numbers shown beside them.

const BATTLE_SCENE := "res://scenes/battle.tscn"
const PORTRAIT_DIR := "res://assets/ui/portraits/"

## The unit numbers the guide can show, in display order. `better` is the direction a player
## wants: 1 higher is better, -1 lower is better, 0 neither (the number is context).
const UNIT_METRICS := [
	{"key": "cost", "better": -1},
	{"key": "health", "better": 1},
	{"key": "damage", "better": 1},
	{"key": "attack_interval", "better": -1},
	{"key": "dps", "better": 1},
	{"key": "attack_range", "better": 1},
	{"key": "move_speed", "better": 1},
	{"key": "splash_radius", "better": 1},
	{"key": "health_per_supply", "better": 1},
	{"key": "dps_per_100_supply", "better": 1},
	{"key": "bounty", "better": 0},
]

## The metrics that decide a unit's relative strengths and limitations. Each is ranked
## against the units a player can field beside it when it unlocks, not against the whole
## ladder, so a Stone Age unit is not called fragile for being weaker than an exo-frame.
const TRAIT_METRICS := ["health", "dps", "attack_range", "move_speed", "health_per_supply",
	"dps_per_100_supply", "cost"]

## Where in its peer group a value has to sit to count as a strength or a limitation.
## A presentation choice of this guide, not a game rule: it decides which sentences are
## shown, never what a unit does.
const STRENGTH_RANK := 0.75
const LIMIT_RANK := 0.25

var data: GameData
var _entries: Dictionary = {}
var _order: Array = []
var _probe_costs: Dictionary = {}


static func create(source: GameData = null) -> RefCounted:
	var script: GDScript = load("res://scripts/guide/guide_catalog.gd")
	var catalog = script.new()
	catalog.data = source if source != null else GameData.shared()
	catalog.rebuild()
	return catalog


func ok() -> bool:
	return data != null and data.ok()


func errors() -> PackedStringArray:
	return data.errors if data != null else PackedStringArray(["no data"])


func rebuild() -> void:
	_entries.clear()
	_order.clear()
	_probe_costs.clear()
	if data == null:
		return
	for row in data.unit_rows:
		if typeof(row) != TYPE_DICTIONARY or String(row.get("id", "")) == "":
			continue
		var entry := _unit_entry(row)
		_entries[entry["id"]] = entry
		_order.append(entry["id"])
	_order.sort_custom(func(a, b) -> bool:
		var ea: Dictionary = _entries[a]
		var eb: Dictionary = _entries[b]
		if ea["era_index"] != eb["era_index"]:
			return ea["era_index"] < eb["era_index"]
		return ea["cost"] < eb["cost"])


# --- units -------------------------------------------------------------------------------

func unit_ids() -> Array:
	return _order.duplicate()


func unit(id: String) -> Dictionary:
	return _entries.get(id, {})


func _num(row: Dictionary, key: String, missing: Array) -> float:
	var value = row.get(key, null)
	if typeof(value) != TYPE_FLOAT and typeof(value) != TYPE_INT:
		missing.append(key)
		return 0.0
	return float(value)


func _unit_entry(row: Dictionary) -> Dictionary:
	var id := String(row.get("id", ""))
	var missing: Array = []
	var e := {
		"id": id,
		"name": String(row.get("name", id)),
		"blurb": String(row.get("blurb", "")),
		"cost": _num(row, "cost", missing),
		"health": _num(row, "health", missing),
		"damage": _num(row, "damage", missing),
		"attack_range": _num(row, "attack_range", missing),
		"attack_interval": _num(row, "attack_interval", missing),
		"move_speed": _num(row, "move_speed", missing),
		"splash_radius": float(row.get("splash_radius", 0.0)),
		"bounty": float(row.get("bounty", 0.0)),
		"projectile": bool(row.get("projectile", false)),
		"era_index": int(row.get("era_index", 0)),
		"attack_type": String(row.get("attack_type", "")),
		"armor_class": String(row.get("armor_class", "")),
	}
	e["missing"] = missing
	e["era_name"] = data.era_name(e["era_index"])
	e["role"] = data.unit_role(id)
	e["glyph"] = data.role_glyph(e["role"])
	e["provisional"] = data.is_provisional(id)
	var multiplier := data.attack_multiplier(e["attack_type"], "")
	e["dps"] = (e["damage"] * multiplier / e["attack_interval"]) if e["attack_interval"] > 0.0 else 0.0
	e["health_per_supply"] = e["health"] / e["cost"] if e["cost"] > 0.0 else 0.0
	e["dps_per_100_supply"] = e["dps"] / e["cost"] * 100.0 if e["cost"] > 0.0 else 0.0
	return e


func metric(id: String, key: String) -> float:
	return float(unit(id).get(key, 0.0))


func metric_max(key: String) -> float:
	var top := 0.0
	for id in _order:
		top = max(top, metric(id, key))
	return top


func peers(id: String) -> Array:
	## The units a player can field beside this one when it first unlocks: exactly its
	## era's three units, the same set the battle's recruitment bar offers
	## (GameData.roster, issue #170).
	var e := unit(id)
	if e.is_empty():
		return []
	var ids: Array = []
	for other in _order:
		if int(unit(other)["era_index"]) == int(e["era_index"]):
			ids.append(other)
	return ids


func rank(id: String, key: String, group: Array = []) -> float:
	## Where this unit's value sits in its group, 0 (lowest) to 1 (highest); ties share the
	## middle of their span. A group of one is the middle.
	var ids := group if not group.is_empty() else peers(id)
	if ids.size() <= 1:
		return 0.5
	var value := metric(id, key)
	var below := 0.0
	var equal := 0.0
	for other in ids:
		if other == id:
			continue
		var v := metric(other, key)
		if v < value - 0.0001:
			below += 1.0
		elif abs(v - value) <= 0.0001:
			equal += 1.0
	return (below + equal * 0.5) / float(ids.size() - 1)


func traits(id: String) -> Dictionary:
	## Strengths and limitations as keys with the numbers that justify them. The guide turns a
	## key into a sentence; the decision which sentence applies is made here, from the data.
	var e := unit(id)
	var strengths: Array = []
	var limits: Array = []
	if e.is_empty():
		return {"strengths": strengths, "limits": limits}
	var group := peers(id)
	for key in TRAIT_METRICS:
		if key == "attack_range" and e["role"] == "melee":
			continue
		var r := rank(id, key, group)
		var better := _better(key)
		var good := r >= STRENGTH_RANK if better > 0 else r <= LIMIT_RANK
		var bad := r <= LIMIT_RANK if better > 0 else r >= STRENGTH_RANK
		if group.size() < 2:
			good = false
			bad = false
		var item := {"key": key, "value": metric(id, key), "rank": r, "peers": group.size(),
			"era": e["era_name"]}
		if good:
			strengths.append(item)
		elif bad:
			limits.append(item)
	if float(e["splash_radius"]) > 0.0:
		strengths.append({"key": "splash", "value": e["splash_radius"]})
	if e["role"] == "melee":
		# Reach is not ranked for melee: every melee unit fights at contact, and calling one
		# "short reach" against archers would say the same thing twice.
		limits.append({"key": "contact", "value": e["attack_range"]})
	return {"strengths": strengths, "limits": limits}


func situations(id: String) -> Array:
	## When a unit is worth buying, as keys. Derived from its role and its relative standing;
	## the sentences say "tends to" because no rule in the game guarantees an outcome.
	var e := unit(id)
	if e.is_empty():
		return []
	var group := peers(id)
	var out: Array = []
	if float(e["splash_radius"]) > 0.0:
		out.append("clumps")
	if e["role"] == "melee":
		out.append("front_line" if rank(id, "health", group) >= 0.5 else "cheap_screen")
	else:
		out.append("behind_line")
	if rank(id, "attack_range", group) >= STRENGTH_RANK and e["role"] != "melee":
		out.append("outrange")
	if rank(id, "move_speed", group) >= STRENGTH_RANK:
		out.append("fast")
	if rank(id, "cost", group) <= LIMIT_RANK and group.size() > 1:
		out.append("early_cheap")
	if rank(id, "dps_per_100_supply", group) >= STRENGTH_RANK and group.size() > 1:
		out.append("efficient")
	return out


func _better(key: String) -> int:
	for m in UNIT_METRICS:
		if m["key"] == key:
			return int(m["better"])
	return 1


func better_direction(key: String) -> int:
	return _better(key)


func compare(a: String, b: String) -> Array:
	## One row per metric: both values and which side the data favours (-1 a, 1 b, 0 even or
	## not a matter of better and worse).
	var rows: Array = []
	if unit(a).is_empty() or unit(b).is_empty():
		return rows
	for m in UNIT_METRICS:
		var key: String = m["key"]
		var va := metric(a, key)
		var vb := metric(b, key)
		var winner := 0
		if int(m["better"]) != 0 and abs(va - vb) > 0.0001:
			var a_higher := va > vb
			winner = -1 if (a_higher == (int(m["better"]) > 0)) else 1
		rows.append({"key": key, "a": va, "b": vb, "winner": winner, "better": m["better"]})
	return rows


func query(era_filter: int = -1, role_filter: String = "", text: String = "",
		sort_key: String = "", descending: bool = false, role_names: Dictionary = {},
		localized_names: Dictionary = {}) -> Array:
	## The encyclopedia list: filtered by era of unlock, by role and by a search over the name,
	## the role (as the data names it, or as `role_names` translates it) and the era, then
	## sorted by any unit metric (era order when no key is given).
	var needle := text.strip_edges().to_lower()
	var ids: Array = []
	for id in _order:
		var e: Dictionary = _entries[id]
		if era_filter >= 0 and int(e["era_index"]) != era_filter:
			continue
		if role_filter != "" and String(e["role"]) != role_filter:
			continue
		if needle != "" and not (String(e["name"]).to_lower().contains(needle)
				or String(localized_names.get(id, "")).to_lower().contains(needle)
				or String(e["role"]).contains(needle)
				or String(role_names.get(e["role"], "")).to_lower().contains(needle)
				or String(e["era_name"]).to_lower().contains(needle)
				or String(localized_names.get("era:" + str(e["era_index"]), "")).to_lower().contains(needle)):
			continue
		ids.append(id)
	if sort_key != "":
		ids.sort_custom(func(x, y) -> bool:
			var vx := metric(x, sort_key)
			var vy := metric(y, sort_key)
			if abs(vx - vy) <= 0.0001:
				return _order.find(x) < _order.find(y)
			return vx > vy if descending else vx < vy)
	elif descending:
		ids.reverse()
	return ids


func roles() -> Array:
	var out: Array = []
	for id in _order:
		var role := String(_entries[id]["role"])
		if not out.has(role):
			out.append(role)
	return out


func portrait(id: String) -> Texture2D:
	## The unit's generated portrait, or null. Optional by construction: a missing file costs
	## the entry its picture and the guide draws the role glyph instead.
	var path := PORTRAIT_DIR + "%s.png" % id
	if not ResourceLoader.exists(path):
		return null
	return load(path) as Texture2D


# --- eras --------------------------------------------------------------------------------

func era_count() -> int:
	return data.era_count() if data != null else 0


func era(index: int) -> Dictionary:
	var row := data.era(index)
	if row.is_empty():
		return {}
	var turret_row := data.turret_for_era(index)
	var turret_rows: Array = []
	for choice in data.turrets_for_era(index):
		turret_rows.append(turret(choice))
	var e := {
		"index": index,
		"id": String(row.get("id", "")),
		"name": data.era_name(index),
		"blurb": String(row.get("blurb", "")),
		"advance_experience": float(row.get("advance_experience", 0)),
		"base_health": float(row.get("base_health", 0)),
		"supply_per_second": float(row.get("supply_per_second", 0)),
		"featured": row.get("units", []),
		"turret": turret(turret_row),
		"turrets": turret_rows,
		"new_units": [],
		"trainable": [],
	}
	for id in _order:
		var u: Dictionary = _entries[id]
		if int(u["era_index"]) == index:
			e["new_units"].append(id)
			# Trainable at this era means this era's own units only (issue #170): an
			# advance replaces the roster, so earlier eras' units are history here too.
			e["trainable"].append(id)
	if index > 0:
		## The step costs experience and nothing else (docs/factory/BETA_DECISIONS.md), so there
		## is no gold price to save for and none to earn back: the guide states the step's XP
		## gate and what the new era adds, and it does not invent a payback time for a purchase
		## that spends no supplies.
		var prev := data.era(index - 1)
		var prev_rate := float(prev.get("supply_per_second", 0))
		e["previous_income"] = prev_rate
		e["income_gain"] = e["supply_per_second"] - prev_rate
		e["base_health_gain"] = e["base_health"] - float(prev.get("base_health", 0))
	return e


func turret(row: Dictionary) -> Dictionary:
	if row.is_empty():
		return {}
	var interval := float(row.get("attack_interval", 0))
	var damage := float(row.get("damage", 0))
	var cost := float(row.get("cost", 0))
	var dps := damage * data.attack_multiplier(String(row.get("attack_type", "")), "") / interval \
		if interval > 0.0 else 0.0
	return {
		"id": String(row.get("id", "")),
		"name": String(row.get("name", "")),
		"blurb": String(row.get("blurb", "")),
		"cost": cost,
		"health": float(row.get("health", 0)),
		"damage": damage,
		"attack_interval": interval,
		"attack_range": float(row.get("attack_range", 0)),
		"dps": dps,
		"health_per_supply": float(row.get("health", 0)) / cost if cost > 0.0 else 0.0,
		"dps_per_100_supply": dps / cost * 100.0 if cost > 0.0 else 0.0,
	}


func era_role_mix(index: int) -> Dictionary:
	var mix := {}
	for id in era(index).get("new_units", []):
		var role := String(unit(id)["role"])
		mix[role] = int(mix.get(role, 0)) + 1
	return mix


func best_unit_for(index: int, key: String) -> String:
	## The trainable unit with the highest value of a metric at this era.
	var best := ""
	for id in era(index).get("trainable", []):
		if best == "" or metric(id, key) > metric(best, key):
			best = id
	return best


func affordable(index: int, supplies: float) -> Array:
	## What a sum of supplies buys at this era, one line per option, for the opportunity-cost
	## lesson. Units are counted as how many of that one unit the sum pays for; the population
	## cap is reported beside it rather than silently applied.
	var out: Array = []
	for id in era(index).get("trainable", []):
		var cost := metric(id, "cost")
		out.append({"id": id, "count": int(floor(supplies / cost)) if cost > 0.0 else 0,
			"cost": cost})
	return out


# --- rules asked of the battle itself -------------------------------------------------------

func base_upgrade_costs(era_index: int, purchases: int) -> Array:
	## The price of each base reinforcement in a row, asked of the battle's own
	## `base_upgrade_cost()` on a throwaway match that is never added to the tree. The formula
	## lives in battle.gd; restating it here would be a second copy that drifts.
	var key := "%d:%d" % [era_index, purchases]
	if _probe_costs.has(key):
		return _probe_costs[key]
	var out: Array = []
	var battle := _probe_battle()
	if battle == null:
		return out
	var side := int(battle.SIDE_PLAYER)
	battle.economy[side]["era_index"] = era_index
	for n in range(purchases):
		battle.economy[side]["base_upgrades"] = n
		out.append(float(battle.base_upgrade_cost(side)))
	battle.free()
	_probe_costs[key] = out
	return out


func _probe_battle() -> Node:
	if not ok() or not ResourceLoader.exists(BATTLE_SCENE):
		return null
	var packed: PackedScene = load(BATTLE_SCENE)
	var battle := packed.instantiate()
	if not battle.has_method("base_upgrade_cost"):
		battle.free()
		return null
	battle.setup({"no_hud": true, "enemy_ai": false, "show_effects": false})
	if battle.economy.is_empty():
		battle.free()
		return null
	return battle


# --- numbers the guide's sentences name ----------------------------------------------------

func facts() -> Dictionary:
	## The tokens the strings may use, each read from game/data at the moment it is asked.
	var b := data.balance
	var economy: Dictionary = b.get("economy", {})
	var match_rules: Dictionary = b.get("match", {})
	var base: Dictionary = b.get("base", {})
	var field: Dictionary = b.get("battlefield", {})
	var attrition: Dictionary = match_rules.get("attrition", {})
	var first := data.era(0)
	var last := data.era(max(0, era_count() - 1))
	var f := {
		"era_count": era_count(),
		"unit_count": _order.size(),
		"first_era": data.era_name(0),
		"last_era": data.era_name(era_count() - 1),
		"starting_supplies": float(economy.get("starting_supplies", 0)),
		"supply_cap": float(economy.get("supply_cap", 0)),
		"bounty_multiplier": float(economy.get("kill_bounty_multiplier", 1)),
		"damage_xp": float(economy.get("damage_experience_per_point", 0)),
		"kill_xp_pct": float(economy.get("kill_experience_fraction", 0)) * 100.0,
		"population_cap": int(match_rules.get("population_cap", 0)),
		"time_limit_min": float(match_rules.get("time_limit_seconds", 0)) / 60.0,
		"time_limit_s": float(match_rules.get("time_limit_seconds", 0)),
		"attrition_after_s": float(attrition.get("starts_after_seconds", 0)),
		"attrition_after_min": float(attrition.get("starts_after_seconds", 0)) / 60.0,
		"attrition_pct": float(attrition.get("base_decay_fraction_per_second", 0)) * 100.0,
		"base_retaliation_range": float(match_rules.get("base_retaliation_range", 0)),
		"upgrade_cost_base": float(base.get("upgrade_cost_base", 0)),
		"upgrade_growth": float(base.get("upgrade_cost_growth", 0)),
		"upgrade_health_pct": float(base.get("upgrade_health_fraction", 0)) * 100.0,
		"era_heal_pct": float(base.get("era_advance_heal_fraction", 0)) * 100.0,
		"turret_slots": int(field.get("turret_max_slots", 0)),
		"first_income": float(first.get("supply_per_second", 0)),
		"last_income": float(last.get("supply_per_second", 0)),
		"first_base_health": float(first.get("base_health", 0)),
		"last_base_health": float(last.get("base_health", 0)),
		"shortcut_count": (data.recruitment().get("shortcut_keys", []) as Array).size(),
		"siege_splash": float(data.recruitment().get("siege_splash_radius", 0)),
	}
	var tier_names: Array = []
	for tier in data.difficulty_tiers():
		tier_names.append(String(tier.get("name", "")))
	f["difficulty_tiers"] = ", ".join(PackedStringArray(tier_names))
	f["difficulty_default"] = String(data.difficulty_tier(data.difficulty_default()).get("name", ""))
	var keys: Array = data.recruitment().get("shortcut_keys", [])
	f["first_key"] = String(keys[0]) if not keys.is_empty() else "?"
	f["last_key"] = String(keys[keys.size() - 1]) if not keys.is_empty() else "?"
	var cheapest := ""
	for id in era(0).get("trainable", []):
		if cheapest == "" or metric(id, "cost") < metric(cheapest, "cost"):
			cheapest = id
	if cheapest != "":
		f["cheapest_unit"] = unit(cheapest)["name"]
		f["cheapest_cost"] = metric(cheapest, "cost")
		f["cheapest_seconds"] = max(0.0, metric(cheapest, "cost") - f["starting_supplies"]) \
			/ f["first_income"] if f["first_income"] > 0.0 else 0.0
		f["start_buys"] = int(floor(f["starting_supplies"] / metric(cheapest, "cost")))
	if era_count() > 1:
		var second := era(1)
		f["second_era"] = second["name"]
		f["second_xp"] = second["advance_experience"]
	var t0 := era(0).get("turret", {}) as Dictionary
	if not t0.is_empty():
		f["first_turret"] = t0["name"]
		f["first_turret_cost"] = t0["cost"]
		f["first_turret_range"] = t0["attack_range"]
	return f
