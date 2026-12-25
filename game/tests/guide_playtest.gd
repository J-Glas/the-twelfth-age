extends "res://tests/test_harness.gd"

## Real functional playtesting for the player-experience scenes (Phase A).
##
## Drives actual Godot scenes (`onboarding.tscn`, `field_guide.tscn`, `practice.tscn`,
## `main_menu.tscn`) through real scene transitions (`change_scene_to_file`), real button
## activations, real `InputEventKey` presses, real `Battle.step()` ticks, language toggles,
## error/invalid-catalog fallbacks, and keyboard-only navigation.
##
## Automated interaction tests verify functional flows deterministically; they do NOT
## constitute human playtesting.
##
## Run headless:
##   $GODOT --headless --path game --script res://tests/guide_playtest.gd

const GuideCatalog := preload("res://scripts/guide/guide_catalog.gd")
const GuideText := preload("res://scripts/guide/guide_text.gd")
const GuideMastery := preload("res://scripts/guide/guide_mastery.gd")
const PostBattleAnalyzer := preload("res://scripts/guide/post_battle_analyzer.gd")
const FieldGuideScript := preload("res://scenes/guide/field_guide.gd")
const OnboardingScript := preload("res://scenes/guide/onboarding.gd")
const PracticeScript := preload("res://scenes/guide/practice.gd")

const MENU_SCENE := "res://scenes/main_menu.tscn"
const ONBOARDING_SCENE := "res://scenes/guide/onboarding.tscn"
const FIELD_GUIDE_SCENE := "res://scenes/guide/field_guide.tscn"
const PRACTICE_SCENE := "res://scenes/guide/practice.tscn"



func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	GuideText.reset()
	GuideText.ensure_loaded()
	GuideText.set_language("en")
	GuideMastery.configure_shared("user://test_guide_mastery_session.json", false)
	await _test_complete_tutorial()
	await _test_skip_every_step()
	await _test_reopen_and_replay_onboarding()
	await _test_practice_objectives_real_flow()
	await _test_practice_abandon_and_fresh_restart()
	await _test_practice_victory_and_defeat()
	await _test_practice_early_and_late_restart()
	await _test_intelligent_coach()
	await _test_repeated_scene_transitions()
	await _test_language_switch_during_navigation()
	await _test_unit_comparison_and_filtering_ui()
	await _test_invalid_and_missing_catalog_entries()
	await _test_keyboard_only_navigation()
	await _test_mastery_system_and_ui()
	await _test_post_battle_analysis()
	await _test_localization_completeness()
	await _test_strategy_accuracy_and_altered_balance()
	# Clean up active scene before quitting.
	if current_scene != null and is_instance_valid(current_scene):
		current_scene.queue_free()
		await process_frame
	GuideText.set_language("en")
	var summary := {
		"suite": "guide_playtest",
		"checks": checks,
		"failures": failures.size(),
		"failed": failures,
		"status": "PASS" if failures.is_empty() else "FAIL",
	}
	print(JSON.stringify(summary))
	quit(0 if failures.is_empty() else 1)




func _key(code: Key, ctrl: bool = false, shift: bool = false) -> InputEventKey:
	var ev := InputEventKey.new()
	ev.keycode = code
	ev.physical_keycode = code
	ev.pressed = true
	ev.echo = false
	ev.ctrl_pressed = ctrl
	ev.shift_pressed = shift
	return ev


func _goto(path: String) -> Node:
	var err: Error = change_scene_to_file(path)
	check(err == OK, "scene transition to %s succeeds" % path, str(err))
	await process_frame
	await process_frame
	return current_scene


func _press(node: Node, child_name: String) -> bool:
	var btn := node.find_child(child_name, true, false) as BaseButton
	if btn == null or btn.disabled:
		return false
	btn.pressed.emit()
	return true


# --- 1. Completing the entire tutorial ------------------------------------------------------

func _test_complete_tutorial() -> void:
	OnboardingScript.return_scene = MENU_SCENE
	OnboardingScript.resume_step = -1
	var ob: Node = await _goto(ONBOARDING_SCENE)
	check(ob != null and ob.get_script() == OnboardingScript, "onboarding loads as current scene")
	var total: int = ob.step_count()
	check(total == 11, "onboarding exposes all 11 steps", str(total))
	for i in range(total - 1):
		check(ob.step == i, "tutorial is at step %d (%s)" % [i, ob.current_id()], str(ob.step))
		# Exercise Tell me more toggle if present.
		var more_btn := ob.find_child("MoreToggle", true, false) as Button
		if more_btn != null:
			more_btn.pressed.emit()
			var more_lbl := ob.find_child("More", true, false) as Control
			check(more_lbl != null and more_lbl.visible, "step %d Tell me more opens" % i)
		# On recruit step, exercise actual card button press + refill + insufficient supplies.
		if ob.current_id() == "recruit":
			var start_sup: float = ob.demo_supplies()
			var cards: Array = _find_all(ob, "VBoxContainer").filter(func(n: Node) -> bool: return n is RosterCard)
			check(not cards.is_empty(), "recruit step builds real RosterCard widgets")
			if not cards.is_empty():
				var first_card: RosterCard = cards[0]
				first_card.button.pressed.emit()
				check(ob.demo_supplies() < start_sup, "clicking RosterCard button debits demo supplies")
				# Drain supplies and verify refusal message appears.
				var guard := 0
				while ob.demo_supplies() >= float(first_card.cost) and guard < 20:
					first_card.button.pressed.emit()
					guard += 1
				first_card.button.pressed.emit()
				var demo_log := ob.find_child("DemoLog", true, false) as Label
				check(demo_log != null and demo_log.text != "", "insufficient demo supplies shows refusal text")
				check(_press(ob, "Refill"), "Refill button is pressable")
				check(is_equal_approx(ob.demo_supplies(), start_sup), "Refill restores starting supplies")
		check(_press(ob, "Next"), "Next button advances from step %d" % i)
		await process_frame
	check(ob.step == total - 1 and ob.current_id() == "ready", "tutorial completes on ready step")
	check(ob.find_child("Practice", true, false) != null, "ready step offers Practice CTA")


# --- 2. Skipping at every tutorial step -----------------------------------------------------

func _test_skip_every_step() -> void:
	var steps: Array = OnboardingScript.step_ids()
	for i in range(steps.size()):
		OnboardingScript.return_scene = MENU_SCENE
		OnboardingScript.resume_step = -1
		var ob: Node = await _goto(ONBOARDING_SCENE)
		ob.go_to(i)
		await process_frame
		check(ob.step == i, "positioned at step %d before skip" % i)
		if i % 2 == 0:
			check(_press(ob, "Skip"), "Skip button works at step %d" % i)
		else:
			ob._unhandled_input(_key(KEY_ESCAPE))
		await process_frame
		await process_frame
		check(current_scene != null and current_scene.scene_file_path == MENU_SCENE,
			"skipping at step %d returns safely to main menu" % i,
			current_scene.scene_file_path if current_scene != null else "null")


