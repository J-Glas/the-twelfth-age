extends "res://tests/test_harness.gd"

## Issue #237: the era special (Space) is a 5-10 s cinematic, not a 0.65 s telegraph (enemy)
## or an instant hit (player). Build-up (glow + telegraph markers) -> descent from the top of
## the screen -> impact (the only moment damage lands, at positions locked when telegraphed)
## -> aftermath. Both sides get the same sequence; the reduced-motion / effects-off variant
## keeps the impact moment and shortens the aftermath; ages 10-12 (era_index >= 9) are bigger.
## All phase lengths are simulation seconds from balance.json fx.era_special, so at 1x game
## speed the total is real seconds and at 4x it is a quarter of that in wall-clock.
##
## Run:
##   godot --headless --path game --script res://tests/special_cinematic.gd

var _started := false
var _early_body_scale := 0.0
var _early_scale := 1.0


func _process(_delta: float) -> bool:
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	var data := GameData.shared()
	check(data.ok(), "SPEC-CINE data loads without errors", str(data.errors))
	var timing := _timing(data)
	_test_timing_data(timing)
	_test_player_sequence(data, timing)
	_test_enemy_sequence(data, timing)
	_test_hud_warning_clock(timing)
	_test_reduced_motion(data, timing)
	_test_effects_off(data, timing)
	_test_late_era_scale(data, timing)
	_test_body_targets(data, timing)
	print(JSON.stringify(summary("special_cinematic")))
	quit(0 if failures.is_empty() else 1)


func _timing(data: GameData) -> Dictionary:
	return data.balance.get("fx", {}).get("era_special", {})


func _new_battle(extra: Dictionary = {}) -> Battle:
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var battle := scene.instantiate() as Battle
	var options := {"seed": 237, "no_hud": true, "player_ai": false, "enemy_ai": false}
	options.merge(extra, true)
	battle.setup(options)
	root.add_child(battle)
	return battle


func _entry(battle: Battle) -> Dictionary:
	if battle.pending_specials.size() != 1:
		return {}
	return battle.pending_specials[0]


func _step(battle: Battle, seconds: float, pins: Dictionary = {}) -> float:
	# Advance in fixed small steps, re-pinning fighters to locked x positions: a unit left
	# alone walks, and this scenario measures the special, not the walking.
	var stepped := 0.0
	while stepped < seconds - 0.0001 and not battle.ended:
		for fighter in pins:
			if fighter.alive:
				fighter.x = float(pins[fighter])
		var delta := minf(0.05, seconds - stepped)
		battle.step(delta)
		stepped += delta
	return stepped


func _boost(fighter) -> void:
	fighter.max_health = 100000.0
	fighter.health = 100000.0


func _test_timing_data(timing: Dictionary) -> void:
	var buildup := float(timing.get("buildup_seconds", 0.0))
	var descent := float(timing.get("descent_seconds", 0.0))
	var aftermath := float(timing.get("aftermath_seconds", 0.0))
	var total := buildup + descent + aftermath
	check(buildup > 0.0 and descent >= 2.0 and descent <= 3.0 and aftermath > 0.0,
		"SPEC-CINE phase lengths are declared (build-up, 2-3 s descent, aftermath)",
		"%.2f/%.2f/%.2f" % [buildup, descent, aftermath])
	check(total >= 5.0 and total <= 10.0, "SPEC-CINE total duration is 5-10 s at 1x",
		str(total))
	check(absf(float(timing.get("total_seconds", total)) - total) < 0.01,
		"SPEC-CINE declared total matches the phase sum", str(total))
	check(float(timing.get("reduced_aftermath_seconds", 99.0)) < aftermath,
		"SPEC-CINE reduced-motion aftermath is shorter than the full aftermath")
	check(int(timing.get("late_era_index", -1)) == 9,
		"SPEC-CINE late spectacle starts at age 10 (era_index 9)",
		str(timing.get("late_era_index", "?")))
	check(float(timing.get("late_scale", 1.0)) > 1.0,
		"SPEC-CINE ages 10-12 declare a bigger spectacle scale")


