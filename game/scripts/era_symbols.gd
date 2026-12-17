extends RefCounted
class_name EraSymbols

## The twelve era symbols (issue #235): one distinct pixel glyph per era, worn by the
## celebration banner, the persistent era chips and the era button, so an era reads the
## same everywhere it appears. The glyphs are procedural pixel art in the same ink
## language as `battle_fx.gd` (x = rim, @ = accent, + = lit, - = shade), baked at an
## integer scale with nearest filtering — no bulk asset regeneration, and a missing
## glyph degrades to the era's accent disc rather than to nothing.
##
## The symbol id and accent colour are data (`game/data/ages.json`, per era); the
## German era name is read from the guide strings the eras page already ships, so the
## banner's second line cannot drift from the encyclopedia. Colours for the enemy
## warning stay blue/orange + words (colourblind-safe, never red/green).

const GUIDE_STRINGS := "res://data/guide/guide_strings.json"
const BAKE_SCALE := 6
const RIM := Color(0.05, 0.05, 0.08, 1.0)
const PLAYER_BLUE := Color(0.42, 0.64, 1.0)
const ENEMY_ORANGE := Color(1.0, 0.66, 0.32)

## Fallbacks in ladder order, used only when an era row forgets to declare its own.
const FALLBACK_SYMBOLS := [
	"flint", "sun", "shield", "rune", "bomb", "gear",
	"star", "wing", "drone", "chip", "planet", "vortex",
]
const FALLBACK_ACCENT_HEX := [
	"#c8a165", "#e8b64c", "#a8b8c4", "#b48ce8", "#e07b40", "#9aa84f",
	"#8a9ab0", "#4cc38a", "#38c8d8", "#ff4fd8", "#5aa8ff", "#9a6bff",
]

## One glyph per symbol id, 11x11. `x` rim, `@` accent, `+` lit shade, `-` dark shade.
const GLYPHS := {
	"flint": [
		".....x.....",
		"....x@x....",
		"....x@+x...",
		"...x@+@x...",
		"...x@+@x...",
		"..x@+@@@x..",
		"..x@+@@@x..",
		".x@+@@@+@x.",
		".x-------x.",
		"..xxxxxxx..",
		"...........",
	],
	"sun": [
		"x....x....x",
		".x..x@x..x.",
		"..x@@@+@x..",
		".x@+++++@x.",
		"x@@+++++@@x",
		"x@@++@++@@x",
		"x@@+++++@@x",
		".x@+++++@x.",
		"..x@@@+@x..",
		".x..x@x..x.",
		"x....x....x",
	],
	"shield": [
		"xxxxxxxxxxx",
		"x@+++++++@x",
		"x@++@@@++@x",
		".x@+@@@+@x.",
		".x@+@@@+@x.",
		"..x@+++@x..",
		"..x@+++@x..",
		"...x@+@x...",
		"...x@@@x...",
		"....x@x....",
		".....x.....",
	],
	"rune": [
		".....x.....",
		"....x@x....",
		"...x@+@x...",
		"..x@+++@x..",
		".x@++@++@x.",
		"x@+++@+++@x",
		".x@++@++@x.",
		"..x@+++@x..",
		"...x@+@x...",
		"....x@x....",
		".....x.....",
	],
	"bomb": [
		".........x.",
		"......x@+x.",
		".....x++x..",
		"....xxxx...",
		"..xxxxxxxx.",
		".x@@@+++@@x",
		".x@+++++@x.",
		"x@++@@@++@x",
		"x@+@@@@@+@x",
		".x@+@@@+@x.",
		"..xxxxxxx..",
	],
	"gear": [
		"....x@x....",
		"....x@x....",
		"..xxxxxxxx.",
		".x@++++++@x",
		"xx@+xxx+@xx",
		"x@+x@@@x+@x",
		"xx@+xxx+@xx",
		".x@++++++@x",
		"..xxxxxxxx.",
		"....x@x....",
		"....x@x....",
	],
	"star": [
		".....x.....",
		".....x.....",
		"....x@x....",
		"....x@x....",
		"xxxxxxxxxxx",
		".x@++@++@x.",
		".x@++@++@x.",
		"..x@+@+@x..",
		"..x@...@x..",
		".x@.....@x.",
		".x.......x.",
	],
	"wing": [
		".....x.....",
		"....x@x....",
		"....x@x....",
		"...x@+@x...",
		"..x@+++@x..",
		"x@++@@@++@x",
		"xx@++@++@xx",
		"..x@+++@x..",
		"...x@+@x...",
		"..x@+@+@x..",
		".x..x.x..x.",
	],
	"drone": [
		"xx.......xx",
		"x+x.....x+x",
		".xx..x..xx.",
		"...x@@@x...",
		"..x@+++@x..",
		".x@++@++@x.",
		"..x@+++@x..",
		"...x@@@x...",
		".xx..x..xx.",
		"x+x.....x+x",
		"xx.......xx",
	],
	"chip": [
		"..xxxxxxx..",
		".x@+++++@x.",
		"x@++@@@++@x",
		"x@+@...@+@x",
		"x@+@...@+@x",
		"x@+@.@.@+@x",
		"x@+@...@+@x",
		"x@++@@@++@x",
		".x@+++++@x.",
		"..xxxxxxx..",
		"...........",
	],
	"planet": [
		"...........",
		"....xxx....",
		"..xx+++xx..",
		".x@+++++@x.",
		"x@++@@@++@x",
		"x@@@+++@@@x",
		".x@+@@@+@x.",
		"..x@+++@x..",
		"...xxxxx...",
		"...........",
		"...........",
	],
	"vortex": [
		"..xxxxxx...",
		".x@+++@@x..",
		"x@++..@+@x.",
		"x@+.@@.+@x.",
		"x@+@++@+@x.",
		"x@++@@++@x.",
		".x@+..++@x.",
		"..x@+++@x..",
		"...xxxxx...",
		"...........",
		"...........",
	],
}

