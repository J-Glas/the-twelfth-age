extends RefCounted
class_name GameData

## Read-only access to the data that defines the game: eras, units, structures, balance
## and the art review manifest.
##
## There is no autoload. A headless test that runs a bare MainLoop never instantiates
## autoloads, and a game whose data layer only works when the scene tree is fully started
## is a game that cannot be verified. `GameData.shared()` loads once per process and is
## safe from any entry point (D47, D48).
##
## A load is either usable or it is not, and `ok()` is that answer (REQ-H05). Everything
## that would start a match asks it first: a data set with no eras used to leave the game
## running on zeroed values, which is a mysterious battle rather than a named failure.

const DATA_DIR := "res://data"
const MANIFEST_PATH := "res://assets/units/units_manifest.json"

## The balance sections the simulation reads unconditionally. A file that parses but is
## missing one of them is as broken as a missing file: the battle would otherwise run on a
## default nobody wrote down.
const REQUIRED_BALANCE_SECTIONS := ["economy", "match", "battlefield", "ai", "base", "fx"]

## The numbers a unit row must carry. The names are the data's own keys.
const REQUIRED_UNIT_FIELDS := [
	"cost", "health", "damage", "attack_range", "attack_interval", "move_speed", "era_index",
]

## The same for a structure row.
const REQUIRED_STRUCTURE_FIELDS := [
	"cost", "health", "damage", "attack_range", "attack_interval", "era_index",
]

static var _shared: GameData

## Where the files are read from. It is a field rather than only a constant so a checker can
## point a throwaway instance at a deliberately broken directory and prove the refusal,
## without editing `game/data` in place (REQ-H05).
var data_dir: String = DATA_DIR
var manifest_path: String = MANIFEST_PATH

var balance: Dictionary = {}
## The battlefield's colours and composition (REQ-I01). Visual data only: it is read with
## the non-fatal reader, because a missing palette costs the field its looks and not the
## match, and no colour is then invented by a script (REQ-B09).
var palette: Dictionary = {}
var eras: Array = []
var unit_rows: Array = []
var structure_rows: Array = []
var units: Dictionary = {}
var structures: Dictionary = {}
var manifest: Dictionary = {}
var errors: PackedStringArray = []
## Not fatal. Missing art metadata costs the game its provisional labels, not its rules: a
## cycle without a manifest entry falls back to the placeholder (REQ-C03).
var warnings: PackedStringArray = []


static func shared() -> GameData:
	if _shared == null:
		_shared = GameData.new()
		_shared.load_all()
	return _shared


static func install_for_test(data: GameData) -> GameData:
	## Test seam, used by the smoke suite: it hands the process a deliberately broken data set
	## to prove the game refuses to start on it, then puts the real one back. The game itself
	## never calls this, and a normal run only ever sees what `shared()` loaded.
	var previous := _shared
	_shared = data
	return previous


func ok() -> bool:
	## Whether the files this instance last read define a playable game (REQ-H05).
	return errors.is_empty()


func load_all() -> bool:
	errors.clear()
	warnings.clear()
	balance = _read_json("%s/balance.json" % data_dir)
	palette = _read_json("%s/palette.json" % data_dir, false)
	eras = _rows(_read_json("%s/ages.json" % data_dir), "eras")
	unit_rows = _rows(_read_json("%s/units.json" % data_dir), "units")
	structure_rows = _rows(_read_json("%s/structures.json" % data_dir), "structures")
	manifest = _read_json(manifest_path, false)

	_index_units()
	_index_structures()

	if balance.is_empty():
		errors.append("balance.json did not load")
	else:
		_validate_balance()
	if eras.is_empty():
		errors.append("ages.json has no eras")
	if units.is_empty():
		errors.append("units.json has no units")
	if structures.is_empty():
		errors.append("structures.json has no structures")
	_validate_eras()
	return errors.is_empty()


func _rows(file: Dictionary, key: String) -> Array:
	var value = file.get(key, [])
	if typeof(value) != TYPE_ARRAY:
		errors.append("%s is not a list of rows" % key)
		return []
	return value


func _index_units() -> void:
	units.clear()
	for row in unit_rows:
		_validate_row(row, REQUIRED_UNIT_FIELDS, "unit")
		if typeof(row) != TYPE_DICTIONARY:
			continue
		var id: String = String(row.get("id", ""))
		if id == "":
			continue
		if units.has(id):
			errors.append("duplicate unit id: %s" % id)
			continue
		units[id] = row


