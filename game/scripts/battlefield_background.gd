extends Node2D
class_name BattlefieldBackground

## The backdrop of the arena: a stack of flat layers behind every body on the lane, so the
## battlefield reads as a place instead of three rectangles and a line (REQ-I01).
##
## Nothing in here decides a colour or a coordinate. The colours come from
## `res://data/palette.json` keyed by era, and the shape of the composition comes from the
## same file's `composition` block, expressed as fractions of the battlefield that
## balance.json defines (REQ-B09). The ground is painted up to `battlefield.ground_y` and
## never over it: the line the units stand on is gameplay geometry and this is paint.
##
## The stack, back to front: Sky, Sun, Far, Mid, Ground, Grain. It is built once per era and
## then only drawn, so a frame allocates nothing and the grain keeps the positions it was
## given at build time — a field whose pebbles move every frame reads as noise, not ground.

const AmbientSky = preload("res://scripts/ambient_sky.gd")
const LAYERS := ["Sky", "Sun", "Far", "Mid", "Ground", "Grain"]

## How far above the ground line the painted ground band starts. A band that began exactly on
## the line would cut the units' contact shadows in half; a few pixels of overlap lets the
## generated surface run under their feet instead of stopping at them.
const GROUND_BAND_LIFT := 28.0

## How far each layer slides against the others when the field shakes, as a fraction of the
## offset it is handed. The order is the depth: the plate moves least, the ground most, and
## the midground layer sits between them. These are impressions, never simulation.
const PLATE_PARALLAX := 0.25
const MID_PARALLAX := 0.45
const GROUND_PARALLAX := 0.6

## Where the delivered midground layer was cropped, and how tall the band that is drawn
## remained. `MID_CROP_TOP` is a row of the delivered 1280x720 frame, so the layer is placed
## against the plate's own scale and the two stay registered. The smoke suite asserts the
## shipped texture is exactly `MID_BAND_HEIGHT` tall, so a re-crop cannot slide out of
## alignment silently.
## Row of the field frame the mid band starts at. It is the row the delivered plates were
## cropped at; a band that starts lower leaves the tree line hanging above the ground band.
const MID_CROP_TOP := 340.0
const MID_BAND_HEIGHT := 224

## The colour keys an era row has to carry. They are names, not values: the values live in
## the data, and the smoke suite reports a key this file needs and the data omits.
const COLOUR_KEYS := [
	"sky_top", "sky_bottom", "sun", "far_fill", "far_rim", "mid_fill", "mid_rim",
	"ground_fill", "ground_line", "grain",
]

## A sentinel no real colour can be. `Color.from_string` returns it when the text is not a
## colour, so an unparsable value is reported instead of being read as a plausible black.
const UNPARSED := Color(-1.0, -1.0, -1.0, -1.0)

var era_id: String = ""
var view_size: Vector2 = Vector2.ZERO
## Where the ground line was painted. It is the balance file's value, carried here so a test
## can assert on what was drawn rather than on what was meant to be drawn.
var ground_y: float = 0.0
var layers: Dictionary = {}
## Colour keys the era row did not supply, in the order they were asked for.
var missing_colours: PackedStringArray = []
## Standing shapes drawn on the far ridge for this era. Counted rather than asserted, so a
## test can tell the data reached the drawing (REQ-K04) without reading pixels.
var scenery_drawn: int = 0
## Whether a generated plate is standing in for the drawn stack (REQ-L01). A test can read
## this instead of a pixel.
var art_active: bool = false
## Whether a transparent midground layer is drawn between the plate and the ground band. Read
## by a test, so "the third depth is there" is measured rather than assumed.
var art_mid_active: bool = false
## Set false to see the drawn shapes again: the fallback is one flag, not a rebuild.
var art_enabled: bool = true
## How far the layers slide against each other, in pixels. Only a visual impression of
## depth; it is fed from impact shake and never from the simulation.
var parallax: Vector2 = Vector2.ZERO
## How far the camera has panned from its left limit, in world pixels.
var _view_travelled: float = 0.0
var _art_field: Sprite2D
var _art_field_group: Node2D
var _art_mid_group: Node2D
var _art_mid: Sprite2D
var _art_ground: Sprite2D
# Reparenting tiles for a fade preserves their original camera and shake offsets.
var _art_layers: Array[Dictionary] = []
var ambient: AmbientSky


