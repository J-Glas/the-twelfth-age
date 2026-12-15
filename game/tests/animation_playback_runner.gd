extends "res://tests/test_harness.gd"

## Run the playback section of scene_smoke independently.
func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	await preload("res://tests/animation_playback.gd").run(self)
	print(JSON.stringify(summary("animation_playback")))
	quit(0 if failures.is_empty() else 1)
