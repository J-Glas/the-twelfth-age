extends "res://tests/test_harness.gd"

## Issue #235: the era-up celebration. Advancing an era must feel like an achievement:
## a big centred banner for the player (era number + name EN/DE, large era symbol,
## scale-in and glow, glitter/shockwave at the player base, the "era" sound sting),
## a smaller colourblind-safe warning for the enemy, and a persistent era display
## (icon + name + x/12) for both sides. Ages 10-12 are a bigger spectacle, and
## reduced-motion / effects-off suppress the motion and the particles.
##
## Runnable standalone, and also wired into scene_smoke.gd next to UxPolishCheck:
##   godot --headless --path game --script res://tests/era_up_check.gd

const BATTLE_SCENE := preload("res://scenes/battle.tscn")
const Symbols := preload("res://scripts/era_symbols.gd")

var _started := false


func _process(_delta: float) -> bool:
	if not _started:
		_started = true
		run(self)
		var payload := summary("era_up")
		print(JSON.stringify(payload))
		quit(0 if failures.is_empty() else 1)
	return false


static func run(suite) -> void:
	_test_symbol_library(suite)
	_test_player_banner(suite)
	_test_enemy_warning(suite)
	_test_persistent_display(suite)
	_test_late_era_spectacle(suite)
	_test_reduced_motion_and_effects_off(suite)


static func _new_battle(suite) -> Battle:
	var battle := (BATTLE_SCENE as PackedScene).instantiate() as Battle
	battle.setup({"seed": 235, "no_hud": false, "player_ai": false, "enemy_ai": false})
	suite.root.add_child(battle)
	if battle.hud != null:
		battle.hud._refresh()
	return battle


static func _advance(battle: Battle, side: int) -> bool:
	battle.economy[side]["experience"] = 1000000.0
	battle.economy[side]["supplies"] = 1000000.0
	return battle.advance_era(side)


static func _glitter_count(battle: Battle) -> int:
	var count := 0
	for entry in battle.effects:
		if String(entry.get("kind", "")).begins_with("era_"):
			count += 1
	return count


static func _test_symbol_library(suite) -> void:
	var data := GameData.shared()
	suite.check(data.ok(), "ERA-UP data loads without errors", str(data.errors))
	suite.check(data.era_count() == 12, "ERA-UP twelve eras are declared",
		str(data.era_count()))
	var symbols: Array = []
	var accents: Array = []
	var hashes: Array = []
	for index in range(data.era_count()):
		var era: Dictionary = data.era(index)
		symbols.append(String(era.get("symbol", "")))
		accents.append(String(era.get("accent", "")))
		var tex: Texture2D = Symbols.texture(index)
		suite.check(tex != null, "ERA-UP era %d has a generated symbol texture" % index)
		if tex != null:
			var image := tex.get_image()
			suite.check(image != null and image.get_width() >= 9 and image.get_height() >= 9,
				"ERA-UP era %d symbol is a pixel glyph at least 9px" % index,
				"none" if image == null else "%dx%d" % [image.get_width(), image.get_height()])
			var acc := 0
			for y in range(image.get_height()):
				for x in range(image.get_width()):
					if image.get_pixel(x, y).a > 0.5:
						acc = (acc * 131 + x * 7 + y * 13 + int(image.get_pixel(x, y).r * 255.0)) % 1000003
			hashes.append(acc)
		suite.check(String(era.get("symbol", "")) != "" and Symbols.symbol_id(index) == String(era.get("symbol", "")),
			"ERA-UP era %d declares the symbol the library draws" % index)
		suite.check(Symbols.accent_color(index) != Color(0, 0, 0, 0),
			"ERA-UP era %d has an accent colour" % index)
		var de_name: String = Symbols.name_de(index)
		suite.check(de_name != "" and de_name != String(era.get("name", "")),
			"ERA-UP era %d carries a German name beside the English one" % index, de_name)
	suite.check(symbols.count("") == 0, "ERA-UP every era declares a symbol", str(symbols))
	var seen_symbols := {}
	var dup_symbol := false
	for s in symbols:
		if seen_symbols.has(s):
			dup_symbol = true
		seen_symbols[s] = true
	suite.check(not dup_symbol and seen_symbols.size() == 12,
		"ERA-UP the twelve symbols are distinct", str(symbols))
	var seen_accents := {}
	for a in accents:
		seen_accents[String(a).to_lower()] = true
	suite.check(seen_accents.size() == 12, "ERA-UP the twelve accents are distinct", str(accents))
	var seen_hashes := {}
	for h in hashes:
		seen_hashes[int(h)] = true
	suite.check(seen_hashes.size() == 12, "ERA-UP the twelve symbol drawings differ",
		str(hashes.size()))
	suite.check(Symbols.spectacle(9) > Symbols.spectacle(1)
		and Symbols.spectacle(10) > Symbols.spectacle(1)
		and Symbols.spectacle(11) > Symbols.spectacle(1),
		"ERA-UP ages 10-12 are a bigger spectacle than an early age")
	suite.check(Symbols.spectacle(0) == Symbols.spectacle(5),
		"ERA-UP early ages share the standard spectacle level")
	# The "era" sting slot exists for every era (battle plays it; HUD must not double it).
	var director: AudioDirector = null
	var battle := _new_battle(suite)
	director = battle.audio()
	suite.check(director != null, "ERA-UP the battle carries an audio director")
	if director != null:
		for index in range(data.era_count()):
			var era_id := String(data.era(index).get("id", ""))
			suite.check(director.resolve("era", era_id) != "",
				"ERA-UP the era sting resolves for era %d (%s)" % [index, era_id])
	battle.free()


