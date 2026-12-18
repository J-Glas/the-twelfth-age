extends Node
class_name AudioDirector

## The soundscape (REQ-L06).
##
## Two packs answer the same cue names. The nine synthesised cues of `pipelines/phase05_audio.py`
## still ship, and the studio's 193-file pack - staged by `pipelines/phase07_audio_prepare.py`
## and read through `res://data/audio_cues.json` - answers the same names with an
## era-appropriate take. The table is what decides; the old files stay as the fallback, so a
## missing table or an unreadable WAV leaves the game with the sound it had, never with silence
## that looks like a bug.
##
## Audio is presentation, exactly like the effects: a cue is fired from a signal or an event and
## never from inside a rule. Its pitch jitter uses its own generator, so no sound can move a
## roll the simulation reads (REQ-H01). With the volume at zero every cue returns immediately.
##
## Streams are loaded on first use and cached, because 190 files decoded up front would cost
## tens of megabytes of memory for sounds a given match may never reach.

const CUE_DIR := "res://assets/audio/"
const CUE_TABLE := "res://data/audio_cues.json"

## The previous pack, by cue name. Unchanged, and still the fallback.
const LEGACY_CUES := {
	"click": "ui_click.wav",
	"melee": "melee_impact.wav",
	"ranged": "ranged_shot.wav",
	"structure": "structure_impact.wav",
	"recruit": "recruit.wav",
	"era": "era_advance.wav",
	"victory": "victory.wav",
	"defeat": "defeat.wav",
}
const LEGACY_AMBIENCE := "ambience.wav"

## The era ladder, in the order `game/data/ages.json` declares it. Derived rather than typed
## out: the previous hard-coded list (stone, classical, medieval, industrial, futuristic) named
## the five delivered art ages, but every cue in the table is tagged with a prototype era id
## (mythic_dawn, arcane_empire, orbital). `find()` therefore always answered -1 and the
## nearest-era fallback could only ever return "", which meant a cue the pack scoped to some
## eras resolved to nothing and the game stayed silent without saying so.
const AGES_TABLE := "res://data/ages.json"

static var _era_order: Array[String] = []


static func era_order() -> Array[String]:
	if not _era_order.is_empty():
		return _era_order
	var text := FileAccess.get_file_as_string(AGES_TABLE)
	if text.is_empty():
		push_error("audio: %s could not be read; era-scoped cues have no ladder to fall back on" % AGES_TABLE)
		return _era_order
	var parsed: Variant = JSON.parse_string(text)
	if typeof(parsed) != TYPE_DICTIONARY:
		push_error("audio: %s is not a JSON object; era-scoped cues have no ladder" % AGES_TABLE)
		return _era_order
	for row in (parsed as Dictionary).get("eras", []):
		if typeof(row) != TYPE_DICTIONARY:
			continue
		var id := String((row as Dictionary).get("id", ""))
		if id != "":
			_era_order.append(id)
	if _era_order.is_empty():
		push_error("audio: %s declares no eras; era-scoped cues cannot resolve" % AGES_TABLE)
	return _era_order

## Players held for one-shots. A lane can land several hits in one frame and a turret can fire
## into the same frame as a melee blow; one player would cut the previous hit off.
const POOL := 10
## Fresh-install levels, each 0.0-1.0 and each reachable in full from the menu and pause
## sliders. There is no hidden cap below 1.0 on any channel: the effective gain of a channel
## is exactly master x channel, so 100% master and 100% music is full scale (0 dB). The old
## defaults (music 0.30, ambience 0.35) multiplied by a lowered master felt capped at half.
const DEFAULT_MASTER_VOLUME := 1.0
const DEFAULT_SFX_VOLUME := 0.8
const DEFAULT_AMBIENCE_VOLUME := 0.5
const DEFAULT_MUSIC_VOLUME := 0.7

## 0.0-1.0, set by the menu settings and pause sliders. Three settings, three kinds of
## sound: a player who wants the game quiet but still wants to hear a hit can have that.
var sfx_volume: float = DEFAULT_SFX_VOLUME
var ambience_volume: float = DEFAULT_AMBIENCE_VOLUME
var master_volume: float = DEFAULT_MASTER_VOLUME
var music_volume: float = DEFAULT_MUSIC_VOLUME
var _score: Dictionary = {}
var _mode := ""
var _outgoing: AudioStreamPlayer
var _blend := 1.0
var _paused := false
var enabled: bool = true
## Which era's takes a cue resolves to. Set by the battlefield when the era changes.
var era_id: String = "stone"

