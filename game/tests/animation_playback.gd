extends RefCounted

const BATTLE_SCENE := preload("res://scenes/battle.tscn")


static func run(suite) -> void:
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


static func _test_duel(suite, battle: Battle, unit_id: String) -> void:
	var left := battle.spawn_unit_at(Battle.SIDE_PLAYER, unit_id, 900.0)
	var right := battle.spawn_unit_at(Battle.SIDE_ENEMY, unit_id, 1600.0)
	var pair := [left, right]
	battle._process(0.01)
	suite.check(left.x > 900.0 and right.x < 1600.0, "%s advances" % unit_id)
	await _expect_motion(suite, pair, "walk")
	for fighter in pair:
		battle.force_damage(fighter, 1.0)
	battle._process(0.01)
	await _expect_motion(suite, pair, "hit")
	# Hold in range outside the kite radius, then close for the actual exchange.
	right.x = left.x + left.radius + right.radius + left.kite_radius + 1.0
	for fighter in pair:
		fighter.cooldown = fighter.attack_interval
		fighter.hurt_timer = 0.0
	battle._process(0.01)
	await _expect_motion(suite, pair, "idle")
	right.x = left.x + left.radius + right.radius
	for fighter in pair:
		fighter.cooldown = 0.0
	battle._process(0.01)
	battle._process(0.01)
	await _expect_motion(suite, pair, "attack")
	for fighter in pair:
		battle.force_damage(fighter, fighter.max_health * 2.0)
	battle._process(0.01)
	await _expect_motion(suite, pair, "death")


static func _expect_motion(suite, pair: Array, cycle: String) -> void:
	# A matching animation name alone also passes for a stopped or frozen sprite.
	var deadline := Time.get_ticks_msec() + 1500
	for fighter in pair:
		var sprite: AnimatedSprite2D = fighter.anim
		var started := sprite.animation == cycle and sprite.is_playing()
		while started and sprite.frame == 0 and Time.get_ticks_msec() < deadline:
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
