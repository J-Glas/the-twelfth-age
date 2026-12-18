extends RefCounted

const BATTLE_SCENE := preload("res://scenes/battle.tscn")
const MAIN_MENU_SCENE := preload("res://scenes/main_menu.tscn")
const PREFS := preload("res://scripts/presentation_settings.gd")
const GuideText := preload("res://scripts/guide/guide_text.gd")


static func run(suite) -> void:
	_test_color_accessibility(suite)
	_test_difficulty_ladder(suite)
	_test_main_menu_settings(suite)
	await _test_controls_and_drag(suite)
	_test_sell_mode_selection(suite)
	_test_combat_juice(suite)
	_test_end_screen_stats(suite)
	_test_first_run_hint(suite)
	_test_card_hover_feedback(suite)
	_test_hud_tooltips_and_era_copy(suite)


static func _is_badge_fill(pixel: Color) -> bool:
	return pixel.a > 0.99 and pixel.r > 0.9 and pixel.g > 0.9 and pixel.b > 0.9


static func _pixel(image: Image, point: Vector2i) -> Color:
	return image.get_pixel(point.x, point.y)


static func _test_color_accessibility(suite) -> void:
	var menu := (MAIN_MENU_SCENE as PackedScene).instantiate()
	suite.root.add_child(menu)
	var legend := menu.get_node_or_null("Footer/FooterLines/Legend") as Label
	suite.check(legend != null and String(legend.text).contains("round unit badges")
		and String(legend.text).contains("diamond badges")
		and not String(legend.text).contains("ground ring")
		and not String(legend.text).contains("banner"),
		"A11Y-COLOUR the menu describes the team shape cues that are actually drawn")
	menu.free()

	var battle := (BATTLE_SCENE as PackedScene).instantiate() as Battle
	battle.setup({"seed": 7, "no_hud": true, "player_ai": false, "enemy_ai": false})
	suite.root.add_child(battle)
	var player_image := Image.create(56, 96, false, Image.FORMAT_RGBA8)
	var enemy_image := Image.create(56, 96, false, Image.FORMAT_RGBA8)
	player_image.fill(Color(0, 0, 0, 0))
	enemy_image.fill(Color(0, 0, 0, 0))
	var centre := Vector2i(28, 52)
	TeamBadge.paint(player_image, Battle.SIDE_PLAYER, centre, 7)
	TeamBadge.paint(enemy_image, Battle.SIDE_ENEMY, centre, 7)
	var diagonal := centre + Vector2i(4, 3)
	var axis := centre + Vector2i(5, 0)
	suite.check(_is_badge_fill(_pixel(player_image, diagonal))
		and not _is_badge_fill(_pixel(enemy_image, diagonal))
		and _is_badge_fill(_pixel(player_image, axis))
		and _is_badge_fill(_pixel(enemy_image, axis)),
		"A11Y-COLOUR fallback units use round and diamond badges, not colour alone")
	var player_placeholder := battle._placeholder_texture(Battle.SIDE_PLAYER).get_image()
	var enemy_placeholder := battle._placeholder_texture(Battle.SIDE_ENEMY).get_image()
	suite.check(_pixel(player_placeholder, diagonal) == _pixel(player_image, diagonal)
		and _pixel(enemy_placeholder, diagonal) == _pixel(enemy_image, diagonal)
		and _pixel(player_placeholder, axis) == _pixel(player_image, axis)
		and _pixel(enemy_placeholder, axis) == _pixel(enemy_image, axis),
		"A11Y-COLOUR battle placeholders use the shared team badge helper")

	var player_host := Node2D.new()
	var enemy_host := Node2D.new()
	TeamBadge.add_fallback(player_host, Battle.SIDE_PLAYER, 100.0, 60.0)
	TeamBadge.add_fallback(enemy_host, Battle.SIDE_ENEMY, 100.0, 60.0)
	var player_badge := player_host.get_node_or_null("TeamBadge") as Polygon2D
	var enemy_badge := enemy_host.get_node_or_null("TeamBadge") as Polygon2D
	suite.check(player_badge != null and enemy_badge != null
		and Geometry2D.is_point_in_polygon(Vector2(4.0, -51.0), player_badge.polygon)
		and not Geometry2D.is_point_in_polygon(Vector2(4.0, -51.0), enemy_badge.polygon)
		and Geometry2D.is_point_in_polygon(Vector2(6.0, -55.0), player_badge.polygon)
		and Geometry2D.is_point_in_polygon(Vector2(6.0, -55.0), enemy_badge.polygon),
		"A11Y-COLOUR fallback structures use round and diamond badges, not colour alone")
	player_host.free()
	enemy_host.free()

	var unit := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 300.0)
	var fill: ColorRect = unit.health_fill
	var health_colour := TeamBadge.team_colour(unit.side).lightened(0.15)
	suite.check(fill != null and fill.color == health_colour,
		"A11Y-COLOUR a health bar keeps its team colour instead of switching red or green")
	battle.force_damage(unit, 10.0, Battle.SIDE_ENEMY)
	battle._sync_views()
	suite.check(fill != null and fill.color == health_colour,
		"A11Y-COLOUR damage changes bar length, not the team colour")
	battle.free()


static func _test_difficulty_ladder(suite) -> void:
	Battle.selected_difficulty = ""
	var menu := (MAIN_MENU_SCENE as PackedScene).instantiate()
	suite.root.add_child(menu)
	var texts: Array = []
	var pressed := ""
	for node in menu.find_children("Difficulty_*", "Button", true, false):
		var button := node as Button
		texts.append(String(button.text))
		if button.button_pressed:
			pressed = String(button.name).trim_prefix("Difficulty_")
	suite.check(texts == ["Easy", "Normal", "Harder", "Nightmare", "Impossible"],
		"REQ-G04 the menu offers the five renamed difficulty tiers in order",
		", ".join(PackedStringArray(texts)))
	suite.check(pressed == GameData.shared().difficulty_default(),
		"REQ-G04 the menu preselects the default tier", pressed)
	var note := menu.find_child("DifficultyNote", true, false) as Label
	suite.check(note != null, "REQ-G04 the menu states the selected difficulty in words")
	if note != null:
		suite.check(String(note.text).begins_with("Normal: "),
			"REQ-G04 the difficulty description names Normal as the default",
			String(note.text))
	menu.free()