func build(bounds: Dictionary, era: String, row: Dictionary, composition: Dictionary,
		scenery: Array = [], reduced_motion := false) -> void:
	## (Re)build the whole stack for one era. Safe to call on a running match; the layer
	## nodes are reused, so the stack has the same shape before and after an era advance.
	era_id = era
	view_size = Vector2(float(bounds.get("width", 0.0)), float(bounds.get("height", 0.0)))
	ground_y = float(bounds.get("ground_y", 0.0))
	missing_colours.clear()
	scenery_drawn = 0
	_build_sky(row, composition)
	_build_sun(row, composition)
	_build_far(row, composition, scenery)
	_build_mid(row, composition)
	_build_ground(row, composition)
	_build_grain(row, composition)
	_build_art()
	set_ambient_enabled(not reduced_motion)
	_relayout()


func set_ambient_enabled(enabled: bool) -> void:
	if ambient != null:
		ambient.free()
		ambient = null
	if enabled:
		ambient = AmbientSky.new()
		add_child(ambient)
		ambient.setup(era_id)
		ambient.pan(_view_travelled)
		if art_active:
			move_child(ambient, _art_field_group.get_index() + 1)


func layer_count() -> int:
	return layers.size()


func command_count() -> int:
	var total := 0
	for name in layers.keys():
		total += layer(name).command_count()
	return total


func layer(layer_name: String) -> PaletteLayer:
	return layers.get(layer_name, null)


func colours_of(layer_name: String) -> Array:
	var found: PaletteLayer = layer(layer_name)
	return found.colours() if found != null else []


func ground_colour() -> Color:
	## The colour the ground itself is filled with, so "the era changed the field" can be
	## asserted on the field rather than on the data it was built from.
	var colours := colours_of("Ground")
	return colours[0] if not colours.is_empty() else UNPARSED


func signature() -> String:
	## A digest of everything this backdrop would draw. Two builds of the same era produce
	## the same digest, which is how "the grain keeps the positions the data gave it" is
	## measured instead of assumed.
	var parts := PackedStringArray()
	for layer_name in LAYERS:
		var node: PaletteLayer = layer(layer_name)
		if node == null:
			parts.append("%s:none" % layer_name)
			continue
		parts.append("%s:%d" % [layer_name, node.command_count()])
		for command in node.commands:
			parts.append("%s|%s" % [layer_name, _command_signature(command)])
	return "\n".join(parts).sha256_text()


# --- the layers ---------------------------------------------------------------------------

func _build_sky(row: Dictionary, composition: Dictionary) -> void:
	## A vertical gradient rather than one flat rectangle, built out of stacked bands: a
	## gradient shader would be a second thing the Compatibility renderer and the web export
	## both have to agree about.
	var top := _colour(row, "sky_top")
	var bottom := _colour(row, "sky_bottom")
	var commands: Array = []
	if top.r >= 0.0 and bottom.r >= 0.0:
		var bands := maxi(int(composition.get("sky_bands", 1)), 1)
		var horizon := _horizon_y(composition)
		var band_height := horizon / float(bands)
		for i in range(bands):
			var t := float(i) / float(maxi(bands - 1, 1))
			# The light gathers near the horizon instead of banding evenly, which is what
			# makes the sky read as depth rather than as a colour chart.
			var eased := pow(t, 1.6)
			commands.append({
				"kind": "rect",
				"rect": Rect2(0.0, band_height * float(i), view_size.x, band_height + 1.0),
				"colour": top.lerp(bottom, eased),
			})
	_set_commands("Sky", commands)


func _build_sun(row: Dictionary, composition: Dictionary) -> void:
	var colour := _colour(row, "sun")
	var spec: Dictionary = composition.get("sun", {})
	var commands: Array = []
	if colour.r >= 0.0 and not spec.is_empty():
		var centre := Vector2(
			view_size.x * float(spec.get("x", 0.5)),
			_horizon_y(composition) * float(spec.get("y", 0.5)))
		commands.append({
			"kind": "disc",
			"centre": centre,
			"radius": view_size.y * float(spec.get("radius", 0.0)),
			"colour": colour,
		})
	_set_commands("Sun", commands)


