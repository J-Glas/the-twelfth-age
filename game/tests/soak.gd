extends "res://tests/test_harness.gd"

## Full-length headless soak and performance probe for 10-15 minute sessions.
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/soak.gd -- --seed=11 --duration=900
## The master-side soak-log invocation (docs/qa/SOAK_TEST.md) works too; `--seconds=` is
## accepted as an alias of `--duration=` and `--soak` is read by battle.gd itself:
##   godot --headless --path game --script res://tests/soak.gd -- --soak --seconds=900 --seed=20261209
##
## Measure consecutive SceneTree callbacks while Battle and its HUD process normally.

const BATTLE_SCENE := preload("res://scenes/battle.tscn")
const MATCH_GRACE := 5.0
const PLAYER_INTERVAL := 0.75

# Prototype acceptance thresholds (aligned with 60 FPS target and prototype headroom).
const AVG_FPS_MIN := 60.0
const MIN_FPS_1S_FLOOR := 30.0
const P95_FRAME_MS_MAX := 16.67
const DRIFT_RATIO_MAX := 2.5
const MEMORY_GROWTH_MB_MAX := 32.0

var _seed_base: int = 11
var _target_seconds: float = 900.0
var _single_match: bool = false
var _requested_tier: String = ""

var _phase: String = "init"
var _flush_frames: int = 0
var _start_us := 0
var _previous_us := 0
var _window_end_us := 0
var _match_start_us := 0
var _previous_match_time := 0.0
var _post_frames := 0
var _fx_before := 0
var _battle: Battle = null
var _match_index: int = 0
var _player_timer: float = 0.0
var _simulated_seconds: float = 0.0
var _total_frames: int = 0

var _timings_ms := PackedFloat64Array()
var _window_frames: int = 0
var _window_fps := PackedFloat64Array()

var _match_rows: Array = []
var _orphan_start: int = 0
var _mem_start_bytes: float = 0.0
var _nodes_start: int = 0
var _peak_entities: int = 0
var _peak_projectiles: int = 0
var _peak_effects: int = 0
var _peak_floating: int = 0
var _peak_footsteps: int = 0
var _peak_smoke: int = 0
var _end_effects: int = 0
var _end_floating: int = 0
var _end_footsteps: int = 0
var _end_smoke: int = 0
var _end_live_entities: int = 0
var _post_end_fx_leaks: int = 0
var _tier_id: String = ""


func _process(_delta: float) -> bool:
	if _phase == "init":
		_init_soak()
		return false
	if _phase == "run":
		_run_frame(Time.get_ticks_usec())
		return false
	if _phase == "flush":
		_flush_frames += 1
		if _flush_frames >= 2:
			_finish()
		return false
	return false


func _parse_args() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--seed="):
			_seed_base = int(arg.split("=")[1])
		elif arg.begins_with("--duration="):
			_target_seconds = maxf(10.0, float(arg.split("=")[1]))
		elif arg.begins_with("--seconds="):
			# Alias used by the master-side soak log invocation (docs/qa/SOAK_TEST.md).
			_target_seconds = maxf(10.0, float(arg.split("=")[1]))
		elif arg.begins_with("--difficulty="):
			_requested_tier = arg.split("=")[1]
		elif arg == "--single-match":
			_single_match = true
		elif arg == "--soak":
			# Consumed by game/scripts/battle.gd itself (_perf_flag): it prints the
			# SOAK {...} / SOAK-END {...} lines that scripts/soak_test.py parses.
			pass