static func _test_main_menu_settings(suite) -> void:
	var path := "res://tests/_ux_menu_settings.json"
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(path))
	var initial := {
		"show_effects": false,
		"shake_enabled": false,
		"master_volume": 0.5,
		"sfx_volume": 0.4,
		"fullscreen": false,
		"muted": false,
	}
	suite.check(PREFS.write(initial, path), "UX-MENU writes initial profile")
	var menu := (MAIN_MENU_SCENE as PackedScene).instantiate()
	menu._settings_path = path
	suite.root.add_child(menu)

	var settings_btn := menu.find_child("SettingsButton", true, false) as Button
	var sheet := menu.find_child("SettingsSheet", true, false) as Control
	suite.check(settings_btn != null and sheet != null and not sheet.visible,
		"UX-MENU SettingsButton and hidden SettingsSheet exist")
	if settings_btn != null and sheet != null:
		settings_btn.pressed.emit()
		suite.check(sheet.visible, "UX-MENU SettingsButton opens SettingsSheet")
		var music := menu.find_child("MusicSlider", true, false) as HSlider
		var director := menu.get_node("MenuAudio") as AudioDirector
		suite.check(music != null and director._music.playing
			and director._music.stream == load("res://score/menu.wav"),
			"UX-MENU the settings control the menu theme")
		if music != null:
			music.value = 0.65
			suite.check(is_equal_approx(director.music_volume, 0.65)
				and is_equal_approx(float(PREFS.read(path).get("music_volume", 0)), 0.65),
				"UX-MENU music changes immediately and persists")
		var slider := menu.find_child("MasterSlider", true, false) as HSlider
		var mute_btn := menu.find_child("MuteButton", true, false) as Button
		var fs_btn := menu.find_child("FullscreenButton", true, false) as Button
		suite.check(slider != null and mute_btn != null and fs_btn != null,
			"UX-MENU SettingsSheet has MasterSlider, MuteButton and FullscreenButton")
		if slider != null and mute_btn != null and fs_btn != null:
			slider.value = 0.8
			slider.drag_ended.emit(true)
			mute_btn.pressed.emit()
			fs_btn.pressed.emit()
			var saved := PREFS.read(path)
			suite.check(is_equal_approx(float(saved.get("master_volume", 0.0)), 0.8),
				"UX-MENU MasterSlider saves master_volume", str(saved))
			suite.check(bool(saved.get("muted", false)) == true,
				"UX-MENU MuteButton saves muted state")
			suite.check(bool(saved.get("fullscreen", false)) == true,
				"UX-MENU FullscreenButton saves fullscreen state")
			suite.check(saved.get("show_effects", true) == false,
				"UX-MENU saving preserves existing battle presentation flags")
	menu.free()

	var reopened := (MAIN_MENU_SCENE as PackedScene).instantiate()
	reopened._settings_path = path
	suite.root.add_child(reopened)
	reopened.open_settings()
	var reopened_slider := reopened.find_child("MasterSlider", true, false) as HSlider
	var reopened_mute := reopened.find_child("MuteButton", true, false) as Button
	suite.check(reopened_slider != null and is_equal_approx(reopened_slider.value, 0.8),
		"UX-MENU MasterSlider restores saved volume on startup")
	suite.check(reopened_mute != null and reopened_mute.text == "Mute: on",
		"UX-MENU MuteButton restores saved mute state on startup")
	reopened.free()
	DirAccess.remove_absolute(ProjectSettings.globalize_path(path))