static func _banner_visible(battle: Battle) -> bool:
	return battle.hud != null and battle.hud._era_banner != null and battle.hud._era_banner.visible


static func _test_player_banner(suite) -> void:
	var battle := _new_battle(suite)
	var hud: BattleHud = battle.hud
	suite.check(hud._era_banner != null and not hud._era_banner.visible,
		"ERA-UP the celebration banner exists and starts hidden")
	suite.check(hud._era_banner != null and hud._era_banner.mouse_filter == Control.MOUSE_FILTER_IGNORE,
		"ERA-UP the banner never takes a click meant for the field")
	if hud._era_banner == null:
		battle.free()
		return
	# Every control inside the banner ignores the mouse: input passes through.
	var blocking := 0
	for node in hud._era_banner.find_children("*", "Control", true, false):
		if (node as Control).mouse_filter != Control.MOUSE_FILTER_IGNORE:
			blocking += 1
	suite.check(blocking == 0, "ERA-UP no banner control blocks input", str(blocking))

	var before_glitter := _glitter_count(battle)
	suite.check(_advance(battle, Battle.SIDE_PLAYER), "ERA-UP the player can advance an era")
	var era_index := battle.era_index(Battle.SIDE_PLAYER)
	var era: Dictionary = battle.data.era(era_index)
	suite.check(_banner_visible(battle), "ERA-UP advancing shows the celebration banner")
	var title := String(hud._era_banner_title.text)
	suite.check(title.contains("%d/12" % (era_index + 1)) and title.contains(String(era.get("name", "")).to_upper()),
		"ERA-UP the banner names the era number and English name", title)
	var sub := String(hud._era_banner_sub.text)
	suite.check(sub.contains(Symbols.name_de(era_index)),
		"ERA-UP the banner also names the era in German", sub)
	suite.check(hud._era_banner_icon != null and hud._era_banner_icon.texture == Symbols.texture(era_index),
		"ERA-UP the banner carries the era's own symbol large")
	suite.check(hud._era_banner_icon != null and hud._era_banner_icon.custom_minimum_size.x >= 64.0,
		"ERA-UP the banner symbol is large",
		"none" if hud._era_banner_icon == null else str(hud._era_banner_icon.custom_minimum_size))
	# Scale-in: it starts small and grows to rest; glow lifts the symbol at the hit.
	suite.check(hud._era_banner.scale.x < 1.0,
		"ERA-UP the banner scales in from small", str(hud._era_banner.scale))
	suite.check(hud._era_banner_icon != null and hud._era_banner_icon.modulate.r > 1.0,
		"ERA-UP the banner symbol glows when it lands",
		"white" if hud._era_banner_icon == null else str(hud._era_banner_icon.modulate))
	var seconds := float(battle.data.presentation().get("era_banner_seconds", 0.0))
	suite.check(is_equal_approx(seconds, 2.5) and is_equal_approx(float(hud._era_banner_timer), seconds),
		"ERA-UP the banner stays about 2.5 s from the data",
		"data %s timer %s" % [str(seconds), str(hud._era_banner_timer)])
	# Non-blocking play continues underneath: training still queues during the banner.
	var queued_before := battle.queue_of(Battle.SIDE_PLAYER).size()
	battle.hud.handle_key_code(KEY_1)
	suite.check(battle.queue_of(Battle.SIDE_PLAYER).size() == queued_before + 1,
		"ERA-UP input passes through the banner (training still queues)")
	# Glitter/shockwave burst at the player base, in the era accent's family.
	suite.check(_glitter_count(battle) > before_glitter,
		"ERA-UP advancing raises a glitter burst at the player base",
		"%d -> %d" % [before_glitter, _glitter_count(battle)])
	hud._process(seconds * 0.5)
	suite.check(_banner_visible(battle), "ERA-UP the banner is still up half way")
	suite.check(is_equal_approx(float(hud._era_banner.scale.x), 1.0),
		"ERA-UP the banner settles at full size", str(hud._era_banner.scale))
	hud._process(seconds * 0.5 + 0.1)
	suite.check(not _banner_visible(battle), "ERA-UP the banner dismisses itself after its duration")
	battle.free()


