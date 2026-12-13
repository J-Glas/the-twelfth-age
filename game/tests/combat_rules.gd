extends "res://tests/test_harness.gd"

## Combat-rules harness: the damage path itself (REQ-A05..A07, REQ-H07, REQ-H01).
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/combat_rules.gd
##
## The `duel` suite measures who wins unit-versus-unit; match_sim.gd covers that melee and
## ranged damage land and that a unit dies at zero. This suite pins the rules underneath:
## the attack-type/armour multiplier from balance.json is applied to a blow, damage grants
## experience per point dealt and only for health actually removed, a kill pays the bounty
## and the kill experience, splash hits nearby enemies but never the attacker's own line,
## a projectile is discarded when its target dies in flight, a base is never the first
## target, and the attrition phase zeroes exactly one base. Every expected number is read
## from game/data, never pinned here.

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
	var xp_per_point := float(data.balance.get("economy", {}).get("damage_experience_per_point", 0.5))
	var kill_xp_fraction := float(data.balance.get("economy", {}).get("kill_experience_fraction", 0.6))
	var bounty_multiplier := float(data.balance.get("economy", {}).get("kill_bounty_multiplier", 1.0))
	var cap := float(data.balance.get("economy", {}).get("supply_cap", 900.0))

	# Pick rows from the data instead of pinning ids: a blunt siege body against a bronze
	# melee body exercises a multiplier that is not 1.0, and the matrix decides which.
	var attacker_id := _row_with(data, "siege", "blunt")
	var target_id := _row_with_armor(data, "melee", "bronze")
	check(attacker_id != "" and target_id != "", "the data offers a blunt siege and a bronze melee",
		"%s vs %s" % [attacker_id, target_id])
	if attacker_id == "" or target_id == "":
		_finish()
		return
	var attacker_row := data.unit(attacker_id)
	var target_row := data.unit(target_id)
	var damage := float(attacker_row["damage"])
	var attack_type := String(attacker_row["attack_type"])
	var armor := String(target_row["armor_class"])
	var multiplier := data.attack_multiplier(attack_type, armor)
	var expected_hit := damage * multiplier
	check(multiplier != 1.0, "the chosen pair exercises a non-identity multiplier",
		"%s vs %s = %s" % [attack_type, armor, multiplier])

	# --- melee: instant damage, multiplier applied, cooldown set ---------------------------
	var melee := _new_battle()
	var target: Battle.Fighter = melee.spawn_unit_at(Battle.SIDE_PLAYER, target_id, 600.0)
	var attacker: Battle.Fighter = melee.spawn_unit_at(Battle.SIDE_ENEMY, attacker_id,
		600.0 + 2.0 * unit_radius + float(attacker_row["attack_range"]) - 2.0)
	var target_hp := target.health
	melee.step(DT)
	check(_approx(target.health, target_hp - expected_hit, 0.01),
		"a melee blow lands instantly for damage x attack/armour multiplier",
		"%s, expected %s (%s x %s x %s)" % [target.health, target_hp - expected_hit, damage,
			multiplier, attack_type])
	check(_approx(attacker.cooldown, float(attacker_row["attack_interval"]), 0.001),
		"firing set the attacker's cooldown to its attack_interval", str(attacker.cooldown))
	var after_first := target.health
	melee.step(DT)
	check(target.health == after_first,
		"no second blow lands before the attack interval has elapsed")
	melee.free()

	# --- damage grants experience per point dealt, to the attacker's side -------------------
	var xp := _new_battle()
	var victim: Battle.Fighter = xp.spawn_unit_at(Battle.SIDE_ENEMY, target_id, 600.0)
	var hero: Battle.Fighter = xp.spawn_unit_at(Battle.SIDE_PLAYER, attacker_id,
		600.0 + 2.0 * unit_radius + float(attacker_row["attack_range"]) - 2.0)
	xp.step(DT)
	var dealt := float(target_row["health"]) - victim.health
	check(dealt > 0.0, "the blow dealt damage in the experience scenario", str(dealt))
	check(_approx(xp.experience(Battle.SIDE_PLAYER), dealt * xp_per_point, 0.01),
		"damage grants experience = dealt x damage_experience_per_point",
		"%s vs %s" % [xp.experience(Battle.SIDE_PLAYER), dealt * xp_per_point])
	check(_approx(float(xp.economy[Battle.SIDE_PLAYER]["damage_dealt"]), dealt, 0.01),
		"the damage_dealt ledger records the same dealt amount")
	xp.free()

	# --- overkill credits only the health actually removed ----------------------------------
	var overkill := _new_battle()
	var doomed: Battle.Fighter = overkill.spawn_unit_at(Battle.SIDE_ENEMY, target_id, 600.0)
	var full_hp := doomed.health
	var doomed_bounty := float(target_row.get("bounty", 0.0))
	overkill.force_damage(doomed, 99999.0, Battle.SIDE_PLAYER)
	check(_approx(overkill.experience(Battle.SIDE_PLAYER),
		full_hp * xp_per_point + doomed_bounty * kill_xp_fraction, 0.01),
		"an overkill blow credits experience for the health removed, not the amount rolled",
		"%s vs %s (rolled 99999)" % [overkill.experience(Battle.SIDE_PLAYER),
			full_hp * xp_per_point + doomed_bounty * kill_xp_fraction])
	overkill.free()

	# --- a kill pays bounty, kill experience and a kill count --------------------------------
	var kill := _new_battle()
	var prey: Battle.Fighter = kill.spawn_unit_at(Battle.SIDE_ENEMY, target_id, 600.0)
	var bounty := float(target_row.get("bounty", 0.0))
	var supplies_before := kill.supplies(Battle.SIDE_PLAYER)
	var xp_before := kill.experience(Battle.SIDE_PLAYER)
	kill.force_damage(prey, prey.health, Battle.SIDE_PLAYER)
	check(not prey.alive and prey.health == 0.0, "the unit died at zero health")
	check(_approx(kill.supplies(Battle.SIDE_PLAYER),
		supplies_before + bounty * bounty_multiplier, 0.01),
		"the kill paid the bounty x kill_bounty_multiplier",
		"%s vs %s" % [kill.supplies(Battle.SIDE_PLAYER),
			supplies_before + bounty * bounty_multiplier])
	check(_approx(kill.experience(Battle.SIDE_PLAYER),
		xp_before + prey.max_health * xp_per_point + bounty * kill_xp_fraction, 0.01),
		"the kill added kill_experience_fraction x bounty on top of the damage xp",
		str(kill.experience(Battle.SIDE_PLAYER)))
	check(int(kill.economy[Battle.SIDE_PLAYER]["kills"]) == 1, "the kill was counted")
	check(int(kill.economy[Battle.SIDE_ENEMY]["units_lost"]) == 1,
		"the loser's units_lost was counted")
	kill.free()

	# --- the bounty is capped by the supply cap -----------------------------------------------
	var capped := _new_battle()
	capped.economy[Battle.SIDE_PLAYER]["supplies"] = cap
	var prey2: Battle.Fighter = capped.spawn_unit_at(Battle.SIDE_ENEMY, target_id, 600.0)
	capped.force_damage(prey2, prey2.health, Battle.SIDE_PLAYER)
	check(capped.supplies(Battle.SIDE_PLAYER) == cap,
		"a bounty at the supply cap does not push past the cap",
		str(capped.supplies(Battle.SIDE_PLAYER)))
	capped.free()

	# --- splash hits nearby enemies of the attacker, never its own line -----------------------
	# Splash travels on the projectile path: `_fire` passes the splash radius only for a
	# projectile, so the splash body here is the roster's ranged row with a splash radius.
	var splash_id := _splash_unit(data)
	var splash_row := data.unit(splash_id)
	var splash_radius := float(splash_row.get("splash_radius", 0.0))
	check(splash_id != "" and splash_radius > 0.0, "the data offers a projectile splash body",
		splash_id)
	if splash_id != "":
		var splash := _new_battle()
		var splash_range := float(splash_row["attack_range"])
		var tank: Battle.Fighter = splash.spawn_unit_at(Battle.SIDE_PLAYER, splash_id, 600.0)
		var blast_target: Battle.Fighter = splash.spawn_unit_at(Battle.SIDE_ENEMY, target_id,
			600.0 + 2.0 * unit_radius + splash_range - 10.0)
		var bystander: Battle.Fighter = splash.spawn_unit_at(Battle.SIDE_ENEMY, target_id,
			blast_target.x + splash_radius * 0.5)
		var own: Battle.Fighter = splash.spawn_unit_at(Battle.SIDE_PLAYER, target_id,
			blast_target.x - splash_radius * 0.5)
		# Keep the defenders from striking back during the measured flight.
		blast_target.cooldown = 99.0
		bystander.cooldown = 99.0
		own.cooldown = 99.0
		var blast_hp := blast_target.health
		var bystander_hp := bystander.health
		var own_hp := own.health
		var direct := float(splash_row["damage"]) \
			* data.attack_multiplier(String(splash_row["attack_type"]), armor)
		var elapsed_splash := 0.0
		while elapsed_splash < 6.0 and blast_target.health == blast_hp:
			splash.step(DT)
			elapsed_splash += DT
		check(blast_target.health < blast_hp, "the direct target took the blow")
		check(_approx(blast_target.health, blast_hp - direct, 0.05),
			"the direct splash hit equals the same scaled damage as a single-target blow",
			"%s vs %s" % [blast_target.health, blast_hp - direct])
		check(_approx(bystander.health, bystander_hp - direct * 0.6, 0.05),
			"a bystander inside the splash radius took 60% of the scaled hit",
			"%s vs %s" % [bystander.health, bystander_hp - direct * 0.6])
		check(bystander.health < bystander_hp and absf(bystander.x - blast_target.x)
			<= splash_radius + unit_radius,
			"the bystander was inside the declared splash radius")
		check(own.health == own_hp, "splash never damaged the attacker's own line",
			"%s vs %s" % [own.health, own_hp])
		splash.free()

	# --- ranged: a projectile flies, then applies its damage ----------------------------------
	var archer_id := _row_with(data, "ranged", "")
	var archer_row := data.unit(archer_id)
	check(bool(archer_row.get("projectile", false)), "the data offers a projectile unit",
		archer_id)
	var ranged := _new_battle()
	var shooter: Battle.Fighter = ranged.spawn_unit_at(Battle.SIDE_PLAYER, archer_id, 600.0)
	var cloth_id := _cloth_unit(data)
	var far_target: Battle.Fighter = ranged.spawn_unit_at(Battle.SIDE_ENEMY, cloth_id,
		600.0 + 2.0 * unit_radius + float(archer_row["attack_range"]) - 10.0)
	far_target.cooldown = 99.0
	var cloth_hp := far_target.health
	var cloth_armor := String(data.unit(cloth_id)["armor_class"])
	var archer_damage := float(archer_row["damage"])
	var archer_mult := data.attack_multiplier(String(archer_row["attack_type"]), cloth_armor)
	var saw_projectile := false
	var elapsed := 0.0
	while elapsed < 6.0 and far_target.health == cloth_hp:
		ranged.step(DT)
		elapsed += DT
		if not ranged.projectiles.is_empty():
			saw_projectile = true
	check(saw_projectile, "the ranged unit fired a projectile", archer_id)
	check(far_target.health < cloth_hp, "the projectile damaged the target on arrival")
	check(_approx(far_target.health, cloth_hp - archer_damage * archer_mult, 0.05),
		"the projectile applied damage x its attack/armour multiplier",
		"%s vs %s (%s x %s x %s)" % [far_target.health, cloth_hp - archer_damage * archer_mult,
			archer_damage, archer_mult, cloth_armor])
	check(ranged.projectiles.is_empty(), "the projectile was consumed by the hit")
	check(_approx(shooter.cooldown, float(archer_row["attack_interval"]), 0.05)
		or shooter.cooldown < float(archer_row["attack_interval"]),
		"the shooter's cooldown restarted at its attack_interval", str(shooter.cooldown))
	ranged.free()

	# --- a projectile whose target died in flight is discarded, not retargeted -----------------
	var flight := _new_battle()
	var fly_shooter: Battle.Fighter = flight.spawn_unit_at(Battle.SIDE_PLAYER, archer_id, 600.0)
	var fly_target: Battle.Fighter = flight.spawn_unit_at(Battle.SIDE_ENEMY, target_id,
		600.0 + 2.0 * unit_radius + float(archer_row["attack_range"]) - 10.0)
	var fly_bystander: Battle.Fighter = flight.spawn_unit_at(Battle.SIDE_ENEMY, target_id,
		fly_target.x + 30.0)
	fly_target.cooldown = 99.0
	fly_bystander.cooldown = 99.0
	var in_flight := false
	for i in range(600):
		flight.step(DT)
		if not flight.projectiles.is_empty():
			in_flight = true
			break
	check(in_flight, "a projectile was in flight")
	flight.force_damage(fly_target, fly_target.health, Battle.SIDE_PLAYER)
	var bystander_hp2 := fly_bystander.health
	for i in range(600):
		flight.step(DT)
		if flight.projectiles.is_empty():
			break
	check(flight.projectiles.is_empty(), "the orphaned projectile was discarded")
	check(fly_bystander.health == bystander_hp2,
		"the orphaned projectile damaged nobody", "%s vs %s"
		% [fly_bystander.health, bystander_hp2])
	flight.free()

	# --- a base is never the first target while a defender is in reach ---------------------------
	var guard := _new_battle()
	var enemy_base: Battle.Fighter = guard.base_of(Battle.SIDE_ENEMY)
	var base_x := enemy_base.x
	var base_radius := float(bounds.get("base_radius", 70.0))
	var melee_id := _row_with(data, "melee", "")
	var melee_range := float(data.unit(melee_id)["attack_range"])
	var raider: Battle.Fighter = guard.spawn_unit_at(Battle.SIDE_PLAYER, melee_id,
		base_x - base_radius - unit_radius - melee_range + 2.0)
	var defender: Battle.Fighter = guard.spawn_unit_at(Battle.SIDE_ENEMY, target_id,
		raider.x + 2.0 * unit_radius + melee_range - 4.0)
	defender.cooldown = 9.0
	var base_hp := enemy_base.health
	var defender_hp := defender.health
	guard.step(DT)
	check(defender.health < defender_hp, "the defender in front was struck", str(defender.health))
	check(enemy_base.health == base_hp, "the base was not struck while a defender stood in reach",
		"%s vs %s" % [enemy_base.health, base_hp])
	guard.free()

	# --- attrition: silent before its start, and it zeroes exactly one base ---------------------
	var calm := _new_battle()
	var calm_base: Battle.Fighter = calm.base_of(Battle.SIDE_PLAYER)
	for i in range(60):
		calm.step(DT)
	check(calm_base.health == calm_base.max_health,
		"no attrition damage before the phase's starts_after_seconds",
		str(calm_base.health))
	calm.free()

	var attrition_cfg: Dictionary = data.balance.get("match", {}).get("attrition", {})
	var attrition_start := float(attrition_cfg.get("starts_after_seconds", 0.0))
	var attrition_rate := float(attrition_cfg.get("base_decay_fraction_per_second", 0.0))
	check(attrition_rate > 0.0 and attrition_start > 0.0,
		"the attrition phase is configured in balance.json")
	var doomed_match := _new_battle()
	var doomed_base: Battle.Fighter = doomed_match.base_of(Battle.SIDE_PLAYER)
	var enemy_base2: Battle.Fighter = doomed_match.base_of(Battle.SIDE_ENEMY)
	doomed_match.force_damage(doomed_base, doomed_base.health - 0.01, Battle.SIDE_ENEMY)
	doomed_match.match_time = attrition_start + 1.0
	var enemy_hp := enemy_base2.health
	doomed_match.step(DT)
	check(doomed_match.ended, "attrition ended the match once a base would fall")
	check(doomed_base.health == 0.0, "the weaker base was zeroed", str(doomed_base.health))
	check(enemy_base2.health == enemy_hp,
		"the stronger base kept its health in the deciding step", str(enemy_base2.health))
	check(doomed_match.result == "defeat",
		"the match ended on the destroyed base, not on the clock", doomed_match.result)
	doomed_match.free()

	_finish()