func _build_far(row: Dictionary, composition: Dictionary, scenery: Array = []) -> void:
	## The distant ridge: silhouette peaks standing on the horizon, with a lit rim on the
	## side the light is on so the shape separates from the sky behind it.
	var fill := _colour(row, "far_fill")
	var rim := _colour(row, "far_rim")
	var rim_width := float(composition.get("rim_width", 1.0))
	var base := _horizon_y(composition)
	var commands: Array = []
	if fill.r >= 0.0:
		for peak in composition.get("horizon_peaks", []):
			var centre_x: float = view_size.x * float(peak.get("x", 0.5))
			var half: float = view_size.x * float(peak.get("width", 0.0)) * 0.5
			var height: float = view_size.y * float(peak.get("height", 0.0))
			var apex := Vector2(centre_x, base - height)
			commands.append({
				"kind": "polygon",
				"points": PackedVector2Array([
					Vector2(centre_x - half, base), apex, Vector2(centre_x + half, base),
				]),
				"colour": fill,
			})
			if rim.r >= 0.0 and half > 0.0:
				commands.append({
					"kind": "line",
					"from": Vector2(centre_x - half, base),
					"to": apex,
					"colour": rim,
					"width": rim_width,
				})
	# What the era put on the horizon: standing shapes in the far colour, one step darker than
	# the ridge so they read as nearer stone against the sky. They stand on the horizon line,
	# never on the ground line, so none of this moves gameplay geometry (REQ-K04).
	for item in scenery:
		if typeof(item) != TYPE_DICTIONARY:
			continue
		var command := _scenery_command(item as Dictionary, base, fill.darkened(0.14))
		if not command.is_empty():
			commands.append(command)
			scenery_drawn += 1
	_set_commands("Far", commands)


func _scenery_command(item: Dictionary, base: float, fill: Color) -> Dictionary:
	## One standing silhouette, sized as a fraction of the view so it scales with the window.
	var width := view_size.x * float(item.get("width", 0.0))
	var height := view_size.y * float(item.get("height", 0.0))
	if fill.r < 0.0 or width <= 0.0 or height <= 0.0:
		return {}
	var centre_x := view_size.x * float(item.get("x", 0.5))
	var half := width * 0.5
	var top := base - height
	var points: PackedVector2Array
	if String(item.get("kind", "upright")) == "tapered":
		var shoulder := half * 0.42
		points = PackedVector2Array([
			Vector2(centre_x - half, base), Vector2(centre_x - shoulder, top),
			Vector2(centre_x + shoulder, top), Vector2(centre_x + half, base),
		])
	else:
		points = PackedVector2Array([
			Vector2(centre_x - half, base), Vector2(centre_x - half, top),
			Vector2(centre_x + half, top), Vector2(centre_x + half, base),
		])
	return {"kind": "polygon", "points": points, "colour": fill}


func _build_mid(row: Dictionary, composition: Dictionary) -> void:
	## The middle distance: a band that stands on the ground line, its top edge rolled into
	## dunes. Each dune is filled as well as outlined, because an outline without a fill reads
	## as a scratch on the sky rather than as ground standing up in front of the far ridge.
	var fill := _colour(row, "mid_fill")
	var rim := _colour(row, "mid_rim")
	var top := _horizon_y(composition)
	var commands: Array = []
	if fill.r >= 0.0:
		commands.append({
			"kind": "rect",
			"rect": Rect2(0.0, top, view_size.x, maxf(ground_y - top, 0.0)),
			"colour": fill,
		})
		for dune in composition.get("mid_dunes", []):
			var hump := _hump_points(dune, top)
			if hump.size() >= 3:
				commands.append({"kind": "polygon", "points": hump, "colour": fill})
		var ridge := _ridge_points(composition.get("mid_dunes", []), top)
		if rim.r >= 0.0 and ridge.size() >= 2:
			commands.append({
				"kind": "polyline",
				"points": ridge,
				"colour": rim,
				"width": float(composition.get("rim_width", 1.0)),
			})
	_set_commands("Mid", commands)


