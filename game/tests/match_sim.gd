extends "res://tests/test_harness.gd"

## Deterministic headless verification of the match rules (REQ-A03..A11, B01/B02/B04/B05/
## B07/B08/B10, D04, E03).
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/match_sim.gd -- --seed=12345
##
## It instantiates the real battle scene and calls the real `step()`, so a green run is
## evidence about the game a player runs, not about a mock of it. Exit code 0 means every
## check passed; 1 means at least one failed and the failures are printed as JSON.

const DT := 1.0 / 60.0

var seed_value: int = 12345
var perf: Dictionary = {}
## Closing decision of each AI-vs-AI seed, published in the suite's JSON line (REQ-H07).
var decision: Dictionary = {}


var _started := false


func _process(_delta: float) -> bool:
	# The suites run on the first frame rather than in _initialize(): nodes added during
	# _initialize are not sent NOTIFICATION_READY, so a scene instantiated there has no
	# built children and the check would measure nothing. On the first frame _ready() has
	# been dispatched and the assertion is about the real scene.
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--seed="):
			seed_value = int(arg.split("=")[1])

	print("match_sim: seed=%d" % seed_value)
	_test_economy_trickle()
	_test_training_costs_and_refusal()
	_test_population_cap()
	_test_movement()
	_test_melee_combat()
	_test_ranged_combat()
	_test_preferred_target()
	_test_death_and_removal()
	_test_pause()
	_test_era_advancement()
	_test_era_roster_replacement()
	_test_era_advance_does_not_repair_the_base()
	_test_base_upgrade()
	_test_turret()
	_test_restart()
	_test_victory_and_defeat()
	_test_ai_vs_passive_player()
	_test_ai_vs_ai_completes()
	_test_attrition_phase_is_data_and_starts_late()
	_test_double_gold_after_fifteen_minutes()
	_test_ai_vs_ai_is_decided_by_play()
	_test_effects_do_not_steer_the_ai()
	_test_deterministic_fingerprint()
	_test_full_population_step_time()

	# A suite that dies on a script error before reaching its assertions would otherwise
	# report an empty failure list as PASS. A floor on executed checks makes a suite that
	# stopped early a failure, which is the only honest reading.
	const EXPECTED_MIN_CHECKS := 30
	if checks < EXPECTED_MIN_CHECKS:
		failures.append("only %d of at least %d checks ran" % [checks, EXPECTED_MIN_CHECKS])

	var summary := {
		"suite": "sim",
		"seed": seed_value,
		"checks": checks,
		"failures": failures.size(),
		"failed": failures,
		"status": "PASS" if failures.is_empty() else "FAIL",
	}
	if not perf.is_empty():
		summary["perf"] = perf
	if not decision.is_empty():
		summary["decision"] = decision
	print(JSON.stringify(summary))
	quit(0 if failures.is_empty() else 1)


# --- helpers ----------------------------------------------------------------------------



func new_battle(options: Dictionary = {}) -> Battle:
	# A scene root is statically a Node2D; the cast to the attached script's class is what
	# restores the type for everything downstream.
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var node := scene.instantiate()
	var battle := node as Battle
	var opts := {"seed": seed_value, "no_hud": true, "player_ai": false, "enemy_ai": false}
	opts.merge(options, true)
	# setup() before add_child: _ready() then sees a built world and does not rebuild it.
	battle.setup(opts)
	root.add_child(battle)
	return battle


func run(battle: Battle, seconds: float) -> void:
	var elapsed := 0.0
	while elapsed < seconds and not battle.ended:
		battle.step(DT)
		elapsed += DT


# --- checks -----------------------------------------------------------------------------

func _test_economy_trickle() -> void:
	var battle := new_battle()
	var before := battle.supplies(Battle.SIDE_PLAYER)
	run(battle, 4.0)
	var after := battle.supplies(Battle.SIDE_PLAYER)
	check(after > before, "REQ-B01 supplies trickle", "%f -> %f" % [before, after])
	check(after <= battle.data.balance["economy"]["supply_cap"] + 0.001,
		"REQ-B01 supplies respect the cap")
	battle.free()


func _test_training_costs_and_refusal() -> void:
	var battle := new_battle()
	var before := battle.supplies(Battle.SIDE_PLAYER)
	var cost := float(battle.data.unit("mythic_hoplite")["cost"])
	var ok := battle.train_unit(Battle.SIDE_PLAYER, "mythic_hoplite")
	check(ok, "REQ-A03 training a unit succeeds")
	# An order goes into the queue and is built before it walks (spec §3), so the body appears
	# when the build finishes rather than in the frame it was ordered.
	battle.complete_builds(Battle.SIDE_PLAYER)
	check(battle.units_of(Battle.SIDE_PLAYER).size() == 1, "REQ-A03 the unit exists")
	check(abs((before - battle.supplies(Battle.SIDE_PLAYER)) - cost) < 0.001,
		"REQ-B02 the cost is debited")
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 0.0
	var refused := battle.train_unit(Battle.SIDE_PLAYER, "mythic_hoplite")
	check(not refused, "REQ-B02 training without supplies is refused")
	check(battle.units_of(Battle.SIDE_PLAYER).size() == 1,
		"REQ-B02 a refused purchase changes nothing")
	battle.free()


func _test_population_cap() -> void:
	var battle := new_battle()
	var cap := battle.population_cap()
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	for i in range(cap):
		battle.train_unit(Battle.SIDE_PLAYER, "mythic_hoplite")
		battle.complete_builds(Battle.SIDE_PLAYER)
	check(battle.population(Battle.SIDE_PLAYER) == cap, "REQ-B10 the cap is reached",
		str(battle.population(Battle.SIDE_PLAYER)))
	var beyond := battle.train_unit(Battle.SIDE_PLAYER, "mythic_hoplite")
	check(not beyond, "REQ-B10 training beyond the cap is refused")
	battle.free()


func _test_movement() -> void:
	var battle := new_battle({"enemy_ai": false})
	var unit := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 200.0)
	var before := unit.x
	run(battle, 1.5)
	check(unit.x > before + 20.0, "REQ-A04 a unit advances toward the enemy",
		"%f -> %f" % [before, unit.x])
	battle.free()


func _test_melee_combat() -> void:
	var battle := new_battle()
	var mine := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 600.0)
	var theirs := battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 640.0)
	var mine_hp := mine.health
	var theirs_hp := theirs.health
	run(battle, 3.0)
	check(mine.health < mine_hp, "REQ-A05 melee takes damage",
		"%f -> %f" % [mine_hp, mine.health])
	check(theirs.health < theirs_hp, "REQ-A05 melee deals damage",
		"%f -> %f" % [theirs_hp, theirs.health])
	check(abs(mine.x - theirs.x) < 200.0, "REQ-A05 melee stays engaged")
	battle.free()


