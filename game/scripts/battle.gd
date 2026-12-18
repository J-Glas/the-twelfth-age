extends Node2D
class_name Battle

const FATAL := preload("res://scripts/fatal_data.gd")
## The contact-effect and damage-number layer (game/scripts/battle_fx.gd): the rules of the
## match and the drawing of their consequences are separate files, so a change to how an effect
## looks cannot move a rule.
const BattleFx := preload("res://scripts/battle_fx.gd")

## The battlefield: two bases, the units both sides train, projectiles, turrets, and the
## rules that decide a match.
##
## Everything numeric comes from `res://data/*.json` (D8, REQ-B09). Simulated time is
## advanced by `step(delta)` and `_process` only calls it, so a headless test can run ten
## minutes of match in a fraction of a second through exactly the code the player runs
## (D48).
##
## Distances are measured as `gap`: the empty pixels between two bodies, not the distance
## between their centres. `attack_range` in the data is a gap, which makes "melee" a small
## number and "ranged" a large one regardless of how wide a sprite happens to be.

signal match_ended(result: String)
signal refused(side: int, reason: String)
## An era was actually reached, and not merely affordable (REQ-I04). The HUD announces this
## moment; the simulation itself draws nothing from it.
signal era_advanced(side: int, era_index: int)
## A base reinforcement succeeded. The values are the exact transaction the HUD announces.
signal base_upgraded(side: int, max_health_gain: float, heal: float)
## An era special was fired. The HUD paints the cooldown from this rather than from a timer of
## its own, so the button cannot show a charge the simulation does not have.
signal special_fired(side: int, special_id: String)
signal special_telegraphed(side: int, special_id: String, positions: Array)
## The game speed actually applied changed (crunch 2026-12-16). Presentation only: the HUD
## repaints its readout from this, and no rule reads it.
signal game_speed_changed(speed: float)

const SIDE_PLAYER := 0
const SIDE_ENEMY := 1
const SIDES := [SIDE_PLAYER, SIDE_ENEMY]

const CYCLES := ["idle", "walk", "attack", "hit", "death"]

const TEAM_COLOURS := TeamBadge.TEAM_COLOURS
const TEAM_NAMES := TeamBadge.TEAM_NAMES

## The effect stream starts from the match seed so that a replay of the same match looks the
## same, but is offset so it is a second stream rather than the first one restarted: effects
## and simulation never share a draw (REQ-H01).
const FX_SEED_SALT := 0x5eedf00d

## The hit reaction is a tint on the sprite rather than only the "hit" cycle, so a unit
## whose art fell back to a one-frame placeholder still shows that it was struck.
const HIT_FLASH_COLOUR := Color(1.9, 1.35, 1.35)

## Contact effects (REQ-I02). A damage number says how much; these say that something
## touched something - dust where a melee blow lands, debris when a unit breaks apart, a
## flash at the muzzle of a shot. Their lifetimes, particle counts and the ceiling on how
## many may exist come from `balance.json` under `fx`.
const FX_SECTION := "fx"
const FX_DUST := "dust"
const FX_DEBRIS := "debris"
const FX_MUZZLE := "muzzle"
const FX_FOOTFALL := "footfall"
const FX_STRUCTURE := "structure"
const FX_RECRUIT := "recruit"
const FX_SMOKE := "smoke"
## The era special's own effect. Not a bigger `debris`: an ability that reads as a hard hit is
## a hit, and the one moment a match has must be legible as itself (spec §4, REQ-I04).
const FX_SPECIAL := "era_special"
## The player era-up celebration burst (issue #235): glitter and a shockwave ring at
## the player's own base, in the new era's accent. Presentation only.
const FX_GLITTER := "era_glitter"
const FX_SHOCKWAVE := "era_shockwave"
const FX_KINDS := [FX_DUST, FX_DEBRIS, FX_MUZZLE, FX_FOOTFALL, FX_STRUCTURE, FX_RECRUIT,
	FX_SMOKE, FX_SPECIAL, FX_GLITTER, FX_SHOCKWAVE]

## The era special cinematic's phases (issue #237), in simulation seconds from
## `balance.json` -> `fx.era_special`: build-up (glow + telegraph markers at strike positions
## locked when the special is activated) -> descent (the special's body falls from the top of
## the screen to those positions) -> impact (the only moment damage lands) -> aftermath
## (shockwave and lingering smoke, no further damage). The pending entry carries its phase so
## a suite can read the sequence a player watches; the strings are the contract.
const SPECIAL_PHASE_BUILDUP := "buildup"
const SPECIAL_PHASE_DESCENT := "descent"
const SPECIAL_PHASE_AFTERMATH := "aftermath"


class Fighter extends RefCounted:
	## One thing on the battlefield: a unit, a turret, or a base. They share a shape
	## because they share the rules - every one of them is targetable, damageable and
	## able to strike back.
	var kind: String = "unit"
	var uid: int = 0
	var unit_id: String = ""
	var side: int = 0
	var x: float = 0.0
	var radius: float = 28.0
	var health: float = 1.0
	var max_health: float = 1.0
	var damage: float = 0.0
	var attack_range: float = 0.0
	var attack_interval: float = 1.0
	var move_speed: float = 0.0
	var stride_length: float = 64.0
	var heavy_steps: bool = false
	var footstep_x: float = 0.0
	var projectile: bool = false
	var projectile_speed: float = 0.0
	var splash_radius: float = 0.0
	## What this body's blows count as and what it counts as when struck (REQ-H07). Both are
	## declared per row in the data; the multiplier between the two comes from balance.json
	## under `combat` and is the identity for every pair on the delivered roster, so carrying
	## these changes no number - it makes a counter expressible without a branch here.
	var attack_type: String = ""
	var armor_class: String = ""
	## The armour class this body prefers to shoot when its data row declares one
	## (`preferred_target` in units.json). `_acquire_target` reads it, so a counter
	## preference is a data edit and not a branch per unit. "" means no preference.
	var preferred_target: String = ""
	## The movement trait behind a skirmisher row: when a unit's data row declares
	## `kite_radius` in units.json, the nearest enemy inside that radius is retreated
	## from at move_speed instead of being traded with. 0 (the default) means no kiting,
	## so every body without the field moves exactly as before.
	var kite_radius: float = 0.0
	var base_followup_multiplier: float = 1.0
	var charging_base_shot := false
	var bounty: float = 0.0
	var alive: bool = true
	var cooldown: float = 0.0
	var state: String = "advance"
	var target = null
	var hurt_timer: float = 0.0
	var death_timer: float = 0.0
	var movable: bool = false
	## A turret's place on its own side of the field. The slot decides the position, so a
	## turret that dies frees its place and the next purchase reuses it instead of standing
	## on a living one (REQ-H01). Units and bases keep -1.
	var slot: int = -1
	## The world y a shot by this body leaves at. A turret is mounted on a slot on its base
	## tower, so its shot has to start at the barrel on that slot instead of at the lane's one
	## projectile height. Drawing only: no rule reads a shot's y. -1 means "the lane's height".
	var fire_y: float = -1.0
	## How long the turret's sheet still plays its shot. Presentation only: `_fire` sets it and
	## the frame picker reads it, and no rule asks what frame a weapon is drawn on.
	var turret_fire: float = 0.0
	## A started attack waiting for its release/impact frame (crunch 2026-12-14): the
	## animation starts in `_fire`, but the projectile, melee damage, muzzle flash and shot
	## sound only happen when `pending_timer` runs out in `_release_attack`, at the
	## data-driven share of the attack cycle the swing/shoot pose actually releases.
	## -1 means no attack is winding up. Cleared on death, era-clear and removal, so a
	## body that leaves the field mid-swing never lands a hit from off-screen.
	var pending_timer: float = -1.0
	var pending_target = null
	var pending_charged: bool = false
	var node: Node2D = null
	var anim: AnimatedSprite2D = null
	var transition_ghost: Sprite2D = null
	var transition_elapsed: float = 0.0
	var blend_duration := 0.0
	var walk_phase := 0.0
	var sprite_anchor := Vector2.ZERO
	var pose_mix: ShaderMaterial
	var spawn_elapsed := 0.0
	var impact_frame := 0
	var windup := 0.0
	var recovery := 0.0
	var released := false
	var turret_previous: Sprite2D
	var turret_blend := 0.0
	var health_fill: ColorRect = null
	## Cached child nodes of `node`, resolved once when the view is built: `_sync_views` and
	## the frame tickers run per entity per frame, and a get_node_or_null per body per frame
	## is the most expensive thing a 60 fps match with many units can do.
	var shadow: Node2D = null
	var hp_bar: Node2D = null
	var hp_full_width: float = 0.0
	var hp_hide_when_full: bool = false
	var art_sprite: Sprite2D = null
	var sell_highlight: Line2D = null
	var body_poly: Polygon2D = null
	var damage_overlay: Polygon2D = null
	var base_label: Label = null


# --- state ----------------------------------------------------------------------------

var data: GameData
var _animation_blend_seconds: float = 0.0
var _settings_path: String = PresentationSettings.FILE_PATH
var _loaded_settings: Dictionary = {}
var entities: Array = []
var bases: Dictionary = {}
var economy: Dictionary = {}
var projectiles: Array = []
## The contact effects and the floating damage numbers, in their own module (REQ-I02): the
## battlefield decides *when* a thing happened, the layer decides how it is drawn and how long
## it lives. These three names stay here because the HUD, the audio director and three suites
## read them, and none of them should have to know where the list lives.
var _fx: BattleFx = BattleFx.new(self)

var effects: Array:
	get:
		return _fx.effects

var floating: Array:
	get:
		return _fx.floating

var fx_spawns: int:
	get:
		return _fx.fx_spawns

var match_time: float = 0.0
## Game speed (crunch 2026-12-16): thirteen steps from 1.00x to 4.00x in quarter steps.
## Presentation only: `_process()` multiplies the frame delta by the applied speed before
## handing it to `step()`, so every economy, cooldown and AI timer keeps consuming simulation
## seconds and a speed change alters nothing about what happens - only how long it takes to
## watch. The engine-global clock is deliberately left untouched for the same reason.
const GAME_SPEED_MIN := 1.0
const GAME_SPEED_MAX := 4.0
const GAME_SPEED_STEP := 0.25
var _time_scale_value: float = 1.0
## How fast a frame of wall-clock is turned into simulation time. Assigning snaps to the
## nearest quarter step and clamps to the 1.00-4.00 range, so the HUD's direct writes and
## `set_game_speed()` can never disagree about the applied speed.
var time_scale: float:
	get:
		return _time_scale_value
	set(value):
		var applied := _snap_game_speed(value)
		var changed := not is_equal_approx(applied, _time_scale_value)
		_time_scale_value = applied
		if changed:
			game_speed_changed.emit(applied)


static func _snap_game_speed(value: float) -> float:
	## The nearest quarter step inside [GAME_SPEED_MIN, GAME_SPEED_MAX]. A non-finite request
	## falls back to the neutral 1.00x rather than propagating into every timer.
	if not is_finite(value):
		return GAME_SPEED_MIN
	var stepped := roundf(value / GAME_SPEED_STEP) * GAME_SPEED_STEP
	return clampf(stepped, GAME_SPEED_MIN, GAME_SPEED_MAX)


func game_speed_steps() -> Array:
	## The thirteen legal speeds, lowest first: 1.00, 1.25, ..., 4.00.
	var steps: Array = []
	var count := int(roundf((GAME_SPEED_MAX - GAME_SPEED_MIN) / GAME_SPEED_STEP)) + 1
	for i in range(count):
		steps.append(GAME_SPEED_MIN + float(i) * GAME_SPEED_STEP)
	return steps


func game_speed() -> float:
	## The applied speed. The same number `time_scale` reports, named for the speed contract.
	return time_scale


func set_game_speed(value: float) -> float:
	## Ask for a speed; the nearest quarter step in [1.00, 4.00] is applied and returned.
	## `game_speed_changed` fires only when the applied value actually changes.
	time_scale = value
	return time_scale


func speed_up() -> float:
	## One quarter step up, saturating at 4.00x. Returns the applied speed.
	return set_game_speed(time_scale + GAME_SPEED_STEP)


func speed_down() -> float:
	## One quarter step down, saturating at 1.00x. Returns the applied speed.
	return set_game_speed(time_scale - GAME_SPEED_STEP)


var paused: bool = false
var ended: bool = false
var result: String = ""
## Match-pacing instrumentation (measurement only; it changes no rule and draws no RNG). The
## sim-clock reading of the three moments a pacing measurement needs: when the match started,
## when each side first reached era 1, and when the match ended. Recorded by setup(),
## advance_era() and the end paths, read through snapshot()["durations"]. They are
## deliberately absent from state_lines(), so the deterministic fingerprint does not see them.
var _match_started_at: float = 0.0
var _match_ended_at: float = -1.0
var _era_one_at: Dictionary = {}
## What the last era advance cleared (issue #170): field units removed, queued orders
## dropped, and supplies refunded for them. Measurement only, read through
## _era_clear_counts(); no rule reads it back.
var _last_era_clear: Dictionary = {"units": 0, "queue": 0, "refund": 0.0}
## The log tag of the run-log lines and the sim-time spacing of the periodic `resources`
## samples. Declared here, beside the pacing timestamps, because both are measurement only.
const RUN_LOG_TAG := "RUNLOG"
const RUN_LOG_SAMPLE_SECONDS := 30.0
## Run-log instrumentation (issue #25, measurement only): a match started with
## {"run_log": true} in setup() or with --run-log on the command line prints one
## `RUNLOG {json}` line per event - match start/end, every unit spawn, every era advance
## attempt and success, and a resource sample every RUN_LOG_SAMPLE_SECONDS of sim time -
## and keeps the same events in `run_log_events` so an in-process harness can assert on
## them. It changes no rule and draws no RNG; with the log off it costs one boolean check
## per event and nothing is printed.
var _run_log_enabled: bool = false
var _run_log_seed: int = 0
var _run_log_seq: int = 0
var _run_log_next_sample: float = RUN_LOG_SAMPLE_SECONDS
var run_log_events: Array = []
## Set when the data a match needs could not be read. The battlefield then stays empty and
## the clock stays at zero: a match on a broken data set is not a match (REQ-H05).
var data_failed: bool = false
var ai_controlled: Dictionary = {SIDE_PLAYER: false, SIDE_ENEMY: true}
## The tier this match runs at (docs/GAME_DESIGN_SPEC.md §3). It changes the AI's decisions
## and nothing about a unit: no health, damage or cost is multiplied by a difficulty.
var difficulty_id: String = ""
## The tier the menu last chose, so a match started from the menu carries the choice. A static
## because the menu and the battlefield are different scenes and there is no run-time object
## that outlives both; it is set by the menu and read by `setup()` as a default.
static var selected_difficulty: String = ""
## Nothing. The tier's economy knob is read at the point it applies (`_income_multiplier()`),
## because it belongs to the side the tier actually drives: two scripted sides - the golden
## match - must run on the neutral economy or a difficulty change would rewrite the recorded
## trajectory of a match neither tier played.

var _ai_timer: Dictionary = {SIDE_PLAYER: 0.0, SIDE_ENEMY: 0.0}
var _next_uid: int = 1
var _next_order_id: int = 1
var _frames_cache: Dictionary = {}
## The cell a unit's frames are drawn in and the row its feet stand on, measured once per sheet:
## the delivered cells are 256 px and the staged pixel package's are 64, and a sprite scaled by
## a constant 256 drew the pixel art a quarter of the size it was drawn at.
var _cell_cache: Dictionary = {}
## The simulation's generator, and the only one whose draws may change the match. Anything
## that exists for the player's eyes draws from the effect layer's own generator instead
## (`game/scripts/battle_fx.gd`, seeded from the match seed with its own salt): while both
## used `_rng`, a damage number's jitter moved every later hesitation roll, so turning the
## effect off decided a different match (REQ-H01).
var _rng := RandomNumberGenerator.new()
## Whether the purely visual effects are drawn at all: the floating damage numbers and the
## contact effects (REQ-I02). It is a display setting: it changes what is on screen and
## nothing about the simulation, because every effect draws from the layer's generator.
var show_effects: bool = true
var reduced_motion: bool = false
## Visual-only knobs, read from `balance.json` -> `visuals`. Each one changes what is on
## screen and nothing else: no roll, hit box, health value or AI decision reads them
## (REQ-H01). A player who wants a calmer field turns them off.
var shake_enabled: bool = true
var shake_scale: float = 1.0
var flash_enabled: bool = true
var trail_enabled: bool = true
var particle_scale: float = 1.0
var fullscreen: bool = false
## Camera scrolling by touchpad gesture and wheel (issue #234). A pan-gesture delta unit
## moves the camera PAN_GESTURE_PX_PER_UNIT px at 100% speed: the pre-fix build used a bare
## 2.5 px per unit, which the owner measured as far too slow for a two-finger swipe, so the
## new base is eight times that and the persisted scroll_speed (25%-400%, default 100%)
## scales it. Dragging stays 1:1 on purpose: a grabbed field follows the cursor exactly,
## and a multiplier there would make the world outrun the pointer. Wheel steps use
## WHEEL_PX_PER_STEP at 100%, under the same multiplier.
const PAN_GESTURE_PX_PER_UNIT := 20.0
const WHEEL_PX_PER_STEP := 120.0
var scroll_speed: float = 1.0
var _dragging_camera: bool = false
var _drag_last_x: float = 0.0
var pending_specials: Array = []
var _fading_trails: Array = []
## How hard the field is currently being kicked, in pixels, and the phase of the wobble.
var _shake: float = 0.0
var _shake_phase: float = 0.0
## Last footfall per unit id, so a marching line does not shake the ground every frame.
var _footstep_at: Dictionary = {}
## Last smoke puff per side, so a burning base does not smoke every frame.
var _smoke_at: Dictionary = {}
var _unit_layer: Node2D
var _projectile_layer: Node2D
var _effect_layer: Node2D
var _era_overlays: Array[Node2D] = []
var _era_elapsed := 0.0
var _background: BattlefieldBackground
var _props: BattlefieldProps
## The soundscape. Every cue is synthesised in this repository; the director fires them from
## events and never from a rule (REQ-L06).
var _audio: AudioDirector
## The camera that scrolls the lane. The field is 2560 px wide and the window is 1280, so the
## view is a window onto a lane twice its width: it pans with the arrow keys, with a mouse
## held near an edge, and with a click on the HUD's overview strip. Its limits are the field,
## so a pan can never show the void past either base.
var camera: Camera2D
var camera_x: float = 0.0
var _ground_y: float = 600.0
var _unit_height: float = 132.0
var _bounds: Dictionary = {}
## The HUD is a typed dependency, not a duck-typed maybe. It used to be loaded by path
## and probed with `has_method()` before every call, which meant renaming the callback
## silently stopped the training queue from refreshing and nothing anywhere said so.
var hud: BattleHud = null

## --- performance counter and soak logging ----------------------------------------------
## The in-game FPS/frame-time counter and the structured log lines a soak run parses
## (docs/qa/SOAK_TEST.md). Both are off unless asked for on the command line: `--fps-counter`
## shows the on-screen readout, `--soak` prints one `SOAK {json}` line per SOAK_SAMPLE_SECONDS
## of wall time and one `SOAK-END {json}` line per finished match, so a full-match soak log
## carries avg/min FPS, frame-time spikes, memory growth and the crash signal (a missing
## SOAK-END) that tests/soak_check.py judges.
const SOAK_SAMPLE_SECONDS := 5.0
## How many recent frames the frame-time percentiles are computed over (4 s at 60 FPS).
const FRAME_WINDOW := 240

var _frame_ms: Array = []
var _wall_s: float = 0.0
var _soak_wall_s: float = 0.0
var _soak_samples: int = 0
var _soak_end_reported: bool = false
var _counter_wall_s: float = 0.0
var _fps_layer: CanvasLayer = null
var _fps_label: Label = null


func _ready() -> void:
	if entities.is_empty() and bases.is_empty() and not data_failed:
		setup({})


func audio() -> AudioDirector:
	## The soundscape, so a verification suite can assert the cues resolved (REQ-L06).
	return _audio


func background() -> BattlefieldBackground:
	## The backdrop, so a verification suite can assert on what was drawn (REQ-I01).
	return _background


func _field_era() -> int:
	## The era the battlefield is dressed for: the furthest either side has advanced. The
	## lane is shared, so an era-up dresses the whole field for both players instead of
	## letting one side's backdrop lag behind the other's.
	var furthest := 0
	for side in SIDES:
		if economy.has(side):
			furthest = maxi(furthest, era_index(side))
	return furthest


func _refresh_background() -> void:
	## Rebuild the backdrop for the era the field has reached. Purely visual: it draws from
	## `res://data/palette.json` and never touches the simulation (REQ-I01).
	if _background == null or not is_instance_valid(_background) or data == null or data_failed:
		return
	var era_of_field := _field_era()
	var era_row := data.visuals_for_era(era_of_field)
	var incoming := String(data.era(era_of_field).get("id", ""))
	if not reduced_motion and _background.art_active and _background.era_id != incoming:
		var outgoing := _background.take_outgoing_art()
		outgoing.z_index = 1
		_era_overlays.append(outgoing)
		_era_elapsed = 0.0
	if _props != null and is_instance_valid(_props):
		_props.build(_bounds, String(data.era(era_of_field).get("id", "")))
	_background.build(_bounds, String(data.era(era_of_field).get("id", "")),
		data.palette_for_era(era_of_field), data.palette_composition(),
		(era_row.get("scenery", []) as Array), reduced_motion)


# --- setup ------------------------------------------------------------------------------

func setup(options: Dictionary = {}) -> void:
	## (Re)build a fresh match. Safe to call on an already running battle.
	data = GameData.shared()
	# REQ-H05: the refusal comes before anything is built, so there is no half-built field
	# for the player or a test to mistake for a match.
	if not data.ok():
		_refuse_start()
		return
	data_failed = false
	_bounds = data.balance.get("battlefield", {})
	_ground_y = float(_bounds.get("ground_y", 600))
	_unit_height = float(_bounds.get("unit_display_height", 132))
	_animation_blend_seconds = maxf(0.0, data.balance_number("animation", "blend_seconds", 0.0))
	_settings_path = String(options.get("settings_path", PresentationSettings.FILE_PATH))
	_loaded_settings = PresentationSettings.read(_settings_path) if options.is_empty() \
		or bool(options.get("load_preferences", false)) else {}
	_rng.seed = int(options.get("seed", 1))
	_fx.seed_rng(int(options.get("seed", 1)) ^ FX_SEED_SALT)
	_resolve_difficulty(String(options.get("difficulty", "")))
	show_effects = bool(options.get("show_effects", _loaded_settings.get("show_effects", true)))
	reduced_motion = bool(options.get("reduced_motion", _loaded_settings.get(
		"reduced_motion", false)))
	var visuals: Dictionary = data.balance.get("visuals", {})
	shake_enabled = bool(options.get("screen_shake", _loaded_settings.get(
		"shake_enabled", visuals.get("screen_shake", true))))
	shake_scale = float(options.get("shake_scale", visuals.get("shake_scale", 1.0)))
	flash_enabled = bool(options.get("hit_flash", _loaded_settings.get(
		"flash_enabled", visuals.get("hit_flash", true))))
	trail_enabled = bool(options.get("projectile_trails", _loaded_settings.get(
		"trail_enabled", visuals.get("projectile_trails", true))))
	particle_scale = float(options.get("particles", visuals.get("particle_scale", 1.0)))
	fullscreen = bool(options.get("fullscreen", _loaded_settings.get("fullscreen", false)))
	scroll_speed = PresentationSettings.clamp_scroll_speed(float(options.get("scroll_speed",
		_loaded_settings.get("scroll_speed", PresentationSettings.DEFAULT_SCROLL_SPEED))))
	_dragging_camera = false
	_clear_pending_specials()
	_clear_fading_trails()
	_footstep_at.clear()
	_smoke_at.clear()
	_shake = 0.0
	position = Vector2.ZERO
	time_scale = 1.0
	match_time = 0.0
	paused = false
	ended = false
	_soak_end_reported = false
	result = ""
	_match_started_at = 0.0
	_match_ended_at = -1.0
	_era_one_at = {}
	_last_era_clear = {"units": 0, "queue": 0, "refund": 0.0}
	_run_log_enabled = bool(options.get("run_log", false)) or _perf_flag("--run-log")
	_run_log_seed = int(options.get("seed", 1))
	_run_log_seq = 0
	_run_log_next_sample = RUN_LOG_SAMPLE_SECONDS
	run_log_events.clear()
	_next_uid = 1
	_next_order_id = 1
	projectiles.clear()
	_fx.clear()
	_ai_timer = {SIDE_PLAYER: 0.0, SIDE_ENEMY: 0.0}
	ai_controlled = {
		SIDE_PLAYER: bool(options.get("player_ai", false)),
		SIDE_ENEMY: bool(options.get("enemy_ai", true)),
	}

	_clear_world()
	_build_layers()
	for side in SIDES:
		_build_side(side)
	_refresh_background()
	_build_hud()
	if options.get("no_hud", false) and hud != null:
		hud.queue_free()
		hud = null
	if _run_log_enabled:
		_run_log_event("match_start", {
			"seed": _run_log_seed,
			"difficulty": difficulty_id,
			"starting_era": era_index(SIDE_PLAYER),
		})


func _refuse_start() -> void:
	## Everything a match needs lives in `res://data/`, so a broken data set means there is
	## nothing to simulate. The world is emptied, the clock never starts, and the reason the
	## player sees is the same list of files the loader could not read (REQ-H05).
	data_failed = true
	_clear_world()
	ended = true
	result = "data_error"
	_bounds = {}
	var screen: Control = FATAL.new()
	screen.show_failure("The game data could not be read, so this match cannot start.",
		data.errors)
	add_child(screen)


func _clear_world() -> void:
	# Detach first, then free: a restart must not leave a frame in which two battlefields
	# are both children of this node.
	for child in get_children():
		remove_child(child)
		child.queue_free()
	entities.clear()
	bases.clear()
	economy.clear()
	_fx.clear()
	_clear_pending_specials()
	_clear_fading_trails()
	_era_overlays.clear()
	_background = null
	_props = null
	hud = null


func _build_layers() -> void:
	## The draw order, back to front: the backdrop, the structures, the units on the depth
	## their lane position earns them, then two whole layers that must stay in front of every
	## body - the projectiles and the floating damage text. Node order alone would decide the
	## stacking, which makes it a record of spawn time instead of a reading of the field
	## (REQ-G06).
	_background = BattlefieldBackground.new()
	_background.name = "Background"
	_background.z_index = int(data.balance_number("depth", "background_z", -100))
	add_child(_background)
	# Midground props are scenery standing on the same ground line, drawn in their own node a
	# step in front of the plate and behind every body (REQ-L01).
	_props = BattlefieldProps.new()
	_props.name = "Props"
	_props.z_index = int(data.balance_number("depth", "background_z", -100)) + 1
	add_child(_props)
	_audio = AudioDirector.new()
	_audio.name = "Audio"
	_audio.set_master_volume(float(_loaded_settings.get("master_volume", _audio.master_volume)))
	_audio.set_sfx_volume(float(_loaded_settings.get("sfx_volume", _audio.sfx_volume)))
	_audio.set_ambience_volume(float(_loaded_settings.get("ambience_volume",
		_audio.ambience_volume)))
	_audio.set_music_volume(float(_loaded_settings.get("music_volume", _audio.music_volume)))
	_audio.set_muted(bool(_loaded_settings.get("muted", false)))
	add_child(_audio)
	# The bed is the era's own: the pack carries one per age, so the field starts in the right
	# one instead of switching on the first advance.
	_audio.set_era(_era_id())
	_audio.start_ambience()
	_audio.start_music("battle")
	_unit_layer = Node2D.new()
	_unit_layer.name = "Units"
	_unit_layer.z_index = 0
	add_child(_unit_layer)
	_projectile_layer = Node2D.new()
	_projectile_layer.name = "Projectiles"
	_projectile_layer.z_index = int(data.balance_number("depth", "projectile_z", 120))
	add_child(_projectile_layer)
	_effect_layer = Node2D.new()
	_effect_layer.name = "Effects"
	_effect_layer.z_index = int(data.balance_number("depth", "effect_z", 200))
	add_child(_effect_layer)
	_fx.attach_layer(_effect_layer)
	_build_camera()
	# Every texture this era needs has now been asked for, so this is the one moment where a
	# miss can be named instead of degrading the field silently. Bounded to once per path, and
	# silent under a suite, which has its own assertions about the same list.
	ArtLibrary.report_missing()


