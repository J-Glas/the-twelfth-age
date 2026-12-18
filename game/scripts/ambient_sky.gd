extends Node2D

## Battle advances the sprite clocks, so pause and time scale apply to the sky too.
const TABLE = preload("res://data/ambient.json")
const VIEW := 1280.0
const MARGIN := 260.0
var _rng := RandomNumberGenerator.new()
var _tracks: Array[Dictionary] = []
var _pan := 0.0
var _cooldown := 0.0


func setup(era: String) -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_rng.randomize()
	for spec in TABLE.data.get(era, {}).values():
		var path: String = "res://assets/battlefield/ambient/" + spec.file
		if not ResourceLoader.exists(path):
			continue
		var texture := load(path) as Texture2D
		var track := {"spec": spec, "frames": _slice(texture, spec, spec.size),
			"items": [], "wait": _delay(spec)}
		_tracks.append(track)
		if spec.get("tile", false):
			# One extra edge column covers fractional pan. Crop the last row at the lane.
			var height := int(spec.band[1])
			var upper: SpriteFrames = track.frames
			var lower: SpriteFrames
			if height < spec.size:
				upper = _slice(texture, spec, height)
			elif height > spec.size:
				lower = _slice(texture, spec, height - int(spec.size))
			var start := _rng.randf()
			for col in range(int(spec.copies) + 1):
				_add(track, col * spec.size, 0, start, upper)
				if lower:
					_add(track, col * spec.size, spec.size, start, lower)
		elif spec.copies > 0:
			var span: float = VIEW * (1.0 + spec.parallax) - 2 * MARGIN
			for j in range(int(spec.copies)):
				var x: float = MARGIN + (j + _rng.randf_range(0.35, 0.65)) * span / spec.copies
				_add(track, x, _height(spec), _rng.randf(), track.frames)
	advance(0.0)


func _slice(texture: Texture2D, spec: Dictionary, height: int) -> SpriteFrames:
	var frames := SpriteFrames.new()
	frames.set_animation_speed(&"default", spec.fps)
	frames.set_animation_loop(&"default", spec.copies > 0)
	for i in range(int(spec.frames)):
		var region := AtlasTexture.new()
		region.atlas = texture
		region.region = Rect2(i * spec.size, 0, spec.size, height)
		frames.add_frame(&"default", region)
	return frames


func _delay(spec: Dictionary) -> float:
	return _rng.randf_range(spec.interval[0], spec.interval[1])


func _height(spec: Dictionary) -> float:
	var half: float = spec.size / 2.0
	if spec.band[1] - spec.band[0] < spec.size:
		return (spec.band[0] + spec.band[1]) * 0.5
	return _rng.randf_range(spec.band[0] + half, spec.band[1] - half)


func _add(track: Dictionary, x: float, y: float, start: float, frames: SpriteFrames) -> void:
	var sprite := AnimatedSprite2D.new()
	sprite.sprite_frames = frames
	sprite.centered = not track.spec.get("tile", false)
	sprite.modulate.a = track.spec.alpha
	sprite.position.y = roundf(y)
	add_child(sprite)
	track.items.append({"sprite": sprite, "x": x, "clock": start * track.spec.frames})


func pan(value: float) -> void:
	_pan = value
	advance(0.0)


func advance(delta: float) -> void:
	_cooldown -= delta
	for track in _tracks:
		var spec: Dictionary = track.spec
		var shift: float = _pan * (1.0 - spec.parallax)
		if spec.copies == 0:
			track.wait -= delta
			if track.wait <= 0 and _cooldown <= 0:
				_cooldown = 0.25
				var edge: float = MARGIN + spec.size / 2
				var x := _rng.randf_range(maxf(edge, _pan + spec.size / 2),
					minf(2 * VIEW - edge, _pan + VIEW - spec.size / 2))
				_add(track, x - shift, _height(spec), 0, track.frames)
				track.wait = _delay(spec)
		for j in range(track.items.size() - 1, -1, -1):
			var item: Dictionary = track.items[j]
			item.clock += delta * spec.fps
			if spec.copies == 0 and item.clock >= spec.frames:
				item.sprite.queue_free()
				track.items.remove_at(j)
				continue
			item.sprite.frame = int(item.clock) % int(spec.frames)
			if spec.has("speed"):
				var end: float = VIEW * (1 + spec.parallax) + spec.size / 2
				item.x = wrapf(item.x + delta * spec.speed, -spec.size / 2, end)
			if spec.get("tile", false):
				item.sprite.position.x = roundf(_pan + item.x - fposmod(_pan - shift, spec.size))
			else:
				item.sprite.position.x = roundf(item.x + shift)
