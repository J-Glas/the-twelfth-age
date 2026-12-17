extends "res://tests/test_harness.gd"

## Issue #232 acceptance checks. Run headlessly:
##   godot --headless --path game --script res://tests/issue232_feedback.gd

const BATTLE_SCENE := preload("res://scenes/battle.tscn")
const SETTINGS := "res://tests/_issue232_feedback_prefs.json"

var _started := false


func _process(_delta: float) -> bool:
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	await _check_train_cards()
	await _check_reinforce()
	await _check_card_layout()
	if FileAccess.file_exists(SETTINGS):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(SETTINGS))
	print(JSON.stringify(summary("issue232_feedback")))
	quit(0 if failures.is_empty() else 1)


func _new_battle(seed_value: int) -> Battle:
	if FileAccess.file_exists(SETTINGS):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(SETTINGS))
	var battle := (BATTLE_SCENE as PackedScene).instantiate() as Battle
	battle.setup({"seed": seed_value, "no_hud": false, "player_ai": false,
		"enemy_ai": false, "reduced_motion": true, "settings_path": SETTINGS})
	root.add_child(battle)
	battle.set_process(false)
	if battle.hud != null:
		battle.hud.set_process(false)
		battle.hud._dismiss_first_run_hint()
		battle.hud._refresh()
	return battle


func _badge(card: RosterCard, node_name: String) -> Label:
	return card.find_child(node_name, true, false) as Label


func _check_train_cards() -> void:
	var battle := _new_battle(232)
	var card: RosterCard = battle.hud.roster_cards()[0]
	var cost := float(card.cost)

	battle.economy[Battle.SIDE_PLAYER]["supplies"] = cost - 1.0
	battle.hud._refresh()
	var reason := _badge(card, "ReasonBadge")
	var price := _badge(card, "CostBadge")
	check(String(battle.can_train(Battle.SIDE_PLAYER, card.unit_id)["reason"]) == "not enough supplies",
		"232 card gold-shortfall scenario is refused by can_train")
	check(reason != null and reason.text == "-1g",
		"232 card face shows the exact missing gold", "" if reason == null else reason.text)
	check(price != null and price.get_theme_color("font_color") == Color(1.0, 0.66, 0.32),
		"232 price is highlighted only for a gold blocker")

	battle.economy[Battle.SIDE_PLAYER]["supplies"] = cost
	battle.hud._refresh()
	check(not card.button.disabled and (reason == null or not reason.visible),
		"232 card is trainable at exactly its price")

	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 10000.0
	for _index in range(battle.queue_capacity()):
		check(battle.train_unit(Battle.SIDE_PLAYER, card.unit_id), "232 queue setup accepts an order")
	battle.hud._refresh()
	check(String(battle.can_train(Battle.SIDE_PLAYER, card.unit_id)["reason"]) == "queue full",
		"232 full-queue scenario keeps can_train as the rule source")
	check(reason != null and reason.visible and reason.text == "QUEUE FULL",
		"232 full queue is named on the card face", "" if reason == null else reason.text)
	check(price != null and price.get_theme_color("font_color") == RosterCard.PRICE_COLOUR,
		"232 queue blockage does not highlight the gold price")
	battle.free()

	battle = _new_battle(233)
	card = battle.hud.roster_cards()[0]
	reason = _badge(card, "ReasonBadge")
	price = _badge(card, "CostBadge")
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 10000.0
	while battle.population(Battle.SIDE_PLAYER) < battle.population_cap() - 1:
		battle.spawn_unit_at(Battle.SIDE_PLAYER, card.unit_id, 320.0)
	check(battle.train_unit(Battle.SIDE_PLAYER, card.unit_id),
		"232 population setup counts the queued body")
	battle.hud._refresh()
	check(String(battle.can_train(Battle.SIDE_PLAYER, card.unit_id)["reason"]) == "population full",
		"232 population-full scenario includes queued units")
	check(reason != null and reason.visible and reason.text == "POP %d/%d" % [
		battle.population_cap(), battle.population_cap()],
		"232 population cap is named on the card face", "" if reason == null else reason.text)
	check(price != null and price.get_theme_color("font_color") == RosterCard.PRICE_COLOUR,
		"232 population blockage does not highlight the gold price")
	battle.free()


