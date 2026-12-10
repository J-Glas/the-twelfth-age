extends RefCounted

## The player guide's own words, in English and German (player-experience lane).
##
## The project has no localisation layer yet, and the guide must not install one for the whole
## game: registering a Translation with the TranslationServer would change every `tr()` in the
## project, including the HUD and menus other lanes own. So the guide reads its strings from
## its own file, `res://data/guide/guide_strings.json`, and only guide scenes ask this class.
## The keys are flat and stable, which is the shape a later move to Godot's CSV/PO
## translations needs: each key becomes a message id unchanged.
##
## Numbers in the text are never written into the strings. A string names a token such as
## `{supply_cap}` and the caller passes the value read from game/data, so a balance change is
## visible in the guide without editing a sentence.

const STRINGS_PATH := "res://data/guide/guide_strings.json"
const FALLBACK_LANGUAGE := "en"

static var _table: Dictionary = {}
static var _languages: Array = []
static var _loaded_from: String = ""
static var language: String = ""
## Keys that were asked for and found in neither the current language nor the fallback.
static var missing: PackedStringArray = []
## Why the file could not be used, if it could not.
static var load_error: String = ""


static func ensure_loaded(path: String = STRINGS_PATH) -> bool:
	if _loaded_from == path and not _table.is_empty():
		return true
	_table = {}
	_languages = []
	load_error = ""
	_loaded_from = path
	if not FileAccess.file_exists(path):
		load_error = "missing strings file: %s" % path
		return false
	var json := JSON.new()
	if json.parse(FileAccess.get_file_as_string(path)) != OK:
		load_error = "%s is not valid JSON (line %d)" % [path, json.get_error_line()]
		return false
	if typeof(json.data) != TYPE_DICTIONARY:
		load_error = "%s is not a JSON object" % path
		return false
	var strings = json.data.get("strings", {})
	if typeof(strings) != TYPE_DICTIONARY:
		load_error = "%s has no strings object" % path
		return false
	_table = strings
	for code in json.data.get("languages", strings.keys()):
		if _table.has(String(code)):
			_languages.append(String(code))
	if language == "" or not _languages.has(language):
		language = default_language()
	return true


static func reset() -> void:
	## Test seam: forget the table so a different file can be loaded.
	_table = {}
	_languages = []
	_loaded_from = ""
	missing = PackedStringArray()


static func languages() -> Array:
	ensure_loaded()
	return _languages


static func default_language() -> String:
	## The operating system's language when the guide has it, English otherwise. Nothing is
	## remembered between runs: the prototype writes nothing to user:// (GDD, Progression).
	var os_language := OS.get_locale_language()
	if _table.has(os_language):
		return os_language
	return FALLBACK_LANGUAGE


static func set_language(code: String) -> void:
	ensure_loaded()
	if _table.has(code):
		language = code


static func next_language() -> String:
	## The language a toggle switches to: the one after the current one, wrapping round.
	var list := languages()
	if list.is_empty():
		return language
	var at := list.find(language)
	return String(list[(at + 1) % list.size()])


static func has_key(key: String, code: String = "") -> bool:
	ensure_loaded()
	var lang := code if code != "" else language
	return (_table.get(lang, {}) as Dictionary).has(key)


static func t(key: String, params: Dictionary = {}) -> String:
	ensure_loaded()
	var text = (_table.get(language, {}) as Dictionary).get(key, null)
	if text == null:
		text = (_table.get(FALLBACK_LANGUAGE, {}) as Dictionary).get(key, null)
	if text == null:
		if not missing.has(key):
			missing.append(key)
		return key
	return format(String(text), params)


static func t_or(key: String, fallback: String, params: Dictionary = {}) -> String:
	## A key that is optional by design, such as a translated blurb: when neither language has
	## it the caller's own text (usually the data's English) is shown instead.
	ensure_loaded()
	var text = (_table.get(language, {}) as Dictionary).get(key, null)
	if text == null:
		return format(fallback, params)
	return format(String(text), params)


static func unit_name(u: Dictionary) -> String:
	var id := String(u.get("id", ""))
	return t_or("unit.%s.name" % id, String(u.get("name", id)))


static func unit_blurb(u: Dictionary) -> String:
	var id := String(u.get("id", ""))
	return t_or("unit.%s.blurb" % id, String(u.get("blurb", "")))


static func era_name(e: Dictionary) -> String:
	var id := String(e.get("id", ""))
	return t_or("era.%s.name" % id, String(e.get("name", id)))


static func era_blurb(e: Dictionary) -> String:
	var id := String(e.get("id", ""))
	return t_or("era.%s.blurb" % id, String(e.get("blurb", "")))


static func era_name_for_unit(u: Dictionary, catalog: RefCounted) -> String:
	if catalog != null and u.has("era_index"):
		var e: Dictionary = catalog.era(int(u["era_index"]))
		if not e.is_empty():
			return era_name(e)
	return String(u.get("era_name", ""))


static func turret_name(s: Dictionary) -> String:
	var id := String(s.get("id", ""))
	return t_or("turret.%s.name" % id, String(s.get("name", id)))


static func turret_blurb(s: Dictionary) -> String:
	var id := String(s.get("id", ""))
	return t_or("turret.%s.blurb" % id, String(s.get("blurb", "")))


static func format(text: String, params: Dictionary) -> String:
	if params.is_empty() or not text.contains("{"):
		return text
	var out := text
	for token in params.keys():
		var value = params[token]
		var shown: String
		if typeof(value) == TYPE_FLOAT or typeof(value) == TYPE_INT:
			shown = num(float(value))
		else:
			shown = str(value)
		out = out.replace("{%s}" % token, shown)
	return out


static func num(value: float, decimals: int = -1) -> String:
	## A number as the current language writes it: German uses a decimal comma and a dot to
	## group thousands. Whole numbers are shown without decimals unless asked.
	var places := decimals
	if places < 0:
		places = 0 if is_equal_approx(value, round(value)) else (1 if abs(value) >= 10.0 else 2)
	var negative := value < 0.0
	var text := String.num(abs(value), places)
	if places > 0 and not text.contains("."):
		text += "." + "0".repeat(places)
	var whole := text
	var fraction := ""
	if text.contains("."):
		whole = text.get_slice(".", 0)
		fraction = text.get_slice(".", 1)
	var group := "." if language == "de" else ","
	var point := "," if language == "de" else "."
	var grouped := ""
	var count := 0
	for i in range(whole.length() - 1, -1, -1):
		grouped = whole[i] + grouped
		count += 1
		if count % 3 == 0 and i > 0:
			grouped = group + grouped
	var result := grouped if fraction == "" else grouped + point + fraction
	return ("-" if negative else "") + result


static func pct(fraction: float) -> String:
	return num(fraction * 100.0) + (" %" if language == "de" else "%")
