extends "res://tests/test_harness.gd"

## Era roster regression (issue #170, owner P0): each era offers exactly its own
## 3 trainable units and its own 3 turret choices; advancing clears the advancing
## side's old-era field units, refunds its queued old-era orders in full, leaves
## built turrets standing, and makes the new era's units trainable immediately.
## The enemy AI side runs the same rules, so both sides are driven through the
## same transitions here.
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/era_roster.gd

var _started := false
var _evidence: Dictionary = {}


func _process(_delta: float) -> bool:
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	var data: GameData = GameData.shared()
	check(data.era_count() == 3, "issue170 three eras are declared", str(data.era_count()))
	for era in range(data.era_count()):
		var era_row: Dictionary = data.era(era)
		var declared_units: Array = (era_row.get("units", []) as Array).duplicate()
		var roster: Array = data.roster(era)
		declared_units.sort()
		var roster_sorted: Array = roster.duplicate()
		roster_sorted.sort()
		check(roster.size() == 3 and roster_sorted == declared_units,
			"issue170 era %d roster is exactly its 3 declared units" % era,
			str(roster))
		var declared_turrets: Array = (era_row.get("turrets", []) as Array).duplicate()
		var choices: Array = data.turrets_for_era(era)
		var choice_ids: Array = _ids_of(choices)
		declared_turrets.sort()
		var choice_sorted: Array = choice_ids.duplicate()
		choice_sorted.sort()
		check(choices.size() == 3 and choice_sorted == declared_turrets,
			"issue170 era %d offers exactly its 3 declared turret choices" % era,
			str(choice_ids))
		for row in choices:
			check(int((row as Dictionary).get("era_index", -1)) == era,
				"issue170 era %d choice %s belongs to this era" % [era, String((row as Dictionary).get("id", ""))])
		# Turret-default contract: turret_for_era resolves the id named by the
		# era's `turret` field (one of the exactly-three `turrets`), never list
		# position - Q/AI/default purchases all read through it.
		var default_turret: Dictionary = data.turret_for_era(era)
		check(String(default_turret.get("id", "")) == String(era_row.get("turret", ""))
			and declared_turrets.has(String(era_row.get("turret", ""))) and declared_turrets.size() == 3,
			"issue170 era %d default turret is the named `turret` among its 3 choices" % era,
			str(default_turret.get("id", "")))
		var locked_text := RosterCard.explain_reason("era locked").to_lower()
		check(locked_text.contains("earlier") and locked_text.contains("later")
			and locked_text.contains("current era"),
			"issue170 era-locked copy covers earlier- and later-era units", locked_text)

	var battle := _new_battle()
	if battle == null or battle.hud == null:
		check(false, "issue170 a battle with HUD can be built for the roster bar")
		_finish()
		return
	var player := Battle.SIDE_PLAYER
	var enemy := Battle.SIDE_ENEMY
	for side in [player, enemy]:
		battle.economy[side]["supplies"] = 100000.0
		battle.economy[side]["experience"] = 100000.0

	_assert_era_state(battle, 0)

	# A built turret of a non-default choice, bought in era 0: it must still be
	# standing after both advances, with its era 0 identity, while the selection
	# offered afterwards is the new era's.
	var talon := _era_turret_id(battle, 0, 1)
	check(battle.buy_turret(player, talon), "issue170 the era 0 second turret choice can be bought", talon)
	check(_has_turret(battle, player, talon), "issue170 the bought era 0 turret stands", talon)

	# The hotkey path: key 1 trains the first card of the current bar.
	var queued_before: int = battle.queue_of(player).size()
	check(battle.hud.handle_key_code(KEY_1), "issue170 key 1 is handled by the HUD bar")
	check(battle.queue_of(player).size() == queued_before + 1,
		"issue170 key 1 queued the first card of era 0")
	battle.complete_builds(player)
	check(_field_has_era(battle, player, 0), "issue170 the key-1 unit reached the field in era 0")

	for from_era in range(2):
		_run_transition(battle, from_era)
		_assert_era_state(battle, from_era + 1)
		# Built in era 0, still standing at every later era.
		check(_has_turret(battle, player, talon),
			"issue170 the era 0 turret stays standing after advancing to era %d" % (from_era + 1), talon)
		# An old era's turret can no longer be bought.
		var old_buy: Dictionary = battle.can_buy_turret(player, talon)
		check(not bool(old_buy["ok"]) and String(old_buy["reason"]) == "turret not in this era",
			"issue170 the previous era's turret is refused at era %d" % (from_era + 1), str(old_buy))
		check(not battle.buy_turret(player, talon),
			"issue170 buying the previous era's turret fails at era %d" % (from_era + 1))
		# New units train immediately after the advance, both sides.
		for side in [player, enemy]:
			var fresh: String = String(battle.data.roster(from_era + 1)[0])
			battle.economy[side]["supplies"] = 100000.0
			check(battle.train_unit(side, fresh),
				"issue170 side %d trains a new era %d unit right after advancing" % [side, from_era + 1], fresh)
			battle.complete_builds(side)
			check(_field_has_unit(battle, side, fresh),
				"issue170 side %d fielded the new unit at era %d" % [side, from_era + 1], fresh)

	# The final era has nowhere to advance to.
	var final_check: Dictionary = battle.can_advance_era(player)
	check(not bool(final_check["ok"]) and String(final_check["reason"]) == "final era",
		"issue170 the final era refuses to advance", str(final_check))
	check(not battle.advance_era(player), "issue170 advancing past the final era fails")
	_finish()


