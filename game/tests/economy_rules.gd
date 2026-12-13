extends "res://tests/test_harness.gd"

## Economy harness: gold in and gold out (REQ-B01, REQ-B02, REQ-B10, REQ-A03, REQ-B07).
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/economy_rules.gd
##
## match_sim.gd covers that the trickle moves and that training spends; this suite pins the
## rules underneath: the opening bank, the per-era trickle rate, the supply cap, the
## double-gold anti-stalemate window, the queue (capacity, build time, FIFO order, full
## refund on cancel, order-id guard), the population cap counting queued bodies, every
## refusal reason of `can_train`, and the base-reinforcement gold sink. Every expected
## number is read from game/data.

const DT := 1.0 / 60.0

var _started := false


func _process(_delta: float) -> bool:
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	var data: GameData = GameData.shared()
	var economy_cfg: Dictionary = data.balance.get("economy", {})
	var match_cfg: Dictionary = data.balance.get("match", {})
	var starting := float(economy_cfg.get("starting_supplies", -1.0))
	var cap := float(economy_cfg.get("supply_cap", -1.0))
	var queue_slots := int(economy_cfg.get("queue_slots", -1))
	var per_cost := float(economy_cfg.get("build_seconds_per_cost", 0.09))
	var pop_cap := int(match_cfg.get("population_cap", -1))
	var era0: Dictionary = data.era(0)
	var era0_rate := float(era0.get("supply_per_second", -1.0))
	var cheapest := _cheapest(data, 0)
	var cheapest_row := data.unit(cheapest)
	var cheapest_cost := float(cheapest_row.get("cost", -1.0))

	# --- the opening bank and the trickle -----------------------------------------------------
	var battle := _new_battle()
	check(_approx(battle.supplies(Battle.SIDE_PLAYER), starting, 0.001),
		"a fresh match starts with the data's starting_supplies",
		"%s vs %s" % [battle.supplies(Battle.SIDE_PLAYER), starting])
	check(_approx(battle.supplies(Battle.SIDE_ENEMY), starting, 0.001),
		"the enemy side starts with the same bank")
	var before := battle.supplies(Battle.SIDE_PLAYER)
	for i in range(60):
		battle.step(DT)
	var trickle := battle.supplies(Battle.SIDE_PLAYER) - before
	check(_approx(trickle, era0_rate * 1.0, 0.05),
		"one second of match time trickles the era's supply_per_second",
		"%.4f vs %.4f" % [trickle, era0_rate])

	# --- the supply cap -----------------------------------------------------------------------
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = cap - 0.5
	for i in range(60):
		battle.step(DT)
	check(battle.supplies(Battle.SIDE_PLAYER) == cap,
		"the trickle stops at the supply cap", str(battle.supplies(Battle.SIDE_PLAYER)))
	check(battle.supplies(Battle.SIDE_PLAYER) <= cap, "supplies never exceed the cap")
	battle.free()

	# --- double gold past its window ------------------------------------------------------------
	var dg: Dictionary = match_cfg.get("double_gold", {})
	var dg_start := float(dg.get("starts_after_seconds", 0.0))
	var dg_mult := float(dg.get("multiplier", 1.0))
	check(dg_mult > 1.0 and dg_start > 0.0, "the double-gold rule is configured in data")
	var gold := _new_battle()
	gold.match_time = dg_start - 1.0
	var gold_before := gold.supplies(Battle.SIDE_PLAYER)
	for i in range(24):
		gold.step(DT)
	var early := gold.supplies(Battle.SIDE_PLAYER) - gold_before
	gold.match_time = dg_start + 1.0
	gold_before = gold.supplies(Battle.SIDE_PLAYER)
	for i in range(24):
		gold.step(DT)
	var late := gold.supplies(Battle.SIDE_PLAYER) - gold_before
	check(_approx(early, era0_rate * 0.4, 0.05),
		"before the window the trickle runs at the plain era rate", "%.4f" % early)
	check(_approx(late, era0_rate * dg_mult * 0.4, 0.05),
		"past the window the trickle is multiplied by the data's multiplier",
		"%.4f vs %.4f" % [late, era0_rate * dg_mult * 0.4])
	gold.free()

	# --- training spends gold and queues a build ---------------------------------------------------
	var train := _new_battle()
	var gold0 := train.supplies(Battle.SIDE_PLAYER)
	check(train.train_unit(Battle.SIDE_PLAYER, cheapest),
		"training the cheapest era 0 unit succeeds")
	check(_approx(train.supplies(Battle.SIDE_PLAYER), gold0 - cheapest_cost, 0.001),
		"training spent exactly the unit's cost", "%s vs %s"
		% [train.supplies(Battle.SIDE_PLAYER), gold0 - cheapest_cost])
	var queue := train.queue_of(Battle.SIDE_PLAYER)
	check(queue.size() == 1, "the trained unit is in the queue", str(queue.size()))
	var entry: Dictionary = queue[0]
	check(_approx(float(entry["build_seconds"]), cheapest_cost * per_cost, 0.001),
		"the build time is cost x build_seconds_per_cost from data",
		"%s vs %s" % [entry["build_seconds"], cheapest_cost * per_cost])
	check(train.queue_progress(Battle.SIDE_PLAYER, 0) == 0.0, "the queue starts at progress 0")
	check(int(entry["order_id"]) == 1, "the first order carries order id 1")

	# --- the build completes through the real clock and lands on the field ------------------------
	for i in range(600):
		train.step(DT)
		if train.queue_of(Battle.SIDE_PLAYER).is_empty():
			break
	check(train.queue_of(Battle.SIDE_PLAYER).is_empty(), "the build completed and left the queue")
	check(train.units_of(Battle.SIDE_PLAYER).size() == 1, "the built unit is on the field")
	check(int(train.economy[Battle.SIDE_PLAYER]["units_trained"]) == 1,
		"units_trained counted the build")
	train.free()

	# --- queue capacity and the population cap counting queued bodies -----------------------------
	var full := _new_battle()
	full.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	var filled := 0
	for i in range(queue_slots):
		if full.train_unit(Battle.SIDE_PLAYER, cheapest):
			filled += 1
	check(filled == queue_slots, "the queue accepts exactly queue_slots entries",
		"%d of %d" % [filled, queue_slots])
	var overflow := full.can_train(Battle.SIDE_PLAYER, cheapest)
	check(not bool(overflow["ok"]) and String(overflow["reason"]) == "queue full",
		"a full queue refuses another unit", str(overflow))
	full.free()

	var popcap := _new_battle()
	popcap.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	for i in range(pop_cap):
		popcap.spawn_unit_at(Battle.SIDE_PLAYER, cheapest, 300.0 + float(i) * 2.0)
	check(popcap.population(Battle.SIDE_PLAYER) == pop_cap, "the field holds the population cap")
	var at_cap := popcap.can_train(Battle.SIDE_PLAYER, cheapest)
	check(not bool(at_cap["ok"]) and String(at_cap["reason"]) == "population full",
		"training at the population cap is refused", str(at_cap))
	popcap.free()

	var queued_counts := _new_battle()
	queued_counts.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	for i in range(pop_cap - 1):
		queued_counts.spawn_unit_at(Battle.SIDE_PLAYER, cheapest, 300.0 + float(i) * 2.0)
	check(queued_counts.train_unit(Battle.SIDE_PLAYER, cheapest),
		"one queued unit still fits under the cap")
	var queued_full := queued_counts.can_train(Battle.SIDE_PLAYER, cheapest)
	check(not bool(queued_full["ok"]) and String(queued_full["reason"]) == "population full",
		"a queued body counts against the population cap", str(queued_full))
	queued_counts.free()

	# --- FIFO build order -----------------------------------------------------------------------
	var fifo := _new_battle()
	fifo.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	var heavy := _dearest(data, 0)
	fifo.train_unit(Battle.SIDE_PLAYER, cheapest)
	fifo.train_unit(Battle.SIDE_PLAYER, heavy)
	fifo.complete_builds(Battle.SIDE_PLAYER)
	var spawned := fifo.units_of(Battle.SIDE_PLAYER)
	var order_ok := spawned.size() == 2 and String(spawned[0].unit_id) == cheapest \
		and String(spawned[1].unit_id) == heavy
	check(order_ok, "queued units complete in the order they were bought",
		str(spawned.map(func(f: Battle.Fighter) -> String: return f.unit_id)))
	fifo.free()

	# --- cancel refunds every coin, guarded by the order id ---------------------------------------
	var cancel := _new_battle()
	cancel.train_unit(Battle.SIDE_PLAYER, cheapest)
	var after_buy := cancel.supplies(Battle.SIDE_PLAYER)
	var order_id := int((cancel.queue_of(Battle.SIDE_PLAYER)[0] as Dictionary)["order_id"])
	check(not cancel.cancel_queued(Battle.SIDE_PLAYER, 0, order_id + 100),
		"cancelling with the wrong order id is refused")
	check(_approx(cancel.supplies(Battle.SIDE_PLAYER), after_buy, 0.001),
		"a wrong-id cancel refunds nothing")
	check(cancel.cancel_queued(Battle.SIDE_PLAYER, 0, order_id),
		"cancelling with the right order id succeeds")
	check(_approx(cancel.supplies(Battle.SIDE_PLAYER), after_buy + cheapest_cost, 0.001),
		"the cancel refunded the full cost", "%s vs %s"
		% [cancel.supplies(Battle.SIDE_PLAYER), after_buy + cheapest_cost])
	check(cancel.queue_of(Battle.SIDE_PLAYER).is_empty(), "the queue is empty after the cancel")
	check(not cancel.cancel_queued(Battle.SIDE_PLAYER, 0), "cancelling an empty slot fails")
	cancel.free()

	# --- every refusal reason of can_train --------------------------------------------------------
	var refuse := _new_battle()
	var era1_unit := String(data.era(1).get("units", [""])[0])
	check(String(refuse.can_train(Battle.SIDE_PLAYER, "no_such_unit")["reason"]) == "unknown unit",
		"an unknown unit id is refused")
	check(String(refuse.can_train(Battle.SIDE_PLAYER, era1_unit)["reason"]) == "era locked",
		"a unit of a later era is refused")
	refuse.economy[Battle.SIDE_PLAYER]["supplies"] = 0.0
	check(String(refuse.can_train(Battle.SIDE_PLAYER, cheapest)["reason"])
		== "not enough supplies", "a unit above the bank is refused")
	refuse.economy[Battle.SIDE_PLAYER]["supplies"] = starting
	refuse.paused = true
	check(String(refuse.can_train(Battle.SIDE_PLAYER, cheapest)["reason"]) == "paused",
		"training is refused while paused")
	refuse.paused = false
	refuse.ended = true
	check(String(refuse.can_train(Battle.SIDE_PLAYER, cheapest)["reason"]) == "match over",
		"training is refused after the match ended")
	refuse.free()

	# --- the base reinforcement is a gold sink with a growing price --------------------------------
	var base_cfg: Dictionary = data.balance.get("base", {})
	var upgrade_base_cost := float(base_cfg.get("upgrade_cost_base", 90.0))
	var growth := float(base_cfg.get("upgrade_cost_growth", 1.6))
	var health_fraction := float(base_cfg.get("upgrade_health_fraction", 0.15))
	var repair_fraction := float(base_cfg.get("upgrade_repair_fraction", 2.0))
	var fort := _new_battle()
	fort.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	var first_cost := fort.base_upgrade_cost(Battle.SIDE_PLAYER)
	check(_approx(first_cost, round(upgrade_base_cost), 0.5),
		"the first reinforcement costs the data's base price",
		"%s vs %s" % [first_cost, upgrade_base_cost])
	var base: Battle.Fighter = fort.base_of(Battle.SIDE_PLAYER)
	var max0 := base.max_health
	fort.force_damage(base, 200.0, Battle.SIDE_ENEMY)
	var hp0 := base.health
	var gold_before_upgrade := fort.supplies(Battle.SIDE_PLAYER)
	check(fort.upgrade_base(Battle.SIDE_PLAYER), "the reinforcement succeeds with gold")
	check(_approx(fort.supplies(Battle.SIDE_PLAYER), gold_before_upgrade - first_cost, 0.5),
		"the reinforcement spent its price", "%s vs %s"
		% [fort.supplies(Battle.SIDE_PLAYER), gold_before_upgrade - first_cost])
	check(_approx(base.max_health, max0 * (1.0 + health_fraction), 0.5),
		"the reinforcement raised max health by the data's fraction",
		"%s vs %s" % [base.max_health, max0 * (1.0 + health_fraction)])
	var expected_hp: float = minf(base.max_health, hp0 + max0 * health_fraction * repair_fraction)
	check(_approx(base.health, expected_hp, 0.5),
		"the reinforcement repaired by the data's repair fraction, capped at the pool",
		"%s vs %s" % [base.health, expected_hp])
	check(int(fort.economy[Battle.SIDE_PLAYER]["base_upgrades"]) == 1, "the upgrade was counted")
	var second_cost := fort.base_upgrade_cost(Battle.SIDE_PLAYER)
	check(_approx(second_cost, round(upgrade_base_cost * growth), 0.5),
		"the next reinforcement costs the grown price", "%s vs %s"
		% [second_cost, upgrade_base_cost * growth])
	fort.free()

	_finish()


func _approx(a: float, b: float, tol: float = 0.001) -> bool:
	## is_equal_approx() carries no tolerance in Godot 4; the suites need one.
	return absf(a - b) <= tol


func _cheapest(data: GameData, era_index: int) -> String:
	var cheapest := ""
	var lowest := INF
	for unit_id in data.roster(era_index):
		var cost := float(data.unit(String(unit_id)).get("cost", INF))
		if cost < lowest:
			lowest = cost
			cheapest = String(unit_id)
	return cheapest


func _dearest(data: GameData, era_index: int) -> String:
	var dearest := ""
	var highest := -INF
	for unit_id in data.roster(era_index):
		var cost := float(data.unit(String(unit_id)).get("cost", -INF))
		if cost > highest:
			highest = cost
			dearest = String(unit_id)
	return dearest


func _new_battle() -> Battle:
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var battle := scene.instantiate() as Battle
	battle.setup({"seed": 31337, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	return battle


func _finish() -> void:
	print(JSON.stringify(summary("economy_rules")))
	quit(0 if failures.is_empty() else 1)
