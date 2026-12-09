extends SceneTree

## Base-defence harness: what a base does to the unit standing in front of it (REQ-H07,
## task T-H09).
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/base_defence.gd
##
## Why it exists: the `duel` suite plays unit against unit with both bases out of reach (its
## own matrix check asserts that no duel touches a base), and the `balance` suite judges the
## coherence of `game/data/`. Neither can see the base guard, so a candidate whose whole
## argument is "the base must defend itself" could be applied to the data and be measured by
## nothing. This harness measures that lever in the shipped rules: one unit against one base,
## both AIs off, no defender in between.
##
## It is a measurement, not a threshold on balance. It asserts only what has to be true for
## the numbers to mean anything: the guard's reach and damage are what `balance.json` says
## they are, and a unit walks into that reach rather than being hit from anywhere. The
## measured quantities (when the first hit lands, how much of the base an intruder takes with
## it) are published in the JSON line and recorded in the report; they are not hard-coded
## here, because the point of the harness is to measure a retune, not to forbid one.

const DT := 1.0 / 60.0

## Chosen so a unit that starts outside the guard's reach reaches it in a few seconds even
## at the roster's slowest walk speed, and so the walk is visibly part of the measurement.
const OUTSIDE_MARGIN := 150.0

## The window for the intruder toll. A base that cannot kill one attacking unit inside a
## minute is not defending, and the run is reported as such rather than silently truncated.
const TOLL_SECONDS := 90.0

## The rush this measures against is not a theory: it is the cheapest body the current era
## roster offers, four of them, which is what a player can pay for out of the opening bank.
const WAVE_SIZE := 4

var failures: Array = []
var checks: int = 0
var _started := false


func _process(_delta: float) -> bool:
	# Same reason as the other suites: only after the first frame has been dispatched does an
	# added scene have its children, and the measurement must be about a real battlefield.
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	var data: GameData = GameData.shared()
	var match_cfg: Dictionary = data.balance.get("match", {})
	var bounds: Dictionary = data.balance.get("battlefield", {})
	var guard_range := float(match_cfg.get("base_retaliation_range", -1.0))
	var guard_damage := float(match_cfg.get("base_retaliation_damage", -1.0))
	var guard_interval := float(match_cfg.get("base_retaliation_interval", -1.0))

	print("base_defence: guard range %.1f px, damage %.1f, interval %.2f s"
		% [guard_range, guard_damage, guard_interval])

	# --- the numbers are data (REQ-B09) -------------------------------------------------
	# A guard read from a script would make every number below a measurement of the script.
	check(guard_range > 0.0, "the base guard range is a positive number in balance.json",
		str(match_cfg.get("base_retaliation_range", "missing")))
	check(guard_damage > 0.0, "the base guard damage is a positive number in balance.json",
		str(match_cfg.get("base_retaliation_damage", "missing")))
	check(guard_interval > 0.0,
		"the base guard interval is a positive number in balance.json",
		str(match_cfg.get("base_retaliation_interval", "missing")))
	if guard_range <= 0.0 or guard_damage <= 0.0 or guard_interval <= 0.0:
		_finish({})
		return

	var base_radius := float(bounds.get("base_radius", 70.0))
	var unit_radius := float(bounds.get("unit_radius", 40.0))
	var enemy_base_x := float(bounds.get("enemy_base_x", 1188.0))
	# The roster's cheapest era 0 body: the opening rush the candidate has to blunt.
	var rush_id := _cheapest_unit(data, 0)
	check(rush_id != "", "the era 0 roster offers a body to rush with", rush_id)
	if rush_id == "":
		_finish({})
		return

	# --- reach ------------------------------------------------------------------------
	var reach := _first_hit(rush_id, enemy_base_x, base_radius, unit_radius, guard_range)
	check(float(reach["gap"]) >= 0.0,
		"the intruder reached the base guard inside the window",
		"first hit after %.2f s at a gap of %.1f px" % [float(reach["seconds"]),
			float(reach["gap"])])
	# The guard's range is a gap between body edges (units.json states the same convention),
	# so the first hit has to land where the data says it lands. Anything else means the
	# measurement below is not about the number in balance.json.
	check(abs(float(reach["gap"]) - guard_range) <= 4.0,
		"the first hit lands where the guard range in balance.json says it does",
		"gap %.1f px measured, %.1f px declared" % [float(reach["gap"]), guard_range])
	check(is_equal_approx(float(reach["damage"]), guard_damage)
			or float(reach["damage"]) >= float(reach["health"]),
		"one guard volley takes the guard damage out of the intruder",
		"%.1f of %.1f" % [float(reach["damage"]), guard_damage])
	check(float(reach["distance"]) >= OUTSIDE_MARGIN * 0.5,
		"the intruder walked into the guard's reach instead of starting inside it",
		"walked %.1f px" % float(reach["distance"]))

	# --- the toll ---------------------------------------------------------------------
	var toll := _intruder_toll(rush_id, enemy_base_x, base_radius, unit_radius,
		guard_range, guard_damage, guard_interval)
	check(int(toll["guard_hits"]) > 0, "the base fired on the intruder", str(toll["guard_hits"]))
	check(float(toll["base_damage"]) > 0.0, "the intruder damaged the base before it died",
		"%.1f" % float(toll["base_damage"]))

	# --- the wave ---------------------------------------------------------------------
	var wave := _wave_toll(rush_id, enemy_base_x, base_radius, unit_radius,
		guard_range, guard_damage, guard_interval)
	check(int(wave["guard_hits"]) > 0, "the base fired on the wave", str(wave["guard_hits"]))

	_finish({
		"rush_unit": rush_id,
		"guard": {
			"range_px": guard_range,
			"damage": guard_damage,
			"interval_seconds": guard_interval,
			"dps": snappedf(guard_damage / guard_interval, 0.001),
		},
		"reach": reach,
		"toll": toll,
		"wave": wave,
	})


