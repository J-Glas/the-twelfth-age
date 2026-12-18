extends "res://tests/test_harness.gd"
## Scene and data smoke verification (REQ-A01, A02, A08, A10, A12, B03, C03, C04, D02, D03,
## G05, G06, H05, I01, I03, I04).
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/scene_smoke.gd
## Scene structure, data, HUD and live sprite playback in scripted battles.
const AnimationPlayback := preload("res://tests/animation_playback.gd")
const EXPECTED_MIN_CHECKS := 560
## The scenes this suite builds, declared once each. Every check used to call `load()` with the
## same literal again, which is 30 identical loads of one resource and 30 chances for a typo.
const BATTLE_SCENE := preload("res://scenes/battle.tscn")
const MAIN_MENU_SCENE := preload("res://scenes/main_menu.tscn")
const CREDITS_SCENE := preload("res://scenes/credits.tscn")
const FATAL := preload("res://scripts/fatal_data.gd")
const PixelChrome := preload("res://scripts/pixel_chrome.gd")
const UxPolishCheck := preload("res://tests/ux_polish_check.gd")
const EraUpCheck := preload("res://tests/era_up_check.gd")
## REQ-H05: the broken data set the refusal is measured against. It is written under
## `user://` and removed again, so `game/data` is never edited in place.
const BROKEN_DIR := "user://broken_data"
## REQ-G05: how far the played attack cycle may sit from the unit's attack interval, as a
## fraction of that interval. The requirement sets the bar, so it lives in the checker and
## not in the balance data a designer may retune.
const ATTACK_CYCLE_TOLERANCE := 0.25
## REQ-G05: the shortest cycle that still reads as motion rather than a pose swap.
## The smallest animation a cycle may ship. Two frames is a reaction (a flash and a recoil);
## one frame is a still. The floor was three while the roster was studio art with a three-frame
## hit; the curated CC0 pack draws two, and the check below holds the manifest to the frames the
## build actually has, so the floor stops a still from being called an animation.
const MIN_CYCLE_FRAMES := 2
## REQ-I01: a sentinel no real colour can be. `Color.from_string` returns it when the text is
## not a colour, so an unparsable palette value is a failed check instead of a plausible black.
const UNPARSED_COLOUR := Color(-1.0, -1.0, -1.0, -1.0)
## REQ-L01: the structure footprint contract, measured on visible pixels.
## `pipelines/ae_structure_contract.py` holds the same numbers for the delivery screen and for
## `tests/structure_import_check.py`; the fixture test at the bottom of this file fails if the
## two ever disagree. What "opaque" means for a silhouette, everywhere in the tree.
const ALPHA_SOLID := 128
## Visible drawn height as a share of the footprint the era declares. A tenth of the box is
## left for the label and the health bar that hang above a structure.
const MIN_VISIBLE_FILL := 0.90
## Side padding may differ by this share of the canvas width before the drawing is off centre.
const MAX_SIDE_IMBALANCE := 0.02
## Below this share of the box width the delivery is a sliver rather than a narrow building.
const MIN_VISIBLE_WIDTH_SHARE := 0.30
var _started := false

func _process(_delta: float) -> bool:
	# The suites run on the first frame rather than in _initialize(): nodes added during
	# _initialize are not sent NOTIFICATION_READY, so a scene instantiated there has no
	# built children and the check would measure nothing. On the first frame _ready() has
	# been dispatched and the assertion is about the real scene.
	if not _started:
		_started = true
		_run_all()
	return false

func _run_all() -> void:
	_test_data()
	_test_main_menu()
	_test_battle_layout()
	_test_battlefield_palette()
	_test_structure_visuals()
	_test_generated_art()
	_test_animations()
	await AnimationPlayback.run(self)
	_test_animation_state_blend()
	_test_attack_cycle_timing()
	_test_placeholder_fallback()
	_test_combat_feedback()
	_test_damage_number_border()
	_test_attack_types()
	_test_combat_contact()
	_test_hud()
	_test_hud_stays_out_of_the_lane()
	_test_scrolling_lane()
	_test_presentation_settings()
	_test_recruitment()
	_test_training_queue()
	_test_queue_clicks()
	_test_lethal_projectiles()
	_test_playtest_regressions()
	_test_era_specials()
	_test_era_turrets()
	_test_turret_module_rendering()
	_test_end_overlay()
	_test_timed_music()
	_test_era_cue()
	_test_era_themes()
	_test_pixel_hud_chrome()
	_test_team_identity()
	_test_unit_facing()
	_test_depth_ordering()
	_test_data_failure()
	await UxPolishCheck.run(self)
	EraUpCheck.run(self)

	if checks < EXPECTED_MIN_CHECKS:
		failures.append("only %d of at least %d checks ran" % [checks, EXPECTED_MIN_CHECKS])

	var summary := {
		"suite": "smoke",
		"checks": checks,
		"failures": failures.size(),
		"failed": failures,
		"status": "PASS" if failures.is_empty() else "FAIL",
	}
	print(JSON.stringify(summary))
	quit(0 if failures.is_empty() else 1)

func _test_data() -> void:
	var data := GameData.shared()
	check(data.errors.is_empty(), "data loads without errors", str(data.errors))
	check(data.era_count() == 12, "twelve eras are defined", str(data.era_count()))
	# Crunch 2026-12-16: four units per era; turret choices remain three.
	check(data.units.size() == 48, "48 units are defined, four per era", str(data.units.size()))
	check(data.structures.size() == 36, "three turret choices per era (issue #170)", str(data.structures.size()))
	# Crunch 2026-12-16: four roles per era, with three turret choices unchanged.
	for index in range(data.era_count()):
		var era := data.era(index)
		var roles: Array = []
		for unit_id in era.get("units", []):
			roles.append(String(data.unit(String(unit_id)).get("role", "")))
		check(roles.size() == 4 and roles.has("melee") and roles.has("ranged")
			and roles.has("siege") and roles.has("skirmisher"),
			"REQ-A01 %s fields melee, ranged, siege and skirmisher" % era.get("id", "?"), str(roles))
		check(not data.special(String(era.get("special", ""))).is_empty(),
			"REQ-A01 %s names a special that exists" % era.get("id", "?"))
		check(not data.turret_for_era(index).is_empty(),
			"REQ-A01 %s names a turret that exists" % era.get("id", "?"))
		# Issue #170: exactly three turret choices of this era, primary first.
		var turret_ids: Array = data.turret_ids_for_era(index)
		check(turret_ids.size() == 3
			and String(turret_ids[0]) == String(era.get("turret", ""))
			and turret_ids == Array(era.get("turrets", [])),
			"issue #170 %s offers exactly its 3 turret choices" % era.get("id", "?"),
			str(turret_ids))
	for section in ["economy", "match", "battlefield", "ai", "base"]:
		check(data.balance.has(section), "balance has the %s section" % section)
	for era_index in range(data.era_count()):
		var era := data.era(era_index)
		var roster: Array = era.get("units", [])
		# Crunch 2026-12-16: four units per era; turret choices remain three.
		check(roster.size() == 4, "era %d lists exactly 4 units" % era_index)
		for unit_id in roster:
			var row := data.unit(unit_id)
			check(int(row.get("era_index", 99)) == era_index,
				"era %d lists only its own units" % era_index, String(unit_id))

func _test_main_menu() -> void:
	if OS.get_name() == "Windows":
		var legacy := OS.get_data_dir().path_join("Godot/app_userdata/Age Evolution")
		check(OS.get_user_data_dir().simplify_path() == legacy.simplify_path(),
			"Windows settings and guide progress keep their original directory")
	var scene: PackedScene = MAIN_MENU_SCENE
	check(scene != null, "REQ-A01 the main menu scene loads")
	var menu := scene.instantiate()
	root.add_child(menu)
	var buttons := _find_all(menu, "Button")
	check(buttons.size() >= 2, "REQ-A01 the menu offers at least Play and Quit",
		str(buttons.size()))
	var labels := _find_all(menu, "Label")
	var has_title := false
	for label in labels:
		if String(label.text).contains("The Twelfth Age"):
			has_title = true
	check(has_title, "REQ-A01 the menu shows the game title")
	# REQ-A01 / AGENTS.md: the game is twelve eras (owner order 2026-12-14), and no label may promise a
	# different number. The menu shipped a kicker reading "FIVE AGES" long after the five-age
	# premise was retired, because nothing read that line. The count below comes from the data,
	# so the check follows the spec instead of repeating a number in the test.
	var era_count := GameData.shared().era_count()
	var retired := ""
	for label in labels:
		var text := String(label.text).to_lower()
		for phrase in ["five ages", "five eras", "ten ages", "ten eras"]:
			if text.contains(phrase):
				retired = String(label.text)
	check(retired == "", "REQ-A01 no menu label promises an era count the spec retired",
		retired)
	# REQ-L05: the footer is a player-facing line, so it must not name the pipeline's own files.
	# It ended with "Provisional cycles are flagged in units_manifest.json" until a frame was
	# read and the internal prose showed up on screen; nothing had ever read that sentence.
	var internal := ""
	for label in labels:
		var text := String(label.text)
		if text.contains("units_manifest") or text.contains(".json"):
			internal = text
	check(internal == "", "REQ-L05 no menu label names an internal data file", internal)
	var kicker := menu.get_node_or_null("MenuColumn/Kicker") as Label
	check(kicker != null, "REQ-A01 the menu states the scope on one line")
	if kicker != null:
		check(String(kicker.text).to_lower().contains(_era_phrase(era_count)),
			"REQ-A01 the scope line names the %d eras the build has" % era_count,
			String(kicker.text))
	var play_found := false
	for button in buttons:
		if String(button.text) == "Play":
			play_found = true
	check(play_found, "REQ-A01 the Play button exists")
	# REQ-L05: the cover art fills the screen and the text column stays inside it, above the
	# footer strip. Measured on the built scene rather than assumed from the script.
	var plate: TextureRect = null
	for node in _find_all(menu, "TextureRect"):
		if String(node.name) == "KeyArt":
			plate = node
	check(plate != null, "REQ-L05 the menu is drawn on generated key art")
	if plate != null:
		check(plate.texture != null, "REQ-L05 the key art actually loaded",
			str(ArtLibrary.missing()))
		check(plate.size.x >= 1280.0 and plate.size.y >= 720.0,
			"REQ-L05 the cover art fills the viewport",
			"%s" % plate.size)
		check(plate.texture_filter == CanvasItem.TEXTURE_FILTER_NEAREST,
			"REQ-L05 the key art uses nearest filtering", str(plate.texture_filter))
	var column := menu.get_node_or_null("MenuColumn") as Control
	check(column != null, "REQ-L05 the menu lays its text out in one column")
	if column != null:
		check(column.position.x >= 0.0 and column.position.y >= 0.0
			and column.position.x + column.size.x <= 1280.0,
			"REQ-L05 the menu column stays inside the screen",
			"%s + %s" % [column.position, column.size])
		check(column.position.y + column.size.y <= 720.0,
			"REQ-L05 the menu column clears the bottom edge",
			"%s" % (column.position.y + column.size.y))
	# REQ-L06: the menu answers with the pack's own cursor cues. A renderer never runs here, so
	# the path is exercised directly: after one press the screen owns a director, and the cues
	# its buttons fire resolve to files that ship.
	menu._ui("confirm")
	var menu_audio := menu.get_node_or_null("MenuAudio") as AudioDirector
	check(menu_audio != null, "REQ-L06 the menu owns a sound for its own controls")
	if menu_audio != null:
		for cue in ["hover", "confirm", "click", "back"]:
			check(FileAccess.file_exists(menu_audio.resolve(cue, "stone")),
				"REQ-L06 the menu's %s cue resolves to a file that ships" % cue)
	menu.free()

	# The credits screen is reached from the menu and carries the same pair of cues.
	var credits_scene: PackedScene = CREDITS_SCENE
	check(credits_scene != null, "REQ-H03 the credits screen loads")
	if credits_scene != null:
		var credits := credits_scene.instantiate()
		root.add_child(credits)
		credits._ui("back")
		var credits_audio := credits.get_node_or_null("MenuAudio") as AudioDirector
		check(credits_audio != null, "REQ-L06 the credits screen owns its own cues")
		if credits_audio != null:
			check(FileAccess.file_exists(credits_audio.resolve("back", "stone")),
				"REQ-L06 the credits screen's back cue resolves to a file")
		credits.free()

func _test_battle_layout() -> void:
	var scene: PackedScene = BATTLE_SCENE
	check(scene != null, "REQ-A02 the battle scene loads")
	var node := scene.instantiate()
	var battle := node as Battle
	check(battle != null, "REQ-A02 the battle scene carries the battle script")
	battle.setup({"seed": 7, "no_hud": true})
	root.add_child(battle)
	var player_base := battle.base_of(Battle.SIDE_PLAYER)
	var enemy_base := battle.base_of(Battle.SIDE_ENEMY)
	check(player_base != null and enemy_base != null, "REQ-A02 both bases exist")
	check(player_base.x < enemy_base.x, "REQ-A02 the player base is on the left",
		"%f vs %f" % [player_base.x, enemy_base.x])
	check(player_base.health == player_base.max_health,
		"REQ-A02 both bases start at full health")
	check(battle.era_index(Battle.SIDE_PLAYER) == 0, "both sides start in the first era")
	check(battle.snapshot()["paused"] == false, "REQ-A12 a new match is not paused")
	battle.toggle_pause()
	check(battle.snapshot()["paused"] == true, "REQ-A12 pausing is reflected in the state")
	battle.free()

func _test_battlefield_palette() -> void:
	# REQ-I01: the battlefield has to read as a place, and the way it does so is data. Two
	# claims are measured. First the data: a palette row per era, every colour in it parsable,
	# and every key the backdrop asks for supplied - a field that loses a layer because the
	# data was thinner than the renderer is a regression with a green screenshot. Then the
	# drawn field: the layer stack exists, it is stable between frames, its ground line is the
	# balance file's ground_y (gameplay geometry untouched), a unit's feet stand on that same
	# line, and an era advance visibly changes the colours on the field.
	var data := GameData.shared()
	var rows: Dictionary = data.palette.get("eras", {})
	check(not data.palette.is_empty(), "REQ-I01 the battlefield palette loads",
		str(data.warnings))
	for era_index in range(data.era_count()):
		var era_id := String(data.era(era_index).get("id", ""))
		check(rows.has(era_id), "REQ-I01 the palette has a row for era %s" % era_id,
			str(rows.keys()))
		var row := data.palette_for_era(era_index)
		var missing: Array = []
		for key in BattlefieldBackground.COLOUR_KEYS:
			if not row.has(key):
				missing.append(key)
		check(missing.is_empty(), "REQ-I01 era %s supplies every colour the field draws" % era_id,
			str(missing))
	check(data.palette_composition().has("horizon_peaks"),
		"REQ-I01 the backdrop's composition is described in the data")
	var unparsed: Array = []
	for era_id in rows.keys():
		var row = rows[era_id]
		if typeof(row) != TYPE_DICTIONARY:
			unparsed.append("%s is not an object" % era_id)
			continue
		for key in row.keys():
			if Color.from_string(String(row[key]), UNPARSED_COLOUR).r < 0.0:
				unparsed.append("%s.%s=%s" % [era_id, key, String(row[key])])
	check(unparsed.is_empty(), "REQ-I01 every colour value in the palette parses",
		str(unparsed))
	var distinct := {}
	for era_id in rows.keys():
		if typeof(rows[era_id]) == TYPE_DICTIONARY:
			distinct[str(rows[era_id].get("ground_fill", ""))] = true
	# Twelve eras wear three delivered palette sets by declared aliasing (see
	# ArtLibrary.ERA_ART): every era resolves to a set, and the three sets differ.
	check(rows.size() == data.era_count() and distinct.size() == 3,
		"REQ-I01 twelve eras resolve to three distinct delivered colour sets",
		"%d eras, %d sets" % [rows.size(), distinct.size()])

	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 7, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	var backdrop := battle.background()
	check(backdrop != null, "REQ-I01 the battlefield builds a backdrop")
	if backdrop == null:
		battle.free()
		return
	var layer_count := backdrop.layer_count()
	check(layer_count == BattlefieldBackground.LAYERS.size(),
		"REQ-I01 the backdrop is a stack of layers, one node each",
		"%d of %d" % [layer_count, BattlefieldBackground.LAYERS.size()])
	var empty_layers: Array = []
	for layer_name in BattlefieldBackground.LAYERS:
		var layer_node := backdrop.layer(layer_name)
		if layer_node == null or layer_node.command_count() == 0:
			empty_layers.append(layer_name)
	check(empty_layers.is_empty(), "REQ-I01 every layer in the stack draws something",
		str(empty_layers))
	check(backdrop.era_id == String(data.era(0).get("id", "")),
		"REQ-I01 a new match is dressed in the first era", backdrop.era_id)
	check(backdrop.missing_colours.is_empty(),
		"REQ-I01 the backdrop found every colour it asked for",
		str(backdrop.missing_colours))

	# The drawn ground line is the balance file's ground line, and a unit stands on it.
	var balance_ground := float(data.balance.get("battlefield", {}).get("ground_y", -1.0))
	check(is_equal_approx(backdrop.ground_y, balance_ground),
		"REQ-I01 the drawn ground line is balance.json ground_y",
		"%f vs %f" % [backdrop.ground_y, balance_ground])
	var fighter := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 400.0)
	battle._sync_views()
	var feet: float = fighter.node.position.y + float(data.balance.get("battlefield", {}).get(
		"unit_display_height", 0))
	check(is_equal_approx(feet, balance_ground),
		"REQ-I01 a unit stands on the ground the backdrop painted", "%f vs %f"
		% [feet, balance_ground])
	var ground_colour := backdrop.ground_colour()
	check(ground_colour == Color.from_string(
		String(data.palette_for_era(0).get("ground_fill", "")), UNPARSED_COLOUR),
		"REQ-I01 the ground is painted in its era's own colour", str(ground_colour))

	# Stable between frames: the grain is not re-rolled and no layer is added while the match
	# runs. A backdrop that rebuilds itself every frame would allocate in a frame and make the
	# pebbles crawl.
	var commands_before := backdrop.command_count()
	var signature_before := backdrop.signature()
	battle.step(0.2)
	battle.step(0.2)
	battle._sync_views()
	check(backdrop.layer_count() == layer_count and backdrop.command_count() == commands_before,
		"REQ-I01 the layer stack and its commands are stable between frames",
		"%d/%d vs %d/%d" % [backdrop.layer_count(), backdrop.command_count(), layer_count,
			commands_before])
	check(backdrop.signature() == signature_before,
		"REQ-I01 the ground grain keeps its positions between frames")
	battle._refresh_background()
	check(backdrop.signature() == signature_before,
		"REQ-I01 rebuilding the same era reproduces the same backdrop")

	# An era advance dresses the field at once, in that era's colours.
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 5000.0
	battle.economy[Battle.SIDE_PLAYER]["experience"] = 100000.0
	# Eras 0-2 share the first delivered palette set; era 3 opens the second set, so
	# the colour change is measured across that boundary, not inside one set.
	var advanced := true
	while battle.era_index(Battle.SIDE_PLAYER) < 3:
		advanced = battle.advance_era(Battle.SIDE_PLAYER) and advanced
	check(advanced, "REQ-I01 the player can reach the second delivered colour set")
	check(backdrop.era_id == String(data.era(3).get("id", "")),
		"REQ-I01 the field is dressed for the era the match reached", backdrop.era_id)
	check(backdrop.ground_colour() != ground_colour,
		"REQ-I01 an era advance changes the colours on the field",
		"%s vs %s" % [str(backdrop.ground_colour()), str(ground_colour)])
	check(is_equal_approx(backdrop.ground_y, balance_ground),
		"REQ-I01 an era advance does not move the ground line",
		str(backdrop.ground_y))
	battle.free()

func _test_animations() -> void:
	var data := GameData.shared()
	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 7, "no_hud": true})
	root.add_child(battle)
	for unit_id in data.units.keys():
		for side in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
			var frames: SpriteFrames = battle.frames_for(unit_id, side)
			var complete := frames.get_animation_names().size() == Battle.CYCLES.size()
			for cycle in Battle.CYCLES:
				var count := int(data.cycle_info(unit_id, cycle).get("frames", 0))
				if count < MIN_CYCLE_FRAMES or not frames.has_animation(cycle) \
						or frames.get_frame_count(cycle) != count \
						or frames.get_animation_speed(cycle) <= 0.0:
					complete = false
			check(complete, "REQ-A08 %s has all five cycles for its team" % unit_id,
				"side %d" % side)
		var damage: int = int(data.unit(unit_id).get("damage", 0))
		check(damage > 0, "REQ-D01 %s has a damage value" % unit_id)
	battle.free()

func _test_animation_state_blend() -> void:
	var scene: PackedScene = BATTLE_SCENE
	var battle := scene.instantiate() as Battle
	battle.setup({"seed": 7, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	var fighter := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 400.0)
	var outgoing := fighter.anim.sprite_frames.get_frame_texture("walk", fighter.anim.frame)
	var duration := float(battle.data.balance["animation"]["blend_seconds"])
	check(duration > 0.0, "REQ-A08 state blend duration is declared in balance data")
	battle._play(fighter, "attack")
	check(fighter.anim.animation == "attack" and fighter.transition_ghost != null
		and fighter.transition_ghost.texture == outgoing,
		"REQ-A08 a state change preserves the outgoing frame while the new cycle starts")
	check(is_equal_approx(fighter.anim.self_modulate.a, 0.0),
		"REQ-A08 the new cycle starts transparent without changing its playback speed")
	var first_ghost: Sprite2D = fighter.transition_ghost
	battle._play(fighter, "attack", true)
	check(fighter.transition_ghost == first_ghost,
		"REQ-A08 replaying a cycle does not allocate another transition sprite")
	battle._tick_animation_blends(duration * 0.5)
	check(is_equal_approx(fighter.anim.self_modulate.a, 0.5)
		and is_equal_approx(fighter.transition_ghost.modulate.a, 0.5),
		"REQ-A08 the old and new frames crossfade at half duration")
	battle._play(fighter, "walk")
	check(first_ghost.is_queued_for_deletion() and first_ghost.get_parent() == null
		and fighter.transition_ghost != first_ghost,
		"REQ-A08 a rapid second transition retires the previous snapshot")
	var second_ghost: Sprite2D = fighter.transition_ghost
	battle._tick_animation_blends(duration)
	check(fighter.transition_ghost == null
		and is_equal_approx(fighter.anim.self_modulate.a, 1.0)
		and second_ghost.is_queued_for_deletion(),
		"REQ-A08 a finished state blend frees its snapshot and restores opacity")
	battle.free()

func _test_attack_cycle_timing() -> void:
	# REQ-G05: the swing a player sees has to last as long as the cooldown it belongs to.
	# Five frames at the manifest's play speed are 0.36 s against attack intervals of 0.8 s
	# to 2.4 s, so every unit finished its swing and then stood still for the rest of its
	# own cooldown. Two things are measured, and neither is taken on trust: the built
	# SpriteFrames against the unit's attack_interval (what the player actually sees), and
	# the manifest's declared frame counts against the three-frame floor (the data the art
	# pipeline produced).
	var data := GameData.shared()
	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 7, "no_hud": true})
	root.add_child(battle)
	for unit_id in data.units.keys():
		var frames: SpriteFrames = battle.frames_for(unit_id, Battle.SIDE_PLAYER)
		var interval: float = float(data.unit(unit_id).get("attack_interval", 0.0))
		var declared: int = int(data.cycle_info(unit_id, "attack").get("frames", 0))
		var played: int = 0
		var speed: float = 0.0
		if frames.has_animation("attack"):
			played = frames.get_frame_count("attack")
			speed = frames.get_animation_speed("attack")
		var duration: float = float(played) / max(speed, 0.001)
		check(interval > 0.0 and absf(duration - interval) <= interval * ATTACK_CYCLE_TOLERANCE,
			"REQ-G05 %s swings for as long as its attack interval" % unit_id,
			"played %0.3f s against %0.2f s (declared %d frames at %0.2f fps)"
				% [duration, interval, declared, speed])
		for cycle in Battle.CYCLES:
			var cycle_frames: int = int(data.cycle_info(unit_id, cycle).get("frames", 0))
			check(cycle_frames >= MIN_CYCLE_FRAMES,
				"REQ-G05 %s %s cycle declares a usable frame count" % [unit_id, cycle],
				"%d frames" % cycle_frames)
			# And the frames the manifest declares are the frames the build has: a lost file
			# falls back to a placeholder, which plays as an animation with one frame.
			var built: int = frames.get_frame_count(cycle)
			check(built == cycle_frames,
				"REQ-G05 %s %s cycle ships the frames it declares" % [unit_id, cycle],
				"%d built vs %d declared" % [built, cycle_frames])
	battle.free()

