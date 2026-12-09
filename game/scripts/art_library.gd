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

const FIELD_DIR := "res://assets/battlefield/"
const STRUCTURE_DIR := "res://assets/structures/"
const UI_DIR := "res://assets/ui/"

## Loaded textures by path. A miss is cached as null on purpose: a scan of a running match
## must not re-stat the filesystem every frame.
static var _cache: Dictionary = {}
## Textures that were asked for and could not be read, for the report to name.
static var _missing: Array[String] = []


static func field_plate(era: String) -> Texture2D:
	return _texture(FIELD_DIR + "field_%s.png" % era)


static func ground_tile(era: String) -> Texture2D:
	return _texture(FIELD_DIR + "ground_%s.png" % era)


static func mid_layer(era: String) -> Texture2D:
	## A transparent midground layer standing between the plate and the ground band, so the
	## field has a third depth to slide against. Optional by construction: without it the
	## plate alone still fills the frame.
	return _texture(FIELD_DIR + "mid_%s.png" % era)


static func structure(kind: String, era: String) -> Texture2D:
	## `kind` is "base" or "turret"; `era` is the era id from ages.json.
	return _texture(STRUCTURE_DIR + "%s_%s.png" % [kind, era])


static func menu_keyart() -> Texture2D:
	return _texture(UI_DIR + "menu_keyart.png")


static func missing() -> Array[String]:
	return _missing


static func clear_cache() -> void:
	## Used by the tests: a cached null would hide a file that appeared after the first ask.
	_cache.clear()
	_missing.clear()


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