func _index_structures() -> void:
	structures.clear()
	for row in structure_rows:
		_validate_row(row, REQUIRED_STRUCTURE_FIELDS, "structure")
		if typeof(row) != TYPE_DICTIONARY:
			continue
		var id: String = String(row.get("id", ""))
		if id == "":
			continue
		if structures.has(id):
			errors.append("duplicate structure id: %s" % id)
			continue
		structures[id] = row


func _validate_row(row, fields: Array, kind: String) -> void:
	## The shape every row has to have before a number in it can be trusted: an id to be
	## referred to by, a name to be shown by, and the stats the rules read.
	if typeof(row) != TYPE_DICTIONARY:
		errors.append("%s row is not an object" % kind)
		return
	var id: String = String(row.get("id", ""))
	if id == "":
		errors.append("%s row without an id" % kind)
		return
	if String(row.get("name", "")) == "":
		errors.append("%s %s has no name" % [kind, id])
	for field in fields:
		if not row.has(field):
			errors.append("%s %s has no %s" % [kind, id, field])
		elif typeof(row[field]) != TYPE_FLOAT and typeof(row[field]) != TYPE_INT:
			errors.append("%s %s has a non-numeric %s" % [kind, id, field])


func _validate_balance() -> void:
	for section in REQUIRED_BALANCE_SECTIONS:
		if not balance.has(section):
			errors.append("balance.json has no %s section" % section)
		elif typeof(balance[section]) != TYPE_DICTIONARY:
			errors.append("balance.json %s section is not an object" % section)


func _validate_eras() -> void:
	## The era ladder is read by position, so a row that disagrees with its own place, or
	## that points at a unit or a turret the other files do not define, is a broken ladder.
	for position in range(eras.size()):
		var row = eras[position]
		if typeof(row) != TYPE_DICTIONARY:
			errors.append("era %d is not an object" % position)
			continue
		var id: String = String(row.get("id", ""))
		var label: String = id if id != "" else "#%d" % position
		if id == "":
			errors.append("era %d has no id" % position)
		if String(row.get("name", "")) == "":
			errors.append("era %s has no name" % label)
		if not row.has("index"):
			errors.append("era %s has no index" % label)
		elif typeof(row["index"]) != TYPE_INT and typeof(row["index"]) != TYPE_FLOAT:
			errors.append("era %s has a non-numeric index" % label)
		elif int(row["index"]) != position:
			errors.append("era %s declares index %d at position %d"
				% [label, int(row["index"]), position])
		for field in ["base_health", "supply_per_second"]:
			if not row.has(field):
				errors.append("era %s has no %s" % [label, field])
			elif typeof(row[field]) != TYPE_FLOAT and typeof(row[field]) != TYPE_INT:
				errors.append("era %s has a non-numeric %s" % [label, field])
		var roster = row.get("units", [])
		if typeof(roster) != TYPE_ARRAY or (roster as Array).is_empty():
			errors.append("era %s unlocks no units" % label)
		else:
			for unit_id in roster:
				if not units.has(String(unit_id)):
					errors.append("era %s unlocks unknown unit %s" % [label, String(unit_id)])
		var turret: String = String(row.get("turret", ""))
		if turret == "":
			errors.append("era %s has no turret" % label)
		elif not structures.has(turret):
			errors.append("era %s points at unknown structure %s" % [label, turret])


func _read_json(path: String, fatal: bool = true) -> Dictionary:
	if not FileAccess.file_exists(path):
		_note("missing data file: %s" % path, fatal)
		return {}
	var text := FileAccess.get_file_as_string(path)
	# JSON.parse() rather than JSON.parse_string(): the latter pushes an engine error for
	# every malformed file, and a broken data file is a finding to report, not a crash log.
	var json := JSON.new()
	if json.parse(text) != OK:
		_note("%s is not valid JSON (line %d)" % [path, json.get_error_line()], fatal)
		return {}
	if typeof(json.data) != TYPE_DICTIONARY:
		_note("not a JSON object: %s" % path, fatal)
		return {}
	return json.data


func _note(message: String, fatal: bool) -> void:
	if fatal:
		errors.append(message)
	else:
		warnings.append(message)


# --- queries ---------------------------------------------------------------------------

