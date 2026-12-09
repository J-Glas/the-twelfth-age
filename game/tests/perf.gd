extends SceneTree

## Performance gate for REQ-G07 (task T-G06).
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/perf.gd
##
## This is a gate, not a second harness. The measurement is the one task T-D07 already
## defined and recorded: 1200 real `step()` calls with both sides held at population_cap in
## contact around the middle of the lane (game/tests/match_sim.gd,
## _test_full_population_step_time(), and reports/perf_baseline.json). The scenario is
## repeated here rather than imported because a gate has to be able to say what the current
## build does, not only what a file once said; the two numbers are meant to be compared, so
## the fill and the summary below are deliberately the same as the sim suite's.
##
## Three things are judged, in this order, so the report names the real cause:
##   1. The recorded baseline is a usable measurement: readable, complete, and taken at the
##      population cap `game/data/balance.json` currently declares. A baseline recorded at a
##      different cap is not a slower or faster number about today's load, it is a number
##      about a load the game no longer has; the gate fails and says to re-measure rather
##      than scale, because a stale baseline is worse than none.
##   2. The recorded baseline itself is inside REQ-G07's limits, so a baseline that was
##      already over budget cannot pass by being quoted.
##   3. A live measurement of this build is inside the limits: mean < 2 ms, p95 < 4 ms.
##
## Wall-clock milliseconds are not portable between machines, so the live number is what the
## gate enforces on the machine it runs on; the baseline comparison is reported beside it for
## a reader, not asserted, because a slower CPU is not a regression in the game.
##
## Exit code 0 means every check passed; 1 means at least one failed and the failures are
## printed in the JSON line.

const DT := 1.0 / 60.0

## Acceptance parameters of REQ-G07, not game tuning: the window and the two ceilings are the
## requirement's own numbers, and REQ-G07 does not change when a designer retunes a unit. They
## are constants here for the same reason the duel window is (game/tests/duel.gd). What the
## window runs *at* is not a constant: the load is `match.population_cap` from
## game/data/balance.json, read through the battle.
const SEED := 12345
const STEPS := 1200
const MEAN_MS_MAX := 2.0
const P95_MS_MAX := 4.0

const BASELINE_RELATIVE_PATH := "../reports/perf_baseline.json"

var failures: Array = []
var checks: int = 0
var _started := false


func _process(_delta: float) -> bool:
	# Same reason as the other suites: only after the first frame has been dispatched does an
	# added scene have its children, and the measurement must be of a real battlefield.
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	var battle := _new_battle()
	var cap := battle.population_cap()
	var baseline := _read_baseline()
	_judge_baseline(baseline, cap)
	var measured := _measure(battle, cap)
	_judge_measurement(measured, baseline)
	battle.free()

	print(JSON.stringify({
		"suite": "perf",
		"checks": checks,
		"failures": failures.size(),
		"failed": failures,
		"status": "PASS" if failures.is_empty() else "FAIL",
		"limits": {"mean_ms_max": MEAN_MS_MAX, "p95_ms_max": P95_MS_MAX, "steps": STEPS},
		"measured": measured,
		"baseline": {
			"path": BASELINE_RELATIVE_PATH.trim_prefix("../"),
			"mean_ms": float(baseline.get("baseline", {}).get("mean_ms", 0.0)),
			"p95_ms": float(baseline.get("baseline", {}).get("p95_ms", 0.0)),
			"population_cap": int(baseline.get("scenario", {}).get("population_cap", -1)),
			"measured_at": String(baseline.get("measuredAt", "")),
		},
	}))
	quit(0 if failures.is_empty() else 1)


# --- the recorded baseline ---------------------------------------------------------------

func _read_baseline() -> Dictionary:
	var path := _baseline_path()
	if not FileAccess.file_exists(path):
		return {}
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(path))
	return parsed if typeof(parsed) == TYPE_DICTIONARY else {}


