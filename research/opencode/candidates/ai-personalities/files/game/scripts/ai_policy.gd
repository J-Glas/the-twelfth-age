extends RefCounted
class_name AiPolicy

## One opponent policy profile, driven entirely by `game/data/ai.json`.
##
## This is the GDScript twin of `research/opencode/simulator/age_sim/policy_profiles.py`:
## same profile schema, same decision order, same formulas, so a measurement in the
## cheap simulator and a measurement in the game are readings of the same policy. Every
## decision goes through the same public calls the player's clicks use
## (train_unit / advance_era / buy_turret / upgrade_base) - no resource multiplier, no
## free unit, no direct state write (production D52).
##
## The decision pass is one bounded loop over the roster (never more than twelve rows)
## plus one loop over the living enemy bodies for the counter score: O(roster + bodies)
## per think tick, explainable, and every decision records a reason string that a test
## or a debug HUD can read.

var profile_id: String = ""
var profile: Dictionary = {}
var data: GameData

## Decision telemetry: reason prefix -> count, and the reason of the last decision.
var decisions: Dictionary = {}
var last_reason: String = ""

## Per-side base-health samples for the pressure window: side -> Array of [time, health].
var _health_log: Dictionary = {}


func _init(game_data: GameData, wanted_profile: String) -> void:
	data = game_data
	profile_id = wanted_profile
	var profiles: Dictionary = data.ai.get("profiles", {})
	profile = profiles.get(wanted_profile, {})


static func default_profile(game_data: GameData) -> String:
	return String(game_data.ai.get("default_profile", "shipped"))


func exists() -> bool:
	return not profile.is_empty()


# ------------------------------------------------------------------ tempo hooks

## The multipliers battle.gd::_tick_ai applies for this side: a profile may think
## faster or hesitate more, and those are data, not code.
func think_interval_multiplier() -> float:
	var tempo: Dictionary = profile.get("tempo", {})
	return float(tempo.get("think_interval_multiplier", 1.0))


func hesitation_multiplier() -> float:
	var tempo: Dictionary = profile.get("tempo", {})
	return float(tempo.get("hesitation_multiplier", 1.0))


# ------------------------------------------------------------------ scoring

func _enemy_mix(battle: Battle, side: int) -> Dictionary:
	## Share of each unit id among the living enemy bodies. Both armies stand on
	## one visible lane, so this is information the player also has.
	var counts: Dictionary = {}
	var total := 0.0
	for f in battle.units_of((1 - side)):
		if f.alive and f.unit_id != "":
			counts[f.unit_id] = float(counts.get(f.unit_id, 0.0)) + 1.0
			total += 1.0
	if total <= 0.0:
		return {}
	var mix: Dictionary = {}
	for uid in counts:
		mix[uid] = float(counts[uid]) / total
	return mix


func _enemy_ranged_share(battle: Battle, side: int) -> float:
	var enemy = battle.units_of((1 - side))
	if enemy.is_empty():
		return 0.0
	var ranged := 0.0
	for f in enemy:
		if f.alive and bool(battle.data.unit(f.unit_id).get("projectile", false)):
			ranged += 1.0
	return ranged / float(enemy.size())


func _trade_ratio(battle: Battle, side: int, row: Dictionary,
		mix: Dictionary) -> float:
	## How well one candidate body out-trades the observed enemy mix: how long this
	## body survives their damage relative to how long their bodies survive this
	## one's damage, weighted by how much of their army each of their units is.
	## In the current engine (neutral armour multipliers, no retreat) this is the
	## honest counter measure, computable from the two stat lines.
	if mix.is_empty():
		return 1.0
	var their_dps_on_me := 0.0
	var their_hp := 0.0
	for uid in mix:
		var their: Dictionary = battle.data.unit(uid)
		var share: float = float(mix[uid])
		their_dps_on_me += share * float(their.get("damage", 0.0)) \
			/ maxf(0.1, float(their.get("attack_interval", 1.0)))
		their_hp += share * float(their.get("health", 0.0))
	var my_dps: float = float(row.get("damage", 0.0)) \
		/ maxf(0.1, float(row.get("attack_interval", 1.0)))
	if their_dps_on_me <= 0.0 or my_dps <= 0.0 or their_hp <= 0.0:
		return 1.0
	var i_survive: float = float(row.get("health", 0.0)) / their_dps_on_me
	var they_survive: float = their_hp / my_dps
	return i_survive / maxf(0.001, they_survive)


