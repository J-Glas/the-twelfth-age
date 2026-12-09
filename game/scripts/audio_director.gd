extends Node
class_name AudioDirector

## The soundscape (REQ-L06).
##
## Every cue ships as a WAV synthesised by `pipelines/phase05_audio.py` in this repository, so
## nothing in the pack was downloaded, sampled or licensed from somewhere else. The director is
## a plain Node: it owns one player per cue, a looping ambience bed, and two volume settings a
## player can change from the pause sheet.
##
## Audio is presentation, exactly like the effects: a cue is fired from a signal or an event and
## never from inside a rule. Its pitch jitter uses its own generator, so no sound can move a
## roll the simulation reads (REQ-H01). With the volume at zero every cue returns immediately.

const CUE_DIR := "res://assets/audio/"
const CUES := {
	"click": "ui_click.wav",
	"melee": "melee_impact.wav",
	"ranged": "ranged_shot.wav",
	"structure": "structure_impact.wav",
	"recruit": "recruit.wav",
	"era": "era_advance.wav",
	"victory": "victory.wav",
	"defeat": "defeat.wav",
}
const AMBIENCE := "ambience.wav"

## 0.0-1.0, set by the pause sheet. Two settings, two kinds of sound: a player who wants the
## game quiet but still wants to hear a hit can have that.
var sfx_volume: float = 0.7
var ambience_volume: float = 0.35
var enabled: bool = true

var _streams: Dictionary = {}
var _players: Array[AudioStreamPlayer] = []
var _next: int = 0
var _ambience: AudioStreamPlayer
## Presentation-only jitter, so ten identical hits do not sound like one sample.
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	_rng.seed = 20261209
	for key in CUES.keys():
		var path: String = CUE_DIR + String(CUES[key])
		if ResourceLoader.exists(path):
			_streams[key] = load(path)
	# A small pool: a lane can produce several hits in one frame, and one player would cut the
	# previous hit off.
	for index in range(6):
		var player := AudioStreamPlayer.new()
		player.name = "Sfx%d" % index
		add_child(player)
		_players.append(player)
	var ambience_path: String = CUE_DIR + AMBIENCE
	if ResourceLoader.exists(ambience_path):
		_streams["ambience"] = load(ambience_path)
		_ambience = AudioStreamPlayer.new()
		_ambience.name = "Ambience"
		add_child(_ambience)
		_ambience.finished.connect(_loop_ambience)


func play(cue: String, jitter: float = 0.06) -> void:
	if not enabled or sfx_volume <= 0.0 or not _streams.has(cue) or _players.is_empty():
		return
	var player: AudioStreamPlayer = _players[_next]
	_next = (_next + 1) % _players.size()
	player.stream = _streams[cue]
	player.volume_db = linear_to_db(maxf(sfx_volume, 0.001))
	player.pitch_scale = 1.0 + _rng.randf_range(-jitter, jitter)
	player.play()


func start_ambience() -> void:
	if _ambience == null:
		return
	_ambience.stream = _streams.get("ambience", null)
	if _ambience.stream == null:
		return
	if _ambience.stream is AudioStreamWAV:
		# The bed is cut with a cross-faded loop point in the pipeline; asking the stream to
		# loop is what makes that seam the only seam.
		var wav: AudioStreamWAV = _ambience.stream
		wav.loop_mode = AudioStreamWAV.LOOP_FORWARD
		wav.loop_end = int(wav.get_length() * float(wav.mix_rate))
	_ambience.volume_db = linear_to_db(maxf(ambience_volume * enabled_factor(), 0.001))
	_ambience.play()


func stop_ambience() -> void:
	if _ambience != null:
		_ambience.stop()


func set_sfx_volume(value: float) -> void:
	sfx_volume = clampf(value, 0.0, 1.0)


func set_ambience_volume(value: float) -> void:
	ambience_volume = clampf(value, 0.0, 1.0)
	if _ambience != null and _ambience.playing:
		_ambience.volume_db = linear_to_db(maxf(ambience_volume * enabled_factor(), 0.001))


func _loop_ambience() -> void:
	if _ambience != null and _ambience.stream != null:
		_ambience.play()


func enabled_factor() -> float:
	return 1.0 if enabled else 0.0


func cue_names() -> Array:
	## What a suite can hold the director to: every declared cue resolved to a stream.
	return _streams.keys()
