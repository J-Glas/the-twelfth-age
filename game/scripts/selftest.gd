extends RefCounted
class_name SelfTest

## A headless self-test that the *exported* build can run.
##
## The verification suites live under `game/tests/` and are excluded from the export, which
## is correct: a release should not ship its test harness. But then nothing proves that the
## thing in `game/export/windows/` actually works, and "the export succeeded" only means the
## packager wrote a file.
##
## So the game can prove itself. Launched with `--selftest`, it plays a full match through
## the same `Battle` code a player drives, checks the properties a match must have, prints a
## JSON verdict and exits with its status. It runs only when asked, does not load a save,
## writes nothing and changes nothing.
##
## This is deliberately not a suite: the suites use test-only helpers, this uses only what
## ships. If it passes, the shipped code path works.

const DT := 1.0 / 60.0
const SMOKE_SETTINGS_PATH := "user://smoke_presentation_settings.json"
const BATTLE_SCENE := preload("res://scenes/battle.tscn")


static func requested() -> bool:
	for arg in OS.get_cmdline_args() + OS.get_cmdline_user_args():
		if arg == "--selftest":
			return true
	return false


static func output_path() -> String:
	for arg in OS.get_cmdline_args() + OS.get_cmdline_user_args():
		if arg.begins_with("--selftest-out="):
			return arg.split("=")[1]
	return ""


static func smoke_requested() -> bool:
	for arg in OS.get_cmdline_args() + OS.get_cmdline_user_args():
		if arg == "--smoke":
			return true
	return false


static func smoke_output_path() -> String:
	for arg in OS.get_cmdline_args() + OS.get_cmdline_user_args():
		if arg.begins_with("--smoke-out="):
			return arg.split("=")[1]
	return ""


static func smoke_seconds_limit() -> float:
	var seconds := 45.0
	for arg in OS.get_cmdline_args() + OS.get_cmdline_user_args():
		if arg.begins_with("--smoke-seconds="):
			seconds = float(arg.split("=")[1])
			break
	return clampf(seconds, 1.0, 600.0)


static func smoke_seed() -> int:
	for arg in OS.get_cmdline_args() + OS.get_cmdline_user_args():
		if arg.begins_with("--smoke-seed="):
			return int(arg.split("=")[1])
	return 20261209


## How long the self-test waits for a match to end, in simulated seconds.
##
## The limit must never be shorter than the match the rules themselves allow. A match ends
## either when a base falls or when `balance.match.time_limit_seconds` is reached. The
## pacing work in issue #25 moved that ceiling from 600 s to 1080 s (18 min) and the
## measured default match now runs 856 s (PR #120). The self-test still waited 600 s, so
## it stopped a live match and reported "the match did not end" - a false alarm on a
## build that was perfectly healthy. The self-test is not allowed to answer a question
## the game data can answer, so the limit is read from the data.
##
## The margin covers the part of the match that the time limit does not decide: a base
## that falls after the ceiling, plus the frames it takes to notice. It is a small
## fraction of the ceiling, so it cannot turn a hung match into a long wait.
const SELF_TEST_TIME_MARGIN := 0.25


static func seconds_limit() -> float:
	for arg in OS.get_cmdline_args() + OS.get_cmdline_user_args():
		if arg.begins_with("--seconds="):
			return float(arg.split("=")[1])
	return default_seconds_limit()


## The ceiling the game's own rules impose, plus the margin. Read from the balance data
## that is packed into the build, so an exported artefact answers with the rules it
## actually ships. A data file that cannot be read leaves the fallback in place.
static func default_seconds_limit() -> float:
	var ceiling := 1080.0
	var data := GameData.shared()
	if data != null and data.ok():
		var match_rules: Dictionary = data.balance.get("match", {})
		ceiling = float(match_rules.get("time_limit_seconds", ceiling))
	return ceiling * (1.0 + SELF_TEST_TIME_MARGIN)