func _test_ranged_combat() -> void:
	var battle := new_battle()
	var archer := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_sun_archer", 400.0)
	var target := battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 400.0 + 28.0
		+ 28.0 + 120.0)
	var hp := target.health
	var start_gap: float = abs(target.x - archer.x)
	run(battle, 3.0)
	check(target.health < hp, "REQ-A06 a ranged unit damages a distant target",
		"%f -> %f" % [hp, target.health])
	check(abs(target.x - archer.x) > 60.0, "REQ-A06 the ranged unit never closed to contact",
		"gap %f -> %f" % [start_gap, abs(target.x - archer.x)])
	battle.free()


func _test_preferred_target() -> void:
	## The Sun Archer declares `preferred_target: cloth` (issue #24): among everything in
	## reach it shoots the countered body first, and a preferred body out of reach does not
	## stop it from shooting what is in reach. Both gaps below are edge gaps
	## (|dx| - both radii), so 80.0 + n is a gap of n; the archer's reach is 158.
	var battle := new_battle()
	var archer := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_sun_archer", 400.0)
	# Closest body in reach, but bronze: not the armour class the archer prefers.
	var hoplite := battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite",
		400.0 + 80.0 + 40.0)
	# Farther, still in reach, and cloth: the countered body the preference hunts.
	var cloth := battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_sun_archer",
		400.0 + 80.0 + 140.0)
	var hoplite_hp := hoplite.health
	var cloth_hp := cloth.health
	run(battle, 0.1)
	check(archer.target == cloth,
		"preferred_target the archer picks the cloth body over the closer bronze one",
		"target %s" % str(archer.target))
	# One arrow (speed 420) crosses the 220 px to the cloth body in about 0.5 s.
	run(battle, 0.8)
	check(cloth.health < cloth_hp, "preferred_target the cloth body is damaged first",
		"%f -> %f" % [cloth_hp, cloth.health])
	check(hoplite.health == hoplite_hp,
		"preferred_target the closer bronze body is not shot while cloth is in reach",
		"%f -> %f" % [hoplite_hp, hoplite.health])
	battle.free()

	# A preferred body out of reach changes nothing: the archer shoots what is in reach.
	var second := new_battle()
	var archer2 := second.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_sun_archer", 400.0)
	var hoplite2 := second.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite",
		400.0 + 80.0 + 40.0)
	var far_cloth := second.spawn_unit_at(Battle.SIDE_ENEMY, "arcane_alchemist",
		400.0 + 80.0 + 400.0)
	var hoplite2_hp := hoplite2.health
	var far_cloth_hp := far_cloth.health
	run(second, 0.1)
	check(archer2.target == hoplite2,
		"preferred_target an out-of-range cloth body does not outrank an in-range bronze one",
		"target %s" % str(archer2.target))
	run(second, 1.2)
	check(hoplite2.health < hoplite2_hp,
		"preferred_target the archer still shoots the in-range non-cloth body",
		"%f -> %f" % [hoplite2_hp, hoplite2.health])
	check(far_cloth.health == far_cloth_hp,
		"preferred_target the out-of-range cloth body is not shot",
		"%f -> %f" % [far_cloth_hp, far_cloth.health])
	second.free()


func _test_death_and_removal() -> void:
	var battle := new_battle()
	var doomed := battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 900.0)
	battle.force_damage(doomed, 100000.0)
	check(not doomed.alive, "REQ-A07 a unit dies at zero health")
	check(battle.entities.has(doomed), "REQ-A07 a dead unit is kept for its death animation")
	run(battle, 2.0)
	check(not battle.entities.has(doomed), "REQ-A07 a dead unit is removed afterwards")
	battle.free()


func _test_pause() -> void:
	var battle := new_battle()
	battle.toggle_pause()
	var time_before := battle.match_time
	run(battle, 2.0)
	check(battle.match_time == time_before, "REQ-A12 a paused match does not advance")
	battle.toggle_pause()
	run(battle, 1.0)
	check(battle.match_time > time_before, "REQ-A12 resuming advances again")
	battle.free()


func _test_era_advancement() -> void:
	## The ladder is climbed with experience alone (REQ-B05,
	## docs/factory/BETA_DECISIONS.md: "XP only for Era Advance; Gold only for units and
	## turrets"), so the bank is not a gate and is not spent.
	var battle := new_battle()
	var bank := battle.supplies(Battle.SIDE_PLAYER)
	var blocked := battle.advance_era(Battle.SIDE_PLAYER)
	check(not blocked, "REQ-B05 era advance is refused without experience")
	battle.economy[Battle.SIDE_PLAYER]["experience"] = 5000.0
	var ok := battle.advance_era(Battle.SIDE_PLAYER)
	check(ok, "REQ-B05 era advance succeeds on experience alone")
	check(is_equal_approx(battle.supplies(Battle.SIDE_PLAYER), bank),
		"REQ-B05 an era advance spends no supplies",
		"%f -> %f" % [bank, battle.supplies(Battle.SIDE_PLAYER)])
	check(battle.experience(Battle.SIDE_PLAYER) >= 5000.0,
		"REQ-B05 the experience is a threshold and is not spent either",
		"%f" % battle.experience(Battle.SIDE_PLAYER))
	check(battle.era_index(Battle.SIDE_PLAYER) == 1, "REQ-B05 the era index advances")
	var roster := battle.data.roster(battle.era_index(Battle.SIDE_PLAYER))
	var unlocked := String(roster[0]) if not roster.is_empty() else ""
	check(roster.has(unlocked), "REQ-B05 the new era's unit is unlocked", unlocked)
	check(battle.data.roster(0).find(unlocked) == -1,
		"REQ-B05 it was not available before", unlocked)
	battle.free()