func _build_camera() -> void:
	## One camera for the lane, created with the world and limited to it. The HUD is a
	## CanvasLayer, so it never moves with the view.
	var width := float(_bounds.get("width", 1280))
	var height := float(_bounds.get("height", 720))
	camera = Camera2D.new()
	camera.name = "Camera"
	camera.limit_left = 0
	camera.limit_top = 0
	camera.limit_right = int(width)
	camera.limit_bottom = int(height)
	camera.limit_smoothed = false
	camera.position_smoothing_enabled = false
	camera.enabled = true
	add_child(camera)
	camera_x = _camera_home()
	_apply_camera()


func _camera_home() -> float:
	## Where the view starts: the player's base, left-hand side, which is where the first thing
	## that happens happens.
	return camera_min()


func camera_min() -> float:
	var view := view_width()
	return view * 0.5


func camera_max() -> float:
	var width := lane_width()
	return maxf(camera_min(), width - view_width() * 0.5)


func lane_width() -> float:
	## How wide the battlefield is, in world units. Public because the HUD draws the overview
	## strip from it and had been reading `data.balance.battlefield.width` itself: two readers
	## of one number means two fallbacks, and the day they disagree the overview lies about the
	## lane the camera is panning (REQ-B07).
	return maxf(float(_bounds.get("width", 1280)), 1.0)


func ground_y() -> float:
	## The y of the ground line, in world units. Public because the effect layer places a damage
	## number relative to it, and the alternative was a second reader of the same balance row.
	return _ground_y


func hud_panel_box() -> Vector2:
	## The bottom HUD panel as (y, height). The panel is the HUD's, but the numbers are the
	## battlefield's, so the battlefield answers for them instead of the HUD reaching into the
	## balance table (the coupling this replaced). One call, because two accessors for one box
	## is how the two ends of a panel drift apart.
	return Vector2(float(_bounds.get("hud_bottom_panel_y", 620)),
		float(_bounds.get("hud_bottom_panel_height", 100)))


func view_width() -> float:
	## The window's own width in world units. Read from the viewport, and falling back to the
	## declared field width so a headless run (where the viewport is 1280 by default) still
	## answers with a number the limits can be built from.
	## The window's own width, which is a project setting and therefore known before the node
	## is in the tree. Falling back to the field width was wrong: at setup time it made the
	## window as wide as the lane, and the camera then believed there was nothing to pan to.
	var view := float(ProjectSettings.get_setting("display/window/size/viewport_width", 1280))
	if is_inside_tree():
		var measured := float(get_viewport().get_visible_rect().size.x)
		if measured > 0.0:
			view = measured
	return clampf(view, 320.0, float(_bounds.get("width", 1280)))


func set_camera_x(x: float) -> void:
	camera_x = clampf(x, camera_min(), camera_max())
	_apply_camera()


func pan_camera(step: float) -> void:
	set_camera_x(camera_x + step)


func camera_fraction() -> float:
	## 0 at the left limit, 1 at the right: what the overview strip paints.
	var span := camera_max() - camera_min()
	return 0.0 if span <= 0.0 else clampf((camera_x - camera_min()) / span, 0.0, 1.0)


func _apply_camera() -> void:
	if camera != null and is_instance_valid(camera):
		camera.position = Vector2(camera_x, float(_bounds.get("height", 720)) * 0.5)
	var travelled := camera_x - camera_min()
	if _background != null and is_instance_valid(_background):
		_background.set_view_offset(travelled)
	if _props != null and is_instance_valid(_props):
		_props.set_parallax(Vector2(-travelled, 0.0))


func edge_pan_direction(mouse: Vector2, view: Vector2) -> float:
	## Which way the mouse alone asks the camera to pan: -1 at the left edge, +1 at the
	## right edge, 0 anywhere else. Pure and public so a headless suite can simulate the
	## pointer at the extreme pixels of any viewport size.
	##
	## Both coordinates are viewport (canvas) coordinates, the same space
	## `get_mouse_position()` and `get_visible_rect()` speak. Under stretch aspect
	## "expand" (true fullscreen, no side bars) the visible rect grows past the authored
	## 1280 width, so the right edge is `view.x`, not 1280: measuring against the design
	## width is what made right-edge scrolling stop working in fullscreen. The edge zone
	## is the larger of the declared pixels and a share of the actual width, so it stays
	## hittable on wide screens instead of shrinking to a sliver. A couple of pixels of
	## slack outside the rect count as "at the edge", because a fullscreen cursor is
	## clamped to the last pixel and some drivers report it a hair past it.
	if view.x <= 0.0 or view.y <= 0.0:
		return 0.0
	if mouse.x < -2.0 or mouse.x > view.x + 2.0 or mouse.y < -2.0 or mouse.y > view.y + 2.0:
		return 0.0
	# The bottom HUD panel owns the pointer there (cards, turret buttons): holding the
	# mouse over a card at the right end of the bar must not drag the camera away.
	# The panel's share of the authored 720 height scales to whatever height is shown.
	var panel := hud_panel_box()
	var design_height := float(_bounds.get("height", 720))
	if design_height > 0.0 and mouse.y >= view.y * panel.x / design_height:
		return 0.0
	var edge := maxf(float(_bounds.get("camera_edge_px", 64.0)),
		view.x * float(_bounds.get("camera_edge_fraction", 0.045)))
	edge = minf(edge, view.x * 0.25)
	if mouse.x <= edge:
		return -1.0
	if mouse.x >= view.x - edge:
		return 1.0
	return 0.0


func _pan_from_input(delta: float, mouse_override: Vector2 = Vector2(-9999.0, -9999.0),
		view_override: Vector2 = Vector2.ZERO) -> void:
	## Three ways to move the view, because a lane twice the window's width is only usable if
	## looking down it costs nothing: A/D and the arrow keys, the mouse held at an edge, and the
	## overview strip in the HUD (which calls set_camera_x directly). Live edge-panning is
	## suppressed while a click-drag is active, so a held cursor dragged into an edge zone
	## cannot pan against the drag. The overrides exist for the headless camera suite, which
	## cannot move a real pointer; production calls pass none.
	if paused or ended:
		return
	var speed := float(_bounds.get("camera_pan_speed", 900.0))
	var direction := 0.0
	if Input.is_action_pressed("ui_right") or Input.is_physical_key_pressed(KEY_D):
		direction += 1.0
	if Input.is_action_pressed("ui_left") or Input.is_physical_key_pressed(KEY_A):
		direction -= 1.0
	if mouse_override.x > -9000.0:
		var view := view_override
		if view == Vector2.ZERO and is_inside_tree():
			view = get_viewport().get_visible_rect().size
		direction += edge_pan_direction(mouse_override, view)
	elif not _dragging_camera and is_inside_tree():
		direction += edge_pan_direction(get_viewport().get_mouse_position(),
			get_viewport().get_visible_rect().size)
	direction = clampf(direction, -1.0, 1.0)
	if direction != 0.0:
		pan_camera(direction * speed * delta)


func _structure_z() -> int:
	return int(data.balance_number("depth", "structure_z", 0))


func _lane_z(x: float) -> int:
	## The depth a body earns from where it stands on the lane: further along the lane is
	## nearer the viewer. Continuous in x, so a walking unit does not change its stacking
	## against a neighbour without moving past it, and independent of spawn order.
	var width: float = maxf(float(_bounds.get("width", 1280)), 1.0)
	var low: float = data.balance_number("depth", "unit_z_min", 10)
	var high: float = data.balance_number("depth", "unit_z_max", 90)
	var fraction: float = clamp(x / width, 0.0, 1.0)
	return int(round(low + (high - low) * fraction))


func _assign_unit_depth(f: Fighter) -> void:
	if f.node != null and is_instance_valid(f.node):
		f.node.z_index = _lane_z(f.x)


func _build_side(side: int) -> void:
	var era_index := int(data.balance.get("match", {}).get("starting_era", 0))
	var era := data.era(era_index)
	economy[side] = {
		"supplies": float(data.balance.get("economy", {}).get("starting_supplies", 150)),
		"experience": 0.0,
		# Issue #236 gate: combat-sourced XP, tracked separately so can_advance_era()
		# can cap its contribution to the next era's threshold.
		"combat_experience": 0.0,
		"era_index": era_index,
		"base_upgrades": 0,
		"turrets_bought": 0,
		"units_trained": 0,
		# The training queue: what has been paid for and is not on the field yet. Each entry
		# is {"unit_id", "elapsed", "build_seconds"} and the head of the list is the unit being
		# built. Gold is spent when the entry is queued, so a full queue is a decision, and a
		# cancel refunds every coin of it.
		"queue": [],
		# Seconds until the era special is ready again. It belongs to the side, not to the
		# ability, because a side can advance an era mid-cooldown and the new ability inherits
		# the charge rather than resetting it - an era advance is not a free second strike.
		"special_cooldown": 0.0,
		"specials_fired": 0,
		"units_lost": 0,
		"kills": 0,
		"damage_dealt": 0.0,
	}

	var base := Fighter.new()
	base.kind = "base"
	base.side = side
	base.uid = _next_uid
	_next_uid += 1
	base.x = float(_bounds.get("player_base_x" if side == SIDE_PLAYER else "enemy_base_x", 92))
	base.radius = float(_bounds.get("base_radius", 70))
	base.max_health = float(era.get("base_health", 1800))
	base.health = base.max_health
	base.attack_range = float(data.balance.get("match", {}).get("base_retaliation_range", 70))
	base.damage = float(data.balance.get("match", {}).get("base_retaliation_damage", 12))
	base.attack_interval = float(data.balance.get("match", {}).get("base_retaliation_interval", 1.6))
	## A base has no roster row to declare types from, so it takes the data's declared
	## defaults (REQ-H07): the baseline the `combat` section is named after.
	base.attack_type = data.default_attack_type()
	base.armor_class = String(data.combat().get("default_armor_class", ""))
	base.alive = true
	bases[side] = base
	entities.append(base)
	_build_base_view(base)


func _build_hud() -> void:
	hud = BattleHud.new()
	hud.name = "Hud"
	hud.battle = self
	add_child(hud)


func _notify_queue_changed() -> void:
	## One owner for the queue-refresh call, so the three places that change the queue cannot
	## drift apart. A missing HUD is a real state (it is freed during teardown); a HUD that is
	## present but has no callback was the silent case and is now named.
	if hud == null or not is_instance_valid(hud):
		return
	hud.on_queue_changed()


# --- public API used by the HUD, the AI and the tests -----------------------------------

func supplies(side: int) -> float:
	return float(economy.get(side, {}).get("supplies", 0.0))


func experience(side: int) -> float:
	return float(economy.get(side, {}).get("experience", 0.0))


func era_index(side: int) -> int:
	return int(economy.get(side, {}).get("era_index", 0))


func base_of(side: int) -> Fighter:
	return bases.get(side, null)


func units_of(side: int) -> Array:
	var out: Array = []
	for e in entities:
		if e.kind == "unit" and e.side == side and e.alive:
			out.append(e)
	return out


func turrets_of(side: int) -> Array:
	var out: Array = []
	for e in entities:
		if e.kind == "turret" and e.side == side and e.alive:
			out.append(e)
	return out


func population(side: int) -> int:
	var out := 0
	for e in entities:
		if not e.alive or e.side != side or e.kind == "base":
			continue
		out += int(data.unit(e.unit_id).get("population_weight", 1)) if e.kind == "unit" else 1
	return out


func queued_population(side: int) -> int:
	## Population slots already reserved by orders waiting to spawn.
	var out := 0
	for order in queue_of(side):
		out += int(data.unit(String(order.get("unit_id", ""))).get("population_weight", 1))
	return out


func population_cap() -> int:
	return int(data.balance.get("match", {}).get("population_cap", 12))


func _next_era_available(side: int) -> bool:
	return era_index(side) + 1 < data.era_count()


func era_advance_experience(side: int) -> float:
	## What the next era costs, and the only thing it costs. Gold buys units, turrets and
	## reinforcement; the ladder is climbed with experience alone
	## (docs/factory/BETA_DECISIONS.md, "XP only for Era Advance; Gold only for units and
	## turrets"), so a player who spends everything on the lane does not lose the ladder with
	## it.
	if not _next_era_available(side):
		return -1.0
	return float(data.era(era_index(side) + 1).get("advance_experience", 0))


func can_train(side: int, unit_id: String) -> Dictionary:
	## One place decides whether a purchase is legal, so the player, the AI and the tests
	## cannot disagree about the rules (D52).
	var row := data.unit(unit_id)
	if row.is_empty():
		return {"ok": false, "reason": "unknown unit"}
	# Issue #170: trainable means *this* era's unit. A later era's unit is locked, and a
	# previous era's unit is retired by the advance that replaced it - both read as the
	# one reason the cards already explain.
	if int(row.get("era_index", 0)) != era_index(side):
		return {"ok": false, "reason": "era locked"}
	if supplies(side) < float(row.get("cost", 0)):
		return {"ok": false, "reason": "not enough supplies"}
	if queue_of(side).size() >= queue_capacity():
		return {"ok": false, "reason": "queue full"}
	# Queued units reserve their population weight until they spawn (issue #240).
	if population(side) + queued_population(side) \
			+ int(row.get("population_weight", 1)) > population_cap():
		return {"ok": false, "reason": "population full"}
	if ended:
		return {"ok": false, "reason": "match over"}
	if paused:
		return {"ok": false, "reason": "paused"}
	return {"ok": true, "reason": ""}


func _trainable_units(side: int) -> Array:
	## The unit ids this side can train right now: exactly its current era's three
	## (issue #170). The HUD bar, the AI policy and the tests all read this one set, so
	## none of them can offer a previous era's unit after an advance.
	return data.roster(era_index(side))


func train_unit(side: int, unit_id: String) -> bool:
	var check := can_train(side, unit_id)
	if not bool(check["ok"]):
		refused.emit(side, String(check["reason"]))
		return false
	var row := data.unit(unit_id)
	economy[side]["supplies"] = supplies(side) - float(row["cost"])
	var queue: Array = economy[side]["queue"]
	queue.append({
		"order_id": _next_order_id,
		"unit_id": unit_id,
		"cost": float(row["cost"]),
		"elapsed": 0.0,
		"build_seconds": build_seconds(unit_id),
	})
	_next_order_id += 1
	# The queue changed, so the HUD's slots are stale from this instant, not from the next
	# frame: a card that still reads "ready" after five units are queued is a lie.
	_notify_queue_changed()
	return true


func queue_capacity() -> int:
	return int(data.balance.get("economy", {}).get("queue_slots", 5))


func build_seconds(unit_id: String) -> float:
	## How long one unit takes to build. Per unit because it is a function of what the unit is:
	## a cheap body arrives quickly and a heavy one is a commitment the enemy can answer.
	var row := data.unit(unit_id)
	if row.has("build_seconds"):
		return maxf(0.1, float(row["build_seconds"]))
	var per_cost := float(data.balance.get("economy", {}).get("build_seconds_per_cost", 0.08))
	return maxf(0.1, float(row.get("cost", 10)) * per_cost)


func complete_builds(side: int) -> int:
	## Finish every build in a side's queue at once, through the same path a finished build
	## takes. This is a verification seam, not a rule: the suites that ask "is a body on the
	## field after it was ordered" would otherwise have to advance the clock by a build time
	## and then reason about what else moved in those seconds. Nothing in the game calls it.
	var built := 0
	while not (economy.get(side, {}).get("queue", []) as Array).is_empty():
		_tick_queue(1e9)
		built += 1
		if built > 64:
			break
	return built


func queue_of(side: int) -> Array:
	## The queue as data, in build order. A copy: the caller cannot edit the match's state by
	## editing what it was handed.
	return (economy.get(side, {}).get("queue", []) as Array).duplicate(true)


func queue_progress(side: int, index: int = 0) -> float:
	## 0..1 of the entry at `index`, and 0 for anything that is not there.
	var queue := queue_of(side)
	if index < 0 or index >= queue.size():
		return 0.0
	var entry: Dictionary = queue[index]
	var total := maxf(0.001, float(entry.get("build_seconds", 0.001)))
	return clampf(float(entry.get("elapsed", 0.0)) / total, 0.0, 1.0)


func cancel_queued(side: int, index: int, expected_id: int = -1) -> bool:
	## Take a unit back out of the queue and refund every coin it cost. Cancelling is not a
	## penalty action: the spec asks for a full refund, so the player can change their mind
	## about a heavy unit without being taxed for thinking.
	if ended or paused:
		refused.emit(side, "match over" if ended else "paused")
		return false
	var queue: Array = economy.get(side, {}).get("queue", [])
	if index < 0 or index >= queue.size():
		refused.emit(side, "empty slot")
		return false
	var entry: Dictionary = queue[index]
	if expected_id >= 0 and entry["order_id"] != expected_id:
		return false
	economy[side]["supplies"] = supplies(side) + float(entry.get("cost", 0.0))
	queue.remove_at(index)
	_notify_queue_changed()
	return true


func special_of(side: int) -> Dictionary:
	## The era special this side has unlocked right now, straight from the data. Empty when the
	## file or the era has none, which the HUD shows as no button at all.
	return data.special_for_era(era_index(side))


func special_ready(side: int) -> float:
	## How far through the charge the ability is, 0..1. The HUD paints this; nothing decides on
	## it, so a cooldown can never make a rule.
	var row := special_of(side)
	var cooldown := float(row.get("cooldown", 0.0))
	if cooldown <= 0.0:
		return 1.0
	var left := float(economy.get(side, {}).get("special_cooldown", 0.0))
	return clampf(1.0 - left / cooldown, 0.0, 1.0)


func can_use_special(side: int) -> Dictionary:
	var row := special_of(side)
	if row.is_empty():
		return {"ok": false, "reason": "no special in this era"}
	if ended:
		return {"ok": false, "reason": "match over"}
	if paused:
		return {"ok": false, "reason": "paused"}
	if float(economy.get(side, {}).get("special_cooldown", 0.0)) > 0.0:
		return {"ok": false, "reason": "recharging"}
	if supplies(side) < float(row.get("cost", 0.0)):
		return {"ok": false, "reason": "not enough supplies"}
	return {"ok": true, "reason": ""}


func special_cinematic_timing(for_side: int = -1) -> Dictionary:
	## The era special sequence's data (issue #237): phase lengths in simulation seconds from
	## `balance.json` -> `fx.era_special`, plus the spectacle scale for this side's era.
	## `impact_at` is build-up + descent: damage lands exactly there, never at activation.
	## Game speed (the 1.00-4.00x ladder) multiplies the frame delta before `step()`, so these
	## are simulation seconds throughout: at 1x the total is real seconds (6 s as shipped),
	## at 4x the same sequence takes a quarter of that in wall-clock, and a speed change
	## mid-sequence cannot move the impact relative to any other rule.
	var row: Dictionary = data.balance.get(FX_SECTION, {}).get(FX_SPECIAL, {})
	var buildup := _positive_seconds(row, "buildup_seconds", 1.5)
	var descent := _positive_seconds(row, "descent_seconds", 2.5)
	var aftermath := _positive_seconds(row, "aftermath_seconds", 2.0)
	var reduced_aftermath := _positive_seconds(row, "reduced_aftermath_seconds", 0.8)
	var era := era_index(for_side) if for_side >= 0 else 0
	var late := era >= int(row.get("late_era_index", 9))
	var scale := maxf(float(row.get("late_scale", 1.6)), 1.0) if late else 1.0
	return {
		"buildup": buildup,
		"descent": descent,
		"aftermath": aftermath,
		"reduced_aftermath": reduced_aftermath,
		"impact_at": buildup + descent,
		"total": buildup + descent + aftermath,
		"reduced_total": buildup + descent + reduced_aftermath,
		"descent_height": _positive_seconds(row, "descent_height", 560.0),
		"impact_flash": _positive_seconds(row, "impact_flash_seconds", 0.18),
		"scale": scale,
		"late": late,
	}


static func _positive_seconds(row: Dictionary, key: String, fallback: float) -> float:
	var value := float(row.get(key, fallback))
	return value if value > 0.0 else fallback


func _special_reduced_variant() -> bool:
	## The shortened static-marker variant (issue #237): reduced motion, or effects off, at
	## the moment the special is activated. Decided once per sequence so the impact moment
	## and the total the entry promises cannot change under a live toggle; the impact shake
	## still reads the live settings in `_kick`, as every shake does.
	return reduced_motion or not show_effects


func use_special(side: int) -> bool:
	## Fire this side's era special. Cost and cooldown are consumed once, here; the damage is
	## not dealt here. Both sides queue the same cinematic (build-up -> descent -> impact ->
	## aftermath, `_queue_special_telegraph`), the strike positions lock at activation, and
	## units keep moving until the impact moment - that movement is the counterplay the long
	## telegraph buys. When the impact lands, the damage goes through `_apply_damage`, the
	## same path a projectile takes, so an ability can never resolve a hit the combat model
	## would not: the multiplier for the special's attack type against the target's armour
	## class applies, and the kills it makes are credited to the side that fired it.
	var check := can_use_special(side)
	if not bool(check["ok"]):
		refused.emit(side, String(check["reason"]))
		return false
	var row := special_of(side)
	economy[side]["supplies"] = supplies(side) - float(row.get("cost", 0.0))
	economy[side]["special_cooldown"] = float(row.get("cooldown", 0.0))
	economy[side]["specials_fired"] = int(economy[side].get("specials_fired", 0)) + 1
	_queue_special_telegraph(side, row)
	return true


func _compute_special_positions(side: int, row: Dictionary) -> Array:
	var enemy := SIDE_ENEMY if side == SIDE_PLAYER else SIDE_PLAYER
	var strikes := maxi(1, int(row.get("strikes", 1)))
	var radius := float(row.get("radius", 150.0))
	var low := float(_bounds.get("player_spawn_x" if enemy == SIDE_PLAYER else "enemy_spawn_x", 0.0))
	var high := low
	for f in entities:
		if f.side == enemy and f.alive and f.kind != "base":
			low = minf(low, f.x)
			high = maxf(high, f.x)
	var span := maxf(high - low, radius)
	var positions: Array = []
	for index in range(strikes):
		var share := 0.5 if strikes == 1 else float(index) / float(strikes - 1)
		positions.append(low + span * (0.25 + share * 0.5))
	return positions


func _resolve_special_strikes(side: int, row: Dictionary, positions: Array) -> void:
	## The strikes are spread across the enemy half of the lane rather than stacked on one body:
	## an ability that only ever hit the front unit would be a bigger arrow, not a special.
	var enemy := SIDE_ENEMY if side == SIDE_PLAYER else SIDE_PLAYER
	var radius := float(row.get("radius", 150.0))
	var damage := float(row.get("damage", 0.0))
	for pos in positions:
		var at := float(pos)
		# A base is a target too, but it is never the only one: the strike lands on the lane.
		for f in entities.duplicate():
			if f.side != enemy or not f.alive:
				continue
			if absf(f.x - at) > radius:
				continue
			_apply_damage(side, f, damage)
			if ended:
				return
		_spawn_special_column(at, row)
		_spawn_effect(FX_DEBRIS, at, _ground_y - 40.0, _dust_colour())
		if _audio != null:
			_audio.play(String(row.get("sound", "structure")), 0.0)


func _queue_special_telegraph(side: int, row: Dictionary) -> void:
	## Open the cinematic (issue #237): positions lock now, damage waits for the impact
	## moment. The name stays from the 0.65 s enemy telegraph this sequence replaces; both
	## sides queue through here, so the enemy's warning and the player's own strike are the
	## same readable sequence. `timer` remains the seconds until impact and `duration` the
	## whole sequence, for the suites that read them by those names.
	var positions := _compute_special_positions(side, row)
	var timing := special_cinematic_timing(side)
	var reduced_variant := _special_reduced_variant()
	var aftermath := float(timing["reduced_aftermath"]) if reduced_variant \
		else float(timing["aftermath"])
	var impact_at := float(timing["impact_at"])
	var total := impact_at + aftermath
	var scale := float(timing["scale"])
	var marks := _spawn_special_telegraph_markers(positions, row, scale, reduced_variant)
	var descent := _spawn_special_descent_bodies(positions, row, scale,
		float(timing["descent_height"]), reduced_variant)
	if _audio != null:
		_audio.play("era", 0.0)
	pending_specials.append({
		"side": side,
		"row": row,
		"positions": positions,
		"timer": impact_at,
		"duration": total,
		"nodes": marks["markers"],
		"glows": marks["glows"],
		"bodies": descent["bodies"],
		"trails": descent["trails"],
		"shockwaves": [],
		"flashes": [],
		"phase": SPECIAL_PHASE_BUILDUP,
		"elapsed": 0.0,
		"buildup": float(timing["buildup"]),
		"descent": float(timing["descent"]),
		"aftermath": aftermath,
		"impact_at": impact_at,
		"total": total,
		"descent_height": float(timing["descent_height"]),
		"impact_flash": float(timing["impact_flash"]),
		"scale": scale,
		"reduced": reduced_variant,
		"impact_done": false,
		"next_aftermath": impact_at + 0.6,
	})
	special_telegraphed.emit(side, String(row.get("id", "")), positions)


func _spawn_special_telegraph_markers(positions: Array, row: Dictionary, scale: float,
		reduced_variant: bool) -> Dictionary:
	## One marker per locked strike position, plus a soft glow behind it during build-up.
	## Colourblind-safe by construction: the marker is the rimmed target shape, it grows and
	## pulses, and the enemy warning is also written as HUD text - the era tint is the third
	## cue, never the only one. The reduced variant is the static marker alone: no glow, no
	## pulse, no growth.
	var markers: Array = []
	var glows: Array = []
	if not show_effects or _effect_layer == null or not is_instance_valid(_effect_layer):
		return {"markers": markers, "glows": glows}
	var tint := Color.from_string(String(row.get("fx_colour", "")), Color(1.0, 0.55, 0.25))
	for pos in positions:
		var at := Vector2(float(pos), _ground_y - 24.0)
		if not reduced_variant:
			var glow: Sprite2D = _fx.make_pixel_sprite("target", tint.lightened(0.35),
				maxi(2, int(round(8.0 * scale))))
			if glow != null:
				glow.name = "TelegraphGlow"
				glow.position = at
				glow.modulate.a = 0.12
				_effect_layer.add_child(glow)
				glows.append(glow)
		var sprite: Sprite2D = _fx.make_pixel_sprite("target", tint, 4)
		if sprite == null:
			continue
		sprite.name = "TelegraphMarker"
		sprite.position = at
		if reduced_variant:
			sprite.modulate.a = 0.85
		_effect_layer.add_child(sprite)
		markers.append(sprite)
	return {"markers": markers, "glows": glows}


