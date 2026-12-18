extends SceneTree

## Capture a screenshot of a real, rendered frame (REQ-C04, D02, D03, E02).
##
## A headless run cannot produce this: it has no rasteriser, so `get_image()` returns
## nothing meaningful. This script runs with a window, advances the real battle simulation,
## lets the engine draw, and writes a PNG.
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --path game \
##       --script res://tests/capture.gd -- --scene=battle --out=reports/gameplay_screenshot.png --sim=45
##
## Arguments:
##   --scene=menu|credits|battle   which scene to capture (default: battle)
##   --out=PATH            output file, relative to the project's parent directory
##   --sim=SECONDS         simulated match time before the capture (default: 45)
##   --era=INDEX           advance both sides to this era index before the capture (default: -1,
##                         which lets the AI climb on its own)
##   --camera=FRACTION     pan the view to this share of the lane (0 = your base, 1 = theirs)
##   --lineup=N            place one unit of each of the era's first N roles for both sides, so a
##                         frame shows the roster's silhouettes and their facing side by side
##   --supplies=N          top the player's gold up to N just before the frame, so a screenshot
##                         can show the recruitment cards in their affordable state instead of
##                         the disabled plate a spent-out AI leaves behind
##   --turrets=N           build N turrets on each side's base tower and hold the frame while one
##                         of them is firing, so the mounted slots and their shots are visible
##   --eraup=INDEX         advance the PLAYER to this era index at the very end of the
##                         build, so the frame catches the era-up celebration banner
##                         (issue #235) still up; --enemyup=INDEX does the same for the
##                         enemy warning variant
##   --sell-mode=1        open the turret sell-choice sheet; with --turrets=3 it buys the three
##                         distinct choices for the selection screenshot

var _release := false
var _target: String = "battle"
var _out: String = "reports/gameplay_screenshot.png"
var _sim_seconds: float = 45.0
var _era: int = -1
var _lineup: int = 0
## The camera's share of the lane, or -1 for "leave the view where the match put it". The
## frame is captured a couple of engine frames after the build, and those frames pan the view
## from the mouse if it happens to sit at a window edge; a capture that has steered the camera
## must therefore re-apply it last, and 0.0 is a real position (the left limit), not "unset".
var _camera: float = -1.0
var _frames: int = 0
## Fire the player's era special before the frame is taken and advance that many simulation
## seconds into its cinematic (issue #237: 0.7 build-up, ~2.8 mid-descent, ~4.05 impact,
## ~5.0 aftermath at the shipped phase lengths), so one screenshot can show the ability at
## the phase being checked instead of a button that is charged. -1 does not fire it.
## `--special=1` keeps the old shoot.ps1 spelling working, now meaning one second in.
var _special_after: float = -1.0
## The player's gold just before the capture; -1 leaves the match's own economy alone.
var _supplies: float = -1.0
## Turrets to build on each side before the capture, so a frame can show the slots on the base
## tower and a mounted turret firing. 0 builds none.
var _turrets: int = 0
var _sell_mode: bool = false
var _paused: bool = false
var _hud_log: bool = false
var _end: String = ""
var _settings: bool = false
var _eraup: int = -1
var _enemyup: int = -1
var _battle: Battle = null


func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg == "--release":
			_release = true
			seed(4)
		elif arg.begins_with("--scene="):
			_target = arg.split("=")[1]
		elif arg.begins_with("--out="):
			_out = arg.split("=")[1]
		elif arg.begins_with("--sim="):
			_sim_seconds = float(arg.split("=")[1])
		elif arg.begins_with("--era="):
			_era = int(arg.split("=")[1])
		elif arg.begins_with("--lineup="):
			_lineup = int(arg.split("=")[1])
		elif arg.begins_with("--camera="):
			_camera = float(arg.split("=")[1])
		elif arg.begins_with("--special="):
			_special_after = float(arg.split("=")[1])
		elif arg.begins_with("--supplies="):
			_supplies = float(arg.split("=")[1])
		elif arg.begins_with("--turrets="):
			_turrets = int(arg.split("=")[1])
		elif arg.begins_with("--sell-mode="):
			_sell_mode = int(arg.split("=")[1]) != 0
		elif arg.begins_with("--paused="):
			_paused = int(arg.split("=")[1]) != 0
		elif arg.begins_with("--hud-log="):
			_hud_log = int(arg.split("=")[1]) != 0
		elif arg.begins_with("--end="):
			_end = arg.split("=")[1]
		elif arg.begins_with("--settings="):
			_settings = int(arg.split("=")[1]) != 0
		elif arg.begins_with("--eraup="):
			_eraup = int(arg.split("=")[1])
		elif arg.begins_with("--enemyup="):
			_enemyup = int(arg.split("=")[1])


