extends Node2D
class_name BattlefieldProps

## Midground props: the trees, ruins, poles and crates that stand behind the lane (REQ-L01).
##
## They are a separate node from the background for one reason: the background owns the painted
## plate and the ground band, and a prop is a body standing on that ground. Keeping them apart
## means an era change swaps four sprites without rebuilding the plate, and a missing prop just
## leaves the ground it would have stood on.
##
## Depth: every prop is drawn behind the units (negative z on the layer this node is added to),
## and its x comes from `game/data/props.json` as a fraction of the field. Nothing here is a
## rule: a prop is never a hit box, a target or a collision.

const DATA := "res://data/props.json"
const PROP_DIR := "res://assets/props/"

var era_id: String = ""
var view_size: Vector2 = Vector2.ZERO
var ground_y: float = 0.0
## How many props were actually drawn for the current era. A test can read this instead of
## counting pixels, and a missing sprite shows up as a number rather than as a gap.
var drawn: int = 0
var _layer: Node2D
var _parallax: Vector2 = Vector2.ZERO


func _ready() -> void:
	_ensure_layer()


func _ensure_layer() -> void:
	## Created on first use rather than only in _ready(): a match is set up before the scene is
	## added to the tree, and a prop layer that only exists after _ready would leave the first
	## era of every match without a midground.
	if _layer != null and is_instance_valid(_layer):
		return
	_layer = Node2D.new()
	_layer.name = "Props"
	_layer.z_index = -1
	add_child(_layer)


func build(bounds: Dictionary, era: String) -> void:
	## (Re)build for one era. Safe to call on a running match: the previous props are removed
	## before the new ones are added.
	era_id = era
	view_size = Vector2(float(bounds.get("width", 0.0)), float(bounds.get("height", 0.0)))
	ground_y = float(bounds.get("ground_y", 0.0))
	drawn = 0
	_ensure_layer()
	for child in _layer.get_children():
		child.queue_free()
	var row: Dictionary = _rows().get(era, {})
	for item in (row.get("props", []) as Array):
		if typeof(item) != TYPE_DICTIONARY:
			continue
		var spec := item as Dictionary
		var name := String(spec.get("prop", ""))
		var path := PROP_DIR + name + ".png"
		if not ResourceLoader.exists(path):
			continue
		var texture := load(path) as Texture2D
		if texture == null:
			continue
		var sprite := Sprite2D.new()
		sprite.name = "Prop_%d" % drawn
		sprite.texture = texture
		sprite.centered = false
		var scale_factor := float(spec.get("scale", 1.0))
		sprite.scale = Vector2(scale_factor, scale_factor)
		var flip := bool(spec.get("flip", false))
		sprite.flip_h = flip
		var height := float(texture.get_height()) * scale_factor
		var x := view_size.x * float(spec.get("x", 0.5))
		sprite.position = Vector2(x - float(texture.get_width()) * scale_factor * 0.5,
			ground_y - height)
		# A prop sits behind every body: it is scenery, and scenery that covers a unit hides
		# the thing the player is giving orders to (REQ-G06).
		sprite.modulate = Color(0.92, 0.93, 0.96)
		_layer.add_child(sprite)
		drawn += 1


func set_parallax(offset: Vector2) -> void:
	## The same slide the plate gets, a little stronger: a prop is nearer than the horizon.
	_parallax = offset
	if _layer != null:
		_layer.position = offset * 0.45


func prop_count() -> int:
	return drawn


func _rows() -> Dictionary:
	if not FileAccess.file_exists(DATA):
		return {}
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(DATA))
	if typeof(parsed) != TYPE_DICTIONARY:
		return {}
	return (parsed as Dictionary).get("eras", {})
