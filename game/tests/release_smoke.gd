extends "res://tests/test_harness.gd"

const MATCH_SEED := 12345
const FPS := 60
const PLAYBACK_OBSERVATION_SECONDS := 180


func _initialize() -> void:
	call_deferred("_run_match")


func _run_match() -> void:
	await process_frame
	var battle := preload("res://scenes/battle.tscn").instantiate() as Battle
	battle.setup({"seed": MATCH_SEED, "player_ai": true, "audio": false})
	root.add_child(battle)
	check(battle.data.ok() and not battle.data_failed, "battle data loaded")
	if not failures.is_empty():
		battle.free()
		print(JSON.stringify(summary("release_smoke")))
		quit(1)
		return
	# Missing frames are silently omitted or replaced with a placeholder in play.
	for unit_id in battle.data.units:
		for side in Battle.SIDES:
			var frames := battle.frames_for(unit_id, side)
			for cycle in Battle.CYCLES:
				var count := int(battle.data.cycle_info(unit_id, cycle).get("frames", 0))
				check(count > 1 and frames.get_frame_count(cycle) == count,
					"%s side %d %s frames" % [unit_id, side, cycle])

	# AnimatedSprite2D needs real tree ticks. Compare successive samples of the same sprite.
	var previous := {}
	var advanced := {"walk": false, "attack": false}
	var first_frame := {"walk": -1, "attack": -1}
	for tick in range(PLAYBACK_OBSERVATION_SECONDS * FPS):
		await process_frame
		for fighter in battle.entities:
			if fighter.kind != "unit" or not is_instance_valid(fighter.anim):
				continue
			var sprite: AnimatedSprite2D = fighter.anim
			var cycle := String(sprite.animation)
			var last: Array = previous.get(fighter.uid, [])
			if advanced.has(cycle) and not last.is_empty() and last[0] == cycle:
				if sprite.frame != last[1]:
					advanced[cycle] = true
					if first_frame[cycle] < 0:
						first_frame[cycle] = tick
			previous[fighter.uid] = [cycle, sprite.frame]
		if battle.ended or (advanced.walk and advanced.attack):
			break
	check(advanced.walk, "walk playback advanced")
	check(advanced.attack, "attack playback advanced")

	# Once playback is verified, advance the same match without waiting for rendering.
	var player_side := Battle.SIDE_PLAYER
	var limit := float(battle.data.balance["match"]["time_limit_seconds"])
	for tick in range(ceili(limit * FPS) + 1):
		if battle.ended or battle.era_index(player_side) >= 1:
			break
		battle.step(1.0 / FPS)
	var era := battle.era_index(player_side)
	check(era >= 1 or (battle.ended and battle.result != ""), "era reached or match decided")
	var report := summary("release_smoke")
	report.merge({"seed": MATCH_SEED, "era": era, "result": battle.result,
		"seconds": snappedf(battle.match_time, 0.01), "animations": advanced,
		"first_animation_frame": first_frame})
	battle.queue_free()
	await process_frame
	await process_frame
	print(JSON.stringify(report))
	quit(0 if failures.is_empty() else 1)