# --- 3. Reopening and replaying onboarding --------------------------------------------------

func _test_reopen_and_replay_onboarding() -> void:
	var ob: Node = await _goto(ONBOARDING_SCENE)
	ob.go_to(ob.step_count() - 1)
	await process_frame
	check(_press(ob, "Replay"), "Replay button on final step is pressable")
	await process_frame
	check(ob.step == 0, "Replay returns to step 0", str(ob.step))
	# Navigate to Field Guide from Ready step, then Back to Onboarding -> resumes at Ready step.
	ob.go_to(ob.step_count() - 1)
	await process_frame
	check(_press(ob, "Guide"), "Guide button on ready step opens field guide")
	await process_frame
	await process_frame
	check(current_scene != null and current_scene.scene_file_path == FIELD_GUIDE_SCENE,
		"ready step Guide button transitions to field_guide.tscn")
	check(_press(current_scene, "Back"), "Field Guide Back returns to onboarding")
	await process_frame
	await process_frame
	check(current_scene != null and current_scene.scene_file_path == ONBOARDING_SCENE,
		"returning from field guide lands back on onboarding")
	check(current_scene.step == current_scene.step_count() - 1,
		"returning from field guide resumes on the ready step")
	# Now skip to menu and reopen fresh -> must start at step 0 (resume_step consumed).
	_press(current_scene, "Menu")
	await process_frame
	await process_frame
	check(current_scene != null and current_scene.scene_file_path == MENU_SCENE,
		"Menu button on ready step returns safely to main menu")
	var ob2: Node = await _goto(ONBOARDING_SCENE)
	check(ob2.step == 0, "reopening onboarding after leaving starts fresh at step 0", str(ob2.step))


# --- 4. Completing guided practice objectives -----------------------------------------------

func _test_practice_objectives_real_flow() -> void:
	var ob: Node = await _goto(ONBOARDING_SCENE)
	ob.go_to(ob.step_count() - 1)
	await process_frame
	check(_press(ob, "Practice"), "Practice button launches guided practice")
	await process_frame
	await process_frame
	var pr: Node = current_scene
	check(pr != null and pr.scene_file_path == PRACTICE_SCENE, "transitioned to practice.tscn")
	var battle: Node = pr.battle
	var side: int = int(battle.SIDE_PLAYER)
	# Step real battle time so passive supplies accumulate, train a melee unit, then ranged.
	for _t in range(40):
		battle.step(0.05)
	var roster0: Array = GameData.shared().roster(0)
	var melee_id := ""
	var ranged_id := ""
	for uid in roster0:
		var role: String = GameData.shared().unit_role(String(uid))
		if role == "melee" and melee_id == "":
			melee_id = String(uid)
		elif role == "ranged" and ranged_id == "":
			ranged_id = String(uid)
	battle.economy[side]["supplies"] = 5000.0
	check(battle.train_unit(side, melee_id), "trained melee unit in practice")
	pr._process(1.0)
	check(pr.done.has("train") and not pr.done.has("ranged"), "melee ticks train but not ranged")
	check(battle.train_unit(side, ranged_id), "trained ranged unit in practice")
	pr._process(1.0)
	check(pr.done.has("ranged"), "ranged unit ticks ranged goal")
	# Step real combat until units clash and earn experience naturally.
	var steps := 0
	while float(battle.experience(side)) <= 0.0 and steps < 600:
		battle.step(0.05)
		steps += 1
	pr._process(1.0)
	check(pr.done.has("experience"), "real combat earns experience and ticks experience goal",
		"xp=%.1f after %d steps" % [float(battle.experience(side)), steps])
	battle.economy[side]["supplies"] = 5000.0
	check(battle.buy_turret(side), "built turret in practice")
	check(battle.upgrade_base(side), "reinforced base in practice")
	pr._process(1.0)
	check(pr.done.has("turret") and pr.done.has("reinforce"), "turret and reinforce goals ticked")
	battle.economy[side]["experience"] = 100000.0
	check(battle.advance_era(side), "advanced era in practice")
	pr._process(1.0)
	check(pr.done.has("advance"), "advance goal ticked")
	check(pr.done.size() == pr.goals.size(), "all 6 guided practice objectives completed")
	# Safely return to main menu via End button.
	check(_press(pr, "End"), "End practice button is pressable")
	await process_frame
	await process_frame
	check(current_scene != null and current_scene.scene_file_path == MENU_SCENE,
		"End practice returns safely to main menu")


# --- 5. Failed or abandoned practice attempts -----------------------------------------------

func _test_practice_abandon_and_fresh_restart() -> void:
	var pr: Node = await _goto(PRACTICE_SCENE)
	var battle: Node = pr.battle
	var side: int = int(battle.SIDE_PLAYER)
	battle.economy[side]["supplies"] = 500.0
	var melee_id := ""
	for uid in GameData.shared().roster(0):
		if GameData.shared().unit_role(String(uid)) == "melee":
			melee_id = String(uid)
			break
	battle.train_unit(side, melee_id)
	pr._process(1.0)
	check(pr.done.size() == 1, "partial progress (1 goal) before abandoning", str(pr.done.keys()))
	check(_press(pr, "End"), "abandoned practice via End button")
	await process_frame
	await process_frame
	check(current_scene != null and current_scene.scene_file_path == MENU_SCENE,
		"abandoning practice returns to main menu")
	var pr2: Node = await _goto(PRACTICE_SCENE)
	check(pr2.done.is_empty(), "new practice session after abandon starts with 0 completed goals")


# --- 6. Victory and defeat during guided practice -------------------------------------------

func _test_practice_victory_and_defeat() -> void:
	# Victory case
	var pr: Node = await _goto(PRACTICE_SCENE)
	var battle: Node = pr.battle
	var enemy_side: int = int(battle.SIDE_ENEMY)
	var player_side: int = int(battle.SIDE_PLAYER)
	battle.bases[enemy_side]["health"] = 0.0
	battle.step(0.05)
	await process_frame
	check(pr.hint_text() == GuideText.t("pr.result.victory"),
		"coach displays victory message when enemy base falls", pr.hint_text())
	pr._process(1.0)
	check(is_instance_valid(pr), "coach remains stable after victory")
	# Defeat case
	var pr2: Node = await _goto(PRACTICE_SCENE)
	var battle2: Node = pr2.battle
	battle2.bases[player_side]["health"] = 0.0
	battle2.step(0.05)
	await process_frame
	check(pr2.hint_text() == GuideText.t("pr.result.defeat"),
		"coach displays defeat message when player base falls", pr2.hint_text())
	check(_press(pr2, "End"), "End button still works after defeat")
	await process_frame
	await process_frame
	check(current_scene != null and current_scene.scene_file_path == MENU_SCENE,
		"returning to main menu after defeat succeeds")