func _test_player_sequence(data: GameData, timing: Dictionary) -> void:
	var battle := _new_battle()
	var fired := {"n": 0}
	battle.special_fired.connect(func(_side: int, _id: String) -> void: fired["n"] = int(fired["n"]) + 1)
	var victim_a = battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 1700.0)
	var victim_b = battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 1500.0)
	_boost(victim_a)
	_boost(victim_b)
	var row := battle.special_of(Battle.SIDE_PLAYER)
	var cost := float(row.get("cost", 0.0))
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	battle.economy[Battle.SIDE_PLAYER]["special_cooldown"] = 0.0
	var buildup := float(timing.get("buildup_seconds", 0.0))
	var descent := float(timing.get("descent_seconds", 0.0))
	var impact_at := buildup + descent
	var total := impact_at + float(timing.get("aftermath_seconds", 0.0))
	var elapsed := 0.0
	check(battle.use_special(Battle.SIDE_PLAYER), "SPEC-CINE player special activates")
	check(battle.pending_specials.size() == 1, "SPEC-CINE player special queues a sequence")
	var entry := _entry(battle)
	check(String(entry.get("phase", "")) == "buildup", "SPEC-CINE sequence opens in build-up",
		str(entry.get("phase", "?")))
	check(absf(float(entry.get("impact_at", -1.0)) - impact_at) < 0.01
		and absf(float(entry.get("total", -1.0)) - total) < 0.01
		and absf(float(entry.get("duration", -1.0)) - total) < 0.01,
		"SPEC-CINE entry carries the data-driven impact moment and total",
		"%s/%s" % [str(entry.get("impact_at", "?")), str(entry.get("total", "?"))])
	check(int(battle.economy[Battle.SIDE_PLAYER]["specials_fired"]) == 1
		and battle.supplies(Battle.SIDE_PLAYER) < 100000.0 - cost + 0.01,
		"SPEC-CINE cost and charge are consumed once, at activation")
	_early_scale = float(entry.get("scale", 1.0))
	var positions: Array = (entry.get("positions", []) as Array).duplicate()
	check(positions.size() >= 1, "SPEC-CINE strike positions are locked at telegraph",
		str(positions))
	if positions.is_empty():
		battle.free()
		return
	var pos0 := float(positions[0])
	var away_x := minf(float(positions[positions.size() - 1]) + 400.0, 2520.0)
	var pins := {victim_a: pos0, victim_b: 900.0}
	elapsed += _step(battle, 0.5, pins)
	check(victim_a.health == 100000.0 and int(fired["n"]) == 0,
		"SPEC-CINE no damage and no fired signal during build-up")
	var nodes: Array = entry.get("nodes", [])
	check(nodes.size() == positions.size(), "SPEC-CINE a telegraph marker stands per strike",
		str(nodes.size()))
	check((entry.get("glows", []) as Array).size() == positions.size()
		and battle._background.modulate != Color.WHITE,
		"SPEC-CINE build-up shifts the sky glow behind the telegraph",
		str(battle._background.modulate))
	elapsed += _step(battle, buildup - elapsed + 0.1, pins)
	check(String(_entry(battle).get("phase", "")) == "descent",
		"SPEC-CINE build-up hands over to descent", str(_entry(battle).get("phase", "?")))
	var bodies: Array = _entry(battle).get("bodies", [])
	check(bodies.size() == positions.size(), "SPEC-CINE a body descends per strike",
		str(bodies.size()))
	if not bodies.is_empty() and bodies[0] != null and is_instance_valid(bodies[0]):
		_early_body_scale = (bodies[0] as Node2D).scale.x
		check((bodies[0] as Node2D).visible
			and (bodies[0] as Node2D).position.y < battle.ground_y() - 300.0,
			"SPEC-CINE the body enters from the top of the screen",
			str((bodies[0] as Node2D).position.y))
		var y_early := (bodies[0] as Node2D).position.y
		elapsed += _step(battle, descent * 0.4, pins)
		check(is_instance_valid(bodies[0]) and (bodies[0] as Node2D).position.y > y_early + 40.0,
			"SPEC-CINE the body visibly descends toward the strike position",
			"%.0f" % ((bodies[0] as Node2D).position.y if is_instance_valid(bodies[0]) else -1.0))
	else:
		elapsed += _step(battle, descent * 0.4, pins)
	# Counterplay the long telegraph buys: a steps out, b steps in, positions stay locked.
	pins[victim_a] = away_x
	pins[victim_b] = pos0
	elapsed += _step(battle, impact_at - elapsed - 0.05, pins)
	check(victim_a.health == 100000.0 and victim_b.health == 100000.0 and int(fired["n"]) == 0,
		"SPEC-CINE no damage before impact, however long the descent")
	check(not battle.use_special(Battle.SIDE_PLAYER)
		and int(battle.economy[Battle.SIDE_PLAYER]["specials_fired"]) == 1
		and battle.pending_specials.size() == 1,
		"SPEC-CINE a second press cannot double-consume the sequence")
	elapsed += _step(battle, 0.1, pins)
	check(String(_entry(battle).get("phase", "")) == "aftermath" and int(fired["n"]) == 1,
		"SPEC-CINE impact resolves once, then aftermath begins",
		str(_entry(battle).get("phase", "?")))
	check(victim_b.health < 100000.0, "SPEC-CINE damage lands at impact on the locked position")
	check(victim_a.health == 100000.0, "SPEC-CINE a unit that moved out is not hit at impact")
	var flashes: Array = _entry(battle).get("flashes", [])
	var flash_rect := Rect2()
	if not flashes.is_empty() and flashes[0] is ColorRect:
		flash_rect = (flashes[0] as ColorRect).get_global_rect()
	check(flashes.size() == 1 and flash_rect.size.x >= 1280.0 and flash_rect.size.y >= 720.0,
		"SPEC-CINE impact paints a full-screen flash", str(flash_rect))
	var hp_after_impact: float = victim_b.health
	elapsed += _step(battle, 0.3, pins)
	check((_entry(battle).get("flashes", []) as Array).is_empty(),
		"SPEC-CINE impact flash fades promptly")
	check(battle._background.modulate.is_equal_approx(Color.WHITE),
		"SPEC-CINE sky glow returns to normal after impact", str(battle._background.modulate))
	elapsed += _step(battle, total - elapsed - 0.05, pins)
	check(battle.pending_specials.size() == 1
		and String(_entry(battle).get("phase", "")) == "aftermath"
		and victim_b.health == hp_after_impact,
		"SPEC-CINE aftermath lingers without dealing damage a second time")
	elapsed += _step(battle, 0.3, pins)
	check(battle.pending_specials.is_empty(), "SPEC-CINE the sequence frees itself at total")
	check(elapsed >= 5.0 and elapsed <= 10.35,
		"SPEC-CINE measured total duration is 5-10 s at 1x", "%.2f" % elapsed)
	check(int(fired["n"]) == 1, "SPEC-CINE special_fired fires exactly once, at impact")
	battle.free()


