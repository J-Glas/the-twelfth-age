extends "res://tests/test_harness.gd"

## Crunch 2026-12-16: an era offers exactly its own 4 units and 3 turret choices,
## advancing replaces the roster at once, earlier-era field units are cleared on BOTH
## sides, queued earlier-era orders are refunded and dropped, and turrets already built
## stay standing. Played through all twelve eras in one match, plus the enemy-advance
## mirror (the same rule for player and AI).
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/era_roster.gd

var _started := false


func _process(_delta: float) -> bool:
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	var data := GameData.shared()
	check(data.ok(), "issue-170 data loads without errors", str(data.errors))
	_test_data_tables(data)
	_test_turret_direct_damage_rejected(data)
	_test_turret_splash_damage_rejected(data)
	_test_match_walk(data)
	_test_enemy_advance_mirror(data)
	var summary := {
		"suite": "era_roster",
		"checks": checks,
		"failures": failures.size(),
		"failed": failures,
		"status": "PASS" if failures.is_empty() else "FAIL",
	}
	print(JSON.stringify(summary))
	quit(0 if failures.is_empty() else 1)


func _test_data_tables(data: GameData) -> void:
	check(data.era_count() == 12, "issue-170 twelve eras are declared", str(data.era_count()))
	for era_index in range(data.era_count()):
		var era := data.era(era_index)
		var roster: Array = data.roster(era_index)
		check(roster.size() == 4, "issue-170 era %d roster is exactly 4 units" % era_index,
			str(roster))
		check(_sorted(roster) == _sorted(Array(era.get("units", []))),
			"issue-170 era %d roster is the era's declared units" % era_index, str(roster))
		var own_era := true
		for unit_id in roster:
			own_era = own_era and int(data.unit(String(unit_id)).get("era_index", 99)) == era_index
		check(own_era, "issue-170 era %d roster holds no earlier-era unit" % era_index)
		var turret_ids: Array = data.turret_ids_for_era(era_index)
		check(turret_ids.size() == 3,
			"issue-170 era %d offers exactly 3 turret choices" % era_index, str(turret_ids))
		check(turret_ids == Array(era.get("turrets", [])),
			"issue-170 era %d turret choices are the era's declared turrets" % era_index,
			str(turret_ids))
		check(String(data.turret_for_era(era_index).get("id", ""))
			== String(era.get("turret", "")),
			"issue-170 era %d primary turret is its first choice" % era_index)
	var keys: Array = data.recruitment().get("shortcut_keys", [])
	# Crunch 2026-12-16: four units per era; turret choices remain three.
	check(keys.size() == 4 and String(keys[0]) == "1" and String(keys[1]) == "2"
		and String(keys[2]) == "3" and String(keys[3]) == "4",
		"issue-170 unit shortcuts are exactly 1/2/3/4", str(keys))
	var turret_keys: Array = data.turret_shortcut_keys()
	check(turret_keys.size() == 3 and String(turret_keys[0]) == "Q"
		and String(turret_keys[1]) == "W" and String(turret_keys[2]) == "E",
		"crunch turret shortcuts are exactly Q/W/E", str(turret_keys))


func _test_turret_direct_damage_rejected(data: GameData) -> void:
	var battle := _new_battle()
	var player := Battle.SIDE_PLAYER
	var enemy := Battle.SIDE_ENEMY
	battle.economy[enemy]["supplies"] = 100000.0
	check(battle.buy_turret(enemy, 0), "issue-247 enemy mounts a turret")
	var turret: Battle.Fighter = battle.turrets_of(enemy)[0]
	var nearby: Battle.Fighter = battle.spawn_unit_at(enemy,
		String(data.roster(0)[0]), turret.x)
	var nearby_health := nearby.health
	var experience_before := battle.experience(player)
	battle._apply_damage(player, turret, turret.max_health * 10.0, 100.0)
	check(turret.alive and is_equal_approx(turret.health, turret.max_health),
		"issue-247 direct damage cannot hurt a mounted turret",
		"alive %s health %.2f/%.2f" % [turret.alive, turret.health, turret.max_health])
	check(nearby.alive and is_equal_approx(nearby.health, nearby_health),
		"issue-247 a rejected turret hit does not start splash damage",
		"alive %s health %.2f/%.2f" % [nearby.alive, nearby.health, nearby_health])
	check(is_equal_approx(battle.experience(player), experience_before),
		"issue-247 a rejected turret hit grants no experience",
		"%.2f vs %.2f" % [battle.experience(player), experience_before])
	battle.free()