func _spawn_special_descent_bodies(positions: Array, row: Dictionary, scale: float,
		descent_height: float, reduced_variant: bool) -> Dictionary:
	## The special's own body per strike, parked above the top of the screen and hidden until
	## the descent phase, with a stretched shard trail behind it. Ages 10-12 draw it bigger
	## (`scale` from the data). The reduced variant has no bodies at all: static markers only.
	var bodies: Array = []
	var trails: Array = []
	if reduced_variant or not show_effects or _effect_layer == null \
			or not is_instance_valid(_effect_layer):
		return {"bodies": bodies, "trails": trails}
	var tint := Color.from_string(String(row.get("fx_colour", "")), Color(1.0, 0.55, 0.25))
	var kind := String(row.get("kind", ""))
	var body_scale := maxi(2, int(round(6.0 * scale)))
	for pos in positions:
		var top := Vector2(float(pos), _ground_y - descent_height)
		var trail: Sprite2D = _fx.make_pixel_sprite("shard", tint.lightened(0.25), 2)
		if trail != null:
			trail.name = "SpecialTrail"
			trail.position = Vector2(float(pos), top.y + descent_height * 0.18)
			trail.scale = Vector2(
				float(maxi(2, int(round(2.0 * scale)))),
				float(maxi(2, int(round(26.0 * scale)))))
			trail.modulate.a = 0.3
			trail.visible = false
			_effect_layer.add_child(trail)
			trails.append(trail)
		var body := _fx.make_special_body(kind, tint, body_scale)
		if body == null:
			continue
		body.name = "SpecialBody"
		body.position = top
		body.visible = false
		_effect_layer.add_child(body)
		bodies.append(body)
	return {"bodies": bodies, "trails": trails}


func _prepare_special_entry(entry: Dictionary) -> void:
	## Fill a pending entry that carries no cinematic fields (a suite handing one in by the
	## old timer-only shape): its `timer` was seconds until impact, so elapsed starts where
	## that countdown already reached and the impact lands on the next tick it crosses.
	if entry.has("impact_at"):
		return
	var timing := special_cinematic_timing(int(entry.get("side", SIDE_PLAYER)))
	var reduced_variant := _special_reduced_variant()
	var aftermath := float(timing["reduced_aftermath"]) if reduced_variant \
		else float(timing["aftermath"])
	entry["buildup"] = float(timing["buildup"])
	entry["descent"] = float(timing["descent"])
	entry["aftermath"] = aftermath
	entry["impact_at"] = float(timing["impact_at"])
	entry["total"] = float(timing["impact_at"]) + aftermath
	entry["duration"] = entry["total"]
	entry["descent_height"] = float(timing["descent_height"])
	entry["impact_flash"] = float(timing["impact_flash"])
	entry["scale"] = float(timing["scale"])
	entry["reduced"] = reduced_variant
	entry["elapsed"] = maxf(0.0, float(timing["impact_at"]) - float(entry.get("timer", 0.0)))
	entry["phase"] = SPECIAL_PHASE_BUILDUP
	entry["impact_done"] = false
	entry["glows"] = []
	entry["bodies"] = []
	entry["trails"] = []
	entry["shockwaves"] = []
	entry["flashes"] = []
	entry["next_aftermath"] = float(timing["impact_at"]) + 0.6


func _tick_pending_specials(delta: float) -> void:
	for entry in pending_specials.duplicate():
		_prepare_special_entry(entry)
		entry["elapsed"] = float(entry["elapsed"]) + delta
		var elapsed := float(entry["elapsed"])
		var impact_at := float(entry["impact_at"])
		if not bool(entry["impact_done"]):
			_update_special_atmosphere(entry, elapsed)
			if elapsed < float(entry["buildup"]):
				entry["phase"] = SPECIAL_PHASE_BUILDUP
				_update_special_buildup(entry, elapsed)
			elif elapsed < impact_at:
				entry["phase"] = SPECIAL_PHASE_DESCENT
				_update_special_descent(entry, elapsed)
			else:
				_impact_special(entry)
				if ended:
					return
		if bool(entry["impact_done"]):
			entry["phase"] = SPECIAL_PHASE_AFTERMATH
			_update_special_aftermath(entry, elapsed)
			if elapsed >= float(entry["total"]):
				_free_special_nodes(entry)
				pending_specials.erase(entry)
				continue
		entry["timer"] = maxf(0.0, impact_at - elapsed) if not bool(entry["impact_done"]) else 0.0


func _update_special_atmosphere(entry: Dictionary, elapsed: float) -> void:
	## A broad sky tint builds with the telegraph; shape and HUD text carry the warning, so
	## the era colour is atmosphere rather than the only colourblind-safe cue.
	if bool(entry.get("reduced", false)) or not show_effects \
			or _background == null or not is_instance_valid(_background):
		return
	var row: Dictionary = entry["row"]
	var tint := Color.from_string(String(row.get("fx_colour", "")), Color(1.0, 0.55, 0.25))
	var progress := clampf(elapsed / maxf(float(entry["impact_at"]), 0.01), 0.0, 1.0)
	_background.modulate = Color.WHITE.lerp(tint.lightened(0.35), 0.28 * progress)


func _update_special_buildup(entry: Dictionary, elapsed: float) -> void:
	## Glow and markers grow and pulse where the strike will land, so the player can read the
	## locked positions for the whole build-up. Integer scales only, like every pixel mark.
	var progress := clampf(elapsed / maxf(float(entry["buildup"]), 0.01), 0.0, 1.0)
	var reduced_variant := bool(entry.get("reduced", false))
	var scale := float(entry.get("scale", 1.0))
	var pulse := 0.85 if reduced_variant else 0.6 + 0.4 * absf(sin(elapsed * 6.0))
	for node in (entry.get("nodes", []) as Array):
		if node != null and is_instance_valid(node):
			var marker := node as Node2D
			if not reduced_variant:
				marker.scale = Vector2.ONE * float(maxi(2, int(round((2.0 + 3.0 * progress) * scale))))
				marker.modulate.a = pulse
	for node in (entry.get("glows", []) as Array):
		if node != null and is_instance_valid(node):
			var glow := node as Node2D
			glow.modulate.a = 0.14 + 0.22 * progress
			glow.scale = Vector2.ONE * float(maxi(2, int(round((7.0 + 4.0 * progress) * scale))))


func _update_special_descent(entry: Dictionary, elapsed: float) -> void:
	## The body falls from the top of the screen to its locked strike position, trail first.
	## X never moves: the position was locked at telegraph, the fall is purely vertical.
	if bool(entry.get("reduced", false)):
		# Static-marker variant: the descent seconds pass with the markers exactly as they
		# stood, so the impact moment is unchanged but nothing on screen moves.
		return
	var progress := clampf((elapsed - float(entry["buildup"]))
		/ maxf(float(entry["descent"]), 0.01), 0.0, 1.0)
	var eased := pow(progress, 1.4)
	var top_y := _ground_y - float(entry.get("descent_height", 560.0))
	# Each body is centred on its texture; its bottom meets the target marker at impact.
	var target_y := _ground_y - 24.0
	var y := lerpf(top_y, target_y, eased)
	var bodies: Array = entry.get("bodies", [])
	var trails: Array = entry.get("trails", [])
	for index in range(bodies.size()):
		var body = bodies[index]
		if body != null and is_instance_valid(body):
			var body_node := body as Sprite2D
			var texture_height: float = body_node.texture.get_height() if body_node.texture != null else 0.0
			var body_target_y: float = target_y - texture_height * body_node.scale.y * 0.5
			body_node.visible = true
			body_node.position.y = lerpf(top_y, body_target_y, eased)
		if index < trails.size():
			var trail = trails[index]
			if trail != null and is_instance_valid(trail):
				(trail as Node2D).visible = true
				(trail as Node2D).position.y = y - float(entry.get("descent_height", 560.0)) * 0.16
				(trail as Node2D).modulate.a = 0.1 + 0.25 * (1.0 - progress)
	for node in (entry.get("nodes", []) as Array):
		if node != null and is_instance_valid(node):
			(node as Node2D).modulate.a = lerpf(0.9, 0.5, progress)
	for node in (entry.get("glows", []) as Array):
		if node != null and is_instance_valid(node):
			(node as Node2D).modulate.a = 0.24 * (1.0 - progress)


func _impact_special(entry: Dictionary) -> void:
	## The impact moment: telegraph, bodies and trails clear, damage resolves at the locked
	## positions, the field kicks (respecting reduced motion and the shake setting inside
	## `_kick`), a shockwave and lingering smoke open the aftermath, and `special_fired`
	## fires - once, here, so listeners paint the moment the damage actually lands.
	_free_special_nodes(entry)
	var row: Dictionary = entry["row"]
	var side := int(entry["side"])
	_resolve_special_strikes(side, row, entry["positions"])
	if ended:
		return
	entry["impact_done"] = true
	entry["phase"] = SPECIAL_PHASE_AFTERMATH
	entry["next_aftermath"] = float(entry["elapsed"]) + 0.6
	if _background != null and is_instance_valid(_background):
		_background.modulate = Color.WHITE
	_kick(2.2 * float(entry.get("scale", 1.0)))
	if show_effects and not bool(entry.get("reduced", false)) \
			and _effect_layer != null and is_instance_valid(_effect_layer):
		var tint := Color.from_string(String(row.get("fx_colour", "")), Color(1.0, 0.55, 0.25))
		if flash_enabled:
			var flash := ColorRect.new()
			flash.name = "SpecialImpactFlash"
			flash.mouse_filter = Control.MOUSE_FILTER_IGNORE
			flash.z_index = 300
			flash.size = Vector2(view_width(), float(_bounds.get("height", 720.0)))
			flash.position = Vector2(camera_x - flash.size.x * 0.5, 0.0)
			flash.color = Color(tint.lightened(0.75), 0.65)
			_effect_layer.add_child(flash)
			(entry["flashes"] as Array).append(flash)
		for pos in (entry["positions"] as Array):
			var wave: Sprite2D = _fx.make_pixel_sprite("spark", tint.lightened(0.4), 6)
			if wave == null:
				continue
			wave.name = "SpecialShockwave"
			wave.position = Vector2(float(pos), _ground_y - 30.0)
			_effect_layer.add_child(wave)
			(entry["shockwaves"] as Array).append(wave)
			_spawn_effect(FX_SMOKE, float(pos), _ground_y - 30.0, tint.darkened(0.2))
	special_fired.emit(side, String(row.get("id", "")))


func _update_special_aftermath(entry: Dictionary, elapsed: float) -> void:
	## Lingering smoke over the remaining seconds and the shockwave's expansion; no damage,
	## ever - the impact already dealt it. The reduced variant puffs nothing new: its
	## aftermath is only the impact column's own short life, which is why it may end sooner.
	var age := elapsed - float(entry["impact_at"])
	var scale := float(entry.get("scale", 1.0))
	var flashes: Array = entry.get("flashes", [])
	for index in range(flashes.size() - 1, -1, -1):
		var flash = flashes[index]
		if flash == null or not is_instance_valid(flash):
			flashes.remove_at(index)
			continue
		var flash_left := float(entry.get("impact_flash", 0.18)) - age
		if flash_left <= 0.0:
			(flash as Node).queue_free()
			flashes.remove_at(index)
			continue
		var panel := flash as ColorRect
		panel.position.x = camera_x - panel.size.x * 0.5
		panel.color.a = 0.65 * flash_left / float(entry.get("impact_flash", 0.18))
	var waves: Array = entry.get("shockwaves", [])
	for index in range(waves.size() - 1, -1, -1):
		var wave = waves[index]
		if wave == null or not is_instance_valid(wave):
			waves.remove_at(index)
			continue
		if age >= 0.6:
			(wave as Node).queue_free()
			waves.remove_at(index)
			continue
		var node := wave as Node2D
		node.scale = Vector2.ONE * float(maxi(6, int(round((6.0 + 30.0 * age / 0.6) * scale))))
		node.modulate.a = clampf(1.0 - age / 0.6, 0.0, 1.0)
	if bool(entry.get("reduced", false)) or not show_effects:
		return
	if elapsed >= float(entry.get("next_aftermath", INF)):
		entry["next_aftermath"] = elapsed + 0.7
		var row: Dictionary = entry["row"]
		var tint := Color.from_string(String(row.get("fx_colour", "")), Color(1.0, 0.55, 0.25))
		for pos in (entry["positions"] as Array):
			# Guaranteed embers, not budgeted smoke: the aftermath is the ability's own
			# lingering mark and must still be readable over a crowded lane.
			_fx.spawn(FX_SPECIAL, float(pos) + _fx.jitter(-14.0, 14.0),
				_ground_y - 36.0, tint.lightened(0.15), true)
			_spawn_effect(FX_SMOKE, float(pos) + _fx.jitter(-14.0, 14.0),
				_ground_y - 36.0, tint.darkened(0.2))


func _free_special_nodes(entry: Dictionary) -> void:
	for key in ["nodes", "glows", "bodies", "trails", "shockwaves", "flashes"]:
		var list: Array = entry.get(key, [])
		for node in list:
			if node != null and is_instance_valid(node):
				(node as Node).queue_free()
		list.clear()


func _clear_pending_specials() -> void:
	for entry in pending_specials:
		_free_special_nodes(entry)
	pending_specials.clear()
	if _background != null and is_instance_valid(_background):
		_background.modulate = Color.WHITE


func _spawn_special_column(at: float, row: Dictionary) -> void:
	## The ability's own mark: a column of the special's colour climbing from the ground where
	## the strike lands, so an era special is one look across all three eras and one no ordinary
	## blow produces. Three puffs rather than one, because the rise is what reads as "from the
	## sky" and a single sprite hovering in the air reads as a floating bug.
	##
	## The ability's `kind` goes with each puff: it is the fact the effect layer needs to draw
	## the shape that belongs to this era (a bolt, a lance, a plasma orb), and it is passed here
	## because the caller is what knows which ability fired.
	var tint := Color.from_string(String(row.get("fx_colour", "")), _dust_colour())
	var shape := String(row.get("kind", ""))
	for step in range(3):
		_fx.spawn(FX_SPECIAL, at + _fx.jitter(-10.0, 10.0),
			_ground_y - 16.0 - float(step) * 46.0, tint.lightened(0.06 + 0.05 * float(step)),
			true, shape)


func _tick_queue(delta: float) -> void:
	## Build the head of each side's queue. One at a time, in the order they were bought: the
	## queue is a plan, and a plan that completes out of order is not one.
	for side in SIDES:
		var queue: Array = economy.get(side, {}).get("queue", [])
		if queue.is_empty():
			continue
		var entry: Dictionary = queue[0]
		# Belt and braces behind advance_era()'s queue clear (issue #170): a queued body
		# whose era is no longer its side's era is refunded and dropped, never spawned.
		# The advance clears the whole queue at once, so this only fires for a queue a
		# test or a future rule assembled across an advance.
		var entry_era := int(data.unit(String(entry.get("unit_id", ""))).get("era_index", -1))
		if entry_era != era_index(side):
			queue.pop_front()
			economy[side]["supplies"] = supplies(side) + float(entry.get("cost", 0.0))
			_notify_queue_changed()
			continue
		entry["elapsed"] = float(entry.get("elapsed", 0.0)) + delta
		if float(entry["elapsed"]) < float(entry.get("build_seconds", 0.0)):
			continue
		queue.pop_front()
		economy[side]["units_trained"] = int(economy[side]["units_trained"]) + 1
		_spawn_unit(side, String(entry.get("unit_id", "")))
		_spawn_recruit(side)
		_notify_queue_changed()


func _gated_experience(side: int, threshold: float) -> float:
	## Issue #236 gate (owner fix 2026-12-18): combat XP counts toward the next era
	## advance only up to `economy.combat_experience_cap_fraction` of its threshold;
	## the rest must come from passive XP, so fighting alone cannot rush the first era.
	var xp := experience(side)
	var fraction := float(data.balance.get("economy", {}).get(
		"combat_experience_cap_fraction", 1.0))
	if fraction < 1.0:
		xp -= maxf(0.0, float(economy.get(side, {}).get("combat_experience", 0.0))
			- fraction * threshold)
	return xp


func can_advance_era(side: int) -> Dictionary:
	## Experience is the whole price (docs/factory/BETA_DECISIONS.md), so the bank is not
	## consulted: a side that has fought enough climbs, whatever it has spent on the lane.
	if not _next_era_available(side):
		return {"ok": false, "reason": "final era"}
	if _gated_experience(side, era_advance_experience(side)) < era_advance_experience(side):
		return {"ok": false, "reason": "not enough experience"}
	if ended:
		return {"ok": false, "reason": "match over"}
	if paused:
		return {"ok": false, "reason": "paused"}
	return {"ok": true, "reason": ""}


func advance_era(side: int) -> bool:
	var check := can_advance_era(side)
	var required := era_advance_experience(side)
	if not bool(check["ok"]):
		# No era_advance event once the match is over, so none can land after match_end.
		if _run_log_enabled and not ended:
			_run_log_event("era_advance", {
				"side": _run_log_side_name(side), "ok": false,
				"reason": String(check["reason"]), "era": era_index(side),
				"experience": snappedf(experience(side), 0.01), "required": snappedf(required, 0.01),
			})
		refused.emit(side, String(check["reason"]))
		return false
	economy[side]["era_index"] = era_index(side) + 1
	# Pacing instrumentation: the first time a side climbs to era 1, on the sim clock.
	if era_index(side) == 1 and not _era_one_at.has(side):
		_era_one_at[side] = match_time
	var era := data.era(era_index(side))
	var base: Fighter = bases[side]
	var new_max := float(era.get("base_health", base.max_health))
	# A new era raises the pool; how much of it is actually restored is a balance number
	# (REQ-B06, REQ-H07). Restoring everything made an era advance a full repair, so every
	# siege the other side had paid for was erased by a purchase the defender makes anyway and
	# an AI-vs-AI match could not be decided by the fighting (D72).
	var heal_fraction := float(data.balance.get("base", {}).get(
		"era_advance_heal_fraction", 1.0))
	var missing: float = maxf(0.0, new_max - base.health)
	base.max_health = new_max
	base.health = minf(new_max, base.health + missing * heal_fraction)
	# Issue #170, the era-clear: advancing replaces the era, it does not add to it. Every
	# unit on the field from an earlier era leaves - on BOTH sides, by the same rule for
	# the player and the enemy AI, because the field the new era is fought on holds only
	# units of the new era or later. Units of the advancing side's new era or beyond
	# (only possible for the side that did not advance) stay. Already-built turrets are
	# exempt and stay standing with their bought stats (issue #170): only the turret
	# *offer* changes. Queued orders from a cleared era are refunded in full and dropped
	# (the documented choice, the same full refund a manual cancel pays), so no old-era
	# body can arrive after the advance. Cleared field units count as lost for their
	# owner but credit no bounty, kill or experience to anyone: the advance is a rules
	# reset, not a kill.
	var cleared_units := _clear_previous_era_units(era_index(side))
	var cleared_queue := _clear_previous_era_queue(era_index(side))
	# The field is dressed for the new era at once: an era advance the player cannot see on
	# the battlefield is an advancement the HUD has to explain (REQ-I01). The announcement
	# follows the same rule, so it is emitted here rather than inferred by an observer that
	# would have to remember the previous era itself (REQ-I04).
	_refresh_background()
	_redress_structures(side)
	_spawn_era_change(side)
	_kick(3.0)
	era_advanced.emit(side, era_index(side))
	if _run_log_enabled:
		_run_log_event("era_advance", {
			"side": _run_log_side_name(side), "ok": true,
			"reason": "", "era": era_index(side),
			"experience": snappedf(experience(side), 0.01), "required": snappedf(required, 0.01),
			"cleared_units": cleared_units, "cleared_queue": cleared_queue,
		})
	return true


func _era_clear_counts() -> Dictionary:
	## How many field units and queued orders the last era advance cleared, per side.
	## Recorded by the clear helpers below and read by the era-roster regression suite;
	## the run log carries the same totals on the era_advance event itself.
	return _last_era_clear.duplicate()


func _clear_previous_era_units(new_era: int) -> int:
	## Remove every living unit whose era is earlier than `new_era`, whichever side owns
	## it (issue #170). Turrets and bases are not units and are never touched here.
	var cleared := 0
	for f in entities.duplicate():
		if f.kind != "unit" or not f.alive:
			continue
		if int(data.unit(f.unit_id).get("era_index", new_era)) >= new_era:
			continue
		f.alive = false
		f.health = 0.0
		f.target = null
		_clear_pending_attack(f)
		if economy.has(f.side):
			economy[f.side]["units_lost"] = int(economy[f.side]["units_lost"]) + 1
		_spawn_effect(FX_DEBRIS, f.x, _ground_y - _unit_height * 0.35,
			TeamBadge.team_colour(f.side).darkened(0.15))
		_remove(f)
		cleared += 1
	_last_era_clear["units"] = cleared
	return cleared


func _clear_previous_era_queue(new_era: int) -> int:
	## Drop and fully refund every queued order from an era earlier than `new_era`, on
	## both sides (issue #170). Orders of the new era or later stay queued.
	var cleared := 0
	var refunded := 0.0
	for side in SIDES:
		var queue: Array = economy.get(side, {}).get("queue", [])
		if queue.is_empty():
			continue
		var kept: Array = []
		for entry in queue:
			var entry_era := int(data.unit(String(entry.get("unit_id", ""))).get("era_index", -1))
			if entry_era < new_era:
				cleared += 1
				refunded += float(entry.get("cost", 0.0))
				economy[side]["supplies"] = supplies(side) + float(entry.get("cost", 0.0))
			else:
				kept.append(entry)
		if kept.size() != queue.size():
			queue.clear()
			queue.append_array(kept)
			_notify_queue_changed()
	_last_era_clear["queue"] = cleared
	_last_era_clear["refund"] = refunded
	return cleared


func base_upgrade_cost(side: int) -> float:
	var section: Dictionary = data.balance.get("base", {})
	var base_cost := float(section.get("upgrade_cost_base", 90))
	var growth := float(section.get("upgrade_cost_growth", 1.6))
	var bought := int(economy[side].get("base_upgrades", 0))
	return round(base_cost * pow(growth, bought) + era_index(side) * base_cost * 0.5)


func base_upgrade_preview(side: int) -> Dictionary:
	## The exact next transaction, shared by the button label, tooltip and upgrade itself so
	## three displays cannot quote three different prices or health amounts (issue #232).
	var base: Fighter = bases.get(side, null)
	if base == null:
		return {"cost": base_upgrade_cost(side), "level": int(economy[side].get("base_upgrades", 0)) + 1,
			"next_level": int(economy[side].get("base_upgrades", 0)) + 2,
			"max_health_gain": 0.0, "heal": 0.0}
	var fraction := float(data.balance.get("base", {}).get("upgrade_health_fraction", 0.15))
	var repair_fraction := float(data.balance.get("base", {}).get("upgrade_repair_fraction", 2.0))
	var gained := base.max_health * fraction
	var max_after := base.max_health + gained
	var heal := minf(gained * repair_fraction, max_after - base.health)
	var bought := int(economy[side].get("base_upgrades", 0))
	return {"cost": base_upgrade_cost(side), "level": bought + 1, "next_level": bought + 2,
		"max_health_gain": gained, "heal": maxf(heal, 0.0)}


func can_upgrade_base(side: int) -> Dictionary:
	if ended:
		return {"ok": false, "reason": "match over"}
	if paused:
		return {"ok": false, "reason": "paused"}
	if supplies(side) < base_upgrade_cost(side):
		return {"ok": false, "reason": "not enough supplies"}
	return {"ok": true, "reason": ""}


func upgrade_base(side: int) -> bool:
	var check := can_upgrade_base(side)
	if not bool(check["ok"]):
		refused.emit(side, String(check["reason"]))
		return false
	var preview := base_upgrade_preview(side)
	economy[side]["supplies"] = supplies(side) - float(preview["cost"])
	economy[side]["base_upgrades"] = int(economy[side]["base_upgrades"]) + 1
	var base: Fighter = bases[side]
	base.max_health += float(preview["max_health_gain"])
	base.health = min(base.max_health, base.health + float(preview["heal"]))
	_fx.spawn_base_upgrade(base, float(preview["max_health_gain"]), TeamBadge.team_colour(side))
	base_upgraded.emit(side, float(preview["max_health_gain"]), float(preview["heal"]))
	if _audio != null:
		_audio.play("build", 0.02)
	return true


func _turret_choices(side: int) -> Array:
	## The turret rows this side may buy right now: exactly its current era's three
	## choices (issue #170), in the order ages.json declares them. Turrets bought in an
	## earlier era are not in this list - they stay standing (see advance_era()) - but
	## they can no longer be bought again.
	return data.turrets_for_era(era_index(side))


func turret_row(side: int, choice: int = 0) -> Dictionary:
	## One turret choice of this side's current era. The default choice 0 is the era's
	## balanced primary, so every existing caller that buys "the era turret" (the AI, the
	## golden scenario, the suites) keeps buying exactly what it bought before.
	var choices := _turret_choices(side)
	if choice < 0 or choice >= choices.size():
		return {}
	return choices[choice]


func can_buy_turret(side: int, choice: int = 0) -> Dictionary:
	var row := turret_row(side, choice)
	if row.is_empty():
		return {"ok": false, "reason": "no turret for this era"}
	if int(row.get("era_index", 0)) != era_index(side):
		return {"ok": false, "reason": "era locked"}
	if ended:
		return {"ok": false, "reason": "match over"}
	if paused:
		return {"ok": false, "reason": "paused"}
	if _free_turret_slot(side) < 0:
		return {"ok": false, "reason": "turret slots full"}
	if queue_of(side).size() >= queue_capacity():
		return {"ok": false, "reason": "queue full"}
	# Queued units reserve their population weight until they spawn (issue #240).
	if population(side) + queued_population(side) \
			+ int(row.get("population_weight", 1)) > population_cap():
		return {"ok": false, "reason": "population full"}
	if supplies(side) < float(row.get("cost", 0)):
		return {"ok": false, "reason": "not enough supplies"}
	return {"ok": true, "reason": ""}


func _free_turret_slot(side: int) -> int:
	## The lowest slot the side does not already stand on, or -1 when every slot is taken.
	## Slots are read from the living turrets, not from how many there are: a count places
	## the replacement on top of a survivor when one in the middle died.
	var taken := {}
	for e in entities:
		if e.kind == "turret" and e.side == side and e.alive:
			taken[e.slot] = true
	var slots := int(_bounds.get("turret_max_slots", 3))
	for i in range(slots):
		if not taken.has(i):
			return i
	return -1


func _turret_mount(side: int, slot: int) -> Vector2:
	## Presentation only: the era declares three feet on its base artwork in local pixels.
	## The enemy uses the same slots with x mirrored around its base; combat reach keeps its
	## own legacy lane offsets in `_turret_combat_x`, so moving the art cannot retune a match.
	var mounts: Array = data.era(era_index(side)).get("turret_mounts", [])
	var point: Array = mounts[clampi(slot, 0, mounts.size() - 1)]
	var base_x: float = float(_bounds.get("player_base_x" if side == SIDE_PLAYER
		else "enemy_base_x", 92))
	var direction := 1.0 if side == SIDE_PLAYER else -1.0
	return Vector2(base_x + direction * float(point[0]), _ground_y + float(point[1]))