func _test_enemy_sequence(data: GameData, timing: Dictionary) -> void:
	var battle := _new_battle({"no_hud": false})
	var fired := {"n": 0}
	var telegraphed := {"n": 0}
	battle.special_fired.connect(func(_side: int, _id: String) -> void: fired["n"] = int(fired["n"]) + 1)
	battle.special_telegraphed.connect(
		func(_side: int, _id: String, _pos: Array) -> void: telegraphed["n"] = int(telegraphed["n"]) + 1)
	var victim = battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 800.0)
	_boost(victim)
	battle.economy[Battle.SIDE_ENEMY]["supplies"] = 100000.0
	battle.economy[Battle.SIDE_ENEMY]["special_cooldown"] = 0.0
	var buildup := float(timing.get("buildup_seconds", 0.0))
	var descent := float(timing.get("descent_seconds", 0.0))
	var impact_at := buildup + descent
	var total := impact_at + float(timing.get("aftermath_seconds", 0.0))
	check(battle.use_special(Battle.SIDE_ENEMY), "SPEC-CINE enemy special activates")
	check(int(telegraphed["n"]) == 1 and battle.pending_specials.size() == 1,
		"SPEC-CINE enemy special telegraphs instead of striking instantly")
	check(battle.hud != null and battle.hud._era_cue.visible
		and battle.hud._era_cue_label.text.contains("INCOMING ENEMY SPECIAL")
		and battle.hud._era_cue_timer >= impact_at - 0.01,
		"SPEC-CINE HUD warning stays up until impact",
		str(battle.hud._era_cue_timer if battle.hud != null else -1.0))
	var entry := _entry(battle)
	var positions: Array = entry.get("positions", [])
	if positions.is_empty():
		check(false, "SPEC-CINE enemy strike positions are locked at telegraph")
		battle.free()
		return
	var pins := {victim: float(positions[0])}
	var elapsed := _step(battle, buildup + descent * 0.5, pins)
	check(String(_entry(battle).get("phase", "")) == "descent"
		and (_entry(battle).get("bodies", []) as Array).size() == positions.size(),
		"SPEC-CINE enemy gets the same descent", str(_entry(battle).get("phase", "?")))
	elapsed += _step(battle, impact_at - elapsed - 0.05, pins)
	check(victim.health == 100000.0 and int(fired["n"]) == 0,
		"SPEC-CINE enemy special deals no damage before impact")
	elapsed += _step(battle, 0.1, pins)
	check(victim.health < 100000.0 and int(fired["n"]) == 1,
		"SPEC-CINE enemy special damages at impact only")
	elapsed += _step(battle, total - elapsed + 0.3, pins)
	check(battle.pending_specials.is_empty(), "SPEC-CINE enemy sequence ends at total")
	battle.free()