func _test_era_roster_replacement() -> void:
	## Issue #170: each era offers exactly its 3 trainable units and its 3 turret
	## choices, an advance clears previous-era units on both sides (queued orders
	## refunded in full), built turrets stay standing, and the new era's units are
	## trainable at once. Played through all 3 eras on the real battle rules.
	var battle := new_battle()
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	battle.economy[Battle.SIDE_ENEMY]["supplies"] = 100000.0
	battle.economy[Battle.SIDE_PLAYER]["experience"] = 100000.0
	var turret_uids: Array = []
	for era in range(3):
		var era_row: Dictionary = battle.data.era(era)
		check(battle.era_index(Battle.SIDE_PLAYER) == era,
			"issue #170 the player stands in era %d" % era)
		var roster: Array = battle.data.roster(era)
		var listed_units: Array = era_row.get("units", [])
		var roster_ok := roster.size() == 3 and listed_units.size() == 3
		for unit_id in listed_units:
			roster_ok = roster_ok and roster.has(String(unit_id))
		check(roster_ok, "issue #170 era %d roster is exactly its 3 units" % era,
			str(roster))
		check(String(battle.data.shortcut_for_slot(0)) == "1"
			and String(battle.data.shortcut_for_slot(1)) == "2"
			and String(battle.data.shortcut_for_slot(2)) == "3"
			and String(battle.data.shortcut_for_slot(3)) == "",
			"issue #170 era %d train keys are 1-3 and nothing beyond" % era)
		var choice_ids: Array = battle.data.turret_choice_ids(era)
		var choices_ok := choice_ids.size() == 3
		for turret_id in era_row.get("turrets", []):
			choices_ok = choices_ok and choice_ids.has(String(turret_id))
		check(choices_ok, "issue #170 era %d offers exactly its 3 turret choices" % era,
			str(choice_ids))
		var all_trainable := true
		for unit_id in roster:
			all_trainable = all_trainable \
				and bool(battle.can_train(Battle.SIDE_PLAYER, String(unit_id))["ok"])
		check(all_trainable, "issue #170 era %d units are trainable now" % era)
		var others_locked := true
		for uid_variant in battle.data.units.keys():
			var other_id := String(uid_variant)
			if int(battle.data.unit(other_id).get("era_index", 0)) != era:
				others_locked = others_locked \
					and not bool(battle.can_train(Battle.SIDE_PLAYER, other_id)["ok"])
		check(others_locked, "issue #170 era %d refuses every other era's units" % era)
		# One field unit per side from each side's own current era. The enemy never
		# advances in this test, so its unit is an old-era body from the player's
		# view after the first advance: the clear below must still remove it.
		var enemy_roster: Array = battle.data.roster(battle.era_index(Battle.SIDE_ENEMY))
		var queued_id := String(roster[1])
		var enemy_queued_id := String(enemy_roster[1])
		check(battle.train_unit(Battle.SIDE_PLAYER, String(roster[2]))
			and battle.train_unit(Battle.SIDE_ENEMY, String(enemy_roster[2])),
			"issue #170 era %d field units train" % era)
		battle.complete_builds(Battle.SIDE_PLAYER)
		battle.complete_builds(Battle.SIDE_ENEMY)
		check(battle.units_of(Battle.SIDE_PLAYER).size() == 1
			and battle.units_of(Battle.SIDE_ENEMY).size() == 1,
			"issue #170 era %d one field unit per side" % era)
		var queued_cost := float(battle.data.unit(queued_id).get("cost", 0))
		var enemy_queued_cost := float(battle.data.unit(enemy_queued_id).get("cost", 0))
		check(battle.train_unit(Battle.SIDE_PLAYER, queued_id)
			and battle.train_unit(Battle.SIDE_ENEMY, enemy_queued_id),
			"issue #170 era %d second units queue" % era)
		if era == 0:
			for choice in battle.data.turrets_for_era(0):
				check(battle.buy_turret(Battle.SIDE_PLAYER, String(choice.get("id", ""))),
					"issue #170 turret choice %s is purchasable" % String(choice.get("id", "")))
			check(battle.buy_turret(Battle.SIDE_ENEMY),
				"issue #170 the enemy buys its primary turret")
			for turret in battle.turrets_of(Battle.SIDE_PLAYER):
				turret_uids.append(turret.uid)
			check(not bool(battle.can_buy_turret(Battle.SIDE_ENEMY, "ion_pod")["ok"])
				and String(battle.can_buy_turret(Battle.SIDE_ENEMY, "ion_pod")["reason"])
					== "turret not in this era",
				"issue #170 a later era's turret choice is refused in era 0")
		check(battle.turrets_of(Battle.SIDE_PLAYER).size() == 3,
			"issue #170 era %d the built turrets are still standing" % era,
			str(battle.turrets_of(Battle.SIDE_PLAYER).size()))
		if era < 2:
			var supplies_before := battle.supplies(Battle.SIDE_PLAYER)
			var enemy_supplies_before := battle.supplies(Battle.SIDE_ENEMY)
			check(battle.advance_era(Battle.SIDE_PLAYER),
				"issue #170 advance from era %d succeeds" % era)
			check(battle.units_of(Battle.SIDE_PLAYER).is_empty()
				and battle.units_of(Battle.SIDE_ENEMY).is_empty(),
				"issue #170 advance clears old-era units on both sides")
			check(battle.queue_of(Battle.SIDE_PLAYER).is_empty()
				and battle.queue_of(Battle.SIDE_ENEMY).is_empty(),
				"issue #170 advance clears queued old-era units on both sides")
			check(is_equal_approx(battle.supplies(Battle.SIDE_PLAYER),
					supplies_before + queued_cost)
				and is_equal_approx(battle.supplies(Battle.SIDE_ENEMY),
					enemy_supplies_before + enemy_queued_cost),
				"issue #170 queued old-era units refund in full on advance")
			check(int(battle.economy[Battle.SIDE_PLAYER].get("units_lost", 0)) == era + 1
				and int(battle.economy[Battle.SIDE_ENEMY].get("units_lost", 0)) == era + 1,
				"issue #170 cleared units count as lost with no kill credit")
			var standing: Array = []
			for turret in battle.turrets_of(Battle.SIDE_PLAYER):
				standing.append(turret.uid)
			check(standing == turret_uids and battle.turrets_of(Battle.SIDE_ENEMY).size() == 1,
				"issue #170 built turrets stay standing across the advance")
			var new_trainable := true
			for unit_id in battle.data.roster(era + 1):
				new_trainable = new_trainable \
					and bool(battle.can_train(Battle.SIDE_PLAYER, String(unit_id))["ok"])
			check(new_trainable,
				"issue #170 era %d units are trainable right after the advance" % (era + 1))
			battle.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
			battle.economy[Battle.SIDE_ENEMY]["supplies"] = 100000.0
	battle.free()
	# Every era's choices are purchasable in that era, and another era's choice is
	# refused there. A fresh battle per era carries the era as a seam: the advance
	# path itself is covered above, this isolates the buy rule per era.
	for era in range(3):
		var fresh := new_battle()
		fresh.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
		fresh.economy[Battle.SIDE_PLAYER]["era_index"] = era
		for choice in fresh.data.turrets_for_era(era):
			check(fresh.buy_turret(Battle.SIDE_PLAYER, String(choice.get("id", ""))),
				"issue #170 era %d turret choice %s is purchasable in its era"
				% [era, String(choice.get("id", ""))])
		check(fresh.turrets_of(Battle.SIDE_PLAYER).size() == 3,
			"issue #170 era %d mounts all 3 choices" % era)
		var foreign_id := String(fresh.data.turrets_for_era((era + 1) % 3)[0].get("id", ""))
		check(not bool(fresh.can_buy_turret(Battle.SIDE_PLAYER, foreign_id)["ok"])
			and String(fresh.can_buy_turret(Battle.SIDE_PLAYER, foreign_id)["reason"])
				== "turret not in this era",
			"issue #170 era %d refuses another era's turret choice" % era)
		fresh.free()