static func _test_controls_and_drag(suite) -> void:
	var path := "res://tests/_ux_controls_prefs.json"
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(path))
	var battle := (BATTLE_SCENE as PackedScene).instantiate() as Battle
	battle.setup({"seed": 15, "no_hud": false, "player_ai": false, "enemy_ai": false,
		"settings_path": path})
	suite.root.add_child(battle)
	battle.hud._refresh()

	# Train with 1 / 2 / 3 keys.
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 10000.0
	battle.economy[Battle.SIDE_PLAYER]["experience"] = 10000.0
	var unit := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 400.0)
	suite.check(unit.anim != null and unit.anim.is_playing(),
		"UX-CTRL unit animation plays before pause")

	# Space pauses and freezes animation + audio stream.
	battle.hud.handle_key_code(KEY_SPACE)
	suite.check(battle.paused, "UX-CTRL Space toggles pause on")
	suite.check(unit.anim != null and not unit.anim.is_playing(),
		"UX-CTRL Space pause freezes unit animations")
	battle.hud.handle_key_code(KEY_SPACE)
	suite.check(not battle.paused, "UX-CTRL Space toggles pause off")
	suite.check(unit.anim != null and unit.anim.is_playing(),
		"UX-CTRL Space resume unfreezes unit animations")

	# 1 / 2 / 3 unit shortcuts.
	var queued_before := battle.queue_of(Battle.SIDE_PLAYER).size()
	battle.hud.handle_key_code(KEY_1)
	battle.hud.handle_key_code(KEY_2)
	battle.hud.handle_key_code(KEY_3)
	suite.check(battle.queue_of(Battle.SIDE_PLAYER).size() == queued_before + 3,
		"UX-CTRL keys 1/2/3 queue the three units",
		str(battle.queue_of(Battle.SIDE_PLAYER).size()))
	battle.economy[Battle.SIDE_PLAYER]["queue"].clear()

	# Q/W/T buy the three turret choices; E opens the sell-choice sheet.
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 1000.0
	battle.hud._turret_unlock_ms = 0
	battle.hud.handle_key_code(KEY_Q)
	battle.hud._turret_unlock_ms = 0
	battle.hud.handle_key_code(KEY_W)
	battle.hud._turret_unlock_ms = 0
	battle.hud.handle_key_code(KEY_T)
	suite.check(battle.turrets_of(Battle.SIDE_PLAYER).size() == 3,
		"UX-CTRL Q/W/T buy all three turrets",
		str(battle.turrets_of(Battle.SIDE_PLAYER)))
	var supplies_before := battle.supplies(Battle.SIDE_PLAYER)
	var mounted: Battle.Fighter = battle.turrets_of(Battle.SIDE_PLAYER)[0]
	var refund: Dictionary = battle.turret_sell_quote(Battle.SIDE_PLAYER, mounted)
	battle.hud.handle_key_code(KEY_E)
	suite.check(battle.hud.sell_mode_open()
		and battle.turrets_of(Battle.SIDE_PLAYER).size() == 3
		and is_equal_approx(battle.supplies(Battle.SIDE_PLAYER), supplies_before),
		"UX-CTRL E opens sell mode without selling")
	battle.hud.handle_key_code(KEY_1)
	suite.check(battle.turrets_of(Battle.SIDE_PLAYER).size() == 2,
		"UX-CTRL 1 sells exactly the first mounted turret")
	suite.check(is_equal_approx(battle.supplies(Battle.SIDE_PLAYER),
		supplies_before + float(refund["credited"])),
		"UX-CTRL the targeted sale refunds the quoted gold")

	# The era special is mouse/touch only; Space is pause.
	battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 2300.0)
	battle.hud._special_button.pressed.emit()
	suite.check(battle.special_ready(Battle.SIDE_PLAYER) < 0.05,
		"UX-CTRL the era special button fires the special")

	# Enter advances Era.
	var era_before := battle.era_index(Battle.SIDE_PLAYER)
	battle.hud.handle_key_code(KEY_ENTER)
	suite.check(battle.era_index(Battle.SIDE_PLAYER) == era_before + 1,
		"UX-CTRL Enter advances Era")

	# F11 toggles fullscreen flag and saves.
	var fs_before := battle.fullscreen
	battle.hud.handle_key_code(KEY_F11)
	suite.check(battle.fullscreen != fs_before, "UX-CTRL F11 toggles fullscreen preference")

	# Mouse drag camera pan through the REAL viewport input path (issue #234): events are
	# pushed into the root viewport, so they travel _input -> GUI controls -> unhandled,
	# exactly like OS events on macOS. Calling battle._unhandled_input directly (the old
	# test) bypassed GUI consumption and let a broken-on-macOS drag pass.
	# The headless root window is 64x64 against the 1280x720 stretch viewport, which scales
	# pushed pointer coordinates by twenty; resize to the authored size and let two frames
	# settle layout and the input transform, or every push arrives twenty times too far.
	suite.root.size = Vector2i(1280, 720)
	await suite.process_frame
	await suite.process_frame
	battle.hud._place_bottom_bar()
	battle.hud._place_corner()
	battle.hud._refresh()
	var view := battle.get_viewport().get_visible_rect().size
	var field_pos := Vector2(view.x * 0.4, view.y * 0.4)
	battle.set_camera_x(battle.camera_min() + 100.0)
	var cam_before := battle.camera_x
	_push_mouse_motion(suite.root, field_pos)
	_push_mouse_button(suite.root, field_pos, true)
	_push_mouse_motion(suite.root, field_pos + Vector2(-200.0, 0.0), MOUSE_BUTTON_MASK_LEFT)
	_push_mouse_button(suite.root, field_pos + Vector2(-200.0, 0.0), false)
	suite.check(battle.camera_x > cam_before + 150.0,
		"issue #234 real-input drag on the battlefield pans the camera",
		"%.1f -> %.1f" % [cam_before, battle.camera_x])

	# A drag starting on the bottom HUD panel must not pan: its buttons/cards own the press.
	var panel_box := battle.hud_panel_box()
	var design_height := float(battle._bounds.get("height", 720))
	var hud_pos := Vector2(view.x * 0.5,
		view.y * (panel_box.x + panel_box.y * 0.5) / design_height)
	battle.set_camera_x(battle.camera_min() + 200.0)
	cam_before = battle.camera_x
	_push_mouse_motion(suite.root, hud_pos)
	_push_mouse_button(suite.root, hud_pos, true)
	_push_mouse_motion(suite.root, hud_pos + Vector2(-200.0, 0.0), MOUSE_BUTTON_MASK_LEFT)
	_push_mouse_button(suite.root, hud_pos + Vector2(-200.0, 0.0), false)
	suite.check(is_equal_approx(battle.camera_x, cam_before),
		"issue #234 real-input drag starting on the bottom HUD does not pan",
		"%.1f -> %.1f" % [cam_before, battle.camera_x])

	# Same for the top-right corner controls (a passive container there used to let the
	# press fall through to the camera handler and pan from the Pause/speed row).
	var corner_pos := Vector2(view.x - 80.0, 40.0)
	battle.set_camera_x(battle.camera_min() + 200.0)
	cam_before = battle.camera_x
	_push_mouse_motion(suite.root, corner_pos)
	_push_mouse_button(suite.root, corner_pos, true)
	_push_mouse_motion(suite.root, corner_pos + Vector2(-200.0, 0.0), MOUSE_BUTTON_MASK_LEFT)
	_push_mouse_button(suite.root, corner_pos + Vector2(-200.0, 0.0), false)
	suite.check(is_equal_approx(battle.camera_x, cam_before),
		"issue #234 real-input drag starting on the corner controls does not pan",
		"%.1f -> %.1f" % [cam_before, battle.camera_x])

	# Releasing mouse outside viewport (zero button_mask) stops camera drag.
	battle.set_camera_x(battle.camera_min() + 200.0)
	_push_mouse_motion(suite.root, field_pos)
	_push_mouse_button(suite.root, field_pos, true)
	var cam_before_release := battle.camera_x
	_push_mouse_motion(suite.root, field_pos + Vector2(-100.0, 0.0), 0)
	suite.check(not battle._dragging_camera and is_equal_approx(battle.camera_x, cam_before_release),
		"UX-CTRL zero button mask cancels camera drag without panning")
	_push_mouse_button(suite.root, field_pos, false)

	# Touchpad two-finger pan gesture (issue #234): Godot already negates raw trackpad
	# motion into scroll-offset sign, so a positive delta (scroll right / scroll down)
	# pans camera-positive and a negative delta pans back. The old 2.5x factor (25 px
	# for this swipe) was far too slow; the default must cross a useful share of the
	# lane, and the scroll-speed setting must scale it 1:1.
	battle.set_scroll_speed(1.0)
	battle.set_camera_x(battle.camera_min() + 100.0)
	cam_before = battle.camera_x
	_push_pan_gesture(suite.root, field_pos, Vector2(10.0, 0.0))
	suite.check(battle.camera_x > cam_before + 100.0,
		"issue #234 pan-gesture default speed pans far more than the old 2.5x factor",
		"%.1f -> %.1f" % [cam_before, battle.camera_x])
	battle.set_scroll_speed(2.0)
	cam_before = battle.camera_x
	_push_pan_gesture(suite.root, field_pos, Vector2(10.0, 0.0))
	suite.check(battle.camera_x > cam_before + 300.0,
		"issue #234 scroll-speed multiplier scales the pan gesture",
		"%.1f -> %.1f" % [cam_before, battle.camera_x])
	# A vertical two-finger scroll pans the horizontal lane too (dominant axis wins).
	cam_before = battle.camera_x
	_push_pan_gesture(suite.root, field_pos, Vector2(0.0, 10.0))
	suite.check(battle.camera_x > cam_before + 300.0,
		"issue #234 vertical pan gesture pans the lane",
		"%.1f -> %.1f" % [cam_before, battle.camera_x])
	# A negative (scroll left) delta pans back the other way.
	battle.set_camera_x((battle.camera_min() + battle.camera_max()) * 0.5)
	cam_before = battle.camera_x
	_push_pan_gesture(suite.root, field_pos, Vector2(-10.0, 0.0))
	suite.check(battle.camera_x < cam_before - 300.0,
		"issue #234 negative pan gesture pans the camera back",
		"%.1f -> %.1f" % [cam_before, battle.camera_x])
	# Mouse wheel follows the same multiplier (one notch at 200% = 240 px by design).
	battle.set_camera_x((battle.camera_min() + battle.camera_max()) * 0.5)
	cam_before = battle.camera_x
	_push_mouse_button(suite.root, field_pos, true, MOUSE_BUTTON_WHEEL_DOWN, 1.0)
	suite.check(battle.camera_x > cam_before + 150.0,
		"issue #234 wheel step pans with the scroll-speed multiplier",
		"%.1f -> %.1f" % [cam_before, battle.camera_x])
	# Horizontal wheel (Windows/Linux touchpads, tilt wheels) pans the lane too.
	battle.set_camera_x((battle.camera_min() + battle.camera_max()) * 0.5)
	cam_before = battle.camera_x
	_push_mouse_button(suite.root, field_pos, true, MOUSE_BUTTON_WHEEL_RIGHT, 1.0)
	suite.check(battle.camera_x > cam_before + 150.0,
		"issue #234 horizontal wheel right pans with the scroll-speed multiplier",
		"%.1f -> %.1f" % [cam_before, battle.camera_x])
	battle.set_camera_x((battle.camera_min() + battle.camera_max()) * 0.5)
	cam_before = battle.camera_x
	_push_mouse_button(suite.root, field_pos, true, MOUSE_BUTTON_WHEEL_LEFT, 1.0)
	suite.check(battle.camera_x < cam_before - 150.0,
		"issue #234 horizontal wheel left pans with the scroll-speed multiplier",
		"%.1f -> %.1f" % [cam_before, battle.camera_x])
	# Edge-panning must not fight an active click-drag: dragging left to pan right
	# parks the held cursor in the left edge zone, where live edge-pan would pan back.
	battle.set_camera_x((battle.camera_min() + battle.camera_max()) * 0.5)
	_push_mouse_motion(suite.root, field_pos)
	_push_mouse_button(suite.root, field_pos, true)
	_push_mouse_motion(suite.root, Vector2(20.0, field_pos.y), MOUSE_BUTTON_MASK_LEFT)
	cam_before = battle.camera_x
	battle._pan_from_input(0.1)
	suite.check(battle._dragging_camera and is_equal_approx(battle.camera_x, cam_before),
		"issue #234 edge pan does not fight an active click-drag",
		"%.1f -> %.1f" % [cam_before, battle.camera_x])
	_push_mouse_button(suite.root, Vector2(20.0, field_pos.y), false)
	# The setting persists through presentation_settings and is restored on setup.
	battle.set_scroll_speed(2.5)
	suite.check(battle.save_preferences()
		and is_equal_approx(float(PREFS.read(path).get("scroll_speed", 0.0)), 2.5),
		"issue #234 scroll speed persists via presentation_settings",
		str(PREFS.read(path)))
	var reloaded := (BATTLE_SCENE as PackedScene).instantiate() as Battle
	reloaded.setup({"seed": 16, "no_hud": true, "player_ai": false, "enemy_ai": false,
		"settings_path": path, "load_preferences": true})
	suite.check(is_equal_approx(reloaded.scroll_speed, 2.5),
		"issue #234 scroll speed is restored from the saved profile on setup",
		str(reloaded.scroll_speed))
	reloaded.free()

	# Mouse edge scrolling (crunch 2026-12-14): simulated pointer at the extreme
	# pixels, at the authored width and at a wider fullscreen (aspect expand) width.
	var mid_x := (battle.camera_min() + battle.camera_max()) * 0.5
	battle.set_camera_x(mid_x)
	battle._pan_from_input(0.1, Vector2(1279.0, 300.0), Vector2(1280.0, 720.0))
	suite.check(battle.camera_x > mid_x,
		"UX-CTRL mouse at extreme right edge pans camera right",
		"%.1f -> %.1f" % [mid_x, battle.camera_x])
	battle.set_camera_x(mid_x)
	battle._pan_from_input(0.1, Vector2(1.0, 300.0), Vector2(1280.0, 720.0))
	suite.check(battle.camera_x < mid_x,
		"UX-CTRL mouse at extreme left edge pans camera left",
		"%.1f -> %.1f" % [mid_x, battle.camera_x])
	battle.set_camera_x(mid_x)
	battle._pan_from_input(0.1, Vector2(1919.0, 300.0), Vector2(1920.0, 720.0))
	suite.check(battle.camera_x > mid_x,
		"UX-CTRL mouse at right edge of a wider fullscreen view pans right",
		"%.1f -> %.1f" % [mid_x, battle.camera_x])
	battle.set_camera_x(mid_x)
	battle._pan_from_input(0.1, Vector2(1279.0, 300.0), Vector2(1920.0, 720.0))
	suite.check(is_equal_approx(battle.camera_x, mid_x),
		"UX-CTRL authored-width x is not an edge in a wider fullscreen view")
	battle._pan_from_input(0.1, Vector2(1279.0, 700.0), Vector2(1280.0, 720.0))
	suite.check(is_equal_approx(battle.camera_x, mid_x),
		"UX-CTRL mouse over the bottom HUD does not edge-pan the camera")

	# Pause/unpause does not replay finished death animations or pause an ended match.
	var dead_unit := battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 900.0)
	battle.force_damage(dead_unit, dead_unit.health, Battle.SIDE_PLAYER)
	battle._sync_views()
	dead_unit.anim.stop()
	battle.toggle_pause()
	battle.toggle_pause()
	suite.check(not dead_unit.anim.is_playing(),
		"UX-CTRL unpause does not restart stopped death animation")
	battle.force_damage(battle.base_of(Battle.SIDE_ENEMY), 99999.0, Battle.SIDE_PLAYER)
	battle.toggle_pause()
	suite.check(not battle.paused, "UX-CTRL ended match cannot be paused")

	battle.free()
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(path))


