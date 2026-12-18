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
	"stone_age": "stone",
	"mythic_dawn": "classical",
	"iron_empire": "classical",
	"arcane_empire": "medieval",
	"gunpowder_age": "medieval",
	"industrial_age": "industrial",
	"world_war": "industrial",
	"modern_age": "futuristic",
	"near_future": "futuristic",
	"cyberpunk": "futuristic",
	"orbital": "futuristic",
	"cosmic_age": "futuristic",
}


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
## Paths already reported through `report_missing`, so a per-frame miss names itself once.
static var _reported: Array[String] = []


## The names an era's art may be filed under, in the order they win: its own id first, then
## the delivered age it borrows from (`ERA_ART`). An outside pack is synced under the era's own
## name, so era-specific art takes over the moment it is staged and the borrowed age becomes
## the fallback again - no code change, and no era that half-misses a plate.
static func art_names(era: String) -> Array[String]:
	var names: Array[String] = [era]
	var borrowed := era_art(era)
	if borrowed != era:
		names.append(borrowed)
	return names


static func _era_texture(pattern: String, era: String) -> Texture2D:
	for name in art_names(era):
		var found := _texture(pattern % name)
		if found != null:
			return found
	return null


static func field_plate(era: String) -> Texture2D:
	return _era_texture(FIELD_DIR + "field_%s.png", era)


static func ground_tile(era: String) -> Texture2D:
	return _era_texture(FIELD_DIR + "ground_%s.png", era)


static func mid_layer(era: String) -> Texture2D:
	## A transparent midground layer standing between the plate and the ground band, so the
	## field has a third depth to slide against. Optional by construction: without it the
	## plate alone still fills the frame.
	##
	## An era's own band wins over the borrowed age's, the same rule every other lookup here
	## follows: the generated plates carry their own horizon, and a delivered painted midground
	## over one of them was two art styles in one frame.
	return _era_texture(FIELD_DIR + "mid_%s.png", era)


## The damage states `damage_states` in visuals.json can name, against the file suffixes a
## delivery may carry for them, richest first. A state the delivery has no take for falls back
## to the take below it and finally to the intact drawing: a building that vanishes or grows a
## canvas the moment it is hit is worse than a building that does not look hit yet (REQ-K02).
## The list is the whole rule, so an era with two takes and an era with four are both legal.
const DAMAGE_TAKES := {
	"sound": [""],
	"scored": ["_damaged", ""],
	"broken": ["_severe", "_damaged", ""],
	"destroyed": ["_destroyed", "_severe", "_damaged", ""],
}

## The four frames a delivered turret sheet carries, in the order the package draws them: idle,
## aim, fire, recoil. A sheet is drawn as the mounted turret, one frame at a time.
const TURRET_FRAMES := ["idle", "aim", "fire", "recoil"]


static func structure(kind: String, era: String, damaged: bool = false,
		team: String = "") -> Texture2D:
	## `kind` is "base" or "turret"; `era` is the era id from ages.json; `team` is "orange" for
	## the side that fights under the diamond badge, or "" for the neutral drawing.
	##
	## `damaged` asks for the worn take the delivery ships beside the intact one. The takes are
	## the same canvas size and the same footprint, so a swap at runtime cannot move the
	## building or change what it hides.
	return structure_take(kind, era, "scored" if damaged else "sound", team)


static func structure_take(kind: String, era: String, state: String, team: String = "") -> Texture2D:
	## The drawing for one declared damage state, sided to one team.
	##
	## The lookup walks the era's own name before the age it borrows, and within one name walks
	## the state's takes richest first, each side-suffixed before its neutral form. A staged
	## pack that ships only the intact drawing therefore still answers every state, which is why
	## the four-state data and a two-take delivery can coexist without a missing-file report.
	var team_suffix := "_orange" if team == "orange" else ""
	for name in art_names(era):
		for take in (DAMAGE_TAKES.get(state, DAMAGE_TAKES["sound"]) as Array):
			var tails: Array[String] = [take]
			if team_suffix != "":
				tails = [String(take) + team_suffix, take]
			for tail in tails:
				var found := _texture(STRUCTURE_DIR + "%s_%s%s.png" % [kind, name, tail])
				if found != null:
					return found
	return null


static func turret_sheet(era: String, team: String = "") -> Texture2D:
	## A turret delivered as one sheet of `TURRET_FRAMES` frames rather than as a still. The
	## mounted weapon aims, fires and recoils from this, so it is looked for before the still
	## and falls back to it: a delivery without a sheet draws the turret it always drew.
	var team_suffix := "_orange" if team == "orange" else ""
	for name in art_names(era):
		var tails: Array[String] = [""]
		if team_suffix != "":
			tails = [team_suffix, ""]
		for tail in tails:
			var found := _texture(STRUCTURE_DIR + "turret_%s%s_sheet.png" % [name, tail])
			if found != null:
				return found
	return null


static func effect(file: String) -> Texture2D:
	## A delivered contact effect: a drawn puff, spark, plume or flash (REQ-L06).
	return _texture(VFX_DIR + file)


static func projectile_sprite(file: String) -> Texture2D:
	## A delivered shot. Drawn at the size `visuals.json` declares for its shape, so the art and
	## the silhouette it replaces cannot drift apart.
	return _texture(VFX_DIR + "projectiles/" + file)


static func era_emblem(era: String) -> Texture2D:
	## The era's emblem, for the banner that announces a new age (REQ-K05).
	return _texture(UI_DIR + "icons/era_%s.png" % era_art(era))


static func scenery_prop(era: String) -> Texture2D:
	## A foreground silhouette for the era, drawn in the far band the field already has.
	return _texture(FIELD_DIR + "scenery_%s_prop.png" % era_art(era))


static func menu_keyart() -> Texture2D:
	return _texture(UI_DIR + "menu_keyart.png")


static func missing() -> Array[String]:
	return _missing


static func is_test_run() -> bool:
	## A suite launches this project with `--script res://tests/...`; a player's build never
	## does. That is the only reliable difference between "nobody looked at the art" and "the
	## harness is asserting about it", so it is what decides whether a miss is reported.
	var args := OS.get_cmdline_args()
	return args.has("--script")


static func report_missing() -> void:
	## A texture that could not be read is not fatal by design - the caller keeps a drawn shape.
	## Silence was the defect: a missing plate or icon degraded the field and said nothing.
	## Reported once per path, and only outside a suite, so the suites' own assertions about
	## `missing()` stay the authority there.
	if is_test_run() or _missing.is_empty():
		return
	for path in _missing:
		if _reported.has(path):
			continue
		_reported.append(path)
		push_error("art: %s is missing; the field or HUD falls back to a drawn shape" % path)


static func clear_cache() -> void:
	## Used by the tests: a cached null would hide a file that appeared after the first ask.
	_cache.clear()
	_missing.clear()
	_reported.clear()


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
