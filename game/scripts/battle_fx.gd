extends RefCounted

## The contact-effect and damage-number layer of the battlefield (REQ-I02, REQ-L04).
##
## `battle.gd` was doing two jobs: deciding a match and drawing the consequences of every
## decision. The second job lives here now. What moves is the whole life of an effect — the
## per-second spawn budget, the ceiling on live effects, the delivered art or particle
## fallback, the fade, the self-freeing, and the floating damage numbers. What stays in
## `battle.gd` is *when* an effect happens (a blow landed, a unit was trained, an era
## advanced), because that is a rule about the match and not a fact about drawing.
##
## Two invariants came with the code and are enforced here, not in the caller:
##
##   * Every draw comes from this layer's own generator, which `battle.gd` seeds from the
##     match seed with its own salt. No effect can move a roll the simulation reads (REQ-H01).
##   * No effect outlives its lifetime, and the field is charged against a per-second budget
##     from `balance.json`, so a lane full of shooters asks the field to draw what one shooter
##     asks for (REQ-I02).
##
## The layer is deliberately dumb about teams, eras and audio: it is handed a colour and a
## position. A module that knew what an era sounds like would be a second copy of the rules.

## The `balance.json` section this layer reads its lifetimes, ceilings and particle counts
## from. The battlefield used to hold this as a constant of its own.
const SECTION := "fx"

## The effects are drawn as pixel sprites, one character per art pixel, so every mark the
## field makes sits on the same grid as the units in front of it and the plates behind it. A
## smooth hexagon beside 16 px art is two games in one frame (art gate "Pixel Art Everywhere"),
## which is why nothing here is a polygon any more.
##
## The table is a drawing, not a generator: each row is one line of art, and the characters are
## the inks below. `spark` and `shard` are a strike's spray, `puff` is dust and smoke, `chunk`
## is broken structure, and `bolt`, `lance` and `plasma` are the body of one era special each -
## three eras, three shapes, one effect this layer has to make legible as itself.
const PIXEL_SPRITES := {
	"spark": [
		"..x..",
		".x@x.",
		"x@@@x",
		".x@x.",
		"..x..",
	],
	"shard": [
		"....xx",
		"...x@x",
		"..x@@x",
		".x@@x.",
		"x@@x..",
		"xx....",
	],
	"puff": [
		"..xxx..",
		".x---x.",
		"x--@@-x",
		"x-@@@@x",
		".x@@@x.",
		"..xxx..",
	],
	"chunk": [
		".xxxx.",
		"x@@@+x",
		"x@@++x",
		"x@+++x",
		"x--++x",
		".xxxx.",
	],
	"bolt": [
		"..x@x..",
		"..x+x..",
		"..x+x..",
		".x@+x..",
		".x+x...",
		".x+x...",
		"x@+x...",
		"x+x....",
		"x+x....",
		"x@+x...",
		".x+x...",
		".x+x...",
		".x@+x..",
		"..x+x..",
		"..x+x..",
		"..x@x..",
	],
	"lance": [
		"..x+x..",
		"..x+x..",
		".xx+xx.",
		".x@+@x.",
		".x@+@x.",
		".xx+xx.",
		"..x+x..",
		"..x+x..",
		".xx+xx.",
		".x@+@x.",
		".x@+@x.",
		".xx+xx.",
		"..x+x..",
		"..x+x..",
		"..x+x..",
		"..x+x..",
	],
	"plasma": [
		"....xxx....",
		"...x@+@x...",
		"..x@+++@x..",
		".x@+@@@+@x.",
		"x@++@@@++@x",
		"x@+@@@@@+@x",
		"x@++@@@++@x",
		".x@+@@@+@x.",
		"..x@+++@x..",
		"...x@+@x...",
		"....xxx....",
	],
	"target": [
		"..xxxxx..",
		".xx...xx.",
		"xx..x..xx",
		"x...x...x",
		"x.xx+xx.x",
		"x...x...x",
		"xx..x..xx",
		".xx...xx.",
		"..xxxxx..",
	],
	"ring": [
		"..xxxxxxx..",
		".x@.....@x.",
		"x@.......@x",
		"x@.......@x",
		"x@.......@x",
		"x@.......@x",
		".x@.....@x.",
		"..xxxxxxx..",
	],
}

