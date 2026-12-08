extends Node2D
class_name SkeletalRig

## Reusable side-view humanoid rig for Age Evolution.
##
## The rig is data, not a hand-authored scene: game/data/rigs/<name>.json lists
## the bones (parent, offset, rest rotation) and which generated body part hangs
## off which bone; game/data/rigs/presets/<action>.json lists rotation tracks.
## Any preset therefore works on any rig whose bone names match, which is what
## makes the animation presets reusable for future units.

var rig_def: Dictionary = {}
var parts_meta: Dictionary = {}
var preset: Dictionary = {}
var bone_nodes: Dictionary = {}
var rest_rotation: Dictionary = {}
var skeleton: Skeleton2D
var badge: Polygon2D

var time := 0.0
var playing := true
var speed_multiplier := 1.0
var team := "blue"
var warnings: Array = []

const TEAM_COLOURS := {
	"blue": Color(0.18, 0.42, 0.84),
	"orange": Color(0.89, 0.45, 0.13),
}


func build(rig_path: String, team_name: String = "blue") -> void:
	team = team_name
	rig_def = _read_json(rig_path)
	if rig_def.is_empty():
		warnings.append("rig definition missing: %s" % rig_path)
		return
	var parts_path: String = rig_def.get("parts_file", "")
	parts_meta = _read_json(parts_path)
	if parts_meta.is_empty():
		warnings.append("rig parts metadata missing: %s" % parts_path)
		return

	skeleton = Skeleton2D.new()
	skeleton.name = "Skeleton2D"
	add_child(skeleton)

	for bone in rig_def.get("bones", []):
		var b := Bone2D.new()
		b.name = String(bone["name"])
		var parent_name = bone.get("parent")
		var pos := Vector2(bone["pos"][0], bone["pos"][1])
		var rest := float(bone.get("rest", 0.0))
		b.position = pos
		b.rotation_degrees = rest
		b.length = float(bone.get("length", 0))
		if parent_name == null:
			skeleton.add_child(b)
		else:
			var parent = bone_nodes.get(String(parent_name))
			if parent == null:
				warnings.append("bone %s references unknown parent %s" % [bone["name"], parent_name])
				continue
			parent.add_child(b)
		b.rest = b.transform
		bone_nodes[String(bone["name"])] = b
		rest_rotation[String(bone["name"])] = rest

	var parts_root: String = rig_def.get("parts_root", "res://assets/phase02/rig")
	for part in rig_def.get("parts", []):
		var pname := String(part["name"])
		var bone_name := String(part["bone"])
		if not bone_nodes.has(bone_name):
			warnings.append("part %s has no bone %s" % [pname, bone_name])
			continue
		var meta = parts_meta.get(pname)
		if meta == null:
			warnings.append("part %s has no generated part" % pname)
			continue
		var tex_path := "%s/%s" % [parts_root, String(meta["file"])]
		if String(part.get("tint", "")) == "team" and team != "neutral":
			var tinted := "%s/%s_%s.png" % [parts_root, String(meta["file"]).get_basename(), team]
			if ResourceLoader.exists(tinted):
				tex_path = tinted
		if not ResourceLoader.exists(tex_path):
			warnings.append("texture missing: %s" % tex_path)
			continue
		var s := Sprite2D.new()
		s.name = "%s_%s" % [pname, bone_name]
		s.texture = load(tex_path)
		s.centered = false
		s.offset = -Vector2(meta["pivot"][0], meta["pivot"][1])
		s.rotation_degrees = float(part.get("rot", 0.0))
		s.z_index = int(part.get("z", 0))
		if part.has("scale"):
			s.scale = Vector2.ONE * float(part["scale"])
		if part.has("shade"):
			s.modulate = Color(1, 1, 1) * float(part["shade"])
		bone_nodes[bone_name].add_child(s)

	badge = Polygon2D.new()
	badge.visible = team != "neutral"
	badge.name = "TeamBadge"
	badge.color = TEAM_COLOURS.get(team, Color.WHITE)
	badge.z_index = 40
	add_child(badge)
	_update_badge()