# --- 7. Restarting guided practice (early and late) -----------------------------------------

func _test_practice_early_and_late_restart() -> void:
	var pr: Node = await _goto(PRACTICE_SCENE)
	var battle: Node = pr.battle
	var side: int = int(battle.SIDE_PLAYER)
	# Early restart: train unit at t=0.4s (< 1.0s), then restart!
	battle.step(0.4)
	battle.economy[side]["supplies"] = 500.0
	battle.train_unit(side, String(GameData.shared().roster(0)[0]))
	pr._process(1.0)
	check(pr.done.has("train"), "goal completed at t=0.4s before early restart")
	battle.restart()
	pr._process(1.0)
	check(pr.done.is_empty(), "early restart (t < 1.0s) resets coach progress", str(pr.done.keys()))
	# Late restart after defeat
	battle.step(5.0)
	battle.bases[side]["health"] = 0.0
	battle.step(0.05)
	await process_frame
	check(pr.hint_text() == GuideText.t("pr.result.defeat"), "defeat shown before late restart")
	battle.restart()
	pr._process(1.0)
	check(pr.done.is_empty() and pr.hint_text() != GuideText.t("pr.result.defeat"),
		"late restart after defeat clears result and resets coach")


# --- 7b. Intelligent coach (Phase B) --------------------------------------------------------

func _test_intelligent_coach() -> void:
	var pr: Node = await _goto(PRACTICE_SCENE)
	var battle: Node = pr.battle
	var side: int = int(battle.SIDE_PLAYER)
	var enemy_side: int = int(battle.SIDE_ENEMY)
	# 1. Progressive tier-2 hint after 15s of unpaused time on the same goal (train a melee first so not idle)
	var initial_key: String = pr.coach.active_advice_key
	check(initial_key == "pr.hint.train", "coach starts with tier-1 train hint", initial_key)
	battle.economy[side]["supplies"] = 200.0
	var melee_id := ""
	for uid in GameData.shared().roster(0):
		if GameData.shared().unit_role(String(uid)) == "melee":
			melee_id = String(uid)
			break
	battle.train_unit(side, melee_id)
	pr._process(1.0)
	check(pr.coach.active_advice_key == "pr.hint.ranged", "advances to tier-1 ranged hint after melee trained",
		pr.coach.active_advice_key)
	battle.paused = true
	battle.match_time = 20.0
	pr._process(1.0)
	check(pr.coach.active_advice_key == "pr.hint.ranged", "paused battle does not advance progressive hint timer")
	battle.paused = false
	battle.match_time = 36.0
	pr._process(1.0)
	check(pr.coach.active_advice_key == "pr.hint2.ranged", "stuck 15s+ upgrades to progressive tier-2 hint",
		pr.coach.active_advice_key)
	# 2. Refusal explanation reacts to battle.refused signal
	battle.refused.emit(side, "Not enough supplies")
	check(pr.coach.active_advice_key == "pr.refusal.supplies", "refused signal shows supplies refusal explanation",
		pr.coach.active_advice_key)
	# 3. Mistake detection: supply cap near full
	pr.restart_practice()
	battle.economy[side]["supplies"] = float(pr.facts.get("supply_cap", 1000.0))
	battle.match_time = 2.0
	pr._process(1.0)
	check(pr.coach.active_advice_key == "pr.mistake.supply_cap", "detects supply-cap hoarding mistake",
		pr.coach.active_advice_key)
	# 4. Anti-repetition cooldown: does not re-trigger immediately after expiry
	battle.match_time = 13.0
	pr._process(1.0)
	check(pr.coach.active_advice_key != "pr.mistake.supply_cap", "supply_cap tip expires and respects cooldown",
		pr.coach.active_advice_key)
	# 5. Mistake detection: unprotected ranged units under enemy pressure
	pr.restart_practice()
	battle.economy[side]["supplies"] = 300.0
	var ranged_id := ""
	for uid in GameData.shared().roster(0):
		if GameData.shared().unit_role(String(uid)) == "ranged":
			ranged_id = String(uid)
			break
	battle.train_unit(side, ranged_id)
	battle.economy[enemy_side]["supplies"] = 300.0
	battle.train_unit(enemy_side, String(GameData.shared().roster(0)[0]))
	# The detector looks at bodies on the field, so the queue is drained: an archer still in
	# the build queue is not an archer standing unprotected.
	battle.complete_builds(side)
	battle.complete_builds(enemy_side)
	battle.match_time = 2.0
	pr._process(1.0)
	check(pr.coach.active_advice_key == "pr.mistake.unprotected_ranged",
		"detects unprotected ranged units mistake", pr.coach.active_advice_key)
	# 6. Low base urgent recovery hint
	pr.restart_practice()
	var pbase = battle.base_of(side)
	pbase.health = pbase.max_health * 0.35
	battle.match_time = 3.0
	pr._process(1.0)
	check(pr.coach.active_advice_key == "pr.mistake.low_base", "low base HP triggers recovery tip",
		pr.coach.active_advice_key)
	# 7. Early match end with missed goals shows recovery banner
	pbase.health = 0.0
	battle.step(0.05)
	await process_frame
	check(pr.recovery_text() != "", "early defeat with missed goals displays recovery banner")
	# 8. Optional dismissal and restore via button / F1, never taking focus
	check(_press(pr, "Dismiss"), "Dismiss button is pressable")
	check(pr.dismissed and pr.find_child("Restore", true, false) != null, "dismissed coach collapses to restore chip")
	check(_press(pr, "Restore"), "Restore chip brings coach back")
	check(not pr.dismissed and pr.find_child("ProgressBar", true, false) != null, "restored coach shows progress bar")
	var focusable_btns := 0
	for b in _find_all(pr.get_node("Coach"), "BaseButton"):
		if (b as Control).focus_mode != Control.FOCUS_NONE:
			focusable_btns += 1
	check(focusable_btns == 0, "all intelligent coach buttons remain FOCUS_NONE")
	# 9. Restart button resets battle and coach
	check(_press(pr, "Restart"), "coach Restart button restarts practice cleanly")
	check(pr.done.is_empty() and pr.coach.result == "", "coach Restart clears goals and result")


# --- 8. Repeated scene transitions ----------------------------------------------------------