func _unit_score(battle: Battle, side: int, unit_id: String) -> float:
	## The utility of one roster row for one side. Higher is better; it is a
	## preference, not a damage formula.
	var choice: Dictionary = profile.get("unit_choice", {})
	var row: Dictionary = battle.data.unit(unit_id)
	if String(choice.get("mode", "cost")) == "cost":
		# The shipped choice: iteration order is cost-descending and the first
		# affordable row wins, so the score is rank. Kept so the value mode is a
		# diff against the shipped behaviour rather than a mystery.
		return -float(row.get("cost", 0.0))
	var dps: float = float(row.get("damage", 0.0)) \
		/ maxf(0.1, float(row.get("attack_interval", 1.0)))
	var health: float = float(row.get("health", 0.0))
	var value: float = sqrt(maxf(0.0, dps * health))
	var cost_weight: float = float(choice.get("cost_weight", 0.0))
	if cost_weight > 0.0:
		value /= pow(maxf(1.0, float(row.get("cost", 0.0))), cost_weight)
	var melee_bias: float = float(choice.get("melee_bias", 1.0))
	var ranged_bonus: float = float(choice.get("ranged_bonus", 1.0))
	if float(row.get("attack_range", 0.0)) < 40.0:
		value *= melee_bias
	elif bool(row.get("projectile", false)) and ranged_bonus != 1.0:
		value *= ranged_bonus
	var chase_bias: float = float(choice.get("chase_bias", 0.0))
	if chase_bias > 0.0 and _enemy_ranged_share(battle, side) > 0.5:
		# A ranged-heavy enemy is best answered by bodies that close the
		# free-fire window sooner: speed is the counter the current rules have.
		value *= 1.0 + chase_bias * float(row.get("move_speed", 0.0)) / 100.0
	var adaptation: float = float(choice.get("adaptation", 0.0))
	if adaptation > 0.0:
		var ratio: float = _trade_ratio(battle, side, row, _enemy_mix(battle, side))
		value *= 1.0 + adaptation * clampf(ratio - 1.0, 0.0, 1.0)
	var diversity_penalty: float = float(choice.get("diversity_penalty", 0.0))
	if diversity_penalty > 0.0:
		# "My line is too much of one thing" reads the living line, not a
		# cumulative training ledger, so the GDScript twin and the Python twin
		# observe the same thing.
		var own_counts: Dictionary = {}
		var own_total := 0.0
		for f in battle.units_of(side):
			if f.alive and f.unit_id != "":
				own_counts[f.unit_id] = float(own_counts.get(f.unit_id, 0.0)) + 1.0
				own_total += 1.0
		if own_total > 0.0:
			var share: float = float(own_counts.get(unit_id, 0.0)) / own_total
			if share > float(choice.get("max_share", 0.55)):
				value *= 1.0 - diversity_penalty
	return value


# ------------------------------------------------------------------ reserve

func _army_floor(battle: Battle, side: int) -> int:
	var reserve: Dictionary = profile.get("reserve", {})
	var floor := int(reserve.get("army_floor", 3))
	# Era catch-up: when behind on the ladder, a thinner line is enough
	# justification to bank - the higher era's roster is the answer.
	if profile_id == "adaptive" \
			and battle.era_index((1 - side)) > battle.era_index(side):
		floor = mini(floor, 2)
	return floor


