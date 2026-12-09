extends SceneTree

## Print the fingerprint of the fixed-seed match and exit (REQ-G01).
##
## This is the second process the `sim` suite starts: a fingerprint that only reproduces
## inside the process that recorded it proves much less than one that is identical in a
## fresh interpreter. It is also usable by hand:
##
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/match_fingerprint.gd
##
## It prints one JSON line on stdout and, when given `--out=<absolute path>`, writes the same
## line there as well. The file is what the `sim` suite reads: capturing a child process's
## stdout is not reliable on every platform, and a determinism check that depends on a pipe
## would fail for a reason that has nothing to do with the simulation.

var _started := false


func _process(_delta: float) -> bool:
	if _started:
		return false
	_started = true
	var runner = load("res://tests/fingerprint_scenario.gd").new()
	var result: Dictionary = runner.run(root)
	var line := JSON.stringify({"suite": "fingerprint", "result": result})
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--out="):
			var path := arg.trim_prefix("--out=")
			var file := FileAccess.open(path, FileAccess.WRITE)
			if file != null:
				file.store_string(line + "\n")
				file.close()
	print(line)
	quit(0 if String(result.get("fingerprint", "")) != "" else 1)
	return false