func _test_hud_warning_clock(timing: Dictionary) -> void:
	var battle := _new_battle({"no_hud": false})
	battle.economy[Battle.SIDE_ENEMY]["supplies"] = 100000.0
	battle.economy[Battle.SIDE_ENEMY]["special_cooldown"] = 0.0
	battle.time_scale = Battle.GAME_SPEED_MAX
	var impact_at := float(timing["buildup_seconds"]) + float(timing["descent_seconds"])
	check(battle.use_special(Battle.SIDE_ENEMY), "SPEC-CINE HUD clock enemy special activates")
	battle.hud._process(1.0)
	check(battle.hud._era_cue.visible and battle.hud._era_cue_warning
		and battle.hud._era_cue_timer >= impact_at - 0.01,
		"SPEC-CINE HUD warning does not expire early at 4x")
	var wall_time := impact_at / battle.time_scale + 0.1
	while wall_time > 0.0 and not battle.ended:
		var delta := minf(0.05, wall_time)
		battle.hud._process(delta)
		battle.step(delta * battle.time_scale)
		wall_time -= delta
	check(not battle.hud._era_cue.visible and not battle.hud._era_cue_warning
		and is_equal_approx(battle.hud._era_cue_timer, 0.0),
		"SPEC-CINE HUD warning clears at the 4x impact")
	battle.free()

	battle = _new_battle({"no_hud": false})
	battle.economy[Battle.SIDE_ENEMY]["supplies"] = 100000.0
	battle.economy[Battle.SIDE_ENEMY]["special_cooldown"] = 0.0
	check(battle.use_special(Battle.SIDE_ENEMY), "SPEC-CINE HUD pause enemy special activates")
	battle.paused = true
	battle.hud._process(impact_at * 2.0)
	check(battle.hud._era_cue.visible and battle.hud._era_cue_warning
		and battle.hud._era_cue_timer >= impact_at - 0.01,
		"SPEC-CINE HUD warning does not expire while paused")
	battle.paused = false
	battle.step(impact_at - 0.05)
	battle.hud._process(0.1)
	check(battle.hud._era_cue.visible, "SPEC-CINE HUD warning remains before impact")
	battle.step(0.1)
	battle.hud._process(0.1)
	check(not battle.hud._era_cue.visible and not battle.hud._era_cue_warning,
		"SPEC-CINE HUD warning clears at impact after pause")
	battle.free()


