extends "res://tests/test_harness.gd"

## Issue #241: every era owns three turret mounts on its base footprint. The runtime
## mirrors those mounts for the enemy and derives the shot origin from the drawn turret.

var _started := false


func _process(_delta: float) -> bool:
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	var data := GameData.shared()
	check(data.ok(), "issue-241 data loads without errors", str(data.errors))
	for era_index in range(data.era_count()):
		_test_era_data(data, era_index)
		_test_runtime(data, era_index)
	_test_advance_reanchors(data)
	var summary := {
		"suite": "turret_mounts", "checks": checks, "failures": failures.size(),
		"failed": failures, "status": "PASS" if failures.is_empty() else "FAIL",
	}
	print(JSON.stringify(summary))
	quit(0 if failures.is_empty() else 1)


func _test_era_data(data: GameData, era_index: int) -> void:
	var era := data.era(era_index)
	var base: Dictionary = data.visuals_for_era(era_index).get("base", {})
	var mounts: Array = era.get("turret_mounts", [])
	var tag := "issue-241 %s" % String(era.get("id", era_index))
	check(mounts.size() == 3, "%s declares exactly three mounts" % tag, str(mounts))
	if mounts.size() != 3:
		return
	var half_width := float(base.get("width", 0.0)) * 0.5
	var height := float(base.get("height", 0.0))
	var seen := {}
	var ordered := true
	for slot in range(3):
		var point: Variant = mounts[slot]
		check(point.size() == 2, "%s mount %d is an x/y pair" % [tag, slot], str(point))
		if point.size() != 2:
			return
		var x := float(point[0])
		var y := float(point[1])
		check(absf(x) < half_width and y < 0.0 and y > -height,
			"%s mount %d is inside the base bounds" % [tag, slot], str(point))
		check(not seen.has(str(point)), "%s mount %d is distinct" % [tag, slot], str(point))
		seen[str(point)] = true
		if slot > 0:
			ordered = ordered and float(mounts[slot - 1][0]) < x
	check(ordered, "%s mounts are ordered left to right" % tag, str(mounts))
	check(float(era.get("turret_draw_width", 0.0)) > 0.0,
		"%s declares a readable turret draw width" % tag, str(era.get("turret_draw_width")))
	check(float(era.get("turret_scale", 0.0)) >= 0.9,
		"%s declares a readable turret scale" % tag, str(era.get("turret_scale")))
	if era_index >= 9:
		check(float(era.get("turret_heavy_scale", 0.0))
			> float(era.get("turret_scale", 0.0)),
			"%s mega turret is larger than its normal turret" % tag,
			str(era.get("turret_heavy_scale")))


