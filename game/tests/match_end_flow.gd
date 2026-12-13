extends SceneTree

## Exercise the actual HUD callbacks without waiting for wall-clock combat.
const BATTLE := preload("res://scenes/battle.tscn")
const DT := 1.0 / 60.0

var outcomes: Array[String] = []


func _initialize() -> void:
	_run.call_deferred()


func _press(panel: Control, caption: String) -> bool:
	for button: Button in panel.find_children("*", "Button", true, false):
		if button.text == caption and button.is_visible_in_tree() and not button.disabled:
			button.pressed.emit()
			return true
	push_error("Missing or unavailable end action: " + caption)
	quit(1)
	return false


func _run() -> void:
	var battle: Battle = BATTLE.instantiate()
	root.add_child(battle)
	current_scene = battle
	battle.set_process(false)
	battle.match_ended.connect(func(value: String) -> void: outcomes.append(value))
	var limit := float(battle.data.balance["match"]["time_limit_seconds"])
	print("INITIAL ", JSON.stringify(battle.snapshot()))
	for scenario in ["attack", "defend", "timeout_win", "timeout_loss", "timeout_draw"]:
		battle.ai_controlled[Battle.SIDE_PLAYER] = scenario == "attack"
		battle.ai_controlled[Battle.SIDE_ENEMY] = scenario == "defend"
		if scenario.begins_with("timeout"):
			if scenario == "timeout_win":
				battle.base_of(Battle.SIDE_ENEMY).health *= 0.5
			elif scenario == "timeout_loss":
				battle.base_of(Battle.SIDE_PLAYER).health *= 0.5
			battle.match_time = limit - DT
		for tick in range(ceili(limit / DT) + 1):
			battle.step(DT)
			if battle.ended:
				break
		var final := battle.snapshot()
		battle.step(DT)
		var panel := battle.hud._end_panel
		print("END ", JSON.stringify({
			"snapshot": final, "frozen": final == battle.snapshot(), "signals": outcomes,
			"visible": panel.is_visible_in_tree(), "headline": battle.hud._end_label.text,
			"summary": battle.hud._end_summary.text,
		}))
		if scenario == "timeout_draw":
			if not _press(panel, "Main menu"):
				return
			for frame in range(5):
				await process_frame
				if current_scene != null and current_scene.scene_file_path == "res://scenes/main_menu.tscn":
					break
			if current_scene == null:
				push_error("Menu did not load")
				quit(1)
				return
			print("MENU ", current_scene.scene_file_path)
			quit()
			return
		if not _press(panel, "Restart (Play again)"):
			return
		await process_frame
		print("RESET ", JSON.stringify({
			"snapshot": battle.snapshot(), "visible": battle.hud._end_panel.visible,
		}))