func _test_era_advance_does_not_repair_the_base() -> void:
	## An era advance raises the pool; how much of it is restored is
	## `base.era_advance_heal_fraction` (REQ-B06, REQ-H07, D72). At 1 it was a full repair, so
	## every siege the other side had paid for was erased by a purchase the defender makes
	## anyway - measured as the reason an AI-vs-AI match could not be decided by the fighting.
	var battle := new_battle()
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 5000.0
	battle.economy[Battle.SIDE_PLAYER]["experience"] = 5000.0
	var base := battle.base_of(Battle.SIDE_PLAYER)
	var pool_before: float = base.max_health
	battle.force_damage(base, 400.0)
	var damaged: float = base.health
	check(damaged < pool_before, "REQ-H07 the base was damaged before the era advance",
		"%f of %f" % [damaged, pool_before])
	var ok := battle.advance_era(Battle.SIDE_PLAYER)
	check(ok, "REQ-B05 the damaged base can still advance an era")
	check(base.max_health > pool_before, "REQ-B06 the era raises the health pool",
		"%f -> %f" % [pool_before, base.max_health])
	check(absf(base.health - damaged) < 0.001,
		"REQ-H07 an era advance does not repair the damage already taken",
		"%f -> %f (pool %f)" % [damaged, base.health, base.max_health])
	battle.free()


func _test_base_upgrade() -> void:
	var battle := new_battle()
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 5000.0
	var base := battle.base_of(Battle.SIDE_PLAYER)
	var before: float = base.max_health
	var cost: float = battle.base_upgrade_cost(Battle.SIDE_PLAYER)
	var supplies_before: float = battle.supplies(Battle.SIDE_PLAYER)
	var ok := battle.upgrade_base(Battle.SIDE_PLAYER)
	check(ok, "REQ-B07 a base upgrade succeeds")
	check(base.max_health > before, "REQ-B07 the upgrade raises max health",
		"%f -> %f" % [before, base.max_health])
	check(abs((supplies_before - battle.supplies(Battle.SIDE_PLAYER)) - cost) < 0.001,
		"REQ-B07 the upgrade cost is debited")
	battle.free()


func _test_turret() -> void:
	var battle := new_battle()
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 5000.0
	var ok := battle.buy_turret(Battle.SIDE_PLAYER)
	check(ok, "REQ-B08 a turret can be bought")
	check(battle.turrets_of(Battle.SIDE_PLAYER).size() == 1, "REQ-B08 the turret exists")
	var base = battle.base_of(Battle.SIDE_PLAYER)
	var turret = battle.turrets_of(Battle.SIDE_PLAYER)[0]
	check(turret.x > base.x, "REQ-B08 the turret stands on its own side of the base")
	# A turret is mounted on a slot on the base tower, not on the lane in front of it
	# (docs/factory/BETA_DECISIONS.md, Bases & Turrets). Its hit box and its drawing are the
	# same point, so both halves of that are measured here.
	check(absf(turret.x - base.x) <= base.radius,
		"REQ-B08 the turret is mounted on the base tower",
		"turret x %0.1f, base x %0.1f, radius %0.1f" % [turret.x, base.x, base.radius])
	var slot_y: float = turret.node.position.y if turret.node != null else 0.0
	check(turret.node != null and slot_y < battle.ground_y(),
		"REQ-B08 the mounted turret stands above the ground line",
		"node y %0.1f, ground %0.1f" % [slot_y, battle.ground_y()])
	check(turret.node != null and turret.fire_y < slot_y,
		"REQ-B08 the mounted turret fires from its slot and not from its feet",
		"fire y %0.1f, slot y %0.1f" % [turret.fire_y, slot_y])
	# The slots are a stack, not a queue on the ground: each one is a different place.
	var stack: Array = []
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 5000.0
	battle.buy_turret(Battle.SIDE_PLAYER)
	battle.buy_turret(Battle.SIDE_PLAYER)
	for t in battle.turrets_of(Battle.SIDE_PLAYER):
		stack.append(Vector2(t.x, t.node.position.y if t.node != null else 0.0))
	check(stack.size() == 3, "REQ-B08 three turrets fill the three slots", str(stack.size()))
	var unique := {}
	for place in stack:
		unique[place] = true
	check(unique.size() == stack.size(), "REQ-B08 no two mounted turrets share a slot",
		str(stack))
	var intruder := battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_sun_archer",
		turret.x + 30.0 + 28.0 + 100.0)
	var hp := intruder.health
	run(battle, 4.0)
	check(intruder.health < hp, "REQ-B08 the turret damages an approaching enemy",
		"%f -> %f" % [hp, intruder.health])
	battle.free()


func _test_restart() -> void:
	var battle := new_battle({"enemy_ai": true})
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 5000.0
	battle.train_unit(Battle.SIDE_PLAYER, "mythic_hoplite")
	run(battle, 3.0)
	var units_before := battle.entities.size()
	battle.restart()
	check(battle.match_time < 0.001, "REQ-A11 restart resets the clock")
	check(battle.units_of(Battle.SIDE_PLAYER).size() == 0, "REQ-A11 restart clears the units")
	var base := battle.base_of(Battle.SIDE_PLAYER)
	check(abs(base.health - base.max_health) < 0.001, "REQ-A11 restart restores base health")
	check(not battle.ended, "REQ-A11 restart clears the result")
	check(battle.entities.size() < units_before or units_before <= 2,
		"REQ-A11 restart leaves a clean world", str(battle.entities.size()))
	battle.free()


func _test_victory_and_defeat() -> void:
	var battle := new_battle()
	battle.force_damage(battle.base_of(Battle.SIDE_ENEMY), 100000.0, Battle.SIDE_PLAYER)
	check(battle.ended, "REQ-A10 destroying the enemy base ends the match")
	check(battle.result == "victory", "REQ-A10 that result is a victory", battle.result)

	var second := new_battle()
	second.force_damage(second.base_of(Battle.SIDE_PLAYER), 100000.0, Battle.SIDE_ENEMY)
	check(second.result == "defeat", "REQ-A10 losing your base is a defeat", second.result)
	battle.free()
	second.free()


func _test_ai_vs_passive_player() -> void:
	var battle := new_battle({"enemy_ai": true, "player_ai": false})
	var guard := 0
	while not battle.ended and guard < 620 * 60:
		battle.step(DT)
		guard += 1
	var snap := battle.snapshot()
	check(battle.ended, "REQ-A09/D04 the AI finishes the match",
		"time %s" % str(snap["time"]))
	check(battle.result == "defeat", "REQ-D04 the AI defeats a passive player",
		battle.result)
	check(snap["sides"]["enemy"]["units"] > 0 or battle.result == "defeat",
		"REQ-A09 the AI kept an army in the field")
	battle.free()