func _test_repeated_scene_transitions() -> void:
	await _goto(MENU_SCENE)
	var baseline := int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))
	var route := [ONBOARDING_SCENE, FIELD_GUIDE_SCENE, PRACTICE_SCENE, MENU_SCENE]
	for round_i in range(3):
		for path in route:
			var sc: Node = await _goto(path)
			check(sc != null and sc.scene_file_path == path,
				"round %d transition landed on %s" % [round_i + 1, path.get_file()])
	await process_frame
	var after := int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))
	check(after <= baseline + 5, "repeated full-scene transitions do not leak nodes",
		"%d -> %d" % [baseline, after])


# --- 9. Switching languages during navigation -----------------------------------------------

func _test_language_switch_during_navigation() -> void:
	GuideText.set_language("en")
	# Onboarding: toggle language mid-step with More expanded
	var ob: Node = await _goto(ONBOARDING_SCENE)
	ob.go_to(3)
	await process_frame
	var more_btn := ob.find_child("MoreToggle", true, false) as Button
	if more_btn != null:
		more_btn.pressed.emit()
	check(_press(ob, "Language"), "onboarding Language toggle works")
	await process_frame
	check(GuideText.language == "de" and ob.step == 3, "onboarding stays on step 3 in DE")
	var more_after := ob.find_child("More", true, false) as Control
	check(more_after != null and more_after.visible, "onboarding preserves expanded More across language switch")
	# Field guide: toggle language on each tab, preserving state
	var fg: Node = await _goto(FIELD_GUIDE_SCENE)
	fg.state["era_filter"] = 2
	fg.state["unit"] = "arcane_paladin"
	fg.state["compare"] = "arcane_automaton"
	fg.show_tab("units")
	await process_frame
	check(_press(fg, "Language"), "field guide Language toggle DE->EN works")
	await process_frame
	check(GuideText.language == "en" and String(fg.state["unit"]) == "arcane_paladin"
		and String(fg.state["compare"]) == "arcane_automaton" and int(fg.state["era_filter"]) == 2,
		"field guide preserves unit, compare, and era filter across language switch")
	# Verify no unresolved {placeholder} in rendered labels across all tabs in both languages
	for lang in ["en", "de"]:
		GuideText.set_language(lang)
		fg._build_frame()
		await process_frame
		for tab in ["units", "eras", "strategy", "glossary"]:
			fg.show_tab(tab)
			await process_frame
			var bad_labels: Array = []
			for lbl in _find_all(fg, "Label"):
				var txt: String = (lbl as Label).text
				if txt.contains("{") and txt.contains("}"):
					bad_labels.append(txt)
			check(bad_labels.is_empty(), "no raw placeholders in %s/%s" % [lang, tab], str(bad_labels))
	GuideText.set_language("en")


# --- 10. Unit comparison and filtering via real UI widgets ----------------------------------

func _test_unit_comparison_and_filtering_ui() -> void:
	var fg: Node = await _goto(FIELD_GUIDE_SCENE)
	fg.show_tab("units")
	await process_frame
	# Filter by search text
	var search := fg.find_child("Search", true, false) as LineEdit
	check(search != null, "Units page has Search LineEdit")
	search.text = "archer"
	search.text_changed.emit("archer")
	await process_frame
	var list_node: Node = fg.find_child("List", true, false)
	check(list_node != null and list_node.get_child_count() == 1,
		"searching 'archer' narrows unit list to 1", str(list_node.get_child_count() if list_node else -1))
	# Search nonexistent -> shows Empty message
	search.text = "zzzz_no_such_unit"
	search.text_changed.emit(search.text)
	await process_frame
	check(fg.find_child("Empty", true, false) != null, "empty search shows empty-state label")
	# Clear search, select Era filter via OptionButton
	search.text = ""
	search.text_changed.emit("")
	var era_opt := fg.find_child("EraFilter", true, false) as OptionButton
	check(era_opt != null and era_opt.item_count >= 4, "EraFilter has All + 3 eras")
	era_opt.select(1)
	era_opt.item_selected.emit(1)
	await process_frame
	var stone_count: int = fg.catalog.query(0).size()
	check(fg.find_child("List", true, false).get_child_count() == stone_count,
		"EraFilter OptionButton narrows to Stone Age units")
	# Reset Era filter, toggle Sort + Order button
	era_opt.select(0)
	era_opt.item_selected.emit(0)
	var sort_opt := fg.find_child("Sort", true, false) as OptionButton
	sort_opt.select(2)
	sort_opt.item_selected.emit(2)
	check(_press(fg, "Order"), "Order toggle button flips sort direction")
	await process_frame
	# Pick a comparison target via ComparePicker OptionButton
	var picker := fg.find_child("ComparePicker", true, false) as OptionButton
	check(picker != null and picker.item_count >= 2, "ComparePicker lists other units")
	picker.select(1)
	picker.item_selected.emit(1)
	await process_frame
	check(fg.find_child("CompareTable", true, false) != null, "selecting from ComparePicker renders CompareTable")
	# Jump from Eras tab to a unit via its Open_<id> button and verify filters clear
	fg.state["role_filter"] = "siege"
	fg.show_tab("eras")
	await process_frame
	var open_btn := fg.find_child("Open_mythic_hoplite", true, false) as Button
	check(open_btn != null, "Era 0 renders clickable Open_mythic_hoplite unit card")
	if open_btn != null:
		open_btn.pressed.emit()
		await process_frame
		check(String(fg.state["tab"]) == "units" and String(fg.state["unit"]) == "mythic_hoplite"
			and String(fg.state["role_filter"]) == "",
			"clicking era unit card switches to Units tab, selects unit, and clears filters")


# --- 11. Invalid or missing catalog entries -------------------------------------------------

func _test_invalid_and_missing_catalog_entries() -> void:
	var cat := GuideCatalog.create()
	check(cat.unit("does_not_exist").is_empty(), "unknown unit returns empty dict")
	check(cat.compare("mythic_hoplite", "does_not_exist").is_empty(), "compare with unknown unit returns empty")
	check(cat.traits("does_not_exist")["strengths"].is_empty(), "traits for unknown unit returns empty strengths")
	check(cat.situations("does_not_exist").is_empty(), "situations for unknown unit returns empty")
	check(cat.era(999).is_empty() and cat.era(-5).is_empty(), "out-of-range era returns empty dict")
	check(cat.portrait("does_not_exist") == null, "missing portrait returns null")
	# Open Field Guide with invalid pending state -> must fall back gracefully, never blank!
	FieldGuideScript.pending = {
		"tab": "nonexistent_tab",
		"unit": "nonexistent_unit",
		"compare": "nonexistent_other",
		"era": 999,
		"lesson": "nonexistent_lesson",
	}
	var fg: Node = await _goto(FIELD_GUIDE_SCENE)
	check(fg.current_page() != null, "invalid pending tab falls back to a valid page",
		str(fg.state.get("tab", "")))
	check(fg.find_child("UnitName", true, false) != null,
		"invalid pending unit falls back to first valid unit instead of blank detail")
	check(fg.find_child("CompareTable", true, false) == null,
		"invalid pending compare does not render broken table")
	fg.show_tab("eras")
	await process_frame
	check(fg.find_child("EraName", true, false) != null, "out-of-range pending era clamps safely")
	fg.show_tab("strategy")
	await process_frame
	check(fg.find_child("LessonTitle", true, false) != null, "invalid pending lesson falls back safely")


