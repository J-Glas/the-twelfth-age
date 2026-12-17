## COPIED DELIVERABLE - do not edit in place.
##
## Source: age-evolution-opencode, commit 7544bea (branch as delivered),
## path research/opencode/acceptance/opencode_acceptance.gd
## It is the acceptance of the independent OpenCode research track, reproduced here
## byte-for-byte apart from this header so this repository can run it as its own gate
## (task T-H01, REQ-H02). It is not reimplemented; a behavioural change here would break
## the independence of the verification, so repairs belong in the game, never in this file.
## Runner: tests/run_suites.ps1 -Suite acceptance

extends SceneTree

## Independent acceptance suite for the playable prototype.
##
## It asserts the behaviour a player must get, not the implementation detail. It is
## deliberately separate from game/tests/match_sim.gd: a green run there and a green run
## here are two independent readings of the same build.
##
## Run from the clone root:
##   ..\age-evolution\tools\godot\Godot_v4.7.2-stable_win64_console.exe --headless ^
##       --path game --script res://tests/opencode_acceptance.gd
##
## Copy it into game/tests/ for the run and remove it afterwards (the runner does that).
## It does not modify the game tree permanently.

var failures: Array = []
var checks: int = 0
var started := false
const DT := 1.0 / 60.0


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
		print("FAIL  ", label, "  ", detail)


func warn(condition: bool, label: String, detail: String = "") -> void:
	if condition:
		print("ok    ", label)
	else:
		print("WARN  ", label, "  ", detail)


func new_battle(options: Dictionary = {}):
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var node = scene.instantiate()
	var opts := {"seed": 20261209, "no_hud": true, "player_ai": false, "enemy_ai": false}
	opts.merge(options, true)
	node.setup(opts)
	root.add_child(node)
	return node


func run_seconds(battle, seconds: float) -> void:
	var elapsed := 0.0
	while elapsed < seconds and not battle.ended:
		battle.step(DT)
		elapsed += DT


func _run() -> void:
	print("opencode_acceptance: start")
	_test_economy()
	_test_recruitment()
	_test_melee()
	_test_ranged()
	_test_death()
	_test_era()
	_test_turret()
	_test_victory_defeat()
	_test_restart()
	_test_ai_vs_passive()
	_test_ai_does_not_cheat()
	_test_determinism()
	_test_invariants()
	_test_performance()
	_test_hud_accessibility()
	if checks < 25:
		failures.append("only %d checks ran; the suite did not reach its assertions" % checks)
	var summary := {
		"suite": "opencode_acceptance",
		"checks": checks,
		"failures": failures.size(),
		"failed": failures,
		"status": "PASS" if failures.is_empty() else "FAIL",
	}
	print(JSON.stringify(summary))
	quit(0 if failures.is_empty() else 1)


func _test_economy() -> void:
	var battle = new_battle()
	var before = battle.supplies(0)
	run_seconds(battle, 4.0)
	var after = battle.supplies(0)
	check(after > before, "ECON-01 supplies trickle", "%.2f -> %.2f" % [before, after])
	var cap = float(battle.data.balance["economy"]["supply_cap"])
	check(after <= cap + 0.001, "ECON-02 supplies respect the cap")
	var cost = float(battle.data.unit("club_bearer")["cost"])
	battle.economy[0]["supplies"] = cost - 0.01
	check(not battle.train_unit(0, "club_bearer"), "ECON-03 an unaffordable unit is refused")
	battle.economy[0]["supplies"] = cost
	check(battle.train_unit(0, "club_bearer"), "ECON-04 an affordable unit is accepted")
	battle.free()


func _test_recruitment() -> void:
	var battle = new_battle()
	battle.economy[0]["supplies"] = 1000000.0
	var cap = battle.population_cap()
	var trained := 0
	while battle.train_unit(0, "club_bearer") and trained < 100:
		trained += 1
		# Each order is built before the next one can be counted against the cap, so the
		# queue is drained rather than assumed to arrive.
		battle.complete_builds(0)
	check(trained == cap, "RECRUIT-01 the population cap is enforced", "%d vs %d" % [trained, cap])
	check(not battle.train_unit(0, "arcane_paladin"),
		"RECRUIT-02 an era-locked unit is refused")
	battle.free()


func _test_melee() -> void:
	var battle = new_battle()
	var mine = battle.spawn_unit_at(0, "mythic_hoplite", 600.0)
	var theirs = battle.spawn_unit_at(1, "mythic_hoplite", 640.0)
	var hp_mine = mine.health
	var hp_theirs = theirs.health
	run_seconds(battle, 3.0)
	check(mine.health < hp_mine, "COMBAT-01 melee takes damage")
	check(theirs.health < hp_theirs, "COMBAT-02 melee deals damage")
	check(abs(mine.x - theirs.x) < 200.0, "COMBAT-03 melee stays engaged")
	battle.free()


