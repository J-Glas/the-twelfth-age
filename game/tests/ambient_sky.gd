extends "res://tests/test_harness.gd"


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var field := BattlefieldBackground.new()
	root.add_child(field)
	var data := GameData.shared()
	var table: Dictionary = preload("res://data/ambient.json").data
	for i in range(data.eras.size()):
		var era: String = data.era(i).id
		field.build(data.balance.battlefield, era, data.palette_for_era(i),
			data.palette_composition())
		var sky := field.ambient
		check(sky._tracks.size() == table.get(era, {}).size(), era + " loads its tracks")
		check(sky.get_index() > field._art_field_group.get_index()
			and sky.get_index() < field._art_mid_group.get_index(), era + " sky order")
		for track in sky._tracks:
			var spec: Dictionary = track.spec
			var label: String = spec.file
			check(track.frames.get_frame_count(&"default") == spec.frames, label + " frames")
			if spec.copies == 0:
				track.wait = 0.01
				sky.advance(0.02)
				check(track.items.size() == 1, label + " spawns")
			var sprite: AnimatedSprite2D = track.items[0].sprite
			var start := sprite.frame
			sky.advance(1.0 / spec.fps)
			check(sprite.frame != start, label + " advances")
			for pan in [0, 640, 1280]:
				field.set_view_offset(pan)
				if spec.get("tile", false):
					var left: float = track.items[0].sprite.position.x
					check(left <= pan and left + 4 * spec.size >= pan + 1280, "rain coverage")
				else:
					check(sprite.position.y + spec.size / 2 <= 580, label + " above lane")
			if spec.copies == 0:
				sky.advance(1.5)
				check(track.items.is_empty() and sprite.is_queued_for_deletion(), label + " expires")
		field.set_view_offset(0)
	field.build(data.balance.battlefield, "cosmic_age", data.palette_for_era(11),
		data.palette_composition(), [], true)
	check(field.ambient == null, "reduced motion disables sky animation")
	field.set_ambient_enabled(true)
	check(field.ambient != null and field.ambient.get_child_count() == 3, "motion resumes")
	field.free()
	print(JSON.stringify(summary("ambient_sky")))
	quit(0 if failures.is_empty() else 1)
