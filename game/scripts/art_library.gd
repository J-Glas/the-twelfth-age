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
const VFX_DIR := "res://assets/vfx/"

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


static func structure(kind: String, era: String, damaged: bool = false) -> Texture2D:
	## `kind` is "base" or "turret"; `era` is the era id from ages.json.
	##
	## `damaged` asks for the worn take the studio delivered beside the intact one. The two are
	## the same canvas size and the same footprint, so a swap at runtime cannot move the
	## building or change what it hides; a missing damaged take falls back to the intact one
	## rather than to a grown silhouette, because a building that vanishes when it is hit is
	## worse than a building that does not look hit yet.
	if damaged:
		var worn := _texture(STRUCTURE_DIR + "%s_%s_damaged.png" % [kind, era])
		if worn != null:
			return worn
	return _texture(STRUCTURE_DIR + "%s_%s.png" % [kind, era])


static func effect(file: String) -> Texture2D:
	## A delivered contact effect: a drawn puff, spark, plume or flash (REQ-L06).
	return _texture(VFX_DIR + file)


static func projectile_sprite(file: String) -> Texture2D:
	## A delivered shot. Drawn at the size `visuals.json` declares for its shape, so the art and
	## the silhouette it replaces cannot drift apart.
	return _texture(VFX_DIR + "projectiles/" + file)


static func era_emblem(era: String) -> Texture2D:
	## The era's emblem, for the banner that announces a new age (REQ-K05).
	return _texture(UI_DIR + "icons/era_%s.png" % era)


static func scenery_prop(era: String) -> Texture2D:
	## A foreground silhouette for the era, drawn in the far band the field already has.
	return _texture(FIELD_DIR + "scenery_%s_prop.png" % era)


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