func _process(_delta: float) -> bool:
	_frames += 1
	if _frames == 1:
		if _release:
			root.gui_disable_input = true
		_build()
		if _release and _target == "battle" and not _hold_release_frame():
			push_error("Release scene or animation unavailable")
			quit(1)
		return false
	if _frames == 3:
		# The engine has now drawn the built scene at least once.
		var image := root.get_texture().get_image()
		var path := ProjectSettings.globalize_path("res://").path_join("../").path_join(_out)
		path = path.simplify_path()
		var error := image.save_png(path)
		if error == OK:
			print("captured %s (%dx%d)" % [path, image.get_width(), image.get_height()])
		else:
			print("capture failed: error %d" % error)
		return true
	return false


func _build() -> void:
	if _target == "menu":
		var scene: PackedScene = load("res://scenes/main_menu.tscn")
		var menu := scene.instantiate()
		if _release:
			menu.set("_settings_path", "res://tests/unused_release_settings.json")
		root.add_child(menu)
		if _settings and menu.has_method("open_settings"):
			menu.open_settings()
		return
	if _target == "credits":
		var credits: PackedScene = load("res://scenes/credits.tscn")
		root.add_child(credits.instantiate())
		return
	var packed: PackedScene = load("res://scenes/battle.tscn")
	var node := packed.instantiate()
	var battle := node as Battle
	# A poster is a still of the roster, so the match's AI stays off for one: left on, it fires
	# its era special within the first ticks, which puts a strike column and a damage number
	# over the very silhouettes the frame exists to show (measured on the first render of
	# reports/screenshots/overnight_unit_lineup.png).
	var poster_mode: bool = _release or _lineup >= 9
	battle.setup({"seed": 4, "player_ai": not poster_mode, "enemy_ai": not poster_mode,
		"no_hud": false, "reduced_motion": _release})
	root.add_child(battle)
	_battle = battle
	# A chosen era, so a capture can show the third age without playing through two of them.
	# The advance goes through the battle's own API, so a base that scales its health or a
	# roster that unlocks more units behaves exactly as it does in a match.
	if _era >= 0:
		for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
			battle.economy[side]["supplies"] = 100000.0
			battle.economy[side]["experience"] = 100000.0
			while battle.era_index(side) < _era:
				if not battle.advance_era(side):
					break
		# Spend the banked economy again so the capture shows a field with units on it.
		for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
			battle.economy[side]["supplies"] = 200.0
			battle.economy[side]["experience"] = 0.0
	if _release and _end == "":
		var offset := 200.0
		for unit_id in battle.data.roster(_era):
			if int(battle.data.unit(unit_id)["era_index"]) != _era:
				continue
			var center := battle.lane_width() * 0.5
			battle.spawn_unit_at(Battle.SIDE_PLAYER, unit_id, center - offset)
			battle.spawn_unit_at(Battle.SIDE_ENEMY, unit_id, center + offset)
			offset += 130.0
	# A lineup poster: the era's roles standing on both sides of the lane with nobody fighting,
	# so a frame can be read for silhouette, size and facing. Spawned through the battle's own
	# spawn path, so what is captured is what a match draws.
	if _lineup >= 9:
		# The whole prototype roster on one poster: three units in each of the three eras, in era
		# order, so a single frame can be read for silhouette, relative size and facing across
		# every unit the game ships (docs/GAME_DESIGN_SPEC.md §2).
		#
		# A unit is taken from its own era - `roster()` also returns everything unlocked before
		# it - and a role slot the splash promotion emptied is filled from that era's leftovers.
		# The promotion is why this pass is not enough on its own: `arcane_alchemist` has a
		# splash radius above the siege threshold, so `unit_role()` calls it a siege unit, its
		# era's ranged slot stays empty and the siege slot is already taken by `arcane_automaton`.
		# The poster then carried eight ids and a frame meant to show the nine shipped units
		# showed eight.
		var poster: Array = []
		for era in range(3):
			var era_units: Array = []
			for unit_id in battle.data.roster(era):
				if int(battle.data.unit(unit_id).get("era_index", -1)) == era:
					era_units.append(unit_id)
			for role in ["melee", "ranged", "siege"]:
				for unit_id in era_units:
					if battle.data.unit_role(unit_id) == role and not poster.has(unit_id):
						poster.append(unit_id)
						break
			for unit_id in era_units:
				if not poster.has(unit_id):
					poster.append(unit_id)
		var poster_gap := 105.0
		for index in range(poster.size()):
			battle.spawn_unit_at(Battle.SIDE_PLAYER, poster[index],
				float(battle._bounds.get("player_spawn_x", 150.0)) + index * poster_gap)
		print("poster: %s" % str(poster))
	elif _lineup > 0:
		var roster: Array = []
		var current_era := battle.era_index(Battle.SIDE_PLAYER)
		for unit_id in battle.data.roster(current_era):
			if int(battle.data.unit(unit_id).get("era_index", -1)) == current_era:
				roster.append(unit_id)
		var chosen: Array = []
		for role in ["melee", "ranged", "siege"]:
			for unit_id in roster:
				if String(battle.data.unit(unit_id).get("role", "")) == role and not chosen.has(unit_id):
					chosen.append(unit_id)
					break
		chosen = chosen.slice(0, _lineup)
		var gap := 150.0
		for index in range(chosen.size()):
			battle.spawn_unit_at(Battle.SIDE_PLAYER, chosen[index],
				float(battle._bounds.get("player_spawn_x", 150.0)) + index * gap)
			battle.spawn_unit_at(Battle.SIDE_ENEMY, chosen[index],
				float(battle._bounds.get("enemy_spawn_x", 1130.0)) - index * gap)
		print("lineup: %s" % str(chosen))
	# Advance the real simulation so the capture shows combat, not two bases staring at an
	# empty field. _process on the battle advances the state and syncs the views.
	var step := 1.0 / 60.0
	var elapsed := 0.0
	while elapsed < _sim_seconds and not battle.ended:
		battle._process(step)
		# Hold the era the capture asked for. Both sides climb on their own during the
		# simulated time - a frame meant to show the first era's plate was captured showing
		# the second one - so the experience that reaches the next era is cleared once the
		# target is reached. A harness rule, not a game rule: a match is unaffected.
		if _era >= 0:
			for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
				if battle.era_index(side) >= _era:
					battle.economy[side]["experience"] = 0.0
		elapsed += step
	if _turrets > 0:
		# A turret frame: one turret per slot on each base tower, placed after the match has
		# been simulated so the frame shows intact mounts, then one target per turret inside
		# its range. The frame is taken a few ticks after the first of them fires, which is the
		# only moment that proves a mounted turret actually shoots.
		for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
			battle.economy[side]["supplies"] = 100000.0
			for i in range(_turrets):
				battle.buy_turret(side, i if _sell_mode else 0)
		if not _sell_mode:
			for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
				var foe: int = Battle.SIDE_ENEMY if side == Battle.SIDE_PLAYER else Battle.SIDE_PLAYER
				var roster: Array = battle.data.roster(battle.era_index(foe))
				var toward := 1.0 if side == Battle.SIDE_PLAYER else -1.0
				for turret in battle.turrets_of(side):
					battle.spawn_unit_at(foe, String(roster[0]), float(turret.x) + toward * 170.0)
			var slots: int = 0
			# The frame is about the player's tower, so the shot that matters is the player's: a
			# frame is only proof of a mounted turret firing when the shot in it belongs to a mount
			# the camera can see, and when it has left the muzzle far enough to be seen at all.
			var mounts: Dictionary = {}
			for turret in battle.turrets_of(Battle.SIDE_PLAYER):
				mounts[float(turret.fire_y)] = float(turret.x)
				slots += 1
			var travel := 110.0
			for i in range(400):
				battle._process(step)
				var away := false
				for shot in battle.projectiles:
					if int(shot["side"]) != Battle.SIDE_PLAYER:
						continue
					for y in mounts:
						if absf(float(shot["y"]) - float(y)) < 0.5 							and absf(float(shot["x"]) - float(mounts[y])) >= travel:
							away = true
				if away:
					break
			var flying: Array = []
			for shot in battle.projectiles:
				flying.append("%d@%0.0f,%0.0f" % [int(shot["side"]), float(shot["x"]),
					float(shot["y"])])
			print("turrets: %d player slots, shots in flight %s" % [slots, str(flying)])
	if _supplies >= 0.0:
		battle.economy[Battle.SIDE_PLAYER]["supplies"] = _supplies
		if battle.hud != null:
			battle.hud._refresh()
		print("gold topped up to %0.0f" % _supplies)
	if _sell_mode and battle.hud != null:
		battle.hud.handle_key_code(KEY_E)
		battle.hud._refresh()
		print("sell mode open: %s entries=%d" % [str(battle.hud.sell_mode_open()),
			battle.hud.sell_mode_entries().size()])
	if _special_after >= 0.0:
		# Give the player's side what an ability costs and what it needs charged, then fire it
		# through the public call the button uses and advance into the cinematic phase the
		# caller asked for. The frame is frozen right after, so the phase on screen is the
		# phase that was stepped to.
		battle.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
		battle.economy[Battle.SIDE_PLAYER]["special_cooldown"] = 0.0
		var fired: bool = battle.use_special(Battle.SIDE_PLAYER)
		print("special fired: %s" % str(fired))
		var special_elapsed := 0.0
		while special_elapsed < _special_after and not battle.ended:
			battle._process(step)
			special_elapsed += step
			# Hold the captured era through the special too: the impact's own XP must not
			# advance a side mid-sequence and era-clear the victims the frame is about.
			if _era >= 0:
				for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
					if battle.era_index(side) >= _era:
						battle.economy[side]["experience"] = 0.0
		print("special phase advanced %.2fs" % special_elapsed)
	if _camera >= 0.0:
		battle.set_camera_x(battle.camera_min()
			+ (battle.camera_max() - battle.camera_min()) * clampf(_camera, 0.0, 1.0))
		battle._apply_camera()
	if _hud_log and battle.hud != null:
		# Issue #246: deterministic HUD evidence with the log populated in both states.
		battle.hud._dismiss_first_run_hint()
		for index in range(BattleHud.EVENT_LOG_LINES):
			battle.hud._log_event("Era reached: Evidence Age %d" % (index + 1))
		battle.hud._era_cue_label.text = "EVIDENCE AGE REACHED — SPECIAL UNLOCKED"
		battle.hud._era_cue_timer = 60.0
		battle.hud._era_cue.visible = true
		battle.hud._refresh()
	if _end != "":
		var target_side := Battle.SIDE_ENEMY if _end == "victory" else Battle.SIDE_PLAYER
		var target_base := battle.base_of(target_side)
		if target_base != null:
			battle.force_damage(target_base, target_base.max_health * 2.0,
				Battle.SIDE_PLAYER if target_side == Battle.SIDE_ENEMY else Battle.SIDE_ENEMY)
		if battle.hud != null:
			battle.hud._refresh()
	elif _paused:
		if not battle.paused:
			battle.toggle_pause()
		if battle.hud != null:
			battle.hud._refresh()
	# The era-up moment (issue #235) goes last, after the simulated time, so the
	# celebration banner / enemy warning is still up when the frame is grabbed a
	# couple of engine frames later. The advance goes through the battle's own API.
	if _eraup >= 0:
		battle.economy[Battle.SIDE_PLAYER]["experience"] = 1000000.0
		while battle.era_index(Battle.SIDE_PLAYER) < _eraup:
			if not battle.advance_era(Battle.SIDE_PLAYER):
				break
		print("eraup: player at era %d, banner visible %s" % [
			battle.era_index(Battle.SIDE_PLAYER),
			str(battle.hud != null and battle.hud._era_banner.visible)])
	if _enemyup >= 0:
		battle.economy[Battle.SIDE_ENEMY]["experience"] = 1000000.0
		while battle.era_index(Battle.SIDE_ENEMY) < _enemyup:
			if not battle.advance_era(Battle.SIDE_ENEMY):
				break
		print("enemyup: enemy at era %d, warning visible %s" % [
			battle.era_index(Battle.SIDE_ENEMY),
			str(battle.hud != null and battle.hud._era_warning.visible)])
	# Freeze the match for the grab. A capture is a still, and a node that keeps processing
	# between the build and the grab pans the view from wherever the mouse happens to sit and
	# advances the fight past the moment the frame exists to show.
	battle.set_process(false)
	print("simulated %ss: %s" % [str(elapsed), JSON.stringify(battle.snapshot())])


func _hold_release_frame() -> bool:
	if _battle == null or _battle.hud == null:
		return false
	if _turrets > 0:
		return not _battle.ended
	if _end != "":
		return _battle.ended and _battle.result == _end
	# Manual battle ticks advance the simulation, but AnimatedSprite2D uses engine time.
	for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
		var units := _battle.units_of(side)
		if _battle.era_index(side) != _era or units.size() != 3:
			return false
		for unit in units:
			var sprite: AnimatedSprite2D = unit.anim
			if sprite == null or not sprite.is_playing() or sprite.animation != "walk":
				return false
			var count := sprite.sprite_frames.get_frame_count("walk")
			if count < 3 or sprite.get_playing_speed() <= 0.0:
				return false
			sprite.pause()
			sprite.frame = floori(count * 0.5)
	return not _battle.ended