func _test_runtime(data: GameData, era_index: int) -> void:
	var battle := _new_battle()
	for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
		battle.economy[side]["supplies"] = 100000.0
		battle.economy[side]["experience"] = 100000.0
		while battle.era_index(side) < era_index:
			if not battle.advance_era(side):
				break
	var mounts: Array = data.era(era_index).get("turret_mounts", [])
	var base_x := float(battle.data.balance.battlefield.player_base_x)
	var enemy_x := float(battle.data.balance.battlefield.enemy_base_x)
	for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
		for choice in range(3):
			check(battle.buy_turret(side, choice), "issue-241 era %d side %d buys choice %d"
				% [era_index, side, choice])
		var turrets := battle.turrets_of(side)
		for slot in range(turrets.size()):
			var turret = turrets[slot]
			var expected := Vector2.ZERO
			if mounts.size() == 3:
				var center := base_x if side == Battle.SIDE_PLAYER else enemy_x
				var direction := 1.0 if side == Battle.SIDE_PLAYER else -1.0
				expected = Vector2(center + direction * float(mounts[slot][0]),
					battle._ground_y + float(mounts[slot][1]))
			check(turret.node.position.is_equal_approx(expected),
				"issue-241 era %d side %d slot %d follows its mirrored anchor"
				% [era_index, side, slot], str(turret.node.position))
			var combat_offset := float(battle.data.balance.battlefield.turret_combat_offsets[slot])
			var combat_center := base_x if side == Battle.SIDE_PLAYER else enemy_x
			var combat_direction := 1.0 if side == Battle.SIDE_PLAYER else -1.0
			check(absf(turret.x - (combat_center + combat_direction * combat_offset)) < 0.01,
				"issue-241 era %d side %d slot %d keeps its gameplay lane position"
				% [era_index, side, slot], str(turret.x))
			check(absf(turret.fire_y - (expected.y
				- float(turret.node.get_meta("drawn_height")) * 0.62)) < 0.01,
				"issue-241 era %d side %d slot %d shot origin follows its mount"
				% [era_index, side, slot], str(turret.fire_y))
			check(turret.node.get_node_or_null("MountPlate") != null
				and turret.node.get_node_or_null("MountAccent") != null,
				"issue-241 era %d side %d slot %d has a readable mount plate"
				% [era_index, side, slot])
		var normal_scale: float = turrets[0].art_sprite.scale.x if turrets.size() == 3 else 0.0
		var heavy_scale: float = turrets[2].art_sprite.scale.x if turrets.size() == 3 else 0.0
		if era_index >= 9:
			check(heavy_scale > normal_scale,
				"issue-241 era %d side %d mega turret is visibly larger" % [era_index, side],
				"%.3f vs %.3f" % [heavy_scale, normal_scale])
		if side == Battle.SIDE_PLAYER and turrets.size() == 3:
			var turret = turrets[0]
			battle._fire(turret, battle.bases[Battle.SIDE_ENEMY])
			battle._release_attack(turret)
			var shot = battle.projectiles.back()
			check(absf(float(shot["x"]) - turret.x) < 0.01
				and absf(float(shot["y"]) - turret.fire_y) < 0.01,
				"issue-241 era %d keeps the projectile simulation origin unchanged" % era_index)
			check(shot["node"].position.is_equal_approx(Vector2(
				turret.node.position.x, turret.fire_y)),
				"issue-241 era %d launches the visible shot from the mount barrel" % era_index,
				str(shot["node"].position))
			# The mount is off the legacy combat lane, but that visual correction must
			# vanish by contact rather than shifting where and when the shot hits.
			var target: Battle.Fighter = battle.bases[Battle.SIDE_ENEMY]
			var target_health := target.health
			var speed := float(shot["speed"])
			var distance := float(target.x) - float(shot["x"])
			var pre_impact_gap := 11.0
			battle._tick_projectiles((distance - pre_impact_gap) / speed)
			check(battle.projectiles.size() == 1 and target.health == target_health,
				"issue-241 era %d projectile stays in flight before impact" % era_index,
				"projectiles %d, health %.3f / %.3f" % [battle.projectiles.size(),
					target.health, target_health])
			var near: Dictionary = battle.projectiles[0]
			var expected_x := float(turret.x) + distance - pre_impact_gap
			check(absf(float(near["x"]) - expected_x) < 0.01,
				"issue-241 era %d decay does not alter simulation position" % era_index,
				str(near["x"]))
			check(absf(float(near["node"].position.x) - float(target.x))
					< pre_impact_gap + 1.0
					and absf(float(near["node"].position.x) - float(near["x"])) < 1.0,
				"issue-241 era %d visible projectile converges on target.x" % era_index,
				str(near["node"].position.x))
			var trail := near["node"].get_meta("trail", null) as Line2D
			check(trail != null and trail.get_point_count() > 0
				and trail.get_point_position(trail.get_point_count() - 1).is_equal_approx(
					near["node"].position),
				"issue-241 era %d trail shares the converged projectile position" % era_index)
			battle._tick_projectiles(pre_impact_gap / speed)
			check(battle.projectiles.is_empty() and target.health < target_health,
				"issue-241 era %d projectile impact timing is unchanged" % era_index)
	battle.free()


func _test_advance_reanchors(data: GameData) -> void:
	var battle := _new_battle()
	var side := Battle.SIDE_PLAYER
	battle.economy[side]["supplies"] = 100000.0
	battle.economy[side]["experience"] = 100000.0
	check(battle.buy_turret(side, 2), "issue-241 advance starts with a standing turret")
	while battle.era_index(side) < data.era_count() - 1:
		check(battle.advance_era(side), "issue-241 advance reaches the final era")
	var turret = battle.turrets_of(side)[0]
	var mount: Array = data.era(data.era_count() - 1).turret_mounts[0]
	var base_x := float(battle.data.balance.battlefield.player_base_x)
	var expected := Vector2(base_x + float(mount[0]), battle._ground_y + float(mount[1]))
	check(turret.node.position.is_equal_approx(expected),
		"issue-241 era advance re-anchors a standing turret on the new base", str(turret.node.position))
	check(absf(turret.fire_y - (expected.y
		- float(turret.node.get_meta("drawn_height")) * 0.62)) < 0.01,
		"issue-241 era advance keeps the shot origin on the new anchor", str(turret.fire_y))
	battle.free()


func _new_battle() -> Battle:
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var battle := scene.instantiate() as Battle
	battle.setup({"seed": 241, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	return battle
