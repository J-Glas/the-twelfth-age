extends RefCounted
class_name GameData

## Read-only access to the data that defines the game: eras, units, structures, balance
## and the art review manifest.
##
## There is no autoload. A headless test that runs a bare MainLoop never instantiates
## autoloads, and a game whose data layer only works when the scene tree is fully started
## is a game that cannot be verified. `GameData.shared()` loads once per process and is
## safe from any entry point (D47, D48).

const DATA_DIR := "res://data"
const MANIFEST_PATH := "res://assets/units/units_manifest.json"

static var _shared: GameData

var balance: Dictionary = {}
var eras: Array = []
var unit_rows: Array = []
var structure_rows: Array = []
var units: Dictionary = {}
var structures: Dictionary = {}
var manifest: Dictionary = {}
var errors: PackedStringArray = []


static func shared() -> GameData:
	if _shared == null:
		_shared = GameData.new()
		_shared.load_all()
	return _shared


func load_all() -> bool:
	errors.clear()
	balance = _read_json("%s/balance.json" % DATA_DIR)
	eras = _read_json("%s/ages.json" % DATA_DIR).get("eras", [])
	unit_rows = _read_json("%s/units.json" % DATA_DIR).get("units", [])
	structure_rows = _read_json("%s/structures.json" % DATA_DIR).get("structures", [])
	manifest = _read_json(MANIFEST_PATH)

	units.clear()
	for row in unit_rows:
		var id: String = row.get("id", "")
		if id == "":
			errors.append("unit row without an id")
			continue
		units[id] = row

	structures.clear()
	for row in structure_rows:
		structures[row.get("id", "")] = row

	if balance.is_empty():
		errors.append("balance.json did not load")
	if eras.is_empty():
		errors.append("ages.json has no eras")
	if units.is_empty():
		errors.append("units.json has no units")
	return errors.is_empty()


func _read_json(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		errors.append("missing data file: %s" % path)
		return {}
	var text := FileAccess.get_file_as_string(path)
	var parsed = JSON.parse_string(text)
	if typeof(parsed) != TYPE_DICTIONARY:
		errors.append("not a JSON object: %s" % path)
		return {}
	return parsed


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


func turret_for_era(era_index: int) -> Dictionary:
	var row := era(era_index)
	var id: String = row.get("turret", "")
	return structures.get(id, {})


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
