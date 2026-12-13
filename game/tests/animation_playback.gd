extends RefCounted

const BATTLE_SCENE := preload("res://scenes/battle.tscn")


static func run(suite) -> void:
	for era in range(GameData.shared().eras.size()):
		var battle := BATTLE_SCENE.instantiate() as Battle
		battle.setup({"seed": 7, "no_hud": true, "enemy_ai": false, "show_effects": true})
		suite.root.add_child(battle)
		# Step combat explicitly while the engine advances the child sprites normally.
		battle.set_process(false)
		# Spend the ambient budget without advancing the match clock.
		if era > 0:
			for i in range(battle.fx_spawn_budget()):
				battle._spawn_effect(Battle.FX_DUST, 0.0, 0.0, Color.WHITE)
			battle.tick_effects(battle.fx_lifetime(Battle.FX_DUST))
		for side in Battle.SIDES:
			for level in range(era):
				battle.economy[side]["experience"] = battle.era_advance_experience(side)
				var before := battle.effects.size()
				suite.check(battle.advance_era(side), "playback reaches era %d" % (level + 1))
				_check_era_effect(suite, battle, before)
			# Era advances preserve missing health. Start the damage sequence intact.
			var base := battle.base_of(side)
			base.health = base.max_health
		for unit_id in battle.data.era(era)["units"]:
			await _test_duel(suite, battle, unit_id)
		for side in Battle.SIDES:
			_test_structure_playback(suite, battle, side)
		battle.free()


static func _check_era_effect(suite, battle: Battle, before: int) -> void:
	var puffs := battle.effects.slice(before)
	suite.check(puffs.size() == 3, "advancing spawns three lane puffs")
	battle.tick_effects(0.01)
	for puff in puffs:
		var node: Node2D = puff["node"]
		suite.check(puff["kind"] == Battle.FX_DUST and node.modulate.a < 1.0,
			"era dust begins fading")
	battle.tick_effects(battle.fx_lifetime(Battle.FX_DUST))
	for puff in puffs:
		var node: Node2D = puff["node"]
		suite.check(node.is_queued_for_deletion(), "era dust expires")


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
	suite.check(art != null and art.hframes == 4 and art.frame == 0
		and art.texture.resource_path.ends_with("turret_%s%s_sheet.png" % [name, tail]),
		"%s%s mounts the idle sheet" % [name, tail])
	if art == null:
		return
	var direction := 1.0 if side == Battle.SIDE_PLAYER else -1.0
	var target := battle.spawn_unit_at(1 - side, battle.data.era(era)["units"].back(),
		turret.x + direction * turret.attack_range)
	turret.cooldown = 0.0
	battle.time_scale = 0.5
	for expected in [2, 3, 1]:
		battle._process(0.01 if expected == 2 else Battle.TURRET_FIRE_SECONDS)
		suite.check(art.frame == expected, "%s%s turret frame %d" % [name, tail, expected])
	battle.time_scale = 1.0
	battle.force_damage(target, target.max_health * 2.0)
	battle._process(0.01)
	suite.check(art.frame == 0, "%s%s turret returns to idle" % [name, tail])
	var base := battle.base_of(side)
	var takes := {1.0: "", 0.5: "_damaged", 0.25: "_severe", 0.1: "_destroyed"}
	for fraction in takes:
		if fraction < 1.0:
			battle.force_damage(base, base.health - base.max_health * fraction)
		battle._process(0.01)
		var file := "base_%s%s%s.png" % [name, takes[fraction], tail]
		suite.check(base.art_sprite != null and base.art_sprite.texture.resource_path.ends_with(file),
			"base health selects %s" % file)
