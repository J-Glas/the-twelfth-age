extends RefCounted

const BATTLE_SCENE := preload("res://scenes/battle.tscn")


static func run(suite) -> void:
	suite.check(GameData.shared().eras.size() == 12, "playback covers all twelve eras")
	_test_era_parallax(suite)
	_test_clocks(suite)
	_test_heavy_step_feedback(suite)
	_test_walk_after_lethal_release(suite)
	for era in range(GameData.shared().eras.size()):
		var battle := BATTLE_SCENE.instantiate() as Battle
		battle.setup({"seed": 7, "no_hud": true, "enemy_ai": false})
		suite.root.add_child(battle)
		# Step combat explicitly while the engine advances the child sprites normally.
		battle.set_process(false)
		for side in Battle.SIDES:
			for level in range(era):
				battle.economy[side]["experience"] = battle.era_advance_experience(side)
				suite.check(battle.advance_era(side), "playback reaches era %d" % (level + 1))
			# Era advances preserve missing health. Start the damage sequence intact.
			var base := battle.base_of(side)
			base.health = base.max_health
		for unit_id in battle.data.era(era)["units"]:
			await _test_duel(suite, battle, unit_id)
		for side in Battle.SIDES:
			_test_structure_playback(suite, battle, side)
		battle.free()


static func _test_era_parallax(suite) -> void:
	var battle := BATTLE_SCENE.instantiate() as Battle
	battle.setup({"seed": 7, "no_hud": true, "reduced_motion": false})
	suite.root.add_child(battle)
	var field := battle._background
	var outgoing := field._art_field_group
	battle.economy[Battle.SIDE_PLAYER]["experience"] = battle.era_advance_experience(
		Battle.SIDE_PLAYER)
	suite.check(battle.advance_era(Battle.SIDE_PLAYER), "advance starts the field fade")
	var incoming := field._art_field_group
	suite.check(outgoing != null and incoming != null and outgoing != incoming,
		"both plates exist during the fade")
	if outgoing != null and incoming != null:
		var separation := incoming.position - outgoing.position
		var start := incoming.position
		field.set_view_offset(80.0)
		field.set_parallax(Vector2(8.0, -4.0))
		suite.check(incoming.position != start and separation.is_equal_approx(
			incoming.position - outgoing.position), "pan and shake keep both plates aligned")
	battle.free()


static func _test_clocks(suite) -> void:
	var battle := BATTLE_SCENE.instantiate() as Battle
	battle.setup({"seed": 7, "no_hud": true, "enemy_ai": false, "player_ai": false})
	suite.root.add_child(battle)
	battle.set_process(false)
	var unit := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 500.0)
	battle._process(0.05)
	var first := unit.walk_phase
	battle.time_scale = 2.0
	battle._process(0.025)
	suite.check(first > 0.0 and is_equal_approx(unit.walk_phase, first * 2.0),
		"equal distance at 1x and 2x advances the same stride")
	unit.anim.set_frame_and_progress(unit.anim.sprite_frames.get_frame_count("walk") - 1, 0.8)
	battle._mix_pose(unit)
	suite.check(unit.pose_mix.get_shader_parameter("weight") > 0.0
		and unit.pose_mix.get_shader_parameter("next_pose")
		== unit.anim.sprite_frames.get_frame_texture("walk", 0),
		"the final stride blends into the first pose")
	var pose := unit.anim.sprite_frames.get_frame_texture("walk", unit.anim.frame)
	var transform := unit.anim.transform
	battle._sync_views()
	suite.check(unit.anim.animation == "idle" and unit.transition_ghost != null
		and unit.transition_ghost.texture == pose and unit.transition_ghost.transform == transform,
		"a blocked advance blends from the exact walking pose")
	battle._tick_animation_blends(unit.blend_duration * 0.25)
	suite.check(is_equal_approx(unit.anim.self_modulate.a, 0.15625),
		"the first quarter of the transition eases in")
	var target := battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 530.0)
	var health := target.health
	battle._fire(unit, target)
	battle._tick_pending_attack(unit, unit.pending_timer - 0.001)
	battle._sync_views()
	var impact := floori(unit.anim.sprite_frames.get_frame_count("attack")
		* battle._attack_release_fraction())
	suite.check(unit.anim.frame < impact and target.health == health
		and unit.pose_mix.get_shader_parameter("weight") == 0.0,
		"the last windup pose precedes both impact and damage")
	battle._tick_pending_attack(unit, 0.002)
	battle._sync_views()
	suite.check(unit.anim.frame == impact and target.health < health,
		"the release step displays the impact frame and deals damage")
	battle.force_damage(target, target.max_health * 2.0)
	battle._process(0.41)
	suite.check(target.anim.frame == target.anim.sprite_frames.get_frame_count("death") - 1
		and not target.anim.is_playing() and target.anim.modulate.a > 0.9,
		"death reaches its final pose before fading")
	battle._process(0.28)
	suite.check(target.anim.modulate.a < 0.01, "the corpse fades before removal")
	battle._process(0.02)
	suite.check(not battle.entities.has(target), "the completed corpse leaves the field")
	battle.free()