## The dark rim every sprite wears, the same ink the units are outlined with: a pale mark on a
## painted plate is a mark nobody reads.
const PIXEL_RIM := Color(0.05, 0.05, 0.08, 1.0)

## How far an ink sits from the colour the caller hands in. `x` is the rim; the rest are shades
## of the tint, so the one drawing of a spark is the mythic sky's gold, the arcane sun's orange
## and the orbital laser's cyan without a second copy per era.
const PIXEL_SHADE := {
	"-": -0.30,
	"@": 0.0,
	"+": 0.45,
}

## The era special's body per `kind` in `specials.json`. A kind with no entry draws only its
## spray, so a fourth era degrades instead of disappearing.
const SPECIAL_BODIES := {
	"barrage": "bolt",
	"beam": "lance",
	"orbital": "plasma",
}

## The battlefield this layer draws on. Untyped on purpose: `battle.gd` already refers to the
## layer, and a type reference both ways would be a cycle the parser rejects.
var battle: Node

## Effects on the field right now. Every entry counts down and frees itself, so this list is
## what a suite reads to see that nothing was left behind.
var effects: Array = []

## Floating damage numbers. Same lifecycle as an effect, shorter fade.
var floating: Array = []

## How many effects this match has started. Kept so the rate the field is asked to draw can be
## measured instead of assumed (REQ-I02).
var fx_spawns: int = 0

## The effects' own generator. Seeded from the match seed with a different salt than the
## simulation's, so the two streams never share a draw (REQ-H01).
var _rng := RandomNumberGenerator.new()

## The node effects are parented to, above every body on the field (REQ-G06).
var _layer: Node2D = null

## The spawn window effects are charged to: at most `fx.max_spawns_per_second` may start inside
## one second of match time.
var _window_start: float = 0.0
var _window_count: int = 0

## The pixel textures already built, by sprite name and snapped colour. Every particle of a
## kind shares one of these instead of owning an image of its own.
var _pixel_cache: Dictionary = {}


func _init(host: Node) -> void:
	battle = host


func seed_rng(value: int) -> void:
	## Called once, when the battlefield is configured: the effect stream starts from the match
	## seed so a replay looks the same, offset so it is a second stream rather than the first one
	## restarted.
	_rng.seed = value


func attach_layer(layer: Node2D) -> void:
	## The layer is created by the battlefield (it owns the node tree and the depth ordering);
	## this layer owns what is put on it.
	_layer = layer


func fx_row(kind: String) -> Dictionary:
	return battle.data.balance.get(SECTION, {}).get(kind, {})


func fx_lifetime(kind: String) -> float:
	## How long an effect of this kind stays on the field. It is the only number a suite needs
	## to prove that the effect frees itself.
	return maxf(float(fx_row(kind).get("lifetime_seconds", 0.4)), 0.01)


func fx_max_live() -> int:
	## The ceiling on effects on the field at one moment.
	return maxi(int(battle.data.balance_number(SECTION, "max_live", 24)), 1)


func fx_spawn_budget() -> int:
	## The ceiling on effects that may start inside one second of match time.
	return maxi(int(battle.data.balance_number(SECTION, "max_spawns_per_second", 18)), 1)


func effect_count() -> int:
	return effects.size()


func _spend_budget() -> bool:
	if battle.match_time - _window_start >= 1.0:
		_window_start = battle.match_time
		_window_count = 0
	if _window_count >= fx_spawn_budget():
		return false
	_window_count += 1
	return true


