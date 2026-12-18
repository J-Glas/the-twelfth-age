extends SceneTree

## Issue #236 probe: passive XP per second, both sides, zero combat, and the
## pause/end stops. Headless, no units are spawned for the accrual checks, so
## every XP point measured here can only have come from the passive tick.
## Run: godot --headless --path game --script res://tests/passive_xp_probe.gd

var failures: Array = []
var checks: int = 0
var started := false


func _process(_delta: float) -> bool:
	if not started:
		started = true
		_run()
	return false


func check(condition: bool, label: String, detail: String = "") -> void:
	checks += 1
	if condition:
		print("ok    ", label)
	else:
		failures.append(label if detail == "" else "%s (%s)" % [label, detail])
		print("DEFECT ", label, "  ", detail)


func new_battle(options: Dictionary = {}):
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var battle = scene.instantiate()
	var opts := {"seed": 4242, "player_ai": false, "enemy_ai": false,
		"show_effects": false}
	opts.merge(options, true)
	battle.setup(opts)
	root.add_child(battle)
	return battle


func _run() -> void:
	print("passive_xp_probe: start")
	_test_passive_zero_combat_both_sides()
	_test_ai_scale_applies()
	_test_pause_and_end_stop()
	_test_hud_ticks()
	var summary := {
		"suite": "passive_xp",
		"checks": checks,
		"failures": failures.size(),
		"failed": failures,
		"status": "PASS" if failures.is_empty() else "FAIL",
	}
	print(JSON.stringify(summary))
	quit(0 if failures.is_empty() else 1)


func _rate(battle) -> float:
	return float(battle.data.balance.get("economy", {}).get(
		"passive_experience_per_second", -1.0))


func _step_seconds(battle, seconds: float) -> void:
	var remaining := seconds
	while remaining > 0.0:
		var chunk := minf(remaining, 0.1)
		battle.step(chunk)
		remaining -= chunk


func _test_passive_zero_combat_both_sides() -> void:
	var battle = new_battle({"no_hud": true})
	var rate := _rate(battle)
	check(rate > 0.0, "PX-01 passive rate is declared in balance.json economy",
		"rate=%f" % rate)
	check(battle.units_of(0).is_empty() and battle.units_of(1).is_empty(),
		"PX-02 zero combat setup: no units on the field")
	_step_seconds(battle, 10.0)
	check(is_equal_approx(battle.experience(0), rate * 10.0),
		"PX-03 player passive XP is rate*seconds with zero combat",
		"xp=%.3f want %.3f" % [battle.experience(0), rate * 10.0])
	check(is_equal_approx(battle.experience(1), rate * 10.0),
		"PX-04 enemy passive XP is rate*seconds with zero combat (scale 1, not AI)",
		"xp=%.3f want %.3f" % [battle.experience(1), rate * 10.0])
	_step_seconds(battle, 165.0)
	for side in [0, 1]:
		check(bool(battle.can_advance_era(side)["ok"]),
			"PX-14 passive-only first era-up is reachable (side %d)" % side,
			"xp=%.3f required=%.3f" % [battle.experience(side),
				battle.era_advance_experience(side)])
	battle.free()


func _test_ai_scale_applies() -> void:
	# The selected tier's explicit experience_scale controls passive XP;
	# income_scale remains the separate supply knob (issue #236). Keep the
	# era special on cooldown so this zero-combat measurement cannot gain
	# combat XP from an AI-fired special under the current difficulty ladder.
	var battle = new_battle({"no_hud": true, "enemy_ai": true,
		"difficulty": "initiate"})
	battle.economy[Battle.SIDE_ENEMY]["special_cooldown"] = 9999.0
	var rate := _rate(battle)
	var scale := float(battle.difficulty().get("experience_scale", 1.0))
	_step_seconds(battle, 5.0)
	check(is_equal_approx(battle.experience(1), rate * scale * 5.0),
		"PX-05 AI passive XP carries the difficulty scale",
		"xp=%.3f want %.3f (rate %.3f scale %.3f)" % [
			battle.experience(1), rate * scale * 5.0, rate, scale])
	check(is_equal_approx(battle.experience(0), rate * 5.0),
		"PX-06 player passive XP is not scaled by the AI tier",
		"xp=%.3f want %.3f" % [battle.experience(0), rate * 5.0])
	battle.difficulty()["experience_scale"] = 0.5
	var before: float = battle.experience(1)
	_step_seconds(battle, 1.0)
	check(is_equal_approx(battle.experience(1) - before, rate * 0.5),
		"PX-13 explicit experience_scale wins over income_scale",
		"delta=%.3f want %.3f" % [battle.experience(1) - before, rate * 0.5])
	battle.free()


func _test_pause_and_end_stop() -> void:
	var battle = new_battle({"no_hud": true})
	_step_seconds(battle, 2.0)
	var paused_at := [battle.experience(0), battle.experience(1)]
	battle.paused = true
	_step_seconds(battle, 5.0)
	for side in [0, 1]:
		check(is_equal_approx(battle.experience(side), paused_at[side]),
			"PX-07 passive XP stops while paused (side %d)" % side,
			"xp %.3f -> %.3f" % [paused_at[side], battle.experience(side)])
	battle.paused = false
	_step_seconds(battle, 1.0)
	for side in [0, 1]:
		check(battle.experience(side) > paused_at[side],
			"PX-08 passive XP resumes after unpause (side %d)" % side,
			"xp %.3f -> %.3f" % [paused_at[side], battle.experience(side)])
	var ended_at := [battle.experience(0), battle.experience(1)]
	battle._finalize_match("victory", "base_fell")
	_step_seconds(battle, 5.0)
	for side in [0, 1]:
		check(is_equal_approx(battle.experience(side), ended_at[side]),
			"PX-09 passive XP stops when the match has ended (side %d)" % side,
			"xp %.3f -> %.3f" % [ended_at[side], battle.experience(side)])
	battle.free()


func _test_hud_ticks() -> void:
	var battle = new_battle()
	var hud = battle.hud
	check(hud != null, "PX-10 HUD exists for the tick check")
	if hud == null:
		battle.free()
		return
	hud._refresh()
	var bar_before := float(hud._xp_bar.value)
	var text_before := String(hud._era_button.text)
	_step_seconds(battle, 10.0)
	hud._refresh()
	var rate := _rate(battle)
	var want_xp := int(rate * 10.0)
	var needed := int(battle.era_advance_experience(Battle.SIDE_PLAYER))
	check(float(hud._xp_bar.value) > bar_before,
		"PX-11 HUD XP bar rises passively with zero combat",
		"bar %.2f -> %.2f" % [bar_before, float(hud._xp_bar.value)])
	check(String(hud._era_button.text) != text_before
			and String(hud._era_button.text).contains("%d/%d" % [want_xp, needed]),
		"PX-12 HUD XP readout ticks up passively (no stale display)",
		"text '%s' -> '%s', want %d/%d" % [
			text_before, String(hud._era_button.text), want_xp, needed])
	battle.free()
