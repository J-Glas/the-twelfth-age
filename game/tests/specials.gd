extends "res://tests/test_harness.gd"

## Era-special harness: the active ability per era (docs/GAME_DESIGN_SPEC.md §2, REQ-I04).
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/specials.gd
##
## era_advance.gd covers the special's cost and cooldown bookkeeping; this suite covers the
## strike itself: the player's special resolves at once and damages every enemy body inside
## the declared radius of each strike position, the enemy's special telegraphs first and
## lands after the telegraph delay, strikes spread across the enemy half instead of stacking
## on one body, kills are credited through the normal damage path, and every refusal reason
## of `can_use_special` holds. Expected numbers come from game/data.

const DT := 1.0 / 60.0

var _started := false


func _process(_delta: float) -> bool:
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	var data: GameData = GameData.shared()
	var bounds: Dictionary = data.balance.get("battlefield", {})
	var unit_radius := float(bounds.get("unit_radius", 40.0))
	var special_row: Dictionary = data.special_for_era(0)
	var special_id := String(special_row.get("id", ""))
	var special_cost := float(special_row.get("cost", -1.0))
	var special_cd := float(special_row.get("cooldown", -1.0))
	var special_damage := float(special_row.get("damage", -1.0))
	var special_radius := float(special_row.get("radius", -1.0))
	var strikes := maxi(1, int(special_row.get("strikes", 1)))
	check(special_id != "", "era 0 has a special in the data", special_id)
	if special_id == "":
		_finish()
		return
	var cheapest := _cheapest(data, 0)
	var cheapest_row := data.unit(cheapest)
	var bounty := float(cheapest_row.get("bounty", 0.0))
	var xp_per_point := float(data.balance.get("economy", {}).get("damage_experience_per_point", 0.5))
	var kill_xp_fraction := float(data.balance.get("economy", {}).get("kill_experience_fraction", 0.6))

	# --- the player's special resolves at once and hits everything in radius -------------------
	var battle := _new_battle()
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 10000.0
	# Two enemy bodies inside the blast, plus a friendly body standing in the same blast:
	# the strike clears the enemy half and must never touch the attacker's own line.
	var near_a: Battle.Fighter = battle.spawn_unit_at(Battle.SIDE_ENEMY, cheapest, 2300.0)
	var near_b: Battle.Fighter = battle.spawn_unit_at(Battle.SIDE_ENEMY, cheapest, 2300.0 + special_radius * 0.25)
	var own: Battle.Fighter = battle.spawn_unit_at(Battle.SIDE_PLAYER, cheapest, 2310.0)
	near_a.cooldown = 99.0
	near_b.cooldown = 99.0
	own.cooldown = 99.0
	var hp_a := near_a.health
	var hp_b := near_b.health
	var hp_own := own.health
	var fired: Array = []
	battle.special_fired.connect(func(side: int, id: String) -> void:
		fired.append([side, id]))
	check(battle.use_special(Battle.SIDE_PLAYER), "the player's special fires")
	# A special row declares no attack type, so the blow counts as the data's default and
	# multiplies by the neutral row - the identity on the delivered matrix.
	var expected := special_damage * data.attack_multiplier("", String(cheapest_row["armor_class"]))
	check(near_a.health < hp_a, "a body inside the strike radius took the special's damage",
		"%s vs %s" % [near_a.health, hp_a])
	# Several strike radii can overlap one body, so the exact total is a strike-geometry
	# question; the per-strike damage is asserted exactly in the telegraph scenario below.
	check(near_a.health <= hp_a - expected + 0.05,
		"each strike that reached the body dealt the special's damage x the default multiplier",
		"%s vs at most %s" % [near_a.health, hp_a - expected])
	check(near_b.health < hp_b, "a second body inside the same radius took it too")
	check(own.health == hp_own, "the strike never damaged the attacker's own line",
		"%s vs %s" % [own.health, hp_own])
	check(fired.size() == 1 and int(fired[0][0]) == Battle.SIDE_PLAYER
		and String(fired[0][1]) == special_id,
		"special_fired fired once for the player's side with the special id", str(fired))
	check(battle.pending_specials.is_empty(),
		"the player's special resolves immediately, without a telegraph")
	battle.free()

	# --- strikes spread across the enemy half instead of stacking on one body -------------------
	var spread := _new_battle()
	spread.economy[Battle.SIDE_PLAYER]["supplies"] = 10000.0
	var left: Battle.Fighter = spread.spawn_unit_at(Battle.SIDE_ENEMY, cheapest, 2200.0)
	var right: Battle.Fighter = spread.spawn_unit_at(Battle.SIDE_ENEMY, cheapest, 2360.0)
	left.cooldown = 99.0
	right.cooldown = 99.0
	var hp_left := left.health
	var hp_right := right.health
	spread.use_special(Battle.SIDE_PLAYER)
	check(strikes >= 2, "the era 0 special declares more than one strike", str(strikes))
	check(left.health < hp_left and right.health < hp_right,
		"both ends of the enemy half were struck, not one stacked body",
		"%s/%s and %s/%s" % [left.health, hp_left, right.health, hp_right])
	spread.free()

	# --- a kill by the special goes through the normal credit path --------------------------------
	var kill := _new_battle()
	# A modest bank: the bounty credit must stay under the supply cap to be measurable.
	kill.economy[Battle.SIDE_PLAYER]["supplies"] = 500.0
	var prey: Battle.Fighter = kill.spawn_unit_at(Battle.SIDE_ENEMY, cheapest, 2300.0)
	prey.cooldown = 99.0
	kill.force_damage(prey, prey.health - special_damage, Battle.SIDE_PLAYER)
	var supplies_before := kill.supplies(Battle.SIDE_PLAYER)
	var xp_before := kill.experience(Battle.SIDE_PLAYER)
	kill.use_special(Battle.SIDE_PLAYER)
	check(not prey.alive, "the special killed the weakened body")
	check(_approx(kill.supplies(Battle.SIDE_PLAYER), supplies_before - special_cost
		+ bounty, 0.05),
		"the special's kill paid the bounty after its own cost", "%s vs %s"
		% [kill.supplies(Battle.SIDE_PLAYER), supplies_before - special_cost + bounty])
	# The enemy base can catch a strike too, so the experience is a lower bound: at least
	# the prey's damage xp plus the kill xp.
	check(kill.experience(Battle.SIDE_PLAYER) >= xp_before + special_damage * xp_per_point
		+ bounty * kill_xp_fraction - 0.05,
		"the special's damage and kill granted their experience",
		"%s vs at least %s" % [kill.experience(Battle.SIDE_PLAYER),
			xp_before + special_damage * xp_per_point + bounty * kill_xp_fraction])
	check(int(kill.economy[Battle.SIDE_PLAYER]["kills"]) == 1, "the special's kill was counted")
	kill.free()

	# --- the enemy's special telegraphs, then lands after the delay ---------------------------------
	var enemy := _new_battle()
	enemy.economy[Battle.SIDE_ENEMY]["supplies"] = 10000.0
	# The strike positions anchor on the player spawn (200) and the furthest friendly body,
	# so with the bystander at 2000 the three strikes land at 650/1100/1550: the victim at
	# 650 is inside exactly one radius, the bystander is outside all of them.
	var victim: Battle.Fighter = enemy.spawn_unit_at(Battle.SIDE_PLAYER, cheapest, 650.0)
	var bystander: Battle.Fighter = enemy.spawn_unit_at(Battle.SIDE_PLAYER, cheapest, 2000.0)
	victim.cooldown = 99.0
	bystander.cooldown = 99.0
	var telegraphs: Array = []
	enemy.special_telegraphed.connect(func(side: int, id: String, positions: Array) -> void:
		telegraphs.append([side, id, positions]))
	var hp_victim := victim.health
	var hp_bystander := bystander.health
	check(enemy.use_special(Battle.SIDE_ENEMY), "the enemy's special fires")
	check(victim.health == hp_victim, "the enemy's strike does not land during the telegraph")
	check(enemy.pending_specials.size() == 1, "the enemy's special is queued behind a telegraph")
	check(telegraphs.size() == 1 and int(telegraphs[0][0]) == Battle.SIDE_ENEMY
		and String(telegraphs[0][1]) == special_id,
		"special_telegraphed fired with the positions", str(telegraphs.size()))
	var positions: Array = telegraphs[0][2]
	check(positions.size() == strikes, "the telegraph carries one position per strike",
		"%s of %s" % [positions.size(), strikes])
	for i in range(120):
		enemy.step(DT)
	check(enemy.pending_specials.is_empty(), "the telegraph expired and the strike landed")
	check(_approx(victim.health, hp_victim - expected, 0.05),
		"the delayed strike damaged the player's body by the special's damage",
		"%s vs %s" % [victim.health, hp_victim - expected])
	check(bystander.health == hp_bystander,
		"a body outside every strike radius took nothing", "%s vs %s"
		% [bystander.health, hp_bystander])
	enemy.free()

	# --- charge progress and every refusal reason ----------------------------------------------------
	var gate := _new_battle()
	gate.economy[Battle.SIDE_PLAYER]["supplies"] = 10000.0
	check(gate.special_ready(Battle.SIDE_PLAYER) == 1.0, "a fresh special is fully charged")
	gate.use_special(Battle.SIDE_PLAYER)
	check(gate.special_ready(Battle.SIDE_PLAYER) == 0.0, "a just-fired special is at 0 charge")
	for i in range(int(special_cd * 60.0) + 6):
		gate.step(DT)
	check(gate.special_ready(Battle.SIDE_PLAYER) == 1.0,
		"the special is fully charged again after its cooldown")
	var recharging := gate.can_use_special(Battle.SIDE_PLAYER)
	gate.economy[Battle.SIDE_PLAYER]["special_cooldown"] = 1.0
	check(String(gate.can_use_special(Battle.SIDE_PLAYER)["reason"]) == "recharging",
		"a recharging special is refused")
	gate.economy[Battle.SIDE_PLAYER]["special_cooldown"] = 0.0
	gate.economy[Battle.SIDE_PLAYER]["supplies"] = 0.0
	check(String(gate.can_use_special(Battle.SIDE_PLAYER)["reason"]) == "not enough supplies",
		"a special above the bank is refused")
	gate.economy[Battle.SIDE_PLAYER]["supplies"] = 10000.0
	gate.paused = true
	check(String(gate.can_use_special(Battle.SIDE_PLAYER)["reason"]) == "paused",
		"a special is refused while paused")
	gate.paused = false
	gate.ended = true
	check(String(gate.can_use_special(Battle.SIDE_PLAYER)["reason"]) == "match over",
		"a special is refused after the match ended")
	gate.free()

	_finish()


func _approx(a: float, b: float, tol: float = 0.001) -> bool:
	## is_equal_approx() carries no tolerance in Godot 4; the suites need one.
	return absf(a - b) <= tol


func _cheapest(data: GameData, era_index: int) -> String:
	var cheapest := ""
	var lowest := INF
	for unit_id in data.roster(era_index):
		var cost := float(data.unit(String(unit_id)).get("cost", INF))
		if cost < lowest:
			lowest = cost
			cheapest = String(unit_id)
	return cheapest


func _new_battle() -> Battle:
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var battle := scene.instantiate() as Battle
	battle.setup({"seed": 9090, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	return battle


func _finish() -> void:
	print(JSON.stringify(summary("specials")))
	quit(0 if failures.is_empty() else 1)