func _run_transition(battle: Battle, from_era: int) -> void:
	## Both sides carry an era-`from_era` body on the field and an era-`from_era`
	## order in the queue; each advance must clear and refund its own side only.
	var player := Battle.SIDE_PLAYER
	var enemy := Battle.SIDE_ENEMY
	var era_row: Dictionary = battle.data.era(from_era)
	var field_units: Array = era_row.get("units", [])
	var queue_unit := String(field_units[1])
	for side in [player, enemy]:
		check(battle.era_index(side) == from_era,
			"issue170 side %d is at era %d before the transition" % [side, from_era])
		battle.spawn_unit_at(side, String(field_units[0]), 900.0 if side == player else 1660.0)
		battle.economy[side]["supplies"] = 100000.0
		check(battle.train_unit(side, queue_unit),
			"issue170 side %d queues an era %d order before advancing" % [side, from_era], queue_unit)
	var queued_cost := float(battle.data.unit(queue_unit).get("cost", 0.0))

	check(battle.advance_era(player), "issue170 the player advances from era %d" % from_era)
	_assert_cleared_and_refunded(battle, player, from_era, queued_cost)
	check(_field_has_era(battle, enemy, from_era),
		"issue170 the player's advance leaves the enemy's current-era unit standing")
	check(battle.queue_of(enemy).size() == 1,
		"issue170 the player's advance leaves the enemy queue intact")

	check(battle.advance_era(enemy), "issue170 the enemy advances from era %d" % from_era)
	_assert_cleared_and_refunded(battle, enemy, from_era, queued_cost)


func _assert_cleared_and_refunded(battle: Battle, side: int, from_era: int, queued_cost: float) -> void:
	var new_era: int = battle.era_index(side)
	check(new_era == from_era + 1, "issue170 side %d reached era %d" % [side, new_era])
	check(not _field_has_era(battle, side, from_era),
		"issue170 side %d has no era %d unit left on the field" % [side, from_era],
		str(_field_unit_ids(battle, side)))
	for unit in battle.units_of(side):
		check(int(battle.data.unit(unit.unit_id).get("era_index", -1)) == new_era,
			"issue170 side %d field unit %s belongs to the new era" % [side, unit.unit_id])
	check(battle.queue_of(side).is_empty(),
		"issue170 side %d queue is empty after advancing" % side,
		str(battle.queue_of(side)))
	check(is_equal_approx(battle.supplies(side), 100000.0),
		"issue170 side %d was refunded the queued era %d order in full" % [side, from_era],
		"cost %f, supplies %f" % [queued_cost, battle.supplies(side)])