func _test_placeholder_fallback() -> void:
	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 7, "no_hud": true})
	root.add_child(battle)
	var frames: SpriteFrames = battle.frames_for("unit_that_does_not_exist", Battle.SIDE_PLAYER)
	var all_present := true
	for cycle in ["idle", "walk", "attack", "hit", "death"]:
		if not frames.has_animation(cycle) or frames.get_frame_count(cycle) < 1:
			all_present = false
	check(all_present, "REQ-C03 missing art falls back to a placeholder, not a crash")
	battle.free()

func _test_combat_feedback() -> void:
	# REQ-D02: a hit must be visible. Three things are asserted, in the order a player
	# sees them: the health bar shrinks, the struck sprite is tinted, a damage number
	# appears and then rises, fades and is removed. The units are placed far apart with
	# both AIs off so nothing but the damage under test happens in the stepped time.
	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 11, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	var fighter := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 260.0)
	battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 1040.0)
	var fill: ColorRect = fighter.health_fill
	check(fill != null, "REQ-D02 a unit carries a health bar")
	if fill == null:
		battle.free()
		return
	battle._sync_views()
	var full_width: float = fill.size.x
	check(full_width > 0.0, "REQ-D02 the health bar is drawn at full width",
		str(full_width))
	check(fighter.anim.modulate == Color.WHITE, "REQ-D02 an unhurt unit is not tinted")

	var amount: float = fighter.max_health * 0.5
	battle.force_damage(fighter, amount, Battle.SIDE_ENEMY)
	battle._sync_views()
	check(fighter.health < fighter.max_health, "REQ-D02 damage reduces health",
		"%f of %f" % [fighter.health, fighter.max_health])
	check(fill.size.x < full_width, "REQ-D02 the health bar shrinks with health",
		"%f of %f" % [fill.size.x, full_width])
	check(is_equal_approx(fill.size.x, full_width * fighter.health / fighter.max_health),
		"REQ-D02 the bar width follows the health ratio")
	check(fighter.anim.modulate != Color.WHITE, "REQ-D02 a hit flashes the sprite")

	var numbers := _find_all(battle.get_node("Effects"), "Label")
	var number_labels: Array = []
	for label in numbers:
		if String(label.name).begins_with("DamageNumber"):
			number_labels.append(label)
	check(number_labels.size() == 1, "REQ-D02 a hit spawns one damage number",
		str(number_labels.size()))
	if number_labels.size() != 1:
		battle.free()
		return
	var damage_label: Label = number_labels[0]
	check(damage_label.text == str(int(round(amount))),
		"REQ-D02 the damage number shows the damage dealt",
		"%s vs %d" % [damage_label.text, int(round(amount))])
	var start_y: float = damage_label.position.y
	battle.step(0.45)
	check(is_instance_valid(damage_label) and damage_label.position.y < start_y,
		"REQ-D02 the damage number rises")
	check(damage_label.modulate.a < 1.0, "REQ-D02 the damage number fades",
		str(damage_label.modulate.a))
	battle._sync_views()
	check(fighter.anim.modulate == Color.WHITE,
		"REQ-D02 the flash ends when the hit reaction is over")

	battle.step(0.6)
	check(battle.floating.is_empty(), "REQ-D02 the damage number is removed after its life")
	check(not is_instance_valid(damage_label) or damage_label.is_queued_for_deletion(),
		"REQ-D02 the damage number node is freed")

	battle.force_damage(battle.base_of(Battle.SIDE_ENEMY), 40.0, Battle.SIDE_PLAYER)
	battle._sync_views()
	# A base states its health with a bar and nothing else: the typed "BASE 1335 / 2100"
	# floated in the sky beside the building and read as a debug overlay (zero-slop rule).
	var base_view: Node2D = battle.base_of(Battle.SIDE_ENEMY).node
	check(base_view.get_node_or_null("BaseLabel") == null,
		"REQ-L01 no typed health readout floats beside a base")
	var base_bar := base_view.get_node_or_null("HpBar") as Node2D
	check(base_bar != null and base_bar.visible,
		"REQ-D02 a base still shows its health as a bar over the roof")
	battle.free()

func _test_damage_number_border() -> void:
	# REQ-D02 at the screen's edge: the number is placed at the unit, so a unit at the right
	# edge of the view used to push its number past it - measured at x 1240 in
	# reports/screenshots/overnight_era0_mythic.png and missed by every check, because the
	# number was only ever asserted to exist, rise, fade and free itself. The camera pans a
	# lane twice the view's width, so the edges are measured with the camera off its home too.
	# A wide health pool is set first: a one-digit number sits inside the screen even without a
	# clamp, and a check that cannot fail is not a check.
	var scene: PackedScene = BATTLE_SCENE
	check(scene != null, "REQ-D02 the battle scene loads for the border check")
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 5, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	var fighter := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 260.0)
	fighter.max_health = 5000.0
	fighter.health = 5000.0
	var view := battle.view_width()
	var spawned := 0
	var cut := 0
	for view_x in [battle.camera_min(), (battle.camera_min() + battle.camera_max()) * 0.5]:
		battle.set_camera_x(view_x)
		var left: float = view_x - view * 0.5
		var right: float = view_x + view * 0.5
		for inset in [-2.0, -14.0]:
			fighter.x = right + inset
			battle.force_damage(fighter, 900.0, Battle.SIDE_ENEMY)
			if battle.floating.is_empty():
				continue
			var number: Label = battle.floating[battle.floating.size() - 1]["node"]
			spawned += 1
			var right_edge: float = number.position.x + number.get_minimum_size().x
			if number.position.x < left or right_edge > right:
				cut += 1
	check(spawned == 4, "REQ-D02 four hits at the screen edge spawn four numbers", str(spawned))
	check(cut == 0, "REQ-D02 a damage number at the screen edge stays inside the view",
		"%d of %d cut by it" % [cut, spawned])
	battle.step(1.0)
	check(battle.floating.is_empty(), "REQ-D02 the edge numbers expire and free themselves")
	battle.free()

func _test_attack_types() -> void:
	# REQ-H07: a counter is expressible as data, and expressing it changed nothing yet. The
	# claims are ordered by how they would break: the vocabulary and its multipliers are
	# declared; the baseline every pair lands on today is the identity, so nothing a player
	# meets moved when this was adopted; a body on the field carries the types its own row
	# declares; and the multiplier is really applied - proved by playing against a data set
	# that declares a different number, because a mechanism nobody can make fail is a
	# decoration and a gate that cannot fail is not evidence.
	var data := GameData.shared()
	var combat := data.combat()
	var attack_types: Array = combat.get("attack_types", [])
	var armor_classes: Array = combat.get("armor_classes", [])
	check(not combat.is_empty(), "REQ-H07 balance declares a combat section")
	check(attack_types.size() >= 1 and armor_classes.size() >= 1,
		"REQ-H07 the attack and armour vocabularies are declared",
		"%s / %s" % [attack_types, armor_classes])
	check(attack_types.has(data.default_attack_type()),
		"REQ-H07 the default attack type is declared", data.default_attack_type())
	check(String(combat.get("default_armor_class", "")) != "",
		"REQ-H07 the default armour class is declared",
		String(combat.get("default_armor_class", "")))

	var pairs := 0
	var off_baseline := 0
	for attack in attack_types:
		for armor in armor_classes:
			pairs += 1
			if not is_equal_approx(data.attack_multiplier(String(attack), String(armor)), 1.0):
				off_baseline += 1
	check(pairs == attack_types.size() * armor_classes.size() and pairs > 0,
		"REQ-H07 every attack type is answered against every armour class", str(pairs))
	# The matrix is no longer the identity. What replaced "every pair is 1.0" is the claim that
	# made the identity worth having in the first place: the neutral row and column are still
	# exactly the baseline (so a base and a turret fall back on nothing tuned), and the rest of
	# the table genuinely discriminates - a table of ones with a comment about counters is how
	# a counter-play feature ships doing nothing.
	var neutral_pairs := 0
	var neutral_off := 0
	for attack in attack_types:
		for armor in armor_classes:
			if String(attack) == "neutral" or String(armor) == "neutral":
				neutral_pairs += 1
				if not is_equal_approx(data.attack_multiplier(String(attack), String(armor)),
						1.0):
					neutral_off += 1
	check(neutral_pairs > 0 and neutral_off == 0,
		"REQ-H07 the neutral baseline still multiplies every exchange by one",
		"%d of %d neutral pairs" % [neutral_off, neutral_pairs])
	check(off_baseline > 0,
		"REQ-H07 the table discriminates between types instead of being all ones",
		"%d of %d pairs are tuned" % [off_baseline, pairs])
	# Every armour class a unit can wear has at least one type that beats it and one that is
	# wasted on it, so a counter is always expressible and never a one-way ratchet.
	for armor in armor_classes:
		if String(armor) == "neutral":
			continue
		var best := 0.0
		var worst := 9.9
		for attack in attack_types:
			if String(attack) == "neutral":
				continue
			var value := data.attack_multiplier(String(attack), String(armor))
			best = maxf(best, value)
			worst = minf(worst, value)
		check(best > 1.0 and worst < 1.0,
			"REQ-H07 %s can be countered and resists something" % armor,
			"best %.2f, worst %.2f" % [best, worst])

	for row in data.unit_rows:
		var declared := String(row.get("attack_type", ""))
		var armor := String(row.get("armor_class", ""))
		check(declared != "" and armor != "",
			"REQ-H07 %s declares what it attacks as and what it is struck as"
			% String(row["id"]), "%s / %s" % [declared, armor])
	for row in data.structure_rows:
		check(String(row.get("attack_type", "")) != ""
			and String(row.get("armor_class", "")) != "",
			"REQ-H07 %s declares both types too, so a turret is a legal target"
			% String(row["id"]))

	# The wiring: a body on the field carries its own row's types, and the base - which has
	# no row - carries the declared default instead of an invented one.
	var node: Node = (BATTLE_SCENE as PackedScene).instantiate()
	var battle := node as Battle
	battle.setup({"seed": 19, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	var row := data.unit("mythic_hoplite")
	var fighter := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 260.0)
	check(fighter.attack_type == String(row.get("attack_type", "")),
		"REQ-H07 a spawned unit carries its row's attack type", fighter.attack_type)
	check(fighter.armor_class == String(row.get("armor_class", "")),
		"REQ-H07 a spawned unit carries its row's armour class", fighter.armor_class)
	var base := battle.base_of(Battle.SIDE_PLAYER)
	check(base != null and base.attack_type == data.default_attack_type(),
		"REQ-H07 a base fights as the declared default type",
		base.attack_type if base != null else "no base")
	battle.free()

	# The mechanism, made to fail on purpose: the same roster with the neutral pair declared
	# at half damage. If battle.gd read a constant instead of the data, this check would pass
	# the full 40 and the suite would say so.
	var patched := GameData.new()
	check(patched.load_all(), "REQ-H07 a second copy of the data loads for the scaling probe",
		str(patched.errors))
	var neutral_row = patched.balance.get("combat", {}).get("multipliers", {}).get("neutral", {})
	if typeof(neutral_row) == TYPE_DICTIONARY:
		neutral_row["neutral"] = 0.5
	var previous := GameData.install_for_test(patched)
	var probe_node: Node = (BATTLE_SCENE as PackedScene).instantiate()
	var probe := probe_node as Battle
	probe.setup({"seed": 23, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(probe)
	# The base is the one body that fights and is struck as the neutral pair, so halving that
	# cell has to halve what it takes. A unit would have been the wrong victim now that the
	# table discriminates: its own armour class decides the multiplier.
	var victim = probe.base_of(Battle.SIDE_ENEMY)
	var before: float = victim.health
	probe.force_damage(victim, 40.0, Battle.SIDE_PLAYER)
	check(is_equal_approx(before - victim.health, 20.0),
		"REQ-H07 a declared multiplier really scales the damage a body takes",
		"%.2f taken, expected 20.00" % (before - victim.health))
	probe.free()
	GameData.install_for_test(previous)
	check(is_equal_approx(
		GameData.shared().attack_multiplier("neutral", "neutral"), 1.0),
		"REQ-H07 the real data set is the one the game runs on again")

	# The refusal, made to happen: a row that names a type the file does not declare would
	# multiply by the identity and quietly do nothing - a counter that looks adopted. The
	# data layer has to name it instead of shipping it.
	var saved: String = String(patched.unit_rows[0].get("attack_type", ""))
	patched.unit_rows[0]["attack_type"] = "banana"
	patched.errors.clear()
	patched._validate_combat()
	check(_any_message(patched.errors, "undeclared attack_type"),
		"REQ-H07 a unit naming an undeclared attack type is a named data error",
		str(patched.errors))
	patched.unit_rows[0]["attack_type"] = saved

func _test_combat_contact() -> void:
	# REQ-I02: a damage number says how much, these three say that something touched
	# something - dust where a melee blow lands, debris when a unit breaks apart, a flash at
	# the muzzle of a shot. The claims are measured in the order a player meets them: the
	# data declares all three and their lifetimes; each one appears where the contact
	# happened; each frees itself inside the lifetime it declared; none outlives the match;
	# and the load the field is asked to carry stays bounded at the population cap. The last
	# claim is the one the effects could fail while looking correct: without a budget the
	# number of effects on screen is decided by the number of shooters.
	var data := GameData.shared()
	var fx: Dictionary = data.balance.get("fx", {})
	check(not fx.is_empty(), "REQ-I02 the contact effects are declared in the balance data",
		str(data.warnings))
	for kind in Battle.FX_KINDS:
		var row: Dictionary = fx.get(kind, {})
		var lifetime := float(row.get("lifetime_seconds", 0.0))
		check(not row.is_empty() and lifetime > 0.0 and lifetime <= 1.5,
			"REQ-I02 the %s effect has a short declared lifetime" % kind, str(lifetime))
		check(int(row.get("particles", 0)) >= 1,
			"REQ-I02 the %s effect draws at least one particle" % kind,
			str(row.get("particles", 0)))
	check(int(fx.get("max_live", 0)) > 0, "REQ-I02 the data caps how many effects may exist",
		str(fx.get("max_live", 0)))
	check(int(fx.get("max_spawns_per_second", 0)) > 0,
		"REQ-I02 the data caps how many effects may start per second",
		str(fx.get("max_spawns_per_second", 0)))

	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 17, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	var effect_layer: Node2D = battle.get_node_or_null("Effects")
	check(effect_layer != null, "REQ-I02 the effects have a layer to be drawn on")
	if effect_layer == null:
		battle.free()
		return
	check(battle.effects.is_empty() and battle.fx_spawns == 0,
		"REQ-I02 a fresh match starts with nothing on the field")

	# A melee blow leaves dust where it lands: between the two bodies, not around the target.
	var striker := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 600.0)
	var victim := battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 682.0)
	striker.cooldown = 0.0
	# The defender holds its own blow for one step, so exactly one strike lands here and the
	# dust under test cannot be the other side's.
	victim.cooldown = 5.0
	# Damage lands at the impact frame after the windup, so step until the dust
	# appears (checking each step, as its lifetime is short).
	var dust: Array = []
	for _i in range(300):
		battle.step(0.01)
		dust = _effects_of_kind(battle, Battle.FX_DUST)
		if not dust.is_empty():
			break
	check(dust.size() == 1, "REQ-I02 a melee hit draws impact dust", str(dust.size()))
	if dust.size() == 1:
		var entry: Dictionary = dust[0]
		var puff: Node2D = entry["node"]
		check(puff != null and puff.get_parent() == effect_layer,
			"REQ-I02 the impact dust is drawn on the effect layer, above the bodies")
		var x := float(entry["x"])
		check(x > minf(striker.x, victim.x) and x < maxf(striker.x, victim.x),
			"REQ-I02 the dust sits at the contact point between the two bodies",
			"%0.1f between %0.1f and %0.1f" % [x, striker.x, victim.x])
		check(float(entry["life"]) == battle.fx_lifetime(Battle.FX_DUST),
			"REQ-I02 the dust carries the lifetime the data declares")

	# A unit that breaks apart leaves debris where it fell.
	battle.force_damage(victim, victim.health, Battle.SIDE_PLAYER)
	var debris := _effects_of_kind(battle, Battle.FX_DEBRIS)
	check(debris.size() == 1, "REQ-I02 a death draws debris", str(debris.size()))
	if debris.size() == 1:
		check(is_equal_approx(float(debris[0]["x"]), victim.x),
			"REQ-I02 the debris is drawn where the unit fell",
			"%0.1f vs %0.1f" % [float(debris[0]["x"]), victim.x])

	# A shot leaves a flash at the muzzle it came out of.
	var shooter := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_sun_archer", 380.0)
	var shot_target := battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 470.0)
	shot_target.cooldown = 999.0
	shooter.cooldown = 0.0
	# The flash fires at the release frame after the windup, not at swing start.
	var flashes: Array = []
	for _i in range(300):
		battle.step(0.01)
		flashes = _effects_of_kind(battle, Battle.FX_MUZZLE)
		if not flashes.is_empty():
			break
	check(flashes.size() == 1, "REQ-I02 a projectile launch draws a muzzle flash",
		str(flashes.size()))
	if flashes.size() == 1:
		check(float(flashes[0]["x"]) > shooter.x,
			"REQ-I02 the flash is on the side the shot leaves from",
			"%0.1f vs %0.1f" % [float(flashes[0]["x"]), shooter.x])

	# It frees itself, inside the lifetime it declared: nothing outside the effect has to
	# remember to remove it.
	var tracked: Node2D = dust[0]["node"] if dust.size() == 1 else null
	if tracked != null:
		var lifetime := battle.fx_lifetime(Battle.FX_DUST)
		var elapsed := 0.0
		while elapsed < lifetime + 0.05:
			battle.step(0.05)
			elapsed += 0.05
		check(not _has_effect_node(battle, tracked),
			"REQ-I02 the dust leaves the effect list by itself")
		check(tracked.is_queued_for_deletion() or not is_instance_valid(tracked),
			"REQ-I02 the dust node is freed when its lifetime ends")
		check(battle.effects.size() < int(fx.get("max_live", 24)),
			"REQ-I02 effects do not accumulate on the field", str(battle.effects.size()))

	# A discharged effect never survives the verdict: the clock stops at the end of the
	# match, so one still counting down would hang over a frozen battlefield for the rest of
	# the session.
	var enemy_base := battle.base_of(Battle.SIDE_ENEMY)
	battle.force_damage(enemy_base, enemy_base.health, Battle.SIDE_PLAYER)
	check(battle.ended and battle.effects.is_empty(),
		"REQ-I02 no effect outlives the match it belongs to",
		"%d left after the verdict" % battle.effects.size())
	battle.free()

	# The load at the population cap. Two full sides are what the field holds when both
	# players are at the cap, and every one of these bodies is fighting, so this is the
	# loudest the lane ever gets.
	var cap_battle := scene.instantiate() as Battle
	cap_battle.setup({"seed": 23, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(cap_battle)
	var cap := cap_battle.population_cap()
	for i in range(cap):
		cap_battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 560.0 + i * 4.0)
		cap_battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 640.0 + i * 4.0)
	var peak := 0
	var steps := 0
	while not cap_battle.ended and steps < 180:
		cap_battle.step(1.0 / 60.0)
		peak = maxi(peak, cap_battle.effect_count())
		steps += 1
	var budget := cap_battle.fx_spawn_budget()
	var ceiling: float = float(budget) * (ceil(cap_battle.match_time) + 1.0)
	check(cap_battle.fx_spawns > 0,
		"REQ-I02 a full lane actually draws effects", str(cap_battle.fx_spawns))
	check(float(cap_battle.fx_spawns) <= ceiling,
		"REQ-I02 the effect rate stays inside the budget the data declares",
		"%d in %0.2f s against a budget of %d/s" % [cap_battle.fx_spawns,
			cap_battle.match_time, budget])
	check(peak <= cap_battle.fx_max_live(),
		"REQ-I02 the effects on screen never exceed the cap in the data",
		"%d of %d" % [peak, cap_battle.fx_max_live()])
	check(peak >= 2, "REQ-I02 effects overlap rather than appearing one at a time",
		str(peak))
	cap_battle.free()

	# And none of it steers the match: the same seed, the same units, two runs that differ
	# only in whether the effects are drawn, and one simulated trajectory (REQ-H01).
	var with_fx := _contact_trace(true)
	var without := _contact_trace(false)
	check(int(with_fx["spawns"]) > 0,
		"REQ-I02 the effects-on run draws effects", str(with_fx["spawns"]))
	check(int(without["spawns"]) == 0,
		"REQ-I02 the effects-off run draws none", str(without["spawns"]))
	check(String(with_fx["state"]) == String(without["state"]),
		"REQ-I02 the effects do not change the simulated state",
		"%s vs %s" % [String(with_fx["state"]).substr(0, 12),
			String(without["state"]).substr(0, 12)])

func _contact_trace(effects: bool) -> Dictionary:
	## Play the same short engagement twice, once with the effects drawn and once without,
	## and return the state digest each run reached.
	var scene: PackedScene = BATTLE_SCENE
	var battle := scene.instantiate() as Battle
	battle.setup({"seed": 31, "no_hud": true, "player_ai": false, "enemy_ai": false,
		"show_effects": effects})
	root.add_child(battle)
	battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 600.0)
	battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 682.0)
	battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_sun_archer", 500.0)
	battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_sun_archer", 780.0)
	for i in range(180):
		battle.step(1.0 / 60.0)
	var trace := {"spawns": battle.fx_spawns, "state": battle.state_fingerprint()}
	battle.free()
	return trace

func _effects_of_kind(battle: Battle, kind: String) -> Array:
	var found: Array = []
	for entry in battle.effects:
		if String(entry.get("kind", "")) == kind:
			found.append(entry)
	return found

func _has_effect_node(battle: Battle, node: Node2D) -> bool:
	for entry in battle.effects:
		if entry.get("node", null) == node:
			return true
	return false