func _init_soak() -> void:
	_parse_args()
	_check_frame_sampling()
	var data := GameData.shared()
	check(data.ok(), "soak game data loads cleanly", str(data.errors))
	if not data.ok():
		_emit_and_quit({})
		return
	_orphan_start = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_nodes_start = int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))
	_mem_start_bytes = float(Performance.get_monitor(Performance.MEMORY_STATIC))

	_battle = BATTLE_SCENE.instantiate() as Battle
	_configure_match(_seed_base)
	root.add_child(_battle)
	check(_battle.is_processing() and is_instance_valid(_battle.hud),
		"battle processes normally with HUD enabled")
	_tier_id = _battle.difficulty_id
	_start_us = Time.get_ticks_usec()
	_previous_us = _start_us
	_match_start_us = _start_us
	_window_end_us = _start_us + 1000000
	_phase = "run"


func _configure_match(seed_value: int) -> void:
	var opts := {
		"seed": seed_value,
		"no_hud": false,
		"player_ai": false,
		"enemy_ai": true,
		"show_effects": true,
		# The dummy headless audio driver retains playback resources at exit; audio has
		# its own deterministic gate, so this performance soak must not create players.
		"audio": false,
	}
	if _requested_tier != "":
		opts["difficulty"] = _requested_tier
	_battle.setup(opts)
	_player_timer = 0.0


func _check_frame_sampling() -> void:
	# Inject a stall spanning a complete second before starting the live clock.
	_window_end_us = 1000000
	for i in range(1, 101):
		_sample_frame(i * 10000)
	_sample_frame(2100000)
	var stats := _compute_stats()
	check(is_equal_approx(float(stats["max_frame_ms"]), 1100.0),
		"delayed frame includes the full callback interval")
	check(_window_fps == PackedFloat64Array([100, 0]) and stats["min_fps_1s"] == 0.0,
		"wall-clock windows include seconds with no frames")
	_timings_ms.clear()
	_window_fps.clear()
	_window_frames = 0
	_total_frames = 0


func _sample_frame(now_us: int) -> void:
	_timings_ms.append(float(now_us - _previous_us) / 1000.0)
	_previous_us = now_us
	_total_frames += 1
	# Count completions in (start, end], including empty seconds during stalls.
	while now_us > _window_end_us:
		_window_fps.append(_window_frames)
		_window_frames = 0
		_window_end_us += 1000000
	_window_frames += 1
	if now_us == _window_end_us:
		_window_fps.append(_window_frames)
		_window_frames = 0
		_window_end_us += 1000000


func _wall_seconds() -> float:
	return float(_previous_us - _start_us) / 1000000.0


func _run_frame(now_us: int) -> void:
	_sample_frame(now_us)
	_sample_peaks()
	var limit_seconds := float(_battle.data.balance.get("match", {}).get(
		"time_limit_seconds", 1200.0))
	var elapsed := _battle.match_time - _previous_match_time
	_previous_match_time = _battle.match_time
	_simulated_seconds += elapsed
	var reached_target := _wall_seconds() >= _target_seconds
	if _battle.ended:
		if _battle.result not in ["victory", "defeat", "draw"]:
			check(false, "invalid match result", _battle.result)
		elif _post_frames == 0:
			_record_match(limit_seconds)
			_fx_before = _battle.effects.size() + _battle.floating.size()
			_post_frames = 5
			return
		else:
			_post_frames -= 1
			if _post_frames > 0:
				return
			var fx_after := _battle.effects.size() + _battle.floating.size()
			_post_end_fx_leaks += maxi(0, fx_after - _fx_before)
			if not _single_match and not reached_target:
				_match_index += 1
				_configure_match(_seed_base + _match_index)
				_previous_match_time = 0.0
				_match_start_us = now_us
				return
	elif maxf(_battle.match_time, (now_us - _match_start_us) / 1000000.0) >= (
			limit_seconds + MATCH_GRACE):
		check(false, "match exceeded grace period without ending", str(_battle.match_time))
	elif not reached_target or _match_rows.is_empty():
		_player_timer -= elapsed
		if _player_timer <= 0.0:
			_player_timer = PLAYER_INTERVAL
			_drive_player()
		return
	_teardown()