static func _test_sell_mode_selection(suite) -> void:
	var battle := (BATTLE_SCENE as PackedScene).instantiate() as Battle
	battle.setup({"seed": 244, "no_hud": false, "player_ai": false, "enemy_ai": false})
	suite.root.add_child(battle)
	var player := Battle.SIDE_PLAYER
	battle.economy[player]["supplies"] = 500.0
	for choice in range(3):
		suite.check(battle.buy_turret(player, choice),
			"issue-244 buys turret choice %d for the selection test" % (choice + 1))
	var turrets := battle.turrets_of(player)
	var supplies_before := battle.supplies(player)
	battle.hud.handle_key_code(KEY_E)
	suite.check(battle.hud.sell_mode_open(),
		"issue-244 E opens sell mode without selling")
	suite.check(not battle.is_processing(),
		"issue-244 sell mode freezes simulation so its quoted refund stays exact")
	suite.check(battle.turrets_of(player).size() == 3
		and is_equal_approx(battle.supplies(player), supplies_before),
		"issue-244 opening sell mode leaves turrets and gold untouched")
	var entries: Array = battle.hud.sell_mode_entries()
	suite.check(entries.size() == 3,
		"issue-244 sell mode lists exactly the mounted turrets", str(entries.size()))
	if entries.size() == 3:
		for index in range(entries.size()):
			var button := entries[index] as Button
			var turret: Battle.Fighter = turrets[index]
			var row: Dictionary = battle.data.structures.get(turret.unit_id, {})
			var era: Dictionary = battle.data.era(int(row.get("era_index", -1)))
			var quote: Dictionary = battle.turret_sell_quote(player, turret)
			var refund := String(button.text)
			suite.check(refund.contains(String(row.get("name", turret.unit_id)))
				and refund.contains(String(era.get("name", "")))
				and refund.contains("Slot %d" % (turret.slot + 1)),
				"issue-244 entry %d names turret, era and slot" % (index + 1), refund)
			suite.check(refund.contains("+%d gold" % int(quote["credited"])),
				"issue-244 entry %d shows the exact credited refund" % (index + 1), refund)
		var second := entries[1] as Button
		second.mouse_entered.emit()
		suite.check(battle.hud.highlighted_turret() == turrets[1],
			"issue-244 hover highlights the matching mounted turret")
		var before_sale := battle.supplies(player)
		var displayed: Dictionary = battle.turret_sell_quote(player, turrets[1])
		battle.hud.handle_key_code(KEY_2)
		var remaining := battle.turrets_of(player)
		suite.check(remaining.size() == 2 and not remaining.has(turrets[1])
			and remaining.has(turrets[0]) and remaining.has(turrets[2]),
			"issue-244 key 2 sells exactly slot 2 and leaves the others")
		suite.check(is_equal_approx(battle.supplies(player),
			before_sale + float(displayed["credited"])),
			"issue-244 targeted sale credits exactly the displayed refund")
		suite.check(not battle.hud.sell_mode_open(),
			"issue-244 a completed sale closes sell mode")
		suite.check(battle.is_processing(),
			"issue-244 completing a sale resumes the frozen simulation")

	battle.hud.handle_key_code(KEY_E)
	suite.check(battle.hud.sell_mode_entries().size() == 2,
		"issue-244 reopening lists only the remaining turrets")
	var before_cancel := battle.supplies(player)
	var before_cancel_turrets := battle.turrets_of(player).duplicate()
	battle.hud.handle_key_code(KEY_E)
	suite.check(not battle.hud.sell_mode_open()
		and is_equal_approx(battle.supplies(player), before_cancel)
		and battle.turrets_of(player) == before_cancel_turrets,
		"issue-244 E cancels sell mode without a sale")
	suite.check(battle.is_processing(),
		"issue-244 cancelling sell mode resumes the frozen simulation")
	battle.hud.handle_key_code(KEY_E)
	battle.hud.handle_key_code(KEY_ESCAPE)
	suite.check(not battle.hud.sell_mode_open()
		and is_equal_approx(battle.supplies(player), before_cancel)
		and battle.turrets_of(player) == before_cancel_turrets,
		"issue-244 Esc cancels sell mode without pausing or selling")

	var cap := float(battle.data.balance.get("economy", {}).get("supply_cap", 900))
	battle.economy[player]["supplies"] = cap - 2.0
	battle.hud.handle_key_code(KEY_E)
	if battle.hud.sell_mode_entries().size() == 2:
		var first := battle.hud.sell_mode_entries()[0] as Button
		var quote: Dictionary = battle.turret_sell_quote(player, before_cancel_turrets[0])
		suite.check(int(quote["credited"]) == 2 and first.text.contains("+2 gold"),
			"issue-244 capped refund shows only the gold actually credited", first.text)
		battle.hud.handle_key_code(KEY_1)
		suite.check(is_equal_approx(battle.supplies(player), cap),
			"issue-244 capped sale credits exactly the displayed amount")
	if battle.hud.sell_mode_open():
		battle.hud.handle_key_code(KEY_E)
	battle.hud.set_language("de")
	battle.hud.handle_key_code(KEY_E)
	var title := battle.hud._sell_mode.get_node("SellModePanel/Column/Title") as Label
	var german_entry := battle.hud.sell_mode_entries()[0] as Button
	suite.check(title.text == "TURM VERKAUFEN" and german_entry.text.contains("Gold"),
		"issue-244 sell-mode labels and refunds are available in German")
	battle.hud.set_language("en")
	if battle.hud.sell_mode_open():
		battle.hud.handle_key_code(KEY_E)
	var by_slot := battle.turrets_of(player)
	if not by_slot.is_empty():
		var slot_quote: Dictionary = battle.turret_sell_quote(player, by_slot[0].slot)
		var slot_before := battle.supplies(player)
		suite.check(battle.sell_turret(player, by_slot[0].slot)
			and is_equal_approx(battle.supplies(player),
				slot_before + float(slot_quote["credited"])),
			"issue-244 targeted API accepts a mounted slot")
	battle.economy[player]["supplies"] = 500.0
	battle.buy_turret(player, 1)
	var by_id := battle.turrets_of(player)
	if not by_id.is_empty():
		var id_quote: Dictionary = battle.turret_sell_quote(player, by_id[0].unit_id)
		var id_before := battle.supplies(player)
		suite.check(battle.sell_turret(player, by_id[0].unit_id)
			and is_equal_approx(battle.supplies(player),
				id_before + float(id_quote["credited"])),
			"issue-244 targeted API accepts a turret id")
	battle.free()

	var empty := (BATTLE_SCENE as PackedScene).instantiate() as Battle
	empty.setup({"seed": 245, "no_hud": false, "player_ai": false, "enemy_ai": false})
	suite.root.add_child(empty)
	empty.hud._refresh()
	empty.hud.handle_key_code(KEY_E)
	suite.check(not empty.hud.sell_mode_open()
		and empty.hud._sell_turret_button.disabled
		and empty.hud._sell_turret_button.tooltip_text.contains("No turret is mounted"),
		"issue-244 no mounted turret disables Sell and never opens an empty mode")
	empty.free()