func _turret_combat_x(side: int, slot: int) -> float:
	## The original lane positions are gameplay data, independent of where the turret is drawn.
	var offsets: Array = _bounds.get("turret_combat_offsets", [44, 16, -12])
	var base_x: float = float(_bounds.get("player_base_x" if side == SIDE_PLAYER
		else "enemy_base_x", 92))
	var direction := 1.0 if side == SIDE_PLAYER else -1.0
	return base_x + direction * float(offsets[clampi(slot, 0, offsets.size() - 1)])


func buy_turret(side: int, choice: int = 0) -> bool:
	var check := can_buy_turret(side, choice)
	if not bool(check["ok"]):
		refused.emit(side, String(check["reason"]))
		return false
	var row := turret_row(side, choice)
	economy[side]["supplies"] = supplies(side) - float(row["cost"])
	economy[side]["turrets_bought"] = int(economy[side]["turrets_bought"]) + 1
	_spawn_turret(side, row)
	if _audio != null:
		_audio.play("build", 0.02)
	return true


func _oldest_turret(side: int) -> Fighter:
	## The legacy no-target choice: oldest era first, then the highest occupied slot,
	## which is the oldest purchase inside that era. The HUD always passes a target;
	## this remains for scripted callers and preserves the former AI/smoke behaviour.
	var living := turrets_of(side)
	var chosen: Fighter = null
	var chosen_era := 0
	for turret in living:
		var era_idx := int(data.structures.get(turret.unit_id, {}).get("era_index", 0))
		if chosen == null or era_idx < chosen_era \
				or (era_idx == chosen_era and turret.slot > chosen.slot):
			chosen = turret
			chosen_era = era_idx
	return chosen


func _turret_for_ref(side: int, turret_ref) -> Fighter:
	## Resolve the public targeted-sell handle. A Fighter is exact; an integer is
	## the mounted slot; a string accepts the turret id, uid, or numeric slot.
	for turret in turrets_of(side):
		if turret_ref is Fighter:
			if turret == turret_ref:
				return turret
		elif typeof(turret_ref) == TYPE_INT or typeof(turret_ref) == TYPE_FLOAT:
			if turret.slot == int(turret_ref):
				return turret
		elif turret_ref is String:
			var ref := String(turret_ref)
			if ref == turret.unit_id or ref == str(turret.uid):
				return turret
			if ref.is_valid_int() and turret.slot == int(ref):
				return turret
	return null


func turret_sell_quote(side: int, turret_ref = null) -> Dictionary:
	## The one refund calculation used by both the HUD and the sale. `refund` is
	## the 50% rule; `credited` is the whole gold that can still fit under the cap.
	## Returning both lets the HUD explain a cap-limited sale without re-deciding it.
	if ended:
		return {"ok": false, "reason": "match over", "turret": null,
			"refund": 0.0, "credited": 0.0}
	if paused:
		return {"ok": false, "reason": "paused", "turret": null,
			"refund": 0.0, "credited": 0.0}
	var chosen := _turret_for_ref(side, turret_ref) if turret_ref != null \
		else _oldest_turret(side)
	if chosen == null:
		return {"ok": false, "reason": "no turret to sell", "turret": null,
			"refund": 0.0, "credited": 0.0}
	var cost := float(data.structures.get(chosen.unit_id, {}).get("cost", 0.0))
	var refund := roundf(cost * 0.5)
	var cap := float(data.balance.get("economy", {}).get("supply_cap", 900))
	var room := maxf(0.0, floorf(cap - supplies(side) + 0.0001))
	return {"ok": true, "reason": "", "turret": chosen, "refund": refund,
		"credited": minf(refund, room)}


func _can_sell_turret(side: int, turret_ref = null) -> Dictionary:
	var quote := turret_sell_quote(side, turret_ref)
	return {"ok": bool(quote["ok"]), "reason": String(quote["reason"])}


func sell_turret(side: int, turret_ref = null) -> bool:
	var quote := turret_sell_quote(side, turret_ref)
	if not bool(quote["ok"]):
		refused.emit(side, String(quote["reason"]))
		return false
	var chosen: Fighter = quote["turret"]
	var credited := float(quote["credited"])
	economy[side]["supplies"] = supplies(side) + credited
	if side == SIDE_PLAYER and credited > 0.0:
		_fx.spawn_reward_popup(chosen, credited, 0.0)
	_remove(chosen)
	if _audio != null:
		_audio.play("collect", 0.02)
	return true


func toggle_pause() -> void:
	if ended and not paused:
		return
	paused = not paused
	_dragging_camera = false
	for f in entities:
		if f.anim != null and is_instance_valid(f.anim):
			if paused:
				if f.anim.is_playing():
					f.anim.set_meta("paused_by_game", true)
					f.anim.pause()
			elif bool(f.anim.get_meta("paused_by_game", false)):
				f.anim.set_meta("paused_by_game", false)
				f.anim.play()
	if _audio != null:
		_audio.set_stream_paused(paused)


func restart() -> void:
	setup({"seed": _rng.seed, "player_ai": ai_controlled[SIDE_PLAYER],
		"enemy_ai": ai_controlled[SIDE_ENEMY], "load_preferences": true,
		"settings_path": _settings_path, "difficulty": difficulty_id})


func save_preferences() -> bool:
	if _audio == null:
		return false
	# Keep any settings the HUD owns (the first-run hint's "seen" flag) rather than replacing
	# the whole file with the battle's own fields.
	var prefs: Dictionary = PresentationSettings.read(_settings_path)
	prefs.merge({
		"show_effects": show_effects,
		"shake_enabled": shake_enabled,
		"flash_enabled": flash_enabled,
		"trail_enabled": trail_enabled,
		"reduced_motion": reduced_motion,
		"fullscreen": fullscreen,
		"muted": _audio.is_muted(),
		"master_volume": _audio.master_volume,
		"sfx_volume": _audio.sfx_volume,
		"ambience_volume": _audio.ambience_volume,
		"music_volume": _audio.music_volume,
		"scroll_speed": scroll_speed,
	}, true)
	return PresentationSettings.write(prefs, _settings_path)


func set_scroll_speed(value: float) -> void:
	## The pause-sheet slider's one entry point (issue #234): clamps to the 25%-400% range
	## PresentationSettings owns, so the slider, the profile file and this field agree.
	scroll_speed = PresentationSettings.clamp_scroll_speed(value)


func set_reduced_motion(value: bool) -> void:
	if reduced_motion == value and not value:
		return
	reduced_motion = value
	if is_instance_valid(_background):
		_background.set_ambient_enabled(not value)
	if not reduced_motion:
		return
	_shake = 0.0
	_tick_shake(0.0)
	for f in entities:
		if f.transition_ghost != null and is_instance_valid(f.transition_ghost):
			if f.transition_ghost.get_parent() != null:
				f.transition_ghost.get_parent().remove_child(f.transition_ghost)
			f.transition_ghost.queue_free()
			f.transition_ghost = null
		if f.anim != null and is_instance_valid(f.anim):
			f.anim.self_modulate.a = 1.0
			f.anim.material = null
			f.anim.position = f.sprite_anchor
			f.anim.rotation = 0.0


# --- the simulation step ---------------------------------------------------------------

func step(delta: float) -> void:
	if ended or paused:
		return
	match_time += delta
	_tick_run_log()
	_tick_economy(delta)
	_tick_queue(delta)
	_tick_ai(delta)
	if ended:
		return
	_tick_fighters(delta)
	if ended:
		return
	_tick_projectiles(delta)
	if ended:
		return
	_tick_pending_specials(delta)
	if ended:
		return
	_tick_fading_trails(delta)
	_fx.tick_floating(delta)
	_fx.tick(delta)
	_tick_attrition(delta)
	_separate()
	_check_end()


func _tick_attrition(delta: float) -> void:
	## A long match has to be decided by what the two sides did, not by the clock (REQ-H07,
	## D72). From `match.attrition.starts_after_seconds` both bases take the same siege damage
	## per second, so the base that falls is the one the fighting has already ruined and the
	## match ends on a destroyed base instead of on a health comparison at the limit. The
	## damage is symmetric on purpose: it decides nothing by itself, it only carries damage
	## play already dealt to the end the rules already have. Both numbers live in
	## `game/data/balance.json`; a rate of 0 turns the phase off.
	var cfg: Dictionary = data.balance.get("match", {}).get("attrition", {})
	var rate := float(cfg.get("base_decay_fraction_per_second", 0.0))
	if rate <= 0.0 or match_time < float(cfg.get("starts_after_seconds", 0.0)):
		return
	var player: Fighter = bases.get(SIDE_PLAYER, null)
	var enemy: Fighter = bases.get(SIDE_ENEMY, null)
	if player == null or enemy == null:
		return
	var player_after: float = player.health - player.max_health * rate * delta
	var enemy_after: float = enemy.health - enemy.max_health * rate * delta
	# A match has exactly one loser, and two bases ruined to within one step of each other
	# would otherwise fall in the same one. So the step in which either base would fall is the
	# step in which the base with the smaller share of its pool left falls, and only that one:
	# the other keeps the health it had. A match decided by attrition therefore always ends
	# with a single destroyed base.
	if player_after <= 0.0 or enemy_after <= 0.0:
		if player.health / player.max_health <= enemy.health / enemy.max_health:
			player.health = 0.0
		else:
			enemy.health = 0.0
		return
	player.health = player_after
	enemy.health = enemy_after


func _process(delta: float) -> void:
	_track_performance(delta)
	if paused:
		return
	_pan_from_input(delta)
	var elapsed := delta * maxf(time_scale, 0.0)
	step(elapsed)
	_sync_views()
	if not ended and _background != null and _background.ambient != null:
		_background.ambient.advance(elapsed)
	_tick_animation_blends(elapsed)
	_refresh_structure_damage()
	_tick_turret_frames(elapsed)
	_tick_shake(delta)


func _exit_tree() -> void:
	# A normal quit mid-match still terminates the soak log properly; a crash cannot, and
	# that difference is exactly the crash signal the log parser reads.
	if _perf_flag("--soak") and not _soak_end_reported and _soak_samples > 0:
		_soak_end_reported = true
		_emit_soak_end()


static func _perf_flag(flag: String) -> bool:
	for arg in OS.get_cmdline_args() + OS.get_cmdline_user_args():
		if arg == flag:
			return true
	return false


func _track_performance(delta: float) -> void:
	## Frame-time bookkeeping for the on-screen counter and the soak log. Runs before the
	## pause check: a paused match still renders, and its frame time is still real.
	_wall_s += delta
	_frame_ms.append(delta * 1000.0)
	if _frame_ms.size() > FRAME_WINDOW:
		_frame_ms.pop_front()
	if _perf_flag("--fps-counter"):
		_counter_wall_s += delta
		if _counter_wall_s >= 0.25:
			_counter_wall_s = 0.0
			_update_fps_label()
	if not _perf_flag("--soak"):
		return
	_soak_wall_s += delta
	if _soak_wall_s >= SOAK_SAMPLE_SECONDS:
		_soak_wall_s = 0.0
		_emit_soak_sample()
	if ended and not _soak_end_reported:
		_soak_end_reported = true
		_emit_soak_end()


func _frame_stats() -> Dictionary:
	## FPS and frame-time percentiles over the last FRAME_WINDOW frames. The window is short
	## on purpose: a soak cares about the recent past, not about a whole-match average.
	if _frame_ms.is_empty():
		return {"fps": 0.0, "frame_ms_avg": 0.0, "frame_ms_p95": 0.0, "frame_ms_max": 0.0}
	var total := 0.0
	var worst := 0.0
	for ms in _frame_ms:
		total += ms
		worst = maxf(worst, ms)
	var sorted := _frame_ms.duplicate()
	sorted.sort()
	var avg := total / _frame_ms.size()
	return {
		"fps": roundf(1000.0 / avg * 10.0) / 10.0 if avg > 0.0 else 0.0,
		"frame_ms_avg": roundf(avg * 100.0) / 100.0,
		"frame_ms_p95": roundf(_percentile(sorted, 0.95) * 100.0) / 100.0,
		"frame_ms_max": roundf(worst * 100.0) / 100.0,
	}


static func _percentile(sorted_values: Array, p: float) -> float:
	if sorted_values.is_empty():
		return 0.0
	var idx := clampi(int(ceil(p * (sorted_values.size() - 1))), 0, sorted_values.size() - 1)
	return float(sorted_values[idx])


func _emit_soak_sample() -> void:
	## One parseable line per soak window. Every number the beta soak gates judge
	## (tests/soak_check.py) is in this line: FPS, frame-time avg/p95/max, and the memory
	## monitors the engine exposes. Single-line JSON after the SOAK tag so a log parser
	## never has to understand GDScript.
	_soak_samples += 1
	var stats := _frame_stats()
	print("SOAK " + JSON.stringify({
		"sample": _soak_samples,
		"wall_s": roundf(_wall_s * 10.0) / 10.0,
		"match_s": roundf(match_time * 10.0) / 10.0,
		"fps": stats["fps"],
		"frame_ms_avg": stats["frame_ms_avg"],
		"frame_ms_p95": stats["frame_ms_p95"],
		"frame_ms_max": stats["frame_ms_max"],
		"mem_static_mb": roundf(Performance.get_monitor(Performance.MEMORY_STATIC) / 1048576.0 * 10.0) / 10.0,
		"mem_static_max_mb": roundf(Performance.get_monitor(Performance.MEMORY_STATIC_MAX) / 1048576.0 * 10.0) / 10.0,
		"objects": int(Performance.get_monitor(Performance.OBJECT_COUNT)),
		"nodes": int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)),
		"resources": int(Performance.get_monitor(Performance.OBJECT_RESOURCE_COUNT)),
	}))


func _emit_soak_end() -> void:
	## The soak log's terminator: one line per finished match. A soak log without this line
	## ended abnormally (crash or kill), which tests/soak_check.py counts as a crash.
	print("SOAK-END " + JSON.stringify({
		"wall_s": roundf(_wall_s * 10.0) / 10.0,
		"match_s": roundf(match_time * 10.0) / 10.0,
		"result": result,
		"ended": ended,
		"samples": _soak_samples,
	}))


# --- run log ----------------------------------------------------------------------------
## One parseable line per event, the same convention as the SOAK lines above: single-line JSON
## after the RUNLOG tag, timestamped on the simulation's own clock (`t`), so
## tests/run_log_check.py can fold the timeline without understanding GDScript. The events are
## also appended to `run_log_events`, so game/tests/run_log.gd can assert on them in-process.


func _run_log_event(event: String, fields: Dictionary = {}) -> void:
	if not _run_log_enabled:
		return
	_run_log_seq += 1
	var row: Dictionary = {"seq": _run_log_seq, "t": snappedf(match_time, 0.01), "event": event}
	for key in fields:
		row[key] = fields[key]
	run_log_events.append(row)
	print(RUN_LOG_TAG + " " + JSON.stringify(row))


func _run_log_side_name(side: int) -> String:
	return "player" if side == SIDE_PLAYER else "enemy"


func _run_log_resources() -> Dictionary:
	## The key resource totals per side - the supplies bank and the experience that buys the
	## ladder, beside the era they sit in and the bodies the bank has produced.
	var sides := {}
	for side in SIDES:
		sides[_run_log_side_name(side)] = {
			"era": era_index(side),
			"supplies": snappedf(supplies(side), 0.01),
			"experience": snappedf(experience(side), 0.01),
			"units": units_of(side).size(),
			"trained": int(economy[side].get("units_trained", 0)),
			"kills": int(economy[side].get("kills", 0)),
			"lost": int(economy[side].get("units_lost", 0)),
		}
	return sides


func _tick_run_log() -> void:
	## A `resources` sample every RUN_LOG_SAMPLE_SECONDS of sim time, so the timeline shows
	## where the economy actually went instead of only where the match ended.
	if not _run_log_enabled:
		return
	if match_time >= _run_log_next_sample:
		_run_log_next_sample += RUN_LOG_SAMPLE_SECONDS
		_run_log_event("resources", {"sides": _run_log_resources()})


func _run_log_match_end(cause: String) -> void:
	## The terminator: a final resource sample and the match_end event, so a log without a
	## match_end line is a match that ended abnormally - the same crash signal the soak log
	## carries with SOAK-END.
	if not _run_log_enabled:
		return
	_run_log_event("resources", {"sides": _run_log_resources()})
	_run_log_event("match_end", {"result": result, "cause": cause})


func _update_fps_label() -> void:
	## The on-screen counter (`--fps-counter`): a small readout pinned to the top-right of the
	## window on its own CanvasLayer, so it draws above the HUD and never intercepts input.
	## Created lazily, so a normal run carries no extra node.
	if _fps_label == null or not is_instance_valid(_fps_label):
		_fps_layer = CanvasLayer.new()
		_fps_layer.name = "FpsCounter"
		_fps_layer.layer = 100
		add_child(_fps_layer)
		_fps_label = Label.new()
		_fps_label.name = "FpsLabel"
		_fps_label.anchor_left = 1.0
		_fps_label.anchor_right = 1.0
		_fps_label.offset_left = -240.0
		_fps_label.offset_right = -8.0
		_fps_label.offset_top = 8.0
		_fps_label.offset_bottom = 28.0
		_fps_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		_fps_label.add_theme_font_size_override("font_size", 14)
		_fps_label.add_theme_color_override("font_color", Color(0.92, 0.93, 0.96))
		_fps_label.add_theme_color_override("font_outline_color", Color(0.05, 0.055, 0.075))
		_fps_label.add_theme_constant_override("outline_size", 4)
		_fps_layer.add_child(_fps_label)
	var stats := _frame_stats()
	_fps_label.text = "FPS %s  |  frame %s / p95 %s / max %s ms" % [
		str(stats["fps"]), str(stats["frame_ms_avg"]),
		str(stats["frame_ms_p95"]), str(stats["frame_ms_max"])]


func _unhandled_input(event: InputEvent) -> void:
	# +/- step the game speed (crunch 2026-12-16): KEY_EQUAL is the '+' key under shift on
	# the common layouts, so Shift stays allowed, but Ctrl/Alt/Meta chords never step - they
	# belong to the OS or the desktop. Only the glossed keycode is trusted (falling back to
	# the physical code when there is none): on a German layout the physical '-' key yields
	# 'ß' and the physical '=' key yields '´', and neither may falsely step the speed, while
	# layouts that gloss '+' as KEY_PLUS or only as the unicode character still step.
	# Speed may be set while paused (it only takes effect when the match resumes) but never
	# after the match has ended.
	if event is InputEventKey:
		var key := event as InputEventKey
		if key.pressed and not key.echo and not ended \
				and not key.ctrl_pressed and not key.alt_pressed and not key.meta_pressed:
			var code: int = key.keycode if key.keycode != KEY_NONE else key.physical_keycode
			if code in [KEY_PLUS, KEY_EQUAL, KEY_KP_ADD] or key.unicode == 43:
				speed_up()
				if is_inside_tree():
					get_viewport().set_input_as_handled()
				return
			if code in [KEY_MINUS, KEY_KP_SUBTRACT] or key.unicode == 45:
				speed_down()
				if is_inside_tree():
					get_viewport().set_input_as_handled()
				return
	# Click-drag panning is NOT handled here: it lives in _input (below), which runs before
	# the GUI, so a battlefield press starts a drag even if a Control later consumes the
	# event. Handling it in both places would let the second delivery re-decide the HUD
	# gate with post-GUI hover state and cancel a drag _input had correctly started.


func _input(event: InputEvent) -> void:
	## Camera input that must survive GUI consumption (issue #234): on the owner's macOS
	## playtest the press never reached _unhandled_input, so click-drag did nothing while
	## the old direct-call test passed. _input runs before every Control, so a battlefield
	## press always starts a drag here; a press starting on the HUD or an interactive
	## control is refused by _drag_start_on_hud and the GUI still receives the event
	## untouched, so cards and buttons keep working. The pan gesture and the wheel live
	## here only (not also in _unhandled_input) so one event cannot pan twice.
	if paused or ended:
		_dragging_camera = false
		return
	_handle_camera_drag(event)
	if event is InputEventPanGesture:
		var gesture := event as InputEventPanGesture
		# The lane scrolls horizontally, so the dominant axis wins: a horizontal swipe
		# pans by delta.x, a vertical two-finger scroll by delta.y. Godot's
		# DisplayServers already negate raw trackpad motion into scroll-offset sign
		# (+delta.x = scroll right / swipe fingers left under Natural Scrolling,
		# +delta.y = scroll down / swipe fingers up), matching ScrollContainer and
		# MOUSE_BUTTON_WHEEL_DOWN, so the dominant axis pans camera-positive as-is.
		var amount := gesture.delta.x if absf(gesture.delta.x) >= absf(gesture.delta.y) \
			else gesture.delta.y
		pan_camera(amount * PAN_GESTURE_PX_PER_UNIT * scroll_speed)
	elif event is InputEventMouseButton:
		var wheel := event as InputEventMouseButton
		if wheel.pressed and wheel.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN,
				MOUSE_BUTTON_WHEEL_LEFT, MOUSE_BUTTON_WHEEL_RIGHT]:
			var step := absf(wheel.factor) if wheel.factor != 0.0 else 1.0
			var direction := 1.0 if wheel.button_index in [MOUSE_BUTTON_WHEEL_DOWN,
				MOUSE_BUTTON_WHEEL_RIGHT] else -1.0
			pan_camera(direction * step * WHEEL_PX_PER_STEP * scroll_speed)


func _handle_camera_drag(event: InputEvent) -> void:
	## The drag state machine, called only from _input (issue #234): the press decides the
	## HUD gate once, with the hover state the pointer actually arrived with.
	if paused or ended:
		_dragging_camera = false
		return
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.button_index in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_MIDDLE, MOUSE_BUTTON_RIGHT]:
			if mb.pressed:
				_dragging_camera = not _drag_start_on_hud(mb.position)
				if _dragging_camera:
					_drag_last_x = mb.position.x
			else:
				_dragging_camera = false
	elif event is InputEventMouseMotion and _dragging_camera:
		var mm := event as InputEventMouseMotion
		var drag_mask := MOUSE_BUTTON_MASK_LEFT | MOUSE_BUTTON_MASK_MIDDLE | MOUSE_BUTTON_MASK_RIGHT
		if (mm.button_mask & drag_mask) == 0:
			_dragging_camera = false
			return
		var dx := mm.position.x - _drag_last_x
		_drag_last_x = mm.position.x
		if dx != 0.0:
			pan_camera(-dx)


func _drag_start_on_hud(pos: Vector2) -> bool:
	## True when a press at `pos` belongs to the HUD, so it must train/click instead of
	## starting a camera drag (issue #234). Three layers, cheapest last: the HUD's own
	## placed rectangles (bottom bar, status strip, corner controls, overview, and the
	## pause/end sheets while visible); the viewport's hovered control, which catches any
	## interactive widget anywhere (a card, a slider, a passive container such as the
	## corner row that used to let the press fall through and pan); and authored geometry
	## scaled to the real view, which still answers on the first frame before layout has
	## settled and when there is no HUD at all. The battlefield itself is none of these.
	if hud != null and is_instance_valid(hud) and hud.contains_screen_point(pos):
		return true
	if is_inside_tree():
		var hovered := get_viewport().gui_get_hovered_control()
		if hovered != null and hovered.is_visible_in_tree() \
				and hovered.mouse_filter != Control.MOUSE_FILTER_IGNORE:
			return true
	var view := Vector2(float(ProjectSettings.get_setting("display/window/size/viewport_width", 1280)),
		float(ProjectSettings.get_setting("display/window/size/viewport_height", 720)))
	if is_inside_tree():
		var measured := get_viewport().get_visible_rect().size
		if measured.x > 0.0 and measured.y > 0.0:
			view = measured
	if view.x <= 0.0 or view.y <= 0.0:
		return false
	var design_height := maxf(float(_bounds.get("height", 720)), 1.0)
	var design_width := maxf(float(ProjectSettings.get_setting(
		"display/window/size/viewport_width", 1280)), 1.0)
	# Bottom panel zone: the same scaling edge_pan_direction uses for the HUD panel.
	if pos.y >= view.y * hud_panel_box().x / design_height:
		return true
	# Top band: status strip (authored x 10..670, y 26..145) plus the full-width strip of
	# overview/corner controls above it (authored y <= 70).
	if pos.y <= view.y * 70.0 / design_height:
		return true
	if pos.x <= view.x * 670.0 / design_width and pos.y <= view.y * 145.0 / design_height:
		return true
	return false


func _tick_economy(delta: float) -> void:
	var cap := float(data.balance.get("economy", {}).get("supply_cap", 900))
	var gold_multiplier := _gold_multiplier()
	# Issue #236: passive XP accrues in simulation time for both sides, even
	# without a kill -- a floor under era advancement, never a shortcut (the
	# rate in balance.json puts a passive-only first era-up at ~3 minutes).
	# step() already refuses paused/ended matches and _process scales delta by
	# the game speed, so this tick inherits both stops and the speed rule.
	var passive_xp := float(data.balance.get("economy", {}).get(
		"passive_experience_per_second", 0.0))
	for side in SIDES:
		var rate := float(data.era(era_index(side)).get("supply_per_second", 5.0))
		rate *= _income_multiplier(side) * gold_multiplier
		economy[side]["supplies"] = min(cap, supplies(side) + rate * delta)
		if passive_xp > 0.0:
			economy[side]["experience"] = experience(side) \
				+ passive_xp * _experience_multiplier(side) * delta
		economy[side]["special_cooldown"] = maxf(0.0,
			float(economy[side].get("special_cooldown", 0.0)) - delta)


func _experience_multiplier(side: int) -> float:
	## The tier's explicit AI-only XP scale; income_scale is a compatibility fallback.
	## A script- or player-driven side gets 1.0, like _income_multiplier().
	if not bool(ai_controlled.get(side, false)):
		return 1.0
	var tier := difficulty()
	return float(tier.get("experience_scale", tier.get("income_scale", 1.0)))


func _gold_multiplier() -> float:
	## The anti-stalemate rule of docs/factory/BETA_DECISIONS.md: past
	## `match.double_gold.starts_after_seconds` both sides earn at `multiplier` times their
	## era's trickle. It is a rule about the clock and not about the tier, so the player's side
	## is multiplied exactly like the AI's, and it reads the match's own time rather than a
	## timer of its own that a replay could disagree with.
	var cfg: Dictionary = data.balance.get("match", {}).get("double_gold", {})
	var multiplier := float(cfg.get("multiplier", 1.0))
	if multiplier <= 1.0:
		return 1.0
	if match_time < float(cfg.get("starts_after_seconds", 0.0)):
		return 1.0
	return multiplier


