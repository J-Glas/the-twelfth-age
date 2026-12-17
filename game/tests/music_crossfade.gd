extends "res://tests/test_harness.gd"

## Issue #248: every era owns a distinct score master and AudioDirector crossfades to it.


const Director := preload("res://scripts/audio_director.gd")


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	await process_frame
	var sound := Director.new()
	root.add_child(sound)
	await process_frame
	sound.set_master_volume(1.0)
	sound.set_music_volume(0.7)
	var missing := false
	var tracks := {}
	for era in Director.era_order():
		var path := sound.score_path(era)
		if not FileAccess.file_exists(path):
			check(false, "era %s score file exists" % era, path)
			missing = true
			continue
		if not ResourceLoader.exists(path):
			check(false, "era %s score resource loads" % era, path)
			missing = true
			continue
		var track := load(path) as AudioStream
		if track == null:
			check(false, "era %s score resource loads" % era, path)
			missing = true
			continue
		tracks[path] = track
	if missing:
		sound.queue_free()
		print(JSON.stringify(summary("music_crossfade")))
		quit(1)
		return
	var victory_path := "res://score/victory.wav"
	if not ResourceLoader.exists(victory_path):
		check(false, "victory score resource loads", victory_path)
		sound.queue_free()
		print(JSON.stringify(summary("music_crossfade")))
		quit(1)
		return
	var victory := load(victory_path) as AudioStream
	if victory == null:
		check(false, "victory score resource loads", victory_path)
		sound.queue_free()
		print(JSON.stringify(summary("music_crossfade")))
		quit(1)
		return
	sound.set_era(Director.era_order()[0])
	sound.start_music("battle")
	check(sound._music.playing, "battle music starts on the first era")

	var paths := {}
	var previous: AudioStream = sound._music.stream
	for era in Director.era_order():
		var path := sound.score_path(era)
		check(not paths.has(path), "era %s resolves a distinct score path" % era, path)
		check(FileAccess.file_exists(path), "era %s score file exists" % era, path)
		paths[path] = true
		sound.set_era(era)
		check(sound._music.playing and sound._music.stream == tracks[path],
			"AudioDirector follows %s" % era)
		if previous != sound._music.stream:
			check(sound._outgoing.playing and sound._outgoing.stream == previous,
				"era %s crossfade overlaps the outgoing arrangement" % era)
			sound._process(2.0)
			check(not sound._outgoing.playing,
				"era %s crossfade releases the outgoing arrangement" % era)
		previous = sound._music.stream

	check(paths.size() == 12, "all twelve eras resolve to twelve distinct tracks", str(paths.size()))
	sound.finish_music("victory")
	check(sound._music.stream == victory
		and (sound._music.stream as AudioStreamWAV).loop_mode == AudioStreamWAV.LOOP_DISABLED,
		"victory remains a separate one-shot")
	sound.queue_free()
	print(JSON.stringify(summary("music_crossfade")))
	quit(0 if failures.is_empty() else 1)