static func _test_enemy_warning(suite) -> void:
	var battle := _new_battle(suite)
	var hud: BattleHud = battle.hud
	suite.check(hud._era_warning != null and not hud._era_warning.visible,
		"ERA-UP the enemy warning exists and starts hidden")
	if hud._era_warning == null:
		battle.free()
		return
	suite.check(_advance(battle, Battle.SIDE_ENEMY), "ERA-UP the enemy can advance an era")
	var era_index := battle.era_index(Battle.SIDE_ENEMY)
	var era: Dictionary = battle.data.era(era_index)
	suite.check(hud._era_warning.visible, "ERA-UP an enemy advance shows the warning variant")
	suite.check(not _banner_visible(battle),
		"ERA-UP an enemy advance never raises the player's celebration banner")
	var text := String(hud._era_warning_label.text)
	suite.check(text.contains("ENEMY") and text.contains("%d/12" % (era_index + 1))
		and text.contains(String(era.get("name", "")).to_upper()),
		"ERA-UP the warning names the side, number and era in words", text)
	suite.check(String(hud._era_warning.get_meta("shape", "")) == "triangle",
		"ERA-UP the warning is marked by shape (triangle), not colour alone")
	var accent: Color = hud._era_warning.get_meta("accent", Color(0, 0, 0, 0))
	suite.check(accent.is_equal_approx(BattleHud.ORANGE),
		"ERA-UP the warning wears the colourblind-safe orange, never red/green", str(accent))
	suite.check(hud._era_warning.mouse_filter == Control.MOUSE_FILTER_IGNORE,
		"ERA-UP the warning never takes a click")
	suite.check(hud._era_warning_icon != null and hud._era_warning_icon.texture == Symbols.warning_texture(),
		"ERA-UP the warning carries the triangle warning mark")
	# Smaller than the player's banner: the celebration is the player's moment.
	battle.economy[Battle.SIDE_PLAYER]["experience"] = 1000000.0
	battle.advance_era(Battle.SIDE_PLAYER)
	var player_h: float = hud._era_banner.custom_minimum_size.y
	var enemy_h: float = hud._era_warning.custom_minimum_size.y
	suite.check(enemy_h > 0.0 and enemy_h < player_h,
		"ERA-UP the enemy warning is smaller than the player banner",
		"enemy %.0f player %.0f" % [enemy_h, player_h])
	var warn_seconds := float(battle.data.presentation().get("era_warning_seconds", 0.0))
	suite.check(warn_seconds > 0.0, "ERA-UP the warning's time is declared in the data")
	hud._process(warn_seconds + 5.0)
	suite.check(not hud._era_warning.visible, "ERA-UP the warning dismisses itself")
	battle.free()