func _judge_baseline(baseline: Dictionary, cap: int) -> void:
	check(not baseline.is_empty(), "REQ-G07 the recorded baseline is readable",
		_baseline_path())
	if baseline.is_empty():
		return

	var scenario: Dictionary = baseline.get("scenario", {})
	var recorded: Dictionary = baseline.get("baseline", {})
	var recorded_cap := int(scenario.get("population_cap", -1))
	check(recorded_cap == cap,
		"REQ-G07 the baseline was measured at the population cap balance.json declares",
		("baseline says cap %d, balance.json says cap %d - re-measure reports/perf_baseline.json "
			+ "with the `sim` suite; do not scale the old numbers") % [recorded_cap, cap])
	check(int(scenario.get("units_on_field", -1)) == recorded_cap * 2,
		"REQ-G07 the baseline loaded both sides to that cap",
		"%d units for cap %d" % [int(scenario.get("units_on_field", -1)), recorded_cap])
	check(int(scenario.get("steps_measured", -1)) == STEPS,
		"REQ-G07 the baseline covers the 1200-step window",
		str(int(scenario.get("steps_measured", -1))))

	var mean := float(recorded.get("mean_ms", -1.0))
	var p95 := float(recorded.get("p95_ms", -1.0))
	check(mean > 0.0 and p95 > 0.0, "REQ-G07 the baseline records a step time",
		"mean %f, p95 %f" % [mean, p95])
	check(mean < MEAN_MS_MAX, "REQ-G07 the recorded baseline mean is under 2 ms",
		"%f ms" % mean)
	check(p95 < P95_MS_MAX, "REQ-G07 the recorded baseline p95 is under 4 ms",
		"%f ms" % p95)
	check(p95 >= mean, "REQ-G07 the recorded baseline p95 is not below its mean",
		"%f vs %f" % [p95, mean])


func _baseline_path() -> String:
	return ProjectSettings.globalize_path("res://").path_join(
		BASELINE_RELATIVE_PATH).simplify_path()


# --- the live measurement ----------------------------------------------------------------
# Mirrors game/tests/match_sim.gd::_test_full_population_step_time() so the gate's number and
# the recorded baseline are the same measurement taken twice. Change one and the other has to
# follow, or the comparison stops meaning anything.

func _measure(battle: Battle, cap: int) -> Dictionary:
	var mid := float(battle.data.balance.get("battlefield", {}).get("width", 1280)) * 0.5
	var timings := PackedFloat64Array()
	var steps_at_cap := 0
	var steps := 0
	for i in range(STEPS):
		# The refill is not timed. It stands in for the training both AIs would do anyway;
		# what is measured is step(), and only step().
		_fill_to_cap(battle, cap, mid)
		if battle.population(Battle.SIDE_PLAYER) == cap \
				and battle.population(Battle.SIDE_ENEMY) == cap:
			steps_at_cap += 1
		if battle.ended:
			# A finished match makes step() return immediately and would flatter the
			# average. Stop here; the check reports the short window instead.
			break
		var started := Time.get_ticks_usec()
		battle.step(DT)
		timings.append(float(Time.get_ticks_usec() - started) / 1000.0)
		steps += 1

	var measured := _summarise_step_times(timings, cap, steps_at_cap, steps)
	# Evidence that the window was a fight rather than a standoff: a number taken while
	# nothing engages would be a number about an idle game.
	measured["kills"] = int(battle.economy[Battle.SIDE_PLAYER].get("kills", 0)) \
		+ int(battle.economy[Battle.SIDE_ENEMY].get("kills", 0))
	measured["entities_at_end"] = battle.entities.size()
	measured["simulated_seconds"] = snappedf(battle.match_time, 0.01)
	measured["match_ended"] = battle.ended
	return measured