# --- 12. Keyboard-only navigation -----------------------------------------------------------

func _test_keyboard_only_navigation() -> void:
	# Field Guide keyboard-only flow
	FieldGuideScript.return_scene = MENU_SCENE
	var fg: Node = await _goto(FIELD_GUIDE_SCENE)
	var visited_tabs: Array = [String(fg.state["tab"])]
	for _i in range(4):
		fg._input(_key(KEY_PAGEDOWN))
		await process_frame
		visited_tabs.append(String(fg.state["tab"]))
		var focus := root.get_viewport().gui_get_focus_owner()
		check(focus != null and focus.is_visible_in_tree(),
			"keyboard PageDown onto %s maintains visible focus" % String(fg.state["tab"]))
	check(visited_tabs.has("units") and visited_tabs.has("eras")
		and visited_tabs.has("strategy") and visited_tabs.has("glossary"),
		"keyboard PageDown cycles through all field guide tabs")
	fg._unhandled_input(_key(KEY_ESCAPE))
	await process_frame
	await process_frame
	check(current_scene != null and current_scene.scene_file_path == MENU_SCENE,
		"keyboard Escape exits field guide to main menu")
	# Onboarding keyboard-only flow
	OnboardingScript.return_scene = MENU_SCENE
	var ob: Node = await _goto(ONBOARDING_SCENE)
	for _i in range(3):
		ob._unhandled_input(_key(KEY_PAGEDOWN))
		await process_frame
	check(ob.step == 3, "keyboard PageDown advances onboarding 3 steps", str(ob.step))
	ob._unhandled_input(_key(KEY_PAGEUP))
	await process_frame
	check(ob.step == 2, "keyboard PageUp steps back to recruit step", str(ob.step))
	var sup_before: float = ob.demo_supplies()
	ob._unhandled_input(_key(KEY_1))
	check(ob.demo_supplies() < sup_before, "keyboard key 1 trains unit in onboarding recruit demo")
	ob._unhandled_input(_key(KEY_ESCAPE))
	await process_frame
	await process_frame
	check(current_scene != null and current_scene.scene_file_path == MENU_SCENE,
		"keyboard Escape exits onboarding to main menu")
	# Practice keyboard-only F1 toggle never steals focus
	var pr: Node = await _goto(PRACTICE_SCENE)
	pr._unhandled_input(_key(KEY_F1))
	await process_frame
	check(pr.collapsed, "keyboard F1 collapses practice coach")
	pr._unhandled_input(_key(KEY_F1))
	await process_frame
	check(not pr.collapsed, "keyboard F1 expands practice coach")
	var focus_pr := root.get_viewport().gui_get_focus_owner()
	var coach_node := pr.get_node_or_null("Coach")
	check(focus_pr == null or coach_node == null or not coach_node.is_ancestor_of(focus_pr),
		"practice coach never holds keyboard focus")