## The release metadata a shipped build must carry (REQ-H08). The values are read out of the
## packed project settings, which live inside the executable, so this asks the artefact about
## itself rather than reading `game/project.godot` from the source tree. Four checks: the name
## and the copyright are not empty, the version is a semantic version, and the copyright names
## a holder and states a reservation of rights.
static func metadata() -> Dictionary:
	return {
		"name": String(ProjectSettings.get_setting("application/config/name", "")),
		"version": String(ProjectSettings.get_setting("application/config/version", "")),
		"copyright": String(ProjectSettings.get_setting("application/config/copyright", "")),
	}


static func _metadata_failures() -> PackedStringArray:
	var failures: PackedStringArray = []
	var meta := metadata()
	if String(meta["name"]) != "The Twelfth Age":
		failures.append("the build carries an unexpected product name (application/config/name)")
	var version := String(meta["version"])
	var parts := version.split(".")
	var semver := parts.size() >= 2
	if semver:
		for i in 3:
			if i < parts.size() and (parts[i].is_empty() or not parts[i].is_valid_int()):
				semver = false
	if not semver:
		failures.append("the build carries no semantic version (application/config/version): '%s'" % version)
	var copyright := String(meta["copyright"])
	if not copyright.contains("All rights reserved"):
		failures.append("the build carries no copyright line that reserves the rights: '%s'" % copyright)
	if not copyright.contains("The Twelfth Age") or not copyright.contains("Glasbrenner"):
		failures.append("the copyright line names no holder: '%s'" % copyright)
	return failures


## The shipped notice, read out of the pack (REQ-H03). Five checks: the file is in the
## build, it carries the engine's copyright, it carries the MIT permission grant, it
## carries the project's own line, and the credits screen that shows it loads.
static func _notice_failures() -> PackedStringArray:
	var failures: PackedStringArray = []
	var path := "res://THIRD_PARTY_NOTICES.txt"
	if not FileAccess.file_exists(path):
		failures.append("the third-party notice is not in the pack: %s" % path)
		return failures
	var handle := FileAccess.open(path, FileAccess.READ)
	if handle == null:
		failures.append("the third-party notice cannot be read from the pack: %s" % path)
		return failures
	var text := handle.get_as_text()
	handle.close()
	if not text.contains("Juan Linietsky"):
		failures.append("the notice does not carry the Godot copyright line")
	if not text.contains("Permission is hereby granted, free of charge"):
		failures.append("the notice does not carry the MIT permission grant")
	if not text.contains("The Twelfth Age") or not text.contains("All rights reserved"):
		failures.append("the notice does not carry the project's own copyright line")
	if load("res://scenes/credits.tscn") == null:
		failures.append("the credits scene does not load")
	return failures