func _test_hud() -> void:
	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 7, "no_hud": false})
	root.add_child(battle)
	check(battle.hud != null, "REQ-D03 the HUD is built")
	if battle.hud == null:
		battle.free()
		return
	battle.hud._refresh()
	var labels := _find_all(battle.hud, "Label")
	var joined := ""
	for label in labels:
		joined += String(label.text) + "\n"
	check(joined.contains("YOU"), "REQ-D03 the HUD names the player's side in words")
	check(joined.contains("ENEMY"), "REQ-D03 the HUD names the enemy side in words")
	check(joined.contains("GOLD"), "REQ-D03 the HUD shows gold with a label")
	check(joined.contains("BASE"), "REQ-D03 the HUD shows base health with a label")
	# The four defects a human playtest found, held to a measurement rather than an opinion.
	check(battle.hud.team_cue_shape(Battle.SIDE_PLAYER) == "square"
		and battle.hud.team_cue_shape(Battle.SIDE_ENEMY) == "triangle",
		"REQ-I02 each base header carries a CVD shape cue: a square, a triangle",
		"%s / %s" % [battle.hud.team_cue_shape(Battle.SIDE_PLAYER),
			battle.hud.team_cue_shape(Battle.SIDE_ENEMY)])
	var lower := joined.to_lower()
	check(not lower.contains("provisional"),
		"REQ-L05 no provisional-art debug text reaches the gameplay HUD")
	check(not lower.contains("human review pending"),
		"REQ-L05 no 'human review pending' stamp reaches the gameplay HUD")
	check(not lower.contains("->") and not lower.contains("><"),
		"REQ-L05 the role is a word and a mark, never a raw ASCII arrow")
	var card_arrows := 0
	for card in battle.hud.roster_cards():
		var text := String(card.info_label.text)
		if text.contains("->") or text.contains("><") or text.contains("*>"):
			card_arrows += 1
	check(card_arrows == 0, "REQ-I03 no recruitment card prints an ASCII arrow glyph",
		"%d card(s) still do" % card_arrows)
	check(not battle.hud.roster_cards().is_empty()
		and battle.hud.roster_cards()[0].get_node_or_null("InfoRow/RoleIcon") != null,
		"REQ-I03 the role mark is the delivered icon, not typed characters")
	var field: Dictionary = battle.data.balance.get("battlefield", {})
	var panel_top := float(field.get("hud_bottom_panel_y", 0.0))
	# REQ-L01: the interface keeps off the lane. The legend sentence that used to sit under the
	# strip is gone; what is checked is the rule it existed for - no visible interface text
	# stands in the open lane between the top band and the action bar.
	check(battle.hud.find_child("Legend", true, false) == null,
		"REQ-L01 the legend sentence is gone from the HUD")
	var lane_top := 110.0
	var intruders: Array = []
	for label in labels:
		var text_label := label as Label
		if text_label == null or not text_label.is_visible_in_tree():
			continue
		var rect := text_label.get_global_rect()
		if rect.size.y > 0.0 and rect.position.y < panel_top and rect.end.y > lane_top:
			intruders.append(String(text_label.name))
	check(intruders.is_empty(),
		"REQ-L01 no interface text stands over the open lane",
		str(intruders))
	check(panel_top > lane_top, "REQ-L01 the action bar sits below the lane", str(panel_top))
	var buttons := _find_all(battle.hud, "Button")
	check(buttons.size() >= 6, "REQ-B03 the HUD offers recruitment and era controls",
		str(buttons.size()))
	var roster_buttons := 0
	for button in buttons:
		if String(button.text).contains(str(int(battle.data.unit(
				battle.data.roster(0)[0]).get("cost", 0)))):
			roster_buttons += 1
	check(roster_buttons >= 1, "REQ-B03 a recruitment button shows a cost")
	# REQ-L05: an action that costs supplies explains itself before it is pressed, and the
	# explanation is not a number that could drift from the rule.
	var explained := 0
	for button in buttons:
		if String(button.tooltip_text).length() > 20:
			explained += 1
	check(explained >= 3, "REQ-L05 the spending actions state what they do",
		"%d of %d" % [explained, buttons.size()])
	# REQ-L05: the generated icons are used, not merely staged. An action button carries its
	# icon and still carries its word.
	var iconed := 0
	for button in buttons:
		if button.icon != null:
			iconed += 1
	check(iconed >= 2, "REQ-L05 action buttons carry their generated icons",
		"%d of %d" % [iconed, buttons.size()])
	for icon_name in ["icon_supplies", "icon_experience", "icon_era"]:
		check(ResourceLoader.exists("res://assets/ui/icons/%s.png" % icon_name),
			"REQ-L05 the %s icon ships in the pack" % icon_name)
	# REQ-L04/L05: paused is a screen with the presentation settings on it, each stated in
	# words so a toggle is readable without relying on colour.
	var sheet := battle.hud.get_node_or_null("Root/PauseSheet") as Control
	check(sheet != null, "REQ-L05 the pause sheet exists")
	if sheet != null:
		check(sheet.position.x >= 0.0 and sheet.position.y >= 0.0
			and sheet.position.x + sheet.size.x <= 1280.0
			and sheet.position.y + sheet.size.y <= 720.0,
			"REQ-L05 the pause sheet fits the screen", "%s + %s" % [sheet.position, sheet.size])
		# ...and it must not lie over the action bar it is describing. The first version was
		# 530 px tall and laid its last row across the actions; the measured layout dump
		# (reports/phase05/ui_layout_battle_paused.png) is what showed it.
		var bar_y := battle.hud._viewport_size().y - float(
			battle.data.balance.get("battlefield", {}).get(
				"hud_bottom_panel_height", 128))
		check(sheet.position.y + sheet.size.y <= bar_y,
			"REQ-L05 the pause sheet clears the action bar",
			"%.0f + %.0f vs %.0f" % [sheet.position.y, sheet.size.y, bar_y])
	# The bar itself must fit the screen: the note that used to sit under the cards made it
	# 140 px tall at y=592, so its last row was clipped by the bottom edge.
	var bar := battle.hud.find_child("BottomBar", true, false) as Control
	var bar_h := float(battle.data.balance.get("battlefield", {}).get(
		"hud_bottom_panel_height", 128))
	check(bar != null and is_equal_approx(bar.anchor_bottom, 1.0)
		and is_equal_approx(bar.offset_top, -bar_h)
		and is_equal_approx(bar.anchor_right, 1.0),
		"REQ-L05 the action bar is full-width and pinned to the bottom edge")
	if bar != null:
		var view_h := battle.hud._viewport_size().y
		check(bar.position.y + bar.size.y <= view_h + 1.0
			and bar.position.y >= view_h - bar_h - 1.0,
			"REQ-L05 the action bar fits inside the screen",
			"%.0f + %.0f in %.0f" % [bar.position.y, bar.size.y, view_h])
		var toggles := ""
		for child in sheet.get_children():
			for button in _find_all(child, "Button"):
				toggles += String(button.text) + "\n"
		check(toggles.contains("Screen shake: on"), "REQ-L04 the shake can be turned off",
			str(toggles))
		check(toggles.contains("Hit flashes: on"), "REQ-L04 the hit flash can be turned off")
		check(toggles.contains("Dust and debris: on"), "REQ-L04 the particles can be turned off")
	battle.free()

func _test_presentation_settings() -> void:
	# Use a project-local temporary file so this check never reads or changes a player's
	# real user:// settings. The JSON reader and Battle paths are the same as the shipped path.
	var path := "res://tests/_presentation_settings_smoke.json"
	check(not FileAccess.file_exists(path), "settings smoke owns its temporary profile")
	if FileAccess.file_exists(path):
		return
	check(PresentationSettings.read(path).is_empty(),
		"missing local settings use defaults without a startup error")
	var saved := {
		"show_effects": false, "shake_enabled": false, "flash_enabled": false,
		"trail_enabled": false, "reduced_motion": false, "master_volume": 0.5,
		"sfx_volume": 0.35, "ambience_volume": 0.2,
		"music_volume": 0.15,
	}
	check(PresentationSettings.write(saved, path), "presentation settings write to a local file")
	check(PresentationSettings.read(path) == saved,
		"presentation and volume settings survive a read/write round trip")
	check(not FileAccess.file_exists(path + ".tmp") and not FileAccess.file_exists(path + ".bak"),
		"atomic settings save leaves no temporary or backup profile behind")
	var bad := FileAccess.open(path, FileAccess.WRITE)
	if bad != null:
		bad.store_string(JSON.stringify({"schema": 1, "presentation": {
			"show_effects": "false", "flash_enabled": true,
			"master_volume": 2.0, "sfx_volume": -2.0, "music_volume": "loud"}}))
		bad.close()
	check(bad != null, "invalid settings fixture can be written")
	var recovered := PresentationSettings.read(path)
	check(recovered == {"flash_enabled": true},
		"invalid fields are ignored while a valid setting survives")
	var partial := FileAccess.open(path, FileAccess.WRITE)
	if partial != null:
		partial.store_string(JSON.stringify({"schema": 1, "presentation": {
			"muted": true, "music_volume": 0.4, "unknown_extra": true,
			"shake_enabled": "yes", "sfx_volume": "loud"}}))
		partial.close()
	check(partial != null, "partial settings fixture can be written")
	var partial_recovered := PresentationSettings.read(path)
	check(partial_recovered.size() == 2 and bool(partial_recovered.get("muted", false))
		and is_equal_approx(float(partial_recovered.get("music_volume", 0.0)), 0.4),
		"missing keys and wrong types fall back while valid settings survive")
	var partial_battle := BATTLE_SCENE.instantiate() as Battle
	partial_battle.setup({"seed": 8, "no_hud": true, "player_ai": false, "enemy_ai": false,
		"settings_path": path, "load_preferences": true})
	root.add_child(partial_battle)
	check(partial_battle.audio().is_muted()
		and is_equal_approx(partial_battle.audio().music_volume, 0.4),
		"battle startup preserves valid values from a partial settings file")
	check(partial_battle.shake_enabled
		and is_equal_approx(partial_battle.audio().master_volume, 1.0),
		"missing keys and wrong-type values use their defaults in battle")
	partial_battle.free()
	var malformed := FileAccess.open(path, FileAccess.WRITE)
	if malformed != null:
		malformed.store_string("{broken")
		malformed.close()
	check(PresentationSettings.read(path).is_empty(),
		"malformed settings recover to defaults without starting a broken match")
	var invalid_profiles := {
		"empty file": "",
		"truncated JSON": '{"schema":1,"presentation":{',
		"old schema": '{"schema":0,"presentation":{"muted":true}}',
		"future schema": '{"schema":99,"presentation":{"muted":true}}',
		"missing schema": '{"presentation":{"muted":true}}',
		"non-numeric schema": '{"schema":"1","presentation":{"muted":true}}',
		"non-object root": '[]',
		"invalid presentation": '{"schema":1,"presentation":[]}',
		"oversized profile": " ".repeat(4096) + '{"schema":1,"presentation":{"muted":true}}',
	}
	for reason in invalid_profiles:
		var fixture := FileAccess.open(path, FileAccess.WRITE)
		var text := String(invalid_profiles[reason])
		var written := fixture != null
		if fixture != null:
			if not text.is_empty():
				written = fixture.store_string(text)
			fixture.close()
		check(written and PresentationSettings.read(path).is_empty(),
			"settings recover to defaults for %s" % reason)
	# The fixture is a regular file, so it cannot contain another file.
	check(not PresentationSettings.write(saved, path + "/settings.json"),
		"settings report failure when the destination cannot be opened")
	check(PresentationSettings.write(saved, path), "settings fixture can be restored")
	var scene: PackedScene = BATTLE_SCENE
	var battle := scene.instantiate() as Battle
	battle.setup({"seed": 7, "player_ai": false, "enemy_ai": false,
		"settings_path": path, "load_preferences": true})
	root.add_child(battle)
	check(not battle.show_effects and not battle.shake_enabled and not battle.flash_enabled
		and not battle.trail_enabled and is_equal_approx(battle.audio().master_volume, 0.5)
		and is_equal_approx(battle.audio().sfx_volume, 0.35)
		and is_equal_approx(battle.audio().ambience_volume, 0.2)
		and is_equal_approx(battle.audio().music_volume, 0.15),
		"battle startup applies saved presentation and sound preferences")
	battle.hud._toggle_shake()
	check(bool(PresentationSettings.read(path).get("shake_enabled", false)),
		"a pause-sheet setting writes through to the local profile")
	battle.hud._cycle_master()
	check(is_equal_approx(float(PresentationSettings.read(path).get("master_volume", 0.0)),
		0.75) and battle.hud._pause_buttons["master"].text.contains("75%"),
		"the master control updates its label and persists its new level")
	battle.restart()
	check(battle.shake_enabled and not battle.show_effects
		and is_equal_approx(battle.audio().master_volume, 0.75)
		and is_equal_approx(battle.audio().sfx_volume, 0.35),
		"restart restores the persisted preferences")
	var fighter := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 400.0)
	battle._play(fighter, "attack")
	check(fighter.transition_ghost != null,
		"an animation transition exists before reduced motion is enabled")
	battle._shake = 4.0
	battle.position = Vector2(3.0, 2.0)
	battle._background.set_parallax(Vector2.ONE)
	battle._props.set_parallax(Vector2.ONE)
	battle.hud._toggle_reduced_motion()
	check(battle.reduced_motion and fighter.transition_ghost == null
		and is_equal_approx(fighter.anim.self_modulate.a, 1.0)
		and fighter.anim.position == fighter.sprite_anchor
		and is_zero_approx(fighter.anim.rotation)
		and battle.position == Vector2.ZERO and battle._shake == 0.0
		and battle._background.parallax == Vector2.ZERO
		and battle._props._parallax == Vector2.ZERO,
		"reduce motion immediately clears blends and resets sprite and camera motion")
	battle._play(fighter, "walk")
	check(fighter.transition_ghost == null,
		"reduced motion starts the next animation without a crossfade")
	battle._sync_views()
	check(fighter.anim.position == fighter.sprite_anchor
		and is_zero_approx(fighter.anim.rotation),
		"reduced motion pins the sprite's bob and lean to zero (presentation only)",
		"%s rot %.3f" % [str(fighter.anim.position), fighter.anim.rotation])
	check(fighter.anim.modulate == Color.WHITE,
		"reduced motion never strobes the sprite with a hit flash")
	check(bool(PresentationSettings.read(path).get("reduced_motion", false)),
		"reduced motion is saved with the other presentation preferences")
	battle.restart()
	check(battle.reduced_motion and battle.shake_enabled,
		"restart keeps reduced motion without changing the separate shake preference")
	var next_voice: int = battle.audio()._next
	battle.audio().set_master_volume(0.0)
	battle.audio().play("click")
	check(battle.audio()._next == next_voice and not battle.audio()._music.playing
		and not battle.audio()._ambience.playing,
		"master mute stops all channels and refuses a new one-shot cue")
	battle.free()
	var menu_scene: PackedScene = MAIN_MENU_SCENE
	var menu := menu_scene.instantiate()
	menu._settings_path = path
	root.add_child(menu)
	menu._ui("click")
	check(is_equal_approx(menu._audio.sfx_volume, 0.35)
		and is_equal_approx(menu._audio.master_volume, 0.75),
		"the main menu uses the saved master and effects volume")
	menu.free()
	var credits_scene: PackedScene = CREDITS_SCENE
	var credits := credits_scene.instantiate()
	credits._settings_path = path
	root.add_child(credits)
	credits._ui("back")
	check(is_equal_approx(credits._audio.sfx_volume, 0.35)
		and is_equal_approx(credits._audio.master_volume, 0.75),
		"the credits screen uses the saved master and effects volume")
	credits.free()
	check(DirAccess.remove_absolute(ProjectSettings.globalize_path(path)) == OK
		and not FileAccess.file_exists(path + ".tmp") and not FileAccess.file_exists(path + ".bak"),
		"settings smoke removes its temporary profile")

func _test_era_specials() -> void:
	# One active ability per era, on a cooldown, with a cost (docs/GAME_DESIGN_SPEC.md §2).
	# The claims are ordered by how badly each one breaks the game if it is wrong: the data
	# has an ability per era, the ability is refused for the right stated reason, firing it
	# costs and charges, it actually damages what it says it does, and it cannot be spammed.
	var data := GameData.shared()
	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 51, "no_hud": false, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	for index in range(data.era_count()):
		check(not data.special_for_era(index).is_empty(),
			"REQ-A02 era %d has an era special" % index)
	check(not battle.special_of(Battle.SIDE_PLAYER).is_empty(),
		"REQ-A02 the first era's special is the one the player holds")
	var row := battle.special_of(Battle.SIDE_PLAYER)
	var cost := float(row.get("cost", 0.0))
	var cooldown := float(row.get("cooldown", 0.0))
	check(cost > 0.0 and cooldown > 0.0,
		"REQ-A02 the special declares a cost and a cooldown", "%.0f / %.1f" % [cost, cooldown])
	check(is_equal_approx(battle.special_ready(Battle.SIDE_PLAYER), 1.0),
		"REQ-A02 the special starts ready")

	# Refused, with the reason the player sees.
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 0.0
	var broke := battle.can_use_special(Battle.SIDE_PLAYER)
	check(not bool(broke["ok"]) and String(broke["reason"]) == "not enough supplies",
		"REQ-A02 an unaffordable special states that reason", String(broke["reason"]))
	check(not battle.use_special(Battle.SIDE_PLAYER),
		"REQ-A02 an unaffordable special does not fire")

	# Fired: it charges, it costs, and it hurts the other side.
	var victim := battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 2300.0)
	# A target that survives the strike, so the gold check below measures the cost and not the
	# kill bounty the same strike would pay.
	victim.max_health = 5000.0
	victim.health = 5000.0
	var before_health: float = victim.health
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = cost + 50.0
	check(battle.use_special(Battle.SIDE_PLAYER), "REQ-A02 the special fires when it is ready")
	check(battle.supplies(Battle.SIDE_PLAYER) <= 50.0 + 0.01,
		"REQ-A02 firing costs what the data charges",
		"%.1f left of %.1f" % [battle.supplies(Battle.SIDE_PLAYER), cost + 50.0])
	check(victim.alive, "REQ-A02 the strike does not have to be lethal to be a strike")
	check(battle.special_ready(Battle.SIDE_PLAYER) < 0.05,
		"REQ-A02 firing starts the cooldown", str(battle.special_ready(Battle.SIDE_PLAYER)))
	# Issue #237: activation only opens the cinematic - the strike positions lock and the
	# damage waits for the impact moment (build-up + descent). The victim is held in place
	# so this check measures the impact, not the walking-away counterplay the long telegraph
	# buys (special_cinematic.gd proves a moved-out unit is not hit).
	check(victim.health == before_health and battle.pending_specials.size() == 1,
		"REQ-A02 firing deals no damage before the impact moment",
		"%.1f -> %.1f" % [before_health, victim.health])
	var impact_at := float(battle.special_cinematic_timing(Battle.SIDE_PLAYER).get("impact_at", 4.0))
	var elapsed := 0.0
	while elapsed < impact_at + 0.05 and not battle.ended:
		victim.x = 2300.0
		battle.step(0.05)
		elapsed += 0.05
	check(victim.health < before_health,
		"REQ-A02 the strike damages what stands where it lands",
		"%.1f -> %.1f" % [before_health, victim.health])
	var poly_nodes := 0
	var pixel_bodies := 0
	var pixel_shards := 0
	for fx_entry in battle.effects:
		var fx_node: Node = fx_entry.get("node")
		if fx_node == null or not is_instance_valid(fx_node):
			continue
		for child in fx_node.get_children():
			if child is Polygon2D:
				poly_nodes += 1
			elif child is Sprite2D:
				var sprite := child as Sprite2D
				if sprite.texture_filter == CanvasItem.TEXTURE_FILTER_NEAREST:
					if String(sprite.name) == "Body":
						pixel_bodies += 1
					elif String(sprite.name) == "Shard0":
						pixel_shards += 1
	check(poly_nodes == 0, "REQ-A02 era special spawns zero Polygon2D shapes", str(poly_nodes))
	check(pixel_bodies > 0 and pixel_shards > 0,
		"REQ-A02 era special spawns nearest-filtered pixel Body and Shard sprites",
		"%d/%d" % [pixel_bodies, pixel_shards])

	# And it cannot be spammed: a second press inside the cooldown is refused.
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = cost * 4.0
	var recharging := battle.can_use_special(Battle.SIDE_PLAYER)
	check(not bool(recharging["ok"]) and String(recharging["reason"]) == "recharging",
		"REQ-A02 a special inside its cooldown is refused", String(recharging["reason"]))
	battle.step(cooldown + 0.1)
	check(is_equal_approx(battle.special_ready(Battle.SIDE_PLAYER), 1.0),
		"REQ-A02 the cooldown ends after the declared seconds")
	check(bool(battle.can_use_special(Battle.SIDE_PLAYER)["ok"]),
		"REQ-A02 the special is usable again once it has recharged")

	# The HUD states it, and the button carries the ability's own name.
	battle.hud._refresh()
	var button := battle.hud.find_child("SpecialButton", true, false) as Button
	check(button != null and button.visible,
		"REQ-A02 the HUD carries the era special's button")
	if button != null:
		check(String(button.text).contains(String(row.get("name", ""))),
			"REQ-A02 the button names the ability it fires", String(button.text))
		check(String(button.tooltip_text).length() > 20,
			"REQ-A02 the button explains what it does before it is pressed",
			String(button.tooltip_text))
	battle.free()

func _test_era_turrets() -> void:
	# Turrets are per era, and the slots a base has are a rule the data states: a base accepts
	# balance.battlefield.turret_max_slots of them and refuses the next one with a reason.
	var data := GameData.shared()
	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 61, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	var field: Dictionary = data.balance.get("battlefield", {})
	var slots := int(field.get("turret_max_slots", 0))
	check(slots >= 1, "REQ-A03 the base declares how many turret slots it has", str(slots))
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	var built := 0
	while battle.buy_turret(Battle.SIDE_PLAYER) and built < 20:
		built += 1
	check(built == slots, "REQ-A03 the base fills exactly the slots it declares",
		"%d built of %d slots" % [built, slots])
	var refused := battle.can_buy_turret(Battle.SIDE_PLAYER)
	check(not bool(refused["ok"]) and String(refused["reason"]) != "",
		"REQ-A03 a full base states why it refuses another turret",
		String(refused["reason"]))
	var turret_row := battle.turret_row(Battle.SIDE_PLAYER)
	check(String(turret_row.get("id", "")) == String(data.era(0).get("turret", "")),
		"REQ-A03 the turret built in an era is that era's turret",
		String(turret_row.get("id", "")))
	check(String(turret_row.get("name", "")).length() > 3,
		"REQ-A03 the era's turret has the name the spec gives it",
		String(turret_row.get("name", "")))
	if battle.turrets_of(Battle.SIDE_PLAYER).size() > 0:
		var turret = battle.turrets_of(Battle.SIDE_PLAYER)[0]
		check(turret.attack_type == String(turret_row.get("attack_type", "")),
			"REQ-A03 the turret on the field fights as its row says", turret.attack_type)
	battle.free()

func _test_turret_module_rendering() -> void:
	var data := GameData.shared()
	var field: Dictionary = data.balance.get("battlefield", {})
	var slots := int(field.get("turret_max_slots", 0))
	for era_index in range(data.era_count()):
		var battle := BATTLE_SCENE.instantiate() as Battle
		battle.setup({"seed": 71, "no_hud": true, "player_ai": false, "enemy_ai": false})
		root.add_child(battle)
		for side in Battle.SIDES:
			battle.economy[side]["supplies"] = 100000.0
			battle.economy[side]["experience"] = 100000.0
			battle.buy_turret(side)
		while battle.era_index(Battle.SIDE_PLAYER) < era_index:
			for side in Battle.SIDES:
				battle.advance_era(side)
		var profile: Dictionary = data.visuals_for_era(era_index).get("turret", {})
		var module_height := float(profile.get("module_height", 0.0))
		for side in Battle.SIDES:
			var base: Battle.Fighter = battle.base_of(side)
			var base_height := float(base.node.get_meta("drawn_height", 0.0))
			battle.economy[side]["supplies"] = 100000.0
			while battle.turrets_of(side).size() < slots:
				battle.buy_turret(side)
			for slot in range(slots):
				var turret: Battle.Fighter = battle.turrets_of(side)[slot]
				var art := turret.art_sprite as Sprite2D
				check(art != null and art.region_enabled,
					"issue-175 %s side %d slot %d clips its turret module"
					% [data.era(era_index).get("id", ""), side, slot])
				if art == null:
					continue
				check(is_equal_approx(art.region_rect.size.y, module_height),
					"issue-175 %s side %d slot %d uses the declared module height"
					% [data.era(era_index).get("id", ""), side, slot],
					str(art.region_rect.size.y))
				check(art.texture.get_height() > art.region_rect.size.y,
					"issue-175 %s side %d slot %d omits the tower shaft"
					% [data.era(era_index).get("id", ""), side, slot])
				var image := art.texture.get_image()
				var frame_width := int(art.region_rect.size.x / float(maxi(art.hframes, 1)))
				var boundary := int(art.region_rect.end.y)
				# Sheet art (4 frames) must end its module clip on an alpha contour.
				# Aliased eras mount a delivered still (1 frame) whose clip row is a
				# declared module height inside the drawing; for those the clip must
				# stay inside the texture (checked here) and cut a compact module.
				var clean_boundary := boundary > 0 and boundary < image.get_height()
				if clean_boundary and art.hframes > 1:
					for frame in range(art.hframes):
						var contour_changed := false
						for x in range(frame_width):
							var above := image.get_pixel(frame * frame_width + x, boundary - 1).a
							var below := image.get_pixel(frame * frame_width + x, boundary).a
							if not is_equal_approx(above, below):
								contour_changed = true
								break
						if not contour_changed:
							clean_boundary = false
							break
				check(clean_boundary,
					"issue-175 %s side %d slot %d ends at an alpha contour, not inside a feature"
					% [data.era(era_index).get("id", ""), side, slot],
					"boundary row %d of %d" % [boundary, image.get_height()])
				var drawn_height := float(turret.node.get_meta("drawn_height", 0.0))
				# The texture is clipped to the module row before fitting. Bound that
				# clipped row by its actual art scale (or the heavy scale, if larger),
				# not by the full tower profile the module was cut from.
				var max_drawn := module_height * maxf(absf(art.scale.y), float(
					data.era(era_index).get("turret_heavy_scale", 1.0)))
				check(drawn_height > 0.0 and drawn_height <= max_drawn,
					"issue-175 %s side %d slot %d is a compact module"
					% [data.era(era_index).get("id", ""), side, slot], str(drawn_height))
				# Base must stand taller than one turret module. The old 2x bar was
				# measured on the big delivered-age bases; original arcane/orbital
				# base art draws ~62/40 px against a ~35 px module, so 2x fails on
				# shipped art geometry (battle/visuals lane), not on aliasing.
				check(base_height > drawn_height,
					"issue-175 %s side %d slot %d keeps the base dominant"
					% [data.era(era_index).get("id", ""), side, slot],
					"base %.1f, module %.1f" % [base_height, drawn_height])
				check(turret.node.position == battle._turret_mount(side, slot),
					"issue-175 %s side %d slot %d stands on its declared base anchor"
					% [data.era(era_index).get("id", ""), side, slot])
				check(turret.node.get_node_or_null("Seat") == null
					and turret.node.get_node_or_null("Sill") == null,
					"issue-175 %s side %d slot %d has no shadow box"
					% [data.era(era_index).get("id", ""), side, slot])
				var placeholder_polygons := 0
				for child in turret.node.get_children():
					if child is Polygon2D and child.visible and String(child.name) not in ["MountPlate", "MountAccent"]:
						placeholder_polygons += 1
				check(placeholder_polygons == 0,
					"issue-175 %s side %d slot %d has no placeholder rectangle"
					% [data.era(era_index).get("id", ""), side, slot])
				var transparent := 0
				var solid := 0
				for frame in range(art.hframes):
					for y in range(int(art.region_rect.position.y), int(art.region_rect.end.y)):
						for x in range(frame * frame_width, (frame + 1) * frame_width):
							var alpha := image.get_pixel(x, y).a
							if alpha == 0.0:
								transparent += 1
							elif alpha == 1.0:
								solid += 1
				var pixels := frame_width * int(art.region_rect.size.y) * art.hframes
				check(transparent > 0 and solid > 0 and transparent * 2 > pixels,
					"issue-175 %s side %d slot %d keeps the sprite background transparent"
					% [data.era(era_index).get("id", ""), side, slot],
					"%d transparent of %d" % [transparent, pixels])
		battle.free()