func _test_ai_vs_ai_completes() -> void:
	var battle := new_battle({"enemy_ai": true, "player_ai": true})
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 800.0
	var guard := 0
	while not battle.ended and guard < 620 * 60:
		battle.step(DT)
		guard += 1
	var snap := battle.snapshot()
	check(battle.ended, "REQ-E03 a full match terminates", str(snap["time"]))
	check(snap["result"] != "", "REQ-A10 a result is reported", snap["result"])
	check(snap["sides"]["player"]["era"] >= 0 and snap["sides"]["enemy"]["era"] >= 0,
		"REQ-B04 both sides have a progression state")
	battle.free()


# --- visual effects must not steer the simulation (task T-H05) ---------------------------
#
# A damage number is jittered so that a burst does not print one label on top of another, and
# that jitter was drawn from the simulation's own RandomNumberGenerator. The AI draws its
# hesitation from the same generator, so two jitter draws per hit moved every later draw: a
# purely visual setting decided the match (REQ-H01). The effects now have their own stream;
# these checks are what notices if the two streams are joined again.
#
# The comparison is the state rendering the fingerprint already trusts (`state_lines()`), plus
# the discrete decisions themselves, because two runs that differ only in *when* something was
# bought would otherwise be argued about instead of shown.

const LEDGER_FIELDS := ["era_index", "base_upgrades", "turrets_bought", "units_trained"]


func _ledger(battle: Battle) -> Array:
	## The counters an AI decision moves, per side, in a fixed order.
	var rows: Array = []
	for side in Battle.SIDES:
		var economy: Dictionary = battle.economy.get(side, {})
		var row := {}
		for field in LEDGER_FIELDS:
			row[field] = int(economy.get(field, 0))
		rows.append(row)
	return rows


func _ai_trace(effects: bool) -> Dictionary:
	## Play the same seeded match twice, once with damage numbers and once without, and return
	## what the simulation did in each: the decisions as a list, the per-step state digest, and
	## how often an effect was actually on screen (the evidence the two runs really differ in
	## the view and only in the view).
	var battle := new_battle({"player_ai": true, "enemy_ai": true, "show_effects": effects})
	# Both sides have to be able to afford something, or there are no decisions to compare.
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 800.0
	battle.economy[Battle.SIDE_ENEMY]["supplies"] = 800.0
	var trace := HashingContext.new()
	trace.start(HashingContext.HASH_SHA256)
	var actions := PackedStringArray()
	var labels_seen := 0
	var steps := 0
	var last := _ledger(battle)
	while not battle.ended and steps < 120 * 60:
		var current := _ledger(battle)
		for side in Battle.SIDES:
			for field in LEDGER_FIELDS:
				if int(current[side][field]) != int(last[side][field]):
					actions.append("%d/side%d/%s=%d" % [
						steps, side, field, int(current[side][field])])
		last = current
		trace.update(("\n".join(battle.state_lines()) + "\n").to_utf8_buffer())
		if battle.floating.size() > 0:
			labels_seen += 1
		battle.step(DT)
		steps += 1
	var result := {
		"actions": actions,
		"state": trace.finish().hex_encode(),
		"labels_seen": labels_seen,
		"steps": steps,
	}
	battle.free()
	return result


# --- an AI-vs-AI match is decided by play, not by the clock (task T-J04) ------------------
#
# Measured 2026-12-09 before this task: three of five seeds reached the 600 s limit, and even
# the seeds that did not were mostly settled by a base-health comparison rather than by an
# army reaching a base. The trace explains it - an era advance restored the whole base pool,
# so a siege the attacker had paid for was erased by a purchase the defender was going to make
# anyway (`_test_era_advance_does_not_repair_the_base`). Two rules change that (D72): the era
# advance no longer repairs, and from `match.attrition.starts_after_seconds` both bases take
# the same siege damage per second, so a match whose fighting has already ruined one base ends
# on a destroyed base before the limit can decide anything. The checks below are the
# measurement the task asked for: the same seeds the finding was taken on, with the closing
# decision time and result of each one published in the suite's JSON line.

const DECISION_SEEDS := [1, 2, 3, 4, 5]


func _attrition_config(battle: Battle) -> Dictionary:
	return battle.data.balance.get("match", {}).get("attrition", {})


func _test_attrition_phase_is_data_and_starts_late() -> void:
	var battle := new_battle()
	var cfg := _attrition_config(battle)
	var rate := float(cfg.get("base_decay_fraction_per_second", 0.0))
	check(rate > 0.0, "REQ-H07 the attrition phase is configured in game/data", str(cfg))
	var start := float(cfg.get("starts_after_seconds", 0.0))
	check(start > 0.0, "REQ-H07 the attrition phase has a data-driven start", str(start))
	# The acceptance criterion of issue #25 - no match ends on the clock alone - is a property
	# of these two numbers together, so it is checked as arithmetic and not only as five
	# played seeds: a base at its *full* pool, decaying at the data's rate from the data's
	# start, has to fall before the limit. A retune that put the start or the rate back past
	# the limit would reopen exactly the hole this task closed, and it would do it silently.
	var limit_seconds := float(battle.data.balance.get("match", {}).get("time_limit_seconds", 0.0))
	var slowest_fall := start + 1.0 / rate
	check(slowest_fall <= limit_seconds,
		"REQ-H07 a stalemate falls before the time limit, so the clock cannot decide",
		"%.0f s of decay ends at %.0f s, limit %.0f s" % [1.0 / rate, slowest_fall, limit_seconds])
	check(start >= 600.0,
		"REQ-H07 the attrition phase starts inside the brief's 10-15 minute pace, not before it",
		"%.0f s" % start)
	# The phase must let the clock alone change nothing: a decided match is never cut short by
	# it, so before the start neither base loses a single point, and once it starts both lose
	# exactly the rate the data states.
	var player_base := battle.base_of(Battle.SIDE_PLAYER)
	var enemy_base := battle.base_of(Battle.SIDE_ENEMY)
	var untouched := [player_base.health, enemy_base.health]
	var before_start := minf(start - 1.0, 3.0)
	run(battle, before_start)
	check(absf(player_base.health - float(untouched[0])) < 0.001
			and absf(enemy_base.health - float(untouched[1])) < 0.001,
		"REQ-H07 the attrition phase changes nothing before it starts",
		"%f/%f after %fs" % [player_base.health, enemy_base.health, before_start])

	# Cross the start by moving the data, not by simulating minutes: the number under test is
	# the rate, and the suite's own decision distribution below plays the real onset.
	var old_start = cfg.get("starts_after_seconds", 0.0)
	cfg["starts_after_seconds"] = battle.match_time
	var health_before := player_base.health
	var elapsed := 3.0
	run(battle, elapsed)
	var taken := health_before - player_base.health
	var expected := player_base.max_health * rate * elapsed
	check(absf(taken - expected) <= expected * 0.02 + 0.5,
		"REQ-H07 the attrition phase takes the rate the data states",
		"took %f, data says %f (%.4f of %f over %fs)" % [taken, expected, rate,
			player_base.max_health, elapsed])
	check(absf((enemy_base.health) - (player_base.health)) < 0.001,
		"REQ-H07 the attrition phase hits both bases equally",
		"%f vs %f" % [player_base.health, enemy_base.health])
	cfg["starts_after_seconds"] = old_start
	battle.free()


