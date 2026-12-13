extends "res://tests/test_harness.gd"

## Save-/settings robustness suite (issue #78).
##
## A corrupt, truncated, outdated or unwritable presentation-settings profile must never crash
## the game: PresentationSettings.read() falls back to the current defaults and
## PresentationSettings.write() reports failure to its caller. This suite drives those recovery
## paths directly against PresentationSettings so a regression is a red check here, not a crash
## on a player's machine. It owns a project-local temporary profile and never reads or changes a
## player's real user:// settings.
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/settings_robustness.gd

const EXPECTED_MIN_CHECKS := 7

## The temporary profile this suite writes. A dedicated name keeps the suite from colliding with
## the scene_smoke profile when both run in the same working copy.
const PROFILE_PATH := "res://tests/_settings_robustness.json"

## A valid profile used to prove read/write still works after every recovery case.
const VALID_PROFILE := {
	"show_effects": false, "shake_enabled": false, "flash_enabled": true,
	"trail_enabled": false, "reduced_motion": false, "master_volume": 0.5,
	"sfx_volume": 0.35, "ambience_volume": 0.2, "music_volume": 0.15,
}


func _write_raw(path: String, text: String) -> bool:
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		return false
	file.store_string(text)
	file.close()
	return true


func _init() -> void:
	# Start clean: a leftover profile from an earlier aborted run would make the missing-file
	# case read a real file instead of exercising the first-run path.
	if FileAccess.file_exists(PROFILE_PATH):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(PROFILE_PATH))

	# A missing file is the normal first run: read() returns the empty dictionary (defaults) and
	# does not error.
	check(PresentationSettings.read(PROFILE_PATH).is_empty(),
		"a missing settings file uses defaults without a startup error")

	# A valid round trip still works, so the recovery paths below are the only change in behaviour.
	check(PresentationSettings.write(VALID_PROFILE, PROFILE_PATH),
		"a valid settings profile writes to a local file")
	check(PresentationSettings.read(PROFILE_PATH) == VALID_PROFILE,
		"a valid settings profile survives a read/write round trip")

	# Malformed JSON (not parseable at all): read() must recover to defaults, not crash.
	_write_raw(PROFILE_PATH, "{broken")
	check(PresentationSettings.read(PROFILE_PATH).is_empty(),
		"malformed settings recover to defaults without a crash")

	# Truncated JSON (valid prefix, cut off mid-object): the parser reports a non-OK status, so
	# read() recovers to defaults.
	_write_raw(PROFILE_PATH, "{\"schema\":1,\"presentation\":{")
	check(PresentationSettings.read(PROFILE_PATH).is_empty(),
		"truncated settings recover to defaults without a crash")

	# An old schema (0 is older than VERSION 1) and an unknown future schema (99) must both be
	# refused: the stored shape may not match today's reader, so read() uses defaults.
	_write_raw(PROFILE_PATH,
		JSON.stringify({"schema": 0, "presentation": {"flash_enabled": true}}))
	check(PresentationSettings.read(PROFILE_PATH).is_empty(),
		"an old settings schema version recovers to defaults")
	_write_raw(PROFILE_PATH,
		JSON.stringify({"schema": 99, "presentation": {"flash_enabled": true}}))
	check(PresentationSettings.read(PROFILE_PATH).is_empty(),
		"an unsupported future settings schema version recovers to defaults")

	# A write error: a path under a directory that does not exist cannot be opened for writing.
	# write() must report false and not crash, so the caller keeps its in-memory state.
	check(not PresentationSettings.write(VALID_PROFILE, "res://tests/_no_such_dir/_settings.json"),
		"a settings write to a missing directory fails without a crash")

	# Clean up the temporary profile so the working copy is left as it was found.
	if FileAccess.file_exists(PROFILE_PATH):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(PROFILE_PATH))

	if checks < EXPECTED_MIN_CHECKS:
		failures.append("only %d of at least %d checks ran" % [checks, EXPECTED_MIN_CHECKS])

	print(JSON.stringify(summary("settings_robustness")))
	quit(1 if not failures.is_empty() else 0)