func jitter(low: float, high: float) -> float:
	## A draw from this layer's generator, for a caller that places an effect of its own (the
	## smoke drifting off a base) without reaching into the generator itself.
	return _rng.randf_range(low, high)


func spawn(kind: String, x: float, y: float, colour: Color, guaranteed := false,
		variant := "") -> Node2D:
	## Draw one short-lived effect, or nothing at all when the field has already spent what it
	## may spend this second. Refusing is free: it touches no state the simulation reads.
	##
	## `guaranteed` is for the one effect that must never be dropped: an era special fires a
	## handful of times a match, and a column that a crowded lane's footsteps crowded out would
	## make the ability's own mark the least reliable thing on the field. It still counts
	## against `max_live`, so the ceiling on what is drawn at once holds; it does not spend the
	## per-second budget, which is what ambient contact effects compete for.
	##
	## `variant` is the ability's declared `kind` from `specials.json` - a fact about the
	## ability, not about drawing - and only the era special passes one, because only it has a
	## body of its own.
	if not battle.show_effects or _layer == null or not is_instance_valid(_layer):
		return null
	if effects.size() >= fx_max_live():
		return null
	if not guaranteed and not _spend_budget():
		return null
	var row := fx_row(kind)
	var node := Node2D.new()
	node.name = "Fx_%s" % kind
	node.position = Vector2(x, y)
	# A delivered drawing for this kind replaces the particles rather than sitting behind them:
	# two marks for one impact read as a defect. The particles stay as the fallback for a kind
	# with no delivery, so a missing file degrades the effect instead of removing it.
	var art := _effect_art(kind)
	if art != null:
		node.add_child(art)
	# The particle count is a display setting and never a rule: halving it changes how busy
	# the field looks and nothing else (REQ-L04).
	var particles := maxi(int(round(float(row.get("particles", 4)) * battle.particle_scale)), 1) \
		if art == null else 0
	var spread := float(row.get("spread", 16.0))
	var radius := float(row.get("radius", 14.0))
	# The strike's own body, in the ability's own shape: an era special is one picture per era
	# and not a bigger puff of dust. Sized from the radius the data declares so the drawing and
	# the ability's reach cannot drift apart, and scaled by whole art pixels only - a half pixel
	# is a blurred pixel.
	var body := _pixel_texture(String(SPECIAL_BODIES.get(variant, "")), colour)
	if body != null:
		var column := Sprite2D.new()
		column.name = "Body"
		column.texture = body
		column.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		column.scale = Vector2.ONE * float(maxi(1, int(round(
			radius * 2.4 / float(maxi(body.get_height(), 1))))))
		node.add_child(column)
	var pixels := String(row.get("pixel", "spark"))
	if not PIXEL_SPRITES.has(pixels):
		pixels = "spark"
	for i in range(particles):
		# The spray is jittered so a burst does not read as one crisp disc. The jitter comes
		# from the effects' own generator (REQ-H01).
		var shard := Sprite2D.new()
		shard.name = "Shard%d" % i
		# A contact effect is a shade of the ground it came off, so it darkens. An effect that
		# has to be read as itself against that same ground (an era special) declares
		# `brighten` and its shards lighten instead: same drawing, opposite contrast.
		var shade: float = _rng.randf_range(0.0, 0.25)
		var ink := colour.lightened(shade) if bool(row.get("brighten", false)) \
			else colour.darkened(shade)
		var texture := _pixel_texture(pixels, ink)
		shard.texture = texture
		shard.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		var width := float(maxi(texture.get_width() if texture != null else 1, 1))
		var size := radius * _rng.randf_range(0.45, 1.0)
		shard.scale = Vector2.ONE * float(maxi(1, int(round(size / width))))
		shard.position = Vector2(_rng.randf_range(-spread, spread),
			_rng.randf_range(-spread * 0.4, spread * 0.4))
		node.add_child(shard)
	# On the effect layer with the damage numbers, above every body on the field: an effect
	# hidden behind the unit it belongs to is the one thing this must not be (REQ-G06).
	var soft_entry := variant != "" or kind == "dust" or kind == "recruit"
	node.modulate.a = 0.0 if soft_entry else 1.0
	node.scale = Vector2.ONE * 0.85
	_layer.add_child(node)
	effects.append({
		"soft_entry": soft_entry,
		"kind": kind,
		"node": node,
		"t": 0.0,
		"life": fx_lifetime(kind),
		"x": x,
		"y": y,
		"rise": float(row.get("rise", 18.0)),
		"drift": _rng.randf_range(-spread, spread) * 0.35,
	})
	fx_spawns += 1
	return node