static func _test_heavy_step_feedback(suite) -> void:
	var battle := BATTLE_SCENE.instantiate() as Battle
	battle.setup({"seed": 7, "no_hud": true, "enemy_ai": false, "player_ai": false,
		"show_effects": true, "reduced_motion": false})
	suite.root.add_child(battle)
	battle.set_process(false)
	var row: Dictionary = battle.data.unit("cyber_brute")
	suite.check(bool(row.get("heavy_steps", false)) and float(row.get("stride_length", 0.0)) > 0.0,
		"mega data declares heavy steps and a positive stride")
	var unit := battle.spawn_unit_at(Battle.SIDE_PLAYER, "cyber_brute", 500.0)
	var frames := unit.anim.sprite_frames
	var walk_count := frames.get_frame_count("walk")
	var expected_walk_fps := walk_count * unit.move_speed / unit.stride_length
	suite.check(is_equal_approx(frames.get_animation_speed("walk"), expected_walk_fps),
		"mega walk fps is derived from ground speed and stride")
	var attack_count := frames.get_frame_count("attack")
	suite.check(is_equal_approx(frames.get_animation_speed("attack"),
		attack_count / unit.attack_interval), "mega attack cycle timing is unchanged")
	unit.x += unit.stride_length * 0.25
	battle._sync_views()
	suite.check(is_equal_approx(unit.walk_phase, 0.25),
		"a quarter stride advances the planted walk cycle by a quarter")
	unit.x += float(row.get("stride_length", 64.0))
	battle._spawn_footfall(unit)
	suite.check(battle.fx_spawns > 0, "a planted mega step kicks up dust")
	suite.check(battle._shake > 0.0, "a planted mega step gives a subtle ground shake")
	var spawns := battle.fx_spawns
	battle._spawn_footfall(unit)
	suite.check(battle.fx_spawns == spawns, "standing still does not repeat the mega step")
	battle.free()

	var effects_off := BATTLE_SCENE.instantiate() as Battle
	effects_off.setup({"seed": 7, "no_hud": true, "enemy_ai": false, "player_ai": false,
		"show_effects": false, "reduced_motion": false})
	suite.root.add_child(effects_off)
	effects_off.set_process(false)
	var quiet := effects_off.spawn_unit_at(Battle.SIDE_PLAYER, "cyber_brute", 500.0)
	quiet.x += float(row.get("stride_length", 64.0))
	effects_off._spawn_footfall(quiet)
	suite.check(effects_off.fx_spawns == 0 and effects_off._shake == 0.0,
		"effects-off suppresses mega step dust and shake")
	effects_off.free()

	var reduced := BATTLE_SCENE.instantiate() as Battle
	reduced.setup({"seed": 7, "no_hud": true, "enemy_ai": false, "player_ai": false,
		"show_effects": true, "reduced_motion": true})
	suite.root.add_child(reduced)
	reduced.set_process(false)
	var calm := reduced.spawn_unit_at(Battle.SIDE_PLAYER, "cyber_brute", 500.0)
	calm.x += float(row.get("stride_length", 64.0))
	reduced._spawn_footfall(calm)
	suite.check(reduced._shake == 0.0 and reduced.fx_spawns == 0,
		"reduced motion suppresses mega step dust and shake")
	reduced.free()