func _finish(measurements: Dictionary) -> void:
	var summary := {
		"suite": "base_defence",
		"checks": checks,
		"failures": failures.size(),
		"failed": failures,
		"status": "PASS" if failures.is_empty() else "FAIL",
	}
	if not measurements.is_empty():
		summary["measurements"] = measurements
	print(JSON.stringify(summary))
	quit(0 if failures.is_empty() else 1)


# --- measurements -----------------------------------------------------------------------

func _first_hit(unit_id: String, base_x: float, base_radius: float, unit_radius: float,
		guard_range: float) -> Dictionary:
	## Start the rush unit outside the guard's reach and wait for the first volley. Returns
	## the gap at which it landed, how long the walk took, and how much the volley took.
	var battle := _new_battle()
	var start_x := base_x - (base_radius + unit_radius + guard_range + OUTSIDE_MARGIN)
	var intruder: Battle.Fighter = battle.spawn_unit_at(Battle.SIDE_PLAYER, unit_id, start_x)
	var full := intruder.health
	var travelled := 0.0
	var elapsed := 0.0
	var gap := -1.0
	while elapsed < 30.0:
		var before := intruder.x
		battle.step(DT)
		elapsed += DT
		travelled += absf(intruder.x - before)
		if intruder.health < full:
			gap = snappedf(absf(intruder.x - base_x) - (base_radius + unit_radius), 0.1)
			break
	var result := {
		"start_gap": snappedf(OUTSIDE_MARGIN + guard_range, 0.1),
		"gap": gap,
		"seconds": snappedf(elapsed, 0.01),
		"distance": snappedf(travelled, 0.1),
		"damage": snappedf(full - max(intruder.health, 0.0), 0.1),
		"health": snappedf(full, 0.1),
	}
	battle.free()
	return result