func _tick_fighters(delta: float) -> void:
	var finished: Array = []
	# A turret that dies leaves `entities` inside this loop, so the loop walks the live
	# array by index and only advances when the element at the index is still the fighter
	# just processed: a removal at or before the index shifts an unvisited fighter onto it,
	# a removal after it does not. Every surviving fighter is therefore ticked exactly
	# once, in order - the same visits a `duplicate()` snapshot gave, without copying the
	# whole entity array every frame.
	var i := 0
	while i < entities.size():
		var f: Fighter = entities[i]
		if f.kind == "base":
			f.cooldown = max(0.0, f.cooldown - delta)
			f.hurt_timer = max(0.0, f.hurt_timer - delta)
			_base_retaliate(f)
		elif not f.alive:
			if f.kind == "unit":
				f.death_timer += delta
				if f.death_timer > 1.4:
					finished.append(f)
		else:
			f.cooldown = max(0.0, f.cooldown - delta)
			f.hurt_timer = max(0.0, f.hurt_timer - delta)
			# A winding-up attack releases before this body thinks again, so a step
			# longer than the whole interval can never overwrite a pending strike
			# with the next one or land two hits for one swing.
			_tick_pending_attack(f, delta)
			if ended:
				return
			if f.movable:
				_unit_think(f, delta)
			else:
				_turret_think(f)
			if ended:
				return
		if i >= entities.size() or entities[i] == f:
			i += 1
	for f in finished:
		_remove(f)


func _unit_think(f: Fighter, delta: float) -> void:
	var target = _acquire_target(f)
	if target != f.target and f.pending_timer < 0.0:
		f.charging_base_shot = false
	f.target = target
	# A body with a kite radius answers a closing enemy with distance, not a stand:
	# it backs away while its weapon cools and still fires when the shot is ready.
	var threat = _kite_threat(f)
	if threat != null:
		f.state = "advance"
		_move(f, delta, _away_from(f, threat))
		_spawn_footfall(f)
	elif target == null:
		f.state = "advance"
		_move(f, delta)
		_spawn_footfall(f)
		return
	if target != null and f.cooldown <= 0.0:
		f.state = "attack"
		_fire(f, target)
	elif threat == null:
		f.state = "hold"


func _turret_think(f: Fighter) -> void:
	var target = _acquire_target(f)
	f.target = target
	if target != null and f.cooldown <= 0.0:
		_fire(f, target)


func _base_retaliate(base: Fighter) -> void:
	if base.cooldown > 0.0:
		return
	var best = null
	var best_gap := INF
	for e in entities.duplicate():
		if e.kind == "base" or not e.alive or e.side == base.side:
			continue
		var gap: float = abs(e.x - base.x) - (e.radius + base.radius)
		if gap <= base.attack_range and gap < best_gap:
			best = e
			best_gap = gap
	if best != null:
		base.cooldown = base.attack_interval
		_apply_damage(base.side, best, base.damage, 0.0, base.attack_type)


func _move(f: Fighter, delta: float, direction: float = 0.0) -> void:
	if direction == 0.0:
		direction = 1.0 if f.side == SIDE_PLAYER else -1.0
	f.x += direction * f.move_speed * delta
	var low := 50.0
	var high := float(_bounds.get("width", 1280)) - 50.0
	f.x = clamp(f.x, low, high)


func _kite_threat(self_ref: Fighter):
	## The nearest living enemy unit inside the body's declared kite radius, or null. The
	## radius is per unit row (`kite_radius` in units.json), so the trait is a data edit
	## and not a branch per unit; 0 means no kiting and every other body is unaffected.
	if self_ref.kite_radius <= 0.0:
		return null
	var threat = null
	var best_gap := INF
	for e in entities:
		if e.kind != "unit" or not e.alive or e.side == self_ref.side:
			continue
		var gap: float = abs(e.x - self_ref.x) - (e.radius + self_ref.radius)
		if gap <= self_ref.kite_radius and gap < best_gap:
			threat = e
			best_gap = gap
	return threat


func _away_from(f: Fighter, threat: Fighter) -> float:
	return -1.0 if threat.x > f.x else 1.0


func _acquire_target(self_ref: Fighter):
	var best = null
	var fallback_base = null
	var best_gap := INF
	# A body that declares a preferred target armour class (the Sun Archer hunts cloth)
	# picks the countered body among everything in reach before distance alone decides.
	# The bonus is data (`combat.target_preference_bonus`) and only has to exceed any gap
	# inside the weapon's range, so it outranks distance without outranking reach itself.
	var preference_bonus := data.balance_number("combat", "target_preference_bonus", 1000.0)
	for e in entities:
		if not e.alive or e.side == self_ref.side:
			continue
		var gap: float = abs(e.x - self_ref.x) - (e.radius + self_ref.radius)
		if gap > self_ref.attack_range:
			continue
		# A base can overlap its defenders. Only attack it when none are in reach.
		if e.kind == "base":
			fallback_base = e
			continue
		var score: float = gap
		if self_ref.preferred_target != "" and e.armor_class == self_ref.preferred_target:
			score -= preference_bonus
			# Finish wounded prey first. Distance breaks ties within each group.
			if e.health < e.max_health:
				score -= preference_bonus
		if score < best_gap:
			best = e
			best_gap = score
	return best if best != null else fallback_base


func _attack_release_fraction() -> float:
	## The share of the attack cycle at which the blow actually leaves: the swing's
	## impact frame / the shot's release frame, declared in balance.json under
	## `combat`. The attack animation lasts exactly one attack interval
	## (`_cycle_speed`), so this fraction is also the frame the player sees release.
	return clampf(data.balance_number("combat", "attack_release_fraction", 0.55), 0.1, 0.9)


func _clear_pending_attack(f: Fighter) -> void:
	f.pending_timer = -1.0
	f.pending_target = null
	f.pending_charged = false


func _fire(attacker: Fighter, target: Fighter) -> void:
	## Start an attack: cooldown and animation begin now, the hit itself lands at the
	## release frame in `_release_attack`. Cooldown still runs start-to-start over the
	## full attack interval, so DPS and pacing are unchanged - only the moment the
	## projectile/damage appears moves from frame 0 to where the pose releases it,
	## which is the desync the owner reported (damage first, shooting animation after).
	if attacker.pending_timer >= 0.0 or not attacker.alive or target == null:
		return
	attacker.cooldown = attacker.attack_interval
	var charged := attacker.charging_base_shot and target.kind == "base"
	attacker.pending_target = target
	attacker.pending_charged = charged
	# A charged follow-up was already drawn during the previous reload (the held
	# pose in `_sync_views`), so its windup is only the last part of the swing:
	# the animation starts partway through the cycle and releases 20% later.
	attacker.pending_timer = attacker.attack_interval * (0.2 if charged
		else _attack_release_fraction())
	if attacker.anim != null and attacker.kind == "unit":
		_play(attacker, "attack", true)
		var count := attacker.anim.sprite_frames.get_frame_count("attack")
		attacker.windup = attacker.pending_timer
		attacker.recovery = attacker.attack_interval - attacker.windup
		attacker.impact_frame = mini(count - 1, floori(count * _attack_release_fraction()))
		attacker.released = false
		_sync_swing(attacker)
	# A turret shows its aim frame while the pending shot winds up (`_tick_turret_frames`
	# reads the held target); the fire/recoil frames start at release, not here.


func _tick_pending_attack(f: Fighter, delta: float) -> void:
	if f.pending_timer < 0.0:
		return
	f.pending_timer -= delta
	if f.pending_timer <= 0.0:
		_release_attack(f)


func _release_attack(attacker: Fighter) -> void:
	## The release/impact frame: projectile, muzzle flash and shot sound for a ranged
	## body, damage and impact dust for a melee body, fire frame for a turret - all in
	## the same step the animation reaches its release pose.
	var target = attacker.pending_target
	var charged: bool = attacker.pending_charged
	if attacker.anim != null and attacker.kind == "unit":
		attacker.released = true
		attacker.anim.frame = attacker.impact_frame
	# Clear first: whatever happens below, this swing can only ever land once.
	_clear_pending_attack(attacker)
	if ended or not attacker.alive:
		return
	if target == null or not target.alive:
		# The target died (or was era-cleared) during the windup: the blow fizzles
		# instead of retargeting, the same rule a projectile in flight already had.
		attacker.charging_base_shot = false
		return
	if attacker.projectile:
		# Draw the follow-up during a normal reload. Releasing it consumes the charge.
		attacker.charging_base_shot = (
			attacker.base_followup_multiplier > 1.0 and target.kind == "base" and not charged
		)
		var multiplier := attacker.base_followup_multiplier if charged else 1.0
		var origin := _shot_origin(attacker)
		projectiles.append({
			"side": attacker.side,
			"x": attacker.x,
			"draw_x": origin.x,
			"origin_x": attacker.x,
			"y": origin.y,
			"target": target,
			"attacker": attacker,
			"speed": attacker.projectile_speed,
			"damage": attacker.damage * multiplier,
			"attack_type": attacker.attack_type,
			"splash": attacker.splash_radius,
			"node": _build_projectile_view(attacker),
		})
		_spawn_muzzle_flash(attacker)
		if attacker.kind == "turret":
			attacker.turret_fire = TURRET_FIRE_SECONDS
			attacker.released = true
	else:
		# A melee target that stepped out of reach during the windup is whiffed, with
		# a small tolerance so ordinary separation jitter does not eat honest blows.
		var gap: float = abs(target.x - attacker.x) - (target.radius + attacker.radius)
		var tolerance := data.balance_number("combat", "melee_release_tolerance_px", 36.0)
		if gap > attacker.attack_range + tolerance:
			return
		_apply_damage(attacker.side, target, attacker.damage, 0.0, attacker.attack_type)
		if ended:
			return
		_spawn_impact_dust(attacker, target)


func _projectile_height() -> float:
	## A shot leaves the hand at one height for every body: the lane is level, so a per-side
	## value would be a constant that lies about being a calculation.
	return _ground_y - 78.0


func _shot_origin(attacker: Fighter) -> Vector2:
	## Visual launch point only. Combat keeps the turret's legacy lane position in `x`, while
	## the projectile and muzzle leave the barrel drawn on the era's mount anchor.
	if attacker.kind == "turret":
		return Vector2(_turret_mount(attacker.side, attacker.slot).x, _shot_height(attacker))
	return Vector2(attacker.x, _shot_height(attacker))


func _shot_height(attacker: Fighter) -> float:
	## A turret stands in a slot on its base tower, so its shot starts at the barrel on that
	## slot instead of at the lane's one height. Drawing only, like the height it replaces: no
	## rule reads a shot's y, only its x.
	if attacker != null and attacker.fire_y >= 0.0:
		return attacker.fire_y
	return _projectile_height()


func _build_projectile_view(attacker: Fighter) -> Node2D:
	## A shot is drawn on its own layer, above every body, so a crowded lane can never hide
	## what is flying through it (REQ-G06). Its shape comes from game/data/visuals.json, one
	## family per weapon (REQ-K03), so an arrow, a sling stone and a plasma bolt stop looking
	## identical without a sprite per unit.
	var style := data.projectile_style(attacker.unit_id)
	var shape: Dictionary = data.projectile_shape(style)
	if shape.is_empty():
		shape = data.projectile_shape("plain")
	var length := float(shape.get("length", 24.0))
	var width := float(shape.get("width", 6.0))
	var points: Array = shape.get("outline", [[-1.0, -0.5], [1.0, 0.0], [-1.0, 0.5], [-0.6, 0.0]])
	# The delivered drawing for this weapon family, fitted to the length and width the shape
	# already declares - so the art is the silhouette, not a second thing that flies (REQ-K03).
	var shot: Texture2D = ArtLibrary.projectile_sprite(
		data.projectile_sprite(attacker.unit_id, style))
	var arrow: Node2D
	if shot != null:
		var drawn := Sprite2D.new()
		drawn.name = "Projectile.%s" % style
		drawn.texture = shot
		drawn.scale = Vector2(length / float(maxi(shot.get_width(), 1)),
			width / float(maxi(shot.get_height(), 1)))
		arrow = drawn
	else:
		var poly := Polygon2D.new()
		poly.name = "Projectile.%s" % style
		poly.polygon = _silhouette(points, length, width)
		poly.color = TeamBadge.team_colour(attacker.side).lightened(0.45)
		arrow = poly
	# Mirror the shot by facing, but keep the scale that was fitted above: replacing it would
	# draw a 2x delivery at 2x on the field, which is the opposite of the declared size the
	# data promises and the size gate measures (REQ-K03).
	var facing := 1.0 if attacker.side == SIDE_PLAYER else -1.0
	arrow.scale = Vector2(facing * absf(arrow.scale.x), arrow.scale.y)
	var glow := float(shape.get("glow", 0.0))
	if glow > 0.0:
		# The halo is a bigger, brighter copy of whatever is drawn, so it has to be built from
		# the same material. Reaching into the drawn node for a `polygon` is not a question a
		# Sprite2D can answer: it raises an error every time a glowing weapon fires.
		var halo: Node2D
		if shot != null:
			var glow_sprite := Sprite2D.new()
			glow_sprite.texture = shot
			glow_sprite.scale = Vector2(1.0 + glow, 1.0 + glow)
			glow_sprite.modulate = Color(TeamBadge.team_colour(attacker.side).lightened(0.75), 0.45)
			halo = glow_sprite
		else:
			var glow_poly := Polygon2D.new()
			glow_poly.polygon = _silhouette(points, length, width)
			glow_poly.scale = Vector2(1.0 + glow, 1.0 + glow)
			glow_poly.color = TeamBadge.team_colour(attacker.side).lightened(0.75)
			glow_poly.modulate.a = 0.45
			halo = glow_poly
		halo.name = "Glow"
		arrow.add_child(halo)
	if trail_enabled:
		# A short fading tail makes a fast shot readable at speed; it lives in world space
		# (top_level) so it stays behind the arrow as the arrow moves.
		var trail := Line2D.new()
		trail.name = "Trail"
		trail.top_level = true
		trail.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		trail.width = maxf(width * 0.55, 2.0)
		var base_colour := TeamBadge.team_colour(attacker.side).lightened(0.5)
		trail.default_color = base_colour
		var gradient := Gradient.new()
		gradient.offsets = PackedFloat32Array([0.0, 1.0])
		gradient.set_color(0, Color(base_colour.r, base_colour.g, base_colour.b, 0.0))
		gradient.set_color(1, Color(base_colour.r, base_colour.g, base_colour.b, 0.65))
		trail.gradient = gradient
		var curve := Curve.new()
		curve.add_point(Vector2(0.0, 0.15))
		curve.add_point(Vector2(1.0, 1.0))
		trail.width_curve = curve
		trail.points = PackedVector2Array()
		_projectile_layer.add_child(trail)
		arrow.set_meta("trail", trail)
	arrow.position = _shot_origin(attacker)
	_projectile_layer.add_child(arrow)
	return arrow


func _tick_projectiles(delta: float) -> void:
	var done: Array = []
	for p in projectiles:
		var target = p["target"]
		if target == null or not target.alive:
			# A projectile whose target died in flight is discarded, not retargeted: a
			# homing arrow that follows a new enemy reads as a bug.
			done.append(p)
			continue
		var direction := 1.0 if p["x"] < target.x else -1.0
		p["x"] += direction * float(p["speed"]) * delta
		if abs(target.x - float(p["x"])) <= 10.0 or direction * (p["x"] - target.x) > 0.0:
			if _audio != null:
				_audio.play("impact", 0.02)
			# Contact dust on the body the shot actually struck, in the same step as
			# the damage; structures throw their own rubble in `_apply_damage`.
			var shooter = p.get("attacker", null)
			if shooter != null and target.kind == "unit":
				_spawn_impact_dust(shooter, target, false)
			_apply_damage(int(p["side"]), target, float(p["damage"]),
				float(p["splash"]), String(p["attack_type"]))
			done.append(p)
			if ended:
				break
			continue
		if p["node"] != null:
			# The barrel can sit off the legacy combat lane. Keep that presentation
			# offset at launch, then decay it with the remaining flight distance so
			# the visible shot meets the target when the simulation hit occurs.
			var travel := absf(float(target.x) - float(p.get("origin_x", p["x"])))
			var remaining := absf(float(target.x) - float(p["x"]))
			var offset := float(p.get("draw_x", p["x"])) - float(p.get("origin_x", p["x"]))
			var drawn_x := float(p["x"]) + offset * clampf(
				remaining / maxf(travel, 0.001), 0.0, 1.0)
			p["node"].position = Vector2(drawn_x, float(p["y"]))
			var trail = p["node"].get_meta("trail", null)
			if trail != null and is_instance_valid(trail):
				# add_point/remove_point mutate the Line2D in place; reading `points` first
				# would copy the whole PackedVector2Array once per projectile per frame.
				var line := trail as Line2D
				line.add_point(Vector2(drawn_x, float(p["y"])))
				while line.get_point_count() > 10:
					line.remove_point(0)
	for p in done:
		if p["node"] != null:
			var trail = p["node"].get_meta("trail", null)
			if trail != null and is_instance_valid(trail):
				if ended:
					trail.queue_free()
				else:
					_fading_trails.append({"node": trail, "t": 0.0, "life": 0.12})
			p["node"].queue_free()
		projectiles.erase(p)


func _tick_fading_trails(delta: float) -> void:
	for entry in _fading_trails.duplicate():
		entry["t"] = float(entry["t"]) + delta
		var life := float(entry["life"])
		var node := entry.get("node", null) as Line2D
		if node != null and is_instance_valid(node):
			node.modulate.a = clampf(1.0 - float(entry["t"]) / life, 0.0, 1.0)
		if float(entry["t"]) >= life:
			if node != null and is_instance_valid(node):
				node.queue_free()
			_fading_trails.erase(entry)


func _clear_fading_trails() -> void:
	for entry in _fading_trails:
		var node = entry.get("node", null)
		if node != null and is_instance_valid(node):
			(node as Node).queue_free()
	_fading_trails.clear()


func _apply_damage(attacker_side: int, target: Fighter, amount: float,
		splash: float = 0.0, attack_type: String = "") -> void:
	if target == null or not target.alive or target.kind == "turret":
		# Mounted turrets are indestructible defensive support (owner order 2026-12-15).
		return
	# What this blow counts as against what the target's body counts as (REQ-H07). The
	# multiplier is data, and on the delivered roster it is the identity for every pair, so
	# this line is where a counter would be adopted and where it is measured from.
	var scaled: float = amount * data.attack_multiplier(attack_type, target.armor_class)
	var dealt: float = min(scaled, target.health)
	target.health -= scaled
	var xp_per_point := float(data.balance.get("economy", {}).get(
		"damage_experience_per_point", 0.5))
	if economy.has(attacker_side):
		var dealt_xp := dealt * xp_per_point * _experience_multiplier(attacker_side)
		economy[attacker_side]["experience"] = experience(attacker_side) + dealt_xp
		economy[attacker_side]["combat_experience"] = float(
			economy[attacker_side].get("combat_experience", 0.0)) + dealt_xp
		economy[attacker_side]["damage_dealt"] = float(
			economy[attacker_side]["damage_dealt"]) + dealt
	if target.kind == "unit":
		target.hurt_timer = 0.28
		if target.health > 0.0 and target.anim != null and target.anim.animation != "hit" \
				and not (target.anim.animation == "attack" and target.anim.is_playing()):
			_play(target, "hit", true)
		_fx.spawn_damage_number(target, round(dealt))
	else:
		# A building taking a hit throws its own material: the same effect family, in the
		# colour of the thing being hit (REQ-L04).
		target.hurt_timer = 0.12
		_spawn_structure_hit(target)
		var kick_strength: float = 2.0 + minf(dealt, 50.0) * 0.07 if target.kind == "base" \
			else 1.2 + minf(dealt, 40.0) * 0.05
		_kick(kick_strength)
	if splash > 0.0:
		for e in entities.duplicate():
			# The blast clears the attacker's opponents around the impact point. It never
			# hits the attacker's own line: a grenadier that damages its own units is a
			# defect, and it is also how the splash experience came to count damage that
			# was never dealt to an opponent (REQ-H01).
			if e == target or not e.alive or e.side == attacker_side or e.kind == "turret":
				continue
			if abs(e.x - target.x) <= splash + e.radius:
				# Splash is a fraction of the direct hit: it clears a clump without
				# replacing the single-target unit that is meant to do the damage.
				var secondary: float = scaled * 0.6
				# A splash that overkills credits only the health it actually removed, the
				# same rule the direct hit follows (REQ-H01).
				var secondary_dealt: float = min(secondary, e.health)
				e.health -= secondary
				if economy.has(attacker_side):
					var secondary_xp := secondary_dealt * xp_per_point \
						* _experience_multiplier(attacker_side)
					economy[attacker_side]["experience"] = experience(attacker_side) + secondary_xp
					economy[attacker_side]["combat_experience"] = float(
						economy[attacker_side].get("combat_experience", 0.0)) + secondary_xp
				if e.health <= 0.0:
					_kill(e, attacker_side)
					if ended:
						return
	if target.health <= 0.0:
		_kill(target, attacker_side)


func _kill(target: Fighter, killer_side: int) -> void:
	if not target.alive:
		return
	target.alive = false
	_clear_pending_attack(target)
	target.health = 0.0
	if target.kind == "base":
		if _audio != null:
			_audio.play("basedeath", 0.0)
		_end_match(killer_side)
		return
	if economy.has(killer_side):
		var bounty: float = float(target.bounty) * float(
			data.balance.get("economy", {}).get("kill_bounty_multiplier", 1.0))
		var cap := float(data.balance.get("economy", {}).get("supply_cap", 900))
		economy[killer_side]["supplies"] = min(cap, supplies(killer_side) + bounty)
		var fraction := float(data.balance.get("economy", {}).get(
			"kill_experience_fraction", 0.6))
		var kill_xp: float = float(target.bounty) * fraction \
			* _experience_multiplier(killer_side)
		economy[killer_side]["experience"] = experience(killer_side) + kill_xp
		economy[killer_side]["combat_experience"] = float(
			economy[killer_side].get("combat_experience", 0.0)) + kill_xp
		economy[killer_side]["kills"] = int(economy[killer_side]["kills"]) + 1
		if killer_side == SIDE_PLAYER:
			_fx.spawn_reward_popup(target, bounty, kill_xp)
		if bounty > 0.0 and _audio != null:
			# The bounty lands in the bank on this frame, so the sound of supplies being
			# collected is played where they are collected - quietly, on the UI trim the pack
			# asks for, and under the pack's own cooldown so a wipe does not stack ten of them.
			_audio.play("collect")
	if economy.has(target.side):
		economy[target.side]["units_lost"] = int(economy[target.side]["units_lost"]) + 1
	if target.kind == "unit":
		_play(target, "death", true)
		_spawn_death_debris(target)
		_kick(0.9)
		target.death_timer = 0.0
	else:
		# A turret has no death cycle to play out, so it leaves the field at once - and it
		# leaves the entity list with it, which is what frees its slot (REQ-H01).
		if _audio != null:
			_audio.play("collapse")
		_remove(target)


func _end_match(winner_side: int) -> void:
	_finalize_match("victory" if winner_side == SIDE_PLAYER else "defeat", "base_fell")


func _finalize_match(outcome: String, cause: String) -> void:
	if ended:
		return
	ended = true
	result = outcome
	if _match_ended_at < 0.0:
		_match_ended_at = match_time
	# The clock stops here, so an effect still counting down would hang over a frozen field
	# for the rest of the session. Nothing outlives the match it belongs to (REQ-I02).
	_fx.clear()
	_clear_pending_specials()
	_clear_fading_trails()
	if _audio != null:
		_audio.finish_music(result)
	_run_log_match_end(cause)
	match_ended.emit(result)


func _check_end() -> void:
	if ended:
		return
	for side in SIDES:
		var base: Fighter = bases.get(side, null)
		if base != null and base.health <= 0.0:
			_end_match(SIDE_ENEMY if side == SIDE_PLAYER else SIDE_PLAYER)
			return
	var limit := float(data.balance.get("match", {}).get("time_limit_seconds", 600))
	if match_time >= limit:
		# Time limit: the side with the healthier base wins; equal fractions are a draw.
		var player_fraction: float = bases[SIDE_PLAYER].health / bases[SIDE_PLAYER].max_health
		var enemy_fraction: float = bases[SIDE_ENEMY].health / bases[SIDE_ENEMY].max_health
		var outcome := "draw"
		if abs(player_fraction - enemy_fraction) >= 0.02:
			outcome = "victory" if player_fraction > enemy_fraction else "defeat"
		_finalize_match(outcome, "time_limit")


func _separate() -> void:
	## Units that stop at the same range would otherwise stand inside each other. This is
	## a cheap n^2 pass over at most a few dozen bodies, and it is enough (D49).
	for side in SIDES:
		var list := units_of(side)
		for i in range(list.size()):
			for j in range(i + 1, list.size()):
				var a: Fighter = list[i]
				var b: Fighter = list[j]
				var overlap: float = (a.radius + b.radius) - abs(a.x - b.x)
				if overlap <= 0.0 or not (a.alive and b.alive):
					continue
				var push := overlap * 0.5
				if a.x <= b.x:
					a.x -= push
					b.x += push
				else:
					a.x += push
					b.x -= push


# --- spawning --------------------------------------------------------------------------

func _spawn_unit(side: int, unit_id: String) -> void:
	var row := data.unit(unit_id)
	var f := Fighter.new()
	f.kind = "unit"
	f.unit_id = unit_id
	f.side = side
	f.uid = _next_uid
	_next_uid += 1
	f.x = float(_bounds.get("player_spawn_x" if side == SIDE_PLAYER else "enemy_spawn_x", 150))
	f.radius = float(_bounds.get("unit_radius", 34))
	f.max_health = float(row.get("health", 100))
	f.health = f.max_health
	f.damage = float(row.get("damage", 10))
	f.attack_range = float(row.get("attack_range", 6))
	f.attack_interval = float(row.get("attack_interval", 1.2))
	f.move_speed = float(row.get("move_speed", 50))
	f.stride_length = float(row.get("stride_length",
		data.balance_number("animation", "walk_stride_length", 64.0)))
	f.heavy_steps = bool(row.get("heavy_steps", false))
	f.footstep_x = f.x
	f.projectile = bool(row.get("projectile", false))
	f.projectile_speed = float(row.get("projectile_speed", 400))
	f.splash_radius = float(row.get("splash_radius", 0))
	f.attack_type = String(row.get("attack_type", ""))
	f.armor_class = String(row.get("armor_class", ""))
	f.preferred_target = String(row.get("preferred_target", ""))
	f.kite_radius = float(row.get("kite_radius", 0.0))
	f.base_followup_multiplier = float(row.get("base_followup_multiplier", 1.0))
	f.bounty = float(row.get("bounty", 0))
	f.movable = true
	f.state = "advance"
	entities.append(f)
	_build_unit_view(f)
	if _run_log_enabled:
		_run_log_event("unit_spawn", {
			"side": _run_log_side_name(side), "unit_id": unit_id, "uid": f.uid,
		})


func spawn_unit_at(side: int, unit_id: String, x: float) -> Fighter:
	## Place a unit at an exact position. Used by the verification suites to make a combat
	## scenario deterministic instead of waiting for two units to walk into each other.
	_spawn_unit(side, unit_id)
	var f: Fighter = entities[entities.size() - 1]
	f.x = x
	f.footstep_x = x
	if f.node != null:
		f.node.position = Vector2(f.x, _ground_y - _unit_height)
		_assign_unit_depth(f)
	return f


func force_damage(target: Fighter, amount: float, attacker_side: int = -1) -> void:
	## Damage with no attacker by default: the verification suites use it to bring a base
	## or a unit to a chosen health without simulating twenty seconds of combat first.
	## Passing a side makes the kill credit that side, which is how a victory or a defeat
	## is provoked deterministically.
	_apply_damage(attacker_side, target, amount)


