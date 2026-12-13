extends "res://tests/match_duration.gd"

# Use the pacing suite's first-frame setup, default player and fixed simulation step.
func _run_all() -> void:
	var battle := BATTLE_SCENE.instantiate() as Battle
	battle.setup({"seed": CAPTURE_SEED, "no_hud": true, "player_ai": false,
		"enemy_ai": true, "show_effects": false, "difficulty": GameData.shared().difficulty_default()})
	root.add_child(battle)
	var side := Battle.SIDE_PLAYER
	var ready := battle.data.ok() and not battle.ended and battle.era_index(side) == 0
	check(ready, "default match initialized", str(battle.data.errors))
	if ready:
		_play_loop(battle, side)
	battle.free()
	print(JSON.stringify(summary("core_loop_smoke")))
	quit(0 if failures.is_empty() else 1)


func _play_loop(battle: Battle, side: int) -> void:
	print("OPENING match_initialized")
	var player: Dictionary = battle.economy[side]
	var initial_xp := battle.experience(side)
	var spawned := false
	var hit := false
	var gained := false
	var timer := 0.0
	for _tick in range(int(300.0 / DT)):
		timer = _step_default_match(battle, timer)
		if not spawned and int(player["units_trained"]) > 0:
			spawned = true
			print("OPENING player_trained")
		if spawned and not hit and float(player["damage_dealt"]) > 0.0:
			hit = true
			print("OPENING player_hit")
		if not gained and battle.experience(side) > initial_xp:
			gained = true
			print("OPENING xp_gained")
		if battle.ended or battle.era_index(side) > 0:
			break
	var advanced := battle.era_index(side) > 0
	if advanced:
		print("OPENING era_advanced")
	print("seed=%d time=%f damage=%f xp=%f" % [
		CAPTURE_SEED, battle.match_time, player["damage_dealt"], battle.experience(side)])
	check(spawned, "player spawned a unit")
	check(hit, "player dealt damage")
	check(gained, "player gained XP")
	check(advanced, "player reached the next era within the simulation budget")
