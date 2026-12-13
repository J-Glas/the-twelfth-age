extends "res://tests/test_harness.gd"

## Era-advance harness: the ladder climb itself (REQ-B05, REQ-B06, docs/factory/
## BETA_DECISIONS.md "XP only for Era Advance; Gold only for units and turrets").
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/era_advance.gd
##
## match_sim.gd covers that an advance succeeds with experience and is refused without it;
## this suite covers the rest of the rule: the price is experience and nothing else, the
## base pool follows the era row, the heal-on-advance fraction is the data's (and is 0), the
## roster, the turret and the special all follow the new era, the final era refuses, and
## pause/end refuse. It drives the real `Battle` through `setup()` and `advance_era()`.

const DT := 1.0 / 60.0

var _started := false


func _process(_delta: float) -> bool:
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	var data: GameData = GameData.shared()
	var eras: Array = data.eras
	check(eras.size() >= 2, "the ladder has at least two eras to climb", str(eras.size()))
	if eras.size() < 2:
		_finish()
		return

	var era0: Dictionary = data.era(0)
	var era1: Dictionary = data.era(1)
	var era2: Dictionary = data.era(2) if eras.size() > 2 else {}
	var xp_for_era1 := float(era1.get("advance_experience", -1.0))
	var xp_for_era2 := float(era2.get("advance_experience", -1.0)) if not era2.is_empty() else -1.0

	# --- the price is experience, and the query answers from data -------------------------
	var battle := _new_battle()
	check(battle.era_index(Battle.SIDE_PLAYER) == 0, "a fresh match starts at era 0",
		str(battle.era_index(Battle.SIDE_PLAYER)))
	check(_approx(battle.era_advance_experience(Battle.SIDE_PLAYER), xp_for_era1),
		"the next era's price is the advance_experience of the era row",
		"%s vs %s" % [battle.era_advance_experience(Battle.SIDE_PLAYER), xp_for_era1])
	var denied := battle.can_advance_era(Battle.SIDE_PLAYER)
	check(not bool(denied["ok"]) and String(denied["reason"]) == "not enough experience",
		"the advance is refused without experience", str(denied))

	# --- one point short of the price is still refused -----------------------------------
	battle.economy[Battle.SIDE_PLAYER]["experience"] = xp_for_era1 - 1.0
	check(not bool(battle.can_advance_era(Battle.SIDE_PLAYER)["ok"]),
		"one experience point short of the price is refused",
		"%s of %s" % [battle.experience(Battle.SIDE_PLAYER), xp_for_era1])

	# --- gold is not consulted: an empty bank still climbs -------------------------------
	battle.economy[Battle.SIDE_PLAYER]["experience"] = xp_for_era1
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 0.0
	var supplies_before := battle.supplies(Battle.SIDE_PLAYER)
	var advances: Array = []
	battle.era_advanced.connect(func(side: int, era_index: int) -> void:
		advances.append([side, era_index]))
	check(battle.advance_era(Battle.SIDE_PLAYER), "the advance succeeds on experience alone")
	check(battle.era_index(Battle.SIDE_PLAYER) == 1, "the era index climbed to 1",
		str(battle.era_index(Battle.SIDE_PLAYER)))
	check(battle.supplies(Battle.SIDE_PLAYER) == supplies_before,
		"the advance did not spend a coin of gold",
		"%s -> %s" % [supplies_before, battle.supplies(Battle.SIDE_PLAYER)])
	check(battle.experience(Battle.SIDE_PLAYER) == xp_for_era1,
		"the advance did not consume the experience either",
		str(battle.experience(Battle.SIDE_PLAYER)))
	check(advances.size() == 1 and int(advances[0][0]) == Battle.SIDE_PLAYER
		and int(advances[0][1]) == 1,
		"the era_advanced signal fired once with side and new era",
		str(advances))

	battle.free()

	# --- the base pool follows the era row, and the heal share is the data's --------------
	var pool := _new_battle()
	var base: Battle.Fighter = pool.base_of(Battle.SIDE_PLAYER)
	var era0_max := float(era0.get("base_health", -1.0))
	var new_max := float(era1.get("base_health", -1.0))
	var heal_fraction := float(data.balance.get("base", {}).get("era_advance_heal_fraction", 1.0))
	check(_approx(base.max_health, era0_max),
		"the fresh base pool is the era 0 base_health", "%s vs %s" % [base.max_health, era0_max])
	# Damage the base BEFORE the advance: what an advance restores is a share of the
	# missing health at the moment it climbs.
	battle_damage(pool, 500.0)
	var health_before_advance := base.health
	pool.economy[Battle.SIDE_PLAYER]["experience"] = xp_for_era1
	check(pool.advance_era(Battle.SIDE_PLAYER), "the advance succeeds on the damaged base")
	var expected_health: float = minf(new_max, health_before_advance
		+ maxf(0.0, new_max - health_before_advance) * heal_fraction)
	check(_approx(base.max_health, new_max),
		"the era advance raised the base pool to the new era's base_health",
		"%s vs %s" % [base.max_health, new_max])
	check(_approx(base.health, expected_health),
		"the advance restored exactly the data's heal fraction of the missing health",
		"%s, expected %s (heal fraction %s)" % [base.health, expected_health, heal_fraction])
	pool.free()

	# --- the roster, the turret and the special follow the new era ------------------------
	var follow := _new_battle()
	follow.economy[Battle.SIDE_PLAYER]["supplies"] = 10000.0
	var locked_id := String(era1.get("units", [""])[0])
	var locked := follow.can_train(Battle.SIDE_PLAYER, locked_id)
	check(not bool(locked["ok"]) and String(locked["reason"]) == "era locked",
		"an era 1 unit is refused before the advance", str(locked))
	check(String(follow.turret_row(Battle.SIDE_PLAYER).get("id", ""))
		== String(era0.get("turret", "")),
		"the turret on offer is the current era's",
		str(follow.turret_row(Battle.SIDE_PLAYER).get("id", "")))
	check(String(follow.special_of(Battle.SIDE_PLAYER).get("id", ""))
		== String(era0.get("special", "")),
		"the special is the current era's", str(follow.special_of(Battle.SIDE_PLAYER).get("id", "")))
	follow.economy[Battle.SIDE_PLAYER]["experience"] = xp_for_era1
	check(follow.advance_era(Battle.SIDE_PLAYER), "the advance succeeds in the follow match")
	var unlocked := follow.can_train(Battle.SIDE_PLAYER, locked_id)
	check(bool(unlocked["ok"]), "the era 1 unit is trainable after the advance", str(unlocked))
	check(String(follow.turret_row(Battle.SIDE_PLAYER).get("id", ""))
		== String(era1.get("turret", "")),
		"the turret on offer follows the new era",
		str(follow.turret_row(Battle.SIDE_PLAYER).get("id", "")))
	check(String(follow.special_of(Battle.SIDE_PLAYER).get("id", ""))
		== String(era1.get("special", "")),
		"the special follows the new era", str(follow.special_of(Battle.SIDE_PLAYER).get("id", "")))
	follow.free()

	# --- the new era's trickle is the data's rate ------------------------------------------
	var trickle := _new_battle()
	trickle.economy[Battle.SIDE_PLAYER]["experience"] = xp_for_era1
	trickle.advance_era(Battle.SIDE_PLAYER)
	var supplies_at_start := trickle.supplies(Battle.SIDE_PLAYER)
	for i in range(120):
		trickle.step(DT)
	var delta := trickle.supplies(Battle.SIDE_PLAYER) - supplies_at_start
	var era1_rate := float(era1.get("supply_per_second", -1.0))
	check(absf(delta - era1_rate * 2.0) < 0.05,
		"after the advance the trickle runs at the new era's supply_per_second",
		"%.4f over 2 s, expected %.4f" % [delta, era1_rate * 2.0])
	trickle.free()

	# --- the special is bought with gold and goes on cooldown ------------------------------
	var special := _new_battle()
	special.economy[Battle.SIDE_PLAYER]["supplies"] = 10000.0
	var special_row := special.special_of(Battle.SIDE_PLAYER)
	var special_cost := float(special_row.get("cost", 0.0))
	var special_cd := float(special_row.get("cooldown", 0.0))
	check(bool(special.can_use_special(Battle.SIDE_PLAYER)["ok"]),
		"the era 0 special is usable with enough gold")
	var gold_before := special.supplies(Battle.SIDE_PLAYER)
	check(special.use_special(Battle.SIDE_PLAYER), "the special fires")
	check(_approx(special.supplies(Battle.SIDE_PLAYER), gold_before - special_cost),
		"firing the special spent its gold cost", "%s vs %s"
		% [special.supplies(Battle.SIDE_PLAYER), gold_before - special_cost])
	check(_approx(float(special.economy[Battle.SIDE_PLAYER]["special_cooldown"]),
		special_cd), "firing the special set its cooldown from data", str(special_cd))
	check(int(special.economy[Battle.SIDE_PLAYER]["specials_fired"]) == 1,
		"the special was counted as fired")
	var again := special.can_use_special(Battle.SIDE_PLAYER)
	check(not bool(again["ok"]) and String(again["reason"]) == "recharging",
		"a second fire is refused while recharging", str(again))
	special.free()

	# --- the full climb and the final era ---------------------------------------------------
	var climb := _new_battle()
	climb.economy[Battle.SIDE_PLAYER]["experience"] = xp_for_era1
	check(climb.advance_era(Battle.SIDE_PLAYER), "the climb reaches era 1")
	if not era2.is_empty():
		check(not climb.advance_era(Battle.SIDE_PLAYER),
			"the first threshold cannot buy a second advance")
		check(climb.experience(Battle.SIDE_PLAYER) == xp_for_era1,
			"a refused repeat preserves cumulative XP")
		climb.economy[Battle.SIDE_PLAYER]["experience"] = xp_for_era2
		check(climb.advance_era(Battle.SIDE_PLAYER), "the climb reaches era 2")
		check(climb.era_index(Battle.SIDE_PLAYER) == 2, "the era index is 2",
			str(climb.era_index(Battle.SIDE_PLAYER)))
		check(climb.experience(Battle.SIDE_PLAYER) == xp_for_era2,
			"the final advance preserves cumulative XP")
		var final := climb.can_advance_era(Battle.SIDE_PLAYER)
		check(not bool(final["ok"]) and String(final["reason"]) == "final era",
			"the final era refuses another advance", str(final))
		check(climb.era_advance_experience(Battle.SIDE_PLAYER) == -1.0,
			"the final era reports no price (-1)",
			str(climb.era_advance_experience(Battle.SIDE_PLAYER)))
		check(not climb.advance_era(Battle.SIDE_PLAYER),
			"advance_era returns false at the final era")

	climb.free()

	# --- pause and end refuse (checked before the final-era reason, on a fresh match) ------
	var gated := _new_battle()
	gated.economy[Battle.SIDE_PLAYER]["experience"] = xp_for_era1
	gated.paused = true
	var while_paused := gated.can_advance_era(Battle.SIDE_PLAYER)
	check(not bool(while_paused["ok"]) and String(while_paused["reason"]) == "paused",
		"a paused match refuses the advance", str(while_paused))
	check(not gated.advance_era(Battle.SIDE_PLAYER), "advance_era returns false while paused")
	gated.paused = false
	gated.ended = true
	var while_over := gated.can_advance_era(Battle.SIDE_PLAYER)
	check(not bool(while_over["ok"]) and String(while_over["reason"]) == "match over",
		"an ended match refuses the advance", str(while_over))
	gated.free()

	_finish()


func _approx(a: float, b: float, tol: float = 0.001) -> bool:
	## is_equal_approx() carries no tolerance in Godot 4; the suites need one.
	return absf(a - b) <= tol


func battle_damage(battle: Battle, amount: float) -> void:
	## Bring the player base down by `amount` through the real damage path.
	var base: Battle.Fighter = battle.base_of(Battle.SIDE_PLAYER)
	battle.force_damage(base, amount, Battle.SIDE_ENEMY)


func _new_battle() -> Battle:
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var battle := scene.instantiate() as Battle
	battle.setup({"seed": 4242, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	return battle


func _finish() -> void:
	print(JSON.stringify(summary("era_advance")))
	quit(0 if failures.is_empty() else 1)