func _spawn_turret(side: int, row: Dictionary) -> void:
	var f := Fighter.new()
	f.kind = "turret"
	f.unit_id = String(row.get("id", ""))
	f.side = side
	f.uid = _next_uid
	_next_uid += 1
	var slot := _free_turret_slot(side)
	f.slot = slot
	# Art anchors move the drawing, not the combat model: reach and target selection keep the
	# original lane offsets so issue #241 cannot change a single damage or range outcome.
	f.x = _turret_combat_x(side, slot)
	f.radius = float(_bounds.get("turret_radius", 30))
	f.max_health = float(row.get("health", 200))
	f.health = f.max_health
	f.damage = float(row.get("damage", 10))
	# Age-of-War-1 turret reach (owner order 2026-12-14): the declared ranges
	# (125-262) barely covered the base front on a 2560 lane, so balance.json
	# multiplies them (x4 = 500-1048). The cap keeps even a future larger
	# multiplier from letting a home turret shell the enemy base: range may
	# reach up to, never into, the enemy base's gap from this mount.
	var range_multiplier := maxf(
		data.balance_number("combat", "turret_range_multiplier", 1.0), 0.0)
	var enemy_base_x := float(_bounds.get(
		"enemy_base_x" if side == SIDE_PLAYER else "player_base_x", 2440))
	var base_gap_cap: float = abs(enemy_base_x - f.x) \
		- (float(_bounds.get("base_radius", 70)) + f.radius) - 1.0
	f.attack_range = minf(float(row.get("attack_range", 160)) * range_multiplier,
		maxf(base_gap_cap, 0.0))
	f.attack_interval = float(row.get("attack_interval", 1.5))
	f.projectile = true
	f.projectile_speed = float(row.get("projectile_speed", 420))
	f.attack_type = String(row.get("attack_type", ""))
	f.armor_class = String(row.get("armor_class", ""))
	f.bounty = float(row.get("cost", 70)) * 0.4
	f.movable = false
	entities.append(f)
	_build_turret_view(f)


func _remove(f: Fighter) -> void:
	_clear_pending_attack(f)
	if f.node != null:
		f.node.queue_free()
		f.node = null
	_footstep_at.erase(f.uid)
	_smoke_at.erase("turret%d" % f.uid)
	entities.erase(f)


# --- AI --------------------------------------------------------------------------------

func _tick_ai(delta: float) -> void:
	var interval := float(data.balance.get("ai", {}).get("think_interval_seconds", 0.75))
	for side in SIDES:
		if not bool(ai_controlled.get(side, false)):
			continue
		_ai_timer[side] = float(_ai_timer[side]) - delta
		if float(_ai_timer[side]) > 0.0:
			continue
		_ai_timer[side] = interval
		_ai_decide(side)
		if ended:
			return


func _resolve_difficulty(requested: String) -> void:
	## Pick the tier this match runs at: the caller's choice, then the menu's last choice, then
	## the data's default. An id the data does not declare falls back to the default rather than
	## silently behaving like tier one, because "a tier you cannot see" is the bug this avoids.
	var wanted := requested
	if wanted == "":
		wanted = selected_difficulty
	if data.difficulty_tier(wanted).is_empty():
		wanted = data.difficulty_default()
	difficulty_id = wanted



func _income_multiplier(side: int) -> float:
	## The tier's `income_scale`, for a side the tier is playing. A side driven by a script or by
	## the player gets 1.0: the ladder is a handicap on the opponent, not on the person using it,
	## and a recorded match with no AI in it must not move because a tier was retuned.
	if not bool(ai_controlled.get(side, false)):
		return 1.0
	return float(difficulty().get("income_scale", 1.0))


func difficulty() -> Dictionary:
	## The tier in force, as data. The HUD reads its name; a suite reads its numbers.
	return data.difficulty_tier(difficulty_id)


func _ai_cfg() -> Dictionary:
	## The tier's own numbers over the shared `ai` defaults. A missing key means the shared
	## number is still right, so a new tier does not have to restate all of them.
	var cfg: Dictionary = (data.balance.get("ai", {}) as Dictionary).duplicate()
	for key in difficulty():
		cfg[key] = difficulty()[key]
	return cfg


func _ai_pressure(side: int) -> int:
	## How many enemy bodies are inside this side's own half of the lane: the signal the
	## defensive branch reads. It is a count of what is on the field, not a hidden roll.
	var foe := SIDE_ENEMY if side == SIDE_PLAYER else SIDE_PLAYER
	var own_x := float(_bounds.get("player_base_x" if side == SIDE_PLAYER else "enemy_base_x", 92))
	var threat := 0
	for f in entities:
		if f.side != foe or not f.alive or f.kind == "base":
			continue
		if absf(f.x - own_x) < lane_width() * 0.35:
			threat += 1
	return threat


func _ai_cluster(side: int, radius: float) -> int:
	## The largest number of enemy bodies within `radius` of one another. An era special is
	## worth its cooldown and its supplies when it lands on a group, so that is what the policy
	## waits for instead of firing at the first body it can see.
	var foe := SIDE_ENEMY if side == SIDE_PLAYER else SIDE_PLAYER
	var xs: Array = []
	for f in entities:
		if f.side != foe or not f.alive or f.kind == "base":
			continue
		xs.append(f.x)
	var best := 0
	for a in xs:
		var group := 0
		for b in xs:
			if absf(float(a) - float(b)) <= radius:
				group += 1
		best = maxi(best, group)
	return best


func _ai_wants_special(side: int, cfg: Dictionary) -> bool:
	var policy := String(cfg.get("special_policy", "never"))
	if policy == "never":
		return false
	if not bool(can_use_special(side)["ok"]):
		return false
	if policy == "ready":
		return true
	# `clustered`: two bodies, one of them inside the ability's own radius. Never on an empty
	# lane - an ability fired at nothing is a cooldown thrown away.
	var radius := float(special_of(side).get("radius", 150.0))
	return _ai_cluster(side, radius) >= 2


func _ai_special_pending(side: int, cfg: Dictionary) -> bool:
	## A clustered special is worth firing but not yet affordable (issue #170 follow-up):
	## the cluster is there and the charge is ready, only the bank is short. The policy
	## then holds its spending for the few seconds the bank needs, instead of training
	## the shortage away think after think and never firing at all - which is what an
	## era-clear field (dearer units, wiped clusters) did to the top tiers.
	if String(cfg.get("special_policy", "never")) != "clustered":
		return false
	var row := special_of(side)
	if row.is_empty():
		return false
	if float(economy.get(side, {}).get("special_cooldown", 0.0)) > 0.0:
		return false
	if supplies(side) >= float(row.get("cost", 0.0)):
		return false
	# The holding window is twice the strike radius: with dearer eras the lane is sparser
	# than the dense cheap-unit lanes this policy was tuned on, so "a fight is forming"
	# has to be read wider than the strike itself. Firing still requires a true cluster
	# inside the radius (_ai_wants_special), so nothing is wasted on an empty lane.
	var radius := float(row.get("radius", 150.0)) * 2.0
	return _ai_cluster(side, radius) >= 2


func _ai_role_counts(side: int) -> Dictionary:
	## How many living bodies this side already stands on, per role, plus the same for the enemy.
	## The composition term needs both: what it has and what it is being asked to answer.
	var counts := {"own": {}, "foe": {}}
	for f in entities:
		if not f.alive or f.kind != "unit":
			continue
		var bucket: Dictionary = counts["own"] if f.side == side else counts["foe"]
		var role := data.unit_role(f.unit_id)
		bucket[role] = int(bucket.get(role, 0)) + 1
	return counts


func _ai_unit_score(side: int, unit_id: String) -> float:
	## How well this unit answers the enemy's composition, read through the combat matrix and
	## not through a hard-coded role list (REQ-G03, REQ-H07). Two halves: what this unit's attack
	## type does to the armour the enemy actually fields, and how little the enemy's attack types
	## do to this unit's armour. A composition of one role has an answer, and finding that answer
	## is the whole point of tiers four and five.
	var foe := SIDE_ENEMY if side == SIDE_PLAYER else SIDE_PLAYER
	var row := data.unit(unit_id)
	var attack := String(row.get("attack_type", ""))
	var armor := String(row.get("armor_class", ""))
	var offence := 0.0
	var defence := 0.0
	var seen := 0
	for f in entities:
		if f.side != foe or not f.alive or f.kind != "unit":
			continue
		var foe_row := data.unit(f.unit_id)
		offence += data.attack_multiplier(attack, String(foe_row.get("armor_class", "")))
		var incoming := data.attack_multiplier(String(foe_row.get("attack_type", "")), armor)
		defence += 1.0 / maxf(incoming, 0.01)
		seen += 1
	if seen == 0:
		return 1.0
	var score := (offence / float(seen)) * 0.55 + (defence / float(seen)) * 0.25
	# The third half is depth. A wall of bodies with nothing behind it trades badly against a
	# line that has something behind it, which is the rule the HUD states and the simulation
	# obeys (ranged fire over the front line). So a counter-aware tier keeps at least one
	# shooting unit for every two bodies, and answers a one-role player with the role that
	# reaches it.
	var counts := _ai_role_counts(side)
	var own: Dictionary = counts["own"]
	var their: Dictionary = counts["foe"]
	var role := data.unit_role(unit_id)
	var ranged_own := int(own.get("ranged", 0)) + int(own.get("siege", 0))
	# A skirmisher fights at contact reach like a melee body, so it counts as front pressure
	# on both sides: here in `front_own`, and in `foe_melee` below, so a mostly-skirmisher
	# enemy still triggers the body-heavy counter branch instead of no branch at all.
	var front_own := int(own.get("melee", 0)) + int(own.get("skirmisher", 0))
	if (role == "ranged" or role == "siege") and ranged_own * 2 <= front_own:
		score += 0.30
	var foe_total := 0
	for key in their:
		foe_total += int(their[key])
	if foe_total > 0:
		var foe_melee := int(their.get("melee", 0)) + int(their.get("skirmisher", 0))
		var foe_shooting := int(their.get("ranged", 0)) + int(their.get("siege", 0))
		if foe_melee * 5 >= foe_total * 4:
			# A player who only pushes bodies is answered from behind the front line, where a
			# melee unit cannot reach it.
			if role == "ranged" or role == "siege":
				score += 0.25
		elif foe_shooting * 5 >= foe_total * 4:
			# A player who only shoots is answered by bodies that arrive. A skirmisher is the
			# cheapest, fastest such body and its attack type counters the armour shooters
			# wear, so it earns the larger bonus - it still has to walk into contact reach.
			if role == "melee":
				score += 0.25
			elif role == "skirmisher":
				score += 0.35
	return score


func _ai_decide(side: int) -> void:
	## One policy, four priorities, no cheating: the AI calls exactly the same train / advance /
	## turret / special calls the player does (D52), so the balance file tunes both sides at once.
	## What the difficulty tier changes is the *policy* - how patient it is, what it trains, when
	## it advances, when it spends an ability - never a unit's numbers. A tier that multiplied a
	## unit's health would be a slider; this is an opponent.
	##
	## Since the era advance is bought with experience and no gold
	## (docs/factory/BETA_DECISIONS.md), the policy no longer saves for it: a bank held back is
	## a lane that was not defended, and saving would buy nothing the experience gate does not
	## already gate. What the tier still decides is how small the army may be when it climbs.
	if ended:
		return
	var cfg := _ai_cfg()
	# Two identical policies meeting in the middle would freeze the lane: every unit dies in
	# the same place at the same time and the match runs to the draw. A seeded hesitation
	# breaks the symmetry without giving either side an advantage on average.
	if _rng.randf() < float(cfg.get("hesitation_chance", 0.0)):
		return

	var army := units_of(side).size()
	var min_army := int(cfg.get("min_army_before_era_up", 3))
	# A side whose own half is being pushed does not climb a rung. The advance delivers nothing
	# for the twenty seconds it takes to arrive, which is exactly the window a push needs. This
	# is the mistake the probe caught the AI making.
	var threatened := _ai_pressure(side) >= 2

	# 1. The era special, when this tier fires one and the moment is worth it. Before the
	#    advance, because a special that is ready is strength already paid for.
	if _ai_wants_special(side, cfg):
		use_special(side)
		return
	# 1b. A clustered special whose cluster is already here but whose cost is not yet
	# banked: hold spend (advance included - it would clear the cluster) until the bank
	# covers it. _ai_special_pending() states the exact conditions.
	if _ai_special_pending(side, cfg):
		return

	# 2. Era advance, as soon as the experience is there and there is an army to survive the
	#    delay. The tier decides how small that army may be and how far it may run ahead of
	#    the player. Without a lead cap, a rich top-tier AI races to the final era, repeatedly
	#    clears its own army and loses to a cheap one-era spammer.
	var foe := SIDE_ENEMY if side == SIDE_PLAYER else SIDE_PLAYER
	var max_era_lead := int(cfg.get("max_era_lead", data.era_count()))
	if era_index(side) - era_index(foe) < max_era_lead and not threatened:
		if bool(can_advance_era(side)["ok"]) and army >= min_army:
			advance_era(side)
			return

	# 3. Turrets. Two triggers: the match has warmed up (the shared rule), or this side's own
	#    half of the lane is being pushed and this tier defends - which is the placement decision
	#    a hard AI makes and a passive one does not.
	var turret_timer := float(cfg.get("turret_after_seconds", 120.0))
	var defensive_timer := float(cfg.get("defensive_turret_seconds", 9999.0))
	var wants_turret := match_time > turret_timer
	if not wants_turret and _ai_pressure(side) >= 2:
		wants_turret = match_time > defensive_timer
	if wants_turret:
		var max_turrets := int(cfg.get("max_turrets", 2))
		if turrets_of(side).size() < max_turrets and can_buy_turret(side)["ok"]:
			if supplies(side) >= float(turret_row(side).get("cost", 0)) * 1.6:
				buy_turret(side)
				return

	# 4. Train. A counter-aware tier scores every affordable unit against the enemy's own
	#    composition; the others take the most expensive one it can afford, which is a legible
	#    "best I can do right now" and the behaviour the earlier tiers keep.
	var counter_aware := bool(cfg.get("counter_aware", false))
	var best_id := ""
	var best_score := -1.0
	for unit_id in data.roster(era_index(side)):
		var row := data.unit(unit_id)
		if supplies(side) < float(row.get("cost", 0)):
			continue
		if not bool(can_train(side, unit_id)["ok"]):
			continue
		if not counter_aware:
			var cost := float(row.get("cost", 0))
			if cost > best_score:
				best_score = cost
				best_id = String(unit_id)
			continue
		var score := _ai_unit_score(side, String(unit_id))
		# Affordability is a tie-break, not a goal: among answers that score the same, the
		# dearest one is the one still standing in ten seconds. The weight is deliberately
		# tiny so it can never outvote a counter.
		score += float(row.get("cost", 0)) * 0.0001
		if score > best_score:
			best_score = score
			best_id = String(unit_id)
	if best_id != "":
		train_unit(side, best_id)


# --- views -----------------------------------------------------------------------------

func _placeholder_texture(side: int) -> Texture2D:
	var colour := TeamBadge.team_colour(side)
	var image := Image.create(56, 96, false, Image.FORMAT_RGBA8)
	image.fill(Color(0, 0, 0, 0))
	image.fill_rect(Rect2i(6, 10, 44, 84), colour.darkened(0.15))
	image.fill_rect(Rect2i(14, 0, 28, 22), colour.lightened(0.25))
	var outline := Color(0.05, 0.05, 0.07)
	image.fill_rect(Rect2i(4, 8, 48, 2), outline)
	image.fill_rect(Rect2i(4, 8, 2, 86), outline)
	image.fill_rect(Rect2i(50, 8, 2, 86), outline)
	TeamBadge.paint(image, side, Vector2i(28, 52), 7)
	return ImageTexture.create_from_image(image)


func _sheet_for(unit_id: String) -> String:
	## The delivered sheet a unit draws with. `art` in units.json is a declared placeholder
	## until era-specific art exists; without it a unit draws itself.
	var alias := String(data.unit(unit_id).get("art", ""))
	return alias if alias != "" else unit_id


func _cell_geometry(unit_id: String, side: int) -> Dictionary:
	## `cell` is the frame the unit is drawn in, `ground` is the row its feet stand on counted
	## from the top of that frame - `ground == cell.y` means the feet are on the last row, which
	## is what the delivered 256 px sheets do. Measured from the idle frame and cached, because
	## the numbers decide the sprite's scale and its place, not its pixels.
	var key := "%s|%d" % [unit_id, side]
	if _cell_cache.has(key):
		return _cell_cache[key]
	var geometry := {"cell": Vector2(256.0, 256.0), "ground": 256.0}
	var frame: Texture2D = frames_for(unit_id, side).get_frame_texture("idle", 0)
	if frame != null:
		var image := frame.get_image()
		if image != null and image.get_width() > 0 and image.get_height() > 0:
			geometry = {
				"cell": Vector2(float(image.get_width()), float(image.get_height())),
				"ground": float(_lowest_drawn_row(image) + 1),
			}
	_cell_cache[key] = geometry
	return geometry


func _lowest_drawn_row(image: Image) -> int:
	## The last row of the frame that has ink on it. Read bottom-up so an idle pose that stands
	## on its ground line costs one row of the cell, not the whole cell.
	for y in range(image.get_height() - 1, -1, -1):
		for x in range(image.get_width()):
			if image.get_pixel(x, y).a > 0.12:
				return y
	return image.get_height() - 1


func frames_for(unit_id: String, side: int) -> SpriteFrames:
	var key := "%s|%d" % [unit_id, side]
	if _frames_cache.has(key):
		return _frames_cache[key]
	var frames := SpriteFrames.new()
	if frames.has_animation("default"):
		frames.remove_animation("default")
	var team := TeamBadge.team_name(side)
	var base_fps := data.animation_fps()
	for cycle in CYCLES:
		frames.add_animation(cycle)
		frames.set_animation_loop(cycle, cycle in ["idle", "walk"])
		var info := data.cycle_info(unit_id, cycle)
		var count := int(info.get("frames", 0))
		var added := 0
		for i in range(count):
			# The sheet a unit draws with, which is not always a sheet named after it: a
			# prototype-era unit borrows a delivered one until its own art ships (M4), and
			# the borrowing is declared in units.json rather than guessed here.
			var path := "res://assets/units/%s/%s/%s/%s_%02d.png" % [
				_sheet_for(unit_id), cycle, team, cycle, i]
			if not ResourceLoader.exists(path):
				continue
			var texture := load(path)
			if texture == null:
				continue
			frames.add_frame(cycle, texture)
			added += 1
		if added == 0:
			# Missing art is not a crash: it is a placeholder and the match continues
			# (REQ-C03, D51).
			frames.add_frame(cycle, _placeholder_texture(side))
			added = 1
		frames.set_animation_speed(cycle, _cycle_speed(unit_id, cycle, added, base_fps))
	_frames_cache[key] = frames
	return frames


func _cycle_speed(unit_id: String, cycle: String, frame_count: int, base_fps: float) -> float:
	## How fast one frame of `cycle` is played.
	##
	## REQ-G05: the attack cycle lasts exactly one attack interval, so the swing a player
	## sees ends at the moment the unit may strike again. 5 frames at the manifest's play
	## speed were 0.36 s against intervals of 0.8 s to 2.4 s, which left a unit standing
	## still through most of its own cooldown. The other cycles keep their speed from the
	## data, because nothing about their timing is tied to a rule.
	if cycle == "attack":
		var interval := float(data.unit(unit_id).get("attack_interval", 0.0))
		if interval > 0.0 and frame_count > 0:
			return float(frame_count) / interval
	elif cycle == "walk":
		var row := data.unit(unit_id)
		var speed := float(row.get("move_speed", 0.0))
		var stride := float(row.get("stride_length",
			data.balance_number("animation", "walk_stride_length", 64.0)))
		if speed > 0.0 and stride > 0.0 and frame_count > 0:
			return float(frame_count) * speed / stride
	var scale := data.balance_number("animation", "%s_speed_scale" % cycle, 1.0)
	return max(base_fps * scale, 0.001)


## Which way a unit's delivered sheet faces, per unit, from units.json (`faces`).
##
## This is data and not a constant, for one measured reason. The delivered sheets are side
## views in which the body, the weapon and the gear each lean a different way: across the 12
## units the upper-body centroid sits left of the body axis for 8 of them and right for 4, and
## the head silhouette disagrees again, because a club held behind the hip drags the centroid
## one way and a spear held forward drags it the other. No single geometric measure survives
## that mixed vocabulary - which is how a whole army came to moonwalk while a green test said
## the facing was correct.
##
## What the sheets do agree on is which way the FACE points: all 12 were drawn looking right,
## which the delivered frames show plainly (reports/screenshots/facing_reference.png). That is
## recorded per unit in `units.json`, and every frame the game draws derives its mirror from
## it. A unit re-delivered looking the other way is re-declared in one JSON field.
const CANONICAL_FACING := "right"

## How long a mounted turret's sheet shows the shot and then the recoil, in real seconds. The
## four frames are idle, aim, fire, recoil; the shot reads as a flash and the rest of the hold
## as the weapon coming back up, so the mount is never a still picture while it fights. It is a
## display term like the frame blend below: no rule reads it.
const TURRET_FIRE_SECONDS := 0.24


func source_faces(unit_id: String = "") -> String:
	## The declared handing of one unit's sheets, so a test can hold the pixels against it.
	if unit_id != "":
		var row := String(data.unit(unit_id).get("faces", ""))
		if row == "left" or row == "right":
			return row
	return CANONICAL_FACING


func flip_for(side: int, unit_id: String = "") -> bool:
	## Whether a side's sprite must be mirrored to look the way it walks: the player holds the
	## left end and advances right, the enemy the reverse, and the mirror is the difference
	## between the direction the drawing looks and the direction the body walks.
	var want_right := side == SIDE_PLAYER
	var source_right := source_faces(unit_id) == "right"
	return want_right != source_right


func _build_unit_view(f: Fighter) -> void:
	var node := Node2D.new()
	node.name = "Unit%d" % f.uid
	var shadow := _contact_shadow(f)
	node.add_child(shadow)
	f.shadow = shadow
	var anim := AnimatedSprite2D.new()
	anim.name = "Anim"
	anim.centered = false
	anim.sprite_frames = frames_for(f.unit_id, f.side)
	# The cell decides the scale and the seat. A 256 px delivery fills its cell, so this is the
	# `_unit_height / 256` it always was; a 64 px pixel cell is scaled up whole and its feet are
	# put on the ground line, not on the bottom of a cell it does not fill.
	var geometry := _cell_geometry(f.unit_id, f.side)
	var cell: Vector2 = geometry["cell"]
	var factor: float = _unit_height / maxf(cell.y, 1.0)
	anim.scale = Vector2(factor, factor)
	anim.flip_h = flip_for(f.side, f.unit_id)
	anim.position = Vector2(-cell.x * factor * 0.5, _unit_height - float(geometry["ground"]) * factor)
	node.add_child(anim)
	# A slim bar above the head, not over the body, and hidden until the unit is wounded.
	f.health_fill = _add_health_bar(node, f, -16.0, 46.0, true)
	node.position = Vector2(f.x, _ground_y - _unit_height)
	node.z_index = _lane_z(f.x)
	_unit_layer.add_child(node)
	f.node = node
	f.anim = anim
	f.sprite_anchor = anim.position
	node.modulate.a = 1.0 if reduced_motion else 0.0
	anim.play("walk")


func _silhouette(points: Array, width: float, height: float) -> PackedVector2Array:
	## A normalised outline from game/data/visuals.json, scaled to the structure. The shape is
	## art: the hit box stays the radius in balance.json, so a silhouette can change without
	## changing a single rule (REQ-K01, REQ-K02).
	var out := PackedVector2Array()
	for point in points:
		out.append(Vector2(float(point[0]) * width * 0.5, float(point[1]) * height))
	return out


func _era_visual_for(side: int) -> Dictionary:
	return data.visuals_for_era(era_index(side))


func _era_visual_for_era(era: String) -> Dictionary:
	## The visuals row of an era named by id, for callers that hold the id rather than a side.
	for index in range(data.era_count()):
		if String(data.era(index).get("id", "")) == era:
			return data.visuals_for_era(index)
	return {}


func _damage_state(fraction: float) -> String:
	## Drawing only, from the declared thresholds: a base that has lost two thirds of its health
	## has to look like it (REQ-K02).
	var state := "sound"
	var tightest := 2.0
	for row in (data.visuals.get("damage_states", {}).get("thresholds", []) as Array):
		var below := float((row as Dictionary).get("below", 0.0))
		if fraction <= below and below < tightest:
			tightest = below
			state = String((row as Dictionary).get("state", "sound"))
	return state


func _add_turret_mount_plate(node: Node2D, side: int, draw_width: float) -> void:
	## A deliberate high-contrast sill separates each mounted module from detailed base art.
	var plate := Polygon2D.new()
	plate.name = "MountPlate"
	var half := minf(draw_width * 0.42, 38.0)
	plate.polygon = PackedVector2Array([Vector2(-half, 0), Vector2(half, 0),
		Vector2(half, -6), Vector2(-half, -6)])
	plate.color = Color(0.04, 0.05, 0.07)
	node.add_child(plate)
	var accent := Polygon2D.new()
	accent.name = "MountAccent"
	accent.polygon = PackedVector2Array([Vector2(-half + 3, -3), Vector2(half - 3, -3),
		Vector2(half - 3, -5), Vector2(-half + 3, -5)])
	accent.color = TeamBadge.team_colour(side).lightened(0.35)
	node.add_child(accent)


func _add_turret_module_outline(node: Node2D, side: int) -> void:
	## A team-coloured outline keeps the transparent module legible without hiding the base.
	var art := node.get_node_or_null("Art") as Sprite2D
	if art == null or art.texture == null:
		return
	var frame := _art_frame_size(art) * art.scale
	var outline := Line2D.new()
	outline.name = "ModuleOutline"
	var half := frame.x * 0.5 + 3.0
	var top := -frame.y - 3.0
	outline.points = PackedVector2Array([Vector2(-half, 0), Vector2(half, 0),
		Vector2(half, top), Vector2(-half, top), Vector2(-half, 0)])
	outline.width = 3.0
	outline.default_color = TeamBadge.team_colour(side).darkened(0.62)
	outline.antialiased = false
	node.add_child(outline)
	node.move_child(outline, art.get_index())


func _turret_draw_fit(side: int, unit_id: String) -> float:
	var era := data.era(era_index(side))
	var fit := float(era.get("turret_scale", 0.9))
	if String(data.structures.get(unit_id, {}).get("variant", "")) == "heavy":
		fit *= float(era.get("turret_heavy_scale", 1.05)) / fit
	return fit