static func _test_combat_juice(suite) -> void:
	var battle := (BATTLE_SCENE as PackedScene).instantiate() as Battle
	battle.setup({"seed": 21, "no_hud": false, "player_ai": false, "enemy_ai": false})
	suite.root.add_child(battle)

	# 1. Crisp unit hit flash curve, death fade, and reward popup on kill.
	var fighter := battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 700.0)
	battle.force_damage(fighter, 10.0, Battle.SIDE_PLAYER)
	battle._sync_views()
	suite.check(fighter.anim.modulate == Battle.HIT_FLASH_COLOUR,
		"UX-JUICE unit shows full hit flash immediately")
	battle.step(0.15)
	battle._sync_views()
	suite.check(fighter.anim.modulate.r > 1.0 and fighter.anim.modulate.r < Battle.HIT_FLASH_COLOUR.r,
		"UX-JUICE unit hit flash fades back smoothly over tail")
	battle.force_damage(fighter, fighter.health, Battle.SIDE_PLAYER)
	var popups := 0
	for entry in battle.floating:
		if is_instance_valid(entry["node"]) and String((entry["node"] as Node).name) == "RewardPopup":
			popups += 1
	suite.check(popups == 1, "UX-JUICE player kill spawns gold/XP reward popup", str(popups))
	battle.step(1.1)
	battle._sync_views()
	suite.check(fighter.anim.modulate.a < 1.0,
		"UX-JUICE dead unit fades alpha during death animation", str(fighter.anim.modulate.a))
	battle.step(0.5)
	suite.check(not battle.entities.has(fighter),
		"UX-JUICE dead unit is removed after death animation")

	# 2. Base hit flash, shake, and continuous damage smoke.
	var enemy_base := battle.base_of(Battle.SIDE_ENEMY)
	battle.force_damage(enemy_base, enemy_base.max_health * 0.6, Battle.SIDE_PLAYER)
	suite.check(enemy_base.hurt_timer > 0.0 and battle._shake > 0.0,
		"UX-JUICE base hit sets hurt_timer and triggers camera shake")
	battle._sync_views()
	var base_art := enemy_base.node.get_node_or_null("Art") as Sprite2D
	suite.check(base_art != null and base_art.modulate.r > 1.0,
		"UX-JUICE base flashes on hit")
	battle._refresh_structure_damage()
	var smoke_first := _count_fx(battle, Battle.FX_SMOKE)
	battle.match_time += 1.0
	battle._refresh_structure_damage()
	var smoke_second := _count_fx(battle, Battle.FX_SMOKE)
	suite.check(smoke_second > smoke_first,
		"UX-JUICE damaged base emits continuous smoke", "%d -> %d" % [smoke_first, smoke_second])

	# 3. Mounted turrets are indestructible defensive support (owner order 2026-12-15).
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 1000.0
	battle.buy_turret(Battle.SIDE_PLAYER)
	var turret: Battle.Fighter = battle.turrets_of(Battle.SIDE_PLAYER)[0]
	var turret_health := turret.health
	battle.force_damage(turret, 20.0, Battle.SIDE_ENEMY)
	battle._sync_views()
	suite.check(turret.health == turret_health and is_zero_approx(turret.hurt_timer),
		"UX-COMBAT mounted turret ignores damage",
		"%.1f -> %.1f, hurt %.2f" % [turret_health, turret.health, turret.hurt_timer])

	# Turret reach is the declared range times the balance multiplier (x4, AoW1),
	# capped below shelling the enemy base from home.
	var turret_row: Dictionary = battle.data.structures.get(turret.unit_id, {})
	var range_mult := battle.data.balance_number("combat", "turret_range_multiplier", 1.0)
	suite.check(range_mult >= 4.0
		and is_equal_approx(turret.attack_range,
			float(turret_row.get("attack_range", 0.0)) * range_mult),
		"UX-COMBAT turret range is the declared range times the x4 multiplier",
		"%.0f declared -> %.0f effective" % [float(turret_row.get("attack_range", 0.0)),
			turret.attack_range])
	suite.check(turret.attack_range < abs(battle.base_of(Battle.SIDE_ENEMY).x - turret.x)
		- battle.base_of(Battle.SIDE_ENEMY).radius - turret.radius,
		"UX-COMBAT home turret cannot shell the enemy base")

	# 4. Attack sync + tapered projectile trail: no projectile during the windup,
	# exactly one at the release frame. Placed beyond the turret's new reach so
	# only the archer's shot is on the field.
	var archer := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_sun_archer", 1500.0)
	var target := battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 1620.0)
	archer.cooldown = 0.0
	battle.step(0.02)
	suite.check(battle.projectiles.is_empty() and archer.pending_timer > 0.0,
		"UX-COMBAT ranged attack winds up before any projectile exists")
	for _i in range(200):
		if not battle.projectiles.is_empty():
			break
		battle.step(0.01)
	suite.check(battle.projectiles.size() == 1,
		"UX-JUICE ranged shot spawns projectile at the release frame",
		str(battle.projectiles.size()))
	if battle.projectiles.size() == 1:
		var proj_node: Node2D = battle.projectiles[0]["node"]
		var trail := proj_node.get_node_or_null("Trail") as Line2D
		if trail == null:
			trail = proj_node.get_meta("trail", null) as Line2D
		suite.check(trail != null and trail.gradient != null and trail.width_curve != null,
			"UX-JUICE projectile trail has gradient and tapered width curve")
		battle.step(1.0)
		suite.check(battle._fading_trails.is_empty(),
			"UX-JUICE detached projectile trail fades and frees cleanly")
	if target.alive:
		battle.force_damage(target, target.health, Battle.SIDE_PLAYER)

	# Melee sync: damage lands at the impact frame, not when the swing starts,
	# and a target that dies during the windup is not hit a second time.
	var swordsman := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 1900.0)
	var victim2 := battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 1980.0)
	swordsman.cooldown = 0.0
	victim2.cooldown = 999.0
	var victim_hp := victim2.health
	battle.step(0.02)
	suite.check(is_equal_approx(victim2.health, victim_hp)
		and swordsman.pending_timer > 0.0,
		"UX-COMBAT melee swing deals no damage during windup")
	for _i in range(200):
		if victim2.health < victim_hp:
			break
		battle.step(0.01)
	suite.check(victim2.health < victim_hp,
		"UX-COMBAT melee damage lands at the impact frame",
		"%.1f -> %.1f" % [victim_hp, victim2.health])
	swordsman.cooldown = 0.0
	battle.step(0.02)
	battle.force_damage(victim2, victim2.health, Battle.SIDE_PLAYER)
	battle.step(swordsman.attack_interval)
	suite.check(not victim2.alive and swordsman.pending_timer < 0.0,
		"UX-COMBAT pending swing fizzles when its target dies in the windup")

	# 5. Enemy Era Special telegraph before impact.
	var victim := battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 300.0)
	var hp_before := victim.health
	battle.economy[Battle.SIDE_ENEMY]["supplies"] = 1000.0
	battle.economy[Battle.SIDE_ENEMY]["special_cooldown"] = 0.0
	var telegraphed := {"fired": false}
	battle.special_telegraphed.connect(func(_s, _id, _pos) -> void: telegraphed["fired"] = true)
	suite.check(battle.use_special(Battle.SIDE_ENEMY), "UX-JUICE enemy special activates")
	suite.check(telegraphed["fired"] and battle.pending_specials.size() == 1,
		"UX-JUICE enemy special queues telegraph instead of instant damage")
	suite.check(is_equal_approx(victim.health, hp_before),
		"UX-JUICE enemy special deals no damage during telegraph windup")
	suite.check(battle.hud._era_cue.visible
		and battle.hud._era_cue_label.text.contains("INCOMING ENEMY SPECIAL"),
		"UX-JUICE HUD shows incoming enemy special warning")
	# Strikes are spread across the lane from the units on it; stand the victim
	# on a telegraphed position so the resolve must hit it. Issue #237 stretches the old
	# 0.65 s telegraph into the whole cinematic (6 s as shipped), so the loop steps the
	# full sequence, re-pinning the victim to the locked position as it walks.
	if not battle.pending_specials.is_empty():
		victim.x = float(battle.pending_specials[0]["positions"][0])
	for _i in range(300):
		if battle.pending_specials.is_empty():
			break
		if not battle.pending_specials.is_empty():
			victim.x = float(battle.pending_specials[0]["positions"][0])
		battle.step(0.05)
	suite.check(battle.pending_specials.is_empty(),
		"UX-JUICE enemy special resolves after the cinematic sequence")
	suite.check(victim.health < hp_before,
		"UX-JUICE enemy special deals damage at impact, after the descent")
	battle.free()