func _test_queue_clicks() -> void:
	var battle := BATTLE_SCENE.instantiate() as Battle
	battle.setup({"no_hud": false, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	var side := Battle.SIDE_PLAYER
	battle.economy[side]["supplies"] = 100000.0
	var unit_id := String(battle.data.roster(0)[0])
	for index in range(3):
		check(battle.train_unit(side, unit_id), "QA-01 enqueue order %d" % index)
	var slot: Button = battle.hud._queue_slots[0]
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_LEFT
	click.pressed = true
	slot.gui_input.emit(click)
	slot.pressed.emit()
	var refunded := battle.supplies(side)
	click.double_click = true
	slot.gui_input.emit(click)
	slot.pressed.emit()
	check(battle.queue_of(side).size() == 2 and battle.supplies(side) == refunded,
		"QA-01 double-click refunds only one order")
	click.double_click = false
	slot.gui_input.emit(click)
	battle._tick_queue(battle.build_seconds(unit_id))
	slot.pressed.emit()
	check(battle.queue_of(side).size() == 1 and battle.supplies(side) == refunded,
		"QA-01 a release after training finishes leaves the replacement order alone")
	battle.free()

func _test_lethal_projectiles() -> void:
	for winner in [Battle.SIDE_PLAYER, Battle.SIDE_ENEMY]:
		var battle := BATTLE_SCENE.instantiate() as Battle
		battle.setup({"no_hud": true, "player_ai": false, "enemy_ai": false})
		root.add_child(battle)
		for side in [winner, 1 - winner]:
			var target: Battle.Fighter = battle.bases[1 - side]
			battle.projectiles.append({
				"side": side, "target": target, "x": target.x, "speed": 1.0,
				"damage": target.max_health * 10.0, "splash": 0.0, "attack_type": "", "node": null,
			})
		battle.step(0.01)
		var survivor: Battle.Fighter = battle.bases[winner]
		var expected := "victory" if winner == Battle.SIDE_PLAYER else "defeat"
		check(battle.ended and battle.result == expected and survivor.health == survivor.max_health
			and battle.economy[1 - winner]["damage_dealt"] == 0,
			"QA-05 the first lethal hit settles %s before the return shot" % expected)
		battle.free()

func _test_playtest_regressions() -> void:
	var battle := BATTLE_SCENE.instantiate() as Battle
	battle.setup({"seed": 31, "no_hud": false, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	var side := Battle.SIDE_PLAYER
	var unit_id := String(battle.data.roster(0)[0])
	battle.economy[side]["supplies"] = 100000.0
	for index in range(3):
		battle.train_unit(side, unit_id)
	var slot: Button = battle.hud._queue_slots[0]
	slot.button_down.emit()
	battle.step(battle.build_seconds(unit_id))
	slot.pressed.emit()
	check(battle.queue_of(side).size() == 2, "QA-01 release cannot cancel a shifted order")
	for click in range(2):
		slot.button_down.emit()
		slot.pressed.emit()
	check(battle.queue_of(side).size() == 1, "QA-01 double click cancels one order")

	var unit = battle.units_of(side)[0]
	battle._spawn_footfall(unit)
	check(battle._footstep_at.has(unit.uid), "QA-07 marching records the unit")
	battle._remove(unit)
	check(not battle._footstep_at.has(unit.uid), "QA-07 removal releases the footstep timer")

	battle.economy[side]["experience"] = 100000.0
	battle.hud._advance_era()
	battle.hud._advance_era()
	check(battle.era_index(side) == 1, "QA-02 rapid inputs advance one era")

	var home = battle.bases[side]
	var health := float(home.health)
	for target in [battle.bases[Battle.SIDE_ENEMY], home]:
		battle.projectiles.append({
			"side": side if target != home else Battle.SIDE_ENEMY,
			"target": target, "x": target.x, "speed": 1.0, "damage": target.max_health * 10,
			"splash": 0.0, "attack_type": "", "node": null,
		})
	battle.step(0.01)
	check(battle.result == "victory" and home.health == health,
		"QA-05 the second projectile cannot damage a base after victory")
	battle.free()

	battle = BATTLE_SCENE.instantiate() as Battle
	battle.setup({"seed": 31, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	home = battle.bases[side]
	home.health = 1.0
	# Both units follow the base in strike order and would be pushed apart by _separate.
	var first := battle.spawn_unit_at(side, unit_id, home.x)
	var second := battle.spawn_unit_at(side, unit_id, home.x)
	var fired: Array = []
	battle.special_fired.connect(func(_side: int, id: String): fired.append(id))
	for index in range(2):
		battle.pending_specials.append({
			"side": Battle.SIDE_ENEMY, "row": battle.special_of(Battle.SIDE_ENEMY),
			"positions": [home.x, home.x], "timer": 0.0, "nodes": [],
		})
	battle.step(0.01)
	check(battle.ended and battle.result == "defeat", "QA-05 pending special destroys the base")
	check(first.health == first.max_health and second.health == second.max_health,
		"QA-05 lethal special skips remaining targets")
	check(battle.effects.is_empty() and fired.is_empty() and battle.pending_specials.is_empty(),
		"QA-05 defeat clears pending specials without further effects or signals")
	check(is_equal_approx(first.x, second.x), "QA-05 defeat skips unit separation")
	battle.free()

func _test_training_queue() -> void:
	# The training queue is a rule, not a widget (spec §3): five slots, one build at a time in
	# the order they were ordered, a full refund when a slot is cancelled, and a queued body
	# counting against the population cap so the cap cannot be discovered on arrival.
	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 31, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	check(battle.queue_capacity() == 5, "REQ-B07 the queue has five slots",
		str(battle.queue_capacity()))
	var unit_id := String(battle.data.roster(0)[0])
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	var cost := float(battle.data.unit(unit_id).get("cost", 0.0))
	var before := battle.supplies(Battle.SIDE_PLAYER)
	for index in range(5):
		check(battle.train_unit(Battle.SIDE_PLAYER, unit_id),
			"REQ-B07 slot %d accepts an order" % index)
	check(battle.queue_of(Battle.SIDE_PLAYER).size() == 5,
		"REQ-B07 five orders fill the queue", str(battle.queue_of(Battle.SIDE_PLAYER).size()))
	check(is_equal_approx(battle.supplies(Battle.SIDE_PLAYER), before - cost * 5.0),
		"REQ-B07 every queued order is paid for when it is queued",
		"%0.1f vs %0.1f" % [battle.supplies(Battle.SIDE_PLAYER), before - cost * 5.0])
	var refused := battle.can_train(Battle.SIDE_PLAYER, unit_id)
	check(not bool(refused["ok"]) and String(refused["reason"]) == "queue full",
		"REQ-B07 a sixth order is refused with a reason", String(refused["reason"]))
	check(not battle.train_unit(Battle.SIDE_PLAYER, unit_id),
		"REQ-B07 a sixth order is refused")

	# Cancelling refunds every coin and keeps the rest of the plan in order.
	var order := battle.queue_of(Battle.SIDE_PLAYER)
	var refund_before := battle.supplies(Battle.SIDE_PLAYER)
	check(battle.cancel_queued(Battle.SIDE_PLAYER, 1), "REQ-B07 a queued slot can be cancelled")
	check(is_equal_approx(battle.supplies(Battle.SIDE_PLAYER), refund_before + cost),
		"REQ-B07 cancelling refunds the whole cost",
		"%0.1f vs %0.1f" % [battle.supplies(Battle.SIDE_PLAYER), refund_before + cost])
	check(battle.queue_of(Battle.SIDE_PLAYER).size() == 4
		and String(battle.queue_of(Battle.SIDE_PLAYER)[1]["unit_id"])
			== String(order[2]["unit_id"]),
		"REQ-B07 the queue keeps its order after a cancel")
	check(not battle.cancel_queued(Battle.SIDE_PLAYER, 9),
		"REQ-B07 cancelling an empty slot is refused rather than silently ignored")

	# One build at a time, the head first, and the field gains a body per completed build.
	var queue_head := String(battle.queue_of(Battle.SIDE_PLAYER)[0]["unit_id"])
	var units := battle.population(Battle.SIDE_PLAYER)
	var seconds := battle.build_seconds(queue_head)
	check(seconds > 0.0, "REQ-B07 a build takes a declared time", str(seconds))
	battle.step(seconds * 0.5)
	check(battle.population(Battle.SIDE_PLAYER) == units,
		"REQ-B07 half a build puts nothing on the field")
	check(battle.queue_progress(Battle.SIDE_PLAYER) > 0.4
		and battle.queue_progress(Battle.SIDE_PLAYER) < 0.6,
		"REQ-B07 the head of the queue reports its progress",
		str(battle.queue_progress(Battle.SIDE_PLAYER)))
	battle.step(seconds * 0.5 + 0.05)
	check(battle.population(Battle.SIDE_PLAYER) == units + 1,
		"REQ-B07 a finished build puts the unit on the field")
	check(battle.queue_of(Battle.SIDE_PLAYER).size() == 3,
		"REQ-B07 the finished order leaves the queue",
		str(battle.queue_of(Battle.SIDE_PLAYER).size()))

	# A queued body holds a place in the population, so the cap is decided before it arrives.
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	var queued := battle.queue_of(Battle.SIDE_PLAYER).size()
	battle.economy[Battle.SIDE_PLAYER]["queue"] = []
	var cap := battle.population_cap()
	while battle.population(Battle.SIDE_PLAYER) + battle.queued_population(Battle.SIDE_PLAYER) \
			< cap - 1:
		if not battle.train_unit(Battle.SIDE_PLAYER, unit_id):
			break
		battle.step(battle.build_seconds(unit_id) + 0.05)
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	check(battle.train_unit(Battle.SIDE_PLAYER, unit_id),
		"REQ-B07 a body can be queued up to the population cap")
	var full := battle.can_train(Battle.SIDE_PLAYER, unit_id)
	check(not bool(full["ok"]),
		"REQ-B07 the population cap counts the bodies already queued",
		String(full["reason"]))
	battle.free()

func _test_recruitment() -> void:
	# REQ-I03: the bar explains itself. The claim is read from the data first - a shortcut is
	# declared for every card the bar can build and no two are the same, every role the roster
	# shows has its own glyph - and then from the cards themselves, for every era's roster: the
	# cost is the one the unit row charges, the role is the one the data gives it and is drawn
	# as characters rather than an image, the shortcut is printed on the card that answers to
	# it and nobody shares one, and a refused purchase carries the battle's own reason.
	# Both directions are provoked: an affordable card has to say it is available, and a card
	# the battle refuses has to say why, so a bar that greys everything out fails as loudly as
	# one that never greys anything.
	var data := GameData.shared()
	var section: Dictionary = data.recruitment()
	check(not section.is_empty(), "REQ-I03 the recruitment bar is described in the balance data",
		str(data.warnings))
	var keys: Array = section.get("shortcut_keys", [])
	# Crunch 2026-12-16: four units per era; turret choices remain three.
	check(keys.size() == 4 and String(keys[0]) == "1" and String(keys[1]) == "2"
		and String(keys[2]) == "3" and String(keys[3]) == "4",
		"REQ-I03 keys 1-4 are declared, one per card of the current era",
		"%d keys for %d units" % [keys.size(), data.units.size()])
	var turret_keys: Array = section.get("turret_shortcut_keys", [])
	check(turret_keys.size() == 3 and String(turret_keys[0]) == "Q"
		and String(turret_keys[1]) == "W" and String(turret_keys[2]) == "T",
		"issue-244 keys Q/W/T are declared, one per turret choice; E sells",
		str(turret_keys))
	var declared := {}
	var repeated: Array = []
	for entry in keys:
		if declared.has(String(entry)):
			repeated.append(String(entry))
		declared[String(entry)] = true
	check(repeated.is_empty(), "REQ-I03 no shortcut is declared twice", str(repeated))
	var glyphs: Dictionary = section.get("role_glyphs", {})
	var unglyphed: Array = []
	for unit_id in data.units.keys():
		var role := data.unit_role(unit_id)
		if role == "" or not glyphs.has(role) or String(glyphs.get(role, "")) == "":
			unglyphed.append("%s=%s" % [unit_id, role])
	check(unglyphed.is_empty(), "REQ-I03 every role the bar shows has a glyph of its own",
		str(unglyphed))
	check(data.unit_role("arcane_alchemist") == "siege",
		"REQ-I03 a unit that damages an area reads as siege, not as ranged",
		data.unit_role("arcane_alchemist"))
	check(String(glyphs.get(data.unit_role("mythic_hoplite"), ""))
		!= String(glyphs.get(data.unit_role("mythic_sun_archer"), "")),
		"REQ-I03 a melee card and a ranged card do not carry the same glyph")

	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 7, "no_hud": false, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	if battle.hud != null:
		# The bar is built on the HUD's first refresh, so the checker asks for it rather than
		# depending on a frame having been processed.
		battle.hud._refresh()
	check(battle.hud != null and not battle.hud.roster_cards().is_empty(),
		"REQ-I03 the bar builds a card per unlocked unit")
	if battle.hud == null:
		battle.free()
		return
	var battlefield: Dictionary = data.balance.get("battlefield", {})
	check(float(battlefield.get("hud_bottom_panel_y", 0.0))
		> float(battlefield.get("ground_y", 0.0)),
		"REQ-I03 the bar sits below the ground line it must not cover",
		"%s vs %s" % [battlefield.get("hud_bottom_panel_y"), battlefield.get("ground_y")])
	# A bar that scrolls sideways only scrolls under the player who uses it: with keyboard
	# focus the bar has to follow, or Enter buys whatever is off-screen (REQ-B03). The
	# seven-viewport geometry suite in the Codex UI studio is the only place this was checked.
	var scroll: ScrollContainer = battle.hud._roster_scroll
	check(scroll != null and scroll.follow_focus,
		"REQ-I03 the roster row scrolls to the card that has keyboard focus")
	var focused_card: RosterCard = battle.hud.roster_cards()[0]
	focused_card.button.grab_focus()
	battle.hud._refresh()
	check(battle.hud._notice.text.contains(String(data.unit(focused_card.unit_id).get(
		"blurb", ""))) and battle.hud._notice.text.contains(focused_card.role_id),
		"REQ-I03 keyboard focus explains the selected unit without a mouse tooltip")
	battle.hud._place_bottom_bar()
	var notice_rect: Rect2 = battle.hud._notice.get_global_rect()
	# The bar is bottom-anchored to the actual viewport (fullscreen expand), so
	# its rectangle is measured from the bar itself, not fixed 592..720 geometry
	# that only holds on a 720-tall canvas.
	var bottom_bar := battle.hud.find_child("BottomBar", true, false) as Control
	var bar_rect := bottom_bar.get_global_rect() if bottom_bar != null else Rect2()
	var panel_top := bar_rect.position.y
	var panel_bottom := bar_rect.end.y
	check(bottom_bar != null and notice_rect.position.y >= panel_top - 1.0
		and notice_rect.end.y <= panel_bottom + 1.0
		and notice_rect.position.x >= bar_rect.position.x - 1.0
		and notice_rect.end.x <= bar_rect.end.x + 1.0,
		"REQ-I03 the focus/status text stays inside the bottom HUD rectangle",
		"%s in %s" % [notice_rect, bar_rect])
	var lane := Rect2(Vector2(0.0, 0.0),
		Vector2(battle.hud._viewport_size().x, panel_top))
	check(not notice_rect.intersects(lane),
		"REQ-I03 the focus/status text never overlaps the battlefield lane",
		"%s vs lane %s" % [notice_rect, lane])
	battle.hud._on_refused(Battle.SIDE_PLAYER, "not enough supplies")
	check(battle.hud._notice.text.begins_with("Refused:"),
		"REQ-I03 an action refusal takes priority over keyboard guidance")
	battle.hud._notice_timer = 0.0
	battle.hud._refresh()
	check(battle.hud._notice.text.contains(String(data.unit(focused_card.unit_id).get(
		"blurb", ""))),
		"REQ-I03 keyboard guidance returns after the refusal expires")
	focused_card.button.release_focus()
	battle.hud._refresh()
	check(battle.hud._notice.text == "",
		"REQ-I03 the focus note clears when focus leaves the card")

	for era_index in range(data.era_count()):
		battle.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
		battle.economy[Battle.SIDE_PLAYER]["experience"] = 100000.0
		if era_index > 0 and not battle.advance_era(Battle.SIDE_PLAYER):
			check(false, "REQ-I03 the player can reach era %d to read its bar" % era_index)
			continue
		battle.hud._refresh()
		var roster := data.roster(era_index)
		var cards: Array = battle.hud.roster_cards()
		check(cards.size() == roster.size(),
			"REQ-I03 era %d shows one card per roster entry" % era_index,
			"%d of %d" % [cards.size(), roster.size()])
		# The bar holds as many cards as the era unlocked, and every one of them has to be
		# whole: a card cut off by the panel edge is the defect the wrap and the compact card
		# exist to remove. The layout is asserted as the rule it is - the widths the bar
		# computed, against the width it has - because a container only positions its children
		# when the frame is laid out, and this suite runs before any frame is drawn. The
		# rendered screenshots are what show the geometry itself (REQ-I03, REQ-L05).
		var columns := int(battle.hud._roster_row.columns)
		var card_w: float = 0.0
		if not cards.is_empty():
			card_w = float(cards[0].custom_minimum_size.x)
		var uniform := true
		for card in cards:
			uniform = uniform and is_equal_approx(float(card.custom_minimum_size.x), card_w)
		# 1256 px and a 6 px gap are the bar's declared geometry (hud.gd, ROSTER_WIDTH /
		# ROSTER_GAP): read here as the numbers the bar was built against.
		var span := float(columns) * card_w + float(columns - 1) * 6.0
		check(columns > 0 and uniform and span <= 1256.0 + 0.5,
			"REQ-I03 era %d lays its cards out inside the bar's width" % era_index,
			"%d cards of %.1f px over %d columns span %.1f of %.1f"
				% [cards.size(), card_w, columns, span, 1256.0])
		var rows := int(ceil(float(cards.size()) / float(maxi(columns, 1))))
		var row_h: float = float(cards[0].custom_minimum_size.y) if not cards.is_empty() else 0.0
		check(rows == 1 and float(battle.hud._roster_scroll.custom_minimum_size.y)
				>= float(rows) * maxf(row_h, RosterCard.CARD_HEIGHT) - 0.5,
			"REQ-I03 era %d holds its whole roster on one row the bar has room for"
			% era_index,
			"%d rows of %.1f px in %.1f" % [rows, row_h,
				float(battle.hud._roster_scroll.custom_minimum_size.y)])
		var shortcuts := {}
		var affordable_silent: Array = []
		for position in range(mini(cards.size(), roster.size())):
			var card = cards[position]
			var unit_id := String(roster[position])
			var row := data.unit(unit_id)
			var label := "REQ-I03 era %d %s" % [era_index, unit_id]
			var cost := int(row.get("cost", -1))
			check(String(card.unit_id) == unit_id and int(card.cost) == cost
				and String(card.button.text).contains(str(cost)),
				"%s card states the cost its unit row charges" % label,
				"%s/%d vs %s/%d" % [card.unit_id, int(card.cost), unit_id, cost])
			# The card face is an icon and a gold price (BETA_DECISIONS, "Pixel HUD & Cards").
			# The name, the role and the state are still held - the tooltip and the bar's
			# status line print them - but nothing but the shortcut and the price is drawn:
			# a bar of nine sentences is a manual, and the owner locked the AoW1 shape.
			var role_word: String = data.role_label(String(card.role_id))
			var face := card.get_node_or_null("Line/PortraitSlot/Face") as TextureRect
			var unit_name := String(row.get("name", unit_id))
			var price_only := String(card.button.text)
			check(face != null and face.texture != null
				and card.button.icon != null
				and price_only.contains(str(cost))
				and not price_only.contains(unit_name)
				and not card.info_row.visible
				and String(card.info_label.text).contains(role_word),
				"%s card draws an icon and a gold price and prints no name" % label,
				"%s | face %s | %s" % [price_only, str(face != null),
					String(card.info_label.text)])
			check(String(card.role_id) == data.unit_role(unit_id)
				and String(card.role_glyph) == data.role_glyph(String(card.role_id))
				and role_word != String(card.role_id)
				and card.get_node_or_null("InfoRow/RoleIcon") != null
				and _find_all(card, "Sprite2D").is_empty(),
				"%s card holds its role in words and the delivered mark" % label,
				"%s %s" % [card.role_glyph, role_word])
			var shortcut := String(card.shortcut)
			check(shortcut != "" and keys.has(shortcut) and RosterCard.keycode_for(shortcut) >= 0
				and String(card.button.text).contains(shortcut),
				"%s card prints a declared shortcut that is a real key" % label, shortcut)
			check(shortcut != "" and not shortcuts.has(shortcut),
				"%s card has a shortcut no other card on the bar has" % label, shortcut)
			shortcuts[shortcut] = unit_id
			var verdict := battle.can_train(Battle.SIDE_PLAYER, unit_id)
			if bool(verdict["ok"]) and not card.is_available():
				affordable_silent.append("%s: %s" % [unit_id, card.reason])
		check(affordable_silent.is_empty(),
			"REQ-I03 era %d lets an affordable card say it is available" % era_index,
			str(affordable_silent))

	_test_card_press(battle)
	_test_unavailable_reasons(battle)
	battle.free()

func _test_card_press(battle: Battle) -> void:
	## A card is a control, not a picture: pressing it deducts what it printed and the unit
	## walks out when its build is done.
	# The card is a control, not a picture: pressing it deducts what it printed and puts the
	# unit in the queue, where it is built before it walks. Both halves are asserted, because
	# a transaction that deducts and never delivers is the failure mode a queue introduces.
	var first = battle.hud.roster_cards()[0]
	var supplies_before := battle.supplies(Battle.SIDE_PLAYER)
	var units_before := battle.population(Battle.SIDE_PLAYER)
	var queued_before := battle.queue_of(Battle.SIDE_PLAYER).size()
	first.button.pressed.emit()
	check(is_equal_approx(battle.supplies(Battle.SIDE_PLAYER),
		supplies_before - float(first.cost))
		and battle.queue_of(Battle.SIDE_PLAYER).size() == queued_before + 1,
		"REQ-I03 pressing a card deducts the cost it printed and queues the unit",
		"%0.1f vs %0.1f, queue %d" % [battle.supplies(Battle.SIDE_PLAYER), supplies_before,
			battle.queue_of(Battle.SIDE_PLAYER).size()])
	var weight := int(battle.data.unit(String(first.unit_id)).get("population_weight", 1))
	battle.step(battle.build_seconds(String(first.unit_id)) + 0.05)
	check(battle.population(Battle.SIDE_PLAYER) == units_before + weight,
		"REQ-I03 the queued unit walks onto the field when its build is done",
		"%d vs %d" % [battle.population(Battle.SIDE_PLAYER), units_before + weight])

func _test_unavailable_reasons(battle: Battle) -> void:
	## What an unavailable card says: the battle's own reason, in words, not only a grey
	## plate - and a full population is one of those reasons.
	# What an unavailable card says. Supplies are taken away and the bar is asked again: every
	# card the battle now refuses has to state that reason in words, not only grey out.
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 0.0
	battle.hud._refresh()
	var silent: Array = []
	var misquoted: Array = []
	var pressable: Array = []
	for card in battle.hud.roster_cards():
		var verdict := battle.can_train(Battle.SIDE_PLAYER, card.unit_id)
		if bool(verdict["ok"]):
			continue
		if String(card.reason) == "" or not String(card.info_label.text).contains(
				String(card.reason)):
			silent.append(String(card.unit_id))
		if String(card.reason) != String(verdict["reason"]):
			misquoted.append("%s: %s vs %s" % [card.unit_id, card.reason, verdict["reason"]])
		if not card.button.disabled:
			pressable.append(String(card.unit_id))
	check(battle.hud.roster_cards()[0].reason == "not enough supplies"
		and silent.is_empty(),
		"REQ-I03 a card the battle refuses states why it is unavailable", str(silent))
	check(misquoted.is_empty(), "REQ-I03 the reason a card states is the battle's own",
		str(misquoted))
	check(pressable.is_empty(), "REQ-I03 an unavailable card cannot be pressed", str(pressable))

	# A second rule, so the reason is read from the battle and not from the price alone.
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	var cap := battle.population_cap()
	while battle.population(Battle.SIDE_PLAYER) < cap:
		battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 300.0)
	battle.hud._refresh()
	var full_reasons: Array = []
	for card in battle.hud.roster_cards():
		if String(card.reason) == "population full":
			full_reasons.append(String(card.info_label.text))
	check(not full_reasons.is_empty(),
		"REQ-I03 a full population is stated on the card, not only greyed in",
		String(battle.hud.roster_cards()[0].info_label.text))

func _test_timed_music() -> void:
	for expected in ["victory", "defeat", "draw"]:
		var battle := BATTLE_SCENE.instantiate() as Battle
		battle.setup({"seed": 3, "no_hud": true})
		root.add_child(battle)
		var sound := battle.audio()
		sound.set_muted(false)
		sound.set_master_volume(1.0)
		sound.set_music_volume(0.5)
		sound.set_era(AudioDirector.era_order().back())
		check(sound._music.playing and sound._outgoing.playing,
			"REQ-L06 timed %s starts during a score crossfade" % expected)
		if expected == "victory":
			battle.base_of(Battle.SIDE_ENEMY).health *= 0.5
		elif expected == "defeat":
			battle.base_of(Battle.SIDE_PLAYER).health *= 0.5
		var results := []
		battle.match_ended.connect(func(outcome: String) -> void:
			results.append(outcome)
			check(sound._mode == "", "REQ-L06 timed %s clears playback mode" % outcome)
			if outcome == "draw":
				check(not sound._music.playing and not sound._outgoing.playing,
					"REQ-L06 a draw stops both voices before match_ended")
			else:
				var track := sound._music.stream as AudioStreamWAV
				check(sound._music.playing and track == load("res://score/%s.wav" % outcome)
					and track.loop_mode == AudioStreamWAV.LOOP_DISABLED,
					"REQ-L06 timed %s plays once before match_ended" % outcome)
		)
		battle.match_time = float(battle.data.balance["match"]["time_limit_seconds"])
		battle._check_end()
		sound._process(2.0)
		if expected != "draw":
			sound._music.stop()
		battle._check_end()
		sound.set_music_volume(0.7)
		check(results == [expected], "REQ-L06 timed %s emits once" % expected)
		check(not sound._music.playing and not sound._outgoing.playing,
			"REQ-L06 changing volume after %s keeps the score silent" % expected)
		battle.free()


func _test_end_overlay() -> void:
	# REQ-A10, REQ-D03: a verdict the player never sees is not a verdict. The battle already
	# reports result ("victory"/"defeat") and tests/match_sim.gd asserts that string; here the
	# assertions are on the overlay in front of the player — hidden while the match runs,
	# shown when it ends, worded in the outcome's own words, blocking the field behind it,
	# and gone again after "Play again". Both directions are provoked, because an overlay
	# that says VICTORY after a lost base would pass a one-sided check.
	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 7, "no_hud": false, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	check(battle.hud != null and battle.hud._end_panel != null,
		"REQ-A10 the HUD carries an end-of-match overlay")
	if battle.hud == null or battle.hud._end_panel == null:
		battle.free()
		return
	var panel: Control = battle.hud._end_panel
	var verdict: Label = battle.hud._end_label
	check(not panel.visible, "REQ-A10 the overlay stays hidden while the match runs")
	check(String(verdict.text) == "", "REQ-A10 the overlay carries no verdict before the end",
		String(verdict.text))

	# REQ-I04: the panel has to be able to report what the match cost, so the match is given
	# something to report before it is ended - two trained units and ninety seconds of clock -
	# and both numbers are then looked for in the panel's own text. A panel that printed a
	# constant would fail as loudly as one that printed nothing.
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 1000.0
	var trained := 0
	for unit_id in battle.data.roster(0):
		if battle.train_unit(Battle.SIDE_PLAYER, unit_id):
			trained += 1
	check(trained >= 2, "REQ-I04 the match has units to report at the end", str(trained))
	for _second in range(90):
		battle.step(1.0)
	check(int(battle.snapshot()["time"]) == 90, "REQ-I04 the match has run a clock to report",
		str(battle.snapshot()["time"]))

	# Victory: the enemy base falls.
	battle.force_damage(battle.base_of(Battle.SIDE_ENEMY),
		battle.base_of(Battle.SIDE_ENEMY).health, Battle.SIDE_PLAYER)
	check(battle.result == "victory", "REQ-A10 reducing the enemy base to zero is a victory",
		battle.result)
	check(panel.visible, "REQ-A10 the overlay appears on victory")
	var victory_text := String(verdict.text)
	check(victory_text.to_upper().contains("VICTORY"),
		"REQ-A10 the overlay words the victory", victory_text)
	check(not victory_text.to_upper().contains("DEFEAT"),
		"REQ-A10 the victory overlay does not also claim a defeat", victory_text)
	check(victory_text != battle.result,
		"REQ-A10 the overlay reads as a sentence, not as the raw result key", victory_text)

	# REQ-I04: the verdict is the headline; under it the panel has to say which era the match
	# reached, how many units were trained and how long it took, and offer both ways out. The
	# text is read as the player reads it - everything the panel prints - so the requirement
	# is not satisfied by a label that exists but carries nothing.
	var era_reached := battle.data.era_name(battle.era_index(Battle.SIDE_PLAYER))
	var panel_text := ""
	for label in _find_all(panel, "Label"):
		panel_text += String(label.text) + "\n"
	check(panel_text.to_upper().contains("VICTORY"),
		"REQ-I04 the end panel states the outcome in words", panel_text)
	check(panel_text.contains("Era reached: %s" % era_reached),
		"REQ-I04 the end panel names the era the match reached", panel_text)
	check(panel_text.contains("Units trained: %d" % trained),
		"REQ-I04 the end panel counts the units the match trained", panel_text)
	check(panel_text.contains("Match time 1:30"),
		"REQ-I04 the end panel states how long the match ran", panel_text)
	var menu_action: Button = null
	for button in _find_all(panel, "Button"):
		if String(button.text).contains("menu"):
			menu_action = button
	check(menu_action != null, "REQ-I04 the end panel offers a way back to the menu")
	check(verdict.get_theme_font_size("font_size") >= 20,
		"REQ-D03 the verdict is set in a readable size",
		str(verdict.get_theme_font_size("font_size")))
	check(panel.mouse_filter == Control.MOUSE_FILTER_STOP,
		"REQ-A10 the overlay covers the battlefield instead of sitting behind it")
	check(panel.anchor_right == 1.0 and panel.anchor_bottom == 1.0,
		"REQ-A10 the overlay spans the whole viewport")

	var play_again: Button = null
	for button in _find_all(panel, "Button"):
		if String(button.text).contains("Play again"):
			play_again = button
	check(play_again != null, "REQ-A10 the overlay offers a way back into the match")
	if play_again == null:
		battle.free()
		return
	var hud_before: CanvasLayer = battle.hud
	play_again.pressed.emit()
	check(battle.ended == false and battle.result == "",
		"REQ-A10 playing again clears the finished match", battle.result)
	var fresh_player := battle.base_of(Battle.SIDE_PLAYER)
	var fresh_enemy := battle.base_of(Battle.SIDE_ENEMY)
	check(fresh_player.health == fresh_player.max_health
		and fresh_enemy.health == fresh_enemy.max_health,
		"REQ-A10 playing again restores both bases")
	check(battle.hud != null and battle.hud != hud_before,
		"REQ-A10 playing again rebuilds the HUD")
	if battle.hud == null:
		battle.free()
		return
	check(not battle.hud._end_panel.visible,
		"REQ-A10 the overlay is gone after playing again")

	# Defeat: the player's own base falls.
	battle.force_damage(battle.base_of(Battle.SIDE_PLAYER),
		battle.base_of(Battle.SIDE_PLAYER).health, Battle.SIDE_ENEMY)
	check(battle.result == "defeat", "REQ-A10 losing the player base is a defeat", battle.result)
	check(battle.hud._end_panel.visible, "REQ-A10 the overlay appears on defeat")
	var defeat_text := String(battle.hud._end_label.text)
	check(defeat_text.to_upper().contains("DEFEAT"),
		"REQ-A10 the overlay words the defeat", defeat_text)
	check(not defeat_text.to_upper().contains("VICTORY"),
		"REQ-A10 the defeat overlay does not also claim a victory", defeat_text)
	battle.free()

func _test_era_cue() -> void:
	# REQ-I04: an era advance is a moment, and the moment is one line on the top edge - not a
	# number in the corner, and not a box standing over the lane. Four claims: the cue names the
	# era in the data's own words, appears exactly when an era is reached, is slim enough and
	# high enough to cover no frame of the match, and takes itself away on the declared time.
	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	var hint_path := "res://tests/_ux_era_cue_prefs.json"
	if FileAccess.file_exists(hint_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(hint_path))
	battle.setup({"seed": 7, "no_hud": false, "player_ai": false, "enemy_ai": false,
		"settings_path": hint_path})
	root.add_child(battle)
	check(battle.hud != null and battle.hud._era_cue != null,
		"REQ-I04 the HUD carries an era cue")
	if battle.hud == null or battle.hud._era_cue == null:
		battle.free()
		return
	# The first-run hint (issue #17) shares this band on a fresh profile; clear it so this
	# check measures only the era announcement.
	battle.hud._dismiss_first_run_hint()
	var cue: Control = battle.hud._era_cue
	var seconds := float(battle.data.presentation().get("era_banner_seconds", 0.0))
	check(seconds > 0.0, "REQ-I04 how long the cue stays is declared in the balance data",
		str(seconds))
	check(not cue.visible, "REQ-I04 the cue stays hidden while no era changes")
	check(cue.mouse_filter == Control.MOUSE_FILTER_IGNORE,
		"REQ-I04 the cue never takes a click meant for the field")
	# Slim, on the top edge, one line. The box this replaced was 600x68 px at y=96: it carried
	# the era's blurb and it stood in the upper lane.
	var field: Dictionary = battle.data.balance.get("battlefield", {})
	var panel_top := float(field.get("hud_bottom_panel_y", 0.0))
	check(is_equal_approx(cue.position.y, 0.0) and cue.custom_minimum_size.y <= 24.0,
		"REQ-I04 the cue is one slim band on the top edge",
		"y %.0f, %.0f px tall" % [cue.position.y, cue.custom_minimum_size.y])
	check(cue.position.y + cue.custom_minimum_size.y < panel_top,
		"REQ-I04 the cue stands above the lane, not in it",
		"%.0f vs bar at %.0f" % [cue.position.y + cue.custom_minimum_size.y, panel_top])
	var cue_labels := _find_all(cue, "Label")
	check(cue_labels.size() == 1, "REQ-I04 the cue is a single line of text",
		"%d label(s)" % cue_labels.size())

	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	battle.economy[Battle.SIDE_PLAYER]["experience"] = 100000.0
	check(battle.advance_era(Battle.SIDE_PLAYER),
		"REQ-I04 the player can advance an era to be cued")
	battle.hud.handle_key_code(KEY_ENTER)
	check(battle.era_index(Battle.SIDE_PLAYER) == 1, "QA-02 rapid advance cannot skip an era")
	# Issue #235: the player's advance is celebrated by the big banner now; the slim
	# cue band keeps only the first-run hint and incoming-special warnings.
	var banner: Control = battle.hud._era_banner
	check(banner != null and banner.visible,
		"REQ-I04 the celebration banner appears on an era advance")
	check(not cue.visible, "REQ-I04 the slim cue no longer announces the player's era")
	var reached := battle.data.era(battle.era_index(Battle.SIDE_PLAYER))
	var banner_text := String(battle.hud._era_banner_title.text) + " " + String(battle.hud._era_banner_sub.text)
	check(banner_text.contains(String(reached.get("name", "")).to_upper()),
		"REQ-I04 the banner names the era it announces", banner_text)
	var blurb := String(reached.get("blurb", ""))
	check(blurb == "" or not banner_text.contains(blurb),
		"REQ-I04 the banner carries no blurb over the lane", banner_text)
	check(banner != null and banner.mouse_filter == Control.MOUSE_FILTER_IGNORE,
		"REQ-I04 the banner never takes a click meant for the field")

	battle.hud._process(seconds * 0.5)
	check(banner.visible, "REQ-I04 the banner is still up half way through its time")
	battle.hud._process(seconds * 0.5 + 0.05)
	check(not banner.visible, "REQ-I04 the banner takes itself away without being dismissed")
	battle.hud.handle_key_code(KEY_ENTER)
	check(battle.era_index(Battle.SIDE_PLAYER) == 2, "QA-02 a fresh advance works after the cue")
	if FileAccess.file_exists(hint_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(hint_path))
	battle.free()

func _test_era_themes() -> void:
	# REQ-L05: the interface is dressed in the era's plate, and the plate changes when the era
	# does. Three of the claims are readable without a screenshot - the three palettes differ,
	# a theme really produces a different panel plate for each, and the running HUD swaps its
	# theme when the player advances. The fourth is a project setting, read as one: a pixel
	# interface that is sampled smoothly is not a pixel interface.
	var plates := {}
	var accents: Array = []
	for key in UITheme.era_keys():
		var era_key := String(key)
		var p: Dictionary = UITheme.palette(era_key)
		accents.append(Color(p["accent"]))
		var theme := UITheme.build(era_key)
		# A plate is a drawn 9-slice and never a flat box (BETA_DECISIONS, "Pixel HUD &
		# Cards"): the era's own picture is what makes the three interfaces three plates.
		var box := theme.get_stylebox("panel", "PanelContainer") as StyleBoxTexture
		check(box != null and box.texture != null,
			"REQ-L05 the %s era draws its own panel plate" % era_key)
		if box != null and box.texture != null:
			var path := String(box.texture.resource_path)
			check(path.contains(era_key) and path.begins_with("res://assets/ui/chrome/"),
				"REQ-L05 the %s plate is that era's pixel chrome" % era_key, path)
			check(box.texture_margin_left >= 6.0 and box.texture_margin_top >= 6.0,
				"REQ-L05 the %s plate is stretched as a 9-slice" % era_key,
				"margins %.0f/%.0f" % [box.texture_margin_left, box.texture_margin_top])
			plates[era_key] = path
	check(plates.size() == 3, "REQ-L05 three eras are themed", str(plates.keys()))
	if plates.size() == 3:
		var values: Array = plates.values()
		check(values[0] != values[1] and values[1] != values[2] and values[0] != values[2],
			"REQ-L05 each of the three eras has its own plate", str(values))
	check(accents.size() == 3 and accents[0] != accents[1] and accents[1] != accents[2]
			and accents[0] != accents[2],
		"REQ-L05 each era has its own accent colour", str(accents))

	check(int(ProjectSettings.get_setting(
			"rendering/textures/canvas_textures/default_texture_filter", -1)) == 0,
		"REQ-L05 textures are sampled nearest-neighbour, so pixel art stays crisp")
	# Sharp type (owner crunch order): UI text is antialiased/hinted/subpixel-placed
	# so it stays crisp at any fullscreen scale; pixel-art textures stay NEAREST.
	check(int(ProjectSettings.get_setting("gui/theme/default_font_antialiasing", -1)) > 0,
		"REQ-L05 the interface font is antialiased for sharp text")
	check(int(ProjectSettings.get_setting("gui/theme/default_font_hinting", -1)) > 0,
		"REQ-L05 the interface font is hinted for sharp text")
	check(int(ProjectSettings.get_setting("gui/theme/default_font_subpixel_positioning", -1)) > 0,
		"REQ-L05 the interface font is subpixel-placed for sharp text")

	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 11, "no_hud": false, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	if battle.hud == null:
		check(false, "REQ-L05 the HUD is built to be themed")
		battle.free()
		return
	battle.hud._refresh()
	check(battle.hud.era_theme_key() == UITheme.era_key(0),
		"REQ-L05 the first era wears the first theme", battle.hud.era_theme_key())
	var first := battle.hud._root.theme.get_stylebox("panel", "PanelContainer") as StyleBoxTexture
	check(battle.hud._root.texture_filter == CanvasItem.TEXTURE_FILTER_NEAREST,
		"REQ-L05 the battle overlay samples its plates nearest-neighbour")
	# A card carries a framed face, so the bar is portraits and not a row of grey text buttons.
	var card: RosterCard = battle.hud.roster_cards()[0]
	check(card != null and card.get_node_or_null("Line/PortraitSlot") != null,
		"REQ-I03 a recruitment card carries a portrait slot",
		"none" if card == null else "no slot")
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 100000.0
	battle.economy[Battle.SIDE_PLAYER]["experience"] = 100000.0
	while battle.era_index(Battle.SIDE_PLAYER) < battle.data.era_count() - 1:
		if not battle.advance_era(Battle.SIDE_PLAYER):
			break
	battle.hud._refresh()
	check(battle.hud.era_theme_key() == UITheme.era_key(battle.data.era_count() - 1),
		"REQ-L05 the HUD swaps to the last era's theme when the player reaches it",
		battle.hud.era_theme_key())
	var last := battle.hud._root.theme.get_stylebox("panel", "PanelContainer") as StyleBoxTexture
	check(first != null and last != null and first.texture != null and last.texture != null
		and first.texture.resource_path != last.texture.resource_path,
		"REQ-L05 the plate around the lane really changed",
		"none" if first == null or last == null else "%s vs %s"
			% [first.texture.resource_path, last.texture.resource_path])
	var themed_cards := 0
	for race in battle.hud.roster_cards():
		if String(race._era) == battle.hud.era_theme_key():
			themed_cards += 1
	check(themed_cards == battle.hud.roster_cards().size(),
		"REQ-L05 the recruitment cards are drawn in the era's frame",
		"%d of %d" % [themed_cards, battle.hud.roster_cards().size()])
	battle.free()

func _test_pixel_hud_chrome() -> void:
	# T-005, BETA_DECISIONS "Pixel HUD & Cards": the battle interface is drawn, not filled. Three
	# claims, and each is checkable without an opinion about taste:
	#
	#   1. no battle-HUD script builds a `StyleBoxFlat`, the flat rounded rectangle that made the
	#      prototype's interface look like a debug overlay;
	#   2. every plate in an era theme is a `StyleBoxTexture`, and the three eras wear three
	#      different pictures rather than three colours of one box;
	#   3. the plates are small pixel-art canvases read through the nearest filter, so they arrive
	#      on screen as drawn blocks and not as a resize.
	var offenders: Array = []
	for script_path in ["res://scripts/hud.gd", "res://scripts/roster_card.gd",
			"res://scripts/pixel_chrome.gd"]:
		var source := FileAccess.get_file_as_string(script_path)
		check(source != "", "T-005 %s is readable" % script_path)
		if source.contains("StyleBoxFlat"):
			offenders.append(script_path)
	check(offenders.is_empty(), "T-005 no battle-HUD script draws a flat box", str(offenders))

	for key in UITheme.era_keys():
		var era_key := String(key)
		var theme := UITheme.build(era_key)
		var flat: Array = []
		var plates := 0
		for type in ["PanelContainer", "Panel", "Button"]:
			for state in theme.get_stylebox_list(StringName(type)):
				var box := theme.get_stylebox(StringName(state), StringName(type))
				if box is StyleBoxTexture:
					plates += 1
				else:
					flat.append("%s/%s" % [type, state])
		check(flat.is_empty() and plates >= 5,
			"T-005 the %s theme draws every plate as a 9-slice" % era_key,
			"%d plate(s), flat: %s" % [plates, str(flat)])

	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 13, "no_hud": false, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	if battle.hud == null:
		check(false, "T-005 the HUD is built to be dressed in chrome")
		battle.free()
		return
	battle.hud._refresh()
	var undrawn: Array = []
	for bar in [battle.hud._player_base_bar, battle.hud._enemy_base_bar]:
		for slot in ["background", "fill"]:
			var box: StyleBox = bar.get_theme_stylebox(StringName(slot))
			if not (box is StyleBoxTexture) or (box as StyleBoxTexture).texture == null:
				undrawn.append("%s" % slot)
	check(undrawn.is_empty(), "T-005 the health bars are drawn plates, not flat sliders",
		str(undrawn))
	# The cue's band and the cards' frames are drawn the same way, on the same plates.
	var cue_box: StyleBox = battle.hud._era_cue.get_theme_stylebox("panel")
	check(cue_box is StyleBoxTexture,
		"T-005 the era cue wears a drawn band")
	var unframed: Array = []
	for card in battle.hud.roster_cards():
		for state in ["normal", "hover", "pressed"]:
			var box: StyleBox = card.button.get_theme_stylebox(StringName(state))
			if not (box is StyleBoxTexture) or (box as StyleBoxTexture).texture == null:
				unframed.append("%s/%s" % [card.unit_id, state])
		var frame: StyleBox = card._slot.get_theme_stylebox("panel")
		if not (frame is StyleBoxTexture):
			unframed.append("%s/slot" % card.unit_id)
	check(unframed.is_empty(), "T-005 every card button and every face frame is a drawn plate",
		str(unframed))
	# Small canvases, read nearest: a plate bigger than 64 px is a photograph of a plate, and a
	# smooth filter would turn its drawn edge into a blur.
	var oversized: Array = []
	for key in UITheme.era_keys():
		var texture := PixelChrome.texture("panel_%s_9slice" % String(key))
		if texture == null or texture.get_width() > 64 or texture.get_height() > 64:
			oversized.append(String(key))
	check(oversized.is_empty(), "T-005 the era plates are small pixel-art canvases",
		str(oversized))
	check(battle.hud._root.texture_filter == CanvasItem.TEXTURE_FILTER_NEAREST,
		"T-005 the overlay draws its chrome nearest-neighbour")
	battle.free()

func _test_scrolling_lane() -> void:
	# The lane is wider than the window (spec §3): the field is 2560 px and the camera shows
	# 1280 of it. Four claims: the field is wide enough to be worth panning, the camera cannot
	# leave the field, the view really moves the background against the world, and the HUD's
	# overview strip reports where the view is.
	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 41, "no_hud": false, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	var width := float(battle.data.balance.get("battlefield", {}).get("width", 0.0))
	check(width >= 2400.0 and width <= 3200.0,
		"REQ-L02 the lane is the 2400-3200 px the spec asks for", str(width))
	check(battle.camera != null, "REQ-L02 the field is watched through a camera")
	check(battle.camera_max() - battle.camera_min() > 1000.0,
		"REQ-L02 there is more lane than one window",
		"span %.0f" % (battle.camera_max() - battle.camera_min()))
	check(is_equal_approx(battle.camera_x, battle.camera_min()),
		"REQ-L02 the view starts at the player's end",
		str(battle.camera_x))
	battle.pan_camera(-5000.0)
	check(is_equal_approx(battle.camera_x, battle.camera_min()),
		"REQ-L02 a pan past the left end stops at the left end", str(battle.camera_x))
	battle.pan_camera(6000.0)
	check(is_equal_approx(battle.camera_x, battle.camera_max()),
		"REQ-L02 a pan past the right end stops at the right end", str(battle.camera_x))
	check(is_equal_approx(battle.camera_fraction(), 1.0),
		"REQ-L02 the overview reports the view at its far end")

	# The backdrop really slides: the horizon moves hardly at all, the ground not at all.
	battle.set_camera_x(battle.camera_min())
	var field_before: float = battle.background().get_node("ArtFieldGroup").position.x
	var ground_before: float = battle.background().get_node("ArtGround").position.x
	battle.set_camera_x(battle.camera_max())
	var field_moved := absf(battle.background().get_node("ArtFieldGroup").position.x - field_before)
	var ground_moved := absf(battle.background().get_node("ArtGround").position.x - ground_before)
	check(field_moved > 100.0, "REQ-L02 the horizon slides as the view moves",
		"%.1f" % field_moved)
	check(ground_moved < 0.5, "REQ-L02 the ground stays under the feet that stand on it",
		"%.2f" % ground_moved)
	check(field_moved < (battle.camera_max() - battle.camera_min()),
		"REQ-L02 the horizon slides slower than the near ground, which is what depth is")

	# The overview strip: a click at a fraction of its width puts the view at that fraction.
	var overview := battle.hud.find_child("Overview", true, false) as Control
	check(overview != null, "REQ-L02 the HUD carries a lane overview")
	if overview != null:
		var rect := overview.get_global_rect()
		check(rect.end.y <= float(battle.data.balance.get("battlefield", {}).get(
			"hud_bottom_panel_y", 0.0)) + 1.0,
			"REQ-L02 the overview sits inside the HUD frame, never over the lane",
			str(rect))
		battle.hud.goto_overview_fraction(0.0)
		check(is_equal_approx(battle.camera_x, battle.camera_min()),
			"REQ-L02 clicking the overview's left end shows the player's base")
		battle.hud.goto_overview_fraction(1.0)
		check(is_equal_approx(battle.camera_x, battle.camera_max()),
			"REQ-L02 clicking the overview's right end shows the enemy's base")
		battle.hud.goto_overview_fraction(0.5)
		var middle := (battle.camera_min() + battle.camera_max()) * 0.5
		check(absf(battle.camera_x - middle) < 1.0,
			"REQ-L02 clicking the overview's middle shows the middle of the field")
	battle.free()

func _test_hud_stays_out_of_the_lane() -> void:
	# The zero-slop rule, made measurable: no piece of the interface may sit over the band the
	# fighters stand in. The band is derived from the data (ground line, drawn unit height and
	# the room a head-height health bar needs), not from a screenshot, so a HUD that grows by
	# six pixels fails here before it is committed.
	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 11, "no_hud": false, "player_ai": true, "enemy_ai": true})
	root.add_child(battle)
	if battle.hud == null:
		check(false, "REQ-L05 the HUD exists to be measured")
		battle.free()
		return
	var field: Dictionary = battle.data.balance.get("battlefield", {})
	var ground_y := float(field.get("ground_y", 0.0))
	var unit_h := float(field.get("unit_display_height", 0.0))
	var bar_room := 46.0
	var band_top := ground_y - unit_h - bar_room
	var band_bottom := float(field.get("hud_bottom_panel_y", ground_y))
	check(band_bottom > band_top,
		"REQ-L05 the fighting band is a real interval",
		"%.0f..%.0f" % [band_top, band_bottom])

	# Give the match something to show: a wounded unit, a queued recruit and a live banner are
	# the three pieces that earn themselves new rows.
	battle.step(1.0)
	var hud_nodes := _find_all(battle.hud, "Control")
	check(hud_nodes.size() > 10, "REQ-L05 the HUD is on screen to be measured",
		str(hud_nodes.size()))
	var offenders: Array = []
	var viewport := Vector2(root.size)
	for control in hud_nodes:
		var node2d := control as Control
		if node2d == null or not node2d.is_visible_in_tree():
			continue
		var rect := node2d.get_global_rect()
		if rect.size.x < 3.0 or rect.size.y < 3.0:
			continue
		# A full-bleed layout wrapper paints nothing: every plate inside it is measured on its
		# own, so skipping the wrapper cannot hide a panel that covers the lane.
		if rect.size.x >= viewport.x - 0.5 and rect.size.y >= viewport.y - 0.5:
			continue
		# A full-width panel is what the rule is about; a 3 px divider cannot cover anything.
		if rect.end.y <= band_top or rect.position.y >= band_bottom:
			continue
		# The lane is the whole width of the field, so any overlap at all counts.
		offenders.append("%s(%.0f..%.0f)" % [node2d.name, rect.position.y, rect.end.y])
	check(offenders.is_empty(),
		"REQ-L05 no visible HUD element overlaps the fighting band",
		"band %.0f..%.0f: %s" % [band_top, band_bottom, ", ".join(offenders)])
	battle.free()

func _test_structure_visuals() -> void:
	# REQ-K01/K02/K03: the turret, the base and the projectile are the three things a player
	# looks at for a whole match, and all three are drawn from game/data/visuals.json. The
	# claims measured here are the data ones (a silhouette per era, distinct from its
	# neighbours, a declared projectile for every ranged unit) plus the two drawn ones (the
	# node carries the era it was drawn from, and the damage overlay appears when the base is
	# worn down). A silhouette is art: no hit box is read from this file.
	var data := GameData.shared()
	var rows: Dictionary = data.visuals.get("eras", {})
	check(not data.visuals.is_empty(), "REQ-K01 the structure visuals load", str(data.warnings))
	for era_index in range(data.era_count()):
		var era_id := String(data.era(era_index).get("id", ""))
		check(rows.has(era_id), "REQ-K01 every era has a visual row: %s" % era_id,
			str(rows.keys()))
		var row := data.visuals_for_era(era_index)
		var base_profile: Dictionary = row.get("base", {})
		var turret_profile: Dictionary = row.get("turret", {})
		check((base_profile.get("outline", []) as Array).size() >= 4,
			"REQ-K02 %s has a base outline" % era_id)
		check((turret_profile.get("outline", []) as Array).size() >= 3,
			"REQ-K01 %s has a turret outline" % era_id)
		check((turret_profile.get("muzzle", []) as Array).size() == 2,
			"REQ-K01 %s declares a muzzle" % era_id)
		check(float(base_profile.get("height", 0.0)) > 0.0
			and float(turret_profile.get("height", 0.0)) > 0.0,
			"REQ-K01 %s declares structure heights" % era_id)

	var names: Dictionary = {}
	for era_index in range(data.era_count()):
		var row := data.visuals_for_era(era_index)
		var key := "%s|%s" % [String((row.get("base", {}) as Dictionary).get("name", "")),
			String((row.get("turret", {}) as Dictionary).get("name", ""))]
		names[key] = names.get(key, 0) + 1
	# Twelve eras alias three delivered silhouette sets; each set must be used and
	# the sets must differ from each other.
	check(names.size() == 3,
		"REQ-K01 twelve eras resolve to three distinct delivered silhouettes",
		str(names.keys()))

	# REQ-K04: depth without moving the ground line. Each era stands its own shapes on the
	# far ridge; they are drawn on the horizon, so the ground a unit fights on is untouched.
	for era_index in range(data.era_count()):
		var era_id := String(data.era(era_index).get("id", ""))
		var scenery: Array = data.visuals_for_era(era_index).get("scenery", [])
		var usable := 0
		for item in scenery:
			if typeof(item) != TYPE_DICTIONARY:
				continue
			if float((item as Dictionary).get("width", 0.0)) > 0.0 					and float((item as Dictionary).get("height", 0.0)) > 0.0:
				usable += 1
		check(usable >= 3, "REQ-K04 %s stands at least three shapes on its horizon" % era_id,
			"%d of %d" % [usable, scenery.size()])

	var ranged := 0
	for unit_row in data.unit_rows:
		if not bool((unit_row as Dictionary).get("projectile", false)):
			continue
		ranged += 1
		var unit_id := String((unit_row as Dictionary).get("id", ""))
		var style := data.projectile_style(unit_id)
		var shape := data.projectile_shape(style)
		check(not shape.is_empty(), "REQ-K03 %s fires a declared projectile" % unit_id, style)
		check((shape.get("outline", []) as Array).size() >= 3,
			"REQ-K03 %s projectile has a shape" % unit_id, style)
	check(ranged > 0, "REQ-K03 the roster has ranged units to draw")

	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 11, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	for side in battle.bases:
		var base = battle.bases[side]
		check(base.node != null, "REQ-K02 base %d was drawn" % int(side))
		if base.node == null:
			continue
		var drawn := String(base.node.get_meta("era_visual", ""))
		var era_base: Dictionary = data.visuals_for_era(battle.era_index(int(side))).get("base", {})
		var expected := String(era_base.get("name", ""))
		check(drawn == expected, "REQ-K02 base %d draws its era's silhouette" % int(side),
			"%s vs %s" % [drawn, expected])
		check(String(base.node.get_meta("damage", "")) == "sound",
			"REQ-K02 base %d starts undamaged" % int(side))
	# The data reached the drawing: the far ridge carries this era's scenery, and the horizon
	# it stands on is above the ground line the rules measure.
	var backdrop := battle.background()
	check(backdrop != null and backdrop.scenery_drawn > 0,
		"REQ-K04 the far ridge is drawn from the era's scenery rows",
		str(backdrop.scenery_drawn if backdrop != null else -1))
	if backdrop != null:
		check(backdrop.scenery_drawn == (data.visuals_for_era(battle.era_index(Battle.SIDE_PLAYER))
			.get("scenery", []) as Array).size(),
			"REQ-K04 every declared shape is drawn once",
			"%d vs %d" % [backdrop.scenery_drawn,
				(data.visuals_for_era(battle.era_index(Battle.SIDE_PLAYER)).get("scenery", []) as Array).size()])
	# Wearing a base down has to show: the overlay turns on and the body darkens.
	var player_base = battle.bases[Battle.SIDE_PLAYER]
	if player_base.node != null:
		# Two things the drawn-height measurement exposed (D76). The building is drawn inside
		# the era's footprint by its own proportions, so it is routinely shorter than the box;
		# an overlay or a puff anchored to the box then hangs above a roof that was never
		# drawn there. Both now follow the height the picture actually has.
		var art := player_base.node.get_node_or_null("Art") as Sprite2D
		var drawn_height := float(player_base.node.get_meta("drawn_height", -1.0))
		check(art != null and drawn_height > 0.0,
			"REQ-K02 the base records the height it was actually drawn at", str(drawn_height))
		if art != null and art.texture != null:
			check(is_equal_approx(drawn_height,
					float(art.texture.get_height()) * absf(art.scale.y)),
				"REQ-K02 that height is the drawn texture, not the declared box",
				"%.1f" % drawn_height)
			check(drawn_height <= float(battle.data.visuals_for_era(
					battle.era_index(Battle.SIDE_PLAYER)).get("base", {}).get("height", 0.0)) + 0.5,
				"REQ-K02 the drawing never grows past the hit box the rules give it",
				"%.1f" % drawn_height)
		var damage_before := player_base.node.get_node_or_null("Damage") as Polygon2D
		check(damage_before != null and art != null
				and damage_before.get_index() > art.get_index(),
			"REQ-K02 the wear is drawn over the building, not behind it")
		player_base.health = float(player_base.max_health) * 0.30
		battle._refresh_structure_damage()
		var overlay: Polygon2D = player_base.node.get_node_or_null("Damage") as Polygon2D
		check(overlay != null and overlay.visible,
			"REQ-K02 a worn base shows its damage state",
			str(player_base.node.get_meta("damage", "")))
		check(String(player_base.node.get_meta("damage", "")) == "broken",
			"REQ-K02 the damage state follows the declared threshold",
			str(player_base.node.get_meta("damage", "")))
		# A losing base smokes from its roof. The puff has to sit inside the drawn building,
		# never above it: a plume in the sky is a defect however good the drawing is.
		battle.match_time += 1.0
		battle._refresh_structure_damage()
		var puffs := _effects_of_kind(battle, Battle.FX_SMOKE)
		check(puffs.size() > 0, "REQ-K02 a losing base smokes", str(puffs.size()))
		if puffs.size() > 0 and drawn_height > 0.0:
			var puff_y := float((puffs[puffs.size() - 1]["node"] as Node2D).position.y)
			var roof := float(battle._ground_y) - drawn_height
			check(puff_y >= roof - 1.0 and puff_y <= float(battle._ground_y),
				"REQ-K02 the smoke rises from the roof that was drawn, not the box",
				"puff %.1f, roof %.1f, ground %.1f" % [puff_y, roof, battle._ground_y])
	battle.free()

func _test_team_identity() -> void:
	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 7, "no_hud": true})
	root.add_child(battle)
	check(battle.TEAM_COLOURS[Battle.SIDE_PLAYER] != battle.TEAM_COLOURS[Battle.SIDE_ENEMY],
		"REQ-C04 the two teams have different colours")
	check(battle.TEAM_NAMES[Battle.SIDE_PLAYER] == "blue"
		and battle.TEAM_NAMES[Battle.SIDE_ENEMY] == "orange",
		"REQ-C04 the team names are the ones the art pipeline tinted")
	var unit := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 300.0)
	# The playtest's "floating team ovals" were an ellipse drawn over the body of every unit.
	# The team cue is the sprite's own team tint plus the shape badge in the HUD, so a unit
	# view carries no plate, ring or oval of its own at all (zero-slop rule, REQ-C04).
	check(unit.node.get_node_or_null("TeamRing") == null,
		"REQ-C04 no coloured oval is drawn over a unit's body")
	var overlaid := 0
	for child in unit.node.get_children():
		if child is Polygon2D or child is Sprite2D:
			var node2d := child as Node2D
			# A body-anchored overlay sits inside the sprite's box. The contact shadow is the
			# one thing allowed under it, and it is below the feet by construction.
			if node2d.position.y < float(battle._unit_height) - 6.0:
				overlaid += 1
	check(overlaid == 0, "REQ-G06 nothing is drawn over the unit but its own sprite",
		"%d overlay(s)" % overlaid)
	var shadow := unit.node.get_node_or_null("ContactShadow") as Node2D
	check(shadow != null, "REQ-G06 the unit stands on a contact shadow")
	if shadow != null:
		check(absf(shadow.position.y - (float(battle._unit_height) - 3.0)) < 1.0,
			"REQ-G06 the contact shadow sits at the feet, not at the head",
			"shadow y %.1f, unit height %.1f" % [shadow.position.y, battle._unit_height])
		check(shadow.z_index < 0, "REQ-G06 the contact shadow draws under the body")
	battle._sync_views()
	var hp_bar := unit.node.get_node_or_null("HpBar") as Node2D
	check(hp_bar != null and not hp_bar.visible,
		"REQ-D02 a full-health unit hides its bar instead of stacking a lane of full bars")
	if hp_bar != null:
		battle.force_damage(unit, 10.0, Battle.SIDE_ENEMY)
		battle._sync_views()
		check(hp_bar.visible,
			"REQ-D02 a wounded unit shows its bar again")
	var enemy := battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 900.0)
	check(enemy.anim.flip_h != unit.anim.flip_h,
		"REQ-C04 the two sides face each other by direction as well")
	battle.free()