func _test_mastery_system_and_ui() -> void:
	## Phase C: educational mastery model (defaults, persistence, invalid files, v1->v2 migration,
	## reset, milestones, recommendations) and real Mastery UI scene interaction.
	var tmp_path := "user://test_guide_mastery_phase_c.json"
	if FileAccess.file_exists(tmp_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(tmp_path))

	# 1. Safe defaults on missing file
	var m := GuideMastery.create(tmp_path, true)
	check(m.last_error == "", "missing mastery file loads safe defaults without error")
	check(not bool(m.state["onboarding_completed"]), "default onboarding_completed is false")
	check(int(m.state["schema_version"]) == GuideMastery.SCHEMA_VERSION,
		"default schema_version matches current version")

	# 2. Recording, milestones, replayable goals, and save/reload round-trip
	m.record_onboarding_completed()
	m.record_practice_goal("train")
	m.record_practice_goal("train")
	m.record_practice_goal("ranged")
	m.record_practice_goal("experience")
	m.record_lesson_read("economy")
	m.record_lesson_read("timing")
	m.record_lesson_read("attack_defend")
	m.record_lesson_read("turrets")
	m.record_unit_compared()
	for era_i in range(5):
		m.record_era_studied(era_i)
	check(m.goal_count("train") == 2, "replayable goal increments count")
	var reloaded := GuideMastery.create(tmp_path, true)
	check(bool(reloaded.state["onboarding_completed"]), "saved onboarding_completed persists across reload")
	check(reloaded.goal_count("train") == 2, "saved goal count persists across reload")
	var sum: Dictionary = reloaded.summary(6, 8, 5)
	check(int(sum["milestones_done"]) == 5,
		"5 of 6 milestones complete before all 6 practice goals finished")
	var recs: Array = reloaded.recommended_lessons(
		["economy", "timing", "attack_defend", "turrets", "advance", "reinforce", "stats", "mistakes"], 3)
	check(recs.size() == 3 and String(recs[0]["lesson"]) == "turrets",
		"recommended lessons prioritize uncompleted practice goals")

	# 3. Corrupt / invalid JSON file recovery
	var f_bad := FileAccess.open(tmp_path, FileAccess.WRITE)
	f_bad.store_string("{not valid json")
	f_bad.close()
	var m_bad := GuideMastery.create(tmp_path, true)
	check(m_bad.last_error != "", "corrupt mastery file records an error")
	check(not bool(m_bad.state["onboarding_completed"]), "corrupt mastery file falls back to safe defaults")

	# 4. Empty file and non-object JSON recovery
	var f_empty := FileAccess.open(tmp_path, FileAccess.WRITE)
	f_empty.store_string("   ")
	f_empty.close()
	var m_empty := GuideMastery.create(tmp_path, true)
	check(m_empty.last_error != "" and int(m_empty.state["units_compared"]) == 0,
		"empty mastery file falls back to safe defaults")

	var f_arr := FileAccess.open(tmp_path, FileAccess.WRITE)
	f_arr.store_string("[1, 2, 3]")
	f_arr.close()
	var m_arr := GuideMastery.create(tmp_path, true)
	check(m_arr.last_error != "" and int(m_arr.state["units_compared"]) == 0,
		"non-object mastery JSON falls back to safe defaults")

	var f_large := FileAccess.open(tmp_path, FileAccess.WRITE)
	f_large.store_string(JSON.stringify({"schema_version": 2, "units_compared": 9}))
	f_large.store_string(" ".repeat(GuideMastery.MAX_PROFILE_BYTES))
	f_large.close()
	var m_large := GuideMastery.create(tmp_path, true)
	check(m_large.last_error == "mastery file exceeds size limit"
		and int(m_large.state["units_compared"]) == 0,
		"oversized mastery file falls back to safe defaults without parsing")

	# 5. Schema v1 -> v2 migration
	var v1 := {
		"schema_version": 1,
		"onboarding_completed": true,
		"onboarding_replays": 2,
		"practice_runs": 1,
		"goals": ["train", "ranged"],
		"lessons_read": ["economy"],
		"eras_studied": [0, 1],
		"units_compared": 3,
		"glossary_visited": true,
	}
	var f_v1 := FileAccess.open(tmp_path, FileAccess.WRITE)
	f_v1.store_string(JSON.stringify(v1))
	f_v1.close()
	var m_v1 := GuideMastery.create(tmp_path, true)
	check(m_v1.last_error == "", "schema v1 migrates cleanly without error")
	check(int(m_v1.state["schema_version"]) == 2, "migrated schema_version is 2")
	check(m_v1.goal_completed("train") and m_v1.goal_completed("ranged"),
		"schema v1 flat goals migrate into v2 practice_goals counts")
	check(int(m_v1.state["units_compared"]) == 3 and bool(m_v1.state["glossary_visited"]),
		"schema v1 preserves comparison and glossary fields")

	# 6. Unsupported future schema version fallback
	var f_future := FileAccess.open(tmp_path, FileAccess.WRITE)
	f_future.store_string(JSON.stringify({"schema_version": 99, "units_compared": 10}))
	f_future.close()
	var m_future := GuideMastery.create(tmp_path, true)
	check(m_future.last_error != "" and int(m_future.state["units_compared"]) == 0,
		"unsupported future schema version falls back safely")

	# 7. Reset behavior
	m_v1.reset_progress()
	check(not bool(m_v1.state["onboarding_completed"]) and m_v1.goal_count("train") == 0,
		"reset_progress clears mastery data")

	# 8. Real Mastery UI page interaction in FieldGuide
	GuideMastery.configure_shared(tmp_path, false)
	GuideMastery.shared().reset_progress()
	GuideMastery.shared().record_onboarding_completed()
	GuideMastery.shared().record_practice_goal("train")
	GuideText.set_language("en")
	FieldGuideScript.pending = {"tab": "mastery"}
	var fg: Node = await _goto(FIELD_GUIDE_SCENE)
	check(String(fg.state["tab"]) == "mastery", "FieldGuide opens directly on mastery tab")
	var page: Node = fg._page
	check(page != null and page.find_child("Overview", true, false) != null,
		"mastery page renders overview progress card")
	check(page != null and page.find_child("Milestones", true, false) != null,
		"mastery page renders milestones card")
	check(page != null and page.find_child("Checklist", true, false) != null,
		"mastery page renders practice checklist card")

	# Two-step reset: click Reset -> Cancel preserves progress
	var reset_btn: Button = page.find_child("ResetProgress", true, false)
	check(reset_btn != null, "mastery page has ResetProgress button")
	reset_btn.pressed.emit()
	await process_frame
	var cancel_btn: Button = page.find_child("CancelReset", true, false)
	check(cancel_btn != null, "clicking ResetProgress reveals CancelReset confirmation")
	cancel_btn.pressed.emit()
	await process_frame
	check(bool(GuideMastery.shared().state["onboarding_completed"]),
		"canceling reset preserves mastery progress")

	# Recommended lesson jump navigates directly to Strategy tab
	var rec_btn: Button = page.find_child("Rec_attack_defend", true, false)
	check(rec_btn != null, "mastery page offers recommended lesson button")
	rec_btn.pressed.emit()
	await process_frame
	check(String(fg.state["tab"]) == "strategy" and String(fg.state["lesson"]) == "attack_defend",
		"clicking recommended lesson opens that lesson in Strategy tab")

	# Switch back to Mastery, switch language to DE, and confirm Reset
	fg.show_tab("mastery")
	await process_frame
	var lang_btn: Button = fg.find_child("Language", true, false)
	lang_btn.pressed.emit()
	await process_frame
	var m_title: Label = fg._page.find_child("MasteryTitle", true, false)
	check(m_title != null and m_title.text == GuideText.t("mastery.title"),
		"mastery page translates cleanly to German")
	var reset2: Button = fg._page.find_child("ResetProgress", true, false)
	reset2.pressed.emit()
	await process_frame
	var confirm_btn: Button = fg._page.find_child("ConfirmReset", true, false)
	check(confirm_btn != null, "clicking ResetProgress reveals ConfirmReset button")
	confirm_btn.pressed.emit()
	await process_frame
	check(not bool(GuideMastery.shared().state["onboarding_completed"]) and GuideMastery.shared().goal_count("train") == 0,
		"confirming reset clears shared mastery progress")

	# Cleanup temporary file and reset shared state
	GuideText.set_language("en")
	GuideMastery.reset_shared()
	if FileAccess.file_exists(tmp_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(tmp_path))