static func _test_persistent_display(suite) -> void:
	var battle := _new_battle(suite)
	var hud: BattleHud = battle.hud
	suite.check(hud._player_era_chip != null and hud._enemy_era_chip != null,
		"ERA-UP both sides carry a persistent era chip")
	suite.check(hud._player_era_icon != null and hud._enemy_era_icon != null,
		"ERA-UP both chips carry an era symbol icon")
	if hud._player_era_chip == null or hud._enemy_era_chip == null:
		battle.free()
		return
	hud._refresh()
	suite.check(String(hud._player_era_chip.text).contains("1/12")
		and String(hud._player_era_chip.text).contains(String(battle.data.era(0).get("name", ""))),
		"ERA-UP the player chip opens on era 1/12 with its name",
		String(hud._player_era_chip.text))
	suite.check(String(hud._enemy_era_chip.text).contains("1/12"),
		"ERA-UP the enemy chip opens on era 1/12", String(hud._enemy_era_chip.text))
	suite.check(hud._player_era_icon.texture == Symbols.texture(0),
		"ERA-UP the player chip icon is the current era's symbol")
	var player_font := int(hud._player_era_chip.get_theme_font_size("font_size"))
	var enemy_font := int(hud._enemy_era_chip.get_theme_font_size("font_size"))
	suite.check(player_font > enemy_font,
		"ERA-UP the player era reads prominent, the enemy smaller but readable",
		"player %d enemy %d" % [player_font, enemy_font])
	suite.check(enemy_font >= 12, "ERA-UP the enemy era is still readable", str(enemy_font))
	# Advance both sides to different eras; each chip follows its own side.
	_advance(battle, Battle.SIDE_PLAYER)
	_advance(battle, Battle.SIDE_PLAYER)
	_advance(battle, Battle.SIDE_ENEMY)
	hud._refresh()
	var p_idx := battle.era_index(Battle.SIDE_PLAYER)
	var e_idx := battle.era_index(Battle.SIDE_ENEMY)
	suite.check(String(hud._player_era_chip.text).contains("%d/12" % (p_idx + 1))
		and String(hud._player_era_chip.text).contains(String(battle.data.era(p_idx).get("name", ""))),
		"ERA-UP the player chip follows the player's era after advancing",
		String(hud._player_era_chip.text))
	suite.check(String(hud._enemy_era_chip.text).contains("%d/12" % (e_idx + 1))
		and String(hud._enemy_era_chip.text).contains(String(battle.data.era(e_idx).get("name", ""))),
		"ERA-UP the enemy chip follows the enemy's era after advancing",
		String(hud._enemy_era_chip.text))
	suite.check(hud._player_era_icon.texture == Symbols.texture(p_idx)
		and hud._enemy_era_icon.texture == Symbols.texture(e_idx),
		"ERA-UP both chip icons follow their own side's era")
	# The era button wears the same symbol language: the next era it would buy.
	suite.check(hud._era_button != null and hud._era_button.icon == Symbols.texture(p_idx + 1),
		"ERA-UP the era button carries the next era's symbol",
		"none" if hud._era_button == null or hud._era_button.icon == null else "other")
	battle.free()


