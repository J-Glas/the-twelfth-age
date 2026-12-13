extends "res://tests/test_harness.gd"

## Turret harness: buying, mounting, firing, slot reuse and selling (REQ-B08, T-006).
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/turrets.gd
##
## match_sim.gd covers that a turret can be bought, stands on its own side and damages an
## approaching enemy; the probe covers a replacement purchase. This suite pins the rest of
## the mount rules: the slot stack geometry from `battlefield` in balance.json, the slot cap,
## every refusal reason, immovability, firing only inside the data's range, the slot being
## read from living turrets so a dead middle slot is reused, the 50% sell refund capped at
## the supply cap, the sell choice, and the turret bounty. Expected numbers come from
## game/data, never pinned here.

const DT := 1.0 / 60.0

var _started := false


func _process(_delta: float) -> bool:
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	var data: GameData = GameData.shared()
	var bounds: Dictionary = data.balance.get("battlefield", {})
	var economy_cfg: Dictionary = data.balance.get("economy", {})
	var cap := float(economy_cfg.get("supply_cap", 900.0))
	var max_slots := int(bounds.get("turret_max_slots", 3))
	var slot_offset := float(bounds.get("turret_slot_offset", 44.0))
	var slot_spacing := float(bounds.get("turret_slot_spacing", 28.0))
	var mount_height := float(bounds.get("turret_mount_height", 16.0))
	var mount_stack := float(bounds.get("turret_mount_stack", 72.0))
	var ground_y := float(bounds.get("ground_y", 580.0))
	var turret_radius := float(bounds.get("turret_radius", 30.0))
	var unit_radius := float(bounds.get("unit_radius", 40.0))
	var base_x := float(bounds.get("player_base_x", 120.0))
	var turret_row: Dictionary = data.turret_for_era(0)
	var turret_id := String(turret_row.get("id", ""))
	var turret_cost := float(turret_row.get("cost", -1.0))
	check(turret_id != "", "era 0 names a turret in the data", turret_id)
	if turret_id == "":
		_finish()
		return
	var turret_range := float(turret_row.get("attack_range", -1.0))
	var turret_damage := float(turret_row.get("damage", -1.0))
	var turret_attack := String(turret_row.get("attack_type", ""))

	# --- buying: gold out, turret in, standing in slot 0 on its own base ------------------------
	var battle := _new_battle()
	check(bool(battle.can_buy_turret(Battle.SIDE_PLAYER)["ok"]),
		"a turret can be bought at era 0 with the opening bank")
	var gold_before := battle.supplies(Battle.SIDE_PLAYER)
	check(battle.buy_turret(Battle.SIDE_PLAYER), "buy_turret succeeds")
	check(_approx(battle.supplies(Battle.SIDE_PLAYER), gold_before - turret_cost, 0.001),
		"buying the turret spent exactly its cost", "%s vs %s"
		% [battle.supplies(Battle.SIDE_PLAYER), gold_before - turret_cost])
	check(int(battle.economy[Battle.SIDE_PLAYER]["turrets_bought"]) == 1,
		"turrets_bought counted the purchase")
	var turrets := battle.turrets_of(Battle.SIDE_PLAYER)
	check(turrets.size() == 1, "one turret stands on the field", str(turrets.size()))
	var t0: Battle.Fighter = turrets[0]
	check(t0.kind == "turret" and t0.unit_id == turret_id,
		"the placed body is the era's turret", "%s %s" % [t0.kind, t0.unit_id])
	check(t0.slot == 0, "the first turret takes slot 0", str(t0.slot))
	check(_approx(t0.x, base_x + slot_offset, 0.01),
		"slot 0 stands at the data's mount offset from the base", "%s vs %s"
		% [t0.x, base_x + slot_offset])
	check(t0.x > battle.base_of(Battle.SIDE_PLAYER).x,
		"the turret stands on its own side of the base")
	check(t0.fire_y >= 0.0, "the turret's shot has a barrel height on its slot",
		str(t0.fire_y))
	check(not t0.movable, "a turret is not movable")
	check(t0.attack_type == turret_attack, "the turret's attack type comes from its data row")

	# --- the slots stack up the tower, and the cap refuses beyond them ---------------------------
	# Three turrets cost more than the opening bank, so the scenario tops the bank up first;
	# what is measured is the mount geometry and the slot cap, not the opening economy.
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	for slot in range(1, max_slots):
		check(battle.buy_turret(Battle.SIDE_PLAYER), "buying slot %d succeeds" % slot)
	turrets = battle.turrets_of(Battle.SIDE_PLAYER)
	check(turrets.size() == max_slots, "all slots are filled", str(turrets.size()))
	for slot in range(max_slots):
		var t: Battle.Fighter = _turret_at_slot(turrets, slot)
		check(t != null, "slot %d is occupied" % slot)
		if t == null:
			continue
		check(_approx(t.x, base_x + slot_offset - slot_spacing * float(slot), 0.01),
			"slot %d steps back toward the base by the data's spacing" % slot,
			"%s vs %s" % [t.x, base_x + slot_offset - slot_spacing * float(slot)])
	var full := battle.can_buy_turret(Battle.SIDE_PLAYER)
	check(not bool(full["ok"]) and String(full["reason"]) == "turret slots full",
		"a fourth turret is refused: the slots are full", str(full))
	battle.free()

	# --- the mount's height stacks by the data's stack value ---------------------------------------
	var stack := _new_battle()
	stack.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	for slot in range(max_slots):
		stack.buy_turret(Battle.SIDE_PLAYER)
	var stack_turrets := stack.turrets_of(Battle.SIDE_PLAYER)
	for slot in range(1, max_slots):
		var lower: Battle.Fighter = _turret_at_slot(stack_turrets, slot - 1)
		var higher: Battle.Fighter = _turret_at_slot(stack_turrets, slot)
		if lower == null or higher == null:
			continue
		var lower_y := lower.node.position.y
		var higher_y := higher.node.position.y
		check(_approx(lower_y - higher_y, mount_stack, 0.01),
			"slot %d stacks the data's stack height above slot %d" % [slot, slot - 1],
			"%s vs %s" % [lower_y - higher_y, mount_stack])
		check(_approx(higher_y, ground_y - mount_height - mount_stack * float(slot), 0.01),
			"slot %d's mount height is the data's formula" % slot, str(higher_y))
	stack.free()

	# --- a turret never moves -----------------------------------------------------------------------
	var still := _new_battle()
	still.buy_turret(Battle.SIDE_PLAYER)
	var still_t: Battle.Fighter = still.turrets_of(Battle.SIDE_PLAYER)[0]
	var still_x := still_t.x
	for i in range(120):
		still.step(DT)
	check(still_t.x == still_x, "a turret does not move when the clock runs",
		"%s vs %s" % [still_t.x, still_x])
	still.free()

	# --- firing: only inside the data's range, through a projectile ----------------------------------
	var fire := _new_battle()
	fire.buy_turret(Battle.SIDE_PLAYER)
	var gun: Battle.Fighter = fire.turrets_of(Battle.SIDE_PLAYER)[0]
	var cloth_id := _cloth_unit(data)
	var cloth_armor := String(data.unit(cloth_id)["armor_class"])
	var victim: Battle.Fighter = fire.spawn_unit_at(Battle.SIDE_ENEMY, cloth_id,
		gun.x + turret_radius + unit_radius + turret_range - 10.0)
	victim.cooldown = 99.0
	var victim_hp := victim.health
	var expected := turret_damage * data.attack_multiplier(turret_attack, cloth_armor)
	var saw_shot := false
	var elapsed := 0.0
	while elapsed < 6.0 and victim.health == victim_hp:
		fire.step(DT)
		elapsed += DT
		if not fire.projectiles.is_empty():
			saw_shot = true
	check(saw_shot, "the turret fired a projectile at a target in range")
	check(_approx(victim.health, victim_hp - expected, 0.05),
		"the turret's shot applied damage x its attack/armour multiplier",
		"%s vs %s" % [victim.health, victim_hp - expected])
	check(fire.projectiles.is_empty(), "the turret's projectile was consumed by the hit")
	check(gun.cooldown > 0.0, "firing restarted the turret's cooldown", str(gun.cooldown))
	fire.free()

	var out_of_range := _new_battle()
	out_of_range.buy_turret(Battle.SIDE_PLAYER)
	var gun2: Battle.Fighter = out_of_range.turrets_of(Battle.SIDE_PLAYER)[0]
	var far: Battle.Fighter = out_of_range.spawn_unit_at(Battle.SIDE_ENEMY, cloth_id,
		gun2.x + turret_radius + unit_radius + turret_range + 50.0)
	far.cooldown = 99.0
	var far_hp := far.health
	for i in range(120):
		out_of_range.step(DT)
	check(far.health == far_hp and out_of_range.projectiles.is_empty(),
		"a turret does not fire at a target beyond its data range")
	out_of_range.free()

	# --- a dead turret frees its slot, and the lowest free slot is reused -----------------------------
	var reuse := _new_battle()
	reuse.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	for slot in range(max_slots):
		reuse.buy_turret(Battle.SIDE_PLAYER)
	var middle: Battle.Fighter = _turret_at_slot(reuse.turrets_of(Battle.SIDE_PLAYER), 1)
	reuse.force_damage(middle, middle.health, Battle.SIDE_ENEMY)
	check(reuse.turrets_of(Battle.SIDE_PLAYER).size() == max_slots - 1,
		"a destroyed turret leaves the field at once")
	check(reuse.buy_turret(Battle.SIDE_PLAYER), "a replacement can be bought")
	var replacement: Battle.Fighter = reuse.turrets_of(Battle.SIDE_PLAYER)[max_slots - 1]
	check(replacement.slot == 1,
		"the replacement took the freed middle slot, not a slot on a survivor",
		str(replacement.slot))
	reuse.free()

	# --- selling: half the cost back, capped, highest slot of the oldest era first ---------------------
	var sell := _new_battle()
	# A modest bank: the refund measurement must stay under the supply cap, which the
	# capped-refund check below exercises on purpose.
	sell.economy[Battle.SIDE_PLAYER]["supplies"] = 500.0
	sell.buy_turret(Battle.SIDE_PLAYER)
	sell.buy_turret(Battle.SIDE_PLAYER)
	var sell_gold := sell.supplies(Battle.SIDE_PLAYER)
	check(sell.sell_turret(Battle.SIDE_PLAYER), "selling succeeds with a turret standing")
	var refund := roundf(turret_cost * 0.5)
	check(_approx(sell.supplies(Battle.SIDE_PLAYER), sell_gold + refund, 0.01),
		"selling refunds half the turret's cost", "%s vs %s"
		% [sell.supplies(Battle.SIDE_PLAYER), sell_gold + refund])
	check(sell.turrets_of(Battle.SIDE_PLAYER).size() == 1, "the turret left the field")
	var survivor: Battle.Fighter = sell.turrets_of(Battle.SIDE_PLAYER)[0]
	check(survivor.slot == 0, "the highest slot was sold first, the lowest stands on",
		str(survivor.slot))
	sell.economy[Battle.SIDE_PLAYER]["supplies"] = cap
	sell.sell_turret(Battle.SIDE_PLAYER)
	check(sell.supplies(Battle.SIDE_PLAYER) == cap,
		"the sell refund is capped at the supply cap", str(sell.supplies(Battle.SIDE_PLAYER)))
	var no_turret := sell.can_buy_turret(Battle.SIDE_PLAYER)
	check(bool(no_turret["ok"]), "with all turrets sold a new one can be bought again")
	sell.sell_turret(Battle.SIDE_PLAYER)
	check(not sell._can_sell_turret(Battle.SIDE_PLAYER)["ok"],
		"selling with no turret standing is refused")
	sell.free()

	# --- refusal reasons -----------------------------------------------------------------------------
	var broke := _new_battle()
	broke.economy[Battle.SIDE_PLAYER]["supplies"] = 0.0
	var poor := broke.can_buy_turret(Battle.SIDE_PLAYER)
	check(not bool(poor["ok"]) and String(poor["reason"]) == "not enough supplies",
		"buying without gold is refused", str(poor))
	broke.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	broke.paused = true
	check(String(broke.can_buy_turret(Battle.SIDE_PLAYER)["reason"]) == "paused",
		"buying while paused is refused")
	broke.paused = false
	broke.ended = true
	check(String(broke.can_buy_turret(Battle.SIDE_PLAYER)["reason"]) == "match over",
		"buying after the match ended is refused")
	broke.free()

	var popfull := _new_battle()
	popfull.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	var pop_cap := int(match_cfg_pop(data))
	for i in range(pop_cap):
		popfull.spawn_unit_at(Battle.SIDE_PLAYER, _cheapest(data, 0), 300.0 + float(i) * 2.0)
	check(String(popfull.can_buy_turret(Battle.SIDE_PLAYER)["reason"]) == "population full",
		"buying at the population cap is refused")
	popfull.free()

	# --- the turret bounty is a share of its cost -------------------------------------------------------
	var bounty := _new_battle()
	bounty.economy[Battle.SIDE_ENEMY]["supplies"] = 100000.0
	bounty.buy_turret(Battle.SIDE_ENEMY)
	var enemy_turret: Battle.Fighter = bounty.turrets_of(Battle.SIDE_ENEMY)[0]
	var bounty_before := bounty.supplies(Battle.SIDE_PLAYER)
	bounty.force_damage(enemy_turret, enemy_turret.health, Battle.SIDE_PLAYER)
	check(_approx(bounty.supplies(Battle.SIDE_PLAYER), bounty_before + turret_cost * 0.4, 0.01),
		"killing a turret pays 40% of its cost as bounty", "%s vs %s"
		% [bounty.supplies(Battle.SIDE_PLAYER), bounty_before + turret_cost * 0.4])
	check(int(bounty.economy[Battle.SIDE_PLAYER]["kills"]) == 1, "the turret kill was counted")
	bounty.free()

	# --- the turret on offer follows the era ------------------------------------------------------------
	var era := _new_battle()
	era.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	era.economy[Battle.SIDE_PLAYER]["experience"] = float(data.era(1).get("advance_experience", 0))
	check(String(era.turret_row(Battle.SIDE_PLAYER).get("id", "")) == turret_id,
		"era 0 offers the era 0 turret")
	era.advance_era(Battle.SIDE_PLAYER)
	var era1_turret := String(data.era(1).get("turret", ""))
	check(String(era.turret_row(Battle.SIDE_PLAYER).get("id", "")) == era1_turret,
		"after the advance the era 1 turret is on offer", era1_turret)
	check(era.buy_turret(Battle.SIDE_PLAYER), "the era 1 turret can be bought")
	var new_turret: Battle.Fighter = era.turrets_of(Battle.SIDE_PLAYER)[0]
	check(new_turret.unit_id == era1_turret, "the bought turret is the new era's",
		new_turret.unit_id)
	era.free()

	_finish()


func _approx(a: float, b: float, tol: float = 0.001) -> bool:
	## is_equal_approx() carries no tolerance in Godot 4; the suites need one.
	return absf(a - b) <= tol


func _turret_at_slot(turrets: Array, slot: int) -> Battle.Fighter:
	for t in turrets:
		if t.slot == slot:
			return t
	return null


func _cloth_unit(data: GameData) -> String:
	for row in data.unit_rows:
		if String(row.get("armor_class", "")) == "cloth":
			return String(row["id"])
	return ""


func _cheapest(data: GameData, era_index: int) -> String:
	var cheapest := ""
	var lowest := INF
	for unit_id in data.roster(era_index):
		var cost := float(data.unit(String(unit_id)).get("cost", INF))
		if cost < lowest:
			lowest = cost
			cheapest = String(unit_id)
	return cheapest


func match_cfg_pop(data: GameData) -> int:
	return int(data.balance.get("match", {}).get("population_cap", 12))


func _new_battle() -> Battle:
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var battle := scene.instantiate() as Battle
	battle.setup({"seed": 2026, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	return battle


func _finish() -> void:
	print(JSON.stringify(summary("turrets")))
	quit(0 if failures.is_empty() else 1)
