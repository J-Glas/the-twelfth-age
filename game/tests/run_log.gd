extends "res://tests/test_harness.gd"

## Headless run-log capture of one default match (issue #25 instrumentation evidence).
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/run_log.gd
##
## It plays the default tier on the headline seed with the same naive-player script as
## match_duration.gd, with the battle's run log enabled ({"run_log": true} in setup): the
## battle prints one `RUNLOG {json}` line per event - match start/end, every unit spawn, every
## era advance attempt and success, and a `resources` sample every 30 s of sim time - and
## keeps the same events in `battle.run_log_events`. This suite asserts the log is
## well-formed and publishes the timeline summary (time to the first era-advance attempt
## and success, match duration, event counts) in its JSON line under "runlog", next to the
## battle's own "durations". tests/run_log_check.py runs this suite live when a Godot binary
## is on the host and folds the RUNLOG lines into a run log plus a duration breakdown.

const BATTLE_SCENE := preload("res://scenes/battle.tscn")

## One simulated step: the step the game itself runs at, so a scripted player and the AI see
## the same clock a player does.
const DT := 1.0 / 60.0

## How often the scripted player acts. A human does not click sixty times a second.
const PLAYER_INTERVAL := 0.75

## The headline seed of tests/default_match_pacing_check.py.
const SEED := 37

var _started := false
## The published report, added to the suite's JSON line.
var report: Dictionary = {}


func _process(_delta: float) -> bool:
	# The suites run on the first frame rather than in _initialize(): nodes added during
	# _initialize are not sent NOTIFICATION_READY, so a scene instantiated there has no
	# built children and the match would not be the real one.
	if not _started:
		_started = true
		_run()
	return false


func _run() -> void:
	var data := GameData.shared()
	check(data.ok(), "the game data loads", str(data.errors))
	if not data.ok():
		_report()
		return
	var tier_id := data.difficulty_default()
	check(tier_id != "", "the default difficulty tier is declared", tier_id)

	var battle := BATTLE_SCENE.instantiate() as Battle
	battle.setup({"seed": SEED, "no_hud": true, "player_ai": false,
		"enemy_ai": true, "show_effects": false, "difficulty": tier_id, "run_log": true})
	root.add_child(battle)
	var limit_seconds := float(battle.data.balance.get("match", {}).get("time_limit_seconds", 600.0))
	var limit := limit_seconds + 30.0
	var timer := 0.0
	var steps := 0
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
		_train_first_affordable(battle)

	var events: Array = battle.run_log_events
	var snap := battle.snapshot()
	var d: Dictionary = snap["durations"]
	_check_log(events, d)
	report = {
		"tier": tier_id,
		"seed": SEED,
		"result": snap["result"],
		"durations": d,
		"timeline": _summarize(events),
	}
	battle.free()
	_report()


func _report() -> void:
	var summary_line := summary("run_log")
	if not report.is_empty():
		summary_line["runlog"] = report
	print(JSON.stringify(summary_line))
	quit(0 if failures.is_empty() else 1)


func _check_log(events: Array, d: Dictionary) -> void:
	## The shape a run log has to have before tests/run_log_check.py may fold it: one
	## match_start first, one match_end last, strictly increasing sequence numbers and
	## non-decreasing sim timestamps, and at least one event of every measured kind.
	check(events.size() > 0, "the run log recorded events")
	if events.is_empty():
		return
	check(String(events[0].get("event", "")) == "match_start",
		"the first run-log event is match_start", str(events[0]))
	check(String(events[events.size() - 1].get("event", "")) == "match_end",
		"the last run-log event is match_end", str(events[events.size() - 1]))
	var monotonic := true
	var prev_seq := 0
	var prev_t := -1.0
	for e in events:
		var seq := int(e.get("seq", 0))
		var t := float(e.get("t", -1.0))
		if seq <= prev_seq or t < prev_t:
			monotonic = false
		prev_seq = seq
		prev_t = t
	check(monotonic, "run-log sequence numbers and sim timestamps are monotonic")
	var counts := _count_events(events)
	var era_one := float(d.get("era_one_seconds", -1.0))
	check(int(counts.get("match_start", 0)) == 1 and int(counts.get("match_end", 0)) == 1,
		"exactly one match_start and one match_end", str(counts))
	check(int(counts.get("unit_spawn", 0)) > 0, "unit spawns were logged", str(counts))
	# The naive player only calls advance_era() when can_advance_era() allows it (same script
	# as match_duration.gd), so a match that never reaches era 1 logs no era_advance event.
	check(era_one < 0.0 or int(counts.get("era_advance", 0)) > 0,
		"era advance attempts were logged", str(counts))
	check(int(counts.get("resources", 0)) > 0, "resource samples were logged", str(counts))
	check(bool(d.get("ended", false)), "the default match completed", str(d))
	var total := float(d.get("total_seconds", -1.0))
	check(total > 0.0, "the match end timestamp was recorded", str(d))
	check(era_one < 0.0 or (era_one >= 0.0 and era_one <= total),
		"the era-1 time lies inside the match", str(d))
	var first_success := -1.0
	for e in events:
		if String(e.get("event", "")) == "era_advance" and bool(e.get("ok", false)):
			first_success = float(e.get("t", -1.0))
			break
	check((era_one < 0.0 and first_success < 0.0)
		or (era_one >= 0.0 and first_success >= 0.0
			and absf(first_success - float(d.get("era_one_at_seconds", -1.0))) < 0.02),
		"the run log's first era-advance success matches the battle's own era-1 timestamp",
		"log=%f durations=%s" % [first_success, str(d.get("era_one_at_seconds", -1.0))])


func _summarize(events: Array) -> Dictionary:
	## The timeline a pacing question is asked in: when the first era advance was attempted
	## and when (if ever) one succeeded, beside the raw event counts.
	var counts := _count_events(events)
	var attempts := 0
	var successes := 0
	var first_attempt := -1.0
	var first_success := -1.0
	for e in events:
		if String(e.get("event", "")) != "era_advance":
			continue
		attempts += 1
		var t := float(e.get("t", -1.0))
		if first_attempt < 0.0:
			first_attempt = t
		if bool(e.get("ok", false)):
			successes += 1
			if first_success < 0.0:
				first_success = t
	return {
		"events": events.size(),
		"counts": counts,
		"era_advance_attempts": attempts,
		"era_advance_successes": successes,
		"first_era_advance_attempt_seconds": snappedf(first_attempt, 0.01),
		"first_era_advance_success_seconds": snappedf(first_success, 0.01),
	}


func _count_events(events: Array) -> Dictionary:
	var counts := {}
	for e in events:
		var name := String(e.get("event", ""))
		counts[name] = int(counts.get(name, 0)) + 1
	return counts


func _train_first_affordable(battle: Battle) -> bool:
	## The naive player's whole strategy: walk the roster and train the dearest unit it can
	## pay for, which is what a player does after reading the cards once.
	var roster := battle.data.roster(battle.era_index(Battle.SIDE_PLAYER))
	if roster.is_empty():
		return false
	var order := roster.duplicate()
	order.sort_custom(func(a, b) -> bool:
		return float(battle.data.unit(String(a)).get("cost", 0)) \
			> float(battle.data.unit(String(b)).get("cost", 0)))
	for unit_id in order:
		if bool(battle.can_train(Battle.SIDE_PLAYER, String(unit_id))["ok"]):
			battle.train_unit(Battle.SIDE_PLAYER, String(unit_id))
			return true
	return false