func _test_post_battle_analysis() -> void:
	## Phase D: isolated post-battle analysis (measured vs inferred vs not-measured),
	## invalid snapshot fallback, and live overlay integration from Guided Practice.
	var bad: Dictionary = PostBattleAnalyzer.analyze_snapshot({})
	check(not bool(bad["ok"]) and String(bad["error_key"]) != "",
		"empty battle snapshot returns unavailable analysis cleanly")

	var defeat_snap := {
		"time": 95.0,
		"ended": true,
		"result": "defeat",
		"sides": {
			"player": {
				"era": 0, "era_name": "Stone Age", "supplies": 420.0, "experience": 45.0,
				"units": 0, "turrets": 0, "trained": 6, "kills": 2, "lost": 6,
				"base_health": 0, "base_max_health": 1200,
			},
			"enemy": {
				"era": 1, "era_name": "Classical Age", "supplies": 110.0, "experience": 180.0,
				"units": 4, "turrets": 1, "trained": 9, "kills": 6, "lost": 2,
				"base_health": 980, "base_max_health": 1800,
			},
		},
	}
	var rep: Dictionary = PostBattleAnalyzer.analyze_snapshot(defeat_snap, {
		"mistake_counts": {"unprotected_ranged": 2, "supply_cap": 1},
	})
	check(bool(rep["ok"]), "defeat snapshot produces valid analysis")
	check(int(rep["measured"]["player"]["trained"]) == 6 and int(rep["measured"]["enemy"]["era"]) == 1,
		"measured facts match Battle.snapshot() exactly")
	var inf_ids: Array = []
	for item in rep["inferred"]:
		inf_ids.append(String(item["id"]))
	check(inf_ids.has("era_behind"), "inferred insights flag era deficit")
	check(inf_ids.has("unspent_supplies"), "inferred insights flag unspent supply reserve")
	check(inf_ids.has("unfavorable_trades"), "inferred insights flag unfavorable unit trades")
	check(inf_ids.has("no_turrets"), "inferred insights note zero standing turrets")
	check(inf_ids.has("coach_ranged") and inf_ids.has("coach_cap"),
		"inferred insights incorporate observed practice coach signals")
	check((rep["not_measured"] as Array).size() >= 4,
		"analysis explicitly discloses telemetry boundaries")
	check(not (rep["recommended_lessons"] as Array).is_empty(),
		"analysis links inferred takeaways to Field Guide lessons")

	# Real scene integration: end a practice battle, open PostBattleAnalysis overlay, switch DE, open lesson
	GuideText.set_language("en")
	var pr: Node = await _goto(PRACTICE_SCENE)
	var b: Node = pr.battle
	b.bases[b.SIDE_PLAYER].health = 0.0
	b.step(0.1)
	await process_frame
	var open_btn: Button = pr._layer.find_child("OpenAnalysis", true, false)
	check(open_btn != null, "ended practice match exposes OpenAnalysis button")
	open_btn.pressed.emit()
	await process_frame
	var overlay: Control = pr._layer.find_child("PostBattleAnalysis", true, false)
	check(overlay != null, "clicking OpenAnalysis opens embedded PostBattleAnalysis overlay")
	check(overlay.find_child("MeasuredCard", true, false) != null, "overlay renders MeasuredCard")
	check(overlay.find_child("InferredCard", true, false) != null, "overlay renders InferredCard")
	check(overlay.find_child("LimitsCard", true, false) != null, "overlay renders LimitsCard")
	var insight_count := 0
	var marked_count := 0
	for row in _find_all(overlay, "HBoxContainer"):
		if not String(row.name).begins_with("Insight_"):
			continue
		insight_count += 1
		var mark := row.get_node_or_null("SeverityMark") as Label
		if mark != null and mark.is_visible_in_tree() \
				and String(mark.text) in ["✓ Good", "! Warning", "i Info"]:
			marked_count += 1
	check(insight_count > 0 and marked_count == insight_count,
		"post-battle insight severity has a symbol as well as a colour",
		"%d of %d marked" % [marked_count, insight_count])
	var lang_btn: Button = overlay.find_child("Language", true, false)
	lang_btn.pressed.emit()
	await process_frame
	var title_lbl: Label = overlay.find_child("AnalysisTitle", true, false)
	check(title_lbl != null and title_lbl.text == GuideText.t("pba.title"),
		"PostBattleAnalysis translates cleanly to German")
	# Click first LessonLink_* button to open embedded FieldGuide on Strategy tab
	var link_btns: Array = _find_all(overlay, "Button").filter(func(n: Node) -> bool:
		return n.name.begins_with("LessonLink_"))
	check(not link_btns.is_empty(), "PostBattleAnalysis provides clickable Field Guide lesson links")
	if not link_btns.is_empty():
		(link_btns[0] as Button).pressed.emit()
		await process_frame
		var embedded_fg: Node = overlay.get_node_or_null("FieldGuide")
		check(embedded_fg != null and String(embedded_fg.state["tab"]) == "strategy",
			"clicking lesson link opens embedded Field Guide on Strategy tab")
	overlay._unhandled_input(_key(KEY_ESCAPE))
	await process_frame
	GuideText.set_language("en")


func _test_localization_completeness() -> void:
	## Phase E: verify full EN/DE localization coverage for units, eras, turrets, blurbs,
	## and German search in FieldGuide without touching authoritative game data.
	var cat := GuideCatalog.create()
	for id in cat.unit_ids():
		check(GuideText.has_key("unit.%s.name" % id, "en") and GuideText.has_key("unit.%s.name" % id, "de"),
			"unit %s has EN and DE localized name" % id)
		check(GuideText.has_key("unit.%s.blurb" % id, "en") and GuideText.has_key("unit.%s.blurb" % id, "de"),
			"unit %s has EN and DE localized blurb" % id)
	for i in range(cat.era_count()):
		var e: Dictionary = cat.era(i)
		var eid := String(e["id"])
		check(GuideText.has_key("era.%s.name" % eid, "en") and GuideText.has_key("era.%s.name" % eid, "de"),
			"era %s has EN and DE localized name" % eid)
		var t: Dictionary = e.get("turret", {})
		if not t.is_empty():
			var tid := String(t["id"])
			check(GuideText.has_key("turret.%s.name" % tid, "en") and GuideText.has_key("turret.%s.name" % tid, "de"),
				"turret %s has EN and DE localized name" % tid)
	# Unknown IDs fall back safely to data's name
	GuideText.set_language("de")
	check(GuideText.unit_name({"id": "custom_mod_unit", "name": "Mod Unit"}) == "Mod Unit",
		"unknown unit id falls back to data name in German")
	# Real German UI: verify unit name, era name, and German search
	FieldGuideScript.pending = {"tab": "units", "unit": "mythic_hoplite"}
	var fg: Node = await _goto(FIELD_GUIDE_SCENE)
	var u_name: Label = fg._page.find_child("UnitName", true, false)
	check(u_name != null and u_name.text == "Tempelwache",
		"Units page renders German unit name (Tempelwache)")
	var search: LineEdit = fg._page.find_child("Search", true, false)
	search.text = "Tempelwache"
	search.text_changed.emit("Tempelwache")
	await process_frame
	var list_node: Node = fg._page.find_child("List", true, false)
	check(list_node != null and list_node.get_child_count() == 1,
		"German search 'Tempelwache' narrows unit list to 1")
	fg.show_tab("eras")
	await process_frame
	var e_name: Label = fg._page.find_child("EraName", true, false)
	check(e_name != null and e_name.text == "Mythischer Anbruch",
		"Eras page renders German era name (Mythischer Anbruch)")
	GuideText.set_language("en")