func _test_reduced_motion(data: GameData, timing: Dictionary) -> void:
	var battle := _new_battle({"reduced_motion": true})
	var victim = battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 1700.0)
	_boost(victim)
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	battle.economy[Battle.SIDE_PLAYER]["special_cooldown"] = 0.0
	var buildup := float(timing.get("buildup_seconds", 0.0))
	var descent := float(timing.get("descent_seconds", 0.0))
	var impact_at := buildup + descent
	var reduced_total := impact_at + float(timing.get("reduced_aftermath_seconds", 0.0))
	var normal_total := impact_at + float(timing.get("aftermath_seconds", 0.0))
	check(battle.use_special(Battle.SIDE_PLAYER), "SPEC-CINE reduced-motion special activates")
	var entry := _entry(battle)
	check(absf(float(entry.get("impact_at", -1.0)) - impact_at) < 0.01
		and float(entry.get("total", 99.0)) < normal_total - 0.01
		and absf(float(entry.get("total", -1.0)) - reduced_total) < 0.01,
		"SPEC-CINE reduced motion shortens aftermath but not the impact moment",
		"%s/%s" % [str(entry.get("impact_at", "?")), str(entry.get("total", "?"))])
	var positions: Array = entry.get("positions", [])
	if positions.is_empty():
		check(false, "SPEC-CINE reduced-motion positions are locked")
		battle.free()
		return
	var pins := {victim: float(positions[0])}
	var elapsed := _step(battle, buildup + descent * 0.3, pins)
	var nodes: Array = _entry(battle).get("nodes", [])
	var marker_state := ""
	if not nodes.is_empty() and nodes[0] != null and is_instance_valid(nodes[0]):
		marker_state = "%s/%s" % [str((nodes[0] as Node2D).scale), str((nodes[0] as Node2D).modulate.a)]
	check((_entry(battle).get("bodies", []) as Array).is_empty(),
		"SPEC-CINE reduced motion is the static-marker variant (no descending body)")
	elapsed += _step(battle, descent * 0.3, pins)
	var nodes_late: Array = _entry(battle).get("nodes", [])
	var marker_state_late := ""
	if not nodes_late.is_empty() and nodes_late[0] != null and is_instance_valid(nodes_late[0]):
		marker_state_late = "%s/%s" % [str((nodes_late[0] as Node2D).scale),
			str((nodes_late[0] as Node2D).modulate.a)]
	check(marker_state != "" and marker_state == marker_state_late,
		"SPEC-CINE reduced-motion markers do not pulse or grow", marker_state_late)
	elapsed += _step(battle, impact_at - elapsed - 0.05, pins)
	check(victim.health == 100000.0, "SPEC-CINE reduced motion still deals no pre-impact damage")
	elapsed += _step(battle, 0.1, pins)
	check(victim.health < 100000.0, "SPEC-CINE reduced motion damages at the unchanged impact")
	check(is_equal_approx(battle._shake, 0.0), "SPEC-CINE reduced motion has no impact shake",
		str(battle._shake))
	check((_entry(battle).get("flashes", []) as Array).is_empty()
		and battle._background.modulate.is_equal_approx(Color.WHITE),
		"SPEC-CINE reduced motion has no flash or sky shift")
	elapsed += _step(battle, reduced_total - elapsed + 0.3, pins)
	check(battle.pending_specials.is_empty(), "SPEC-CINE reduced-motion sequence ends early")
	battle.free()


func _test_effects_off(data: GameData, timing: Dictionary) -> void:
	var battle := _new_battle({"show_effects": false})
	var victim = battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 1700.0)
	_boost(victim)
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	battle.economy[Battle.SIDE_PLAYER]["special_cooldown"] = 0.0
	var impact_at := float(timing.get("buildup_seconds", 0.0)) + float(timing.get("descent_seconds", 0.0))
	check(battle.use_special(Battle.SIDE_PLAYER), "SPEC-CINE effects-off special activates")
	var entry := _entry(battle)
	check((entry.get("nodes", []) as Array).is_empty()
		and (entry.get("bodies", []) as Array).is_empty(),
		"SPEC-CINE effects off draws no markers or bodies")
	check((entry.get("flashes", []) as Array).is_empty()
		and battle._background.modulate.is_equal_approx(Color.WHITE),
		"SPEC-CINE effects off draws no sky shift or flash")
	check(absf(float(entry.get("impact_at", -1.0)) - impact_at) < 0.01,
		"SPEC-CINE effects off keeps the impact moment")
	var positions: Array = entry.get("positions", [])
	if positions.is_empty():
		check(false, "SPEC-CINE effects-off positions are locked")
		battle.free()
		return
	var pins := {victim: float(positions[0])}
	_step(battle, impact_at - 0.05, pins)
	check(victim.health == 100000.0, "SPEC-CINE effects off deals no pre-impact damage")
	_step(battle, 0.1, pins)
	check(victim.health < 100000.0, "SPEC-CINE effects off damages at impact")
	battle.free()


