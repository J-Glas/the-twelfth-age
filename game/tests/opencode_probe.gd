## COPIED DELIVERABLE - do not edit in place.
##
## Source: age-evolution-opencode, commit 7544bea (branch as delivered),
## path research/opencode/acceptance/opencode_probe.gd
## It is the defect probe of the independent OpenCode research track, reproduced here
## byte-for-byte apart from this header so this repository can run it as its own gate
## (task T-H01, REQ-H02). It is not reimplemented; a behavioural change here would break
## the independence of the verification, so repairs belong in the game, never in this file.
## Runner: tests/run_suites.ps1 -Suite probe

extends SceneTree

## Independent runtime probe for the baseline. It asserts the *correct* behaviour, so a
## failing line is a reproduced defect, not a probe error.
##
## Run from the clone root:
##   ..\age-evolution\tools\godot\Godot_v4.7.2-stable_win64_console.exe --headless ^
##       --path game --script res://tests/opencode_probe.gd
##
## This file is a deliverable under research/opencode/acceptance/. The runner copies it
## into game/tests/ for the duration of the run and removes it afterwards; the game tree
## is not modified permanently.

var failures: Array = []
var checks: int = 0
var started := false


func _process(_delta: float) -> bool:
	if not started:
		started = true
		_run()
	return false


func check(condition: bool, label: String, detail: String = "") -> void:
	checks += 1
	if condition:
		print("ok    ", label)
	else:
		failures.append(label if detail == "" else "%s (%s)" % [label, detail])
		print("DEFECT ", label, "  ", detail)


func new_battle(options: Dictionary = {}):
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var node := scene.instantiate()
	var battle = node
	var opts := {"seed": 4242, "no_hud": true, "player_ai": false, "enemy_ai": false}
	opts.merge(options, true)
	battle.setup(opts)
	root.add_child(battle)
	return battle


func _run() -> void:
	print("opencode_probe: start")
	_test_pause_blocks_purchases()
	_test_turret_slot_reuse()
	_test_dead_turret_is_removed()
	_test_splash_xp_counts_actual_damage()
	_test_time_limit_can_draw()
	if checks < 8:
		failures.append("only %d checks ran; the probe did not reach its assertions" % checks)
	var summary := {
		"suite": "opencode_probe",
		"checks": checks,
		"failures": failures.size(),
		"failed": failures,
		"status": "PASS" if failures.is_empty() else "DEFECTS_REPRODUCED",
	}
	print(JSON.stringify(summary))
	quit(0 if failures.is_empty() else 1)


func _test_pause_blocks_purchases() -> void:
	var battle = new_battle()
	battle.economy[0]["supplies"] = 100000.0
	battle.economy[0]["experience"] = 100000.0
	battle.toggle_pause()
	# A pause that stops the simulation must also stop the decisions that spend into it.
	var trained = battle.train_unit(0, "prehistoric_melee")
	check(not trained, "PAUSE-01 pause blocks training",
		"train_unit succeeded while paused")
	var advanced = battle.advance_era(0)
	check(not advanced, "PAUSE-02 pause blocks era advance",
		"advance_era succeeded while paused")
	var turret = battle.buy_turret(0)
	check(not turret, "PAUSE-03 pause blocks turret purchase",
		"buy_turret succeeded while paused")
	var upgraded = battle.upgrade_base(0)
	check(not upgraded, "PAUSE-04 pause blocks base upgrade",
		"upgrade_base succeeded while paused")
	battle.free()


func _test_turret_slot_reuse() -> void:
	var battle = new_battle()
	battle.economy[0]["supplies"] = 1000000.0
	for i in range(3):
		battle.buy_turret(0)
	var turrets = battle.turrets_of(0)
	check(turrets.size() == 3, "TURRET-01 three turrets exist", str(turrets.size()))
	var middle = turrets[1]
	battle._kill(middle, 1)
	var bought = battle.buy_turret(0)
	check(bought, "TURRET-02 a replacement turret can be bought")
	var living = battle.turrets_of(0)
	var xs: Array = []
	for t in living:
		xs.append(int(round(t.x)))
	check(xs.size() == 3, "TURRET-03 three turrets are alive", str(xs))
	var unique := {}
	for x in xs:
		unique[x] = true
	check(unique.size() == xs.size(), "TURRET-04 no two turrets share a position", str(xs))
	battle.free()


func _test_dead_turret_is_removed() -> void:
	var battle = new_battle()
	battle.economy[0]["supplies"] = 1000000.0
	battle.buy_turret(0)
	var turret = battle.turrets_of(0)[0]
	battle._kill(turret, 1)
	check(not battle.entities.has(turret), "TURRET-05 a dead turret leaves the entity list",
		"entities still contains the dead turret")
	battle.free()


func _test_splash_xp_counts_actual_damage() -> void:
	var battle = new_battle()
	var attacker = battle.spawn_unit_at(0, "industrial_grenadier", 400.0)
	var primary = battle.spawn_unit_at(1, "prehistoric_melee", 480.0)
	var secondary = battle.spawn_unit_at(1, "prehistoric_melee", 500.0)
	secondary.health = 10.0
	var before = battle.experience(0)
	# 100 direct damage kills the primary; 60 splash damage kills a 10 HP secondary. The
	# XP must count 10 damage, not 60. The kill bounty is added separately.
	battle._apply_damage(0, primary, 100.0, true, 55.0)
	var gained = battle.experience(0) - before
	# Correct upper bound: 95 direct damage x0.5 + 10 actual splash damage x0.5 + two
	# kill bounties (9 x0.6 each). A correct implementation cannot exceed 63.3.
	var upper = 63.4
	check(gained <= upper,
		"XP-01 splash XP counts actual damage",
		"gained %.1f, correct upper bound %.1f (secondary health was 10)" % [gained, upper])
	battle.free()


func _test_time_limit_can_draw() -> void:
	var battle = new_battle()
	var old_limit: float = float(battle.data.balance["match"]["time_limit_seconds"])
	battle.data.balance["match"]["time_limit_seconds"] = 1.0
	for i in range(20):
		battle.step(0.1)
	check(battle.ended, "TIME-01 the time limit ends the match")
	check(battle.result == "draw", "TIME-02 equal bases at the limit are a draw",
		"result was %s" % battle.result)
	battle.data.balance["match"]["time_limit_seconds"] = old_limit
	battle.free()