func _reserve(battle: Battle, side: int) -> float:
	var reserve: Dictionary = profile.get("reserve", {})
	var mode := String(reserve.get("mode", "early"))
	if not battle.next_era_available(side):
		return 0.0
	if battle.experience(side) < battle.era_advance_experience(side):
		return 0.0
	if mode == "none":
		return 0.0
	if mode == "gated":
		# The measured opening defect (the playtesting re-baseline): the shipped
		# policy banks the full era cost the moment the experience gate is met,
		# which freezes purchasing for ~44 s (220 supplies at 5/s) and loses the
		# opening to any side that keeps spending. The gate is an army floor:
		# buy the line first, bank behind it, let pressure override below.
		if battle.units_of(side).size() < _army_floor(battle, side):
			return 0.0
	return battle.era_advance_cost(side)


func _under_pressure(battle: Battle, side: int) -> bool:
	## Has this side's base lost health inside the pressure window? A base never
	## heals, so a threshold on the absolute remaining fraction is a ratchet: one
	## scratch would cut the fund for the rest of the match. A sliding window
	## cuts while the base is actually being hit and lets the fund re-engage once
	## the fire stops.
	var threat: Dictionary = profile.get("threat", {})
	var window: float = float(threat.get("pressure_window_seconds", 30.0))
	var base = battle.bases.get(side, null)
	if base == null:
		return false
	var log: Array = _health_log.get(side, [])
	if log.is_empty() or float(log[log.size() - 1][0]) != battle.match_time:
		log.append([battle.match_time, base.health])
		while log.size() > 2 and float(log[0][0]) < battle.match_time - window:
			log.pop_front()
		_health_log[side] = log
	var peak: float = float(base.health)
	for sample in log:
		peak = maxf(peak, float(sample[1]))
	return float(base.health) < peak - 1.0


# ------------------------------------------------------------------ the pass