func _test_turret_splash_damage_rejected(data: GameData) -> void:
	var battle := _new_battle()
	var player := Battle.SIDE_PLAYER
	var enemy := Battle.SIDE_ENEMY
	battle.economy[enemy]["supplies"] = 100000.0
	check(battle.buy_turret(enemy, 0), "issue-247 splash enemy mounts a turret")
	var turret: Battle.Fighter = battle.turrets_of(enemy)[0]
	var unit_id := String(data.roster(0)[0])
	var target: Battle.Fighter = battle.spawn_unit_at(enemy, unit_id, turret.x)
	var secondary: Battle.Fighter = battle.spawn_unit_at(enemy, unit_id, turret.x)
	var target_health := target.health
	var secondary_health := secondary.health
	var turret_health := turret.health
	battle._apply_damage(player, target, 10.0, 50.0)
	check(target.health < target_health, "issue-247 splash direct target still takes damage")
	check(secondary.health < secondary_health,
		"issue-247 splash still damages nearby units")
	check(turret.alive and is_equal_approx(turret.health, turret_health),
		"issue-247 secondary splash cannot hurt a mounted turret",
		"alive %s health %.2f/%.2f" % [turret.alive, turret.health, turret_health])
	battle.free()


func _test_match_walk(data: GameData) -> void:
	var battle := _new_battle()
	var player := Battle.SIDE_PLAYER
	var enemy := Battle.SIDE_ENEMY
	var standing_player: Array = []
	var standing_enemy: Array = []
	for era_index in range(data.era_count()):
		battle.economy[player]["supplies"] = 100000.0
		battle.economy[enemy]["supplies"] = 100000.0
		_assert_era_offer(battle, data, era_index, "walk era %d" % era_index)
		if era_index == 0:
			_test_hotkeys(battle, data)
			standing_player.append_array(_turret_ids(battle, player))
		# A field army and a queued order on each side, each of its own side's era.
		# The enemy never advances in this walk, so it stays on era 0 while the player
		# climbs: its units and turret buys are era 0's, and each player advance must
		# still clear them from the field (both sides), turrets excepted.
		var first_unit := String(data.roster(era_index)[0])
		var second_unit := String(data.roster(era_index)[1])
		var enemy_first := String(data.roster(battle.era_index(enemy))[0])
		var enemy_second := String(data.roster(battle.era_index(enemy))[1])
		battle.spawn_unit_at(player, first_unit, 400.0)
		battle.spawn_unit_at(enemy, enemy_first, 900.0)
		check(battle.train_unit(player, second_unit),
			"issue-170 walk era %d player queues a current-era unit" % era_index)
		check(battle.train_unit(enemy, enemy_second),
			"issue-170 walk era %d enemy queues a current-era unit" % era_index)
		# One API turret buy per side per era while a slot is free: earlier buys must
		# stay standing across every later advance.
		if era_index == 0:
			check(battle.buy_turret(enemy, 1), "issue-170 enemy buys turret choice 1")
			standing_enemy.append(String(data.turret_ids_for_era(0)[1]))
		elif era_index == 1:
			check(battle.buy_turret(player, 2), "issue-170 player buys turret choice 2")
			standing_player.append(String(data.turret_ids_for_era(1)[2]))
			check(battle.buy_turret(enemy, 0), "issue-170 enemy buys turret choice 0")
			standing_enemy.append(String(data.turret_ids_for_era(0)[0]))
		elif bool(battle.can_buy_turret(enemy, 2)["ok"]):
			# Twelve eras outnumber the turret slots: buy only while a slot is free,
			# the standing set must still survive every later advance unchanged.
			check(battle.buy_turret(enemy, 2), "issue-170 enemy buys turret choice 2")
			standing_enemy.append(String(data.turret_ids_for_era(0)[2]))
		check(_turret_ids(battle, player) == standing_player,
			"issue-170 walk era %d player turrets standing before advance" % era_index,
			"%s vs %s" % [str(_turret_ids(battle, player)), str(standing_player)])
		check(_turret_ids(battle, enemy) == standing_enemy,
			"issue-170 walk era %d enemy turrets standing before advance" % era_index,
			"%s vs %s" % [str(_turret_ids(battle, enemy)), str(standing_enemy)])
		if era_index == data.era_count() - 1:
			break
		_assert_advance_clears(battle, data, player, era_index, standing_player,
			standing_enemy)
	battle.free()