func _pixel_texture(name: String, tint: Color) -> Texture2D:
	## The authored pixel sprite for `name`, dyed with `tint`, or null when no such sprite is
	## declared.
	##
	## The colour is snapped to sixteen steps per channel first: a key drawn from the effects'
	## generator is continuous, and without the snap a match would mint one texture per particle
	## instead of reusing the handful its kinds and eras actually need.
	var ink := Color(snappedf(tint.r, 1.0 / 15.0), snappedf(tint.g, 1.0 / 15.0),
		snappedf(tint.b, 1.0 / 15.0), 1.0)
	var key := "%s|%s" % [name, ink.to_html(true)]
	if _pixel_cache.has(key):
		return _pixel_cache[key]
	var rows: Array = PIXEL_SPRITES.get(name, [])
	if rows.is_empty():
		return null
	var width: int = 0
	for line in rows:
		width = maxi(width, String(line).length())
	var height := rows.size()
	var image := Image.create(width, height, false, Image.FORMAT_RGBA8)
	image.fill(Color(0, 0, 0, 0))
	for y in range(height):
		var line := String(rows[y])
		for x in range(line.length()):
			var symbol := line[x]
			if not PIXEL_SHADE.has(symbol) and symbol != "x":
				continue
			image.set_pixel(x, y, _pixel_ink(symbol, ink))
	var texture := ImageTexture.create_from_image(image)
	_pixel_cache[key] = texture
	return texture


func make_special_body(kind: String, tint: Color, scale_int: int = 4) -> Sprite2D:
	## The descending body of an era special in its own shape (bolt, lance or plasma per the
	## ability's `kind`), for the cinematic's descent phase (issue #237). A kind with no entry
	## draws the bolt, so a new era degrades instead of disappearing.
	var sprite_name := String(SPECIAL_BODIES.get(kind, "bolt"))
	return make_pixel_sprite(sprite_name, tint, scale_int)


func make_pixel_sprite(sprite_name: String, tint: Color, scale_int: int = 2) -> Sprite2D:
	var texture := _pixel_texture(sprite_name, tint)
	if texture == null:
		return null
	var sprite := Sprite2D.new()
	sprite.texture = texture
	sprite.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	sprite.scale = Vector2.ONE * float(maxi(scale_int, 1))
	return sprite


func _pixel_ink(symbol: String, tint: Color) -> Color:
	## One character of a sprite, one ink: the rim, or a shade of the tint.
	if symbol == "x":
		return PIXEL_RIM
	var lift := float(PIXEL_SHADE.get(symbol, 0.0))
	return tint.lightened(lift) if lift > 0.0 else tint.darkened(-lift)


func _effect_art(kind: String) -> Sprite2D:
	## The delivered contact effect for this kind, fitted to the size `visuals.json` declares,
	## or null when the kind has no delivery.
	##
	## It is centred on the effect node, so it inherits the rise, the drift, the fade and the
	## self-freeing the particles already have - one lifetime for the mark, whichever way it is
	## drawn (REQ-I02). The team colour is deliberately not applied: these drawings carry their
	## own palette, and tinting them would make every era's dust the same washed blue.
	var row: Dictionary = battle.data.fx_sprite(kind)
	if row.is_empty():
		return null
	var texture: Texture2D = ArtLibrary.effect(String(row.get("file", "")))
	if texture == null:
		return null
	var sprite := Sprite2D.new()
	sprite.name = "Art"
	sprite.texture = texture
	var want_w := float(row.get("width", texture.get_width()))
	var want_h := float(row.get("height", texture.get_height()))
	sprite.scale = Vector2(want_w / float(maxi(texture.get_width(), 1)),
		want_h / float(maxi(texture.get_height(), 1)))
	return sprite