static func _test_walk_after_lethal_release(suite) -> void:
	var battle := BATTLE_SCENE.instantiate() as Battle
	battle.setup({"seed": 7, "no_hud": true, "enemy_ai": false, "player_ai": false})
	suite.root.add_child(battle)
	battle.set_process(false)
	var unit := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 500.0)
	var target := battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 530.0)
	# One hit is lethal, so the release itself kills the only nearby enemy.
	target.health = 1.0
	battle._fire(unit, target)
	battle._tick_pending_attack(unit, unit.pending_timer - 0.001)
	battle._sync_views()
	var impact := floori(unit.anim.sprite_frames.get_frame_count("attack")
		* battle._attack_release_fraction())
	suite.check(unit.anim.frame < impact and target.alive,
		"windup precedes the lethal release")
	battle._tick_pending_attack(unit, 0.002)
	battle._sync_views()
	suite.check(not target.alive and unit.anim.animation == "attack"
		and unit.anim.frame == impact,
		"lethal release displays the impact frame",
		"%s frame %d" % [unit.anim.animation, unit.anim.frame])
	# Nothing is left to fight: the attacker walks on during its recovery.
	battle._process(0.01)
	suite.check(unit.cooldown > 0.0 and unit.anim.animation == "walk"
		and unit.anim.is_playing(),
		"targetless attacker blends back to walk during recovery",
		"%s cooldown %.3f" % [unit.anim.animation, unit.cooldown])
	var phase := unit.walk_phase
	var x := unit.x
	battle._process(0.05)
	suite.check(unit.cooldown > 0.0 and unit.anim.animation == "walk"
		and unit.x > x and not is_equal_approx(unit.walk_phase, phase),
		"stride advances from travel while cooldown is still positive",
		"phase %.4f -> %.4f" % [phase, unit.walk_phase])
	battle.free()


static func _test_duel(suite, battle: Battle, unit_id: String) -> void:
	var left := battle.spawn_unit_at(Battle.SIDE_PLAYER, unit_id, 900.0)
	var right := battle.spawn_unit_at(Battle.SIDE_ENEMY, unit_id, 1600.0)
	var pair := [left, right]
	battle._process(0.01)
	suite.check(left.x > 900.0 and right.x < 1600.0, "%s advances" % unit_id)
	await _expect_motion(suite, battle, pair, "walk")
	for fighter in pair:
		battle.force_damage(fighter, 1.0)
	battle._process(0.01)
	await _expect_motion(suite, battle, pair, "hit")
	# Hold in range outside the kite radius, then close for the actual exchange.
	right.x = left.x + left.radius + right.radius + left.kite_radius + 1.0
	for fighter in pair:
		fighter.cooldown = fighter.attack_interval
		fighter.hurt_timer = 0.0
	battle._process(0.01)
	await _expect_motion(suite, battle, pair, "idle")
	right.x = left.x + left.radius + right.radius
	for fighter in pair:
		fighter.cooldown = 0.0
	battle._process(0.01)
	battle._process(0.01)
	await _expect_motion(suite, battle, pair, "attack")
	for fighter in pair:
		battle.force_damage(fighter, fighter.max_health * 2.0)
	battle._process(0.01)
	await _expect_motion(suite, battle, pair, "death")


static func _expect_motion(suite, battle: Battle, pair: Array, cycle: String) -> void:
	# A matching animation name alone also passes for a stopped or frozen sprite.
	var deadline := Time.get_ticks_msec() + 1500
	for fighter in pair:
		var sprite: AnimatedSprite2D = fighter.anim
		var started := sprite.animation == cycle and sprite.is_playing()
		var steps := 0
		while started and sprite.frame == 0 and Time.get_ticks_msec() < deadline:
			if cycle in ["walk", "attack", "hit", "death"]:
				if steps >= 120:
					break
				battle._process(0.01)
				steps += 1
			await suite.process_frame
		suite.check(started and sprite.animation == cycle and sprite.frame > 0,
			"%s side %d plays %s" % [fighter.unit_id, fighter.side, cycle],
			"%s frame %d" % [sprite.animation, sprite.frame])