func _teardown() -> void:
	if _battle != null:
		_end_effects = _battle.effects.size()
		_end_floating = _battle.floating.size()
		_end_footsteps = _battle._footstep_at.size()
		_end_smoke = _battle._smoke_at.size()
		_end_live_entities = _battle.entities.size()
		_battle.queue_free()
		_battle = null
		_phase = "flush"
		_flush_frames = 0


func _sample_peaks() -> void:
	_peak_entities = maxi(_peak_entities, _battle.entities.size())
	_peak_projectiles = maxi(_peak_projectiles, _battle.projectiles.size())
	_peak_effects = maxi(_peak_effects, _battle.effects.size())
	_peak_floating = maxi(_peak_floating, _battle.floating.size())
	_peak_footsteps = maxi(_peak_footsteps, _battle._footstep_at.size())
	_peak_smoke = maxi(_peak_smoke, _battle._smoke_at.size())


func _drive_player() -> void:
	if bool(_battle.can_use_special(Battle.SIDE_PLAYER)["ok"]):
		_battle.use_special(Battle.SIDE_PLAYER)
	if bool(_battle.can_advance_era(Battle.SIDE_PLAYER)["ok"]):
		_battle.advance_era(Battle.SIDE_PLAYER)
		return
	var roster := _battle.data.roster(_battle.era_index(Battle.SIDE_PLAYER))
	if roster.is_empty():
		return
	var order := roster.duplicate()
	order.sort_custom(func(a, b) -> bool:
		return float(_battle.data.unit(String(a)).get("cost", 0)) \
			> float(_battle.data.unit(String(b)).get("cost", 0)))
	for unit_id in order:
		if bool(_battle.can_train(Battle.SIDE_PLAYER, String(unit_id))["ok"]):
			_battle.train_unit(Battle.SIDE_PLAYER, String(unit_id))
			return


func _record_match(limit_seconds: float) -> void:
	var p_base := _battle.base_of(Battle.SIDE_PLAYER)
	var e_base := _battle.base_of(Battle.SIDE_ENEMY)
	var p_hp := float(p_base.health) if p_base != null else 0.0
	var e_hp := float(e_base.health) if e_base != null else 0.0
	var kills := int(_battle.economy[Battle.SIDE_PLAYER].get("kills", 0)) \
		+ int(_battle.economy[Battle.SIDE_ENEMY].get("kills", 0))
	_match_rows.append({
		"seed": _seed_base + _match_index,
		"result": _battle.result,
		"ended": _battle.ended,
		"seconds": snappedf(_battle.match_time, 0.01),
		"player_era": _battle.era_index(Battle.SIDE_PLAYER),
		"enemy_era": _battle.era_index(Battle.SIDE_ENEMY),
		"kills": kills,
		"ended_on_base": p_hp <= 0.0 or e_hp <= 0.0,
		"decided_by_time_limit": _battle.match_time >= limit_seconds,
		"effects_at_end": _battle.effects.size(),
		"floating_at_end": _battle.floating.size(),
		"footstep_map_at_end": _battle._footstep_at.size(),
		"smoke_map_at_end": _battle._smoke_at.size(),
	})