static func _test_end_screen_stats(suite) -> void:
	var battle := (BATTLE_SCENE as PackedScene).instantiate() as Battle
	battle.setup({"seed": 33, "no_hud": false, "player_ai": false, "enemy_ai": false,
		"difficulty": "veteran"})
	suite.root.add_child(battle)
	var victim := battle.spawn_unit_at(Battle.SIDE_ENEMY, "mythic_hoplite", 500.0)
	battle.force_damage(victim, victim.health, Battle.SIDE_PLAYER)
	battle.step(10.0)
	battle.force_damage(battle.base_of(Battle.SIDE_ENEMY), 99999.0, Battle.SIDE_PLAYER)
	var summary := String(battle.hud._end_summary.text)
	suite.check(summary.contains("Match time 0:10"), "UX-END shows match time", summary)
	suite.check(summary.contains("Era reached:"), "UX-END shows era reached", summary)
	suite.check(summary.contains("Difficulty: Harder"), "UX-END shows difficulty", summary)
	suite.check(summary.contains("Units killed: 1"), "UX-END shows units killed", summary)
	battle.free()


static func _test_first_run_hint(suite) -> void:
	# A fresh profile is told the goal and the keys once, on the era cue band, and the hint is
	# remembered so a returning player is not told the rules again (issue #17).
	var path := "res://tests/_ux_first_run_prefs.json"
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(path))
	var battle := (BATTLE_SCENE as PackedScene).instantiate() as Battle
	battle.setup({"seed": 41, "no_hud": false, "player_ai": false, "enemy_ai": false,
		"settings_path": path})
	suite.root.add_child(battle)
	var cue: Control = battle.hud._era_cue
	suite.check(cue != null and cue.visible and battle.hud._first_run_hint_active,
		"UX-HINT a fresh profile shows the first-run hint on the cue band")
	var text := String(battle.hud._era_cue_label.text)
	suite.check(text.contains("GOAL") and text.to_lower().contains("destroy"),
		"UX-HINT the hint names the goal and how to win", text)
	battle.hud._dismiss_first_run_hint()
	suite.check(not cue.visible and bool(PREFS.read(path).get("battle_hint_seen", false)),
		"UX-HINT dismissing hides the hint and remembers it")
	# Saving the battle's own preferences must keep the hint flag the HUD wrote; the merge is
	# what stops a later volume or effects change from showing the hint again (issue #17).
	battle.save_preferences()
	suite.check(bool(PREFS.read(path).get("battle_hint_seen", false)),
		"UX-HINT saving battle preferences keeps battle_hint_seen true")
	battle.free()

	var second := (BATTLE_SCENE as PackedScene).instantiate() as Battle
	second.setup({"seed": 42, "no_hud": false, "player_ai": false, "enemy_ai": false,
		"settings_path": path})
	suite.root.add_child(second)
	suite.check(not second.hud._first_run_hint_active and not second.hud._era_cue.visible,
		"UX-HINT a returning profile does not show the hint again")
	second.free()
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(path))


