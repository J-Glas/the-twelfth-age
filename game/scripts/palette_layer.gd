extends Node2D
class_name PaletteLayer

## One flat layer of the battlefield backdrop, drawn from a command list that
## `BattlefieldBackground` builds once per era.
##
## A command is a plain dictionary, so the layer needs no data of its own and the whole
## composition can be inspected by a test without rendering anything:
##
##     {"kind": "rect",    "rect": Rect2, "colour": Color}
##     {"kind": "polygon", "points": PackedVector2Array, "colour": Color}
##     {"kind": "polyline","points": PackedVector2Array, "colour": Color, "width": float}
##     {"kind": "line",    "from": Vector2, "to": Vector2, "colour": Color, "width": float}
##     {"kind": "disc",    "centre": Vector2, "radius": float, "colour": Color}
##
## `_draw` only reads that list: no allocation, no randomness and no lookup happen in a
## frame, so the backdrop costs the same whether the match has been running for a second or
## ten minutes (REQ-I01). It is deliberately made of flat fills and polygons rather than
## textures, because the Compatibility renderer and the web export both have to draw it.

var commands: Array = []
## The layer's name in the palette's own words, kept next to the commands so a test can say
## which layer failed instead of only that one did.
var layer_id: String = ""


func set_commands(source: String, list: Array) -> void:
	layer_id = source
	commands = list
	queue_redraw()


func command_count() -> int:
	return commands.size()


func colours() -> Array:
	## Every colour this layer paints with, in draw order. Used by the smoke suite to prove
	## that a colour reaches the field without a screenshot.
	var found: Array = []
	for command in commands:
		var colour = command.get("colour", null)
		if colour is Color:
			if not found.has(colour):
				found.append(colour)
	return found


func _draw() -> void:
	for command in commands:
		var kind := String(command.get("kind", ""))
		var colour: Color = command.get("colour", Color.TRANSPARENT)
		match kind:
			"rect":
				var rect: Rect2 = command.get("rect", Rect2())
				if rect.size.x > 0.0 and rect.size.y > 0.0:
					draw_rect(rect, colour)
			"polygon":
				var points: PackedVector2Array = command.get("points", PackedVector2Array())
				if points.size() >= 3:
					draw_colored_polygon(points, colour)
			"polyline":
				var path: PackedVector2Array = command.get("points", PackedVector2Array())
				if path.size() >= 2:
					draw_polyline(path, colour, float(command.get("width", 1.0)))
			"line":
				draw_line(command.get("from", Vector2.ZERO), command.get("to", Vector2.ZERO),
					colour, float(command.get("width", 1.0)))
			"disc":
				var radius := float(command.get("radius", 0.0))
				if radius > 0.0:
					draw_circle(command.get("centre", Vector2.ZERO), radius, colour)
