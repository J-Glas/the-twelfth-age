extends RefCounted
class_name ArtLibrary

## Where the playable view finds its illustration (REQ-L01).
##
## The game ships two kinds of picture for the same thing: the drawn shapes in
## `game/data/visuals.json` and `game/data/palette.json`, and bitmaps staged by
## `pipelines/phase05_prepare.py` and `pipelines/phase06_prepare.py`, entering the project
## through `scripts/sync_game_assets.py`. This class is the only place that decides which of
## the two a frame gets, so a missing or unreadable bitmap cannot break a match: every lookup
## returns `null` and the caller keeps the shape it can draw.
##
## Nothing here is a rule. A texture is never measured, never read for a hit box, and its
## absence never changes the simulation.
##
## ERA_ART maps an era id to the delivered age whose plates, palettes and structures it uses.
## The three prototype eras (Mythic Dawn, Arcane Empire, Orbital) were named after the art
## was delivered under the five age names, and re-exporting a whole environment per era is a
## milestone of its own; without this table every era would fall back to drawn polygons, which
## is the placeholder the art direction exists to avoid. An entry here is a declared
## borrowing, and `tests/asset_integrity.py` still holds the file it borrows to be present.
const ERA_ART := {
	"mythic_dawn": "mythic_dawn",
	"arcane_empire": "medieval",
	"orbital": "futuristic",
}

## The age whose art an era borrows when its own file is not staged. M4 is forging one era at a
## time: Mythic Dawn has its own plate, midground and ground band now, and its structures and
## emblem are still the delivered classical take. Asking for the era first and the borrowed age
## second means an era can be half re-dressed while every lookup still resolves.
const ERA_BORROWED := {
	"mythic_dawn": "classical",
	"arcane_empire": "medieval",
	"orbital": "futuristic",
}


static func era_names(era: String) -> Array[String]:
	## The era's own name first, then the age it borrows from if that is a different word.
	var names: Array[String] = [era]
	var borrowed := String(ERA_BORROWED.get(era, era))
	if borrowed != era:
		names.append(borrowed)
	return names


static func era_art(era: String) -> String:
	return String(ERA_ART.get(era, era))

const FIELD_DIR := "res://assets/battlefield/"
const STRUCTURE_DIR := "res://assets/structures/"
const UI_DIR := "res://assets/ui/"
const VFX_DIR := "res://assets/vfx/"

## Loaded textures by path. A miss is cached as null on purpose: a scan of a running match
## must not re-stat the filesystem every frame.
static var _cache: Dictionary = {}
## Textures that were asked for and could not be read, for the report to name.
static var _missing: Array[String] = []


static func field_plate(era: String) -> Texture2D:
	return _first(FIELD_DIR + "field_%s.png", era)


static func ground_tile(era: String) -> Texture2D:
	return _first(FIELD_DIR + "ground_%s.png", era)


static func mid_layer(era: String) -> Texture2D:
	## A transparent midground layer standing between the plate and the ground band, so the
	## field has a third depth to slide against. Optional by construction: without it the
	## plate alone still fills the frame.
	return _first(FIELD_DIR + "mid_%s.png", era)


static func structure_path(kind: String, era: String, damaged: bool = false) -> String:
	## The relative path `structure()` will read, in the order it reads them, so a caller that
	## has to name the file - a test, a manifest, a report - cannot name a different one.
	var names := era_names(era)
	for name in names:
		for suffix in (["_damaged"] if damaged else []):
			var worn := "structures/%s_%s%s.png" % [kind, name, suffix]
			if ResourceLoader.exists("res://assets/" + worn):
				return worn
	for name in names:
		var intact := "structures/%s_%s.png" % [kind, name]
		if ResourceLoader.exists("res://assets/" + intact):
			return intact
	return "structures/%s_%s.png" % [kind, String(names[names.size() - 1])]


static func structure(kind: String, era: String, damaged: bool = false) -> Texture2D:
	## `kind` is "base" or "turret"; `era` is the era id from ages.json.
	##
	## `damaged` asks for the worn take the studio delivered beside the intact one. The two are
	## the same canvas size and the same footprint, so a swap at runtime cannot move the
	## building or change what it hides; a missing damaged take falls back to the intact one
	## rather than to a grown silhouette, because a building that vanishes when it is hit is
	## worse than a building that does not look hit yet.
	if damaged:
		var worn := _first(STRUCTURE_DIR + "%s_%%s_damaged.png" % kind, era)
		if worn != null:
			return worn
	return _first(STRUCTURE_DIR + "%s_%%s.png" % kind, era)


static func effect(file: String) -> Texture2D:
	## A delivered contact effect: a drawn puff, spark, plume or flash (REQ-L06).
	return _texture(VFX_DIR + file)


static func projectile_sprite(file: String) -> Texture2D:
	## A delivered shot. Drawn at the size `visuals.json` declares for its shape, so the art and
	## the silhouette it replaces cannot drift apart.
	return _texture(VFX_DIR + "projectiles/" + file)


static func era_emblem(era: String) -> Texture2D:
	## The era's emblem, for the banner that announces a new age (REQ-K05).
	return _first(UI_DIR + "icons/era_%s.png", era)


static func scenery_prop(era: String) -> Texture2D:
	## A foreground silhouette for the era, drawn in the far band the field already has.
	return _first(FIELD_DIR + "scenery_%s_prop.png", era)


static func menu_keyart() -> Texture2D:
	return _texture(UI_DIR + "menu_keyart.png")


static func missing() -> Array[String]:
	return _missing


static func clear_cache() -> void:
	## Used by the tests: a cached null would hide a file that appeared after the first ask.
	_cache.clear()
	_missing.clear()


static func _first(pattern: String, era: String) -> Texture2D:
	## Ask for the era's own file, then for the age it borrows, and take the first that exists.
	## A missing file still returns null and the caller keeps its drawn fallback.
	for name in era_names(era):
		var found := _texture(pattern % name)
		if found != null:
			return found
	return null


static func _texture(path: String) -> Texture2D:
	if _cache.has(path):
		return _cache[path]
	var found: Texture2D = null
	if ResourceLoader.exists(path):
		found = load(path) as Texture2D
	if found == null and not _missing.has(path):
		_missing.append(path)
	_cache[path] = found
	return found