func _build_ground(row: Dictionary, composition: Dictionary) -> void:
	## The floor of the lane, and the line the rules measure against. `ground_y` is the
	## balance file's value; this layer paints the band below it and the line on it, so a
	## unit's feet and the ground it stands on cannot drift apart.
	var fill := _colour(row, "ground_fill")
	var line := _colour(row, "ground_line")
	var commands: Array = []
	if fill.r >= 0.0:
		commands.append({
			"kind": "rect",
			"rect": Rect2(0.0, ground_y, view_size.x, maxf(view_size.y - ground_y, 0.0)),
			"colour": fill,
		})
	if line.r >= 0.0:
		commands.append({
			"kind": "line",
			"from": Vector2(0.0, ground_y),
			"to": Vector2(view_size.x, ground_y),
			"colour": line,
			"width": float(composition.get("ground_line_width", 1.0)),
		})
	_set_commands("Ground", commands)


func _build_grain(row: Dictionary, composition: Dictionary) -> void:
	## Texture without a texture: strokes and pebbles at positions drawn from a seeded
	## generator when the era is built. They never move afterwards, so the ground is stable
	## between frames and costs nothing to keep (REQ-I01).
	var colour := _colour(row, "grain")
	var spec: Dictionary = composition.get("grain", {})
	var commands: Array = []
	var top := ground_y + float(spec.get("inset", 0.0))
	var depth := view_size.y - top
	if colour.r >= 0.0 and not spec.is_empty() and depth > 0.0:
		var generator := RandomNumberGenerator.new()
		generator.seed = int(spec.get("seed", 1))
		var stripes := maxi(int(spec.get("stripes", 0)), 0)
		var stripe_width := float(spec.get("stripe_width", 0.0))
		for i in range(stripes):
			var y := top + (float(i) + 0.5) * depth / float(stripes)
			var start := generator.randf() * maxf(view_size.x - stripe_width, 0.0)
			commands.append({
				"kind": "line",
				"from": Vector2(start, y),
				"to": Vector2(start + stripe_width, y),
				"colour": colour,
				"width": float(spec.get("stripe_height", 1.0)),
			})
		var pebbles := maxi(int(spec.get("pebbles", 0)), 0)
		var smallest := float(spec.get("pebble_radius_min", 0.0))
		var largest := float(spec.get("pebble_radius_max", 0.0))
		for i in range(pebbles):
			commands.append({
				"kind": "disc",
				"centre": Vector2(generator.randf() * view_size.x, top + generator.randf() * depth),
				"radius": generator.randf_range(smallest, largest),
				"colour": colour,
			})
	_set_commands("Grain", commands)


# --- helpers ----------------------------------------------------------------------------

func _command_signature(command: Dictionary) -> String:
	## One command as text, in a fixed key order, so two builds can be compared exactly.
	var parts := PackedStringArray([String(command.get("kind", ""))])
	for key in ["rect", "from", "to", "centre", "radius", "width", "colour"]:
		if command.has(key):
			parts.append("%s=%s" % [key, str(command[key])])
	if command.has("points"):
		var packed := PackedStringArray()
		for point in command["points"]:
			packed.append(str(point))
		parts.append("points=%s" % ",".join(packed))
	return "|".join(parts)


func _set_commands(layer_name: String, commands: Array) -> void:
	var node: PaletteLayer = layers.get(layer_name, null)
	if node == null or not is_instance_valid(node):
		node = PaletteLayer.new()
		node.name = layer_name
		layers[layer_name] = node
		add_child(node)
	node.set_commands(layer_name, commands)


func _colour(row: Dictionary, key: String) -> Color:
	## One colour from the era row, or the UNPARSED sentinel when the data does not supply
	## it. A missing value is recorded on `missing_colours` and the command that needed it is
	## dropped: the field loses a layer rather than gaining a colour nobody chose.
	var parsed := Color.from_string(String(row.get(key, "")), UNPARSED)
	if parsed.r < 0.0 and not missing_colours.has(key):
		missing_colours.append(key)
	return parsed


func _horizon_y(composition: Dictionary) -> float:
	## Where the distant ridge stands: a fraction of the field's height above the ground
	## line, so the composition is anchored to the ground the rules use.
	return ground_y - view_size.y * float(composition.get("mid_base_height", 0.0))


func _hump_points(dune: Dictionary, base_y: float) -> PackedVector2Array:
	## One dune as a closed shape: a half-sine rise from the base line and back down to it.
	var points := PackedVector2Array()
	var centre_x: float = view_size.x * float(dune.get("x", 0.5))
	var half: float = view_size.x * float(dune.get("width", 0.0)) * 0.5
	var rise: float = view_size.y * float(dune.get("height", 0.0))
	if half <= 0.0 or rise <= 0.0:
		return points
	var segments := 8
	for step in range(segments + 1):
		var t := float(step) / float(segments)
		points.append(Vector2(centre_x - half + 2.0 * half * t, base_y - rise * sin(PI * t)))
	return points