static func run(tree: SceneTree) -> int:
	var failures: PackedStringArray = []
	var packed: PackedScene = BATTLE_SCENE
	if packed == null:
		print(JSON.stringify({"suite": "selftest", "status": "FAIL",
			"failed": ["battle.tscn did not load"]}))
		return 1

	var battle := packed.instantiate() as Battle
	if battle == null:
		print(JSON.stringify({"suite": "selftest", "status": "FAIL",
			"failed": ["battle.tscn has no Battle script"]}))
		return 1

	battle.setup({"seed": 20261209, "no_hud": true, "player_ai": true, "enemy_ai": true})
	tree.root.add_child(battle)

	# The roster and the art have to exist in the pack, not just in the source tree.
	var roster := battle.data.roster(0)
	if roster.is_empty():
		failures.append("no unit is unlocked in the first era")
	if not roster.is_empty():
		# The first unit the first era unlocks, whichever that is: naming one here would put a
		# unit id into a script, which tests/balance_check.py rejects on purpose.
		var frames := battle.frames_for(String(roster[0]), Battle.SIDE_PLAYER)
		for cycle in ["idle", "walk", "attack", "hit", "death"]:
			if not frames.has_animation(cycle) or frames.get_frame_count(cycle) < 1:
				failures.append("missing animation: %s" % cycle)

	# The notice the build owes has to be *inside the pack*, not only in the source tree
	# (REQ-H03). This code runs inside the shipped binary, so opening res:// is the same
	# question a player's build answers.
	failures.append_array(_notice_failures())

	# The release metadata a package must identify itself by (REQ-H08), read from the settings
	# packed into this executable.
	failures.append_array(_metadata_failures())

	# A full match, played by the same step() a player drives.
	var limit := seconds_limit()
	var elapsed := 0.0
	while not battle.ended and elapsed < limit:
		battle.step(DT)
		elapsed += DT

	var snap := battle.snapshot()
	if not bool(snap["ended"]):
		failures.append("the match did not end within %ss" % str(limit))
	if String(snap["result"]) == "":
		failures.append("the match ended without a result")
	if int(snap["sides"]["player"]["base_health"]) <= 0 \
			and int(snap["sides"]["enemy"]["base_health"]) <= 0:
		failures.append("both bases fell at once")

	# Read the run stats before restart, which clears them.
	var units_trained := 0
	if battle.economy.has(Battle.SIDE_PLAYER):
		units_trained = int(battle.economy[Battle.SIDE_PLAYER]["units_trained"])
	var kills := int(battle.economy[Battle.SIDE_PLAYER]["kills"]) 		if battle.economy.has(Battle.SIDE_PLAYER) else 0

	# Restart must return the world to a clean starting state.
	failures.append_array(_restart_failures(battle))

	var verdict := {
		"suite": "selftest",
		"status": "FAIL" if not failures.is_empty() else "PASS",
		"checks": 21 + failures.size(),
		"simulated_seconds": round(elapsed * 100.0) / 100.0,
		"result": String(snap["result"]),
		"player_era": int(snap["sides"]["player"]["era"]),
		"enemy_era": int(snap["sides"]["enemy"]["era"]),
		"units_trained": units_trained,
		"kills": kills,
		"metadata": metadata(),
		"failed": failures,
	}
	var text := JSON.stringify(verdict)
	print(text)
	# A windowed release build is not attached to a console, so stdout is not a reliable
	# channel for the verdict. Writing the same line to a requested path is.
	var out := output_path()
	if out != "":
		var handle := FileAccess.open(out, FileAccess.WRITE)
		if handle != null:
			handle.store_string(text + "\n")
			handle.close()
	return 0 if failures.is_empty() else 1


static func _restart_failures(battle: Battle) -> PackedStringArray:
	var errors: PackedStringArray = []
	battle.restart()
	var after := battle.snapshot()
	if float(after["time"]) > 0.001:
		errors.append("restart did not reset the clock")
	if bool(after["ended"]):
		errors.append("restart left the match ended")
	if battle.units_of(Battle.SIDE_PLAYER).size() != 0:
		errors.append("restart left units on the field")
	var base := battle.base_of(Battle.SIDE_PLAYER)
	if base == null or absf(base.health - base.max_health) > 0.001:
		errors.append("restart did not restore the player base")
	return errors


static func _smoke_initial_commands(battle: Battle,
		commands: Dictionary) -> PackedStringArray:
	var errors: PackedStringArray = []
	var side := Battle.SIDE_PLAYER
	var camera_before := battle.camera_x
	battle.pan_camera(120.0)
	var camera_mid := battle.camera_x
	battle.pan_camera(-120.0)
	var camera_after := battle.camera_x
	if is_nan(camera_before) or is_nan(camera_mid) or is_nan(camera_after):
		errors.append("pan_camera produced NaN")
	elif not is_equal_approx(camera_after, camera_before):
		errors.append("pan_camera did not return to its starting position")
	else:
		commands["pan_camera"] = 2
		print("SMOKE cmd pan_camera before=%.1f mid=%.1f after=%.1f"
			% [camera_before, camera_mid, camera_after])

	var roster := battle.data.roster(battle.era_index(side))
	if roster.is_empty():
		errors.append("no unit is unlocked in the starting era")
	else:
		var first_unit := String(roster[0])
		if battle.train_unit(side, first_unit):
			commands["train_unit"] = 1
			print("SMOKE cmd train_unit unit=%s" % first_unit)
		else:
			errors.append("initial train_unit failed for %s" % first_unit)
		if battle.train_unit(side, first_unit):
			var queue := battle.queue_of(side)
			var cancel_index := queue.size() - 1
			var order_id := int(queue[cancel_index].get("order_id", -1))
			if battle.cancel_queued(side, cancel_index, order_id):
				commands["cancel_queued"] = 1
				print("SMOKE cmd cancel_queued order_id=%d" % order_id)
			else:
				errors.append("cancel_queued failed for order_id %d" % order_id)
		else:
			errors.append("second train_unit for cancel check failed")

	if bool(battle.can_buy_turret(side)["ok"]):
		if battle.buy_turret(side):
			commands["buy_turret"] = 1
			print("SMOKE cmd buy_turret turrets=%d"
				% battle.turrets_of(side).size())
		else:
			errors.append("buy_turret returned false despite can_buy_turret ok")
	else:
		errors.append("starting supplies do not fund the opening turret")

	battle.toggle_pause()
	var paused_ok := battle.paused
	var frozen_time := battle.match_time
	battle.step(DT)
	var still_frozen := absf(battle.match_time - frozen_time) < 0.0001
	battle.toggle_pause()
	if paused_ok and still_frozen and not battle.paused:
		commands["toggle_pause"] = 2
		print("SMOKE cmd toggle_pause verified=true")
	else:
		errors.append("toggle_pause did not freeze and resume the simulation")
	return errors


