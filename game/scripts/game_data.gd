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
const REQUIRED_BALANCE_SECTIONS := ["economy", "match", "battlefield", "ai", "base", "fx", "combat"]

## The multiplier a damage exchange uses when the data does not declare one. It is the
## mathematical identity and not a tuning value: an undeclared pair is a data error that
## `_validate_combat()` names at load, and the fallback only stops that error from turning
## into a zero-damage battlefield on the way to being reported (REQ-H07).
const NO_MULTIPLIER := 1.0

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
## The drawn silhouettes of the things that are not units: a base, a turret and a projectile
## per era (REQ-K01..REQ-K03). Visual data, read non-fatally for the same reason as the
## palette: a missing silhouette costs the field a shape, not the match (REQ-B09).
var visuals: Dictionary = {}
var eras: Array = []
var unit_rows: Array = []
var structure_rows: Array = []
var units: Dictionary = {}
var structures: Dictionary = {}
## One active era special per era (docs/GAME_DESIGN_SPEC.md §2): cost, cooldown and the
## strike pattern. Read here so the battle and the HUD cannot disagree about when an ability
## is available; a missing file leaves the roster playable with no special rather than
## refusing to start.
var specials: Dictionary = {}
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
	visuals = _read_json("%s/visuals.json" % data_dir, false)
	eras = _rows(_read_json("%s/ages.json" % data_dir), "eras")
	unit_rows = _rows(_read_json("%s/units.json" % data_dir), "units")
	structure_rows = _rows(_read_json("%s/structures.json" % data_dir), "structures")
	specials = _read_json("%s/specials.json" % data_dir, false)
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
	_validate_combat()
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


