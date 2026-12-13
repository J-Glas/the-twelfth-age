extends RefCounted
class_name PresentationSettings

## Local presentation preferences. No match state, identifiers or telemetry enter this file.
## An unreadable or outdated file leaves the game's current defaults in charge.

const FILE_PATH := "user://presentation_settings.json"
const VERSION := 1
const FLAGS := ["show_effects", "shake_enabled", "flash_enabled", "trail_enabled",
	"reduced_motion", "fullscreen", "muted", "battle_hint_seen"]
const VOLUMES := ["master_volume", "sfx_volume", "ambience_volume", "music_volume"]


static func apply_fullscreen(enabled: bool) -> void:
	if DisplayServer.get_name() == "headless":
		return
	var mode := DisplayServer.WINDOW_MODE_FULLSCREEN if enabled \
		else DisplayServer.WINDOW_MODE_WINDOWED
	if DisplayServer.window_get_mode() != mode:
		DisplayServer.window_set_mode(mode)


static func is_fullscreen() -> bool:
	if DisplayServer.get_name() == "headless":
		return false
	return DisplayServer.window_get_mode() == DisplayServer.WINDOW_MODE_FULLSCREEN


static func apply_audio(audio: AudioDirector, prefs: Dictionary) -> void:
	if audio == null:
		return
	audio.set_master_volume(float(prefs.get("master_volume", audio.master_volume)))
	audio.set_sfx_volume(float(prefs.get("sfx_volume", audio.sfx_volume)))
	audio.set_ambience_volume(float(prefs.get("ambience_volume", audio.ambience_volume)))
	audio.set_music_volume(float(prefs.get("music_volume", audio.music_volume)))
	audio.set_muted(bool(prefs.get("muted", false)))


static func read(path: String = FILE_PATH) -> Dictionary:
	# A simply-missing file is the normal first-run path, not an error: start with the
	# current defaults and stay silent. Every other failure below recovers to defaults too
	# but is a corrupt/unreadable/outdated profile, so it logs a non-fatal warning
	# ("Defaults + Log") without aborting. push_warning is used (not print, not push_error)
	# to match the project's non-fatal convention and keep startup running.
	if not FileAccess.file_exists(path):
		return {}
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_length() > 4096:
		push_warning("PresentationSettings: cannot read %s (open failed or file exceeds 4096 bytes); using defaults" % path)
		return {}
	var parser := JSON.new()
	var status := parser.parse(file.get_as_text())
	file.close()
	if status != OK:
		push_warning("PresentationSettings: invalid JSON in %s (line %d); using defaults" % [path, parser.get_error_line()])
		return {}
	var parsed: Variant = parser.data
	if typeof(parsed) != TYPE_DICTIONARY:
		push_warning("PresentationSettings: %s is not a JSON object; using defaults" % path)
		return {}
	if parsed.get("schema", null) != VERSION:
		push_warning("PresentationSettings: unsupported settings schema in %s (found %s, expected %d); using defaults"
			% [path, str(parsed.get("schema", null)), VERSION])
		return {}
	var raw: Variant = parsed.get("presentation", {})
	if typeof(raw) != TYPE_DICTIONARY:
		push_warning("PresentationSettings: 'presentation' payload in %s is not a JSON object; using defaults" % path)
		return {}
	var values := {}
	for key in FLAGS:
		var value: Variant = raw.get(key, null)
		if typeof(value) == TYPE_BOOL:
			values[key] = value
	for key in VOLUMES:
		var value: Variant = raw.get(key, null)
		if typeof(value) in [TYPE_FLOAT, TYPE_INT]:
			var volume := float(value)
			if volume >= 0.0 and volume <= 1.0:
				values[key] = volume
	return values


static func write(values: Dictionary, path: String = FILE_PATH) -> bool:
	var safe := {}
	for key in FLAGS:
		if values.has(key) and typeof(values[key]) == TYPE_BOOL:
			safe[key] = values[key]
	for key in VOLUMES:
		if values.has(key) and typeof(values[key]) in [TYPE_FLOAT, TYPE_INT]:
			var volume := float(values[key])
			if volume >= 0.0 and volume <= 1.0:
				safe[key] = volume
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		# Write error (unwritable path, missing directory, permissions). Recover by
		# reporting failure to the caller and logging a non-fatal warning instead of crashing.
		push_warning("PresentationSettings: cannot write %s (error %d); settings not saved"
			% [path, FileAccess.get_open_error()])
		return false
	file.store_string(JSON.stringify({"schema": VERSION, "presentation": safe}))
	file.flush()
	file.close()
	return true