static func _test_card_hover_feedback(suite) -> void:
	# The bar already explains a unit for the card that holds keyboard focus; the pointer gets
	# the same read, so a mouse player is not left with a card that says only a price (issue #17).
	var path := "res://tests/_ux_card_hover_prefs.json"
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(path))
	var battle := (BATTLE_SCENE as PackedScene).instantiate() as Battle
	battle.setup({"seed": 43, "no_hud": false, "player_ai": false, "enemy_ai": false,
		"settings_path": path})
	suite.root.add_child(battle)
	battle.hud._refresh()
	var card: RosterCard = battle.hud.roster_cards()[0]
	var face := card.get_node_or_null("Line/PortraitSlot/Face") as TextureRect
	var first_portrait := "res://assets/ui/portraits/%s.png" % card.unit_id
	# Units with a staged portrait show it; aliased-era units without one show
	# the declared role-mark fallback, never another unit's portrait.
	var wanted_face := first_portrait if ResourceLoader.exists(first_portrait) \
		else "res://assets/ui/icons/icon_%s.png" % card.role_id
	suite.check(face != null and face.texture != null and face.texture.resource_path == wanted_face,
		"issue #168 the first card shows its portrait or declared role fallback",
		"none" if face == null or face.texture == null else face.texture.resource_path)
	var missing := RosterCard.new()
	missing.setup({"id": "no_such_unit", "cost": 1}, "1", "melee", "M", "Melee")
	var fallback := missing.get_node_or_null("Line/PortraitSlot/Face") as TextureRect
	suite.check(fallback != null and fallback.texture != null
		and fallback.texture.resource_path == "res://assets/ui/icons/icon_melee.png",
		"issue #168 a missing portrait falls back to the generated role mark, never old unit art",
		"none" if fallback == null or fallback.texture == null else fallback.texture.resource_path)
	missing.free()
	card.button.mouse_entered.emit()
	var notice := String(battle.hud._notice.text)
	suite.check(notice.contains(card.role_id) and notice.contains(String(card.button.text)),
		"UX-HOVER hovering a card explains its unit like keyboard focus", notice)
	card.button.mouse_exited.emit()
	suite.check(String(battle.hud._notice.text) == "",
		"UX-HOVER leaving the card clears the explanation")
	battle.free()
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(path))


