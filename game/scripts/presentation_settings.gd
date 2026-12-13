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
	if not FileAccess.file_exists(path):
		return {}
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		push_warning("PresentationSettings: cannot open profile for reading. Using defaults.")
		return {}
	if file.get_length() > 4096:
		file.close()
		push_warning("PresentationSettings: profile exceeds size limit. Using defaults.")
		return {}
	var parser := JSON.new()
	var status := parser.parse(file.get_as_text())
	file.close()
	if status != OK:
		push_warning("PresentationSettings: invalid JSON. Using defaults.")
		return {}
	var parsed: Variant = parser.data
	if typeof(parsed) != TYPE_DICTIONARY:
		push_warning("PresentationSettings: expected a JSON object. Using defaults.")
		return {}
	var schema: Variant = parsed.get("schema")
	if not (typeof(schema) in [TYPE_FLOAT, TYPE_INT]) or schema != VERSION:
		push_warning("PresentationSettings: missing or unsupported schema. Using defaults.")
		return {}
	var raw: Variant = parsed.get("presentation")
	if typeof(raw) != TYPE_DICTIONARY:
		push_warning("PresentationSettings: invalid presentation object. Using defaults.")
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
		push_warning("PresentationSettings: cannot open profile for writing. Settings were not saved.")
		return false
	var stored := file.store_string(JSON.stringify({"schema": VERSION, "presentation": safe}))
	file.flush()
	var error := file.get_error()
	file.close()
	if not stored or error != OK:
		push_warning("PresentationSettings: failed to save profile.")
		return false
	return true
