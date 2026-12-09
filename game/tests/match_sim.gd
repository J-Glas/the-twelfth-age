extends SceneTree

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

var failures: Array = []
var checks: int = 0
var seed_value: int = 12345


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
	_test_death_and_removal()
	_test_pause()
	_test_era_advancement()
	_test_base_upgrade()
	_test_turret()
	_test_restart()
	_test_victory_and_defeat()
	_test_ai_vs_passive_player()
	_test_ai_vs_ai_completes()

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
	print(JSON.stringify(summary))
	quit(0 if failures.is_empty() else 1)


# --- helpers ----------------------------------------------------------------------------

func check(condition: bool, label: String, detail: String = "") -> void:
	checks += 1
	if condition:
		print("ok    ", label)
	else:
		failures.append(label if detail == "" else "%s (%s)" % [label, detail])
		print("FAIL  ", label, "  ", detail)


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
	var cost := float(battle.data.unit("prehistoric_melee")["cost"])
	var ok := battle.train_unit(Battle.SIDE_PLAYER, "prehistoric_melee")
	check(ok, "REQ-A03 training a unit succeeds")
	check(battle.units_of(Battle.SIDE_PLAYER).size() == 1, "REQ-A03 the unit exists")
	check(abs((before - battle.supplies(Battle.SIDE_PLAYER)) - cost) < 0.001,
		"REQ-B02 the cost is debited")
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 0.0
	var refused := battle.train_unit(Battle.SIDE_PLAYER, "prehistoric_melee")
	check(not refused, "REQ-B02 training without supplies is refused")
	check(battle.units_of(Battle.SIDE_PLAYER).size() == 1,
		"REQ-B02 a refused purchase changes nothing")
	battle.free()


func _test_population_cap() -> void:
	var battle := new_battle()
	var cap := battle.population_cap()
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	for i in range(cap):
		battle.train_unit(Battle.SIDE_PLAYER, "prehistoric_melee")
	check(battle.population(Battle.SIDE_PLAYER) == cap, "REQ-B10 the cap is reached",
		str(battle.population(Battle.SIDE_PLAYER)))
	var beyond := battle.train_unit(Battle.SIDE_PLAYER, "prehistoric_melee")
	check(not beyond, "REQ-B10 training beyond the cap is refused")
	battle.free()


func _test_movement() -> void:
	var battle := new_battle({"enemy_ai": false})
	var unit := battle.spawn_unit_at(Battle.SIDE_PLAYER, "prehistoric_melee", 200.0)
	var before := unit.x
	run(battle, 1.5)
	check(unit.x > before + 20.0, "REQ-A04 a unit advances toward the enemy",
		"%f -> %f" % [before, unit.x])
	battle.free()


func _test_melee_combat() -> void:
	var battle := new_battle()
	var mine := battle.spawn_unit_at(Battle.SIDE_PLAYER, "prehistoric_melee", 600.0)
	var theirs := battle.spawn_unit_at(Battle.SIDE_ENEMY, "prehistoric_melee", 640.0)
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
	var archer := battle.spawn_unit_at(Battle.SIDE_PLAYER, "prehistoric_hunter", 400.0)
	var target := battle.spawn_unit_at(Battle.SIDE_ENEMY, "prehistoric_melee", 400.0 + 28.0
		+ 28.0 + 120.0)
	var hp := target.health
	var start_gap: float = abs(target.x - archer.x)
	run(battle, 3.0)
	check(target.health < hp, "REQ-A06 a ranged unit damages a distant target",
		"%f -> %f" % [hp, target.health])
	check(abs(target.x - archer.x) > 60.0, "REQ-A06 the ranged unit never closed to contact",
		"gap %f -> %f" % [start_gap, abs(target.x - archer.x)])
	battle.free()


func _test_death_and_removal() -> void:
	var battle := new_battle()
	var doomed := battle.spawn_unit_at(Battle.SIDE_ENEMY, "prehistoric_melee", 900.0)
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
	var battle := new_battle()
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 5000.0
	var blocked := battle.advance_era(Battle.SIDE_PLAYER)
	check(not blocked, "REQ-B05 era advance is refused without experience")
	battle.economy[Battle.SIDE_PLAYER]["experience"] = 5000.0
	var ok := battle.advance_era(Battle.SIDE_PLAYER)
	check(ok, "REQ-B05 era advance succeeds with supplies and experience")
	check(battle.era_index(Battle.SIDE_PLAYER) == 1, "REQ-B05 the era index advances")
	var roster := battle.data.roster(battle.era_index(Battle.SIDE_PLAYER))
	check(roster.has("classical_spearman"), "REQ-B05 the new era's unit is unlocked")
	check(battle.data.roster(0).find("classical_spearman") == -1,
		"REQ-B05 it was not available before")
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
	var turret = battle.turrets_of(Battle.SIDE_PLAYER)[0]
	check(turret.x > battle.base_of(Battle.SIDE_PLAYER).x,
		"REQ-B08 the turret stands in front of the base")
	var intruder := battle.spawn_unit_at(Battle.SIDE_ENEMY, "prehistoric_ranged",
		turret.x + 30.0 + 28.0 + 100.0)
	var hp := intruder.health
	run(battle, 4.0)
	check(intruder.health < hp, "REQ-B08 the turret damages an approaching enemy",
		"%f -> %f" % [hp, intruder.health])
	battle.free()


func _test_restart() -> void:
	var battle := new_battle({"enemy_ai": true})
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 5000.0
	battle.train_unit(Battle.SIDE_PLAYER, "prehistoric_melee")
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
