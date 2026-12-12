extends "res://tests/test_harness.gd"

## Why is one tier easier than the tier below it (issue #5)?
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/tier_probe.gd
##
## The `difficulty` suite measures the ladder as a whole and reports the inversion; it cannot
## say which number causes it, and guessing at a value is exactly what the balance work is not
## allowed to do. This probe plays one tier three times per variant and changes one declared
## value of that tier in memory between runs - the same matches, the same seeds, one knob
## moved - so the difference in the closing state is caused by that knob and not by noise.
##
## It mutates `GameData.shared().balance` inside the process on purpose. A probe that had to
## edit the data file and re-run would measure a different match per run and could not separate
## the knobs at all. Nothing is written back: the original dictionary is restored before exit,
## and the run is headless.
##
## It is an instrument, not a gate: it prints and exits 0. The verdict it produced for
## Veteran-versus-Soldier is recorded in `game/data/balance.json` under
## `difficulty.spot_check.known_inversions`, which is where the suite reads it.

const BATTLE_SCENE := preload("res://scenes/battle.tscn")
const DT := 1.0 / 60.0
const PLAYER_INTERVAL := 0.75

## The tier under the probe, and the one the variants are compared against.
const SUBJECT := "veteran"
const SEEDS := [11, 23, 37]

var _data: GameData
var _started := false


func _process(_delta: float) -> bool:
	if not _started:
		_started = true
		_run()
	return false


func _run() -> void:
	_data = GameData.shared()
	var variants := [
		{"label": "baseline", "patch": {}},
		{"label": "no_counter", "patch": {"counter_aware": false}},
		{"label": "no_advance_early", "patch": {"era_up_supply_ratio": 1.1,
			"min_army_before_era_up": 4}},
		{"label": "no_counter_no_advance", "patch": {"counter_aware": false,
			"era_up_supply_ratio": 1.1, "min_army_before_era_up": 4}},
		{"label": "soldier_income", "patch": {"income_scale": 0.9}},
	]
	var subject: Dictionary = {}
	for tier in _data.balance["difficulty"]["tiers"]:
		if String(tier.get("id", "")) == SUBJECT:
			subject = tier
	if subject.is_empty():
		print("probe: tier %s is not in the data" % SUBJECT)
		quit(1)
		return
	var original: Dictionary = subject.duplicate()
	print("probe: %s variants, %d seeds, scripted basic player" % [SUBJECT, SEEDS.size()])
	print("  %-22s %-16s %-18s %s" % ["variant", "player base", "enemy base", "seconds"])
	_row("soldier (reference)", _sample("soldier"), SEEDS.size())
	for variant in variants:
		for key in original:
			subject[key] = original[key]
		var patch: Dictionary = variant["patch"]
		for key in patch:
			subject[key] = patch[key]
		_row(String(variant["label"]), _sample(SUBJECT), SEEDS.size())
	for key in original:
		subject[key] = original[key]
	quit(0)


func _sample(tier_id: String) -> Dictionary:
	var closing := 0.0
	var enemy := 0.0
	var enemy_max := 0.0
	var seconds := 0.0
	var victories := 0
	for seed_value in SEEDS:
		var match := _play(tier_id, int(seed_value))
		closing += float(match["player_base"])
		enemy += float(match["enemy_base"])
		enemy_max += float(match["enemy_base_max"])
		seconds += float(match["seconds"])
		if String(match["result"]) == "victory":
			victories += 1
	return {"closing": closing, "enemy": enemy, "enemy_max": enemy_max,
		"seconds": seconds, "victories": victories}


func _row(label: String, sample: Dictionary, count: int) -> void:
	## The closing base is the measure: a grind the player wins slowly and a rout the player
	## loses quickly are not comparable on a body count, but they are on how much of the
	## player's own base is left standing when the match ends.
	print("  %-22s %8.0f of 1500   %6.0f of %4.0f   %5.1f s  W%d"
		% [label, float(sample["closing"]) / float(count), float(sample["enemy"]) / float(count),
			float(sample["enemy_max"]) / float(count), float(sample["seconds"]) / float(count),
			int(sample["victories"])])


func _play(tier_id: String, seed_value: int) -> Dictionary:
	var battle := BATTLE_SCENE.instantiate() as Battle
	battle.setup({"seed": seed_value, "no_hud": true, "player_ai": false,
		"enemy_ai": true, "show_effects": false, "difficulty": tier_id})
	root.add_child(battle)
	var timer := 0.0
	var steps := 0
	var limit := float(battle.data.balance.get("match", {}).get("time_limit_seconds", 600.0)) + 30.0
	while not battle.ended and float(steps) * DT < limit:
		battle.step(DT)
		steps += 1
		timer -= DT
		if timer > 0.0:
			continue
		timer = PLAYER_INTERVAL
		if battle.ended:
			break
		if bool(battle.can_use_special(Battle.SIDE_PLAYER)["ok"]):
			battle.use_special(Battle.SIDE_PLAYER)
		if bool(battle.can_advance_era(Battle.SIDE_PLAYER)["ok"]):
			battle.advance_era(Battle.SIDE_PLAYER)
			continue
		var roster := battle.data.roster(battle.era_index(Battle.SIDE_PLAYER))
		var order := roster.duplicate()
		order.sort_custom(func(a, b) -> bool:
			return float(battle.data.unit(String(a)).get("cost", 0)) \
				> float(battle.data.unit(String(b)).get("cost", 0)))
		for unit_id in order:
			if bool(battle.can_train(Battle.SIDE_PLAYER, String(unit_id))["ok"]):
				battle.train_unit(Battle.SIDE_PLAYER, String(unit_id))
				break
	var result := {
		"result": battle.result,
		"player_base": battle.base_of(Battle.SIDE_PLAYER).health,
		"enemy_base": battle.base_of(Battle.SIDE_ENEMY).health,
		"enemy_base_max": battle.base_of(Battle.SIDE_ENEMY).max_health,
		"seconds": battle.match_time,
	}
	battle.free()
	return result