func _test_hotkeys(battle: Battle, data: GameData) -> void:
	var player := Battle.SIDE_PLAYER
	var roster: Array = data.roster(0)
	var queued_before := battle.queue_of(player).size()
	battle.hud.handle_key_code(KEY_1)
	battle.hud.handle_key_code(KEY_2)
	battle.hud.handle_key_code(KEY_3)
	battle.hud.handle_key_code(KEY_4)
	var queue: Array = battle.queue_of(player)
	var queued_ids: Array = []
	for entry in queue:
		queued_ids.append(String(entry.get("unit_id", "")))
	# Crunch 2026-12-16: four units per era; turret choices remain three.
	check(queue.size() == queued_before + 4 and queued_ids == roster,
		"issue-170 keys 1/2/3/4 train the era's four cards in bar order",
		"%s vs %s" % [str(queued_ids), str(roster)])
	battle.hud._turret_unlock_ms = 0
	battle.hud.handle_key_code(KEY_Q)
	check(_turret_ids(battle, player) == [String(data.turret_ids_for_era(0)[0])],
		"issue-170 key Q buys the primary turret choice",
		str(_turret_ids(battle, player)))
	battle.hud._turret_unlock_ms = 0
	battle.hud.handle_key_code(KEY_W)
	check(_turret_ids(battle, player) == Array(data.turret_ids_for_era(0)).slice(0, 2),
		"issue-170 key W buys the second turret choice",
		str(_turret_ids(battle, player)))


func _assert_advance_clears(battle: Battle, data: GameData, advancing: int,
		from_era: int, standing_player: Array, standing_enemy: Array) -> void:
	var player := Battle.SIDE_PLAYER
	var enemy := Battle.SIDE_ENEMY
	var other := enemy if advancing == player else player
	var supplies_before := {player: battle.supplies(player), enemy: battle.supplies(enemy)}
	var queue_costs := {player: _queue_cost(battle, player),
		enemy: _queue_cost(battle, enemy)}
	var queue_counts := {player: battle.queue_of(player).size(),
		enemy: battle.queue_of(enemy).size()}
	var turrets_before := {player: _turret_ids(battle, player),
		enemy: _turret_ids(battle, enemy)}
	battle.economy[advancing]["experience"] = 100000.0
	check(battle.advance_era(advancing),
		"issue-170 advance from era %d succeeds" % from_era)
	var new_era := from_era + 1
	var tag := "issue-170 advance %d->%d" % [from_era, new_era]
	check(battle.era_index(advancing) == new_era, "%s advancing side is in the new era" % tag)
	check(battle.units_of(player).is_empty() and battle.units_of(enemy).is_empty(),
		"%s no earlier-era unit remains on the field on either side" % tag,
		"player %d enemy %d" % [battle.units_of(player).size(),
			battle.units_of(enemy).size()])
	check(battle.queue_of(player).is_empty() and battle.queue_of(enemy).is_empty(),
		"%s queued earlier-era orders are gone on both sides" % tag)
	for side in [player, enemy]:
		var expected: float = float(supplies_before[side]) + float(queue_costs[side])
		check(absf(battle.supplies(side) - expected) < 0.01,
			"%s side %d queued orders refunded in full" % [tag, side],
			"%.2f vs %.2f" % [battle.supplies(side), expected])
	check(int(battle._era_clear_counts().get("units", -1)) == 2,
		"%s era-clear removed both field units" % tag, str(battle._era_clear_counts()))
	check(int(battle._era_clear_counts().get("queue", -1))
		== int(queue_counts[player]) + int(queue_counts[enemy]),
		"%s era-clear dropped every queued earlier-era order" % tag,
		str(battle._era_clear_counts()))
	check(_turret_ids(battle, player) == turrets_before[player]
		and _turret_ids(battle, enemy) == turrets_before[enemy],
		"%s built turrets stay standing on both sides" % tag,
		"%s/%s" % [str(_turret_ids(battle, player)), str(_turret_ids(battle, enemy))])
	check(_turret_ids(battle, player) == standing_player
		and _turret_ids(battle, enemy) == standing_enemy,
		"%s standing turrets are exactly the earlier purchases" % tag)
	# Immediate unlock: the new era trains and buys with no further step.
	var new_first := String(data.roster(new_era)[0])
	var old_first := String(data.roster(from_era)[0])
	battle.economy[advancing]["supplies"] = 100000.0
	check(battle.train_unit(advancing, new_first),
		"%s new era unit is trainable immediately after advance" % tag)
	check(not bool(battle.can_train(advancing, old_first)["ok"])
		and String(battle.can_train(advancing, old_first)["reason"]) == "era locked",
		"%s previous era unit is no longer trainable" % tag)
	if other == enemy:
		# The side that did not advance keeps its own (earlier) era offer: its field was
		# cleared, but it may retrain its current era at once.
		battle.economy[other]["supplies"] = 100000.0
		var other_first := String(data.roster(battle.era_index(other))[0])
		check(bool(battle.can_train(other, other_first)["ok"]),
			"%s non-advancing side keeps its era and can retrain it" % tag)
	_assert_era_offer(battle, data, new_era, "%s offer" % tag, true)