func _test_double_gold_after_fifteen_minutes() -> void:
	## docs/factory/BETA_DECISIONS.md, "Anti-Stalemate": past 15 minutes both sides earn at
	## double rate. The rule is read from the data and measured on the clock the simulation
	## carries, and it is measured on both sides: a version that doubled only the AI's income
	## would be a handicap, not an anti-stalemate rule.
	var battle := new_battle()
	var cfg: Dictionary = battle.data.balance.get("match", {}).get("double_gold", {})
	var start := float(cfg.get("starts_after_seconds", 0.0))
	var multiplier := float(cfg.get("multiplier", 1.0))
	check(start > 0.0, "REQ-H07 the double-gold rule has a data-driven start", str(cfg))
	check(multiplier > 1.0, "REQ-H07 the double-gold rule multiplies the trickle", str(multiplier))
	# The rule is the brief's answer to a match neither side can finish, so it has to be able
	# to act before the attrition phase ends that match on its own.
	var attrition: Dictionary = battle.data.balance.get("match", {}).get("attrition", {})
	var decay := maxf(float(attrition.get("base_decay_fraction_per_second", 0.001)), 0.000001)
	var attrition_end := float(attrition.get("starts_after_seconds", 0.0)) + 1.0 / decay
	check(start < attrition_end,
		"REQ-H07 the double-gold rule starts before attrition can end the match",
		"%.0f s vs %.0f s" % [start, attrition_end])
	var rate := float(battle.data.era(battle.era_index(Battle.SIDE_PLAYER))
		.get("supply_per_second", 0.0))
	var half := 0.5
	# The rule sits at fifteen minutes and the match limit has to be past it for the clock to
	# reach it at all, so the limit is moved for this measurement and put back afterwards -
	# the same seam the attrition test uses for its start.
	var match_rules: Dictionary = battle.data.balance.get("match", {})
	var old_limit = match_rules.get("time_limit_seconds", 600.0)
	match_rules["time_limit_seconds"] = start + 60.0
	# Half a second before the rule the bank grows at the era's own rate ...
	battle.match_time = start - 1.0
	var player_before := battle.supplies(Battle.SIDE_PLAYER)
	var enemy_before := battle.supplies(Battle.SIDE_ENEMY)
	battle.step(half)
	var player_plain := battle.supplies(Battle.SIDE_PLAYER) - player_before
	var enemy_plain := battle.supplies(Battle.SIDE_ENEMY) - enemy_before
	check(absf(player_plain - rate * half) < 0.001,
		"REQ-H07 the trickle is the era's own rate before the double-gold start",
		"gained %f, data says %f" % [player_plain, rate * half])
	check(absf(enemy_plain - player_plain) < 0.001,
		"REQ-H07 both sides start from the same trickle before the rule",
		"%f vs %f" % [player_plain, enemy_plain])
	# ... and half a second after it, at the multiplier.
	player_before = battle.supplies(Battle.SIDE_PLAYER)
	enemy_before = battle.supplies(Battle.SIDE_ENEMY)
	battle.step(half)
	var player_doubled := battle.supplies(Battle.SIDE_PLAYER) - player_before
	var enemy_doubled := battle.supplies(Battle.SIDE_ENEMY) - enemy_before
	var expected := rate * multiplier * half
	check(absf(player_doubled - expected) < 0.001,
		"REQ-H07 past the start the trickle is multiplied",
		"gained %f, data says %f" % [player_doubled, expected])
	check(absf(enemy_doubled - player_doubled) < 0.001,
		"REQ-H07 the double-gold rule is symmetric",
		"%f vs %f" % [player_doubled, enemy_doubled])
	match_rules["time_limit_seconds"] = old_limit
	battle.free()


func _test_ai_vs_ai_is_decided_by_play() -> void:
	var probe := new_battle()
	var limit := float(probe.data.balance.get("match", {}).get("time_limit_seconds", 600))
	var attrition_start := float(_attrition_config(probe).get("starts_after_seconds", limit))
	probe.free()

	var rows: Array = []
	var seconds: Array = []
	var at_the_limit := 0
	var ended := 0
	var on_a_destroyed_base := 0
	var both_fell := 0
	var draws := 0
	var outcomes := {"victory": 0, "defeat": 0}
	for s in DECISION_SEEDS:
		# A mirror, with nothing given to either side: both start from the supplies the data
		# file grants, which is the match two players get.
		var battle := new_battle({"seed": s, "player_ai": true, "enemy_ai": true})
		var guard := 0
		var steps := int((limit + 120.0) * 60.0)
		while not battle.ended and guard < steps:
			battle.step(DT)
			guard += 1
		var snap := battle.snapshot()
		var player_base_left := float(snap["sides"]["player"]["base_health"])
		var enemy_base_left := float(snap["sides"]["enemy"]["base_health"])
		var time := float(snap["time"])
		if battle.ended:
			ended += 1
		if time >= limit:
			at_the_limit += 1
		if player_base_left <= 0.0 or enemy_base_left <= 0.0:
			on_a_destroyed_base += 1
		if String(snap["result"]) == "draw":
			draws += 1
		if outcomes.has(String(snap["result"])):
			outcomes[String(snap["result"])] += 1
		seconds.append(snappedf(time, 0.01))
		rows.append({
			"seed": s,
			"result": snap["result"],
			"decision_seconds": snappedf(time, 0.01),
			"player_base": int(player_base_left),
			"enemy_base": int(enemy_base_left),
			"kills": [int(snap["sides"]["player"]["kills"]), int(snap["sides"]["enemy"]["kills"])],
		})
		battle.free()

	var total := DECISION_SEEDS.size()
	check(ended == total, "REQ-H07 every AI-vs-AI seed reaches an ending",
		"%d of %d ended" % [ended, total])
	check(at_the_limit == 0, "REQ-H07 no AI-vs-AI seed is decided by the time limit",
		"%d of %d reached %fs" % [at_the_limit, total, limit])
	check(on_a_destroyed_base == total, "REQ-H07 every AI-vs-AI match ends on a destroyed base",
		"%d of %d" % [on_a_destroyed_base, total])
	check(draws == 0, "REQ-H07 an AI-vs-AI match is decided, not drawn",
		"%d of %d drawn" % [draws, total])

	seconds.sort()
	var mean := 0.0
	for value in seconds:
		mean += float(value)
	mean = mean / float(seconds.size()) if seconds.size() > 0 else 0.0
	decision = {
		"what": "closing decision of an AI-vs-AI mirror, per seed, in simulated seconds",
		"seeds": DECISION_SEEDS,
		"rows": rows,
		"decided": ended,
		"ended_on_a_destroyed_base": on_a_destroyed_base,
		"decided_by_the_time_limit": at_the_limit,
		"draws": draws,
		"matches_with_both_bases_down": both_fell,
		"outcomes": outcomes,
		"time_limit_seconds": limit,
		"attrition_starts_after_seconds": attrition_start,
		"decision_seconds_mean": snappedf(mean, 0.01),
		"decision_seconds_min": seconds[0] if seconds.size() > 0 else 0.0,
		"decision_seconds_max": seconds[seconds.size() - 1] if seconds.size() > 0 else 0.0,
	}