func _validate_combat() -> void:
	## Every row declares what its blows count as and what its own body counts as, and the
	## pair has a declared multiplier (REQ-H07, D73). An undeclared type is not refused for
	## tidiness: it would multiply by the identity, which is a counter that quietly does
	## nothing - exactly the kind of silent no-op this data layer exists to name instead.
	var section: Dictionary = balance.get("combat", {})
	if typeof(section) != TYPE_DICTIONARY:
		return
	var attack_types: Array = section.get("attack_types", [])
	var armor_classes: Array = section.get("armor_classes", [])
	var multipliers: Dictionary = section.get("multipliers", {})
	if attack_types.is_empty():
		errors.append("combat declares no attack types")
	if armor_classes.is_empty():
		errors.append("combat declares no armor classes")
	# Nothing below can be judged against a vocabulary that does not exist: every row would
	# report the same two complaints and the real ones would be buried in the cascade.
	if attack_types.is_empty() or armor_classes.is_empty():
		return
	for key in ["default_attack_type", "default_armor_class"]:
		var declared: String = String(section.get(key, ""))
		if declared == "":
			errors.append("combat declares no %s" % key)
		elif key == "default_attack_type" and not attack_types.has(declared):
			errors.append("combat default attack type %s is not declared" % declared)
		elif key == "default_armor_class" and not armor_classes.has(declared):
			errors.append("combat default armor class %s is not declared" % declared)
	for kind in [["unit", unit_rows], ["structure", structure_rows]]:
		var label: String = kind[0]
		for row in kind[1]:
			if typeof(row) != TYPE_DICTIONARY:
				continue
			var id: String = String(row.get("id", ""))
			var attack: String = String(row.get("attack_type", ""))
			var armor: String = String(row.get("armor_class", ""))
			if not attack_types.has(attack):
				errors.append("%s %s has an undeclared attack_type '%s'" % [label, id, attack])
			if not armor_classes.has(armor):
				errors.append("%s %s has an undeclared armor_class '%s'" % [label, id, armor])
			var row_multipliers = multipliers.get(attack, {})
			if typeof(row_multipliers) != TYPE_DICTIONARY or not row_multipliers.has(armor):
				errors.append("%s %s attacks into a pair with no declared multiplier (%s vs %s)"
					% [label, id, attack, armor])
			# An optional `preferred_target` names the armour class a body prefers to hit.
			# It must be empty or a declared class: a typo would read as no preference and
			# turn the row's counter into a silent no-op, the same failure mode as an
			# undeclared type above.
			if row.has("preferred_target"):
				var preferred: String = String(row.get("preferred_target", ""))
				if preferred != "" and not armor_classes.has(preferred):
					errors.append("%s %s prefers an undeclared armour class '%s'"
						% [label, id, preferred])
	# The score a declared preference subtracts from a candidate in battle.gd's
	# `_acquire_target` has to be a positive number. Zero, a missing key or a typo'd value
	# would all read as "no preference" while the row still declares one.
	if not section.has("target_preference_bonus"):
		errors.append("combat declares no target_preference_bonus")
	else:
		var bonus = section["target_preference_bonus"]
		if typeof(bonus) != TYPE_FLOAT and typeof(bonus) != TYPE_INT:
			errors.append("combat target_preference_bonus is not a number")
		elif float(bonus) <= 0.0:
			errors.append("combat target_preference_bonus is not positive: %s" % str(bonus))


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
		elif int((structures[turret] as Dictionary).get("era_index", -1)) != position:
			errors.append("era %s default turret %s belongs to another era" % [label, turret])
		# The era's turret choices (issue #170): exactly three distinct ids, every one a
		# defined structure of this era, so the selection a player is offered after
		# advancing can never name another era's turret. The default `turret_for_era`
		# returns must be one of those three: the `turret` field names it, list position
		# never does, so reordering `turrets` cannot silently change the Q/AI purchase.
		var turret_choices = row.get("turrets", [])
		if typeof(turret_choices) != TYPE_ARRAY:
			errors.append("era %s turrets is not a list" % label)
		else:
			if turret_choices.size() != 3:
				errors.append("era %s declares %d turret choices, expected exactly 3"
					% [label, turret_choices.size()])
			var seen_choices: Dictionary = {}
			for choice_id in turret_choices:
				var choice: String = String(choice_id)
				if seen_choices.has(choice):
					errors.append("era %s offers turret %s twice" % [label, choice])
				seen_choices[choice] = true
				if not structures.has(choice):
					errors.append("era %s offers unknown turret %s" % [label, choice])
				elif int((structures[choice] as Dictionary).get("era_index", -1)) != position:
					errors.append("era %s offers turret %s from another era" % [label, choice])
			if turret != "" and structures.has(turret) and not turret_choices.has(turret):
				errors.append("era %s default turret %s is not one of its 3 turret choices"
					% [label, turret])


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
	## Unit ids of exactly this era, dearest first (issue #170): an era offers its own
	## three units and no others, so advancing replaces the roster instead of adding to
	## it - the bar showed nine cards at the final era while the owner expected three.
	## The dearest-first order is the one the existing AI and card code already read, so
	## only the filter changes, never the choice a non-counter-aware side makes.
	var ids: Array = []
	for row in unit_rows:
		if int(row.get("era_index", 99)) == era_index:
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


func role_label(role: String) -> String:
	## The display name for a role id: "Heavy" for `siege`, and so on. The spec's vocabulary,
	## read from data so the rule, the guide and the card cannot disagree (REQ-I03).
	var labels: Dictionary = recruitment().get("role_labels", {})
	return String(labels.get(role, role))


func role_glyph(role: String) -> String:
	## The role as characters. Never an image: a glyph costs no asset and cannot go missing
	## from the export.
	var section := recruitment()
	var glyphs: Dictionary = section.get("role_glyphs", {})
	return String(glyphs.get(role, section.get("fallback_glyph", "?")))


func special_for_era(era_index_value: int) -> Dictionary:
	## The era special unlocked at or below this era: the one the ladder has reached. An empty
	## dictionary means there is no ability to fire, which the HUD states instead of drawing a
	## button that does nothing.
	var found: Dictionary = {}
	for row in (specials.get("specials", []) as Array):
		if typeof(row) != TYPE_DICTIONARY:
			continue
		if int(row.get("era_index", 99)) <= era_index_value:
			found = row
	return found