func spawn_damage_number(target, amount: float) -> void:
	## `target` is a Battle.Fighter, which is an inner class of the battlefield and therefore
	## not a type this file can name. Only its `x` is read, here and nowhere else.
	## Purely visual. It draws its jitter from `_rng`, and it draws nothing at all when the
	## effect is off, so a display setting cannot move the simulation's generator (REQ-H01).
	if not battle.show_effects or _layer == null or not is_instance_valid(_layer):
		return
	var label := Label.new()
	label.name = "DamageNumber"
	label.text = str(int(amount))
	label.add_theme_color_override("font_color", Color(1, 0.94, 0.62))
	label.add_theme_font_size_override("font_size", 18)
	# An ink outline, for the same reason the sprites wear one: a pale number on a painted
	# plate is a number nobody reads.
	label.add_theme_constant_override("outline_size", 4)
	label.add_theme_color_override("font_outline_color", Color(0.03, 0.03, 0.04, 0.9))
	# The jitter is drawn in the order it always was, so the generator's sequence is unchanged.
	var jitter_x: float = _rng.randf_range(-12.0, 12.0)
	var jitter_y: float = _rng.randf_range(-6.0, 6.0)
	# On the effect layer, not among the unit views: a number that shares a layer with the
	# bodies is drawn over the ones spawned before it and under the ones spawned after, so a
	# crowded lane hides the very feedback the hit produced (REQ-G06).
	_layer.add_child(label)
	# Held inside the view: a number on a unit at the screen's right edge used to be cut by it
	# (measured at x 1240 in reports/screenshots/overnight_era0_mythic.png). The window is the
	# camera's span, not the lane's width - the lane is twice the view and pans - so the clamp
	# is built from where the camera is looking, and the width is measured from the label
	# itself, in the tree, so it is the font that is drawn and not the default theme's.
	var view: float = battle.view_width()
	var left: float = battle.camera_x - view * 0.5
	var number_width: float = maxf(label.get_minimum_size().x, 1.0)
	var min_x: float = left + 2.0
	var max_x: float = maxf(min_x, left + view - number_width - 2.0)
	label.position = Vector2(clampf(target.x - 8.0 + jitter_x, min_x, max_x),
		battle.ground_y() - 128.0 + jitter_y)
	floating.append({"node": label, "t": 0.0, "y": float(label.position.y)})


func spawn_reward_popup(target, gold: float, xp: float) -> void:
	if not battle.show_effects or _layer == null or not is_instance_valid(_layer) or target == null:
		return
	var gold_int := int(round(gold))
	var xp_int := int(round(xp))
	if gold_int <= 0 and xp_int <= 0:
		return
	var parts := PackedStringArray()
	if gold_int > 0:
		parts.append("+%dg" % gold_int)
	if xp_int > 0:
		parts.append("+%d XP" % xp_int)
	var label := Label.new()
	label.name = "RewardPopup"
	label.text = " ".join(parts)
	label.add_theme_color_override("font_color", Color(1.0, 0.86, 0.28))
	label.add_theme_font_size_override("font_size", 15)
	label.add_theme_constant_override("outline_size", 4)
	label.add_theme_color_override("font_outline_color", Color(0.03, 0.03, 0.04, 0.9))
	var jitter_x: float = _rng.randf_range(-10.0, 10.0)
	var jitter_y: float = _rng.randf_range(-6.0, 6.0)
	_layer.add_child(label)
	var view: float = battle.view_width()
	var left: float = battle.camera_x - view * 0.5
	var popup_width: float = maxf(label.get_minimum_size().x, 1.0)
	var min_x: float = left + 2.0
	var max_x: float = maxf(min_x, left + view - popup_width - 2.0)
	label.position = Vector2(clampf(target.x - popup_width * 0.5 + jitter_x, min_x, max_x),
		battle.ground_y() - 148.0 + jitter_y)
	floating.append({"node": label, "t": 0.0, "y": float(label.position.y)})