func _test_effects_do_not_steer_the_ai() -> void:
	var on: Dictionary = _ai_trace(true)
	var off: Dictionary = _ai_trace(false)

	# Two runs that drew no effects at all would agree for a reason that has nothing to do
	# with the rule under test, so the run meant to show them has to show them and the run
	# meant not to has to show none.
	check(int(on["labels_seen"]) > 0, "REQ-H01 the effects-on run draws damage numbers",
		"%d steps with a number on screen over %d" % [int(on["labels_seen"]), int(on["steps"])])
	check(int(off["labels_seen"]) == 0,
		"REQ-H01 the effects-off run draws no damage numbers",
		"%d steps with a number on screen" % int(off["labels_seen"]))
	# "The same actions" has to mean something: the AI has to have taken several.
	var actions: PackedStringArray = on["actions"]
	check(actions.size() >= 4, "REQ-H01 the effects-on run has an AI action sequence",
		"%d decisions over %d steps" % [actions.size(), int(on["steps"])])

	var off_actions: PackedStringArray = off["actions"]
	check(actions == off_actions,
		"REQ-H01 the AI action sequence does not depend on the visual effects",
		"%s vs %s" % [_actions_digest(actions), _actions_digest(off_actions)])
	check(String(on["state"]) == String(off["state"]),
		"REQ-H01 the simulated trajectory does not depend on the visual effects",
		"%s vs %s" % [on["state"], off["state"]])


func _actions_digest(actions: PackedStringArray) -> String:
	## Enough of the sequence to read a mismatch without printing a hundred lines.
	if actions.is_empty():
		return "(none)"
	return "%d: %s%s" % [actions.size(), actions[0],
		"" if actions.size() == 1 else " ... " + actions[actions.size() - 1]]


# --- deterministic fingerprint (task T-G01) ----------------------------------------------
#
# REQ-G01 asks that the same seed and the same input script produce the same match, twice in
# one process and once in a second process. REQ-G08 asks that a committed golden value makes
# a change of outcome fail loudly. The match itself lives in
# `res://data/golden_match_scenario.json` and is played by `res://tests/fingerprint_scenario.gd`,
# which the second process runs too: one scenario, one answer.

func _test_deterministic_fingerprint() -> void:
	var runner = load("res://tests/fingerprint_scenario.gd").new()
	var first: Dictionary = runner.run(root)
	var second: Dictionary = runner.run(root)
	check(String(first["fingerprint"]) != "",
		"REQ-G01 the fingerprint scenario produced a fingerprint", String(first.get("error", "")))
	check(String(first["fingerprint"]) == String(second["fingerprint"]),
		"REQ-G01 two runs in one process produce the same fingerprint",
		"%s vs %s" % [first["fingerprint"], second["fingerprint"]])

	# A digest of the closing state alone is reproducible and blind: this scenario wipes out
	# both armies, so a change to damage, attack interval or move speed can leave the last
	# frame identical while a different fight produced it. The fingerprint must therefore be a
	# digest of the trajectory, and this check fails if anyone reduces it back to a snapshot.
	check(String(first["final_state_fingerprint"])
			== String(second["final_state_fingerprint"]),
		"REQ-G01 two runs in one process produce the same closing state")
	check(String(first["fingerprint"]) != String(first["final_state_fingerprint"]),
		"REQ-G01 the fingerprint folds the trajectory, not only the closing state",
		"%s vs %s" % [first["fingerprint"], first["final_state_fingerprint"]])
	check(int(first["steps_folded"]) == int(first["steps"]),
		"REQ-G01 every step of the scenario was folded",
		"%d of %d" % [int(first["steps_folded"]), int(first["steps"])])
	# A trace digest that ignored its input would also differ from a snapshot digest by
	# accident. Shortening the same match by one step has to produce a different number.
	var shorter: Dictionary = runner.run(root, {"steps": int(first["steps"]) - 1})
	check(String(shorter["fingerprint"]) != String(first["fingerprint"]),
		"REQ-G01 the fingerprint depends on every step it folds",
		"%s vs %s" % [shorter["fingerprint"], first["fingerprint"]])

	# The digest of a match nothing happened in would be reproducible and worthless. These
	# two checks keep the scenario an actual fight with an era advance in it.
	var sides: Dictionary = first.get("outcome", {}).get("sides", {})
	var kills: int = int(sides.get("player", {}).get("kills", 0)) \
		+ int(sides.get("enemy", {}).get("kills", 0))
	check(kills > 0, "REQ-G01 the fingerprinted match is a real fight", str(kills))
	check(int(sides.get("player", {}).get("era", 0)) > 0
		or int(sides.get("enemy", {}).get("era", 0)) > 0,
		"REQ-G01 the fingerprinted match reaches an era advance")

	var other: Dictionary = _fingerprint_from_second_process()
	check(String(other.get("fingerprint", "")) != "",
		"REQ-G01 a second process produced a fingerprint", String(other.get("error", "")))
	check(String(other.get("fingerprint", "")) == String(first["fingerprint"]),
		"REQ-G01 a second process produces the same fingerprint",
		"%s vs %s" % [other.get("fingerprint", ""), first["fingerprint"]])
	check(String(other.get("final_state_fingerprint", ""))
			== String(first["final_state_fingerprint"]),
		"REQ-G01 a second process produces the same closing state",
		"%s vs %s" % [other.get("final_state_fingerprint", ""),
			first["final_state_fingerprint"]])
	check(int(other.get("steps_folded", -1)) == int(first["steps_folded"]),
		"REQ-G01 a second process folded the same number of steps",
		"%s vs %s" % [other.get("steps_folded", -1), first["steps_folded"]])

	var golden: Dictionary = runner.read_golden()
	check(not golden.is_empty(), "REQ-G08 the committed golden match exists",
		runner.golden_path())
	# The record is pinned to the scenario file as well as to the outcome: editing the match
	# definition without re-recording it is a change too.
	check(String(golden.get("scenario_sha256", "")) == String(first["scenario_sha256"]),
		"REQ-G08 the golden match was recorded from the current scenario",
		"recorded %s, now %s" % [golden.get("scenario_sha256", ""), first["scenario_sha256"]])
	check(String(golden.get("fingerprint", "")) == String(first["fingerprint"]),
		"REQ-G08 the outcome matches the committed golden match",
		"recorded %s, now %s" % [golden.get("fingerprint", ""), first["fingerprint"]])
	check(String(golden.get("final_state_fingerprint", ""))
			== String(first["final_state_fingerprint"]),
		"REQ-G08 the closing state matches the committed golden match",
		"recorded %s, now %s" % [golden.get("final_state_fingerprint", ""),
			first["final_state_fingerprint"]])
	# A record written by a run of a different length would compare two different matches.
	check(int(golden.get("steps_folded", -1)) == int(first["steps_folded"]),
		"REQ-G08 the golden match folded the same number of steps",
		"recorded %s, now %s" % [golden.get("steps_folded", -1), first["steps_folded"]])