## cue name -> the table's row for it. Empty when the table could not be read.
var _cues: Dictionary = {}
var _streams: Dictionary = {}
var _legacy: Dictionary = {}
var _players: Array[AudioStreamPlayer] = []
var _next: int = 0
var _ambience: AudioStreamPlayer
var _music: AudioStreamPlayer
## cue name -> tick count of the last shot, for the pack's per-cue cooldown.
var _shot_at: Dictionary = {}
## Paths that were asked for and could not be read.
var _missing: PackedStringArray = []
## Presentation-only jitter, so ten identical hits do not sound like one sample.
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	_rng.seed = 20261209
	_load_table()
	for key in LEGACY_CUES.keys():
		var path: String = CUE_DIR + String(LEGACY_CUES[key])
		var legacy := _stream(path)
		if legacy != null:
			_legacy[key] = legacy
	for index in range(POOL):
		var player := AudioStreamPlayer.new()
		player.name = "Sfx%d" % index
		add_child(player)
		_players.append(player)
	_ambience = AudioStreamPlayer.new()
	_ambience.name = "Ambience"
	add_child(_ambience)
	_ambience.finished.connect(_loop_ambience)
	_music = AudioStreamPlayer.new()
	_music.name = "Music"
	add_child(_music)
	_outgoing = AudioStreamPlayer.new()
	_outgoing.name = "OutgoingMusic"
	add_child(_outgoing)
	var score: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://data/music.json"))
	if score is Dictionary:
		_score = score
	# Battle.setup can request a track before this node enters the tree.
	if _mode != "":
		start_music()


func _load_table() -> void:
	## The derived cue table, when it is there. A malformed table is not fatal: the director
	## falls back to the nine-file pack and a suite reports the difference.
	if not FileAccess.file_exists(CUE_TABLE):
		return
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(CUE_TABLE))
	if typeof(parsed) != TYPE_DICTIONARY:
		return
	var rows: Variant = (parsed as Dictionary).get("cues", {})
	if typeof(rows) == TYPE_DICTIONARY:
		_cues = rows


func play(cue: String, jitter: float = -1.0) -> void:
	## `jitter` under zero means "use the pack's own figure for this cue", which is what most
	## call sites want; a caller with a reason to override it still can.
	if not enabled or master_volume <= 0.0 or sfx_volume <= 0.0 or _players.is_empty():
		return
	if not _cues.is_empty() and _cues.has(cue):
		_play_from_table(cue, jitter)
		return
	_play_from_legacy(cue, jitter)


func _play_from_table(cue: String, jitter: float) -> void:
	var row: Dictionary = _cues[cue]
	var cooldown := int(row.get("cooldown_ms", 0))
	if cooldown > 0:
		var now := Time.get_ticks_msec()
		var last := int(_shot_at.get(cue, -1000000))
		if now - last < cooldown:
			return
		_shot_at[cue] = now
	var variant := _pick(row, era_id)
	if variant.is_empty():
		_play_from_legacy(cue, jitter)
		return
	var stream := _stream(String(variant.get("file", "")))
	if stream == null:
		_play_from_legacy(cue, jitter)
		return
	var amount := float(row.get("pitch_jitter", 0.0)) if jitter < 0.0 else jitter
	_speak(stream, linear_to_db(maxf(sfx_volume, 0.001)) + float(variant.get("gain_db", 0.0)),
		amount)


func _play_from_legacy(cue: String, jitter: float) -> void:
	var stream: AudioStream = _legacy.get(cue, null)
	if stream == null:
		return
	_speak(stream, linear_to_db(maxf(sfx_volume, 0.001)), 0.06 if jitter < 0.0 else jitter)


func _speak(stream: AudioStream, volume_db: float, jitter: float) -> void:
	var player: AudioStreamPlayer = _players[_next]
	_next = (_next + 1) % _players.size()
	player.stream = stream
	player.volume_db = volume_db + linear_to_db(master_volume)
	player.pitch_scale = 1.0 + (_rng.randf_range(-jitter, jitter) if jitter > 0.0 else 0.0)
	player.play()