func _update_badge() -> void:
	if badge == null:
		return
	var head = bone_nodes.get("head")
	if head == null:
		return
	var hp: Vector2 = to_local(head.global_position)
	var top := hp.y - 58.0
	var cx := hp.x
	var s := 7.0
	if team == "blue":  # triangle: survives greyscale, colourblind-safe with orange squares
		badge.polygon = PackedVector2Array([Vector2(cx, top - s), Vector2(cx - s, top + s), Vector2(cx + s, top + s)])
	else:  # square
		badge.polygon = PackedVector2Array([Vector2(cx - s, top - s), Vector2(cx + s, top - s),
			Vector2(cx + s, top + s), Vector2(cx - s, top + s)])


func set_preset(path_or_name: String) -> Dictionary:
	var p := path_or_name
	if not p.begins_with("res://"):
		p = "res://data/rigs/presets/%s.json" % path_or_name
	preset = _read_json(p)
	if preset.is_empty():
		warnings.append("preset missing: %s" % p)
	time = 0.0
	for bone_name in preset.get("bones", {}).keys():
		if not bone_nodes.has(String(bone_name)):
			warnings.append("preset track %s has no bone in this rig" % bone_name)
	return preset


func frame_count() -> int:
	return int(preset.get("root", []).size())


func set_frame(index: int) -> void:
	var n := frame_count()
	if n <= 0:
		return
	var dur := float(preset.get("duration", 1.0))
	time = (float(index) / float(n)) * dur
	_apply(time)


func set_normalised(t: float) -> void:
	time = t * float(preset.get("duration", 1.0))
	_apply(time)


func _process(delta: float) -> void:
	if not playing or preset.is_empty():
		return
	time += delta * speed_multiplier
	_apply(time)


func _apply(t: float) -> void:
	var n := frame_count()
	if n == 0:
		return
	var dur := float(preset.get("duration", 1.0))
	var loop := bool(preset.get("loop", true))
	var pos := (t / dur) * float(n)
	if loop:
		pos = fmod(pos, float(n))
		if pos < 0.0:
			pos += float(n)
	else:
		pos = clampf(pos, 0.0, float(n) - 1.0)
	var i0 := int(floor(pos))
	var i1 := i0 + 1
	if i1 >= n:
		i1 = 0 if loop else n - 1
	var f := pos - float(i0)
	if String(preset.get("interp", "smooth")) == "smooth":
		f = f * f * (3.0 - 2.0 * f)

	var bones: Dictionary = preset.get("bones", {})
	for bone_name in bones:
		var track: Array = bones[bone_name]
		if track.size() < n or not bone_nodes.has(String(bone_name)):
			continue
		var a := float(track[i0])
		var b := float(track[i1])
		var v: float = a + (b - a) * f
		var bone: Bone2D = bone_nodes[String(bone_name)]
		bone.rotation_degrees = rest_rotation[String(bone_name)] + v

	var root_track: Array = preset.get("root", [])
	if root_track.size() >= n:
		var ra := float(root_track[i0])
		var rb := float(root_track[i1])
		skeleton.position.y = ra + (rb - ra) * f


func animation_length() -> float:
	return float(preset.get("duration", 1.0))


func _read_json(path: String) -> Dictionary:
	if path.is_empty() or not FileAccess.file_exists(path):
		return {}
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(path))
	return parsed if parsed is Dictionary else {}


func debug_dump() -> void:
	for bone_name in bone_nodes:
		var b = bone_nodes[bone_name]
		print("bone %-14s pos=%s rot=%.1f children=%d" % [bone_name, b.position, b.rotation_degrees, b.get_child_count()])
		for c in b.get_children():
			if c is Sprite2D:
				print("   sprite %-22s tex=%s size=%s visible=%s z=%d" % [c.name, c.texture != null,
					(c.texture.get_size() if c.texture else Vector2.ZERO), c.visible, c.z_index])