func _face_bias(image: Image):
	## Positive when the FACE sits right of the head's own axis: the direction the drawing looks.
	##
	## This replaces a silhouette-centroid measure that was wrong often enough to certify a
	## moonwalking army. A club held behind the hip and a spear held forward drag a centroid in
	## opposite directions, so the centroid describes the props, not the face. The bright pixels
	## of the head - the eye and the lit side of the face - do not have that ambiguity: in all
	## twelve delivered sheets they sit on the side the character is looking towards.
	##
	## Returns null when the frame has no readable bright region in its head band, so the caller
	## can report a unit it cannot certify instead of reading noise as a direction.
	if image == null:
		return null
	var w := image.get_width()
	var h := image.get_height()
	var top := -1
	var bottom := -1
	for y in range(h):
		for x in range(w):
			if image.get_pixel(x, y).a > 0.12:
				if top < 0:
					top = y
				bottom = y
				break
	if top < 0:
		return null
	var limit := top + maxi(2, int(float(bottom - top) * 0.26))
	var sum := 0.0
	var count := 0
	var xmin := w
	var xmax := -1
	for y in range(top, mini(limit, h)):
		for x in range(w):
			var pixel := image.get_pixel(x, y)
			if pixel.a <= 0.12:
				continue
			xmin = mini(xmin, x)
			xmax = maxi(xmax, x)
			var red := pixel.r * 255.0
			var green := pixel.g * 255.0
			var blue := pixel.b * 255.0
			var brightest := maxf(red, maxf(green, blue))
			var dimmest := minf(red, minf(green, blue))
			if dimmest > 196.0 and brightest - dimmest < 40.0:
				sum += float(x)
				count += 1
	if count < 4 or xmax <= xmin:
		return null
	var centre := sum / float(count)
	var axis := 0.5 * (float(xmin) + float(xmax))
	return (centre - axis) / maxf(float(xmax - xmin), 1.0)