func special(id: String) -> Dictionary:
	for row in (specials.get("specials", []) as Array):
		if typeof(row) == TYPE_DICTIONARY and String(row.get("id", "")) == id:
			return row
	return {}


func turrets_for_era(era_index: int) -> Array:
	## The turret choices of exactly this era, in the order ages.json declares them
	## (issue #170): three choices while advancing, never another era's turret and never
	## a cumulative list. A data set without a `turrets` list falls back to the era's
	## single `turret`, and one without either falls back to the structures declaring
	## this era, so every reader sees the same choices.
	var row := era(era_index)
	var ids: Array = []
	var declared = row.get("turrets", [])
	if typeof(declared) == TYPE_ARRAY and not (declared as Array).is_empty():
		ids = declared.duplicate()
	elif String(row.get("turret", "")) != "":
		ids = [String(row.get("turret", ""))]
	else:
		for structure in structure_rows:
			if int(structure.get("era_index", -1)) == era_index:
				ids.append(String(structure.get("id", "")))
	var choices: Array = []
	for id in ids:
		var found: Dictionary = structures.get(String(id), {})
		if not found.is_empty() and not choices.has(found):
			choices.append(found)
	return choices


func turret_for_era(era_index: int) -> Dictionary:
	## The era's default turret: the row the era's `turret` field names, which
	## `_validate_eras` requires to be one of exactly three declared `turrets`.
	## List position is never the contract, so reordering `turrets` in ages.json
	## cannot change the purchase. Readers that buy without choosing (Q, the AI,
	## the golden scenario) all resolve through here and keep buying that row.
	## An era whose named default is not among its declared choices is invalid
	## data (already an error at load), so this returns {} instead of quietly
	## buying whichever choice happens to sit first.
	var row := era(era_index)
	var default_id := String(row.get("turret", ""))
	if default_id == "":
		return {}
	var declared = row.get("turrets", [])
	if typeof(declared) == TYPE_ARRAY and not (declared as Array).is_empty() \
			and not (declared as Array).has(default_id):
		return {}
	return structures.get(default_id, {})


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


func visuals_for_era(era_index: int) -> Dictionary:
	## The base and turret silhouettes for one era. Keyed by the era id from ages.json, the same
	## way the palette is, so the ladder and the shapes cannot drift apart (REQ-K01, REQ-K02).
	var era: Dictionary = era(era_index)
	var rows: Dictionary = visuals.get("eras", {})
	return rows.get(String(era.get("id", "")), {})


func projectile_style(unit_id: String) -> String:
	## The projectile a unit fires, declared centrally so no script invents one (REQ-K03).
	var rows: Dictionary = visuals.get("projectiles", {})
	return String((rows.get("by_unit", {}) as Dictionary).get(unit_id, "plain"))


func projectile_shape(style: String) -> Dictionary:
	var rows: Dictionary = visuals.get("projectiles", {})
	return (rows.get("shapes", {}) as Dictionary).get(style, {})


func projectile_sprite(unit_id: String, style: String) -> String:
	## The delivered drawing for a shot, or "" when the family has none. A unit's own override
	## wins over its weapon family (REQ-K03).
	var rows: Dictionary = visuals.get("projectiles", {})
	var by_unit: Dictionary = rows.get("sprite_by_unit", {})
	if by_unit.has(unit_id):
		return String(by_unit[unit_id])
	var sprites: Dictionary = rows.get("sprites", {})
	return String(sprites.get(style, ""))


func fx_sprite(kind: String) -> Dictionary:
	## The delivered effect drawing for a kind, with the size it is drawn at, or {} for a kind
	## that keeps its procedural particles (REQ-L06).
	return (visuals.get("fx", {}).get("sprites", {}) as Dictionary).get(kind, {})


func scenery_sprite(era_index_value: int) -> Dictionary:
	## The era's delivered scenery prop and its size, or {} when the field draws the silhouette
	## in `eras.<id>.scenery` instead.
	var era_id := String(era(era_index_value).get("id", ""))
	var rows: Dictionary = visuals.get("scenery_sprites", {}).get("eras", {})
	return rows.get(era_id, {})


