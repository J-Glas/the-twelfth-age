extends SceneTree

## Headless soak driver (docs/qa/SOAK_TEST.md): plays full default matches back to back
## through the real `Battle._process` frame loop - not through manual `step()` calls - so
## the frame-time counter in `game/scripts/battle.gd` measures real frames and prints the
## `SOAK {...}` / `SOAK-END {...}` lines that `scripts/soak_test.py` parses.
##
## Run:
##   godot --headless --path game --script res://tests/soak.gd -- --soak --seconds=900 --seed=20261209
##
## A finished match restarts on the next frame with a fresh seed, so one run soaks the whole
## wall-clock window across as many complete default matches as fit into it. Exit code 0
## when the window completed and at least one match ended with a result; 1 otherwise.

const DEFAULT_SECONDS := 900.0

var _seed: int = 20261209
var _seconds: float = DEFAULT_SECONDS
var _battle: Battle = null
var _started := false
var _wall := 0.0
var _matches := 0


func _process(delta: float) -> bool:
	if not _started:
		_started = true
		for arg in OS.get_cmdline_user_args():
			if arg.begins_with("--seed="):
				_seed = int(arg.split("=")[1])
			elif arg.begins_with("--seconds="):
				_seconds = float(arg.split("=")[1])
		var packed: PackedScene = load("res://scenes/battle.tscn")
		_battle = packed.instantiate() as Battle
		# setup() before add_child: _ready() then sees a built world and does not rebuild it.
		_battle.setup({"seed": _seed, "no_hud": true, "player_ai": true, "enemy_ai": true})
		root.add_child(_battle)
		return true
	_wall += delta
	if _battle != null and _battle.ended:
		_matches += 1
		_battle.setup({"seed": _seed + _matches, "no_hud": true, "player_ai": true, "enemy_ai": true})
	if _wall >= _seconds:
		var snap := _battle.snapshot() if _battle != null else {}
		var failed: Array = [] if _matches >= 1 else ["no match completed within the soak window"]
		print(JSON.stringify({
			"suite": "soak",
			"status": "PASS" if failed.is_empty() else "FAIL",
			"checks": 1,
			"wall_s": roundf(_wall * 10.0) / 10.0,
			"matches_completed": _matches,
			"result": String(snap.get("result", "")),
			"failed": failed,
		}))
		quit(0 if failed.is_empty() else 1)
		return false
	return true
