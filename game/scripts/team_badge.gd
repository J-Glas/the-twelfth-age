extends RefCounted
class_name TeamBadge

const SIDE_PLAYER := 0
const SIDE_ENEMY := 1

const TEAM_COLOURS := {
	SIDE_PLAYER: Color(0.16, 0.42, 0.86),
	SIDE_ENEMY: Color(0.91, 0.47, 0.13),
}
const TEAM_NAMES := {
	SIDE_PLAYER: "blue",
	SIDE_ENEMY: "orange",
}


static func team_name(side: int) -> String:
	return TEAM_NAMES.get(side, "blue")


static func team_colour(side: int) -> Color:
	return TEAM_COLOURS.get(side, Color.WHITE)


static func paint(image: Image, side: int, centre: Vector2i, radius: int) -> void:
	var outline := Color(0.05, 0.05, 0.07)
	var fill := Color(0.96, 0.97, 1.0)
	for y in range(centre.y - radius, centre.y + radius + 1):
		for x in range(centre.x - radius, centre.x + radius + 1):
			var offset := Vector2i(x - centre.x, y - centre.y)
			var inside := false
			var edge := false
			if side == SIDE_PLAYER:
				var distance_squared := offset.length_squared()
				inside = distance_squared <= radius * radius
				edge = distance_squared > (radius - 1) * (radius - 1)
			else:
				var manhattan_distance := absi(offset.x) + absi(offset.y)
				inside = manhattan_distance <= radius
				edge = manhattan_distance > radius - 1
			if inside:
				image.set_pixel(x, y, outline if edge else fill)


static func add_fallback(node: Node2D, side: int, height: float, width: float) -> void:
	var radius := minf(width, height) * 0.12
	var centre := Vector2(0.0, -height * 0.55)
	var points := PackedVector2Array()
	if side == SIDE_PLAYER:
		for index in range(16):
			var angle := TAU * float(index) / 16.0
			points.append(centre + Vector2(cos(angle), sin(angle)) * radius)
	else:
		points = PackedVector2Array([
			centre + Vector2(0.0, -radius),
			centre + Vector2(radius, 0.0),
			centre + Vector2(0.0, radius),
			centre + Vector2(-radius, 0.0),
		])
	var outline_points := PackedVector2Array()
	for point in points:
		outline_points.append(centre + (point - centre) * 1.25)
	var outline := Polygon2D.new()
	outline.name = "TeamBadgeOutline"
	outline.polygon = outline_points
	outline.color = Color(0.05, 0.05, 0.07)
	node.add_child(outline)
	var badge := Polygon2D.new()
	badge.name = "TeamBadge"
	badge.polygon = points
	badge.color = team_colour(side).lightened(0.35)
	node.add_child(badge)