func _fill_to_cap(battle: Battle, cap: int, mid: float) -> void:
	## Put both sides back at the population cap, in contact around the middle of the lane.
	## The roster comes from the data file and the era the side has reached, so a side that
	## advanced mid-window fields its newer units.
	for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
		var roster: Array = battle.data.roster(battle.era_index(side))
		var missing: int = cap - battle.population(side)
		for i in range(missing):
			var unit_id: String = roster[i % roster.size()]
			var offset := 40.0 + float(i) * 12.0
			var x := mid - offset if side == Battle.SIDE_PLAYER else mid + offset
			battle.spawn_unit_at(side, unit_id, x)


func _summarise_step_times(timings: PackedFloat64Array, cap: int, steps_at_cap: int,
		steps: int) -> Dictionary:
	var sorted := timings.duplicate()
	sorted.sort()
	var count := sorted.size()
	var total := 0.0
	for value in sorted:
		total += value
	var mean := total / float(count) if count > 0 else 0.0
	var p95_index := mini(int(round(0.95 * float(count - 1))), count - 1)
	var worst := sorted[count - 1] if count > 0 else 0.0
	var p95 := sorted[p95_index] if count > 0 else 0.0
	return {
		"what": "mean/p95 wall-clock milliseconds of one step() at the population cap",
		"steps": steps,
		"steps_timed": count,
		"steps_at_population_cap": steps_at_cap,
		"population_cap": cap,
		"units_on_field_target": cap * 2,
		"mean_ms": snappedf(mean, 0.0001),
		"p95_ms": snappedf(p95, 0.0001),
		"max_ms": snappedf(worst, 0.0001),
		"total_ms": snappedf(total, 0.01),
		"processor": OS.get_processor_name(),
		"engine": Engine.get_version_info().get("string", ""),
		"seed": SEED,
	}


func _judge_measurement(measured: Dictionary, baseline: Dictionary) -> void:
	var steps := int(measured["steps"])
	var at_cap := int(measured["steps_at_population_cap"])
	check(steps == STEPS, "REQ-G07 the gate measured the whole window",
		"%d of %d steps, match_ended=%s" % [steps, STEPS, str(measured["match_ended"])])
	check(at_cap == steps, "REQ-G07 every measured step ran at the population cap",
		"%d of %d steps at cap %d" % [at_cap, steps, int(measured["population_cap"])])

	var mean := float(measured["mean_ms"])
	var p95 := float(measured["p95_ms"])
	check(mean > 0.0, "REQ-G07 a step time was measured")
	check(p95 >= mean, "REQ-G07 the p95 is not below the mean", "%f vs %f" % [p95, mean])
	check(mean < MEAN_MS_MAX, "REQ-G07 the mean step is under 2 ms", "%f ms" % mean)
	check(p95 < P95_MS_MAX, "REQ-G07 the p95 step is under 4 ms", "%f ms" % p95)

	var recorded_mean := float(baseline.get("baseline", {}).get("mean_ms", 0.0))
	if recorded_mean > 0.0:
		print("perf: measured mean %.4f ms vs baseline %.4f ms (x%.2f), p95 %.4f ms"
			% [mean, recorded_mean, mean / recorded_mean, p95])


# --- helpers ----------------------------------------------------------------------------

func check(condition: bool, label: String, detail: String = "") -> void:
	checks += 1
	if condition:
		print("ok    ", label)
	else:
		failures.append(label if detail == "" else "%s (%s)" % [label, detail])
		print("FAIL  ", label, "  ", detail)


func _new_battle() -> Battle:
	# A scene root is statically a Node2D; the cast to the attached script's class is what
	# restores the type for everything downstream.
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var node := scene.instantiate()
	var battle := node as Battle
	# Both AIs on, like the sim suite's baseline window: the gate has to weigh the AI think
	# cost the player's match actually pays.
	battle.setup({"seed": SEED, "no_hud": true, "player_ai": true, "enemy_ai": true})
	root.add_child(battle)
	return battle