func _pick(row: Dictionary, era: String) -> Dictionary:
	## An era's own take first, then anything the pack left untagged, then - when the pack
	## limited the cue to some eras and this is not one of them - the nearest era it does
	## cover. That last step is what keeps an era-scoped cue from falling silent: the pack
	## gives firearms to two ages on purpose and none to the other three, so a cue asked for in
	## a stone age must still make a sound (REQ-L06).
	var variants: Array = row.get("variants", [])
	var exact: Array = []
	var untagged: Array = []
	var by_era: Dictionary = {}
	for variant in variants:
		if typeof(variant) != TYPE_DICTIONARY:
			continue
		var raw_era: Variant = (variant as Dictionary).get("era", "")
		var variant_era := "" if raw_era == null else String(raw_era)
		if variant_era == era:
			exact.append(variant)
		elif variant_era == "":
			untagged.append(variant)
		else:
			if not by_era.has(variant_era):
				by_era[variant_era] = []
			(by_era[variant_era] as Array).append(variant)
	if not exact.is_empty():
		return exact[_rng.randi_range(0, exact.size() - 1)]
	if not untagged.is_empty():
		## Several takes of the same cue exist so a repeated hit does not sound copied.
		return untagged[_rng.randi_range(0, untagged.size() - 1)]
	var nearest := _nearest_era(era, by_era.keys())
	if nearest != "":
		var takes: Array = by_era[nearest]
		return takes[_rng.randi_range(0, takes.size() - 1)]
	return {}


func _nearest_era(era: String, covered: Array) -> String:
	## The covered era closest to the one asked for, measured on ages.json's own ladder. Ties
	## break towards the earlier age, so the answer is a rule rather than a coin toss.
	var order := era_order()
	var at := order.find(era)
	if at < 0:
		return ""
	var best := ""
	var best_distance := 1 << 30
	for candidate in covered:
		var index := order.find(String(candidate))
		if index < 0:
			continue
		var distance: int = absi(index - at)
		if distance < best_distance:
			best_distance = distance
			best = String(candidate)
	return best


func resolve(cue: String, era: String) -> String:
	## The file a cue resolves to for an era - the same decision `play` makes, without a
	## player, so a suite can hold every cue to every age instead of trusting the table's
	## shape. Empty means the cue is not in the table at all.
	if cue == "music":
		return score_path(era)
	if not _cues.has(cue):
		return ""
	return String(_pick(_cues[cue], era).get("file", ""))


func _stream(path: String) -> AudioStream:
	if path.is_empty():
		return null
	if _streams.has(path):
		return _streams[path]
	var found: AudioStream = null
	if ResourceLoader.exists(path):
		found = load(path) as AudioStream
	if found == null and not _missing.has(path):
		_missing.append(path)
	_streams[path] = found
	return found


func set_era(era: String) -> void:
	## A different era is a different material table, so the bed changes with it.
	if era == era_id or era.is_empty():
		return
	era_id = era
	if _ambience != null and _ambience.playing:
		start_ambience()
	if _mode == "battle":
		start_music()


func start_ambience() -> void:
	if _mode == "menu" or _ambience == null or master_volume <= 0.0 or ambience_volume <= 0.0 or not enabled:
		return
	var stream := _cue_stream("ambience", era_id)
	if stream == null:
		stream = _stream(CUE_DIR + LEGACY_AMBIENCE)
	if stream == null:
		return
	_ambience.stream = _loop(stream)
	_ambience.volume_db = linear_to_db(maxf(
		ambience_volume * master_volume, 0.001))
	_ambience.play()


func score_path(era: String) -> String:
	var tracks: Dictionary = _score.get("eras", {})
	var slots: Array = _score.get("progression", [])
	var index := era_order().find(era)
	var fallback := String(slots[index]) if index >= 0 and index < slots.size() else ""
	return "res://score/%s.wav" % tracks.get(era, fallback)


func start_music(mode: String = "") -> void:
	if mode != "":
		_mode = mode
	if _music == null or _mode == "" or master_volume <= 0.0 or music_volume <= 0.0 or not enabled:
		return
	var bed := _mode == "battle" or _mode == "menu"
	var path := score_path(era_id) if _mode == "battle" else "res://score/%s.wav" % _score.get(_mode, "")
	var track := _stream(path)
	if track == null:
		return
	if _music.playing and _music.stream == track:
		return
	if _music.playing:
		_outgoing.stop()
		var spare := _outgoing
		_outgoing = _music
		_music = spare
		_blend = 0.0
	_music.stream = _loop(track) if bed else track
	_mix_music()
	_music.play()
	_music.stream_paused = _paused


func finish_music(result: String) -> void:
	# A muted or completed one-shot must never restart on a settings change.
	if result == "draw":
		stop_music()
	else:
		start_music(result)
	_mode = ""