func _check_reinforce() -> void:
	var battle := _new_battle(234)
	var button := battle.hud.find_child("ReinforceButton", true, false) as Button
	check(button != null, "232 reinforce button is addressable")
	if button == null:
		battle.free()
		return
	check(battle.has_method("base_upgrade_preview"), "232 battle exposes exact reinforce preview values")
	var preview: Dictionary = battle.base_upgrade_preview(Battle.SIDE_PLAYER) \
		if battle.has_method("base_upgrade_preview") else {}
	var cost := float(preview.get("cost", battle.base_upgrade_cost(Battle.SIDE_PLAYER)))
	var level := int(preview.get("level", 1))
	check(button.text.contains("%dg" % int(cost)) and button.text.contains("Lv %d" % level),
		"232 reinforce label shows current cost and level", button.text)
	var tip := String(button.tooltip_text)
	check(tip.contains("%d gold" % int(cost))
		and tip.contains("+%d" % int(preview.get("max_health_gain", -1.0)))
		and tip.contains("+%d" % int(preview.get("heal", -1.0))),
		"232 reinforce tooltip states exact cost, max HP gain and heal", tip)

	var base_section: Dictionary = battle.data.balance.get("base", {})
	var repair_fraction := float(base_section.get("upgrade_repair_fraction", 2.0))
	var base = battle.base_of(Battle.SIDE_PLAYER)
	battle.data.balance["base"]["upgrade_repair_fraction"] = repair_fraction * 0.5
	base.health = base.max_health - float(preview["max_health_gain"]) * 0.25
	var altered_preview: Dictionary = battle.base_upgrade_preview(Battle.SIDE_PLAYER)
	check(is_equal_approx(float(altered_preview["heal"]),
		float(preview["max_health_gain"]) * repair_fraction * 0.5),
		"232 reinforce preview reads the canonical repair fraction")
	battle.data.balance["base"]["upgrade_repair_fraction"] = repair_fraction

	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 0.0
	battle.hud._refresh()
	var gold_before := battle.supplies(Battle.SIDE_PLAYER)
	var health_before := float(base.health)
	var max_before := float(base.max_health)
	check(button.disabled and button.text.contains("NEED %dg" % int(cost)),
		"232 unaffordable reinforce is disabled with its missing gold reason", button.text)
	battle.hud.handle_key_code(KEY_B)
	check(is_equal_approx(battle.supplies(Battle.SIDE_PLAYER), gold_before)
		and is_equal_approx(base.health, health_before) and is_equal_approx(base.max_health, max_before),
		"232 unaffordable B press changes neither gold nor HP")
	check(battle.hud._notice.text.contains("not enough supplies"),
		"232 unaffordable B press shows the battle reason", battle.hud._notice.text)

	base.health = base.max_health - 10.0
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = cost + 250.0
	battle.hud._refresh()
	preview = battle.base_upgrade_preview(Battle.SIDE_PLAYER)
	gold_before = battle.supplies(Battle.SIDE_PLAYER)
	max_before = base.max_health
	var success_health_before := float(base.health)
	check(not button.disabled, "232 affordable reinforce is enabled")
	battle.hud.handle_key_code(KEY_B)
	check(is_equal_approx(gold_before - battle.supplies(Battle.SIDE_PLAYER), cost),
		"232 successful reinforce debits exactly the labelled cost")
	check(is_equal_approx(base.max_health - max_before, float(preview["max_health_gain"])),
		"232 successful reinforce increases max HP by the preview value")
	check(is_equal_approx(base.health - success_health_before, float(preview["heal"])),
		"232 successful reinforce heals exactly the preview value")
	check(button.text.contains("%dg" % int(battle.base_upgrade_cost(Battle.SIDE_PLAYER)))
		and button.text.contains("Lv %d" % (level + 1)),
		"232 reinforce label updates after purchase", button.text)
	var popup := _floating_text(battle, "BaseUpgradePopup")
	check(popup != null and popup.text == "+%d Base HP" % int(preview["max_health_gain"]),
		"232 successful reinforce spawns the exact base HP popup",
		"" if popup == null else popup.text)
	check(_effect_count(battle, "base_upgrade") == 1,
		"232 successful reinforce spawns one base flash/ring")

	battle.economy[Battle.SIDE_PLAYER]["experience"] = battle.era_advance_experience(Battle.SIDE_PLAYER)
	check(battle.advance_era(Battle.SIDE_PLAYER), "232 reinforce scenario advances era")
	battle.hud._refresh()
	check(button.text.contains("%dg" % int(battle.base_upgrade_cost(Battle.SIDE_PLAYER)))
		and button.text.contains("Lv %d" % (level + 1)),
		"232 reinforce label matches the new era cost without changing level", button.text)
	battle.free()


func _floating_text(battle: Battle, node_name: String) -> Label:
	for entry in battle.floating:
		var node = entry.get("node")
		if is_instance_valid(node) and String(node.name) == node_name:
			return node as Label
	return null


func _effect_count(battle: Battle, kind: String) -> int:
	var count := 0
	for entry in battle.effects:
		if String(entry.get("kind", "")) == kind:
			count += 1
	return count


func _check_card_layout() -> void:
	for resolution in [Vector2i(1280, 720), Vector2i(1920, 1080)]:
		var canvas := SubViewport.new()
		canvas.size = resolution
		root.add_child(canvas)
		var battle := _new_battle(235 + resolution.x)
		battle.reparent(canvas)
		battle.economy[Battle.SIDE_PLAYER]["supplies"] = 0.0
		for _frame in range(3):
			await process_frame
		battle.hud._refresh()
		var card: RosterCard = battle.hud.roster_cards()[0]
		var reason := _badge(card, "ReasonBadge")
		var price := _badge(card, "CostBadge")
		var shortcut := _badge(card, "ShortcutKeycap")
		check(reason != null and price != null and shortcut != null,
			"232 %s card exposes separate reason, price and shortcut badges" % resolution)
		if reason != null and price != null and shortcut != null:
			var button_rect := card.button.get_global_rect()
			check(button_rect.encloses(reason.get_global_rect())
				and button_rect.encloses(price.get_global_rect())
				and button_rect.encloses(shortcut.get_global_rect()),
				"232 %s card badges stay inside the button" % resolution)
			check(not reason.get_global_rect().intersects(price.get_global_rect())
				and not reason.get_global_rect().intersects(shortcut.get_global_rect())
				and not price.get_global_rect().intersects(shortcut.get_global_rect()),
				"232 %s card badges do not overlap" % resolution,
				"reason=%s price=%s shortcut=%s" % [reason.get_global_rect(),
					price.get_global_rect(), shortcut.get_global_rect()])
		battle.free()
		canvas.free()
		await process_frame