static func _smoke_step_commands(battle: Battle, elapsed: float,
		commands: Dictionary) -> void:
	var side := Battle.SIDE_PLAYER
	if int(commands.get("sell_turret", 0)) == 0 and elapsed >= 4.0 \
			and not battle.turrets_of(side).is_empty():
		if battle.sell_turret(side):
			commands["sell_turret"] = 1
			print("SMOKE cmd sell_turret t=%.2f" % elapsed)
	if int(commands.get("use_special", 0)) == 0 \
			and bool(battle.can_use_special(side)["ok"]):
		if battle.use_special(side):
			commands["use_special"] = 1
			print("SMOKE cmd use_special t=%.2f" % elapsed)
	elif int(commands.get("use_special", 0)) > 0 \
			and int(commands.get("upgrade_base", 0)) == 0 \
			and battle.supplies(side) >= battle.base_upgrade_cost(side):
		if battle.upgrade_base(side):
			commands["upgrade_base"] = 1
			print("SMOKE cmd upgrade_base t=%.2f" % elapsed)

	if bool(battle.can_advance_era(side)["ok"]):
		if battle.advance_era(side):
			commands["advance_era"] = int(commands.get("advance_era", 0)) + 1
			print("SMOKE cmd advance_era ok=true era=%d t=%.2f"
				% [battle.era_index(side), elapsed])
	elif int(commands.get("advance_era_check", 0)) == 0 and elapsed >= 2.0:
		var gate := battle.can_advance_era(side)
		commands["advance_era_check"] = 1
		print("SMOKE cmd advance_era_check ok=%s reason=%s t=%.2f"
			% [str(gate["ok"]), String(gate["reason"]), elapsed])


static func _write_smoke_verdict(out_path: String, verdict: Dictionary) -> void:
	var text := JSON.stringify(verdict)
	print(text)
	if out_path != "":
		var handle := FileAccess.open(out_path, FileAccess.WRITE)
		if handle != null:
			handle.store_string(text + "\n")
			handle.close()


