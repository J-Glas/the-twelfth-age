extends "res://tests/test_harness.gd"

## Issue #240 mega-counter evidence. Real Battle combat, deterministic fixed step, no AI.
## Command: godot --headless --path game --script res://tests/mega_balance.gd
const DT := 1.0 / 60.0
const BATTLE_SCENE := preload("res://scenes/battle.tscn")
const SEEDS := [11, 23, 37]
const MEGAS := ["cyber_brute", "orbital_colossus", "titan_walker"]
const BEFORE := {
	"cyber_brute": {"cost": 185, "health": 416, "damage": 46, "population_weight": 1},
	"orbital_colossus": {"cost": 196, "health": 430, "damage": 48, "population_weight": 1},
	"titan_walker": {"cost": 204, "health": 440, "damage": 50, "population_weight": 1},
}
const WINDOW := 180.0

var rows: Array = []


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var data := GameData.shared()
	check(data.ok(), "issue #240 game data loads", str(data.errors))
	if data.ok():
		_test_population_weight()
		for mega in MEGAS:
			var unit: Dictionary = data.unit(mega)
			var after: Dictionary = unit.duplicate()
			check(int(after.get("population_weight", 1)) >= 3,
				"issue #240 %s carries heavy population weight" % mega,
				str(after.get("population_weight", 1)))
			check(float(after.get("cost", 0.0)) >= 220.0,
				"issue #240 %s has a committed cost" % mega, str(after.get("cost", 0.0)))
			_apply_stats(unit, BEFORE[mega])
			for support in ["passive", "army", "army_turret", "army_special", "army_turret_special"]:
				var before_runs: Array = []
				for seed_value in SEEDS:
					before_runs.append(_duel(mega, int(seed_value), support))
				rows.append(_summarize(mega, support, before_runs, "before"))
			_apply_stats(unit, after)
			for support in ["passive", "army", "army_turret", "army_special", "army_turret_special"]:
				var runs: Array = []
				for seed_value in SEEDS:
					runs.append(_duel(mega, int(seed_value), support))
				rows.append(_summarize(mega, support, runs, "after"))
				if support == "passive":
					var wins := 0
					for run in runs:
						wins += int(String(run["winner"]) == "mega")
					check(wins == SEEDS.size(),
						"issue #240 %s still breaks an undefended base" % mega,
						"%d of %d" % [wins, SEEDS.size()])
				else:
					var wins := 0
					for run in runs:
						wins += int(String(run["winner"]) == "army")
					if support in ["army_special", "army_turret_special"]:
						check(wins == SEEDS.size(),
							"issue #240 %s is stopped by equivalent-cost army + %s" % [mega, support],
							"%d of %d" % [wins, SEEDS.size()])
					elif support == "army_turret":
						check(wins == SEEDS.size(),
							"issue #240 %s is stopped by equivalent-cost army + turret" % mega,
							"%d of %d" % [wins, SEEDS.size()])
					else:
						check(wins < SEEDS.size(),
							"issue #240 %s is not beaten outright by unsupported %s" % [mega, support],
							"%d of %d" % [wins, SEEDS.size()])
	var report := summary("mega_balance")
	report["duels"] = rows
	print(JSON.stringify(report))
	quit(0 if failures.is_empty() else 1)


func _test_population_weight() -> void:
	var battle := _new_battle("orbital_colossus", 11)
	for index in range(10):
		battle.spawn_unit_at(Battle.SIDE_PLAYER, "orbital_blade", 500.0 + index * 80.0)
	check(battle.population(Battle.SIDE_PLAYER) == 10,
		"issue #240 ordinary units still occupy one population slot")
	check(not bool(battle.can_train(Battle.SIDE_PLAYER, "orbital_colossus")["ok"]),
		"issue #240 a mega cannot enter with fewer than three free slots")
	battle.free()
	battle = _new_battle("orbital_colossus", 11)
	for index in range(9):
		battle.spawn_unit_at(Battle.SIDE_PLAYER, "orbital_blade", 500.0 + index * 80.0)
	check(bool(battle.can_train(Battle.SIDE_PLAYER, "orbital_colossus")["ok"]),
		"issue #240 a mega fits exactly three free population slots")
	battle.free()
	var hud_battle := BATTLE_SCENE.instantiate() as Battle
	hud_battle.setup({"seed": 11, "player_ai": false, "enemy_ai": false, "show_effects": false})
	root.add_child(hud_battle)
	for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
		hud_battle.economy[side]["era_index"] = 10
		hud_battle.spawn_unit_at(side, "orbital_colossus", 500.0 if side == Battle.SIDE_PLAYER else 1800.0)
	hud_battle.hud._refresh()
	check(String(hud_battle.hud._player_info.text).contains("ARMY 3/12"),
		"issue #240 the HUD reports weighted player population", hud_battle.hud._player_info.text)
	check(String(hud_battle.hud._enemy_info.text).contains("ARMY 3/12"),
		"issue #240 the HUD reports weighted enemy population", hud_battle.hud._enemy_info.text)
	hud_battle.free()