func _assert_era_offer(battle: Battle, data: GameData, era_index: int, tag: String,
		hud_built: bool = false) -> void:
	var player := Battle.SIDE_PLAYER
	var enemy := Battle.SIDE_ENEMY
	var roster: Array = data.roster(era_index)
	var turret_ids: Array = data.turret_ids_for_era(era_index)
	# Crunch 2026-12-16: four units per era; turret choices remain three.
	for side in [player, enemy]:
		var side_era := battle.era_index(side)
		# The non-advancing side still sits in its own era, so its offer is that era's.
		var expected_roster: Array = data.roster(side_era)
		var expected_turrets: Array = data.turret_ids_for_era(side_era)
		check(battle._trainable_units(side) == expected_roster,
			"%s side %d trainable set is exactly its era's 4 units" % [tag, side],
			str(battle._trainable_units(side)))
		var choice_ids: Array = []
		for row in battle._turret_choices(side):
			choice_ids.append(String((row as Dictionary).get("id", "")))
		check(choice_ids == expected_turrets,
			"%s side %d turret choices are exactly its era's 3 turrets" % [tag, side],
			str(choice_ids))
		check(battle._trainable_units(side).size() == 4 and choice_ids.size() == 3,
			"%s side %d offer is 4 units + 3 turrets" % [tag, side])
	if battle.hud != null:
		battle.hud._refresh()
		var cards: Array = battle.hud.roster_cards()
		var card_ids: Array = []
		var card_keys: Array = []
		for card in cards:
			card_ids.append(String(card.unit_id))
			card_keys.append(String(card.shortcut))
		check(card_ids == data.roster(era_index),
			"%s HUD shows exactly the current era's 4 unit cards" % tag, str(card_ids))
		check(card_keys == ["1", "2", "3", "4"],
			"%s HUD card keys are 1/2/3/4" % tag, str(card_keys))
		var buttons: Array = battle.hud.turret_buttons()
		var button_ids: Array = []
		var button_keys: Array = []
		for button in buttons:
			button_ids.append(String(button.get_meta("turret_id", "")))
			button_keys.append(String(button.get_meta("shortcut", "")))
		check(button_ids == turret_ids,
			"%s HUD shows exactly the current era's 3 turret choices" % tag,
			str(button_ids))
		check(button_keys == ["Q", "W", "E"],
			"%s HUD turret keys are Q/W/E" % tag, str(button_keys))
	if hud_built:
		# _assert_advance_clears already paid for the immediate-train check; the HUD
		# asserts above ran on the signal rebuild plus this refresh.
		pass
	var snap: Dictionary = battle.snapshot()
	var player_snap: Dictionary = snap["sides"]["player"]
	check(Array(player_snap.get("trainable_units", [])) == data.roster(era_index)
		and Array(player_snap.get("turret_choices", [])) == turret_ids,
		"%s snapshot reports the exact-era offer" % tag)