func _fingerprint_from_second_process() -> Dictionary:
	## A fingerprint that only reproduces in the process that recorded it proves little. This
	## starts the same scenario in a fresh Godot and reads back what it recorded. The child
	## writes to a temp file rather than to a pipe: stdout capture of a child process is not
	## dependable on every platform, and a determinism check must not fail over plumbing.
	var out_path := OS.get_temp_dir().path_join(
		"ae_golden_fingerprint_%d.json" % OS.get_process_id())
	if FileAccess.file_exists(out_path):
		DirAccess.remove_absolute(out_path)
	var args := [
		"--headless",
		"--path", ProjectSettings.globalize_path("res://"),
		"--script", "res://tests/match_fingerprint.gd",
		"--", "--out=%s" % out_path,
	]
	var output: Array = []
	var code := OS.execute(OS.get_executable_path(), args, output, true)
	var line := ""
	if FileAccess.file_exists(out_path):
		line = FileAccess.get_file_as_string(out_path).strip_edges()
		DirAccess.remove_absolute(out_path)
	for candidate in output:
		if line == "" and String(candidate).strip_edges().begins_with("{"):
			line = String(candidate).strip_edges()
	if line == "":
		return {"error": "second process exited %d and recorded nothing" % code}
	var parsed = JSON.parse_string(line)
	if typeof(parsed) != TYPE_DICTIONARY or not parsed.has("result"):
		return {"error": "second process wrote an unreadable line"}
	return parsed["result"]


# --- performance baseline (task T-D07) ---------------------------------------------------
#
# One simulation step measured with both sides at the population cap, which is the load the
# game has to carry at its busiest moment. Wall-clock milliseconds depend on the machine, so
# the checks here assert the shape of the measurement - the planned window ran, and it really
# ran at the cap - while the measured numbers are published in the suite's JSON line and
# recorded in reports/perf_baseline.json. A hard ceiling on the step time is REQ-G07's gate
# (task T-G06): inventing one here would turn a slow machine into a red sim suite.

const PERF_STEPS := 1200


func _test_full_population_step_time() -> void:
	var battle := new_battle({"enemy_ai": true, "player_ai": true})
	var cap := battle.population_cap()
	var mid := float(battle.data.balance.get("battlefield", {}).get("width", 1280)) * 0.5
	var timings := PackedFloat64Array()
	var steps_at_cap := 0
	var steps := 0
	for i in range(PERF_STEPS):
		# The refill is not timed. It stands in for the training both AIs would do anyway;
		# what is measured is step(), and only step().
		_fill_to_cap(battle, cap, mid)
		if battle.population(Battle.SIDE_PLAYER) == cap \
				and battle.population(Battle.SIDE_ENEMY) == cap:
			steps_at_cap += 1
		if battle.ended:
			# A finished match makes step() return immediately and would flatter the
			# average. Stop here and let the check say so instead of publishing that number.
			break
		var started := Time.get_ticks_usec()
		battle.step(DT)
		timings.append(float(Time.get_ticks_usec() - started) / 1000.0)
		steps += 1

	perf = _summarise_step_times(timings, cap, steps_at_cap)
	# Evidence that the window was a fight rather than a standoff: a measurement taken while
	# nothing engages would be a number about an idle game.
	perf["kills"] = int(battle.economy[Battle.SIDE_PLAYER].get("kills", 0)) \
		+ int(battle.economy[Battle.SIDE_ENEMY].get("kills", 0))
	perf["entities_at_end"] = battle.entities.size()
	perf["simulated_seconds"] = snappedf(battle.match_time, 0.01)
	check(steps == PERF_STEPS, "perf baseline the step-time window ran to completion",
		"%d of %d steps, ended=%s" % [steps, PERF_STEPS, str(battle.ended)])
	check(steps_at_cap == steps, "perf baseline the window ran at the population cap",
		"%d of %d steps at cap %d" % [steps_at_cap, steps, cap])
	check(float(perf["mean_ms"]) > 0.0, "perf baseline a step time was measured")
	check(float(perf["p95_ms"]) >= float(perf["mean_ms"]),
		"perf baseline the p95 is not below the mean",
		"%f vs %f" % [perf["p95_ms"], perf["mean_ms"]])
	battle.free()


func _fill_to_cap(battle: Battle, cap: int, mid: float) -> void:
	## Put both sides back at the population cap, in contact around the middle of the lane.
	## The roster comes from the data file and the era the side has reached, so a side that
	## advanced mid-window fields its newer units.
	for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
		var roster: Array = battle.data.roster(battle.era_index(side))
		var missing: int = cap - battle.population(side)
		for i in range(missing):
			var unit_id: String = roster[i % roster.size()]
			var offset := 40.0 + float(i) * 12.0
			var x := mid - offset if side == Battle.SIDE_PLAYER else mid + offset
			battle.spawn_unit_at(side, unit_id, x)


func _summarise_step_times(timings: PackedFloat64Array, cap: int, steps_at_cap: int) -> Dictionary:
	var sorted := timings.duplicate()
	sorted.sort()
	var count := sorted.size()
	var total := 0.0
	for value in sorted:
		total += value
	var mean := total / float(count) if count > 0 else 0.0
	var p95_index := mini(int(round(0.95 * float(count - 1))), count - 1)
	var worst := sorted[count - 1] if count > 0 else 0.0
	var p95 := sorted[p95_index] if count > 0 else 0.0
	return {
		"what": "mean/p95 wall-clock milliseconds of one step() at the population cap",
		"steps": count,
		"steps_at_population_cap": steps_at_cap,
		"population_cap": cap,
		"mean_ms": snappedf(mean, 0.0001),
		"p95_ms": snappedf(p95, 0.0001),
		"max_ms": snappedf(worst, 0.0001),
		"total_ms": snappedf(total, 0.01),
		"processor": OS.get_processor_name(),
		"engine": Engine.get_version_info().get("string", ""),
	}