func decide(battle: Battle, side: int) -> void:
	## One decision pass. Called from battle.gd::_tick_ai once per think tick,
	## after the hesitation roll; mistakes roll here so the shipped path's RNG
	## consumption is untouched.
	if battle.ended:
		return
	var tempo: Dictionary = profile.get("tempo", {})
	if battle._rng.randf() < float(tempo.get("mistake_chance", 0.0)):
		_note("mistake")
		return

	var reserve := _reserve(battle, side)
	var own_units: Array = battle.units_of(side)
	var enemy_units: Array = battle.units_of((1 - side))
	var base = battle.bases.get(side, null)
	var fraction: float = base.health / maxf(1.0, base.max_health) if base != null else 1.0
	var deficit: int = enemy_units.size() - own_units.size()
	var threat: Dictionary = profile.get("threat", {})
	var pressured := bool(threat.get("enabled", false)) and _under_pressure(battle, side)

	if bool(threat.get("enabled", false)):
		if deficit >= int(threat.get("army_deficit", 5)) or pressured:
			reserve *= float(threat.get("reserve_scale", 0.25))
		if own_units.is_empty():
			var closest := 9999.0
			for f in enemy_units:
				closest = minf(closest, absf(f.x - base.x))
			if closest < float(threat.get("emergency_gap", 420.0)):
				reserve = 0.0
	# Patience is only safe under soft pressure: hard-pressed, every second
	# without a body widens the gap, so filler beats waiting.
	var hard_pressure: bool = deficit >= int(threat.get("army_deficit", 5)) + 1 \
		or pressured or fraction < 0.5 or not bool(threat.get("enabled", false))
	if own_units.is_empty():
		hard_pressure = true

	# 1. Era advance.
	var reserve_cfg: Dictionary = profile.get("reserve", {})
	var min_army := int(reserve_cfg.get("min_army", 3))
	if profile_id == "adaptive" \
			and battle.era_index((1 - side)) > battle.era_index(side):
		min_army = mini(min_army, 2)
	if battle.next_era_available(side) and battle.can_advance_era(side)["ok"]:
		var cost := battle.era_advance_cost(side)
		if own_units.size() >= min_army \
				or battle.supplies(side) >= float(reserve_cfg.get(
					"era_eager_supply_ratio", 1.5)) * cost:
			if battle.advance_era(side):
				_note("advance era")
				return

	# 2. Turret.
	var defense: Dictionary = profile.get("defense", {})
	var pays_from_fund := bool(defense.get("pays_from_fund", false))
	if int(defense.get("max_turrets", 2)) > 0 \
			and battle.match_time > float(defense.get("turret_after_seconds", 120.0)):
		var turrets: Array = battle.turrets_of(side)
		if turrets.size() < int(defense.get("max_turrets", 2)) \
				and battle.can_buy_turret(side)["ok"]:
			var cost := float(battle.turret_row(side).get("cost", 0.0))
			var wallet := battle.supplies(side) if pays_from_fund \
				else battle.supplies(side) - reserve
			if wallet >= cost * float(defense.get("turret_cost_margin", 1.6)):
				if battle.buy_turret(side):
					_note("turret")
					return

	# 3. Base upgrade.
	if bool(defense.get("upgrade_base", false)) \
			and battle.match_time > float(defense.get("upgrade_after_seconds", 240.0)):
		var upgrades := int(battle.economy[side].get("base_upgrades", 0))
		if upgrades < int(defense.get("max_upgrades", 2)) \
				and battle.can_upgrade_base(side)["ok"]:
			var cost := battle.base_upgrade_cost(side)
			var wallet := battle.supplies(side) if pays_from_fund \
				else battle.supplies(side) - reserve
			if wallet >= cost * float(defense.get("upgrade_cost_margin", 1.4)):
				if battle.upgrade_base(side):
					_note("upgrade base")
					return

	# 4. Train.
	var roster: Array = battle.data.roster(battle.era_index(side))
	var spendable: float = battle.supplies(side) - reserve
	if battle.population(side) >= battle.population_cap():
		_note("wait (population full)")
		return
	var choice: Dictionary = profile.get("unit_choice", {})
	if String(choice.get("mode", "cost")) == "cost":
		# The shipped pick, verbatim: the roster is cost-descending, so the first
		# affordable row is the dearest affordable unit.
		for unit_id in roster:
			var row: Dictionary = battle.data.unit(unit_id)
			if spendable < float(row.get("cost", 0.0)):
				continue
			if battle.can_train(side, unit_id)["ok"]:
				if battle.train_unit(side, unit_id):
					_note("train %s" % unit_id)
				return
		_note("wait")
		return
	var scored: Array = []
	for unit_id in roster:
		scored.append([_unit_score(battle, side, unit_id), unit_id])
	scored.sort_custom(func(a, b): return a[0] > b[0])
	var best_id: String = scored[0][1]
	var best_cost: float = float(battle.data.unit(best_id).get("cost", 0.0))
	var patience: float = float(choice.get("counter_patience", 0.0))
	if patience > 0.0 and not hard_pressure and best_cost > spendable:
		# Under soft pressure the affordable filler is a club and the counter
		# body costs 2.6 clubs. Buying the filler resets the wallet to zero
		# every few seconds, so the counter is never reachable: the measured
		# mechanism that keeps a pressured policy mirroring a rush forever. A
		# patient policy waits when the counter is within reach.
		if battle.supplies(side) >= best_cost / (1.0 + patience):
			_note("wait for %s" % best_id)
			return
	for entry in scored:
		var unit_id: String = entry[1]
		var row: Dictionary = battle.data.unit(unit_id)
		if float(row.get("cost", 0.0)) <= spendable and battle.can_train(side, unit_id)["ok"]:
			if battle.train_unit(side, unit_id):
				_note("train %s" % unit_id)
			return
	_note("wait")


func _note(reason: String) -> void:
	last_reason = reason
	var prefix := reason.split(" ")[0]
	decisions[prefix] = int(decisions.get(prefix, 0)) + 1