func _test_strategy_accuracy_and_altered_balance() -> void:
	## Phase F: audit strategy claims against live Battle simulation, and verify derived
	## catalog stats, traits, comparisons, affordability, and era payback respond to
	## altered-balance fixtures without touching authoritative game/data/.
	var cat := GuideCatalog.create()

	# 1. Audit live Battle behavior against guide strategy claims
	var pr: Node = await _goto(PRACTICE_SCENE)
	var b: Node = pr.battle
	var side := int(b.SIDE_PLAYER)
	var start_sup := float(b.supplies(side))
	b.step(1.0)
	var gained := float(b.supplies(side)) - start_sup
	var expected_rate := float(cat.era(0)["supply_per_second"])
	check(abs(gained - expected_rate) < 0.05,
		"live Battle passive income matches catalog era 0 supply_per_second",
		"gained=%.2f expected=%.2f" % [gained, expected_rate])

	# Verify reinforce-before-advance current observed behavior
	b.economy[side]["supplies"] = 5000.0
	b.economy[side]["experience"] = 5000.0
	var hp_before: float = b.bases[side].max_health
	check(b.upgrade_base(side), "live Battle allows base reinforcement")
	var hp_reinforced: float = b.bases[side].max_health
	check(hp_reinforced > hp_before, "reinforcement raises base max_health")
	var era1_base_hp := float(cat.era(1)["base_health"])
	check(b.advance_era(side), "live Battle allows era advance after reinforcement")
	check(is_equal_approx(b.bases[side].max_health, era1_base_hp),
		"audit confirms current Battle resets base max_health to era 1 base_health on advance " +
		"(flagged as potentially unintended)")

	# 2. Altered-balance fixture test in isolated user:// directory
	var tmp_dir := "user://test_altered_balance_phase_f"
	var abs_dir := ProjectSettings.globalize_path(tmp_dir)
	DirAccess.make_dir_recursive_absolute(abs_dir)
	for fn: String in ["balance.json", "ages.json", "units.json", "structures.json", "palette.json", "visuals.json"]:
		var src: String = "res://data/" + fn
		if FileAccess.file_exists(src):
			var raw := FileAccess.get_file_as_string(src)
			var parsed = JSON.parse_string(raw)
			if fn == "units.json" and typeof(parsed) == TYPE_DICTIONARY:
				for u in parsed["units"]:
					if String(u["id"]) == "mythic_hoplite":
						u["cost"] = 250
						u["health"] = 600
						u["damage"] = 40
					elif String(u["id"]) == "mythic_sun_archer":
						u["cost"] = 25
						u["damage"] = 2
			elif fn == "ages.json" and typeof(parsed) == TYPE_DICTIONARY:
				for e in parsed["eras"]:
					if String(e["id"]) == "arcane_empire":
						e["advance_experience"] = 900
						e["supply_per_second"] = 40
			var out := FileAccess.open(tmp_dir + "/" + fn, FileAccess.WRITE)
			out.store_string(JSON.stringify(parsed))
			out.close()

	var alt_data := GameData.new()
	alt_data.data_dir = tmp_dir
	check(alt_data.load_all() and alt_data.ok(), "altered-balance fixture loads cleanly into GameData")
	var alt_cat := GuideCatalog.create(alt_data)
	check(alt_cat.ok(), "GuideCatalog builds from altered-balance GameData")

	var alt_melee: Dictionary = alt_cat.unit("mythic_hoplite")
	var alt_ranged: Dictionary = alt_cat.unit("mythic_sun_archer")
	check(is_equal_approx(float(alt_melee["cost"]), 250.0) and is_equal_approx(float(alt_melee["health"]), 600.0),
		"altered-balance catalog reflects mutated cost and health")
	check(is_equal_approx(float(alt_melee["health_per_supply"]), 600.0 / 250.0),
		"altered-balance health_per_supply recalculates dynamically")
	# Comparison winner on cost flips: prehistoric_ranged (25) now beats prehistoric_melee (250)
	var cmp: Array = alt_cat.compare("mythic_hoplite", "mythic_sun_archer")
	var cost_winner := 0
	for row in cmp:
		if String(row["key"]) == "cost":
			cost_winner = int(row["winner"])
	check(cost_winner == 1, "altered-balance comparison flips cost winner to cheaper ranged unit")
	# Traits update: prehistoric_melee is now expensive (limitation on cost, not strength)
	var melee_traits: Dictionary = alt_cat.traits("mythic_hoplite")
	var limit_keys: Array = []
	for item in melee_traits["limits"]:
		limit_keys.append(String(item["key"]))
	check(limit_keys.has("cost"), "altered-balance traits flag mutated expensive melee unit as cost limitation")
	# Affordable counts reflect altered prices
	var aff: Array = alt_cat.affordable(0, 250.0)
	var melee_count := -1
	var ranged_count := -1
	for row in aff:
		if String(row["id"]) == "mythic_hoplite":
			melee_count = int(row["count"])
		elif String(row["id"]) == "mythic_sun_archer":
			ranged_count = int(row["count"])
	check(melee_count == 1 and ranged_count == 10,
		"altered-balance affordability calculator updates unit counts dynamically")
	# The era ladder reads its XP gate and its income straight from the altered data, and it
	# does not invent a gold price for a step the rules charge experience for
	# (docs/factory/BETA_DECISIONS.md).
	var alt_era1: Dictionary = alt_cat.era(1)
	var era0_rate := float(alt_cat.era(0)["supply_per_second"])
	check(is_equal_approx(float(alt_era1["advance_experience"]), 900.0),
		"altered-balance era advance_experience recalculates dynamically",
		str(alt_era1["advance_experience"]))
	check(abs(float(alt_era1["income_gain"]) - (40.0 - era0_rate)) < 0.001,
		"altered-balance era income_gain recalculates dynamically",
		str(alt_era1["income_gain"]))
	check(not alt_era1.has("advance_cost") and not alt_era1.has("payback_seconds"),
		"the era catalog states no gold price for the advance", str(alt_era1.keys()))
	# Live facts cheapest_unit updates
	check(String(alt_cat.facts()["cheapest_unit"]) == String(alt_ranged["name"]),
		"altered-balance facts update cheapest_unit dynamically")

	# Clean up temporary fixture files
	for fn: String in ["balance.json", "ages.json", "units.json", "structures.json", "palette.json", "visuals.json"]:
		var p: String = abs_dir + "/" + fn
		if FileAccess.file_exists(tmp_dir + "/" + fn):
			DirAccess.remove_absolute(p)
	DirAccess.remove_absolute(abs_dir)


func _find_all(root_node: Node, type_name: String) -> Array:
	var found: Array = []
	for child in root_node.get_children():
		if child.is_class(type_name):
			found.append(child)
		found.append_array(_find_all(child, type_name))
	return found