func _build_turret_view(f: Fighter) -> void:
	var node := Node2D.new()
	node.name = "Turret%d" % f.uid
	var era_visual: Dictionary = _era_visual_for(f.side)
	var profile: Dictionary = era_visual.get("turret", {})
	var height := float(profile.get("height", 96.0))
	var width := float(profile.get("width", 64.0))
	var outline: Array = profile.get("outline", [[-0.5, 0.0], [0.0, -1.0], [0.5, 0.0]])
	var body := Polygon2D.new()
	body.name = "Body"
	body.polygon = _silhouette(outline, width, height)
	body.color = TeamBadge.team_colour(f.side).darkened(0.30)
	node.add_child(body)
	f.body_poly = body
	if profile.has("detail"):
		var detail := Polygon2D.new()
		detail.name = "Detail"
		detail.polygon = _silhouette(profile["detail"], width, height)
		detail.color = TeamBadge.team_colour(f.side)
		node.add_child(detail)
	# A readable mounted module, with the late-era heavy ("mega") choices visibly larger.
	# These are presentation shares of the era footprint; combat statistics stay in structures.
	var era := data.era(era_index(f.side))
	var fit := _turret_draw_fit(f.side, f.unit_id)
	# The era is exposed on the node so a test can read which shape was drawn without a pixel.
	node.set_meta("era_visual", String(profile.get("name", "")))
	node.set_meta("damage", "sound")
	_add_turret_mount_plate(node, f.side, float(era.get("turret_draw_width", width)))
	var art_added := _add_structure_art(node, "turret", f.side, height, width, fit)
	if not art_added:
		TeamBadge.add_fallback(node, f.side, height * fit, width * fit)
	node.set_meta("art", art_added)
	_add_turret_module_outline(node, f.side)
	f.art_sprite = node.get_node_or_null("Art") as Sprite2D
	node.modulate.a = 1.0 if reduced_motion else 0.0
	if f.art_sprite != null:
		f.turret_previous = f.art_sprite.duplicate() as Sprite2D
		f.turret_previous.name = "PreviousPose"
		f.turret_previous.hide()
		node.add_child(f.turret_previous)
	var drawn_height := _structure_drawn_height(node, height * fit)
	var mount := _turret_mount(f.side, f.slot)
	# The shot leaves the barrel on the slot, not the lane: a projectile that starts at the
	# ground under a turret standing four metres up reads as a shot from nowhere.
	f.fire_y = mount.y - drawn_height * 0.62
	node.set_meta("drawn_height", drawn_height)
	# A turret's bar is hidden while the mount is untouched: three bars stacked over three
	# slots read as a panel over the tower, and the base's own bar already carries the fight
	# (the same rule a unit's bar follows). A damaged mount shows it.
	f.health_fill = _add_health_bar(node, f, -drawn_height - 12.0, 44.0, true)
	var highlight := Line2D.new()
	highlight.name = "SellHighlight"
	var drawn_width := width * fit
	if f.art_sprite != null:
		drawn_width = _art_frame_size(f.art_sprite).x * absf(f.art_sprite.scale.x)
	var left := -drawn_width * 0.5 - 5.0
	var right := drawn_width * 0.5 + 5.0
	var top := -drawn_height - 5.0
	highlight.points = PackedVector2Array([Vector2(left, 0.0), Vector2(left, top),
		Vector2(right, top), Vector2(right, 0.0)])
	highlight.width = 3.0
	highlight.default_color = Color(1.0, 0.82, 0.32)
	highlight.antialiased = false
	highlight.visible = false
	node.add_child(highlight)
	f.sell_highlight = highlight
	node.position = mount
	node.z_index = _lane_z(f.x)
	_unit_layer.add_child(node)
	f.node = node


func _build_base_view(base: Fighter) -> void:
	var node := Node2D.new()
	node.name = "Base%d" % base.side
	var era_visual: Dictionary = _era_visual_for(base.side)
	var profile: Dictionary = era_visual.get("base", {})
	var height := float(profile.get("height", 230.0))
	var width := float(profile.get("width", 140.0))
	var outline: Array = profile.get("outline", [[-1.0, 0.0], [-0.6, -0.9], [0.6, -0.9], [1.0, 0.0]])
	var body := Polygon2D.new()
	body.name = "Body"
	body.polygon = _silhouette(outline, width, height)
	body.color = TeamBadge.team_colour(base.side).darkened(0.38)
	node.add_child(body)
	base.body_poly = body
	if profile.has("detail"):
		var detail := Polygon2D.new()
		detail.name = "Detail"
		detail.polygon = _silhouette(profile["detail"], width, height)
		detail.color = TeamBadge.team_colour(base.side).darkened(0.10)
		node.add_child(detail)
	# The damage overlay: two scored lines that appear as the structure is worn down, so the
	# health bar is no longer the only place that says how bad it is (REQ-K02). It is built
	# after the art, and sized to the height the building is actually drawn at, for two
	# reasons: a delivered texture is fitted into the era's footprint by its own proportions
	# and therefore comes out shorter than the declared box whenever it is wider than it is
	# tall, and an overlay under an opaque drawing is an overlay nobody sees.
	var art_added := _add_structure_art(node, "base", base.side, height, width)
	if not art_added:
		TeamBadge.add_fallback(node, base.side, height, width)
	base.art_sprite = node.get_node_or_null("Art") as Sprite2D
	var drawn_height := _structure_drawn_height(node, height)
	var overlay := _damage_overlay(width, drawn_height, base.side)
	node.add_child(overlay)
	base.damage_overlay = overlay
	# No text over the building. The base's health is a bar in the HUD and a bar over the roof;
	# a typed "BASE 1335 / 2100" floating in the sky beside it was a debug readout that made
	# the field look like a developer panel (CREATIVE_DECISIONS.md, zero-slop rule).
	base.health_fill = _add_health_bar(node, base, -drawn_height - 18.0, 120.0)
	node.set_meta("era_visual", String(profile.get("name", "")))
	node.set_meta("damage", "sound")
	node.set_meta("art", art_added)
	node.set_meta("drawn_height", drawn_height)
	node.position = Vector2(base.x, _ground_y)
	# A base is a structure, not a body on the lane: it stays behind the units that fight in
	# front of it, whichever end of the field it stands on (REQ-G06).
	node.z_index = _structure_z()
	add_child(node)
	base.node = node
	# No view ever builds a BaseLabel (the typed readout was removed), but the lookup is
	# cached anyway so the per-frame sync never walks the child list for it.
	base.base_label = node.get_node_or_null("BaseLabel") as Label


func _structure_drawn_height(node: Node2D, declared: float) -> float:
	## The height the building is actually drawn at, which is not the height it was declared
	## at. A delivered texture is fitted inside the era's footprint by the smaller of the two
	## ratios, so a drawing wider than its box fills the width and comes out short of the
	## declared height - the phase05 bases reach 58-100 % of it. Wear marks, the health bar
	## and the smoke of a losing base all hang off that number: anchored to the declared box
	## instead, they float above a roof that was never drawn that high.
	var art := node.get_node_or_null("Art") as Sprite2D
	if art == null or art.texture == null:
		return declared
	return _art_frame_size(art).y * absf(art.scale.y)


func _damage_overlay(width: float, height: float, side: int) -> Polygon2D:
	## Two scores across the wall, in the building's own rectangle, revealed as it wears down.
	var damage := Polygon2D.new()
	damage.name = "Damage"
	var scars: Array = [
		[[-0.55, -0.10], [-0.30, -0.52], [-0.20, -0.44], [-0.42, -0.06]],
		[[0.12, -0.20], [0.34, -0.62], [0.44, -0.54], [0.22, -0.14]],
	]
	var points := PackedVector2Array()
	for scar in scars:
		points.append_array(_silhouette(scar, width, height))
	damage.polygon = points
	damage.color = TeamBadge.team_colour(side).darkened(0.62)
	damage.visible = false
	return damage


func _structure_art(kind: String, era: String, state: String, side: int) -> Dictionary:
	## The drawing one structure wears right now, and how many frames it carries across.
	##
	## A turret is the four-frame sheet the delivery ships when it ships one - idle, aim, fire,
	## recoil - because a mounted weapon that never moves its arm is the one thing on the field
	## that does not react to the fight. A delivery without a sheet keeps the still it always
	## had. A base has no animation at all.
	if kind == "turret":
		var sheet: Texture2D = ArtLibrary.turret_sheet(era, TeamBadge.team_name(side))
		if sheet != null:
			return {"texture": sheet, "frames": ArtLibrary.TURRET_FRAMES.size()}
	# A still has one frame. Its worn takes are fewer than a base's, and the lookup falls back
	# from the state the rules declare to the richest take the file actually ships.
	return {"texture": ArtLibrary.structure_take(kind, era, state, TeamBadge.team_name(side)), "frames": 1}


func _art_frame_size(sprite: Sprite2D) -> Vector2:
	## The drawn size of one frame of a structure's art. A turret sheet carries its frames side
	## by side, so the canvas is `hframes` times as wide as the weapon that stands on the tower,
	## and a fit that used the canvas width would shrink the turret by that factor.
	var texture: Texture2D = sprite.texture
	if texture == null:
		return Vector2.ZERO
	var canvas := sprite.region_rect.size if sprite.region_enabled else texture.get_size()
	return Vector2(canvas.x / float(maxi(sprite.hframes, 1)),
		canvas.y / float(maxi(sprite.vframes, 1)))


func _set_turret_module_region(sprite: Sprite2D, era: String) -> void:
	var profile: Dictionary = _era_visual_for_era(era).get("turret", {})
	var height := clampf(float(profile.get("module_height", sprite.texture.get_height())),
		1.0, float(sprite.texture.get_height()))
	sprite.region_enabled = true
	sprite.region_filter_clip_enabled = true
	sprite.region_rect = Rect2(0.0, 0.0, float(sprite.texture.get_width()), height)


func _fit_structure_art(sprite: Sprite2D, box: Vector2, fit: float) -> void:
	## Fit the current frame into the era's footprint and plant it on the node's origin. Both
	## the first draw and every later swap of take go through here, so a building cannot change
	## size because a different file happened to have a different canvas.
	var frame := _art_frame_size(sprite)
	var scale_factor: float = minf(box.y / maxf(frame.y, 1.0), box.x / maxf(frame.x, 1.0)) * fit
	sprite.scale = Vector2(scale_factor, scale_factor)
	var drawn_height := frame.y * scale_factor
	sprite.position = Vector2(-frame.x * scale_factor * 0.5, -drawn_height)


func _redress_structures(side: int) -> void:
	## An era advance re-dresses the buildings that are already standing.
	##
	## Found by looking at a frame instead of at the code: reports/screenshots/overhaul_era1.png
	## showed the Arcane Empire with the Mythic Dawn gate, because a base's art was chosen once
	## in `_add_structure_art` and an advance only re-dressed the background. Each advance
	## refits the new texture to the current era's declared footprint, rather than shrinking a
	## base to the previous texture's aspect ratio and leaving its turret anchors floating.
	var era := String(data.era(era_index(side)).get("id", ""))
	var nodes: Array = []
	var base: Fighter = bases[side]
	if base != null and base.node != null:
		nodes.append([base.node, "base", base])
	for turret in turrets_of(side):
		if turret != null and turret.node != null:
			nodes.append([turret.node, "turret", turret])
	for entry in nodes:
		var node: Node2D = entry[0]
		var kind: String = entry[1]
		var sprite := node.get_node_or_null("Art") as Sprite2D
		if sprite == null or sprite.texture == null:
			continue
		var art := _structure_art(kind, era, String(node.get_meta("damage", "sound")), side)
		var texture: Texture2D = art.get("texture")
		if texture == null:
			continue
		if not reduced_motion and sprite.texture != texture:
			var overlay := sprite.duplicate() as Sprite2D
			overlay.name = "PreviousEra"
			node.add_child(overlay)
			node.move_child(overlay, sprite.get_index() + 1)
			_era_overlays.append(overlay)
			_era_elapsed = 0.0
		sprite.texture = texture
		sprite.hframes = int(art.get("frames", 1))
		sprite.frame = clampi(sprite.frame, 0, maxi(sprite.hframes - 1, 0))
		if kind == "turret":
			_set_turret_module_region(sprite, era)
		var profile: Dictionary = _era_visual_for(side).get(kind, {})
		var height := float(profile.get("height", 230.0))
		var width := float(profile.get("width", 140.0))
		var fit := 1.0
		if kind == "turret":
			var era_row := data.era(era_index(side))
			width = minf(width, float(era_row.get("turret_draw_width", width)))
			fit = _turret_draw_fit(side, entry[2].unit_id)
		_fit_structure_art(sprite, Vector2(width, height), fit)
		node.set_meta("drawn_height", _art_frame_size(sprite).y * sprite.scale.y)
		if kind == "turret":
			var old_outline := node.get_node_or_null("ModuleOutline")
			if old_outline != null:
				old_outline.free()
			_add_turret_module_outline(node, side)
			var mount := _turret_mount(side, entry[2].slot)
			node.position = mount
			entry[2].fire_y = mount.y - float(node.get_meta("drawn_height")) * 0.62


func _add_structure_art(node: Node2D, kind: String, side: int, height: float,
		width: float, fit: float = 1.0) -> bool:
	## The generated building for this era, when one was staged and imported (REQ-L01).
	## Returns whether it drew one. The drawn silhouette stays in the tree as the fallback and
	## as what a test can read, but it is not painted: two materials for one building would
	## read as a defect rather than as art direction. `fit` is the share of the era's footprint
	## the drawing may use - 1.0 for a base, less for a turret mounted in a slot on one. It is
	## recorded on the sprite so a later worn-take swap refits at the same size.
	var era := String(data.era(era_index(side)).get("id", ""))
	var art := _structure_art(kind, era, "sound", side)
	var texture: Texture2D = art.get("texture")
	if texture == null:
		return false
	var sprite := Sprite2D.new()
	sprite.name = "Art"
	sprite.texture = texture
	sprite.centered = false
	# A turret sheet carries its frames side by side, so the frame decides the fit, not the
	# canvas: a sprite sliced into four and fitted by its full width is a quarter-size turret.
	sprite.hframes = int(art.get("frames", 1))
	if kind == "turret":
		_set_turret_module_region(sprite, era)
	# The take is fitted inside the footprint the era already declared — its height and the
	# width the drawn shape used — so a detailed drawing of a wide building cannot grow past
	# the hit box the rules give it. The smaller of the two scales wins, which keeps the
	# picture's proportions and its place on the field.
	var box := Vector2(width, height)
	if kind == "turret":
		var era_row := data.era(era_index(side))
		box.x = minf(width, float(era_row.get("turret_draw_width", width)))
	_fit_structure_art(sprite, box, fit)
	var drawn_height := _art_frame_size(sprite).y * sprite.scale.y
	sprite.flip_h = side == SIDE_ENEMY
	sprite.set_meta("team_tint", _team_tint(side))
	sprite.set_meta("base_modulate", _team_tint(side))
	sprite.set_meta("fit", fit)
	sprite.set_meta("damage", "sound")
	sprite.set_meta("frame", 0)
	sprite.modulate = _team_tint(side)
	node.add_child(sprite)
	# The team cue is not a banner on a pole beside the building any more: a raw square or
	# triangle hanging in the air near the base read as a floating artifact. The CVD-safe
	# shape now sits inline in the base's health header in the HUD (REQ-I02), where a cue
	# belongs to the thing it labels instead of hovering over the field.
	for shape_name in ["Body", "Detail"]:
		var shape := node.get_node_or_null(shape_name)
		if shape != null:
			(shape as Polygon2D).visible = false
	return true


func _team_tint(side: int) -> Color:
	## A restrained accent: the plate keeps its own palette, and the side is still unmistakable
	## because the tint sits under a badge with a shape of its own, not on colour alone.
	return Color(1.0, 1.0, 1.0).lerp(TeamBadge.team_colour(side), 0.16)


func _refresh_structure_damage() -> void:
	## Cheap: two nodes per side, and only the state string changes between frames.
	## A base below its damage threshold also starts to smoke: the health bar says how much is
	## left, and the roof says the same thing from across the field.
	for side in bases:
		var base: Fighter = bases[side]
		var node: Node2D = base.node
		if node == null or not is_instance_valid(node):
			continue
		var fraction: float = float(base.health) / max(1.0, float(base.max_health))
		var state := _damage_state(fraction)
		if String(node.get_meta("damage", "")) != state:
			node.set_meta("damage", state)
			var overlay := node.get_node_or_null("Damage")
			if overlay != null:
				(overlay as Polygon2D).visible = state != "sound"
			if base.damage_overlay != null and is_instance_valid(base.damage_overlay):
				base.damage_overlay.visible = state != "sound"
			var body := node.get_node_or_null("Body")
			if body != null:
				(body as Polygon2D).color = TeamBadge.team_colour(base.side).darkened(
					0.38 if state == "sound" else 0.50)
			if base.body_poly != null and is_instance_valid(base.body_poly):
				base.body_poly.color = TeamBadge.team_colour(base.side).darkened(
					0.38 if state == "sound" else 0.50)
			var art: Sprite2D = base.art_sprite
			if art != null and is_instance_valid(art):
				_apply_worn_art(art, "base", String(data.era(era_index(base.side)).get("id", "")),
					base.side, state)
				var soot := 0.0 if state == "sound" else (0.18 if state == "scored" else 0.34)
				var tint: Color = art.get_meta("team_tint", Color(1, 1, 1))
				var base_tint := tint.darkened(soot)
				art.set_meta("base_modulate", base_tint)
				art.modulate = base_tint
				art.rotation = 0.0 if state == "sound" else 0.02
		if not ended and state != "sound":
			var last_smoke: float = float(_smoke_at.get(base.side, -10.0))
			if match_time - last_smoke > 0.85:
				_smoke_at[base.side] = match_time
				var fallback_h := float(_era_visual_for(base.side).get("base", {}).get(
					"height", 210.0))
				var drawn_h := float(node.get_meta("drawn_height", fallback_h))
				_spawn_effect(FX_SMOKE, base.x + _fx.jitter(-24.0, 24.0),
					_ground_y - drawn_h * 0.62, Color(0.30, 0.30, 0.34))
	for side in SIDES:
		for turret in turrets_of(side):
			_refresh_turret_damage(turret)


func _refresh_turret_damage(turret: Fighter) -> void:
	if turret == null:
		return
	var node: Node2D = turret.node
	if node == null or not is_instance_valid(node):
		return
	var fraction: float = float(turret.health) / max(1.0, float(turret.max_health))
	var state := _damage_state(fraction)
	if String(node.get_meta("damage", "")) != state:
		node.set_meta("damage", state)
		var art := turret.art_sprite
		if art != null and is_instance_valid(art):
			_apply_worn_art(art, "turret", String(data.era(era_index(turret.side)).get("id", "")),
				turret.side, state)
			var soot := 0.0 if state == "sound" else (0.18 if state == "scored" else 0.34)
			var tint: Color = art.get_meta("team_tint", Color(1, 1, 1))
			var base_tint := tint.darkened(soot)
			art.set_meta("base_modulate", base_tint)
			art.modulate = base_tint
			art.rotation = 0.0 if state == "sound" else 0.03
	if ended or state == "sound":
		return
	var key := "turret%d" % turret.uid
	var last_smoke: float = float(_smoke_at.get(key, -10.0))
	if match_time - last_smoke > 0.85:
		_smoke_at[key] = match_time
		var drawn := float(node.get_meta("drawn_height", 40.0))
		_spawn_effect(FX_SMOKE, turret.x + _fx.jitter(-10.0, 10.0),
			node.position.y - drawn * 0.85, Color(0.30, 0.30, 0.34))


func _apply_worn_art(art: Sprite2D, kind: String, era: String, side: int,
		state: String) -> void:
	## Swap a structure's drawing between the takes its delivery ships, remembering which state
	## is up so a settled building is not re-read every frame. A state the delivery has no take
	## for falls back inside `ArtLibrary` and finally to the intact drawing, which is why a
	## four-state rule reads correctly on a two-take pack (REQ-K02).
	if art == null or era == "":
		return
	if String(art.get_meta("art_state", "")) == state:
		return
	var riding := _structure_art(kind, era, state, side)
	var texture: Texture2D = riding.get("texture")
	if texture == null:
		return
	var previous: Texture2D = art.texture
	var previous_frame := _art_frame_size(art)
	art.texture = texture
	art.hframes = int(riding.get("frames", 1))
	if kind == "turret":
		_set_turret_module_region(art, era)
	# The takes of one structure are the same canvas, so the sprite keeps its scale and its
	# planted feet. A take that is not the same canvas is refitted from the era's declared
	# footprint rather than left at a scale that belonged to another drawing, at the same `fit`
	# the structure was drawn with: a turret mounted in a slot on a tower must not grow to a
	# free-standing one the moment it is hit.
	if previous == null or previous_frame != _art_frame_size(art):
		var profile: Dictionary = _era_visual_for_era(era).get(kind, {})
		var box := Vector2(float(profile.get("width", texture.get_width())),
			float(profile.get("height", texture.get_height())))
		_fit_structure_art(art, box, float(art.get_meta("fit", 1.0)))
	art.set_meta("art_state", state)


func _add_health_bar(node: Node2D, f: Fighter, y: float = -12.0,
		width: float = 76.0, hide_when_full: bool = false) -> ColorRect:
	## A thin bar in one node, so its visibility is one switch instead of three. A unit's bar
	## is compact and hidden while the unit is untouched (the playtest: a lane of full bars is
	## noise over the fight); a base and a turret keep theirs, because their health is what a
	## player checks. `hide_when_full` records the decision on the node's meta so `_sync_views`
	## can apply it without knowing which kind of body it is looking at.
	var bar := Node2D.new()
	bar.name = "HpBar"
	bar.position = Vector2(0.0, y)
	bar.set_meta("hide_when_full", hide_when_full)
	var thickness := 5.0 if hide_when_full else 8.0
	var background := ColorRect.new()
	background.name = "HpBack"
	background.color = Color(0.04, 0.04, 0.06, 0.7 if hide_when_full else 0.85)
	background.position = Vector2(-width * 0.5, 0.0)
	background.size = Vector2(width, thickness)
	bar.add_child(background)
	var margin := ColorRect.new()
	margin.name = "HpMargin"
	margin.color = Color(0.75, 0.75, 0.8, 0.4 if hide_when_full else 0.5)
	margin.position = Vector2(-width * 0.5 + 1.0, 1.0)
	margin.size = Vector2(width - 2.0, thickness - 2.0)
	bar.add_child(margin)
	var fill := ColorRect.new()
	fill.name = "HpFill"
	fill.color = TeamBadge.team_colour(f.side).lightened(0.15)
	fill.position = Vector2(-width * 0.5 + 1.0, 1.0)
	fill.size = Vector2(width - 2.0, thickness - 2.0)
	bar.add_child(fill)
	# Above the body: the bar shares nothing with the ground ring's layer.
	bar.z_index = 3
	node.add_child(bar)
	# The per-frame sync reads these from the fighter instead of walking meta lookups:
	# `full_width` is the fill's width at build time, exactly what the old first-frame
	# `set_meta` recorded, so the bar's geometry is unchanged.
	fill.set_meta("full_width", width - 2.0)
	f.hp_bar = bar
	f.hp_full_width = width - 2.0
	f.hp_hide_when_full = hide_when_full
	return fill






func fx_lifetime(kind: String) -> float:
	## How long an effect of this kind stays on the field. Delegated to the effect layer, which
	## is the only thing that schedules one.
	return _fx.fx_lifetime(kind)


func fx_max_live() -> int:
	## The ceiling on effects on the field at one moment. Delegated.
	return _fx.fx_max_live()


func fx_spawn_budget() -> int:
	## The ceiling on effects that may start inside one second of match time. Delegated.
	return _fx.fx_spawn_budget()


func effect_count() -> int:
	return _fx.effect_count()


func tick_effects(delta: float) -> void:
	## Advance the effect layer by `delta` of match time. Public because the smoke suite ages one
	## effect to the end of its lifetime and then ticks once to prove it frees itself (REQ-I02),
	## and a suite should not have to reach into the layer to do that.
	_fx.tick(delta)




func _spawn_effect(kind: String, x: float, y: float, colour: Color,
		guaranteed := false) -> Node2D:
	## Where and in what colour an effect appears is a rule about the match; how long it lives and
	## whether the field may afford it is the layer's business (game/scripts/battle_fx.gd).
	## `guaranteed` marks the rare moment (an era-up) that must not be crowded out by the
	## per-second spawn budget a crowded lane spends on footsteps.
	return _fx.spawn(kind, x, y, colour, guaranteed)




func _kick(strength: float) -> void:
	## Ask the field to shake. A setting, not a rule: turned off, nothing here runs and the
	## match is identical (REQ-L04).
	if reduced_motion or not shake_enabled or not show_effects:
		return
	_shake = minf(7.0, maxf(_shake, strength))


func _tick_shake(delta: float) -> void:
	## A decaying wobble on the whole field. The backdrop slides a little against the ground
	## band, which is what makes the two layers read as two depths rather than one picture.
	if _shake <= 0.0:
		if not position.is_zero_approx():
			position = Vector2.ZERO
		if _background != null and is_instance_valid(_background) and _background.parallax != Vector2.ZERO:
			_background.set_parallax(Vector2.ZERO)
		if _props != null and is_instance_valid(_props):
			_props.set_parallax(Vector2.ZERO)
		return
	_shake = maxf(0.0, _shake - delta * 14.0)
	_shake_phase += delta * 43.0
	var amount: float = _shake * shake_scale
	var offset := Vector2(sin(_shake_phase * 1.7) * amount, cos(_shake_phase * 2.3) * amount * 0.55)
	position = offset
	if _background != null and is_instance_valid(_background):
		_background.set_parallax(offset * 0.5)
	if _props != null and is_instance_valid(_props):
		_props.set_parallax(offset * 0.5)


func _contact_shadow(f: Fighter) -> Node2D:
	## A flattened disc under every body, drawn from the same alpha for both sides: the thing
	## that makes a sprite stand ON the ground instead of float above it. Static, free, and
	## independent of the effect budget.
	## It lives at the feet. The unit view's origin is the top of the sprite, so the disc was
	## being drawn at the head; at the feet it is what it claims to be, the thing that makes a
	## sprite stand ON the ground instead of float above it (REQ-G06). The delivered ground
	## shadow (batch04c) is used when it staged, and the drawn disc is the fallback.
	var anchor := Vector2(0.0, _unit_height - 3.0)
	var delivered: Texture2D = ArtLibrary.effect("ground_effects/unit_contact_shadow.png")
	if delivered != null:
		var sprite := Sprite2D.new()
		sprite.name = "ContactShadow"
		sprite.texture = delivered
		sprite.centered = true
		var target_width: float = maxf(f.radius * 1.6, 26.0)
		var factor := target_width / float(maxi(delivered.get_width(), 1))
		sprite.scale = Vector2(factor, factor)
		sprite.modulate = Color(1.0, 1.0, 1.0, 0.55)
		sprite.position = anchor
		sprite.z_index = -1
		return sprite
	var shadow := Polygon2D.new()
	shadow.name = "ContactShadow"
	var points := PackedVector2Array()
	var width: float = maxf(f.radius * 0.85, 12.0)
	for i in range(14):
		var angle := TAU * float(i) / 14.0
		points.append(Vector2(cos(angle) * width, sin(angle) * width * 0.24))
	shadow.polygon = points
	shadow.color = Color(0.05, 0.04, 0.05, 0.26)
	shadow.position = anchor
	shadow.z_index = -1
	return shadow


func _spawn_footfall(f: Fighter) -> void:
	## Ordinary bodies use a gentle timer. Mega bodies plant one foot every half stride, so
	## their dust and subtle shake follow the readable step instead of racing ahead of it.
	var ready := false
	if f.heavy_steps:
		ready = absf(f.x - f.footstep_x) + 0.001 >= f.stride_length * 0.5
		if not ready:
			return
		f.footstep_x = f.x
	else:
		var last: float = float(_footstep_at.get(f.uid, -10.0))
		ready = match_time - last >= 0.75
		if not ready:
			return
	_footstep_at[f.uid] = match_time
	if _audio != null:
		# The pack's own take for the era's material, and its own cooldown keeps a marching
		# line from turning into a rattle.
		_audio.play("footstep", 0.05)
	if f.heavy_steps and reduced_motion:
		return
	var toward: float = -8.0 if f.side == SIDE_PLAYER else 8.0
	_spawn_effect(FX_FOOTFALL, f.x + toward, _ground_y - 3.0, _dust_colour())
	if f.heavy_steps:
		_kick(data.balance_number("visuals", "heavy_step_shake_px", 0.0))