func _test_ranged() -> void:
	var battle = new_battle()
	var archer = battle.spawn_unit_at(0, "mythic_sun_archer", 400.0)
	var target = battle.spawn_unit_at(1, "mythic_hoplite", 548.0)
	var hp = target.health
	var start_gap = abs(target.x - archer.x)
	run_seconds(battle, 3.0)
	check(target.health < hp, "COMBAT-04 a ranged unit damages a distant target")
	check(abs(target.x - archer.x) > 60.0,
		"COMBAT-05 the ranged unit does not close to contact",
		"gap %.0f -> %.0f" % [start_gap, abs(target.x - archer.x)])
	battle.free()


func _test_death() -> void:
	var battle = new_battle()
	var doomed = battle.spawn_unit_at(1, "mythic_hoplite", 900.0)
	battle.force_damage(doomed, 100000.0)
	check(not doomed.alive, "COMBAT-06 a unit dies at zero health")
	check(battle.entities.has(doomed), "COMBAT-07 a dead unit is kept for its death animation")
	run_seconds(battle, 2.0)
	check(not battle.entities.has(doomed), "COMBAT-08 a dead unit is removed afterwards")
	battle.free()


func _test_era() -> void:
	var battle = new_battle()
	battle.economy[0]["supplies"] = 100000.0
	check(not battle.advance_era(0), "ERA-01 era advance is refused without experience")
	battle.economy[0]["experience"] = 100000.0
	check(battle.advance_era(0), "ERA-02 era advance succeeds on experience alone")
	check(battle.era_index(0) == 1, "ERA-03 the era index advances")
	# Issue #170: an advance replaces the roster, so the new era's unit is unlocked and
	# the previous era's unit is retired in the same step.
	check(battle.data.roster(battle.era_index(0)).has("mythic_hoplite"),
		"ERA-04 the new era's unit is unlocked")
	check(not battle.data.roster(battle.era_index(0)).has("club_bearer"),
		"ERA-04b the previous era's unit is retired")
	var base = battle.base_of(0)
	check(base.max_health > 1500.0, "ERA-05 the base health pool rises")
	battle.free()


func _test_turret() -> void:
	var battle = new_battle()
	battle.economy[0]["supplies"] = 100000.0
	check(battle.buy_turret(0), "DEF-01 a turret can be bought")
	var turret = battle.turrets_of(0)[0]
	check(turret.x > battle.base_of(0).x, "DEF-02 the turret stands in front of the base")
	var intruder = battle.spawn_unit_at(1, "mythic_sun_archer", turret.x + 30.0 + 28.0 + 100.0)
	var hp = intruder.health
	run_seconds(battle, 4.0)
	check(intruder.health < hp, "DEF-03 the turret damages an approaching enemy")
	battle.free()


func _test_victory_defeat() -> void:
	var battle = new_battle()
	battle.force_damage(battle.base_of(1), 100000.0, 0)
	check(battle.ended, "END-01 destroying the enemy base ends the match")
	check(battle.result == "victory", "END-02 that result is a victory", battle.result)
	var second = new_battle()
	second.force_damage(second.base_of(0), 100000.0, 1)
	check(second.result == "defeat", "END-03 losing your base is a defeat", second.result)
	battle.free()
	second.free()


func _test_restart() -> void:
	var battle = new_battle({"enemy_ai": true})
	battle.economy[0]["supplies"] = 100000.0
	battle.train_unit(0, "club_bearer")
	run_seconds(battle, 3.0)
	battle.restart()
	check(battle.match_time < 0.001, "RESTART-01 the clock resets")
	check(battle.units_of(0).is_empty(), "RESTART-02 the units are cleared")
	var base = battle.base_of(0)
	check(abs(base.health - base.max_health) < 0.001, "RESTART-03 the base is restored")
	check(not battle.ended, "RESTART-04 the result is cleared")
	battle.free()


func _test_ai_vs_passive() -> void:
	var battle = new_battle({"enemy_ai": true, "player_ai": false})
	var limit := float(battle.data.balance["match"]["time_limit_seconds"])
	var guard := 0
	while not battle.ended and guard < (limit + 30.0) * 60.0:
		battle.step(DT)
		guard += 1
	check(battle.ended, "AI-01 the AI finishes a match against a passive player")
	check(battle.result == "defeat", "AI-02 the AI defeats a passive player", battle.result)
	battle.free()