func _test_late_era_scale(data: GameData, timing: Dictionary) -> void:
	var battle := _new_battle()
	for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
		battle.economy[side]["supplies"] = 100000.0
		battle.economy[side]["experience"] = 100000.0
		while battle.era_index(side) < 11:
			if not battle.advance_era(side):
				break
	check(battle.era_index(Battle.SIDE_PLAYER) >= 10,
		"SPEC-CINE late-era battle reached ages 10-12", str(battle.era_index(Battle.SIDE_PLAYER)))
	var unit_id := String(data.roster(11)[0])
	var victim = battle.spawn_unit_at(Battle.SIDE_ENEMY, unit_id, 1700.0)
	_boost(victim)
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	battle.economy[Battle.SIDE_PLAYER]["special_cooldown"] = 0.0
	check(battle.use_special(Battle.SIDE_PLAYER), "SPEC-CINE late-era special activates")
	var entry := _entry(battle)
	var late_scale := float(entry.get("scale", 1.0))
	check(late_scale > _early_scale, "SPEC-CINE ages 10-12 scale the spectacle up",
		"%.2f vs %.2f" % [late_scale, _early_scale])
	var buildup := float(timing.get("buildup_seconds", 0.0))
	_step(battle, buildup + 0.2, {victim: victim.x})
	var bodies: Array = _entry(battle).get("bodies", [])
	var late_body_scale := 0.0
	if not bodies.is_empty() and bodies[0] != null and is_instance_valid(bodies[0]):
		late_body_scale = (bodies[0] as Node2D).scale.x
	check(late_body_scale > _early_body_scale and _early_body_scale > 0.0,
		"SPEC-CINE the late-era descending body is drawn bigger",
		"%.1f vs %.1f" % [late_body_scale, _early_body_scale])
	var trails: Array = _entry(battle).get("trails", [])
	var integer_trails := not trails.is_empty()
	for trail in trails:
		if trail == null or not is_instance_valid(trail):
			integer_trails = false
			break
		var trail_scale: Vector2 = (trail as Node2D).scale
		integer_trails = integer_trails and trail_scale.x > 0.0 and trail_scale.y > 0.0 \
			and is_equal_approx(trail_scale.x, roundf(trail_scale.x)) \
			and is_equal_approx(trail_scale.y, roundf(trail_scale.y))
	check(integer_trails, "SPEC-CINE late-era trail scale axes are positive integers",
		str(trails[0].scale if not trails.is_empty() and is_instance_valid(trails[0]) else Vector2.ZERO))
	battle.free()


func _test_body_targets(data: GameData, timing: Dictionary) -> void:
	var battle := _new_battle()
	var buildup := float(timing["buildup_seconds"])
	var descent := float(timing["descent_seconds"])
	for era_scale in [_early_scale, float(timing["late_scale"])]:
		for id in ["meteor_shower", "solar_cataclysm", "orbital_strike"]:
			var row := data.special(id)
			var spawned := battle._spawn_special_descent_bodies([800.0], row, era_scale,
				float(timing["descent_height"]), false)
			var entry := {
				"bodies": spawned["bodies"], "trails": spawned["trails"],
				"nodes": [], "glows": [], "reduced": false,
				"buildup": buildup, "descent": descent,
				"descent_height": float(timing["descent_height"]),
			}
			battle._update_special_descent(entry, buildup + descent)
			var body: Sprite2D = spawned["bodies"][0]
			var expected_y := battle.ground_y() - 24.0 - body.texture.get_height() * body.scale.y * 0.5
			var label := "early" if era_scale == _early_scale else "late"
			check(is_equal_approx(body.position.y, expected_y),
				"SPEC-CINE %s %s body bottom meets the marker anchor" % [label, id],
				"%.3f vs %.3f" % [body.position.y, expected_y])
	battle.free()