func _new_battle(mega: String, seed_value: int) -> Battle:
	var battle := BATTLE_SCENE.instantiate() as Battle
	battle.setup({"seed": seed_value, "no_hud": true, "player_ai": false, "enemy_ai": false,
		"show_effects": false})
	root.add_child(battle)
	var era := int(GameData.shared().unit(mega)["era_index"])
	for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
		battle.economy[side]["era_index"] = era
		battle.economy[side]["supplies"] = 100000.0
	return battle


func _apply_stats(unit: Dictionary, stats: Dictionary) -> void:
	for key in ["cost", "health", "damage", "population_weight"]:
		unit[key] = stats[key]


func _duel(mega: String, seed_value: int, support: String) -> Dictionary:
	var battle := _new_battle(mega, seed_value)
	var data := GameData.shared()
	var era := int(data.unit(mega)["era_index"])
	var budget := float(data.unit(mega)["cost"])
	var defense: Array = []
	# Spend the same budget on a ranged defending army behind one screen.
	var roster: Array = data.roster(era)
	var x := 1000.0
	while support != "passive" and budget > 0.0:
		var id := String(roster[1])
		if float(data.unit(id)["cost"]) > budget:
			id = String(roster[0])
		var cost := float(data.unit(id)["cost"])
		if cost > budget or defense.size() >= 11:
			break
		budget -= cost
		defense.append(battle.spawn_unit_at(Battle.SIDE_PLAYER, id, x))
		x -= 84.0
	var turret_spawned := support in ["army_turret", "army_turret_special"]
	if turret_spawned:
		battle._spawn_turret(Battle.SIDE_PLAYER, battle.turret_row(Battle.SIDE_PLAYER, 0))
	var foe := battle.spawn_unit_at(Battle.SIDE_ENEMY, mega, 1850.0)
	var player_base := battle.base_of(Battle.SIDE_PLAYER)
	if support == "passive":
		player_base.health *= 0.1
	var enemy_base := battle.base_of(Battle.SIDE_ENEMY)
	var initial_base := player_base.health
	var special_used := false
	var elapsed := 0.0
	var first_hit := -1.0
	var kill_time := -1.0
	while not battle.ended and elapsed < WINDOW:
		battle.step(DT)
		elapsed += DT
		if first_hit < 0.0 and foe.health < foe.max_health:
			first_hit = elapsed
		if support in ["army_special", "army_turret_special"] and not special_used and foe.alive \
				and foe.x < 1700.0:
			if battle.can_use_special(Battle.SIDE_PLAYER)["ok"]:
				special_used = battle.use_special(Battle.SIDE_PLAYER)
		if not foe.alive:
			kill_time = elapsed
			break
	var alive_defenders := 0
	for unit in defense:
		alive_defenders += int(unit.alive)
	var alive_turrets := battle.turrets_of(Battle.SIDE_PLAYER).size() if turret_spawned else 0
	var winner := "draw"
	if battle.ended and player_base.health <= 0.0:
		winner = "mega"
	elif not foe.alive:
		winner = "army" if alive_defenders > 0 or alive_turrets > 0 else "draw"
	elif battle.ended:
		winner = "mega"
	var result := {
		"seed": seed_value, "winner": winner, "seconds": snappedf(elapsed, 0.01),
		"first_hit_seconds": snappedf(first_hit, 0.01),
		"time_to_kill": snappedf(kill_time, 0.01),
		"base_damage": snappedf(maxf(0.0, initial_base - player_base.health), 0.1),
		"mega_health": snappedf(maxf(0.0, foe.health), 0.1),
		"defenders_alive": alive_defenders, "turrets_alive": alive_turrets,
		"special_used": special_used,
		"player_base": snappedf(player_base.health, 0.1),
		"enemy_base": snappedf(enemy_base.health, 0.1),
		"result": battle.result, "ended": battle.ended,
	}
	battle.free()
	return result


func _summarize(mega: String, support: String, runs: Array, version: String) -> Dictionary:
	var wins := 0
	var seconds := 0.0
	var kill_seconds := 0.0
	var kills := 0
	var damage := 0.0
	for run in runs:
		wins += int(String(run["winner"]) == "army")
		seconds += float(run["seconds"])
		if float(run["time_to_kill"]) >= 0.0:
			kills += 1
			kill_seconds += float(run["time_to_kill"])
		damage += float(run["base_damage"])
	return {
		"mega": mega, "support": support, "version": version, "runs": runs.size(),
		"army_wins": wins, "mean_seconds": snappedf(seconds / runs.size(), 0.01),
		"mean_time_to_kill": snappedf(kill_seconds / float(kills), 0.01) if kills > 0 else -1.0,
		"mean_base_damage": snappedf(damage / runs.size(), 0.1),
		"details": runs,
	}