static func _test_late_era_spectacle(suite) -> void:
	var battle := _new_battle(suite)
	var hud: BattleHud = battle.hud
	battle._fx.clear()
	_advance(battle, Battle.SIDE_PLAYER)
	var early_size: Vector2 = hud._era_banner.custom_minimum_size
	var early_timer := float(hud._era_banner_timer)
	var early_glitter := _glitter_count(battle)
	hud._process(10.0)
	while battle.era_index(Battle.SIDE_PLAYER) < 9:
		battle._fx.clear()
		if not _advance(battle, Battle.SIDE_PLAYER):
			break
		hud._process(10.0)
	suite.check(battle.era_index(Battle.SIDE_PLAYER) == 9,
		"ERA-UP reached age 10 for the spectacle check")
	battle._fx.clear()
	suite.check(_advance(battle, Battle.SIDE_PLAYER),
		"ERA-UP age 11 advance succeeds for the spectacle check")
	var late_glitter := _glitter_count(battle)
	suite.check(hud._era_banner.custom_minimum_size.y > early_size.y,
		"ERA-UP the age-11 banner is bigger than an early banner",
		"early %s late %s" % [str(early_size), str(hud._era_banner.custom_minimum_size)])
	suite.check(float(hud._era_banner_timer) > early_timer,
		"ERA-UP the age-11 banner stays longer than an early banner",
		"early %.2f late %.2f" % [early_timer, float(hud._era_banner_timer)])
	suite.check(late_glitter > early_glitter,
		"ERA-UP the late burst raises more glitter than an early age",
		"early %d late %d" % [early_glitter, late_glitter])
	suite.check(hud._era_banner_icon.custom_minimum_size.x > 64.0,
		"ERA-UP the late symbol is larger still",
		str(hud._era_banner_icon.custom_minimum_size))
	# Final era (age 12): banner still fires, button turns MAX with the last symbol.
	hud._process(10.0)
	_advance(battle, Battle.SIDE_PLAYER)
	suite.check(battle.era_index(Battle.SIDE_PLAYER) == 11
		and _banner_visible(battle),
		"ERA-UP reaching the final era still celebrates")
	hud._refresh()
	suite.check(hud._era_button.icon == Symbols.texture(11),
		"ERA-UP at the final era the button wears the final symbol")
	battle.free()


static func _test_reduced_motion_and_effects_off(suite) -> void:
	# Reduced motion: no scale-in, no glow pulse, no glitter — the words still arrive.
	var battle := _new_battle(suite)
	battle.set_reduced_motion(true)
	var hud: BattleHud = battle.hud
	suite.check(_advance(battle, Battle.SIDE_PLAYER), "ERA-UP reduced-motion advance still works")
	suite.check(_banner_visible(battle), "ERA-UP reduced motion still shows the banner text")
	suite.check(hud._era_banner.scale == Vector2.ONE,
		"ERA-UP reduced motion suppresses the scale-in", str(hud._era_banner.scale))
	hud._process(0.3)
	suite.check(hud._era_banner.scale == Vector2.ONE,
		"ERA-UP reduced motion never scales the banner", str(hud._era_banner.scale))
	suite.check(hud._era_banner_icon != null and hud._era_banner_icon.modulate == Color.WHITE,
		"ERA-UP reduced motion suppresses the glow pulse",
		"none" if hud._era_banner_icon == null else str(hud._era_banner_icon.modulate))
	suite.check(_glitter_count(battle) == 0,
		"ERA-UP reduced motion suppresses the glitter burst", str(_glitter_count(battle)))
	battle.free()

	# Effects off: banner text remains, particles do not spawn at all.
	var plain := _new_battle(suite)
	plain.show_effects = false
	suite.check(_advance(plain, Battle.SIDE_PLAYER), "ERA-UP effects-off advance still works")
	suite.check(_banner_visible(plain), "ERA-UP effects-off still shows the banner text")
	suite.check(_glitter_count(plain) == 0,
		"ERA-UP effects-off suppresses the glitter burst", str(_glitter_count(plain)))
	plain.free()
