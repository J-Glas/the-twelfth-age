extends Node
## Age Evolution audio director - drop-in autoload for Godot 4.x.
##
## NOT TESTED IN GODOT. Godot is not installed in the research clone where this
## pack was produced, so this file has been written for the 4.x API but never
## executed. Treat the first run as the integration test, and see
## GODOT_INTEGRATION.md for the checklist.
##
## Responsibilities:
##   * load SOUND_MANIFEST.json and resolve event -> variant -> file
##   * pool AudioStreamPlayers per bus and enforce polyphony and cooldown
##   * apply per-sound trim, pitch jitter and loop points
##   * own the music and ambience players and crossfade between eras
##
## Usage from anywhere:
##   AudioDirector.play("combat.melee_hit", "medieval")
##   AudioDirector.play("ui.click")
##   AudioDirector.set_music("industrial")
##   AudioDirector.duck("Music", -6.0, 0.4)

const MANIFEST_PATH := "res://assets/audio/SOUND_MANIFEST.json"
const PACK_ROOT := "res://assets/audio/"
const VOICES_PER_BUS := 12
const MUSIC_FADE := 1.5
const AMBIENCE_FADE := 2.5

var _events: Dictionary = {}          # event name -> manifest event dict
var _sounds: Dictionary = {}          # id -> manifest sound dict
var _streams: Dictionary = {}         # id -> AudioStream
var _pools: Dictionary = {}           # bus -> Array[AudioStreamPlayer]
var _cooldown_until: Dictionary = {}  # id -> Time.get_ticks_msec() threshold
var _active: Dictionary = {}          # event -> int
var _rng := RandomNumberGenerator.new()
var _music: AudioStreamPlayer
var _ambience: AudioStreamPlayer
var _music_id: String = ""
var _ambience_id: String = ""

func _ready() -> void:
	_rng.randomize()
	process_mode = Node.PROCESS_MODE_ALWAYS
	_load_manifest()
	_music = _make_loop_player("Music")
	_ambience = _make_loop_player("Ambience")

# ---------------------------------------------------------------- loading

func _load_manifest() -> void:
	if not FileAccess.file_exists(MANIFEST_PATH):
		push_error("AudioDirector: missing %s" % MANIFEST_PATH)
		return
	var f := FileAccess.open(MANIFEST_PATH, FileAccess.READ)
	if f == null:
		push_error("AudioDirector: cannot open the manifest")
		return
	var data = JSON.parse_string(f.get_as_text())
	if typeof(data) != TYPE_DICTIONARY:
		push_error("AudioDirector: manifest is not valid JSON")
		return
	_events = data.get("events", {})
	for s in data.get("sounds", []):
		_sounds[s["id"]] = s

func _stream(id: String) -> AudioStream:
	if _streams.has(id):
		return _streams[id]
	var s: Dictionary = _sounds.get(id, {})
	if s.is_empty():
		push_error("AudioDirector: unknown sound id %s" % id)
		return null
	var stream: AudioStream = load(PACK_ROOT + s["file"])
	if stream == null:
		push_error("AudioDirector: cannot load %s" % s["file"])
		return null
	if s.get("loop", false) and stream is AudioStreamWAV:
		# The file is exactly the loop length; the seam was measured at that
		# point, so the loop must not be trimmed by the importer.
		stream.loop_mode = AudioStreamWAV.LOOP_FORWARD
		stream.loop_begin = 0
		stream.loop_end = int(round(float(s["duration_s"]) * float(stream.mix_rate)))
	_streams[id] = stream
	return stream

# ---------------------------------------------------------------- voices

func _make_loop_player(bus: String) -> AudioStreamPlayer:
	var p := AudioStreamPlayer.new()
	p.bus = bus
	p.process_mode = Node.PROCESS_MODE_ALWAYS
	add_child(p)
	return p

func _pool(bus: String) -> Array:
	if not _pools.has(bus):
		var arr: Array = []
		for i in VOICES_PER_BUS:
			var p := AudioStreamPlayer.new()
			p.bus = bus
			add_child(p)
			arr.append(p)
		_pools[bus] = arr
	return _pools[bus]

