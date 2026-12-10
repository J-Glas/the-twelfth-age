extends RefCounted
class_name PresentationSettings

## Local presentation preferences. No match state, identifiers or telemetry enter this file.
## An unreadable or outdated file leaves the game's current defaults in charge.

const FILE_PATH := "user://presentation_settings.json"
const VERSION := 1
const FLAGS := ["show_effects", "shake_enabled", "flash_enabled", "trail_enabled",
	"reduced_motion"]
const VOLUMES := ["master_volume", "sfx_volume", "ambience_volume", "music_volume"]


static func read(path: String = FILE_PATH) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_length() > 4096:
		return {}
	var parser := JSON.new()
	var status := parser.parse(file.get_as_text())
	file.close()
	if status != OK:
		return {}
	var parsed: Variant = parser.data
	if typeof(parsed) != TYPE_DICTIONARY or parsed.get("schema", null) != VERSION:
		return {}
	var raw: Variant = parsed.get("presentation", {})
	if typeof(raw) != TYPE_DICTIONARY:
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
		return false
	file.store_string(JSON.stringify({"schema": VERSION, "presentation": safe}))
	file.flush()
	file.close()
	return true