func melee_impact(unit_id: String) -> String:
	## The family of material a hand blow belongs to: "blunt" for a club or a shoulder-charged
	## cannon, "edged" for everything else. Declared in visuals.json beside the projectile
	## shapes, and derived from the weapon each unit's art brief names (REQ-L06).
	var rows: Dictionary = (visuals.get("melee_impact", {}) as Dictionary).get("by_unit", {})
	return String((rows as Dictionary).get(unit_id, "edged"))


func palette_composition() -> Dictionary:
	## The shape of the backdrop, shared by every era.
	return palette.get("composition", {})


func sheet_of(unit_id: String) -> String:
	## The delivered sheet a unit draws with: its own name, or the one its row borrows through
	## `art` until era-specific art ships. The manifest, the frame counts and the review status
	## all key on the sheet, not on the prototype name.
	var alias := String(unit(unit_id).get("art", ""))
	return alias if alias != "" else unit_id


func cycle_info(unit_id: String, cycle: String) -> Dictionary:
	var entry: Dictionary = manifest.get("units", {}).get(sheet_of(unit_id), {})
	return entry.get("cycles", {}).get(cycle, {})


func review_status(unit_id: String, cycle: String) -> String:
	## ACCEPTED or PROVISIONAL. Never "approved": only a human edit in the acceptance
	## record produces ACCEPTED, and the manifest is generated from it (D50, D51).
	return cycle_info(unit_id, cycle).get("status", "MISSING")


func is_provisional(unit_id: String) -> bool:
	return manifest.get("units", {}).get(sheet_of(unit_id), {}).get("provisional", false)


func animation_fps() -> float:
	return float(manifest.get("frames_per_second", 10))


func balance_number(section: String, key: String, fallback: float) -> float:
	# A `.get(section, {})` default allocates a fresh Dictionary on every call, and this is
	# on the per-frame path (unit depth via `_lane_z`, several times per unit per frame).
	var rows: Dictionary = balance.get(section)
	if rows == null:
		return fallback
	return float(rows.get(key, fallback))


func difficulty_tiers() -> Array:
	## The five-tier ladder (docs/GAME_DESIGN_SPEC.md §3), in the order it is climbed. The list
	## is data so a tier is a JSON edit and not a branch in the battlefield, and so a test can
	## assert the spec's names without reading the AI's code.
	return balance.get("difficulty", {}).get("tiers", [])


func difficulty_tier(id: String) -> Dictionary:
	## One tier by id, or an empty dictionary for an id the data does not declare. The caller
	## decides what an unknown id means; here it is honest and says "nothing".
	for row in difficulty_tiers():
		if String(row.get("id", "")) == id:
			return row
	return {}


func difficulty_default() -> String:
	## The tier a match runs at when nobody chose one.
	return String(balance.get("difficulty", {}).get("default", ""))


func combat() -> Dictionary:
	## Attack types, armour classes and the multiplier between them (REQ-H07, D73). Read from
	## balance.json under `combat` so the vocabulary and every number in it are data: a
	## counter is adopted here and measured by the duel matrix, not written into a script.
	return balance.get("combat", {})


func default_attack_type() -> String:
	return String(combat().get("default_attack_type", ""))


func attack_multiplier(attack_type: String, armor_class: String) -> float:
	## What one attack type's damage is multiplied by against one armour class. An empty
	## type means "the data's default", which is how a base, a turret or a suite's forced
	## damage is scored without every caller having to name a type. On the delivered roster
	## this is the identity for every pair, so asking the question changed no duel; what it
	## buys is that the answer is now expressible (REQ-H07).
	var section := combat()
	var attack := attack_type if attack_type != "" else default_attack_type()
	var armor := armor_class if armor_class != "" else String(
		section.get("default_armor_class", ""))
	var row = section.get("multipliers", {}).get(attack, {})
	if typeof(row) != TYPE_DICTIONARY:
		return NO_MULTIPLIER
	var value = row.get(armor, null)
	if typeof(value) != TYPE_FLOAT and typeof(value) != TYPE_INT:
		return NO_MULTIPLIER
	return float(value)
