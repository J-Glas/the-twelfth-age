extends SceneTree

## Headless layout dump (REQ-L05 evidence).
##
## The renderer is not available to an automated run - every Godot run here is `--headless`,
## and headless never touches it - so the interface has no picture of its own. What it does
## have is a real layout: container sizes, anchors and offsets computed by the engine from the
## same code that ships. This script prints that layout as JSON, and
## `pipelines/phase05_ui_layout.py` draws it.
##
## It measures, it does not judge: a box here is where a control actually ended up, not where
## the script hoped it would.
##
## Usage:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##     --script res://tests/ui_layout_dump.gd -- --out=<absolute path>

func _initialize() -> void:
	_run()


func _run() -> void:
	await process_frame
	var out := ""
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--out="):
			out = argument.substr(6)

	var report := {}
	report["menu"] = await _dump_menu()
	report["battle"] = await _dump_battle()

	var text := JSON.stringify(report)
	if out == "":
		print(text)
	else:
		var file := FileAccess.open(out, FileAccess.WRITE)
		if file == null:
			printerr("cannot write " + out)
		else:
			file.store_string(text)
			file.close()
			print("written: %s (%d bytes)" % [out, text.length()])
	quit()


func _dump_menu() -> Array:
	var scene: PackedScene = load("res://scenes/main_menu.tscn")
	if scene == null:
		return []
	var menu := scene.instantiate()
	root.add_child(menu)
	await process_frame
	await process_frame
	var rows := _walk(menu, 0)
	menu.free()
	return rows


func _dump_battle() -> Array:
	var scene: PackedScene = load("res://scenes/battle.tscn")
	if scene == null:
		return []
	var battle := scene.instantiate() as Battle
	if battle == null:
		return []
	battle.setup({"seed": 11, "no_hud": false})
	root.add_child(battle)
	await process_frame
	await process_frame
	battle.toggle_pause()
	await process_frame
	var rows := _walk(battle.hud, 0)
	battle.free()
	return rows


func _walk(node: Node, depth: int) -> Array:
	var rows: Array = []
	if node is Control:
		var control := node as Control
		var rect := control.get_global_rect()
		var text := ""
		if control is Label:
			text = (control as Label).text
		elif control is Button:
			text = (control as Button).text
		rows.append({
			"name": String(control.name),
			"class": control.get_class(),
			"depth": depth,
			"x": rect.position.x,
			"y": rect.position.y,
			"w": rect.size.x,
			"h": rect.size.y,
			"visible": control.visible,
			"text": text,
		})
	if depth > 4:
		return rows
	for child in node.get_children():
		rows.append_array(_walk(child, depth + 1))
	return rows