func era_count() -> int:
	return eras.size()


func era(index: int) -> Dictionary:
	if index < 0 or index >= eras.size():
		return {}
	return eras[index]


func era_name(index: int) -> String:
	return era(index).get("name", "Era %d" % index)


func unit(id: String) -> Dictionary:
	return units.get(id, {})


func roster(era_index: int) -> Array:
	## Unit ids unlocked at or below this era, strongest first. The prototype shows the
	## whole unlocked roster rather than only the newest era, so an era-up is an addition
	## rather than a replacement.
	var ids: Array = []
	for row in unit_rows:
		if int(row.get("era_index", 99)) <= era_index:
			ids.append(row["id"])
	ids.sort_custom(func(a, b): return int(unit(a).get("cost", 0)) > int(unit(b).get("cost", 0)))
	return ids


func recruitment() -> Dictionary:
	## What the recruitment bar is built from (REQ-I03): the declared shortcuts, the glyph
	## each role is drawn with, and the card's own geometry. Read from balance.json so a key
	## or a glyph can be changed without touching a script.
	return balance.get("recruitment", {})


func presentation() -> Dictionary:
	## How a moment is shown, not what happens in it (REQ-I04): the era banner's time on
	## screen. Read from balance.json so a duration can be retuned without touching a script,
	## and read by the HUD only, so it can never reach the simulation.
	return balance.get("presentation", {})


func shortcut_for_slot(slot: int) -> String:
	## The key that trains the card in this position of the roster. Position rather than unit,
	## because the same body is sold in more than one era at different prices and two cards
	## that both answer to "2" would be a bar that lies about its own shortcuts.
	var keys: Array = recruitment().get("shortcut_keys", [])
	if slot < 0 or slot >= keys.size():
		return ""
	return String(keys[slot])


func unit_role(unit_id: String) -> String:
	## The role the card names. A ranged row whose splash reaches the balance threshold
	## damages an area, and calling that "ranged" hides what the player is buying.
	var row := unit(unit_id)
	var role := String(row.get("role", ""))
	var siege := float(recruitment().get("siege_splash_radius", 0.0))
	if role == "" or role == "melee" or siege <= 0.0:
		return role
	if float(row.get("splash_radius", 0.0)) < siege:
		return role
	return "siege"


func role_glyph(role: String) -> String:
	## The role as characters. Never an image: a glyph costs no asset and cannot go missing
	## from the export.
	var section := recruitment()
	var glyphs: Dictionary = section.get("role_glyphs", {})
	return String(glyphs.get(role, section.get("fallback_glyph", "?")))


func turret_for_era(era_index: int) -> Dictionary:
	var row := era(era_index)
	var id: String = row.get("turret", "")
	return structures.get(id, {})


func palette_for_era(era_index: int) -> Dictionary:
	## The colours the battlefield is dressed in at this era, keyed by the era id in
	## ages.json so the ladder and the palette cannot drift apart (REQ-I01). A missing row
	## falls back to the first row the file does have: the field then keeps a composition and
	## the smoke suite reports which era has no palette of its own.
	var rows: Dictionary = palette.get("eras", {})
	var id := String(era(era_index).get("id", ""))
	if rows.has(id) and typeof(rows[id]) == TYPE_DICTIONARY:
		return rows[id]
	for key in rows.keys():
		if typeof(rows[key]) == TYPE_DICTIONARY:
			return rows[key]
	return {}


func palette_composition() -> Dictionary:
	## The shape of the backdrop, shared by every era.
	return palette.get("composition", {})


func cycle_info(unit_id: String, cycle: String) -> Dictionary:
	var entry: Dictionary = manifest.get("units", {}).get(unit_id, {})
	return entry.get("cycles", {}).get(cycle, {})


func review_status(unit_id: String, cycle: String) -> String:
	## ACCEPTED or PROVISIONAL. Never "approved": only a human edit in the acceptance
	## record produces ACCEPTED, and the manifest is generated from it (D50, D51).
	return cycle_info(unit_id, cycle).get("status", "MISSING")


func is_provisional(unit_id: String) -> bool:
	return manifest.get("units", {}).get(unit_id, {}).get("provisional", false)


func animation_fps() -> float:
	return float(manifest.get("frames_per_second", 10))


func balance_number(section: String, key: String, fallback: float) -> float:
	return float(balance.get(section, {}).get(key, fallback))