static func _expected_structure_file(kind: String, era: String, state: String,
		team: String) -> String:
	# Mirror the declared alias lookup (ArtLibrary.art_names: own id first, then
	# the delivered age it borrows) so the check asserts the mounted texture is
	# the alias-resolved file that actually ships, for all twelve eras.
	var tails_by_state := {
		"sound": [""], "scored": ["_damaged", ""],
		"broken": ["_severe", "_damaged", ""],
		"destroyed": ["_destroyed", "_severe", "_damaged", ""],
	}
	for name in ArtLibrary.art_names(era):
		for take in tails_by_state.get(state, [""]):
			var tails: Array = [take]
			if team != "":
				tails = [String(take) + team, take]
			for tail in tails:
				var file := "%s_%s%s.png" % [kind, name, tail]
				if ResourceLoader.exists("res://assets/structures/" + file):
					return file
	return ""


static func _test_structure_playback(suite, battle: Battle, side: int) -> void:
	var era := battle.era_index(side)
	var name := String(battle.data.era(era)["id"])
	var tail := "_orange" if side == Battle.SIDE_ENEMY else ""
	battle.economy[side]["supplies"] = float(battle.turret_row(side)["cost"])
	var built := battle.buy_turret(side)
	suite.check(built, "%s%s builds a turret" % [name, tail])
	if not built:
		return
	var turret: Battle.Fighter = battle.turrets_of(side)[0]
	var art := turret.art_sprite
	var sheet := ArtLibrary.turret_sheet(name, "orange" if side == Battle.SIDE_ENEMY else "")
	if sheet != null:
		suite.check(art != null and art.hframes == 4 and art.frame == 0
			and art.texture == sheet,
			"%s%s mounts the idle sheet" % [name, tail],
			"none" if art == null or art.texture == null else art.texture.resource_path)
	else:
		# Aliased era: no sheet ships, the delivered still of the borrowed age
		# stands in. It must be that alias-resolved file, clipped as a module.
		var expected := _expected_structure_file("turret", name, "sound", tail)
		suite.check(art != null and art.hframes == 1 and expected != ""
			and art.texture.resource_path.ends_with(expected),
			"%s%s mounts the alias-resolved turret still" % [name, tail],
			"expected %s, got %s" % [expected,
				"none" if art == null or art.texture == null else art.texture.resource_path])
	if art == null:
		return
	var direction := 1.0 if side == Battle.SIDE_PLAYER else -1.0
	var target := battle.spawn_unit_at(1 - side, battle.data.era(era)["units"].back(),
		turret.x + direction * turret.attack_range)
	turret.cooldown = 0.0
	if sheet != null:
		# Aim while the shot winds up, fire frame at release, recoil, back to aim.
		battle._process(0.01)
		suite.check(art.frame == 1, "%s%s turret aims during windup" % [name, tail],
			"frame %d" % art.frame)
		for _i in range(300):
			if turret.turret_fire > 0.0:
				break
			battle._process(0.01)
		suite.check(art.frame == 2, "%s%s turret frame 2 at release" % [name, tail],
			"frame %d" % art.frame)
		for expected_frame in [3, 1]:
			battle._process(Battle.TURRET_FIRE_SECONDS * 0.5)
			suite.check(art.frame == expected_frame,
				"%s%s turret frame %d" % [name, tail, expected_frame])
	else:
		# Still art has no frames to sequence; the firing itself is the claim:
		# windup first (no shot yet), then a projectile leaves the turret.
		battle._process(0.01)
		suite.check(battle.projectiles.is_empty(),
			"%s%s turret winds up before firing" % [name, tail])
		var fired := false
		for _i in range(300):
			battle._process(0.01)
			if turret.turret_fire > 0.0 or not battle.projectiles.is_empty():
				fired = true
				break
		suite.check(fired, "%s%s turret fires after the windup" % [name, tail])
	battle.force_damage(target, target.max_health * 2.0)
	battle._process(0.01)
	suite.check(art.frame == 0, "%s%s turret returns to idle" % [name, tail])
	var base := battle.base_of(side)
	var takes := {1.0: "sound", 0.5: "scored", 0.25: "broken", 0.1: "destroyed"}
	for fraction in takes:
		if fraction < 1.0:
			battle.force_damage(base, base.health - base.max_health * fraction)
		battle._process(0.01)
		var file := _expected_structure_file("base", name, takes[fraction], tail)
		suite.check(file != "" and base.art_sprite != null
			and base.art_sprite.texture.resource_path.ends_with(file),
			"base health selects %s" % file,
			"none" if base.art_sprite == null or base.art_sprite.texture == null
				else base.art_sprite.texture.resource_path)