func _ridge_points(dunes: Array, base_y: float) -> PackedVector2Array:
	## The rolling top edge of the middle band, one hump per entry in `mid_dunes`. Each hump
	## starts and ends on the base line, so consecutive humps join without a jump.
	var points := PackedVector2Array()
	for dune in dunes:
		for point in _hump_points(dune, base_y):
			points.append(point)
	return points


# --- generated plate ------------------------------------------------------------------------

func set_parallax(offset: Vector2) -> void:
	## The shake: a decaying wobble that slides the layers against each other. Three depths are
	## enough to read as distance without the field appearing to swim.
	parallax = offset
	_relayout()


func set_view_offset(travelled: float) -> void:
	## The camera: how far the view has panned from its left limit. The horizon barely moves,
	## the midground moves a little, and the ground band is locked to the world the bodies walk
	## on - a ground that slides under a unit's feet detaches it from the ground it stands on.
	_view_travelled = travelled
	if ambient != null:
		ambient.pan(travelled)
	_relayout()


func _relayout() -> void:
	## One place that turns the camera and the shake into layer positions, because two places
	## would be two answers about where the horizon is.
	for index in range(_art_layers.size() - 1, -1, -1):
		var entry := _art_layers[index]
		if not is_instance_valid(entry.node):
			_art_layers.remove_at(index)
			continue
		var depth: float = entry.depth
		var offset := parallax * depth
		if entry.pan:
			offset.x += _view_travelled * (1.0 - depth)
		entry.node.position = entry.base + offset


func _register_art(node: Node2D, depth: float, pan: bool = true) -> void:
	_art_layers.append({"node": node, "base": node.position, "depth": depth, "pan": pan})


func _build_art() -> void:
	## A generated plate for this era, when one was staged and imported; otherwise the drawn
	## stack stays as the fallback and nothing else changes.
	##
	## The lane is wider than the window (2560 against 1280), so a plate is TILED, never
	## stretched: scaling a 1280 px painting across 2560 doubles every pixel horizontally and
	## turns crisp pixel art into a smear, which is the one thing the art direction forbids.
	## Copies alternate their handing, so the seam between two plates is a mirror line and not
	## a hard discontinuity, and one spare copy sits to the left of the field so a camera that
	## pans right never opens a gap behind it.
	_clear_art()
	var plate: Texture2D = ArtLibrary.field_plate(era_id) if art_enabled else null
	if plate == null:
		for layer_name in layers.keys():
			layer(layer_name).visible = true
		return
	art_active = true
	for layer_name in layers.keys():
		# The drawn shapes stay in the tree — a test can still count what the data asked for —
		# but they are not painted, so they cannot show through the plate.
		layer(layer_name).visible = false
	var scale := Vector2(1.0, view_size.y / float(maxi(plate.get_height(), 1)))
	_art_field_group = _make_group("ArtFieldGroup")
	_art_field_group.position = Vector2(-float(plate.get_width()) * scale.x, 0.0)
	_register_art(_art_field_group, PLATE_PARALLAX)
	var copies := _copies_needed(float(plate.get_width()) * scale.x)
	# Mirroring a copy hides the join where two plates meet. A plate that already spans the
	# whole lane has no join to hide, and mirroring it while it is the only copy on screen
	# showed the era's landmark on the wrong side of the field: the field was reversed, not
	# tiled. So the mirror is kept for plates narrower than the lane and dropped for the rest.
	var mirror := float(plate.get_width()) * scale.x < view_size.x - 0.5
	for index in range(copies):
		var sprite := _make_sprite("ArtField%d" % index, plate, _art_field_group)
		sprite.centered = false
		sprite.scale = scale
		sprite.flip_h = mirror and index % 2 == 1
		sprite.position = Vector2(float(plate.get_width()) * scale.x * float(index), 0.0)
		if _art_field == null:
			_art_field = sprite

	# The midground layer, between the plate and the ground band, tiled on the same rule and
	# registered to the plate it was drawn against: its top row is a row of the delivered frame.
	var mid: Texture2D = ArtLibrary.mid_layer(era_id) if art_enabled else null
	if mid != null:
		_art_mid_group = _make_group("ArtMidGroup")
		# The midground tiles on its OWN phase, a third of a plate off the plate's, so the
		# mirror seam where two plate copies meet is covered by a tree instead of being a line
		# down the middle of the sky. A tiled painting with a visible repeat is the cheapest
		# way to make a field look manufactured; hiding the join behind the nearer layer is
		# how a two-plate lane stays readable until the wider plates are drawn.
		var phase := float(mid.get_width()) * scale.x * 0.34
		_art_mid_group.position = Vector2(-float(mid.get_width()) * scale.x + phase,
			MID_CROP_TOP * scale.y)
		_register_art(_art_mid_group, MID_PARALLAX)
		var mid_copies := _copies_needed(float(mid.get_width()) * scale.x)
		var mid_mirror := float(mid.get_width()) * scale.x < view_size.x - 0.5
		for index in range(mid_copies):
			var sprite := _make_sprite("ArtMid%d" % index, mid, _art_mid_group)
			sprite.centered = false
			sprite.scale = scale
			sprite.flip_h = mid_mirror and index % 2 == 1
			sprite.position = Vector2(float(mid.get_width()) * scale.x * float(index), 0.0)
			if _art_mid == null:
				_art_mid = sprite
		art_mid_active = true

	var tile: Texture2D = ArtLibrary.ground_tile(era_id)
	if tile != null:
		_art_ground = _make_sprite("ArtGround", tile)
		_art_ground.centered = false
		_art_ground.texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
		_art_ground.region_enabled = true
		# The band is a repeating texture, so it is given enough span to survive the widest pan
		# at its own parallax factor, and it is locked to the world: a unit's feet stand on the
		# ground it walks, and a ground band that slides under them detaches them from it.
		_art_ground.region_rect = Rect2(0.0, 0.0, view_size.x * 2.0,
			maxf(view_size.y - (ground_y - GROUND_BAND_LIFT), 1.0))
		_art_ground.position = Vector2(-view_size.x * 0.5, ground_y - GROUND_BAND_LIFT)
		_register_art(_art_ground, GROUND_PARALLAX, false)
	# No ink line is drawn on the painted field: the ground band above is the floor the units
	# stand on, and a full-width hairline across it read as a seam in the picture rather than as
	# the place a body is planted (BETA_DECISIONS, "Ground Line").


