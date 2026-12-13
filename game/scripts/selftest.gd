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
	if String(meta["name"]).is_empty():
		failures.append("the build carries no product name (application/config/name)")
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
	if not copyright.contains("Age Evolution") and not copyright.contains("Glasbrenner"):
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
	if not text.contains("Age Evolution") or not text.contains("All rights reserved"):
		failures.append("the notice does not carry the project's own copyright line")
	if load("res://scenes/credits.tscn") == null:
		failures.append("the credits scene does not load")
	return failures


static func run(tree: SceneTree) -> int:
	var failures: PackedStringArray = []
	var packed: PackedScene = load("res://scenes/battle.tscn")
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
	battle.restart()
	var after := battle.snapshot()
	if float(after["time"]) > 0.001:
		failures.append("restart did not reset the clock")
	if bool(after["ended"]):
		failures.append("restart left the match ended")
	if battle.units_of(Battle.SIDE_PLAYER).size() != 0:
		failures.append("restart left units on the field")
	var base := battle.base_of(Battle.SIDE_PLAYER)
	if base == null or absf(base.health - base.max_health) > 0.001:
		failures.append("restart did not restore the player base")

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