func _process(delta: float) -> void:
	if _blend >= 1.0 or _paused:
		return
	_blend = minf(1.0, _blend + delta / (0.12 if _mode == "" else 1.5))
	_mix_music()
	if _blend >= 1.0:
		_outgoing.stop()


func _mix_music() -> void:
	# Exactly master x music, crossfade aside: no extra factor caps the slider below 100%.
	var gain := music_volume * master_volume
	if _music != null:
		_music.volume_db = linear_to_db(maxf(0.00001, gain * sqrt(_blend)))
	if _outgoing != null:
		_outgoing.volume_db = linear_to_db(maxf(0.00001, gain * sqrt(1.0 - _blend)))


func stop_ambience() -> void:
	if _ambience != null:
		_ambience.stop()


func stop_music() -> void:
	if _music != null:
		_music.stop()
	if _outgoing != null:
		_outgoing.stop()
	_blend = 1.0


func set_sfx_volume(value: float) -> void:
	sfx_volume = clampf(value, 0.0, 1.0)
	if sfx_volume <= 0.0:
		for player in _players:
			player.stop()


func set_master_volume(value: float) -> void:
	master_volume = clampf(value, 0.0, 1.0)
	if master_volume <= 0.0:
		# Silence is immediate: a cue already in flight must not finish at its old level.
		# A mere level change keeps short in-flight cues instead of chopping every slider
		# step; the next cue reads the new master level.
		for player in _players:
			player.stop()
		stop_ambience()
		stop_music()
		return
	if _ambience != null:
		if _ambience.playing:
			_ambience.volume_db = linear_to_db(maxf(
				ambience_volume * master_volume, 0.001))
		else:
			start_ambience()
	if _music != null:
		if _music.playing:
			_mix_music()
		else:
			start_music()


func set_ambience_volume(value: float) -> void:
	ambience_volume = clampf(value, 0.0, 1.0)
	if ambience_volume <= 0.0:
		stop_ambience()
	elif _ambience != null:
		if _ambience.playing:
			_ambience.volume_db = linear_to_db(maxf(
				ambience_volume * master_volume, 0.001))
		else:
			start_ambience()


func set_music_volume(value: float) -> void:
	music_volume = clampf(value, 0.0, 1.0)
	if music_volume <= 0.0:
		stop_music()
		return
	if _music != null and _music.playing:
		_mix_music()
	else:
		start_music()


func _cue_stream(cue: String, era: String) -> AudioStream:
	## The stream for a cue's era take, or the pack's untagged take, or null.
	if _cues.is_empty() or not _cues.has(cue):
		return null
	var variant := _pick(_cues[cue], era)
	if variant.is_empty():
		return null
	return _stream(String(variant.get("file", "")))


func _loop(stream: AudioStream) -> AudioStream:
	## The beds are cut with a cross-faded loop point in the pipeline; asking the stream to
	## loop is what makes that seam the only seam.
	if stream is AudioStreamWAV:
		var wav: AudioStreamWAV = stream
		wav.loop_mode = AudioStreamWAV.LOOP_FORWARD
		wav.loop_end = roundi(wav.get_length() * float(wav.mix_rate))
	return stream


func _loop_ambience() -> void:
	if _ambience != null and _ambience.stream != null and ambience_volume > 0.0 \
			and master_volume > 0.0:
		_ambience.play()


func set_muted(muted: bool) -> void:
	enabled = not muted
	if muted:
		for player in _players:
			player.stop()
		stop_ambience()
		stop_music()
		return
	if master_volume > 0.0:
		if _ambience != null and not _ambience.playing:
			start_ambience()
		if _music != null and not _music.playing:
			start_music()


func is_muted() -> bool:
	return not enabled


func set_stream_paused(paused_state: bool) -> void:
	_paused = paused_state
	for player in _players:
		if player != null:
			player.stream_paused = paused_state
	if _ambience != null:
		_ambience.stream_paused = paused_state
	if _music != null:
		_music.stream_paused = paused_state
	if _outgoing != null:
		_outgoing.stream_paused = paused_state


func enabled_factor() -> float:
	return 1.0 if enabled else 0.0


func cue_names() -> Array:
	## What a suite can hold the director to: every cue the game fires resolved to something.
	if not _cues.is_empty():
		return _cues.keys()
	return _legacy.keys()


func missing() -> PackedStringArray:
	## Files that were asked for and could not be read, for a report to name.
	return _missing