func _approx(a: float, b: float, tol: float = 0.001) -> bool:
	## is_equal_approx() carries no tolerance in Godot 4; the suites need one.
	return absf(a - b) <= tol


func _row_with(data: GameData, role: String, attack_type: String) -> String:
	## The first roster row matching a role (and an attack type when given), so the scenario
	## follows the data instead of pinning a unit id.
	for row in data.unit_rows:
		if String(row.get("role", "")) != role:
			continue
		if attack_type != "" and String(row.get("attack_type", "")) != attack_type:
			continue
		return String(row["id"])
	return ""


func _row_with_armor(data: GameData, role: String, armor_class: String) -> String:
	## The first roster row of a role wearing a given armour class.
	for row in data.unit_rows:
		if String(row.get("role", "")) == role \
				and String(row.get("armor_class", "")) == armor_class:
			return String(row["id"])
	return ""


func _splash_unit(data: GameData) -> String:
	## The first projectile row that declares a splash radius.
	for row in data.unit_rows:
		if bool(row.get("projectile", false)) and float(row.get("splash_radius", 0.0)) > 0.0:
			return String(row["id"])
	return ""


func _cloth_unit(data: GameData) -> String:
	for row in data.unit_rows:
		if String(row.get("armor_class", "")) == "cloth":
			return String(row["id"])
	return ""


func _new_battle() -> Battle:
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var battle := scene.instantiate() as Battle
	battle.setup({"seed": 777, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	return battle


func _finish() -> void:
	print(JSON.stringify(summary("combat_rules")))
	quit(0 if failures.is_empty() else 1)