func spawn_base_upgrade(target, gained: float, colour: Color) -> void:
	## Reinforcement is a transaction the player must see: one guaranteed pixel ring at the
	## base and one floating label with the exact max-HP gain (issue #232).
	if not battle.show_effects or _layer == null or not is_instance_valid(_layer) or target == null:
		return
	spawn("base_upgrade", target.x, battle.ground_y() - 110.0, colour, true)
	var label := Label.new()
	label.name = "BaseUpgradePopup"
	label.text = "+%d Base HP" % int(round(gained))
	label.add_theme_color_override("font_color", Color(1.0, 0.86, 0.28))
	label.add_theme_font_size_override("font_size", 18)
	label.add_theme_constant_override("outline_size", 4)
	label.add_theme_color_override("font_outline_color", Color(0.03, 0.03, 0.04, 0.9))
	_layer.add_child(label)
	var view: float = battle.view_width()
	var left: float = battle.camera_x - view * 0.5
	var popup_width := maxf(label.get_minimum_size().x, 1.0)
	label.position = Vector2(clampf(target.x - popup_width * 0.5, left + 2.0,
		left + view - popup_width - 2.0), battle.ground_y() - 250.0)
	floating.append({"node": label, "t": 0.0, "y": float(label.position.y)})


func tick(delta: float) -> void:
	for i in range(effects.size() - 1, -1, -1):
		var entry: Dictionary = effects[i]
		entry["t"] = float(entry["t"]) + delta
		var life := float(entry["life"])
		var progress: float = clamp(float(entry["t"]) / life, 0.0, 1.0)
		var node: Node2D = entry["node"]
		if is_instance_valid(node):
			node.position = Vector2(float(entry["x"]) + float(entry["drift"]) * progress,
				float(entry["y"]) - float(entry["rise"]) * progress)
			var eased := smoothstep(0.0, 1.0, progress)
			var onset := smoothstep(0.0, 0.15, progress) if entry["soft_entry"] else 1.0
			node.modulate.a = onset * (1.0 - eased)
			node.scale = Vector2.ONE * lerpf(0.85, 1.15, eased)
		if float(entry["t"]) >= life:
			# Self-freeing: nothing outside this list ever has to remember an effect.
			if is_instance_valid(node):
				node.queue_free()
			effects.remove_at(i)


func tick_floating(delta: float) -> void:
	for i in range(floating.size() - 1, -1, -1):
		var entry: Dictionary = floating[i]
		entry["t"] = float(entry["t"]) + delta
		var node: Label = entry["node"]
		if is_instance_valid(node):
			node.position = Vector2(node.position.x, float(entry["y"]) - float(entry["t"]) * 44.0)
			node.modulate.a = clamp(1.0 - float(entry["t"]) / 0.9, 0.0, 1.0)
		if float(entry["t"]) > 0.9:
			if is_instance_valid(node):
				node.queue_free()
			floating.remove_at(i)


func clear() -> void:
	## A new match starts with an empty field. Effects are freed here rather than left to expire
	## so a re-configured battle cannot inherit the previous one's debris.
	for entry in effects:
		var node = entry.get("node", null)
		if node != null and is_instance_valid(node):
			node.queue_free()
	effects.clear()
	for entry in floating:
		var node = entry.get("node", null)
		if node != null and is_instance_valid(node):
			node.queue_free()
	floating.clear()