static func run_smoke(tree: SceneTree) -> int:
	var failures: PackedStringArray = []
	var commands: Dictionary = {}
	var seed_value := smoke_seed()
	var limit := smoke_seconds_limit()
	var out_path := smoke_output_path()
	print("SMOKE boot entry=main_menu seed=%d seconds_limit=%.1f" % [seed_value, limit])

	if not GameData.shared().ok():
		failures.append("game data failed to load")
		_write_smoke_verdict(out_path, {
			"suite": "smoke_boot", "status": "FAIL", "failed": failures,
		})
		return 1
	var packed: PackedScene = BATTLE_SCENE
	if packed == null:
		failures.append("battle.tscn did not load")
		_write_smoke_verdict(out_path, {
			"suite": "smoke_boot", "status": "FAIL", "failed": failures,
		})
		return 1
	var battle := packed.instantiate() as Battle
	if battle == null:
		failures.append("battle.tscn has no Battle script")
		_write_smoke_verdict(out_path, {
			"suite": "smoke_boot", "status": "FAIL", "failed": failures,
		})
		return 1

	var settings_path := SMOKE_SETTINGS_PATH
	if not PresentationSettings.write({
		"muted": true,
		"master_volume": 0.0,
		"sfx_volume": 0.0,
		"ambience_volume": 0.0,
		"music_volume": 0.0,
	}, settings_path):
		failures.append("smoke presentation settings could not be written")
	var tier_id := GameData.shared().difficulty_default()
	battle.setup({
		"seed": seed_value,
		"no_hud": true,
		"player_ai": false,
		"enemy_ai": true,
		"show_effects": false,
		"reduced_motion": true,
		"difficulty": tier_id,
		"settings_path": settings_path,
		"load_preferences": true,
	})
	tree.root.add_child(battle)
	if not battle.is_inside_tree():
		failures.append("battle was not inserted into the scene tree")
	print("SMOKE match_start difficulty=%s era=%d supplies=%.0f" % [
		tier_id, battle.era_index(Battle.SIDE_PLAYER), battle.supplies(Battle.SIDE_PLAYER),
	])
	if battle.data_failed or not battle.data.ok():
		failures.append("battle failed to initialize game data")
	failures.append_array(_smoke_initial_commands(battle, commands))

	var elapsed := 0.0
	var steps := 0
	var action_timer := 0.0
	var next_log := 10.0
	while not battle.ended and elapsed < limit:
		battle.step(DT)
		elapsed += DT
		steps += 1
		action_timer -= DT
		if action_timer <= 0.0 and not battle.ended:
			action_timer = 0.75
			_smoke_step_commands(battle, elapsed, commands)
		if elapsed >= next_log:
			next_log += 10.0
			print("SMOKE tick t=%.2f era=%d supplies=%.0f xp=%.1f units=%d enemy_units=%d" % [
				elapsed,
				battle.era_index(Battle.SIDE_PLAYER),
				battle.supplies(Battle.SIDE_PLAYER),
				battle.experience(Battle.SIDE_PLAYER),
				battle.units_of(Battle.SIDE_PLAYER).size(),
				battle.units_of(Battle.SIDE_ENEMY).size(),
			])

	var snap := battle.snapshot()
	if float(snap["time"]) <= 0.0:
		failures.append("simulation clock did not advance")
	var units_trained := int(battle.economy[Battle.SIDE_PLAYER]["units_trained"]) \
		if battle.economy.has(Battle.SIDE_PLAYER) else 0
	if units_trained < 1:
		failures.append("no player unit finished training during the smoke window")
	for required_command in ["pan_camera", "train_unit", "cancel_queued", "buy_turret",
			"toggle_pause"]:
		if int(commands.get(required_command, 0)) < 1:
			failures.append("command not exercised: %s" % required_command)
	if not battle.ended and limit >= 10.0:
		for mid_command in ["sell_turret", "use_special"]:
			if int(commands.get(mid_command, 0)) < 1:
				failures.append("command not exercised: %s" % mid_command)
	if not battle.ended and limit >= 25.0 and int(commands.get("upgrade_base", 0)) < 1:
		failures.append("command not exercised: upgrade_base")
	if int(commands.get("advance_era", 0)) < 1 \
			and int(commands.get("advance_era_check", 0)) < 1:
		failures.append("era-advance check or advance was not exercised")

	var restart_errors := _restart_failures(battle)
	failures.append_array(restart_errors)
	if restart_errors.is_empty():
		commands["restart"] = 1
		print("SMOKE cmd restart verified=true")

	var verdict := {
		"suite": "smoke_boot",
		"status": "FAIL" if not failures.is_empty() else "PASS",
		"seed": seed_value,
		"difficulty": tier_id,
		"seconds_limit": limit,
		"simulated_seconds": round(elapsed * 100.0) / 100.0,
		"steps": steps,
		"ended": bool(snap["ended"]),
		"result": String(snap["result"]),
		"player_era": int(snap["sides"]["player"]["era"]),
		"enemy_era": int(snap["sides"]["enemy"]["era"]),
		"units_trained": units_trained,
		"commands": commands,
		"metadata": metadata(),
		"failed": failures,
	}
	battle.free()
	_write_smoke_verdict(out_path, verdict)
	return 0 if failures.is_empty() else 1