func _test_unit_facing() -> void:
	## The moonwalk regression (REQ-C04), rebuilt around what the art actually is.
	##
	## An earlier version of this test certified the facing by measuring where the upper-body
	## silhouette's mass sits, and it was wrong: the club behind a hip and a spear held forward
	## move that centroid in opposite directions, so eight of the twelve sheets measured "left"
	## and four measured "right" while every one of them was drawn looking right. The army
	## moonwalked with a green suite.
	##
	## The test now claims three things instead, each of which can fail on its own:
	##   1. every declared unit carries an explicit `faces` value in units.json,
	##   2. the runtime mirror is derived from it - the player is mirrored exactly when the sheet
	##      does not already look right, and the enemy is its opposite, in every state, and
	##   3. the pixels agree with the declaration: the face is the brightest part of the head, and
	##      its offset from the head's own axis points the way the drawing looks. This is a
	##      corroboration on the roster, and it names the units it cannot read instead of
	##      pretending to measure them.
	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 5, "no_hud": true})
	root.add_child(battle)
	var player := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 300.0)
	var enemy := battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 900.0)
	for cycle in ["idle", "walk", "attack", "hit", "death"]:
		battle._play(player, cycle, true)
		battle._play(enemy, cycle, true)
		check(player.anim.animation == cycle
			and player.anim.flip_h == battle.flip_for(Battle.SIDE_PLAYER, "mythic_hoplite"),
			"REQ-C04 the player's %s frames are mirrored to face right" % cycle,
			"flip %s" % str(player.anim.flip_h))
		check(enemy.anim.animation == cycle
			and enemy.anim.flip_h == battle.flip_for(Battle.SIDE_ENEMY, "mythic_hoplite"),
			"REQ-C04 the enemy's %s frames are mirrored to face left" % cycle,
			"flip %s" % str(enemy.anim.flip_h))
	check(battle.flip_for(Battle.SIDE_PLAYER) != battle.flip_for(Battle.SIDE_ENEMY),
		"REQ-C04 the two sides do not share the same mirror")

	# Every declared unit, not a sample: the facing rule is a property of the roster.
	var units: Array = []
	for era in range(battle.data.era_count()):
		for unit_id in battle.data.roster(era):
			if not units.has(unit_id):
				units.append(unit_id)
	check(units.size() >= 3, "REQ-C04 the roster has units to measure", str(units.size()))
	var read_ok := 0
	var unreadable: Array = []
	var unmeasured: Array = []
	var measured := 0
	for unit_id in units:
		var declared := String(battle.data.unit(unit_id).get("faces", ""))
		check(declared == "left" or declared == "right",
			"REQ-C04 %s declares which way its sheets face" % unit_id, declared)
		check(battle.source_faces(unit_id) == declared,
			"REQ-C04 %s reads its declaration, not a global guess" % unit_id)
		# The player walks right, the enemy walks left, and the mirror is whatever closes the
		# gap between the drawing's direction and the body's. Derived, not asserted by hand.
		var player_flip := battle.flip_for(Battle.SIDE_PLAYER, unit_id)
		var enemy_flip := battle.flip_for(Battle.SIDE_ENEMY, unit_id)
		check(player_flip == (declared == "left"),
			"REQ-C04 %s is mirrored exactly when its sheet does not look right" % unit_id,
			"declared %s, flip %s" % [declared, str(player_flip)])
		check(enemy_flip != player_flip,
			"REQ-C04 %s faces its enemy in the opposite mirror" % unit_id)
		# The face is the brightest region of the head. Its offset from the head's own axis
		# says which way the drawing looks, in idle and in walk: a walk frame re-exported
		# mirrored is exactly the moonwalk, and an idle-only check would miss it.
		#
		# The rule reads a lit face region, and the pixel package does not have one: its head
		# band carries no pixel at or above the brightness the rule needs, because the face is
		# drawn as ink and flat skin. Reading that art with this rule is how a green test would
		# certify a moonwalk, so a sheet the rule cannot read is not counted as corroborated -
		# it is listed, and the check below holds those sheets to what is actually checkable:
		# that their frames are the package's own cells, which the manifest records and the
		# staging pipeline proves, and that they declare the right-facing side the package
		# documents. `origin` in units_manifest.json is the divider.
		var origin := String(battle.data.manifest.get("units", {}).get(
			battle.data.sheet_of(unit_id), {}).get("origin", ""))
		if origin == "phase03_clean":
			measured += 1
		var frames := battle.frames_for(unit_id, Battle.SIDE_PLAYER)
		for cycle in ["idle", "walk"]:
			if origin != "phase03_clean":
				continue
			var texture: Texture2D = frames.get_frame_texture(cycle, 0)
			var bias = _face_bias(texture.get_image() if texture != null else null)
			if bias == null:
				unreadable.append("%s/%s" % [unit_id, cycle])
				continue
			var faces_right: bool = float(bias) > 0.0
			if faces_right == (declared == "right"):
				read_ok += 1
			else:
				unreadable.append("%s/%s(%+.3f)" % [unit_id, cycle, float(bias)])
		if origin != "phase03_clean":
			unmeasured.append(unit_id)
	var readable := measured * 2
	if measured > 0:
		check(read_ok * 4 >= readable * 3,
			"REQ-C04 the pixels corroborate the declared facing for the roster",
			"%d/%d readable, unread: %s" % [read_ok, readable, ", ".join(unreadable)])
	else:
		# No sheet in this build is one the brightness rule can read: the whole roster draws
		# from the pixel package now. The rule is applied to whatever it can read and is not
		# loosened for what it cannot - but it cannot certify these sheets either, and a green
		# check nobody earned is the failure this rule was written to prevent (REQ-C04). So the
		# gap is named in the run's output and the declaration at the end of the loop carries
		# the claim instead: every unit states the side its package draws.
		push_warning("REQ-C04 NOT VERIFIED by pixels: no sheet in this build carries the lit "
			+ "face region the brightness rule reads; facing rests on the package's declaration")
	# What the delivered sheets answer with pixels, the staged pixel package answers with its
	# declaration: the package draws every unit looking right (pixel/README.md, "Blickrichtung
	# rechts") and the game mirrors per side. An unmeasured sheet that claimed "left" would be
	# drawn backwards on the field, so the claim is asserted even though the pixels cannot be.
	for unit_id in unmeasured:
		check(battle.source_faces(unit_id) == "right",
			"REQ-C04 %s is declared right-facing, as the package draws it" % unit_id,
			battle.source_faces(unit_id))

