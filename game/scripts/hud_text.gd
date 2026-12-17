extends RefCounted

## HUD-only strings. The battle HUD has no global translation layer, so this small
## table keeps the new sell-mode copy in DE/EN without changing unrelated screens.
const STRINGS_PATH := "res://data/hud_strings.json"
const FALLBACK_LANGUAGE := "en"

static var _table: Dictionary = {}
static var _loaded := false
static var language: String = ""


static func ensure_loaded() -> void:
	if _loaded:
		return
	_loaded = true
	if not FileAccess.file_exists(STRINGS_PATH):
		return
	var json := JSON.new()
	if json.parse(FileAccess.get_file_as_string(STRINGS_PATH)) != OK:
		return
	if typeof(json.data) == TYPE_DICTIONARY:
		_table = json.data.get("strings", {})
	language = OS.get_locale_language()
	if not _table.has(language):
		language = FALLBACK_LANGUAGE


static func set_language(code: String) -> void:
	ensure_loaded()
	if _table.has(code):
		language = code


static func t(key: String, params: Dictionary = {}) -> String:
	ensure_loaded()
	var current := _table.get(language, {}) as Dictionary
	var fallback := _table.get(FALLBACK_LANGUAGE, {}) as Dictionary
	var text := String(current.get(key, fallback.get(key, key)))
	for token in params:
		var value = params[token]
		var shown := num(float(value)) if typeof(value) == TYPE_FLOAT \
			or typeof(value) == TYPE_INT else str(value)
		text = text.replace("{%s}" % token, shown)
	return text


static func t_or(key: String, fallback_text: String, params: Dictionary = {}) -> String:
	ensure_loaded()
	var current := _table.get(language, {}) as Dictionary
	var fallback := _table.get(FALLBACK_LANGUAGE, {}) as Dictionary
	if not current.has(key):
		current = fallback
	if not current.has(key):
		return fallback_text
	return t(key, params)


static func num(value: float) -> String:
	if is_equal_approx(value, round(value)):
		return str(int(round(value)))
	var text := String.num(value, 2).trim_suffix("0").trim_suffix(".")
	return text.replace(".", "," if language == "de" else ".")