func _test_ai_does_not_cheat() -> void:
	var battle = new_battle({"enemy_ai": true})
	var cost = float(battle.data.unit("club_bearer")["cost"])
	battle.economy[0]["supplies"] = cost - 0.01
	check(not battle.train_unit(0, "club_bearer"),
		"AI-03 the same cost rule applies to both sides")
	battle.economy[0]["supplies"] = cost
	check(battle.train_unit(0, "club_bearer"),
		"AI-04 the same affordability rule accepts at cost")
	battle.free()


func _test_determinism() -> void:
	var a = new_battle({"enemy_ai": true, "player_ai": true, "seed": 777})
	var b = new_battle({"enemy_ai": true, "player_ai": true, "seed": 777})
	for i in range(600):
		a.step(DT)
		b.step(DT)
	check(JSON.stringify(a.snapshot()) == JSON.stringify(b.snapshot()),
		"DET-01 the same seed produces the same snapshot")
	a.free()
	b.free()


func _test_invariants() -> void:
	var battle = new_battle({"enemy_ai": true, "player_ai": true, "seed": 991})
	var bad_supplies := false
	var bad_population := false
	var max_entities := 0
	for i in range(120 * 60):
		battle.step(DT)
		if battle.ended:
			break
		if battle.supplies(0) < -0.001 or battle.supplies(1) < -0.001:
			bad_supplies = true
			break
		if battle.population(0) > battle.population_cap() \
				or battle.population(1) > battle.population_cap():
			bad_population = true
			break
		max_entities = max(max_entities, battle.entities.size())
	check(not bad_supplies, "INV-01 supplies never go negative")
	check(not bad_population, "INV-02 the population cap holds for both sides")
	check(max_entities < 200, "INV-03 the entity list stays bounded", str(max_entities))
	check(battle.match_time > 0.0, "INV-04 the match advanced")
	battle.free()


func _test_performance() -> void:
	var battle = new_battle()
	battle.economy[0]["supplies"] = 1000000.0
	battle.economy[1]["supplies"] = 1000000.0
	for i in range(12):
		battle.train_unit(0, "mythic_hoplite")
		battle.train_unit(1, "mythic_hoplite")
	var started_at := Time.get_ticks_msec()
	for i in range(60 * 60):
		battle.step(DT)
	var elapsed := (Time.get_ticks_msec() - started_at) / 1000.0
	check(elapsed < 5.0, "PERF-01 60 simulated seconds with 24 units run in under 5 s",
		"%.2f s" % elapsed)
	check(battle.entities.size() < 200, "PERF-02 the entity list stays bounded",
		str(battle.entities.size()))
	battle.free()


func _test_hud_accessibility() -> void:
	var battle = new_battle({"no_hud": false})
	battle.economy[0]["supplies"] = 100000.0
	battle.economy[0]["experience"] = 100000.0
	battle.advance_era(0)
	battle.advance_era(0)
	# Read the HUD as the player sees it after a tick. Without the refresh the status rows are
	# still empty and a check could pass on some other label that happens to spell the words -
	# which is exactly what happened: both assertions were being satisfied by the team legend.
	battle.hud._refresh()
	var labels := _find_all_text(battle.hud)
	var joined := "\n".join(labels)
	check(joined.contains("YOU"), "A11Y-01 the HUD names the player in words")
	check(joined.contains("ENEMY"), "A11Y-02 the HUD names the enemy in words")
	# A11Y-03: the team cue is carried where it is read - the words on the status rows and
	# the square/triangle beside them - not by a legend sentence under the strip, which is
	# gone. The colour is never the only cue.
	check(not joined.contains("Legend"), "A11Y-03 no separate legend sentence is needed")
	check(battle.hud.team_cue_shape(0) == "square" and battle.hud.team_cue_shape(1) == "triangle",
		"A11Y-03 the team cue is a shape beside the word, not a colour alone")
	var buttons := _find_all_class(battle.hud, "Button")
	check(buttons.size() >= 6, "A11Y-04 the HUD exposes the main actions", str(buttons.size()))
	var roster = battle.data.roster(battle.era_index(0))
	warn(roster.size() <= 6, "A11Y-05 every roster slot has a keyboard shortcut",
		"roster has %d slots; keys 1-6 cover only six" % roster.size())
	battle.free()


func _find_all_text(node: Node) -> Array:
	var out: Array = []
	for child in node.get_children():
		if child is Label:
			out.append(String(child.text))
		out.append_array(_find_all_text(child))
	return out


func _find_all_class(node: Node, type_name: String) -> Array:
	var out: Array = []
	for child in node.get_children():
		if child.is_class(type_name):
			out.append(child)
		out.append_array(_find_all_class(child, type_name))
	return out
