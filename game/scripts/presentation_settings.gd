extends RefCounted
class_name PresentationSettings

## Local presentation preferences. No match state, identifiers or telemetry enter this file.
## An unreadable or outdated file leaves the game's current defaults in charge.

const FILE_PATH := "user://presentation_settings.json"
const VERSION := 1
const FLAGS := ["show_effects", "shake_enabled", "flash_enabled", "trail_enabled",
	"reduced_motion", "fullscreen", "muted", "battle_hint_seen"]
const VOLUMES := ["master_volume", "sfx_volume", "ambience_volume", "music_volume"]
## Fresh-install levels for a profile that names no volume. These mirror the AudioDirector
## defaults; a saved value always wins, and every channel can be raised to a full 1.0.
const DEFAULT_VOLUMES := {
	"master_volume": 1.0,
	"sfx_volume": 0.8,
	"ambience_volume": 0.5,
	"music_volume": 0.7,
}
## Camera scroll speed (issue #234): a multiplier on the touchpad pan gesture and the mouse
## wheel, persisted like the volumes. 1.0 is the 100% the slider starts at; the range the
## pause-sheet slider offers is 25%-400% (0.25-4.0).
const DEFAULT_SCROLL_SPEED := 1.0
const SCROLL_SPEED_MIN := 0.25
const SCROLL_SPEED_MAX := 4.0
const SCROLL_SPEED_KEY := "scroll_speed"


static func clamp_scroll_speed(value: float) -> float:
	## The one range rule for the setting, shared by read(), write() and the battle, so a
	## hand-edited or outdated profile cannot store a speed the slider cannot show.
	if not is_finite(value):
		return DEFAULT_SCROLL_SPEED
	return clampf(value, SCROLL_SPEED_MIN, SCROLL_SPEED_MAX)


static func apply_fullscreen(enabled: bool) -> void:
	if DisplayServer.get_name() == "headless":
		return
# Android/iOS always immersive fullscreen: a windowed preference must not
	# bring the system status bar back over the HUD (owner feedback 2026-12-15).
	var mode := DisplayServer.WINDOW_MODE_FULLSCREEN if enabled or OS.has_feature("android") or OS.has_feature("ios") \
		else DisplayServer.WINDOW_MODE_WINDOWED
	if DisplayServer.window_get_mode() != mode:
		DisplayServer.window_set_mode(mode)


static func is_fullscreen() -> bool:
	if DisplayServer.get_name() == "headless":
		return false
	return DisplayServer.window_get_mode() == DisplayServer.WINDOW_MODE_FULLSCREEN


static func apply_audio(audio: AudioDirector, prefs: Dictionary) -> void:
	## One restore path for menu, battle and credits, so a level set in one place is the
	## level every screen plays at. Missing or wrong-typed keys keep the director's current
	## value (the fresh-install default on a new director); numeric values are clamped to
	## 0.0-1.0 by the setters, never capped below full scale. Mute is applied last so a
	## muted profile cannot restart a bed while its levels are being restored.
	if audio == null:
		return
	var current := {
		"master_volume": audio.master_volume,
		"sfx_volume": audio.sfx_volume,
		"ambience_volume": audio.ambience_volume,
		"music_volume": audio.music_volume,
	}
	for key in VOLUMES:
		var value: Variant = prefs.get(key, current[key])
		if typeof(value) in [TYPE_FLOAT, TYPE_INT]:
			audio.call("set_" + key, clampf(float(value), 0.0, 1.0))
	var muted: Variant = prefs.get("muted", false)
	audio.set_muted(muted if typeof(muted) == TYPE_BOOL else false)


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
	var scroll: Variant = raw.get(SCROLL_SPEED_KEY, null)
	if typeof(scroll) in [TYPE_FLOAT, TYPE_INT]:
		values[SCROLL_SPEED_KEY] = clamp_scroll_speed(float(scroll))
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
	if values.has(SCROLL_SPEED_KEY) and typeof(values[SCROLL_SPEED_KEY]) in [TYPE_FLOAT, TYPE_INT]:
		safe[SCROLL_SPEED_KEY] = clamp_scroll_speed(float(values[SCROLL_SPEED_KEY]))
	# Write beside the destination first, then replace it in one rename. Keep a backup while
	# replacing it: on Windows Godot removes the destination before moving the replacement, so
	# the rename alone is not enough to preserve the previous profile if that move fails.
	var temp_path := path + ".tmp"
	var backup_path := path + ".bak"
	var file := FileAccess.open(temp_path, FileAccess.WRITE)
	if file == null:
		push_warning("PresentationSettings: cannot open profile for writing. Settings were not saved.")
		return false
	var stored := file.store_string(JSON.stringify({"schema": VERSION, "presentation": safe}))
	file.flush()
	var error := file.get_error()
	file.close()
	if not stored or error != OK:
		DirAccess.remove_absolute(temp_path)
		push_warning("PresentationSettings: failed to save profile.")
		return false
	var had_previous := FileAccess.file_exists(path)
	if had_previous:
		var backup_error := DirAccess.copy_absolute(path, backup_path)
		if backup_error != OK:
			DirAccess.remove_absolute(temp_path)
			DirAccess.remove_absolute(backup_path)
			push_warning("PresentationSettings: cannot back up the current profile. Settings were not saved.")
			return false
	var rename_error := DirAccess.rename_absolute(temp_path, path)
	if rename_error != OK:
		DirAccess.remove_absolute(temp_path)
		if had_previous and not FileAccess.file_exists(path):
			var restore_error := DirAccess.copy_absolute(backup_path, path)
			if restore_error == OK:
				DirAccess.remove_absolute(backup_path)
			else:
				push_warning("PresentationSettings: the previous profile is preserved at %s." % backup_path)
		elif had_previous:
			DirAccess.remove_absolute(backup_path)
		push_warning("PresentationSettings: failed to replace the saved profile (error %d)." % rename_error)
		return false
	if had_previous:
		DirAccess.remove_absolute(backup_path)
	return true