func _take_voice(bus: String) -> AudioStreamPlayer:
	var arr: Array = _pool(bus)
	for p in arr:
		if not p.playing:
			return p
	# steal the most advanced voice on this bus
	var best: AudioStreamPlayer = arr[0]
	for p in arr:
		if p.get_playback_position() > best.get_playback_position():
			best = p
	return best

# ---------------------------------------------------------------- API

## Play an event. `selector` is the era id ("medieval"), the weapon kind
## ("laser"), the resource kind ("coin"), or "" for events with no selector.
func play(event_name: String, selector: String = "", opts: Dictionary = {}) -> void:
	var meta: Dictionary = _events.get(event_name, {})
	if meta.is_empty():
		push_warning("AudioDirector: unknown event %s" % event_name)
		return
	var ids := _resolve(event_name, meta, selector)
	if ids.is_empty():
		return  # e.g. combat.gunshot before the Industrial Age
	var id: String = opts.get("id", ids[_rng.randi_range(0, ids.size() - 1)])
	var sound: Dictionary = _sounds[id]

	var now := Time.get_ticks_msec()
	if _cooldown_until.get(id, 0) > now:
		return
	if _active.get(event_name, 0) >= int(sound.get("polyphony", 4)):
		return
	_cooldown_until[id] = now + int(sound.get("cooldown_ms", 0))

	var stream := _stream(id)
	if stream == null:
		return
	var voice := _take_voice(str(sound.get("bus", "SFX")))
	voice.stream = stream
	voice.volume_db = float(sound.get("recommended_db", 0.0)) \
		+ float(opts.get("gain_db", 0.0))
	var jitter := float(opts.get("pitch_jitter", sound.get("pitch_jitter", 0.0)))
	voice.pitch_scale = 1.0 + _rng.randf_range(-jitter, jitter)
	voice.play()
	_active[event_name] = int(_active.get(event_name, 0)) + 1
	# decrement when the voice finishes
	var t := get_tree().create_timer(stream.get_length() / max(0.05, voice.pitch_scale))
	t.timeout.connect(func(): _active[event_name] = max(0, int(_active.get(event_name, 1)) - 1))

func _resolve(event_name: String, meta: Dictionary, selector: String) -> Array:
	var map: Dictionary = meta.get("selector_map", {})
	if map.is_empty():
		return []
	if meta.get("selector", "none") == "none":
		var all_ids: Array = []
		for v in map.values():
			all_ids.append_array(v)
		return all_ids
	if map.has(selector):
		return map[selector]
	# no variant for this selector: return nothing rather than the wrong sound
	return []

func set_music(era_id: String) -> void:
	_crossfade(_music, "music_%s_loop" % era_id, MUSIC_FADE, _music_id)
	_music_id = "music_%s_loop" % era_id

func set_ambience(era_id: String) -> void:
	_crossfade(_ambience, "ambience_%s_loop" % era_id, AMBIENCE_FADE, _ambience_id)
	_ambience_id = "ambience_%s_loop" % era_id

func _crossfade(player: AudioStreamPlayer, id: String, seconds: float,
		previous_id: String) -> void:
	if player == null or not _sounds.has(id):
		return
	if id == previous_id and player.playing:
		return
	var stream := _stream(id)
	if stream == null:
		return
	player.stream = stream
	player.volume_db = -40.0
	player.play()
	var tw := create_tween()
	tw.tween_property(player, "volume_db", 0.0, seconds)

## Lower a bus for a moment (era advance, stinger) and restore it.
func duck(bus: String, db: float, seconds: float) -> void:
	var idx := AudioServer.get_bus_index(bus)
	if idx < 0:
		return
	var tw := create_tween()
	tw.tween_method(func(v): AudioServer.set_bus_volume_db(idx, v),
		AudioServer.get_bus_volume_db(idx), db, 0.15)
	tw.tween_interval(max(0.0, seconds - 0.3))
	tw.tween_method(func(v): AudioServer.set_bus_volume_db(idx, v),
		db, 0.0, 0.3)

## True when an event has any variant for this selector, so callers can skip
## work for eras without the weapon (e.g. gunshots before the Industrial Age).
func has_event(event_name: String, selector: String = "") -> bool:
	var meta: Dictionary = _events.get(event_name, {})
	return not _resolve(event_name, meta, selector).is_empty()