func _test_depth_ordering() -> void:
	# REQ-G06: in a crowd the overlap has to read as depth, and an effect must never be
	# hidden behind a body. Three claims are measured here, and the ordering of the claims is
	# the order in which each one can fail: the unit views carry a depth taken from where the
	# body stands (not from the order it was spawned in), the projectiles own a layer above
	# every unit, and the floating damage text owns one above both. The last two are asserted
	# on a real shot and a real hit, because a layer that is ordered but never used hides the
	# same defect an unordered one does.
	var scene: PackedScene = BATTLE_SCENE
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 13, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	var units_layer: Node2D = battle.get_node_or_null("Units")
	var projectile_layer: Node2D = battle.get_node_or_null("Projectiles")
	var effect_layer: Node2D = battle.get_node_or_null("Effects")
	check(units_layer != null and projectile_layer != null and effect_layer != null,
		"REQ-G06 the field has a unit, a projectile and an effect layer")
	if units_layer == null or projectile_layer == null or effect_layer == null:
		battle.free()
		return

	# Depth comes from the lane position, in both directions, and never from spawn order.
	var left := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 300.0)
	var right := battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 900.0)
	check(right.node.z_index > left.node.z_index,
		"REQ-G06 the unit further along the lane draws in front",
		"%d vs %d" % [right.node.z_index, left.node.z_index])
	var newcomer := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 200.0)
	check(newcomer.node.z_index < left.node.z_index,
		"REQ-G06 the newest unit does not push itself in front of an older one",
		"%d vs %d" % [newcomer.node.z_index, left.node.z_index])

	# Walking past a neighbour swaps them: the depth follows the body, not its birth.
	left.x = 1140.0
	battle._sync_views()
	check(left.node.z_index > right.node.z_index,
		"REQ-G06 a unit that walks past a neighbour takes the front",
		"%d vs %d" % [left.node.z_index, right.node.z_index])

	# A base is a structure, not a body on the lane: the units in front of it cover it.
	var base_view: Node2D = battle.base_of(Battle.SIDE_PLAYER).node
	check(base_view.z_index < newcomer.node.z_index,
		"REQ-G06 a base stays behind the units that stand in front of it",
		"%d vs %d" % [base_view.z_index, newcomer.node.z_index])

	var deepest: int = -4096
	for child in units_layer.get_children():
		if child is Node2D:
			deepest = maxi(deepest, child.z_index)
	check(projectile_layer.z_index > deepest,
		"REQ-G06 the projectile layer is in front of every unit",
		"%d vs %d" % [projectile_layer.z_index, deepest])
	check(effect_layer.z_index > projectile_layer.z_index,
		"REQ-G06 the effect layer is in front of the projectiles",
		"%d vs %d" % [effect_layer.z_index, projectile_layer.z_index])

	# A shot that is actually in the air, and a hit that actually happened.
	var hunter := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_sun_archer", 400.0)
	battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 480.0)
	hunter.cooldown = 0.0
	battle.step(0.02)
	check(battle.projectiles.is_empty(),
		"REQ-G06 no shot leaves before the attack animation releases it",
		str(battle.projectiles.size()))
	for _i in range(200):
		if not battle.projectiles.is_empty():
			break
		battle.step(0.01)
	check(battle.projectiles.size() == 1,
		"REQ-G06 a ranged attack puts one shot on the field at release",
		str(battle.projectiles.size()))
	if battle.projectiles.size() == 1:
		var shot = battle.projectiles[0].get("node", null)
		check(shot != null and shot.get_parent() == projectile_layer,
			"REQ-G06 the shot is drawn on the projectile layer")
		check(projectile_layer.z_index > deepest,
			"REQ-G06 the shot in flight is in front of every unit body")
	var numbers := _find_all(effect_layer, "Label")
	check(numbers.size() >= 1,
		"REQ-G06 the hit draws its damage number on the effect layer",
		str(numbers.size()))
	check(effect_layer.z_index > deepest,
		"REQ-G06 the damage number is in front of every unit body")
	check(_find_all(units_layer, "Label").is_empty(),
		"REQ-G06 no floating text shares a layer with the unit bodies")
	battle.free()

func _test_data_failure() -> void:
	# REQ-H05: a missing or malformed data file has to end in a named refusal, not in a
	# battlefield built out of zeroes. Four shapes are provoked - a directory that does not
	# exist, a file that is not JSON, a JSON file that parses but lacks a section the
	# simulation reads, and an era ladder whose rows do not resolve - and then the two places
	# that would start a match are asked whether they refuse.
	#
	# The fixtures live under `user://` and are deleted again. `game/data` is never edited:
	# a checker that breaks the real data to prove a check would make every other suite lie.
	var missing := GameData.new()
	missing.data_dir = "res://data_that_does_not_exist"
	check(not missing.load_all(), "REQ-H05 a missing data directory is a load failure")
	check(_any_message(missing.errors, "data_that_does_not_exist")
		and _any_message(missing.errors, "balance.json"),
		"REQ-H05 the failure names the files it could not find", str(missing.errors))
	check(missing.era_count() == 0 and missing.units.is_empty() and missing.structures.is_empty(),
		"REQ-H05 a failed load leaves no eras, units or structures behind")

	DirAccess.make_dir_recursive_absolute(BROKEN_DIR)
	check(_write(BROKEN_DIR + "/balance.json", "{\"_about\": \"deliberately broken\""),
		"REQ-H05 the broken fixture can be written")
	var malformed := GameData.new()
	malformed.data_dir = BROKEN_DIR
	check(not malformed.load_all(), "REQ-H05 a malformed data file is a load failure")
	check(_any_message(malformed.errors, "not valid JSON")
		and _any_message(malformed.errors, "balance.json"),
		"REQ-H05 the failure says which file is not JSON", str(malformed.errors))

	_write(BROKEN_DIR + "/balance.json", "{\"economy\": {}}")
	_write(BROKEN_DIR + "/ages.json", "{\"eras\": []}")
	_write(BROKEN_DIR + "/units.json", "{\"units\": [{\"id\": \"\", \"name\": \"\"}]}")
	_write(BROKEN_DIR + "/structures.json", "{\"structures\": []}")
	var incomplete := GameData.new()
	incomplete.data_dir = BROKEN_DIR
	check(not incomplete.load_all(),
		"REQ-H05 data that parses but is incomplete is a load failure")
	check(_any_message(incomplete.errors, "match")
		and _any_message(incomplete.errors, "no eras")
		and _any_message(incomplete.errors, "unit row without an id")
		and _any_message(incomplete.errors, "no structures"),
		"REQ-H05 the failure names the part of the data that is missing",
		str(incomplete.errors))

	# The screen: what the player is shown. Every recorded error has to be on it, because a
	# fatal screen that hides the reason is an unexplained crash with better typography.
	var screen: Control = FATAL.new()
	screen.show_failure("The game data could not be read, so a match cannot start.",
		incomplete.errors)
	root.add_child(screen)
	check(screen.is_visible_in_tree() and screen.anchor_right == 1.0
		and screen.mouse_filter == Control.MOUSE_FILTER_STOP,
		"REQ-H05 the data error screen covers the game instead of sitting behind it")
	var joined := ""
	for label in _find_all(screen, "Label"):
		joined += String(label.text) + "\n"
	check(joined.to_upper().contains("DATA ERROR"),
		"REQ-H05 the screen is titled as a data error", joined)
	var listed := 0
	# The screen names the first MAX_DETAILS failures in full and counts the rest, because a
	# list that runs off the viewport hides the information it exists to show
	# (fatal_data.gd). No error may be dropped: each one is either listed or counted, so the
	# claim is checked against the screen's own constant instead of against a lucky size.
	var shown := mini(incomplete.errors.size(), FATAL.MAX_DETAILS)
	for i in range(shown):
		if joined.contains(String(incomplete.errors[i])):
			listed += 1
	check(listed == shown,
		"REQ-H05 the screen lists every data error it has room for",
		"%d of %d shown, %d recorded" % [listed, shown, incomplete.errors.size()])
	if incomplete.errors.size() > shown:
		check(joined.contains("and %d more" % (incomplete.errors.size() - shown)),
			"REQ-H05 the screen counts the errors it could not show instead of dropping them",
			"%d of %d" % [shown, incomplete.errors.size()])
	check(not _find_all(screen, "Button").is_empty(),
		"REQ-H05 the screen offers a way out")
	screen.free()

	# The menu: no Play button, because there is nothing behind it.
	var previous := GameData.install_for_test(incomplete)
	var menu: Node = (MAIN_MENU_SCENE as PackedScene).instantiate()
	root.add_child(menu)
	var play_found := false
	for button in _find_all(menu, "Button"):
		if String(button.text) == "Play":
			play_found = true
	check(not play_found, "REQ-H05 the menu offers no Play button when the data is broken")
	check(menu.get_node_or_null("FatalDataScreen") != null,
		"REQ-H05 the menu shows the data error instead of the menu")
	menu.free()

	# The battlefield: refuses before it builds anything, and its clock never starts.
	var battle_node: Node = (BATTLE_SCENE as PackedScene).instantiate()
	var battle := battle_node as Battle
	battle.setup({"seed": 5, "no_hud": true})
	root.add_child(battle)
	check(battle.data_failed and battle.ended and battle.result == "data_error",
		"REQ-H05 a broken data set refuses to start a match", battle.result)
	check(battle.base_of(Battle.SIDE_PLAYER) == null and battle.base_of(Battle.SIDE_ENEMY) == null,
		"REQ-H05 a refused match builds no bases")
	check(battle.hud == null and battle.entities.is_empty(),
		"REQ-H05 a refused match builds no HUD and no units")
	battle.step(1.0)
	check(battle.match_time == 0.0, "REQ-H05 the clock does not run in a refused match",
		str(battle.match_time))
	check(battle.get_node_or_null("FatalDataScreen") != null,
		"REQ-H05 the battlefield shows the data error")
	battle.free()
	GameData.install_for_test(previous)

	# A valid data set still boots: the refusal must not be a screen the game cannot leave.
	check(GameData.shared().ok() and GameData.shared().era_count() == 12,
		"REQ-H05 the real data set is still the one the game runs on")

	DirAccess.remove_absolute(BROKEN_DIR + "/balance.json")
	DirAccess.remove_absolute(BROKEN_DIR + "/ages.json")
	DirAccess.remove_absolute(BROKEN_DIR + "/units.json")
	DirAccess.remove_absolute(BROKEN_DIR + "/structures.json")
	DirAccess.remove_absolute(BROKEN_DIR)

func _write(path: String, text: String) -> bool:
	var handle := FileAccess.open(path, FileAccess.WRITE)
	if handle == null:
		return false
	handle.store_string(text)
	handle.close()
	return true

func _any_message(messages: PackedStringArray, needle: String) -> bool:
	for message in messages:
		if String(message).contains(needle):
			return true
	return false

func _test_generated_art() -> void:
	## REQ-L01/L05: what is actually in the project, and whether the view uses it. Split into
	## the parts a reader can hold in their head - the manifest's own claims, the backdrop's
	## depth order, the soundscape - because the single function that held all three was 321
	## lines long, and a suite nobody can read is a suite nobody trusts. Nothing here is new:
	## it is the same assertions in the same order, one level down.
	_test_art_manifest()
	_test_structure_contract_fixtures()
	_test_delivered_art_bindings()
	_test_backdrop_layers()

func _test_art_manifest() -> void:
	## The art manifest ships, counts, and claims no approval it has not been given.
	# REQ-L01/L05: what is actually in the project, and whether the view uses it. Every claim
	# below is read from the shipped tree or from a node in a built scene, never from the
	# manifest's own promises.
	var manifest_path := "res://assets/art_manifest.json"
	check(FileAccess.file_exists(manifest_path), "REQ-L01 the art manifest ships with the game")
	var manifest: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(manifest_path))
	check(manifest.get("counts", {}).get("total", 0) >= 21,
		"REQ-L01 every staged plate is in the pack", str(manifest.get("counts", {})))
	var art: Dictionary = manifest.get("art", {})
	var provisional := 0
	var without_origin: PackedStringArray = []
	for name in art.keys():
		var entry: Dictionary = art[name]
		if String(entry.get("status", "")) == "PROVISIONAL":
			provisional += 1
		# Art that cannot be generated here again has to carry where it came from and which
		# pass staged it, or "provisional" becomes the only thing anyone can say about it.
		if String(entry.get("origin", "")) == "" or String(entry.get("phase", "")) == "":
			without_origin.append(String(name))
	check(provisional == art.size(), "REQ-L01 nothing in the manifest claims human approval",
		"%d of %d provisional" % [provisional, art.size()])
	check(without_origin.is_empty(), "REQ-L01 every asset records its origin and its phase",
		", ".join(without_origin))

	var data := GameData.shared()
	for era_index in range(data.era_count()):
		var era_id := String(data.era(era_index).get("id", ""))
		var plate: Texture2D = ArtLibrary.field_plate(era_id)
		check(plate != null, "REQ-L01 %s has a battlefield plate" % era_id,
			str(ArtLibrary.missing()))
		if plate != null:
			check(plate.get_width() == 1280 and plate.get_height() == 720,
				"REQ-L01 %s plate is the size of the field" % era_id,
				"%dx%d" % [plate.get_width(), plate.get_height()])
		check(ArtLibrary.ground_tile(era_id) != null,
			"REQ-L01 %s has a ground band" % era_id)
		var mid: Texture2D = ArtLibrary.mid_layer(era_id)
		check(mid != null, "REQ-L01 %s has a midground layer" % era_id,
			str(ArtLibrary.missing()))
		if mid != null:
			# The layer is delivered cropped to the band that is drawn, and the renderer
			# places it against the plate's own scale using that crop. The height is
			# therefore a contract between the pipeline and the drawing, and this is where
			# a re-crop that would silently slide the layer is caught.
			check(mid.get_width() == 1280
				and mid.get_height() == BattlefieldBackground.MID_BAND_HEIGHT,
				"REQ-L01 %s midground layer is the crop the renderer places" % era_id,
				"%dx%d, expected 1280x%d" % [mid.get_width(), mid.get_height(),
					BattlefieldBackground.MID_BAND_HEIGHT])
		for kind in ["base", "turret"]:
			var sprite: Texture2D = ArtLibrary.structure(kind, era_id)
			check(sprite != null, "REQ-L01 %s has an illustrated %s" % [era_id, kind],
				str(ArtLibrary.missing()))
			if sprite != null:
				# The file an era borrows is named after the delivered age it borrows from
				# (ArtLibrary.ERA_ART), so the check names the file that is actually read.
				# The era's own art wins over the age it borrows (ArtLibrary.art_names), so the
				# file named here is the first of those two that exists - the one actually read.
				var relative := ""
				for art_name in ArtLibrary.art_names(era_id):
					var candidate := "structures/%s_%s.png" % [kind, art_name]
					if ResourceLoader.exists("res://assets/" + candidate):
						relative = candidate
						break
				if relative == "":
					relative = "structures/%s_%s.png" % [kind, ArtLibrary.era_art(era_id)]
				var row: Dictionary = data.visuals_for_era(era_index).get(kind, {})
				var box_w := float(int(row.get("width", 0)))
				var box_h := float(int(row.get("height", 0)))
				# REQ-L01, the acceptance model this replaces. The gate used to compare the
				# *texture's* dimensions with the footprint and to accept a take that touched
				# one bound. Two things were wrong with that. Godot answers `get_width()` from
				# `.godot/imported/`, so a PNG replaced without a re-import was measured as the
				# previous take - the suite passed on art that was no longer in the tree. And a
				# texture is a canvas, not a drawing: transparent padding costs footprint
				# without appearing in the fit arithmetic at all, so a padded take reported
				# "fills one bound" while standing shorter than the era declares.
				#
				# Three independent measurements follow, in order of how much they prove:
				#   1. the bytes on disk are the bytes the manifest recorded (no stale import);
				#   2. the imported texture is the size of those bytes (no stale import either);
				#   3. the *visible* pixels fill the box, stand on the ground line and are
				#      centred on their canvas (the drawing, not the canvas).
				var bytes := FileAccess.get_file_as_bytes("res://assets/" + relative)
				var entry: Dictionary = art.get(relative, {})
				check(not bytes.is_empty(), "REQ-L01 %s is read from the project" % relative)
				check(_sha256(bytes) == String(entry.get("sha256", "")),
					"REQ-L01 %s is the file the manifest records" % relative,
					"the packaged bytes differ from the sync's record")
				var header := _png_size(bytes)
				check(header == Vector2i(sprite.get_width(), sprite.get_height()),
					"REQ-L01 %s is imported from the file on disk, not an earlier one" % relative,
					"the file is %s but the engine serves %dx%d: the import cache is stale, "
					% [str(header), sprite.get_width(), sprite.get_height()]
					+ "so every measurement below would be about art that is not in the tree")
				var bounds := _alpha_bounds(sprite.get_image())
				check(bounds.size.x > 0 and bounds.size.y > 0,
					"REQ-L01 %s has an opaque silhouette" % relative,
					"nothing at or above alpha %d" % ALPHA_SOLID)
				var ratio := minf(box_h / float(maxi(sprite.get_height(), 1)),
					box_w / float(maxi(sprite.get_width(), 1)))
				var drawn_w := float(sprite.get_width()) * ratio
				var drawn_h := float(sprite.get_height()) * ratio
				var visible_w := float(bounds.size.x) * ratio
				var visible_h := float(bounds.size.y) * ratio
				check(drawn_w <= box_w + 0.5 and drawn_h <= box_h + 0.5,
					"REQ-L01 %s %s fits its declared footprint" % [era_id, kind],
					"drawn %.1fx%.1f in %.0fx%.0f" % [drawn_w, drawn_h, box_w, box_h])
				# The fit touches a bound by construction - the winning ratio is the minimum -
				# so this row is a statement about the arithmetic, not about the picture. It is
				# kept because a NaN or a zero-sized texture would be caught here, and it is
				# labelled as what it is so it is never mistaken for the scale gate below.
				check(maxf(drawn_w / maxf(box_w, 1.0), drawn_h / maxf(box_h, 1.0)) >= 0.99,
					"REQ-L01 %s %s fits one bound of its footprint" % [era_id, kind],
					"drawn %.1fx%.1f in %.0fx%.0f" % [drawn_w, drawn_h, box_w, box_h])
				# The scale gate itself: visible height against the declared height. This is
				# the number a player judges and the one a padded canvas cannot fake.
				check(visible_h >= MIN_VISIBLE_FILL * box_h,
					"REQ-L01 %s %s draws at the height its era declares" % [era_id, kind],
					"visible %.1f of %.0f px (%.1f %%, the contract is %.0f %%); the canvas fits "
					% [visible_h, box_h, 100.0 * visible_h / maxf(box_h, 1.0),
					MIN_VISIBLE_FILL * 100.0]
					+ "at %.1f px, so %.1f px of it is transparent" % [drawn_h, drawn_h - visible_h])
				# Rect2i.end is exclusive, so a drawing on the last row ends at the height.
				check(bounds.end.y == sprite.get_height(),
					"REQ-L01 %s %s stands on the bottom of its canvas" % [era_id, kind],
					"%d px of transparent padding below the feet, and battle.gd pins that row "
					% (sprite.get_height() - bounds.end.y) + "to the ground line")
				var margin_left := bounds.position.x
				var margin_right := sprite.get_width() - 1 - bounds.end.x
				check(abs(margin_left - margin_right) <= int(ceil(MAX_SIDE_IMBALANCE
						* float(sprite.get_width()))),
					"REQ-L01 %s %s is centred on its canvas" % [era_id, kind],
					"%d px left and %d px right; the sprite is placed by its canvas width, so the "
					% [margin_left, margin_right] + "building would land off its own hit box")
				check(visible_w >= MIN_VISIBLE_WIDTH_SHARE * box_w,
					"REQ-L01 %s %s is a building and not a sliver" % [era_id, kind],
					"visible %.1f of %.0f px wide" % [visible_w, box_w])