func _test_enemy_advance_mirror(data: GameData) -> void:
	var battle := _new_battle()
	var player := Battle.SIDE_PLAYER
	var enemy := Battle.SIDE_ENEMY
	battle.economy[player]["supplies"] = 100000.0
	battle.economy[enemy]["supplies"] = 100000.0
	battle.spawn_unit_at(player, String(data.roster(0)[0]), 400.0)
	battle.spawn_unit_at(enemy, String(data.roster(0)[1]), 900.0)
	check(battle.train_unit(player, String(data.roster(0)[1])), "issue-170 mirror queues")
	check(battle.train_unit(enemy, String(data.roster(0)[1])), "issue-170 mirror queues")
	check(battle.buy_turret(player, 2), "issue-170 mirror player buys turret choice 2")
	check(battle.buy_turret(enemy, 0), "issue-170 mirror enemy buys turret choice 0")
	var player_turrets := _turret_ids(battle, player)
	var enemy_turrets := _turret_ids(battle, enemy)
	var player_supplies := battle.supplies(player) + float(data.unit(
		String(data.roster(0)[1])).get("cost", 0))
	var enemy_supplies := battle.supplies(enemy) + float(data.unit(
		String(data.roster(0)[1])).get("cost", 0))
	battle.economy[enemy]["experience"] = 100000.0
	check(battle.advance_era(enemy), "issue-170 mirror enemy advance succeeds")
	var tag := "issue-170 mirror (enemy advances 0->1)"
	check(battle.units_of(player).is_empty() and battle.units_of(enemy).is_empty(),
		"%s clears both sides' earlier-era field units" % tag)
	check(battle.queue_of(player).is_empty() and battle.queue_of(enemy).is_empty(),
		"%s clears both sides' earlier-era queues" % tag)
	check(absf(battle.supplies(player) - player_supplies) < 0.01
		and absf(battle.supplies(enemy) - enemy_supplies) < 0.01,
		"%s both queues refunded in full" % tag)
	check(_turret_ids(battle, player) == player_turrets
		and _turret_ids(battle, enemy) == enemy_turrets,
		"%s built turrets stay standing" % tag)
	check(bool(battle.can_train(enemy, String(data.roster(1)[0]))["ok"]),
		"%s enemy's new era units trainable immediately" % tag)
	check(bool(battle.can_train(player, String(data.roster(0)[0]))["ok"])
		and not bool(battle.can_train(player, String(data.roster(1)[0]))["ok"]),
		"%s player keeps era 0 offer until it advances" % tag)
	# The queue guard: a stale earlier-era order must never spawn after the advance.
	var stale_cost := float(data.unit(String(data.roster(1)[0])).get("cost", 0))
	var before := battle.supplies(player)
	battle.economy[player]["queue"] = [{
		"order_id": 9991, "unit_id": String(data.roster(1)[0]), "cost": stale_cost,
		"elapsed": 0.0, "build_seconds": 0.1,
	}]
	battle._tick_queue(10.0)
	check(battle.units_of(player).is_empty() and battle.queue_of(player).is_empty()
		and absf(battle.supplies(player) - (before + stale_cost)) < 0.01,
		"%s stale queued order is refunded, never spawned" % tag,
		"supplies %.2f vs %.2f" % [battle.supplies(player), before + stale_cost])
	battle.free()


func _new_battle() -> Battle:
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var battle := scene.instantiate() as Battle
	battle.setup({"seed": 170, "no_hud": false, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	if battle.hud != null:
		battle.hud._refresh()
	return battle


func _turret_ids(battle: Battle, side: int) -> Array:
	var ids: Array = []
	for turret in battle.turrets_of(side):
		ids.append(String(turret.unit_id))
	return ids


func _queue_cost(battle: Battle, side: int) -> float:
	var total := 0.0
	for entry in battle.queue_of(side):
		total += float(entry.get("cost", 0.0))
	return total


func _sorted(values: Array) -> Array:
	var out := values.duplicate()
	out.sort()
	return out