func _copies_needed(one_width: float) -> int:
	## Enough plates to cover the window twice over: one spare on the left for a camera that has
	## panned right, and one on the right for a camera at the far limit.
	if one_width <= 0.0:
		return 1
	return maxi(2, int(ceil((view_size.x * 2.0) / one_width)) + 1)


func _make_group(node_name: String) -> Node2D:
	var group := Node2D.new()
	group.name = node_name
	add_child(group)
	return group


func _make_sprite(node_name: String, texture: Texture2D, parent: Node = null) -> Sprite2D:
	var sprite := Sprite2D.new()
	sprite.name = node_name
	sprite.texture = texture
	# The plates are drawn on a pixel grid and never filtered: a plate stretched across the
	# window with a bilinear tap is a smear, and a smeared plate beside a 16 px unit is two
	# art styles in one frame (BETA_DECISIONS, "Pixel Art Everywhere").
	sprite.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	if parent == null:
		add_child(sprite)
	else:
		parent.add_child(sprite)
	return sprite


func take_outgoing_art() -> Node2D:
	# Keep the rendered tiles alive for the era fade without copying their textures.
	var outgoing := Node2D.new()
	outgoing.name = "OutgoingField"
	add_child(outgoing)
	for part in [_art_field_group, _art_mid_group, _art_ground]:
		if is_instance_valid(part):
			part.reparent(outgoing, false)
	_art_field_group = null
	_art_mid_group = null
	_art_field = null
	_art_mid = null
	_art_ground = null
	return outgoing


func _clear_art() -> void:
	## Rebuilding for a new era replaces the plate instead of stacking a second one.
	for node in [_art_field_group, _art_mid_group, _art_field, _art_mid, _art_ground]:
		if node != null and is_instance_valid(node):
			node.queue_free()
	_art_field = null
	_art_field_group = null
	_art_mid = null
	_art_mid_group = null
	_art_ground = null
	art_active = false
	art_mid_active = false