static func _test_hud_tooltips_and_era_copy(suite) -> void:
	# Issue #17: Label tooltips only appear when the label answers the mouse, the era progress
	# is visible on both status rows, the Era tooltip names the next era and its price, and the
	# overview starts after the status strip instead of under it.
	var path := "res://tests/_ux_hud_tooltips_prefs.json"
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(path))
	var battle := (BATTLE_SCENE as PackedScene).instantiate() as Battle
	battle.setup({"seed": 44, "no_hud": false, "player_ai": false, "enemy_ai": false,
		"settings_path": path})
	suite.root.add_child(battle)
	battle.hud._refresh()

	var labels := [
		["player info", battle.hud._player_info],
		["enemy info", battle.hud._enemy_info],
		["timer", battle.hud._timer],
	]
	for entry in labels:
		var label_name := String(entry[0])
		var label: Label = entry[1]
		suite.check(String(label.tooltip_text) != "",
			"UX-HUD %s label carries a tooltip" % label_name)
		suite.check(label.mouse_filter != Control.MOUSE_FILTER_IGNORE,
			"UX-HUD %s label receives the mouse for its tooltip" % label_name)
	suite.check(battle.hud._player_info.text.contains("1/12")
		and battle.hud._enemy_info.text.contains("1/12"),
		"UX-HUD both status rows show the 1/12 era progress counter",
		"%s | %s" % [battle.hud._player_info.text, battle.hud._enemy_info.text])

	var next_era := battle.data.era(battle.era_index(Battle.SIDE_PLAYER) + 1)
	var next_name := String(next_era.get("name", ""))
	var needed := battle.era_advance_experience(Battle.SIDE_PLAYER)
	suite.check(needed >= 0.0 and String(battle.hud._era_button.tooltip_text).contains(next_name)
		and String(battle.hud._era_button.tooltip_text).contains(str(int(needed))),
		"UX-HUD era tooltip names the next era and its XP threshold",
		battle.hud._era_button.tooltip_text)

	# The button's own face carries the advance state (issue #17 era-advance HUD slice):
	# disabled with the XP shortfall before the threshold, enabled and READY at it, MAX and
	# disabled at the final era. The player info line carries the same XP progress.
	suite.check(needed > 0.0 and battle.hud._era_button.disabled
		and battle.hud._era_button.text.contains("0/%d XP" % int(needed)),
		"UX-HUD era button is disabled and shows the 0 XP shortfall before the threshold",
		battle.hud._era_button.text)
	suite.check(battle.hud._player_info.text.contains("XP 0/%d" % int(needed)),
		"UX-HUD player info shows XP progress toward the next era",
		battle.hud._player_info.text)
	battle.economy[Battle.SIDE_PLAYER]["experience"] = needed
	battle.hud._refresh()
	suite.check(not battle.hud._era_button.disabled
		and battle.hud._era_button.text.contains("READY"),
		"UX-HUD era button is enabled and marked READY at the XP threshold",
		battle.hud._era_button.text)
	battle.economy[Battle.SIDE_PLAYER]["experience"] = 0.0
	battle.hud._refresh()

	var strip: PanelContainer = battle.hud._status_strip
	var overview: Control = battle.hud._overview
	var corner: HBoxContainer = battle.hud._corner
	if strip != null and overview != null and corner != null:
		suite.check(overview.position.x >= strip.position.x + strip.size.x,
			"UX-HUD overview starts after the status strip",
			"overview %.1f strip end %.1f" % [
				overview.position.x, strip.position.x + strip.size.x])
		suite.check(overview.position.x + overview.size.x <= corner.position.x,
			"UX-HUD overview ends before the corner controls",
			"overview end %.1f corner %.1f" % [
				overview.position.x + overview.size.x, corner.position.x])

	# Crunch HUD: enemy gold/XP are shown, pause volume sliders reach 100%, the bottom
	# bar is anchored edge to edge, and card hotkeys read as bracketed keys.
	battle.economy[Battle.SIDE_ENEMY]["supplies"] = 321.0
	battle.economy[Battle.SIDE_ENEMY]["experience"] = 7.0
	battle.hud._refresh()
	suite.check(battle.hud._enemy_info.text.contains("GOLD 321")
		and battle.hud._enemy_info.text.contains("XP 7"),
		"UX-HUD enemy row shows real enemy gold and XP", battle.hud._enemy_info.text)
	suite.check(battle.hud._enemy_xp_bar != null,
		"UX-HUD enemy XP bar mirrors the player XP bar")
	for slider_name in ["MasterSlider", "SFXSlider", "AmbienceSlider", "MusicSlider"]:
		var vol := battle.hud.find_child(slider_name, true, false) as HSlider
		suite.check(vol != null and is_equal_approx(vol.max_value, 1.0),
			"UX-HUD pause %s reaches 100%%" % slider_name)
	var music_slider := battle.hud.find_child("MusicSlider", true, false) as HSlider
	if music_slider != null:
		music_slider.value = 1.0
		suite.check(is_equal_approx(battle.audio().music_volume, 1.0)
			and is_equal_approx(float(PREFS.read(path).get("music_volume", 0.0)), 1.0),
			"UX-HUD music slider at 100% applies and persists")
	# Scroll-speed slider next to the volume sliders (issue #234): 25%-400% range, applies
	# live, shows a percent label, persists, and carries a DE/EN name like the guide strings.
	var scroll_slider := battle.hud.find_child("ScrollSpeedSlider", true, false) as HSlider
	suite.check(scroll_slider != null
		and is_equal_approx(scroll_slider.min_value, 0.25)
		and is_equal_approx(scroll_slider.max_value, 4.0)
		and is_equal_approx(battle.scroll_speed, scroll_slider.value),
		"issue #234 pause sheet has a 25%-400% ScrollSpeedSlider at the battle speed")
	if scroll_slider != null:
		scroll_slider.value = 1.5
		var scroll_value := battle.hud.find_child("ScrollSpeedValue", true, false) as Label
		suite.check(is_equal_approx(battle.scroll_speed, 1.5)
			and scroll_value != null and String(scroll_value.text).contains("150")
			and is_equal_approx(float(PREFS.read(path).get("scroll_speed", 0.0)), 1.5),
			"issue #234 ScrollSpeedSlider applies, labels percent and persists",
			str(scroll_value.text) if scroll_value != null else "no label")
		var scroll_name := battle.hud.find_child("ScrollSpeedName", true, false) as Label
		var previous_language := GuideText.language
		GuideText.set_language("en")
		battle.hud._refresh_pause_buttons()
		var en_name := String(scroll_name.text) if scroll_name != null else ""
		GuideText.set_language("de")
		battle.hud._refresh_pause_buttons()
		var de_name := String(scroll_name.text) if scroll_name != null else ""
		GuideText.set_language(previous_language if previous_language != "" else "en")
		battle.hud._refresh_pause_buttons()
		suite.check(en_name.contains("Scroll speed") and de_name.contains("Geschwindigkeit"),
			"issue #234 scroll-speed label exists in EN and DE", "%s / %s" % [en_name, de_name])
	var bottom_bar := battle.hud.find_child("BottomBar", true, false) as Control
	suite.check(bottom_bar != null and is_equal_approx(bottom_bar.anchor_right, 1.0)
		and is_equal_approx(bottom_bar.anchor_bottom, 1.0),
		"UX-HUD bottom bar is anchored full width to the bottom edge")
	var first_card: RosterCard = battle.hud.roster_cards()[0]
	suite.check(String(first_card.button.text).begins_with("["),
		"UX-HUD unit card hotkey reads as a bracketed key", String(first_card.button.text))

	battle.economy[Battle.SIDE_PLAYER]["experience"] = 1000000.0
	while battle.era_index(Battle.SIDE_PLAYER) < battle.data.era_count() - 1:
		if not battle.advance_era(Battle.SIDE_PLAYER):
			break
	battle.hud._refresh()
	suite.check(battle.era_index(Battle.SIDE_PLAYER) == battle.data.era_count() - 1,
		"UX-HUD reached the final era for the tooltip check")
	suite.check(String(battle.hud._era_button.tooltip_text).to_lower().contains("final era"),
		"UX-HUD era tooltip states the final-era message at the last era",
		battle.hud._era_button.tooltip_text)
	suite.check(battle.hud._era_button.disabled
		and battle.hud._era_button.text.contains("MAX"),
		"UX-HUD era button is disabled and marked MAX at the final era",
		battle.hud._era_button.text)
	var portrait_mismatches: Array = []
	for roster_card in battle.hud.roster_cards():
		var portrait := roster_card.get_node_or_null("Line/PortraitSlot/Face") as TextureRect
		var own := "res://assets/ui/portraits/%s.png" % roster_card.unit_id
		var wanted := own if ResourceLoader.exists(own) \
			else "res://assets/ui/icons/icon_%s.png" % roster_card.role_id
		if portrait == null or portrait.texture == null or portrait.texture.resource_path != wanted:
			portrait_mismatches.append("%s=%s" % [roster_card.unit_id,
				"none" if portrait == null or portrait.texture == null else portrait.texture.resource_path])
	suite.check(portrait_mismatches.is_empty(),
		"issue #168 every card icon is its portrait or declared role fallback",
		"; ".join(portrait_mismatches))
	battle.free()
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(path))


static func _push_mouse_motion(root: Window, pos: Vector2, mask: int = 0) -> void:
	## One real viewport mouse-motion event (issue #234): pushed into the root window so it
	## travels the same _input -> GUI -> unhandled path as an OS event on macOS.
	var ev := InputEventMouseMotion.new()
	ev.position = pos
	ev.global_position = pos
	ev.button_mask = mask
	root.push_input(ev)


static func _push_mouse_button(root: Window, pos: Vector2, pressed: bool,
		button_index: int = MOUSE_BUTTON_LEFT, factor: float = 0.0) -> void:
	var ev := InputEventMouseButton.new()
	ev.button_index = button_index
	ev.pressed = pressed
	ev.position = pos
	ev.global_position = pos
	ev.factor = factor
	root.push_input(ev)


static func _push_pan_gesture(root: Window, pos: Vector2, delta: Vector2) -> void:
	var ev := InputEventPanGesture.new()
	ev.position = pos
	ev.delta = delta
	root.push_input(ev)


static func _count_fx(battle: Battle, kind: String) -> int:
	var count := 0
	for entry in battle.effects:
		if String(entry.get("kind", "")) == kind:
			count += 1
	return count