func _spawn_structure_hit(target: Fighter) -> void:
	if _audio != null:
		_audio.play("structure", 0.04)
	## Rubble at the foot of a building that was struck, in its own team's colour so a hit on
	## your own base is legible at a glance.
	var height: float = _unit_height * (0.9 if target.kind == "base" else 0.55)
	_spawn_effect(FX_STRUCTURE, target.x, _ground_y - height,
		TeamBadge.team_colour(target.side).lightened(0.25))


func _spawn_recruit(side: int) -> void:
	if _audio != null:
		_audio.play("recruit", 0.02)
	## A unit arriving at its own end of the field, so training has a moment and not only a
	## cost and a count.
	var x: float = float(_bounds.get("player_spawn_x" if side == SIDE_PLAYER else "enemy_spawn_x", 150))
	_spawn_effect(FX_RECRUIT, x, _ground_y - _unit_height * 0.5,
		TeamBadge.team_colour(side).lightened(0.35))


func _spawn_era_change(side: int) -> void:
	if _audio != null:
		_audio.play("era", 0.0)
		# A new age is a new material table, so every cue and the bed itself change with it.
		_audio.set_era(_era_id())
	## The era changed for one side, and the whole field is re-dressed: three puffs along the
	## lane say that the ground itself has moved under the battle.
	var x: float = float(_bounds.get("player_base_x" if side == SIDE_PLAYER else "enemy_base_x", 92))
	for i in range(3):
		_spawn_effect(FX_DUST, x + (92.0 if side == SIDE_PLAYER else -92.0) * float(i + 1),
			_ground_y - 6.0, _dust_colour())
	# The player's own era-up is a celebration (issue #235): a glitter burst and a
	# shockwave ring around the player's base in the new era's accent, bigger for
	# ages 10-12. Reduced motion and effects-off suppress both, exactly like every
	# other piece of field dressing — the banner's words still arrive either way.
	if side == SIDE_PLAYER and show_effects and not reduced_motion:
		var accent := EraSymbols.accent_color(era_index(side))
		var spectacle := EraSymbols.spectacle(era_index(side))
		var bursts := 12 if spectacle >= 2 else 5
		for i in range(bursts):
			var off_x := _fx.jitter(-70.0, 70.0)
			var off_y := _fx.jitter(20.0, 130.0)
			_spawn_effect(FX_GLITTER, x + off_x, _ground_y - off_y,
				accent.lightened(_fx.jitter(0.0, 0.3)), true)
		_spawn_effect(FX_SHOCKWAVE, x, _ground_y - 46.0, accent, true)
		if spectacle >= 2:
			_spawn_effect(FX_SHOCKWAVE, x + 90.0, _ground_y - 46.0,
				accent.lightened(0.2), true)


func _spawn_impact_dust(attacker: Fighter, target: Fighter, play_cue: bool = true) -> void:
	## Where the blow lands, not where the target stands: the puff appears on the side the
	## attacker came from, so a hit reads as contact rather than as an aura around a body.
	if attacker == null or target == null:
		return
	if play_cue and _audio != null:
		_audio.play(_melee_cue(attacker))
	var direction: float = signf(attacker.x - target.x)
	if is_zero_approx(direction):
		direction = 1.0 if target.side == SIDE_PLAYER else -1.0
	_spawn_effect(FX_DUST, target.x + direction * target.radius * 0.6,
		_ground_y - _unit_height * 0.45, _dust_colour())


func _spawn_death_debris(target: Fighter) -> void:
	if _audio != null:
		_audio.play("death", 0.03)
	_spawn_effect(FX_DEBRIS, target.x, _ground_y - _unit_height * 0.35,
		TeamBadge.team_colour(target.side).darkened(0.15))


func _shot_cue(attacker: Fighter) -> String:
	## Which shot a blow sounds like comes from the weapon's own family in visuals.json, not
	## from the attacker's kind: an arrow and a plasma bolt share a code path and must not
	## share a sound (REQ-K03).
	if attacker.kind == "turret":
		return "turret"
	match data.projectile_style(attacker.unit_id):
		"round", "shell":
			return "gun"
		"plasma":
			return "energy"
		_:
			return "ranged"


func _melee_cue(attacker: Fighter) -> String:
	## A club and a greatsword are both hand blows and not the same sound. The family comes
	## from visuals.json, where it is declared once per unit beside the projectile shapes, so
	## this is a lookup and not a second copy of the roster (REQ-K03, REQ-L06).
	if attacker.kind == "turret":
		return "turret"
	return "blunt" if data.melee_impact(attacker.unit_id) == "blunt" else "melee"


func _era_id() -> String:
	## The era the field is dressed for, as the id the audio table and the palette use.
	return String(data.era(_field_era()).get("id", "stone"))


func _spawn_muzzle_flash(attacker: Fighter) -> void:
	var direction: float = 1.0 if attacker.side == SIDE_PLAYER else -1.0
	var origin := _shot_origin(attacker)
	_spawn_effect(FX_MUZZLE, origin.x + direction * attacker.radius * 0.9,
		origin.y, TeamBadge.team_colour(attacker.side).lightened(0.55))
	if _audio != null:
		_audio.play(_shot_cue(attacker))


func _dust_colour() -> Color:
	## A blow kicks up the ground it landed on, so the puff is painted in the era's own
	## ground colour (REQ-I01) instead of a shade invented in this script (REQ-B09).
	return Color.from_string(
		String(data.palette_for_era(_field_era()).get("ground_line", "")),
		Color(0.42, 0.36, 0.28))






func _play(f: Fighter, animation: String, force: bool = false) -> void:
	if f.anim == null:
		return
	if force or f.anim.animation != animation:
		if f.anim.animation != animation and not reduced_motion and _animation_blend_seconds > 0.0 \
				and f.node != null and is_instance_valid(f.node):
			var previous := f.transition_ghost
			if previous != null and is_instance_valid(previous):
				f.node.remove_child(f.transition_ghost)
				f.transition_ghost.queue_free()
				f.transition_ghost = null
			var outgoing := f.anim.sprite_frames.get_frame_texture(
				f.anim.animation, f.anim.frame)
			if outgoing != null:
				var ghost := Sprite2D.new()
				ghost.name = "StateBlend"
				ghost.texture = outgoing
				ghost.centered = f.anim.centered
				ghost.transform = f.anim.transform
				ghost.modulate = f.anim.modulate
				ghost.flip_h = f.anim.flip_h
				# A second change can arrive before the intermediate pose becomes visible.
				if is_instance_valid(previous) and previous.modulate.a > 0.5:
					ghost.texture = previous.texture
					ghost.transform = previous.transform
					ghost.flip_h = previous.flip_h
					ghost.modulate = previous.modulate
					ghost.modulate.a = 1.0
				f.node.add_child(ghost)
				f.node.move_child(ghost, f.anim.get_index())
				f.transition_ghost = ghost
				f.transition_elapsed = 0.0
				f.blend_duration = _animation_blend_seconds
				if animation == "hit" or animation == "death":
					f.blend_duration *= 0.4
				elif f.anim.animation == "hit" or f.anim.animation == "attack":
					f.blend_duration *= 0.7
				elif animation == "idle":
					f.blend_duration *= 1.25
				f.anim.self_modulate.a = 0.0
			else:
				f.anim.self_modulate.a = 1.0
		if force:
			f.anim.frame = 0
			f.anim.frame_progress = 0.0
		f.anim.play(animation)


func _tick_turret_frames(delta: float) -> void:
	## Which of a turret sheet's four frames is drawn: idle while nothing is in range, aim while
	## a target is held, fire on the frame of the shot and recoil while the weapon comes back.
	##
	## It reads the simulation clock and the cooldown the rules already keep, so nothing here can move
	## a shot or a hit: `_fire` decides what happens, this decides what it looks like. A turret
	## drawn from a still keeps frame 0 and costs one comparison a frame.
	for turret: Fighter in entities:
		if turret.kind != "turret":
			continue
		if turret.node == null or not is_instance_valid(turret.node):
			continue
		var art: Sprite2D = turret.art_sprite
		if turret.turret_previous != null and turret.turret_previous.visible \
				and is_instance_valid(art) and (reduced_motion or art.hframes < 2):
			turret.turret_previous.hide()
			art.self_modulate.a = 1.0
		if art == null or not is_instance_valid(art) or art.hframes < 2:
			continue
		# The elapsed step preceded release. Even a long step must show the flash.
		if turret.released:
			turret.released = false
		else:
			turret.turret_fire = maxf(0.0, turret.turret_fire - delta)
		var frame := 0
		if turret.turret_fire > 0.0:
			# The shot is the flash; the rest of the hold is the recoil, so the mount is
			# never drawn mid-flash for the whole interval between two shots.
			frame = 2 if turret.turret_fire > TURRET_FIRE_SECONDS * 0.5 else 3
		elif turret.target != null and is_instance_valid(turret.target) and turret.target.alive:
			frame = 1
		var previous := turret.turret_previous
		if art.frame != frame:
			if previous != null and not reduced_motion and frame != 2:
				previous.texture = art.texture
				previous.hframes = art.hframes
				previous.region_enabled = art.region_enabled
				previous.region_rect = art.region_rect
				previous.transform = art.transform
				previous.frame = art.frame
				previous.show()
				turret.turret_blend = 0.055
			else:
				turret.turret_blend = 0.0
			art.frame = frame
		if previous != null and previous.visible:
			turret.turret_blend = maxf(0.0, turret.turret_blend - delta)
			var weight := smoothstep(0.0, 0.055, turret.turret_blend)
			previous.self_modulate.a = weight
			art.self_modulate.a = 1.0 - weight
			previous.visible = weight > 0.0


func _tick_animation_blends(delta: float) -> void:
	if not _era_overlays.is_empty():
		_era_elapsed += delta
		var opacity := 0.0 if reduced_motion else 1.0 - smoothstep(0.0, 0.24, _era_elapsed)
		for overlay in _era_overlays:
			if is_instance_valid(overlay):
				overlay.modulate.a = minf(overlay.modulate.a, opacity)
				if opacity <= 0.0:
					overlay.queue_free()
		if opacity <= 0.0:
			_era_overlays.clear()
	for f in entities:
		if f.kind != "base" and f.spawn_elapsed < 0.16 and is_instance_valid(f.node):
			f.spawn_elapsed += delta
			f.node.modulate.a = 1.0 if reduced_motion else smoothstep(0.0, 0.16, f.spawn_elapsed)
		if f.transition_ghost == null or not is_instance_valid(f.transition_ghost):
			continue
		f.transition_elapsed += delta
		var progress := smoothstep(0.0, f.blend_duration, f.transition_elapsed)
		f.anim.self_modulate.a = progress
		f.transition_ghost.modulate.a = 1.0 - progress
		if progress >= 1.0:
			f.transition_ghost.queue_free()
			f.transition_ghost = null


# Drive these poses from simulation clocks so a slow render cannot release early.
func _sync_swing(f: Fighter) -> void:
	var count := f.anim.sprite_frames.get_frame_count("attack")
	var pose: float
	if f.pending_timer >= 0.0:
		var start := maxi(0, f.impact_frame - 1) if f.pending_charged else 0
		pose = lerpf(start, f.impact_frame, 1.0 - f.pending_timer / f.windup)
		pose = minf(pose, maxf(0.0, f.impact_frame - 0.001))
	elif f.released:
		pose = f.impact_frame
		f.released = false
	elif f.charging_base_shot:
		# Ease back one pose before holding the drawn follow-up.
		var settle := smoothstep(f.recovery * 0.5, f.recovery, f.cooldown)
		pose = maxf(0.0, f.impact_frame - 1.0 + settle)
	else:
		pose = lerpf(f.impact_frame, count, 1.0 - f.cooldown / maxf(f.recovery, 0.001))
	pose = clampf(pose, 0.0, count - 0.001)
	f.anim.set_frame_and_progress(floori(pose), fmod(pose, 1.0))


# AnimatedSprite2D stores fractional progress but only draws the integer frame.
# Blend the last part of each pose in premultiplied colour to avoid dark outlines.
var _pose_shader: Shader


func _mix_pose(f: Fighter) -> void:
	var cycle := f.anim.animation
	if reduced_motion or cycle not in ["walk", "attack", "hit"]:
		f.anim.material = null
		return
	var current := f.anim.frame
	var count := f.anim.sprite_frames.get_frame_count(cycle)
	var following := (current + 1) % count
	var weight := smoothstep(0.55, 1.0, f.anim.frame_progress)
	if cycle != "walk" and following == 0:
		weight = 0.0
	# Never show contact before the simulation releases damage or the projectile.
	if cycle == "attack" and following == f.impact_frame:
		# A charged follow-up draws back from contact during recovery.
		weight = f.anim.frame_progress if f.charging_base_shot and f.pending_timer < 0.0 else 0.0
	if f.pose_mix == null:
		if _pose_shader == null:
			_pose_shader = Shader.new()
			_pose_shader.code = """
shader_type canvas_item;
uniform sampler2D next_pose : source_color, filter_nearest, repeat_disable;
uniform float weight;
varying vec4 tint;
void vertex() {
	tint = COLOR;
}
void fragment() {
	vec4 a = texture(TEXTURE, UV);
	vec4 b = texture(next_pose, UV);
	float alpha = mix(a.a, b.a, weight);
	vec3 rgb = mix(a.rgb * a.a, b.rgb * b.a, weight);
	COLOR = tint * vec4(rgb / max(alpha, 0.00001), alpha);
}
"""
		f.pose_mix = ShaderMaterial.new()
		f.pose_mix.shader = _pose_shader
	f.pose_mix.set_shader_parameter("next_pose", f.anim.sprite_frames.get_frame_texture(
		cycle, following))
	f.pose_mix.set_shader_parameter("weight", weight)
	f.anim.material = f.pose_mix


const MOTION_BOB_PX := 2.4
const MOTION_LEAN_RAD := 0.035
const MOTION_LUNGE_PX := 6.0
const MOTION_KNOCKBACK_PX := 4.0


func _apply_unit_motion(f: Fighter) -> void:
	if f.anim == null or not is_instance_valid(f.anim):
		return
	var anchor := f.sprite_anchor
	# Reduced motion pins every term to zero: the sprite stays exactly where it was placed,
	# and the unit still moves along the lane because that is simulation, not presentation.
	if reduced_motion:
		f.anim.position = anchor
		f.anim.rotation = 0.0
		return
	var facing: float = 1.0 if f.side == SIDE_PLAYER else -1.0
	var bob := 0.0
	var lean := 0.0
	var nudge := 0.0
	if not f.alive:
		f.anim.position = anchor + Vector2(-6.0 * facing, 2.0) * smoothstep(0.0, 0.3, f.death_timer)
		f.anim.rotation = 0.0
		return
	if f.anim.animation == "walk":
		var stride := sin(f.walk_phase * TAU)
		bob = -stride * stride * MOTION_BOB_PX
		lean = -MOTION_LEAN_RAD * facing
	elif f.anim.animation == "attack" and f.anim.is_playing():
		var punch := 0.0
		if f.pending_timer >= 0.0:
			punch = 1.0 - smoothstep(0.0, f.windup, f.pending_timer)
		else:
			var rest := f.recovery * 0.5 if f.charging_base_shot else 0.0
			punch = smoothstep(rest, f.recovery, f.cooldown)
		nudge = punch * MOTION_LUNGE_PX * facing
		lean = -punch * (MOTION_LEAN_RAD * 1.6) * facing
	if f.anim.animation == "hit":
		nudge -= MOTION_KNOCKBACK_PX * facing * smoothstep(0.14, 0.28, f.hurt_timer)
	f.anim.position = anchor + Vector2(nudge, bob)
	f.anim.rotation = lean


func _sync_views() -> void:
	for f: Fighter in entities:
		if f.node == null or not is_instance_valid(f.node):
			continue
		if f.kind == "base":
			continue
		if f.kind == "unit":
			var next_position := Vector2(f.x, _ground_y - _unit_height)
			var travel := next_position.x - f.node.position.x
			f.node.position = next_position
			_assign_unit_depth(f)
			if not is_instance_valid(f.anim):
				continue
			if not f.alive:
				_play(f, "death")
			elif f.pending_timer >= 0.0 or f.released:
				_play(f, "attack")
			# After the release frame, a unit with nothing left to fight walks on
			# during its cooldown instead of finishing the swing in place. A held
			# target (including a kiting archer backing away) keeps the recovery.
			elif f.anim.animation == "attack" and f.state == "advance" \
					and (f.target == null or not f.target.alive) \
					and not is_zero_approx(travel):
				_play(f, "walk")
			elif f.anim != null and f.anim.animation == "attack" and f.anim.is_playing():
				if f.cooldown <= 0.0:
					_play(f, "idle")
			elif f.hurt_timer > 0.14:
				_play(f, "hit")
			elif f.state == "advance" and not is_zero_approx(travel):
				_play(f, "walk")
			else:
				_play(f, "idle")
			var cycle := f.anim.animation
			if cycle == "walk" or cycle == "attack" or cycle == "death":
				f.anim.speed_scale = 0.0
				if cycle == "attack":
					_sync_swing(f)
				else:
					var count := f.anim.sprite_frames.get_frame_count(cycle)
					var phase := minf(f.death_timer / 0.8, 0.99999)
					if cycle == "walk":
						var forward := travel if f.side == SIDE_PLAYER else -travel
						f.walk_phase = fposmod(f.walk_phase + forward / f.stride_length, 1.0)
						phase = f.walk_phase
					var pose := phase * count
					f.anim.set_frame_and_progress(floori(pose), fmod(pose, 1.0))
					if cycle == "death" and f.death_timer >= 0.8 and f.anim.is_playing():
						f.anim.pause()
			elif cycle == "hit":
				f.anim.speed_scale = 0.0
				var hit_count := f.anim.sprite_frames.get_frame_count(cycle)
				var hit_pose := clampf((0.28 - f.hurt_timer) / 0.14, 0.0, 0.99999) * hit_count
				f.anim.set_frame_and_progress(floori(hit_pose), fmod(hit_pose, 1.0))
			else:
				f.anim.speed_scale = maxf(time_scale, 0.0)
			if flash_enabled and not reduced_motion and f.hurt_timer > 0.0 and f.alive:
				var weight := 1.0 if f.hurt_timer > 0.18 else clampf(f.hurt_timer / 0.18, 0.0, 1.0)
				f.anim.modulate = Color.WHITE.lerp(HIT_FLASH_COLOUR, weight)
			elif not f.alive:
				var fade := 1.0 - smoothstep(0.8, 1.4, f.death_timer)
				f.anim.modulate = Color(1.0, 1.0, 1.0, fade)
				if f.shadow != null and is_instance_valid(f.shadow):
					f.shadow.modulate.a = fade * 0.55
			else:
				f.anim.modulate = Color.WHITE
			_mix_pose(f)
			_apply_unit_motion(f)
		elif f.kind == "turret":
			_sync_structure_flash(f)
		if f.health_fill != null and is_instance_valid(f.health_fill):
			var ratio: float = clamp(f.health / max(f.max_health, 0.001), 0.0, 1.0)
			f.health_fill.size.x = f.hp_full_width * ratio
			if f.hp_bar != null and is_instance_valid(f.hp_bar):
				if not f.alive:
					f.hp_bar.visible = false
				elif f.hp_hide_when_full:
					f.hp_bar.visible = ratio < 0.999
	for side in SIDES:
		var base: Fighter = bases.get(side, null)
		if base != null and base.node != null and is_instance_valid(base.node):
			_sync_structure_flash(base)
			if base.base_label != null and is_instance_valid(base.base_label):
				base.base_label.text = "BASE %d / %d" % [int(round(max(base.health, 0))),
					int(round(base.max_health))]
			if base.health_fill != null and is_instance_valid(base.health_fill):
				base.health_fill.size.x = base.hp_full_width * clamp(
					base.health / max(base.max_health, 0.001), 0.0, 1.0)


func _sync_structure_flash(f: Fighter) -> void:
	if f == null or f.node == null or not is_instance_valid(f.node):
		return
	# Cached at view build time: this runs per structure per frame.
	var art := f.art_sprite
	if art != null and is_instance_valid(art):
		var base_modulate: Color = art.get_meta("base_modulate", _team_tint(f.side))
		if flash_enabled and not reduced_motion and f.hurt_timer > 0.0 and f.alive:
			var weight := clampf(f.hurt_timer / 0.12, 0.0, 1.0)
			art.modulate = base_modulate.lerp(HIT_FLASH_COLOUR, weight)
		else:
			art.modulate = base_modulate
		return
	var body := f.body_poly
	if body != null and is_instance_valid(body):
		if flash_enabled and not reduced_motion and f.hurt_timer > 0.0 and f.alive:
			body.modulate = HIT_FLASH_COLOUR
		else:
			body.modulate = Color.WHITE


# --- introspection ----------------------------------------------------------------------

func snapshot() -> Dictionary:
	var sides := {}
	for side in SIDES:
		var base: Fighter = bases.get(side, null)
		sides["player" if side == SIDE_PLAYER else "enemy"] = {
			"era": era_index(side),
			"era_name": data.era_name(era_index(side)),
			"supplies": round(supplies(side) * 10.0) / 10.0,
			"experience": round(experience(side) * 10.0) / 10.0,
			"units": units_of(side).size(),
			"trainable_units": _trainable_units(side),
			"turret_choices": data.turret_ids_for_era(era_index(side)),
			"turrets": turrets_of(side).size(),
			"trained": int(economy[side].get("units_trained", 0)),
			"queue": _queue_rows(side),
			"special": String(special_of(side).get("id", "")),
			"special_name": String(special_of(side).get("name", "")),
			"special_ready": round(special_ready(side) * 1000.0) / 1000.0,
			"special_cost": float(special_of(side).get("cost", 0.0)),
			"specials_fired": int(economy[side].get("specials_fired", 0)),
			"kills": int(economy[side].get("kills", 0)),
			"lost": int(economy[side].get("units_lost", 0)),
			"base_health": int(round(base.health)) if base != null else 0,
			"base_max_health": int(round(base.max_health)) if base != null else 0,
		}
	return {
		"time": round(match_time * 100.0) / 100.0,
		"paused": paused,
		"ended": ended,
		"result": result,
		"sides": sides,
		"entities": entities.size(),
		"projectiles": projectiles.size(),
		"durations": _duration_report(),
	}


func _duration_report() -> Dictionary:
	## The pacing measurement of the match on the simulation's own clock: the three recorded
	## timestamps (start, first era-1 reach per side and overall, end) and the two durations
	## derived from them, era-1 time and total time. -1.0 marks "never happened": a match
	## still running has no end, a side that never climbed has no era-1 time.
	var by_side := {}
	var first := -1.0
	for side in SIDES:
		var at := float(_era_one_at.get(side, -1.0))
		by_side["player" if side == SIDE_PLAYER else "enemy"] = snappedf(at, 0.01)
		if at >= 0.0 and (first < 0.0 or at < first):
			first = at
	var era_one_seconds := -1.0
	if first >= 0.0:
		era_one_seconds = snappedf(first - _match_started_at, 0.01)
	var total_seconds := -1.0
	if _match_ended_at >= 0.0:
		total_seconds = snappedf(_match_ended_at - _match_started_at, 0.01)
	return {
		"started_at_seconds": snappedf(_match_started_at, 0.01),
		"era_one_at_seconds": snappedf(first, 0.01),
		"era_one_by_side": by_side,
		"ended_at_seconds": snappedf(_match_ended_at, 0.01),
		"era_one_seconds": era_one_seconds,
		"total_seconds": total_seconds,
		"ended": ended,
		"result": result,
	}


func _queue_rows(side: int) -> Array:
	## What the HUD paints, and what a test can read without a pixel: one row per queued unit
	## with the share of its build that is done.
	var rows: Array = []
	var queue := queue_of(side)
	for index in range(queue.size()):
		var entry: Dictionary = queue[index]
		rows.append({
			"order_id": entry.get("order_id", -1),
			"unit_id": String(entry.get("unit_id", "")),
			"progress": round(queue_progress(side, index) * 1000.0) / 1000.0,
			"cost": float(entry.get("cost", 0.0)),
		})
	return rows


func state_lines() -> PackedStringArray:
	## One canonical text rendering of everything the simulation decided, and of nothing else
	## (REQ-G01, G08).
	##
	## This is the single definition of "the state" used by the fingerprint: `state_fingerprint()`
	## digests it once at the end of a run, and the golden-match driver folds it after every
	## step to build the trace digest. Two renderings would be two claims about what was
	## compared. Floats are formatted at a fixed precision, because the claim is about the
	## simulation and not about the last bit of a float. View state - nodes, sprites, floating
	## damage numbers - and the RNG's internal word are deliberately excluded: they do not
	## decide the outcome, and hashing them would make a purely visual change look like a
	## behavioural regression.
	var lines := PackedStringArray()
	lines.append("time=%.4f ended=%s result=%s paused=%s" % [
		match_time, str(ended), result, str(paused)])
	for side in SIDES:
		var e: Dictionary = economy.get(side, {})
		lines.append(
			("side=%d era=%d supplies=%.4f xp=%.4f upgrades=%d turrets_bought=%d trained=%d "
				+ "lost=%d kills=%d damage=%.4f cooldown=%.4f specials=%d") % [
				side, era_index(side), supplies(side), experience(side),
				int(e.get("base_upgrades", 0)), int(e.get("turrets_bought", 0)),
				int(e.get("units_trained", 0)), int(e.get("units_lost", 0)),
				int(e.get("kills", 0)), float(e.get("damage_dealt", 0.0)),
				float(e.get("special_cooldown", 0.0)), int(e.get("specials_fired", 0))])
	# The queue is state: gold already spent, bodies already promised. A fingerprint that
	# only folded what stands on the field would call two different plans the same match.
	for side in SIDES:
		var plans: Array = economy.get(side, {}).get("queue", [])
		for index in range(plans.size()):
			var entry: Dictionary = plans[index]
			lines.append("queue side=%d index=%d unit=%s elapsed=%.4f total=%.4f" % [
				side, index, String(entry.get("unit_id", "")),
				float(entry.get("elapsed", 0.0)), float(entry.get("build_seconds", 0.0))])
	for f in entities:
		lines.append(
			"entity uid=%d kind=%s unit=%s side=%d x=%.4f hp=%.4f max_hp=%.4f cd=%.4f state=%s alive=%s"
			% [f.uid, f.kind, f.unit_id, f.side, f.x, f.health, f.max_health, f.cooldown,
				f.state, str(f.alive)])
	for p in projectiles:
		var target = p.get("target", null)
		lines.append("projectile side=%d x=%.4f damage=%.4f target_uid=%d" % [
			int(p["side"]), float(p["x"]), float(p["damage"]),
			target.uid if target != null else -1])
	return lines


func state_fingerprint() -> String:
	## The digest of the state as it stands now. Equal across runs and across processes for the
	## same seed and the same sequence of calls; a change to the rules that alters the match
	## changes it.
	return "\n".join(state_lines()).sha256_text()