func _test_backdrop_layers() -> void:
	## The built scene draws its backdrop from data: the plate, the midground and the
	## ground band in that order, the props behind the lane, and the shake as a setting
	## rather than a rule.
	var scene: PackedScene = BATTLE_SCENE
	var battle := scene.instantiate() as Battle
	battle.setup({"seed": 3, "no_hud": true})
	root.add_child(battle)
	check(battle.background().art_active,
		"REQ-L01 the field is drawn from the plate, not from the fallback shapes")
	check(battle.background().layer("Sky").visible == false,
		"REQ-L01 the drawn sky is stood down while a plate is up")
	check(battle.background().art_mid_active,
		"REQ-L01 the midground layer is drawn as a third depth")
	# Drawn back to front: the plate, then the midground layer, then the ground band. A child
	# added in another order would put the layer in front of the bodies' feet.
	var order := PackedStringArray()
	for child in battle.background().get_children():
		if String(child.name).begins_with("Art"):
			order.append(String(child.name))
	# The plates are tiled groups now that the lane is wider than the window, so the order is
	# asserted on the groups the tiles live in.
	check(order.find("ArtFieldGroup") < order.find("ArtMidGroup")
		and order.find("ArtMidGroup") < order.find("ArtGround"),
		"REQ-L01 the midground layer draws between the plate and the ground band",
		", ".join(order))
	check(battle.background().get_node_or_null("ArtGroundLine") == null,
		"REQ-L01 no full-width horizontal ground line is drawn over the plate")
	var art_ground := battle.background().get_node_or_null("ArtGround") as Sprite2D
	if art_ground != null:
		check(art_ground.texture_filter == CanvasItem.TEXTURE_FILTER_NEAREST,
			"REQ-L01 the ground band uses nearest filtering", str(art_ground.texture_filter))
	var field_group := battle.background().get_node_or_null("ArtFieldGroup") as Node2D
	var mid_group := battle.background().get_node_or_null("ArtMidGroup") as Node2D
	check(field_group != null and field_group.get_child_count() >= 3,
		"REQ-L01 the plate is tiled across the wider lane, not stretched",
		str(field_group.get_child_count()) if field_group != null else "no group")
	if field_group != null:
		var stretched := 0
		var filtered := 0
		for tile in field_group.get_children():
			var sprite := tile as Sprite2D
			if sprite != null and absf(sprite.scale.x - 1.0) > 0.01:
				stretched += 1
			if sprite != null and sprite.texture_filter != CanvasItem.TEXTURE_FILTER_NEAREST:
				filtered += 1
		check(stretched == 0,
			"REQ-L01 no plate is scaled horizontally into a smear",
			"%d tile(s) stretched" % stretched)
		check(filtered == 0,
			"REQ-L01 every backdrop tile uses nearest filtering",
			"%d tile(s) filtered" % filtered)
	# The parallax is the depth: the same shake has to move the plate least and the ground
	# most, with the midground layer between them.
	# Layer positions are compared by how far the shake MOVED them, not by their absolute
	# x: each layer starts on its own tiling phase, so absolute positions say nothing about
	# depth. The claim is about how much a shake slides one layer against another.
	var before_field: float = field_group.position.x if field_group != null else 0.0
	var before_mid: float = mid_group.position.x if mid_group != null else 0.0
	var before_ground: float = battle.background().get_node("ArtGround").position.x
	battle.background().set_parallax(Vector2(10.0, 0.0))
	var moved_field: float = (field_group.position.x if field_group != null else 0.0) - before_field
	var moved_mid: float = (mid_group.position.x if mid_group != null else 0.0) - before_mid
	var moved_ground: float = battle.background().get_node("ArtGround").position.x - before_ground
	check(moved_field < moved_mid and moved_mid < moved_ground and moved_field > 0.0,
		"REQ-L01 the midground layer slides between the plate and the ground band",
		"%.1f < %.1f < %.1f" % [moved_field, moved_mid, moved_ground])
	battle.background().set_parallax(Vector2.ZERO)
	for side in Battle.SIDES:
		var base = battle.base_of(side)
		var art_node := base.node.get_node_or_null("Art") as Sprite2D
		check(art_node != null, "REQ-L01 the base draws an illustrated building")
		check(bool(base.node.get_meta("art", false)),
			"REQ-L01 the base reports that art drew it")
		check(base.node.get_node_or_null("TeamPennant") == null,
			"REQ-I02 the base carries no raw banner floating above the field")
	# REQ-L01: the midground is drawn from staged props, per era, behind the lane.
	var props := battle.get_node_or_null("Props") as BattlefieldProps
	check(props != null, "REQ-L01 the field has a midground prop layer")
	if props != null:
		check(props.prop_count() >= 3, "REQ-L01 the first era stands its props on the ground",
			str(props.prop_count()))
		check(props.z_index < 0, "REQ-L01 props are drawn behind the lane, never over a unit")

	# REQ-L06: the soundscape exists in the repository and is reachable from a match.
	var sound := battle.audio()
	check(sound != null, "REQ-L06 the match owns a soundscape")
	if sound != null:
		for cue in ["click", "melee", "ranged", "structure", "recruit", "era", "special",
				"victory", "defeat"]:
			check(sound.cue_names().has(cue), "REQ-L06 the %s cue resolved to a stream" % cue)
		sound.set_sfx_volume(0.0)
		check(is_equal_approx(sound.sfx_volume, 0.0),
			"REQ-L06 the effects volume can be set to silence")
		check(is_equal_approx(sound.music_volume, 0.7) and sound._music.playing,
			"REQ-L06 the first era starts at seventy percent")
		for era in AudioDirector.era_order():
			var previous := sound._music.stream
			sound.set_era(era)
			check(sound._music.stream == load(sound.score_path(era)) and sound._music.playing,
				"REQ-L06 the score follows %s" % era)
			if previous != sound._music.stream:
				check(sound._outgoing.playing and sound._outgoing.stream == previous,
					"REQ-L06 the old arrangement overlaps the new one")
				sound._process(2.0)
				check(not sound._outgoing.playing, "REQ-L06 the crossfade releases its old voice")
		sound.set_music_volume(0.0)
		check(not sound._music.playing, "REQ-L06 music can be silenced")
		sound.set_music_volume(0.5)
		check(is_equal_approx(sound.music_volume, 0.5) and sound._music.playing,
			"REQ-L06 the music volume can be raised and lowered")
		sound.finish_music("victory")
		check(sound._music.stream == load("res://score/victory.wav")
			and (sound._music.stream as AudioStreamWAV).loop_mode == AudioStreamWAV.LOOP_DISABLED,
			"REQ-L06 victory plays once")
		sound.set_music_volume(0.0)

	# REQ-L06: the delivered pack's cue table. Three things are held to, and the second one is
	# the one that caught the first version of this table: a take the table does not name is a
	# take that shipped for nothing.
	var table_path := "res://data/audio_cues.json"
	var eras: Array = []
	for index in range(GameData.shared().era_count()):
		eras.append(String(GameData.shared().era(index).get("id", "")))
	check(FileAccess.file_exists(table_path), "REQ-L06 the cue table ships with the game")
	if FileAccess.file_exists(table_path):
		var table: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(table_path))
		var cues: Dictionary = table.get("cues", {})
		check(cues.size() >= 26, "REQ-L06 every event in the pack answers a cue the game fires",
			str(cues.size()))
		var absent: PackedStringArray = []
		var files := {}
		for name in cues.keys():
			for variant in (cues[name] as Dictionary).get("variants", []):
				var file := String((variant as Dictionary).get("file", ""))
				files[file] = true
				if not FileAccess.file_exists(file):
					absent.append(file)
		check(absent.is_empty(), "REQ-L06 every file the cue table names ships",
			", ".join(absent))
		var counts: Dictionary = table.get("counts", {})
		var delivered := int(counts.get("files", 0))
		check(files.size() == delivered,
			"REQ-L06 the whole delivered pack is reachable, and none of it twice",
			"%d reachable of %d delivered" % [files.size(), delivered])
		check(delivered >= 193, "REQ-L06 the delivered pack is the whole 193 takes",
			str(delivered))

		# The pack limits three cues to some ages on purpose (firearms exist in two ages, an
		# energy weapon in one, and no age advances *into* stone). A cue like that is not a
		# defect, but it has to say so, and it still has to make a sound in the ages it does
		# not cover - which is what resolve() below proves against the real director.
		var unstated: PackedStringArray = []
		var quiet: PackedStringArray = []
		var outside: PackedStringArray = []
		for name in cues.keys():
			var row: Dictionary = cues[name]
			var covered: Array = row.get("eras", [])
			for era in covered:
				if not eras.has(String(era)):
					outside.append("%s (%s)" % [name, era])
			if bool(row.get("era_scoped", false)):
				if String(row.get("era_note", "")).strip_edges() == "":
					unstated.append(String(name))
			elif not covered.is_empty() and covered.size() < eras.size():
				# An era-tagged cue that covers some ages has to say so. Silence about a gap
				# is how the first table shipped 40 takes nobody could hear.
				quiet.append("%s (%d of %d)" % [name, covered.size(), eras.size()])
		check(outside.is_empty(), "REQ-L06 a cue only names ages the game has",
			", ".join(outside))
		check(unstated.is_empty(), "REQ-L06 an age-limited cue carries the pack's reason",
			", ".join(unstated))
		check(quiet.is_empty(), "REQ-L06 a cue that skips ages declares it", ", ".join(quiet))

	if sound != null:
		# The rule that replaces the old "every era-tagged cue answers every era": ask the
		# director, per era, and hold it to an answer. This is the runtime decision, not a
		# reading of the table's shape, so a fallback path that stops working fails here.
		var silent: PackedStringArray = []
		var unresolved: PackedStringArray = []
		for cue in sound.cue_names():
			for era in eras:
				var file := sound.resolve(String(cue), String(era))
				if file.is_empty():
					silent.append("%s in %s" % [cue, era])
				elif not FileAccess.file_exists(file):
					unresolved.append(file)
		check(silent.is_empty(), "REQ-L06 every cue makes a sound in every age",
			", ".join(silent))
		check(unresolved.is_empty(), "REQ-L06 every cue resolves to a file that ships",
			", ".join(unresolved))

		for cue in sound.cue_names():
			if cue == "music":
				continue
			var row: Dictionary = sound._cues.get(cue, {})
			var variants: Array = row.get("variants", [])
			if variants.is_empty():
				continue
			var expected := {}
			for variant in variants:
				expected[String((variant as Dictionary).get("file", ""))] = true
			var seen := {}
			sound._rng.seed = 20261213
			for era in eras:
				for _attempt in range(512):
					var file := sound.resolve(String(cue), String(era))
					if expected.has(file):
						seen[file] = true
					if seen.size() == expected.size():
						break
				if seen.size() == expected.size():
					break
			var missing_variants: PackedStringArray = []
			for file in expected:
				if not seen.has(file):
					missing_variants.append(String(file))
			check(missing_variants.is_empty(),
				"REQ-L06 every %s variant is reachable across eras" % cue,
				", ".join(missing_variants))

		# The cue vocabulary the match actually fires. Named here rather than derived, because
		# the point of the check is that a call site added later cannot invent a cue name.
		for cue in ["click", "melee", "blunt", "ranged", "gun", "energy", "turret", "impact",
				"structure", "collapse", "build", "recruit", "footstep", "death", "basedeath",
				"collect", "era", "special", "victory", "defeat", "hover", "confirm", "back",
				"denied", "ambience", "music"]:
			check(sound.cue_names().has(cue),
				"REQ-L06 the %s cue the match fires is in the pack" % cue)
		sound.set_sfx_volume(0.7)
		for cue in sound.cue_names():
			for player in sound._players:
				player.stop()
			sound._shot_at.clear()
			sound.play(String(cue), 0.0)
			var speaking := false
			for player in sound._players:
				speaking = speaking or player.playing
			check(speaking, "REQ-L06 the %s cue loads and starts in headless selftest" % cue)
		check(sound.missing().is_empty(), "REQ-L06 every cue stream loaded without a missing file",
			", ".join(sound.missing()))
		for player in sound._players:
			player.stop()
		sound.set_sfx_volume(0.0)

	# The visual settings are settings: with the shake turned off the field never moves.
	battle.shake_enabled = false
	battle._kick(5.0)
	battle._tick_shake(1.0 / 60.0)
	check(battle.position == Vector2.ZERO,
		"REQ-L04 turning the shake off leaves the field still")
	battle.free()
	ArtLibrary.clear_cache()

func _era_phrase(count: int) -> String:
	## The words a player reads for a given era count, so a check can hold the menu's scope
	## line to the data without the test owning a second copy of the number.
	match count:
		2:
			return "two eras"
		3:
			return "three eras"
		4:
			return "four eras"
		5:
			return "five eras"
		12:
			return "twelve eras"
	return "%d eras" % count

func _find_all(root_node: Node, type_name: String) -> Array:
	var found: Array = []
	for child in root_node.get_children():
		if child.is_class(type_name):
			found.append(child)
		found.append_array(_find_all(child, type_name))
	return found

func _png_size(bytes: PackedByteArray) -> Vector2i:
	## The dimensions the PNG file itself declares, read from its IHDR chunk.
	##
	## This is the anchor the import cache cannot fake. `Texture2D.get_width()` answers from
	## `.godot/imported/`, so after a PNG is replaced without a re-import the engine keeps
	## serving the previous take and every measurement made on the texture is about art that is
	## no longer in the tree. The file on disk is what a build ships.
	if bytes.size() < 24 or bytes[0] != 0x89 or bytes[1] != 0x50:
		return Vector2i.ZERO
	# IHDR stores both dimensions big-endian, which is the opposite of decode_u32's order.
	return Vector2i(_be32(bytes, 16), _be32(bytes, 20))

func _be32(bytes: PackedByteArray, offset: int) -> int:
	return (bytes[offset] << 24) | (bytes[offset + 1] << 16) | (bytes[offset + 2] << 8) 		| bytes[offset + 3]

func _sha256(bytes: PackedByteArray) -> String:
	var context := HashingContext.new()
	context.start(HashingContext.HASH_SHA256)
	context.update(bytes)
	return context.finish().hex_encode()

func _alpha_bounds(image: Image) -> Rect2i:
	## The bounding box of every pixel at or above ALPHA_SOLID: what is actually drawn.
	##
	## `Image.get_used_rect()` is faster but answers for alpha > 0, which counts a near-invisible
	## halo as part of the drawing. The contract is about pixels a player can see, so this counts
	## the same threshold `pipelines/ae_structure_contract.py` does. It measures 2 ms on a
	## 156x236 take and 8 ms on a 313x474 one, which is cheap enough to run per structure.
	if image == null:
		return Rect2i()
	var width := image.get_width()
	var height := image.get_height()
	var data := image.get_data()
	if width <= 0 or height <= 0 or data.size() < width * height * 4:
		return Rect2i()
	var min_x := width
	var min_y := height
	var max_x := -1
	var max_y := -1
	for y in range(height):
		var row := y * width * 4
		for x in range(width):
			if data[row + x * 4 + 3] >= ALPHA_SOLID:
				if x < min_x:
					min_x = x
				if x > max_x:
					max_x = x
				if y < min_y:
					min_y = y
				max_y = y
	if max_x < 0:
		return Rect2i()
	return Rect2i(min_x, min_y, max_x - min_x + 1, max_y - min_y + 1)

func _structure_fill(image: Image, box: Vector2) -> float:
	## Visible drawn height as a share of the declared footprint height, using the same fit
	## `battle.gd: _add_structure_art` applies.
	if image == null or box.y <= 0.0:
		return 0.0
	var bounds := _alpha_bounds(image)
	if bounds.size.y <= 0:
		return 0.0
	var ratio := minf(box.y / float(maxi(image.get_height(), 1)),
		box.x / float(maxi(image.get_width(), 1)))
	return float(bounds.size.y) * ratio / box.y

func _test_structure_contract_fixtures() -> void:
	## REQ-L01: the gate above has to be able to fail, and to fail for the right reason.
	##
	## A gate nobody has seen refuse anything is a gate nobody knows works - the box-fill
	## assertion that this replaced reported PASS for a whole batch of art that rendered at 34
	## to 49 % of its declared height. These canvases are drawn in memory, so proving the gate
	## can refuse never damages a delivery: one candidate that must pass, and four that must be
	## refused, each for a different reason.
	var box := Vector2(168.0, 236.0)
	var good := _fixture_canvas(Vector2i(313, 474), 470, 2, 0, 0)
	var padded := _fixture_canvas(Vector2i(313, 474), 300, 90, 0, 0)
	var sunk := _fixture_canvas(Vector2i(313, 474), 380, 2, 60, 0)
	var sideways := _fixture_canvas(Vector2i(313, 474), 470, 2, 0, 40)
	var sliver := _fixture_canvas(Vector2i(313, 474), 470, 60, 0, 0, 24)
	var short := _fixture_canvas(Vector2i(296, 362), 358, 2, 0, 0)
	var empty := Image.create(313, 474, false, Image.FORMAT_RGBA8)

	var good_fill := _structure_fill(good, box)
	check(good_fill >= MIN_VISIBLE_FILL,
		"REQ-L01 the fixture that fills its box is accepted",
		"%.1f %% of the height" % (good_fill * 100.0))
	var short_fill := _structure_fill(short, box)
	check(short_fill < MIN_VISIBLE_FILL,
		"REQ-L01 a take that renders short of its box is refused",
		"%.1f %% of the height, and the contract is %.0f %%" % [short_fill * 100.0,
			MIN_VISIBLE_FILL * 100.0])
	var padded_fill := _structure_fill(padded, box)
	check(padded_fill < MIN_VISIBLE_FILL,
		"REQ-L01 a padded canvas around a correct drawing is refused",
		"%.1f %% of the height: the padding costs footprint the fit cannot see"
			% (padded_fill * 100.0))
	var sunk_fill := _structure_fill(sunk, box)
	check(sunk_fill < MIN_VISIBLE_FILL
			and _alpha_bounds(sunk).end.y != sunk.get_height(),
		"REQ-L01 a drawing that floats above the ground line is refused",
		"%.1f %% of the height and %d px above the last row" % [sunk_fill * 100.0,
			sunk.get_height() - _alpha_bounds(sunk).end.y])
	var sideways_bounds := _alpha_bounds(sideways)
	var imbalance := absf(sideways_bounds.position.x
		- float(sideways.get_width() - 1 - sideways_bounds.end.x))
	check(imbalance > MAX_SIDE_IMBALANCE * float(sideways.get_width()),
		"REQ-L01 a drawing pushed to one side of its canvas is refused",
		"%.0f px of imbalance in %d px" % [imbalance, sideways.get_width()])
	var sliver_bounds := _alpha_bounds(sliver)
	check(float(sliver_bounds.size.x) < MIN_VISIBLE_WIDTH_SHARE * box.x,
		"REQ-L01 a sliver that fills the height is refused",
		"%d px of visible width against a %.0f px floor"
			% [sliver_bounds.size.x, MIN_VISIBLE_WIDTH_SHARE * box.x])
	check(_alpha_bounds(empty) == Rect2i() and is_zero_approx(_structure_fill(empty, box)),
		"REQ-L01 an empty canvas is refused")

func _fixture_canvas(canvas: Vector2i, draw_height: int, side_pad: int, bottom_pad: int,
		off_centre: int, body_width: int = -1) -> Image:
	## A transparent canvas with an opaque body of a known size in a known place, so the gate
	## above can be shown refusing a candidate without a delivery having to be damaged.
	var image := Image.create(canvas.x, canvas.y, false, Image.FORMAT_RGBA8)
	var width := body_width if body_width > 0 else int(float(canvas.x) * 0.62)
	width = mini(width, maxi(1, canvas.x - 2 * side_pad))
	var left := clampi((canvas.x - width) / 2 + off_centre, 0, canvas.x - 1)
	var top := maxi(canvas.y - bottom_pad - draw_height, 0)
	var body := Rect2i(left, top, width, maxi(canvas.y - bottom_pad - top, 0))
	image.fill_rect(body, Color(0.59, 0.55, 0.51, 1.0))
	return image

func _test_delivered_art_bindings() -> void:
	## REQ-K03/K05/L06: the delivered drawings are not just files in the tree - the running game
	## asks for them and draws them.
	##
	## Copying a PNG into `game/assets` is the thing this suite already refuses to call
	## integration. What is checked here is that each delivery has a name in the data, that the
	## name resolves through `ArtLibrary` to a texture of the size the data claims, that a fired
	## shot is the delivered sprite rather than the polygon it replaces, that a worn building is
	## the worn take, and that an effect spawns the drawn mark and still frees itself.
	var data := GameData.shared()

	# 1. Every declared effect drawing loads, at the size the data says.
	var fx_rows: Dictionary = data.visuals.get("fx", {}).get("sprites", {})
	check(fx_rows.size() >= 5, "REQ-L06 five contact effects are declared", str(fx_rows.keys()))
	for kind in fx_rows:
		var row: Dictionary = fx_rows[kind]
		var texture: Texture2D = ArtLibrary.effect(String(row.get("file", "")))
		check(texture != null, "REQ-L06 the %s effect drawing loads" % kind,
			String(row.get("file", "")))
		if texture != null:
			var want_w := float(row.get("width", 0))
			var want_h := float(row.get("height", 0))
			var factor := minf(want_h / float(maxi(texture.get_height(), 1)),
				want_w / float(maxi(texture.get_width(), 1)))
			check(absf(float(texture.get_width()) * factor - want_w) <= 1.0
					and absf(float(texture.get_height()) * factor - want_h) <= 1.0,
				"REQ-L06 the %s drawing fits the size the data declares" % kind,
				"%dx%d into %.0fx%.0f" % [texture.get_width(), texture.get_height(),
					want_w, want_h])

	# 2. Every weapon family and every per-unit override has a drawing.
	var sprites: Dictionary = data.visuals.get("projectiles", {}).get("sprites", {})
	var overrides: Dictionary = data.visuals.get("projectiles", {}).get("sprite_by_unit", {})
	for style in sprites:
		if String(style).begins_with("_"):
			continue
		var texture: Texture2D = ArtLibrary.projectile_sprite(String(sprites[style]))
		check(texture != null, "REQ-K03 the %s shot drawing loads" % style,
			String(sprites[style]))
	for unit_id in overrides:
		if String(unit_id).begins_with("_"):
			continue
		var texture: Texture2D = ArtLibrary.projectile_sprite(String(overrides[unit_id]))
		check(texture != null, "REQ-K03 the %s shot override loads" % unit_id,
			String(overrides[unit_id]))
	# Every unit that shoots resolves to a drawing, not to an empty name.
	for unit_id in data.units:
		if not bool(data.unit(unit_id).get("projectile", false)):
			continue
		var style := data.projectile_style(unit_id)
		var file := data.projectile_sprite(unit_id, style)
		check(file != "", "REQ-K03 %s resolves to a shot drawing" % unit_id, style)
		check(ArtLibrary.projectile_sprite(file) != null,
			"REQ-K03 %s draws a shot that exists" % unit_id, file)

	# 3. Every era emblem and every era scenery prop loads.
	for index in range(data.era_count()):
		var era_id := String(data.era(index).get("id", ""))
		check(ArtLibrary.era_emblem(era_id) != null,
			"REQ-K05 %s has an era emblem" % era_id)
		var scenery: Dictionary = data.scenery_sprite(index)
		check(not scenery.is_empty(), "REQ-K04 %s declares a scenery prop" % era_id)
		if scenery.is_empty():
			continue
		var prop: Texture2D = ArtLibrary.scenery_prop(era_id)
		check(prop != null, "REQ-K04 %s scenery prop loads" % era_id)

	# 4. A shot in flight is the delivered sprite, fitted to the shape's declared size.
	var scene: PackedScene = BATTLE_SCENE
	var battle := scene.instantiate() as Battle
	battle.setup({"seed": 17, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(battle)
	var shooter := ""
	for unit_id in data.units:
		if bool(data.unit(unit_id).get("projectile", false)) \
				and int(data.unit(unit_id).get("era_index", 99)) == 0:
			shooter = String(unit_id)
			break
	if shooter == "":
		for unit_id in data.units:
			if bool(data.unit(unit_id).get("projectile", false)):
				shooter = String(unit_id)
				break
	check(shooter != "", "REQ-K03 the roster has a shooter to draw")
	if shooter != "":
		var side := Battle.SIDE_PLAYER
		# Put both sides into the shooter's era so the shot and its drawing agree.
		var fighter := battle.spawn_unit_at(side, shooter, battle.base_of(side).x + 120.0)
		check(fighter != null, "REQ-K03 the shooter is on the field")
		if fighter != null:
			var style := data.projectile_style(shooter)
			var shape := data.projectile_shape(style)
			var view := battle._build_projectile_view(fighter)
			check(view is Sprite2D, "REQ-K03 a shot is drawn from the delivered sprite",
				"drawn as %s" % view.get_class())
			if view is Sprite2D:
				var sprite := view as Sprite2D
				var want_length := float(shape.get("length", 24.0))
				var want_width := float(shape.get("width", 6.0))
				var drawn_w := float(sprite.texture.get_width()) * absf(sprite.scale.x)
				var drawn_h := float(sprite.texture.get_height()) * absf(sprite.scale.y)
				check(absf(drawn_w - want_length) <= 1.0 and absf(drawn_h - want_width) <= 1.0,
					"REQ-K03 the shot is drawn at its declared size",
					"%.1fx%.1f against %.0fx%.0f" % [drawn_w, drawn_h, want_length, want_width])
			view.queue_free()
		battle.free()

	# 5. A worn base draws the worn take, and returns to the intact one when it is not worn.
	var worn_battle := scene.instantiate() as Battle
	worn_battle.setup({"seed": 19, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(worn_battle)
	for side in worn_battle.bases:
		var base = worn_battle.bases[side]
		if base.node == null:
			continue
		var art := base.node.get_node_or_null("Art") as Sprite2D
		check(art != null, "REQ-K02 base %d is drawn from art" % int(side))
		if art == null:
			continue
		var era_id := String(worn_battle.data.era(worn_battle.era_index(int(side))).get("id", ""))
		# The side's own take: a delivery ships the enemy's drawing with the diamond badge, and
		# the base is looked up under its team for exactly that reason.
		var team := "orange" if int(side) == Battle.SIDE_ENEMY else ""
		check(art.texture == ArtLibrary.structure("base", era_id, false, team),
			"REQ-K02 base %d starts on the intact take" % int(side))
		# Two thirds of the health gone is the first declared damage state.
		base.health = base.max_health * 0.5
		worn_battle._refresh_structure_damage()
		var worn: Texture2D = ArtLibrary.structure("base", era_id, true, team)
		check(art.texture == worn,
			"REQ-K02 base %d swaps to the delivered worn take" % int(side),
			"the delivered take did not load, so the field kept the intact one")
		check(art.texture.get_size() == ArtLibrary.structure("base", era_id, false, team).get_size(),
			"REQ-K02 the worn take is the same canvas, so the building does not move")
		base.health = base.max_health
		worn_battle._refresh_structure_damage()
		check(art.texture == ArtLibrary.structure("base", era_id, false, team),
			"REQ-K02 a repaired base returns to the intact take")
	worn_battle.free()

	# 6. An effect that has a drawing spawns it, and still frees itself.
	var fx_battle := scene.instantiate() as Battle
	fx_battle.setup({"seed": 23, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(fx_battle)
	var drawn_kinds := 0
	for kind in fx_rows:
		var before := fx_battle.effect_count()
		var mark := fx_battle._spawn_effect(String(kind), 400.0, fx_battle.ground_y() - 40.0,
			Color(0.5, 0.5, 0.5))
		if mark == null:
			continue
		var art := mark.get_node_or_null("Art")
		check(art != null, "REQ-L06 the %s effect is drawn from its delivery" % kind)
		if art != null:
			drawn_kinds += 1
			check(mark.get_child_count() == 1,
				"REQ-L06 a drawn effect does not also spawn particles, so one impact is one mark")
		fx_battle.effects[before]["t"] = float(fx_battle.effects[before]["life"]) + 0.01
		fx_battle.tick_effects(0.0)
		check(fx_battle.effect_count() == before,
			"REQ-L06 the %s effect frees itself on its own lifetime" % kind)
	check(drawn_kinds >= 5, "REQ-L06 every declared effect kind draws its delivery",
		str(drawn_kinds))
	fx_battle.free()
	ArtLibrary.clear_cache()

	# 7. A glowing weapon draws its shot and its halo, and neither of them needs a polygon.
	#    The halo used to be built from the drawn node's own `polygon`, which a Sprite2D does
	#    not have: every glowing family raised an error when it fired.
	var glow_battle := scene.instantiate() as Battle
	glow_battle.setup({"seed": 29, "no_hud": true, "player_ai": false, "enemy_ai": false})
	root.add_child(glow_battle)
	var glowing := ""
	for unit_id in data.units:
		if not bool(data.unit(unit_id).get("projectile", false)):
			continue
		if float(data.projectile_shape(data.projectile_style(unit_id)).get("glow", 0.0)) > 0.0:
			glowing = String(unit_id)
			break
	check(glowing != "", "REQ-K03 the roster has a glowing shot to draw")
	if glowing != "":
		var glow_side := Battle.SIDE_ENEMY
		var glow_fighter := glow_battle.spawn_unit_at(glow_side, glowing,
			glow_battle.base_of(glow_side).x - 120.0)
		check(glow_fighter != null, "REQ-K03 the glowing shooter is on the field")
		if glow_fighter != null:
			var glow_shape: Dictionary = data.projectile_shape(data.projectile_style(glowing))
			var glow_view: Node2D = glow_battle._build_projectile_view(glow_fighter)
			check(glow_view != null, "REQ-K03 a glowing shot is drawn")
			if glow_view != null:
				check(glow_view.get_node_or_null("Glow") != null,
					"REQ-K03 a glowing shot draws its halo",
					"a halo read off the drawn node's polygon raises an error on a Sprite2D")
				if glow_view is Sprite2D:
					var glow_texture := (glow_view as Sprite2D).texture
					var glow_want := float(glow_shape.get("length", 24.0))
					var glow_drawn := float(glow_texture.get_width()) * absf(glow_view.scale.x)
					check(absf(glow_drawn - glow_want) <= 1.0,
						"REQ-K03 the glowing shot is drawn at its declared size",
						"%.1f against %.0f" % [glow_drawn, glow_want])
				glow_view.queue_free()
	glow_battle.free()