func _finish() -> void:
	_phase = "done"
	var orphan_end := int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var nodes_end := int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))
	var mem_end_bytes := float(Performance.get_monitor(Performance.MEMORY_STATIC))
	var orphan_delta := orphan_end - _orphan_start
	var mem_growth_mb := (mem_end_bytes - _mem_start_bytes) / (1024.0 * 1024.0)

	var stats := _compute_stats()
	var avg_fps := float(stats["avg_fps"])
	var min_fps_1s := float(stats["min_fps_1s"])
	var p95_ms := float(stats["p95_frame_ms"])
	var drift := float(stats["frame_time_drift_ratio"])
	var pop_cap := int(GameData.shared().balance.get("match", {}).get("population_cap", 12))
	var max_turrets := int(GameData.shared().balance.get("battlefield", {}).get(
		"turret_max_slots", 3))
	var fx_max_live := int(GameData.shared().balance.get("fx", {}).get("max_live", 24))

	check(_match_rows.size() >= 1, "soak completed at least one full default match",
		str(_match_rows.size()))
	if not _single_match:
		check(_wall_seconds() >= _target_seconds,
			"soak reached target session duration",
			"%.1f / %.1f s" % [_wall_seconds(), _target_seconds])
	check(avg_fps >= AVG_FPS_MIN, "headless SceneTree average FPS meets 60 FPS prototype floor",
		"%.1f FPS (avg %.3f ms)" % [avg_fps, float(stats["avg_frame_ms"])])
	check(min_fps_1s >= MIN_FPS_1S_FLOOR, "headless SceneTree 1s-window minimum FPS meets 30 FPS floor",
		"%.1f FPS" % min_fps_1s)
	check(p95_ms <= P95_FRAME_MS_MAX, "soak p95 frame time stays within 60 Hz budget",
		"%.3f ms <= %.2f ms" % [p95_ms, P95_FRAME_MS_MAX])
	check(drift <= DRIFT_RATIO_MAX, "soak frame time shows no severe late-match drift",
		"x%.2f <= x%.2f" % [drift, DRIFT_RATIO_MAX])
	check(orphan_delta <= 0, "soak leaves zero orphan nodes after teardown",
		"start=%d end=%d delta=%d" % [_orphan_start, orphan_end, orphan_delta])
	check(mem_growth_mb <= MEMORY_GROWTH_MB_MAX,
		"soak static memory growth stays within prototype ceiling",
		"%.2f MB <= %.1f MB" % [mem_growth_mb, MEMORY_GROWTH_MB_MAX])
	check(_peak_effects <= fx_max_live,
		"soak live FX count stays within balance.json fx.max_live ceiling",
		"peak=%d max_live=%d" % [_peak_effects, fx_max_live])
	check(_post_end_fx_leaks == 0,
		"soak spawns zero new FX or popups after match end",
		"post_end_fx_leaks=%d" % _post_end_fx_leaks)
	check(_peak_entities <= pop_cap * 3 + max_turrets * 2 + 8,
		"soak live plus dying entities stay bounded by population cap",
		"peak=%d cap=%d" % [_peak_entities, pop_cap])
	check(_peak_footsteps <= _peak_entities + 4,
		"soak footstep timestamp map stays bounded by live entities",
		"peak_footsteps=%d peak_entities=%d" % [_peak_footsteps, _peak_entities])
	check(_end_footsteps <= _end_live_entities + 4,
		"soak footstep timestamp map does not retain dead units at end",
		"end_footsteps=%d end_entities=%d" % [_end_footsteps, _end_live_entities])
	check(_peak_smoke <= max_turrets * 2 + 4,
		"soak structure smoke map stays bounded by live structures",
		"peak=%d max_turrets=%d" % [_peak_smoke, max_turrets * 2])

	var payload := {
		"mode": "godot",
		"measurement": "headless SceneTree frame intervals",
		"rendered_fps": "NOT VERIFIED",
		"session_wall_seconds": _wall_seconds(),
		"wall_s": roundf(_wall_seconds() * 10.0) / 10.0,
		"result": String(_match_rows[-1].get("result", "") if not _match_rows.is_empty() else ""),
		"difficulty": _tier_id,
		"seed": _seed_base,
		"target_seconds": _target_seconds,
		"simulated_seconds": snappedf(_simulated_seconds, 0.01),
		"total_frames": _total_frames,
		"matches_completed": _match_rows.size(),
		"matches": _match_rows,
		"perf": stats,
		"leaks": {
			"orphan_nodes_start": _orphan_start,
			"orphan_nodes_end": orphan_end,
			"orphan_nodes_delta": orphan_delta,
			"live_nodes_start": _nodes_start,
			"live_nodes_end": nodes_end,
			"memory_static_start_mb": snappedf(_mem_start_bytes / (1024.0 * 1024.0), 0.01),
			"memory_static_end_mb": snappedf(mem_end_bytes / (1024.0 * 1024.0), 0.01),
			"memory_static_growth_mb": snappedf(mem_growth_mb, 0.01),
			"peak_entities": _peak_entities,
			"peak_projectiles": _peak_projectiles,
			"peak_effects": _peak_effects,
			"peak_floating": _peak_floating,
			"peak_footstep_map": _peak_footsteps,
			"peak_smoke_map": _peak_smoke,
			"end_live_entities": _end_live_entities,
			"end_footstep_map": _end_footsteps,
			"end_smoke_map": _end_smoke,
			"end_effects": _end_effects,
			"end_floating": _end_floating,
			"post_end_fx_leaks": _post_end_fx_leaks,
		},
		"engine": Engine.get_version_info().get("string", ""),
		"processor": OS.get_processor_name(),
	}
	_emit_and_quit(payload)