const WARNING_GLYPH := [
	".....x.....",
	"....x@x....",
	"....x@x....",
	"...x@+@x...",
	"...x@+@x...",
	"..x@+@+@x..",
	"..x@+@+@x..",
	".x@++@++@x.",
	".x@+++++@x.",
	"xxxxxxxxxxx",
	"...........",
]

static var _textures: Dictionary = {}
static var _warning_texture: Texture2D = null
static var _guide_cache: Dictionary = {}
static var _guide_loaded := false


static func _era_row(era_index: int) -> Dictionary:
	return GameData.shared().era(era_index)


static func symbol_id(era_index: int) -> String:
	var declared := String(_era_row(era_index).get("symbol", ""))
	if declared != "" and GLYPHS.has(declared):
		return declared
	if era_index >= 0 and era_index < FALLBACK_SYMBOLS.size():
		return String(FALLBACK_SYMBOLS[era_index])
	return "sun"


static func accent_color(era_index: int) -> Color:
	var declared := String(_era_row(era_index).get("accent", ""))
	if declared != "":
		var parsed := Color.html(declared)
		# Color.html returns black for garbage input in Godot 4; treat a declared
		# "#000000" as the only legitimate black and everything unparsable as missing.
		if declared != "#000000" and parsed != Color(0, 0, 0, 0):
			return parsed
	if era_index >= 0 and era_index < FALLBACK_ACCENT_HEX.size():
		return Color.html(String(FALLBACK_ACCENT_HEX[era_index]))
	return PLAYER_BLUE


static func name_de(era_index: int) -> String:
	var era_id := String(_era_row(era_index).get("id", ""))
	if era_id == "":
		return ""
	_load_guide()
	var de: Dictionary = _guide_cache.get("de", {})
	var name := String(de.get("era.%s.name" % era_id, ""))
	if name != "":
		return name
	return String(_era_row(era_index).get("name", ""))


static func _load_guide() -> void:
	if _guide_loaded:
		return
	_guide_loaded = true
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(GUIDE_STRINGS))
	if typeof(parsed) != TYPE_DICTIONARY:
		return
	var strings: Dictionary = (parsed as Dictionary).get("strings", {})
	if typeof(strings) == TYPE_DICTIONARY:
		_guide_cache = strings


static func spectacle(era_index: int) -> int:
	## Ages 10-12 (indices 9-11) celebrate bigger than the standard era-up.
	return 2 if era_index >= 9 else 1


static func is_late(era_index: int) -> bool:
	return era_index >= 9


static func texture(era_index: int) -> Texture2D:
	var key := "era_%d_%s" % [era_index, symbol_id(era_index)]
	if _textures.has(key):
		return _textures[key]
	var tint := accent_color(era_index)
	var baked := _bake(GLYPHS.get(symbol_id(era_index), []), tint)
	_textures[key] = baked
	return baked


static func warning_texture() -> Texture2D:
	if _warning_texture == null:
		_warning_texture = _bake(WARNING_GLYPH, ENEMY_ORANGE)
	return _warning_texture


static func _bake(rows: Array, tint: Color) -> Texture2D:
	var height := rows.size()
	var width := 0
	for line in rows:
		width = maxi(width, String(line).length())
	var image := Image.create(width * BAKE_SCALE, height * BAKE_SCALE, false, Image.FORMAT_RGBA8)
	image.fill(Color(0, 0, 0, 0))
	for y in range(height):
		var line := String(rows[y])
		for x in range(line.length()):
			var ink := _ink(line[x], tint)
			if ink.a <= 0.0:
				continue
			for sy in range(BAKE_SCALE):
				for sx in range(BAKE_SCALE):
					image.set_pixel(x * BAKE_SCALE + sx, y * BAKE_SCALE + sy, ink)
	return ImageTexture.create_from_image(image)


static func _ink(symbol: String, tint: Color) -> Color:
	match symbol:
		"x":
			return RIM
		"@":
			return tint
		"+":
			return tint.lightened(0.45)
		"-":
			return tint.darkened(0.30)
		_:
			return Color(0, 0, 0, 0)