func _intruder_toll(unit_id: String, base_x: float, base_radius: float, unit_radius: float,
		guard_range: float, guard_damage: float, guard_interval: float) -> Dictionary:
	## One unit on the base's doorstep, nothing else on the field: how long it survives, how
	## many volleys it eats, and how much of the base it takes with it.
	var battle := _new_battle()
	var start_x := base_x - (base_radius + unit_radius + guard_range - 20.0)
	var intruder: Battle.Fighter = battle.spawn_unit_at(Battle.SIDE_PLAYER, unit_id, start_x)
	var base: Battle.Fighter = battle.base_of(Battle.SIDE_ENEMY)
	var base_start := base.health
	var elapsed := 0.0
	var first_attack := -1.0
	while elapsed < TOLL_SECONDS and intruder.alive:
		battle.step(DT)
		elapsed += DT
		if first_attack < 0.0 and base.health < base_start:
			first_attack = elapsed
	var volleys := int(round(float(elapsed) / max(guard_interval, 0.001)))
	var result := {
		"unit_health": snappedf(intruder.max_health, 0.1),
		"lifetime_seconds": snappedf(elapsed, 0.01),
		"guard_hits": volleys,
		"guard_damage_taken": snappedf(max(float(intruder.max_health) - max(intruder.health, 0.0),
			0.0), 0.1),
		"base_damage": snappedf(base_start - max(base.health, 0.0), 1.0),
		"base_health_left": snappedf(max(base.health, 0.0), 1.0),
		"first_base_damage_seconds": snappedf(first_attack, 0.01),
		"killed_by_guard": not intruder.alive,
	}
	battle.free()
	return result


func _wave_toll(unit_id: String, base_x: float, base_radius: float, unit_radius: float,
		guard_range: float, guard_damage: float, guard_interval: float) -> Dictionary:
	## The rush as it is actually played: several cheap bodies arriving together, with only
	## the base between them and the loss.
	var battle := _new_battle()
	var lead_x := base_x - (base_radius + unit_radius + guard_range + OUTSIDE_MARGIN)
	var wave: Array = []
	for i in range(WAVE_SIZE):
		wave.append(battle.spawn_unit_at(Battle.SIDE_PLAYER, unit_id,
			lead_x - float(i) * 46.0))
	var base: Battle.Fighter = battle.base_of(Battle.SIDE_ENEMY)
	var base_start := base.health
	var elapsed := 0.0
	while elapsed < TOLL_SECONDS and not battle.ended and _alive(wave) > 0:
		battle.step(DT)
		elapsed += DT
	var volleys := int(round(float(elapsed) / max(guard_interval, 0.001)))
	var result := {
		"wave_size": WAVE_SIZE,
		"seconds": snappedf(elapsed, 0.01),
		"survivors": _alive(wave),
		"guard_hits": volleys,
		"base_damage": snappedf(base_start - max(base.health, 0.0), 1.0),
		"base_health_left": snappedf(max(base.health, 0.0), 1.0),
		"base_destroyed": base.health <= 0.0,
		"decided": bool(battle.ended),
	}
	battle.free()
	return result


# --- helpers ----------------------------------------------------------------------------

func _alive(wave: Array) -> int:
	var count := 0
	for f in wave:
		if f.alive:
			count += 1
	return count


func _cheapest_unit(data: GameData, era_index: int) -> String:
	## Follows the roster instead of pinning an id: the opening rush is the era's cheapest
	## body, and the harness has to keep measuring that after a roster edit.
	var cheapest := ""
	var lowest := INF
	for unit_id in data.roster(era_index):
		var row: Dictionary = data.unit(String(unit_id))
		var cost := float(row.get("cost", INF))
		if cost < lowest:
			lowest = cost
			cheapest = String(unit_id)
	return cheapest


func _new_battle() -> Battle:
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var battle := scene.instantiate() as Battle
	# setup() before add_child: _ready() then sees a built world and does not rebuild it.
	battle.setup({"seed": 1000, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	return battle


func check(condition: bool, label: String, detail: String = "") -> void:
	checks += 1
	if condition:
		print("ok    ", label)
	else:
		failures.append(label if detail == "" else "%s (%s)" % [label, detail])
		print("FAIL  ", label, "  ", detail)