func _assert_era_state(battle: Battle, era: int) -> void:
	## The whole purchasable set at `era`, through the battle rules and the real bar:
	## the era's 3 units trainable (and the other 6 refused as era locked), its 3
	## turret choices buyable (and no other era's), 3 HUD cards on keys 1-3, 3 turret
	## choice buttons.
	var data: GameData = battle.data
	var roster: Array = data.roster(era)
	for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
		battle.economy[side]["supplies"] = 100000.0
		battle.economy[side]["experience"] = 100000.0
		for row in data.unit_rows:
			var unit_id := String(row.get("id", ""))
			var verdict: Dictionary = battle.can_train(side, unit_id)
			if roster.has(unit_id):
				check(bool(verdict["ok"]),
					"issue170 era %d side %d can train %s" % [era, side, unit_id], str(verdict))
			else:
				check(not bool(verdict["ok"]) and String(verdict["reason"]) == "era locked",
					"issue170 era %d side %d cannot train %s" % [era, side, unit_id], str(verdict))
		var choices: Array = battle.data.turrets_for_era(battle.era_index(side))
		check(choices.size() == 3,
			"issue170 era %d side %d is offered 3 turret choices" % [era, side], str(choices.size()))
		for row in choices:
			var turret_id := String((row as Dictionary).get("id", ""))
			var verdict2: Dictionary = battle.can_buy_turret(side, turret_id)
			check(bool(verdict2["ok"]),
				"issue170 era %d side %d can buy turret %s" % [era, side, turret_id], str(verdict2))
		for other in range(data.era_count()):
			if other == era:
				continue
			for row in data.turrets_for_era(other):
				var foreign := String((row as Dictionary).get("id", ""))
				check(not bool(battle.can_buy_turret(side, foreign)["ok"]),
					"issue170 era %d side %d is not offered era %d turret %s" % [era, side, other, foreign])

	battle.hud._refresh()
	var cards: Array = battle.hud.roster_cards()
	check(cards.size() == 3, "issue170 era %d HUD bar shows exactly 3 unit cards" % era,
		str(cards.size()))
	var card_ids: Array = []
	var shortcuts: Array = []
	for card in cards:
		card_ids.append(String(card.unit_id))
		shortcuts.append(String(card.shortcut))
	var cards_sorted: Array = card_ids.duplicate()
	cards_sorted.sort()
	var roster_sorted: Array = roster.duplicate()
	roster_sorted.sort()
	check(cards_sorted == roster_sorted,
		"issue170 era %d HUD cards are the era's units" % era, str(card_ids))
	check(shortcuts == ["1", "2", "3"],
		"issue170 era %d HUD cards answer to keys 1-3" % era, str(shortcuts))
	var buttons: Array = battle.hud.turret_choice_buttons()
	check(buttons.size() == 3, "issue170 era %d HUD shows exactly 3 turret choice buttons" % era,
		str(buttons.size()))
	var button_ids: Array = []
	for button in buttons:
		button_ids.append(String((button as Button).get_meta("turret_id", "")))
	check(button_ids == _ids_of(battle.data.turrets_for_era(battle.era_index(Battle.SIDE_PLAYER))),
		"issue170 era %d HUD turret buttons are the era's choices" % era, str(button_ids))
	_evidence["era_%d" % era] = {
		"units": card_ids,
		"shortcuts": shortcuts,
		"turrets": button_ids,
	}


func _finish() -> void:
	var summary := {
		"suite": "era_roster",
		"checks": checks,
		"failures": failures.size(),
		"failed": failures,
		"status": "PASS" if failures.is_empty() else "FAIL",
		"evidence": _evidence,
	}
	print(JSON.stringify(summary))
	quit(0 if failures.is_empty() else 1)


# --- helpers ----------------------------------------------------------------------------

func _new_battle() -> Battle:
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var battle := scene.instantiate() as Battle
	battle.setup({"seed": 170, "no_hud": false, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	return battle


func _ids_of(rows: Array) -> Array:
	var ids: Array = []
	for row in rows:
		ids.append(String((row as Dictionary).get("id", "")))
	return ids


func _era_turret_id(battle: Battle, era: int, index: int) -> String:
	var choices: Array = battle.data.turrets_for_era(era)
	if index < 0 or index >= choices.size():
		return ""
	return String((choices[index] as Dictionary).get("id", ""))


func _has_turret(battle: Battle, side: int, turret_id: String) -> bool:
	for turret in battle.turrets_of(side):
		if turret.unit_id == turret_id:
			return true
	return false


func _field_has_era(battle: Battle, side: int, era: int) -> bool:
	for unit in battle.units_of(side):
		if int(battle.data.unit(unit.unit_id).get("era_index", -1)) == era:
			return true
	return false


func _field_has_unit(battle: Battle, side: int, unit_id: String) -> bool:
	for unit in battle.units_of(side):
		if unit.unit_id == unit_id:
			return true
	return false


func _field_unit_ids(battle: Battle, side: int) -> Array:
	var ids: Array = []
	for unit in battle.units_of(side):
		ids.append(unit.unit_id)
	return ids