func _compute_stats() -> Dictionary:
	var count := _timings_ms.size()
	if count == 0:
		return {
			"avg_frame_ms": 0.0,
			"p95_frame_ms": 0.0,
			"p99_frame_ms": 0.0,
			"max_frame_ms": 0.0,
			"avg_fps": 0.0,
			"min_fps_1s": 0.0,
			"p99_fps": 0.0,
			"worst_frame_fps": 0.0,
			"frame_time_drift_ratio": 1.0,
		}
	var total := 0.0
	var bucket := maxi(1, count / 5)
	var warm_start := bucket
	var warm_end := mini(count, bucket * 2)
	var warm_sum := 0.0
	var warm_count := 0
	var late_sum := 0.0
	var late_count := 0
	for i in range(count):
		var v := _timings_ms[i]
		total += v
		if i >= warm_start and i < warm_end:
			warm_sum += v
			warm_count += 1
		if i >= count - bucket:
			late_sum += v
			late_count += 1
	var avg_ms := total / float(count)
	var early_ms := warm_sum / float(maxi(warm_count, 1))
	var late_ms := late_sum / float(maxi(late_count, 1))
	var drift := late_ms / maxf(early_ms, 0.25)

	var sorted := _timings_ms.duplicate()
	sorted.sort()
	var p95 := sorted[mini(int(round(0.95 * float(count - 1))), count - 1)]
	var p99 := sorted[mini(int(round(0.99 * float(count - 1))), count - 1)]
	var worst := sorted[count - 1]
	var min_1s := 1000.0 / maxf(avg_ms, 0.001)
	if not _window_fps.is_empty():
		min_1s = _window_fps[0]
		for f in _window_fps:
			min_1s = minf(min_1s, f)
	return {
		"avg_frame_ms": snappedf(avg_ms, 0.0001),
		"p95_frame_ms": snappedf(p95, 0.0001),
		"p99_frame_ms": snappedf(p99, 0.0001),
		"max_frame_ms": snappedf(worst, 0.0001),
		"avg_fps": snappedf(1000.0 / maxf(avg_ms, 0.0001), 0.1),
		"min_fps_1s": snappedf(min_1s, 0.1),
		"p99_fps": snappedf(1000.0 / maxf(p99, 0.0001), 0.1),
		"worst_frame_fps": snappedf(1000.0 / maxf(worst, 0.0001), 0.1),
		"early_avg_frame_ms": snappedf(early_ms, 0.0001),
		"late_avg_frame_ms": snappedf(late_ms, 0.0001),
		"frame_time_drift_ratio": snappedf(drift, 0.01),
	}


func _emit_and_quit(extra: Dictionary) -> void:
	var out := summary("soak")
	for key in extra:
		out[key] = extra[key]
	print(JSON.stringify(out))
	quit(0 if failures.is_empty() else 1)
