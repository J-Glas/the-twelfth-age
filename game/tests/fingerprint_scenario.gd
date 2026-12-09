extends RefCounted

## Runs the fixed-seed, fixed-input match the fingerprint is taken from (REQ-G01, REQ-G08).
##
## One implementation is used by both places that need a fingerprint: the `sim` suite, which
## compares two runs in its own process and a third run in a second process, and
## `tests/match_fingerprint.gd`, which is that second process. Two copies of the scenario
## would be two answers to "what was compared", so there is one.
##
## The scenario itself lives in `res://data/golden_match_scenario.json`: it is a match
## definition, and `docs/GOLDEN_MATCH.json` is pinned to the hash of that file.

const SCENARIO_PATH := "res://data/golden_match_scenario.json"
const BATTLE_SCENE := "res://scenes/battle.tscn"

## The committed golden record lives next to the docs, one level above the Godot project,
## because it is project evidence rather than a game asset.
const GOLDEN_PATH := "../docs/GOLDEN_MATCH.json"


func scenario_text() -> String:
	## The hash below pins `docs/GOLDEN_MATCH.json` to this file, so the bytes it is taken from
	## have to be the same on every machine. They were not: this project's checkout uses
	## `core.autocrlf=true`, so a Windows clone materialises the newlines as CRLF while the commit
	## carries LF, and the same scenario hashed to two different digests on two platforms - the
	## fingerprint failed on Windows for a reason that had nothing to do with the match. The
	## scenario is JSON, where the line ending carries no meaning, so it is canonicalised to LF
	## before it is parsed or hashed. `.gitattributes` pins the same two files to `eol=lf` so a
	## checkout cannot produce the other form in the first place.
	return FileAccess.get_file_as_string(SCENARIO_PATH).replace("\r\n", "\n")


func scenario_sha256() -> String:
	return scenario_text().sha256_text()


func load_scenario() -> Dictionary:
	var parsed = JSON.parse_string(scenario_text())
	return parsed if typeof(parsed) == TYPE_DICTIONARY else {}


func golden_path() -> String:
	return ProjectSettings.globalize_path("res://").path_join(GOLDEN_PATH).simplify_path()


func read_golden() -> Dictionary:
	var path := golden_path()
	if not FileAccess.file_exists(path):
		return {}
	var text := FileAccess.get_file_as_string(path)
	var parsed = JSON.parse_string(text)
	return parsed if typeof(parsed) == TYPE_DICTIONARY else {}


func run(tree: Node, overrides: Dictionary = {}) -> Dictionary:
	## Play the scenario on a real battle scene and return its fingerprint together with
	## everything needed to read that number as evidence: which file defined the match, what
	## each scripted action did, and a snapshot of the state the digest was taken from.
	##
	## The fingerprint is a digest of the whole trajectory, not of the final state alone: the
	## state is folded into a running SHA-256 after every step. In this scenario both armies
	## wipe each other out, so a change to damage, attack interval or move speed can leave the
	## closing snapshot identical while the fight it produced was a different fight. Hashing the
	## trace is what makes REQ-G08's "the outcome changed" mean the match and not just its
	## last frame.
	##
	## `overrides` (`steps`) exists so a test can prove the digest actually depends on the
	## trajectory it claims to describe; the recorded golden match always uses the file's own
	## values.
	var scenario := load_scenario()
	var dt := float(scenario.get("step_seconds", 1.0 / 60.0))
	var result := {
		"scenario": SCENARIO_PATH,
		"scenario_sha256": scenario_sha256(),
		"seed": int(scenario.get("seed", 0)),
		"steps": int(overrides.get("steps", scenario.get("steps", 0))),
		"step_seconds": dt,
		"steps_folded": 0,
		"final_state_fingerprint": "",
		"actions": [],
		"outcome": {},
		"fingerprint": "",
		"error": "",
	}
	if scenario.is_empty():
		result["error"] = "scenario did not load: %s" % SCENARIO_PATH
		return result
	if int(result["steps"]) <= 0:
		result["error"] = "scenario has no steps"
		return result

	var by_step := {}
	for entry in scenario.get("actions", []):
		var step := int(entry.get("step", 0))
		if not by_step.has(step):
			by_step[step] = []
		by_step[step].append(entry)

	var scene: PackedScene = load(BATTLE_SCENE)
	if scene == null:
		result["error"] = "battle scene did not load: %s" % BATTLE_SCENE
		return result
	var battle := scene.instantiate() as Battle
	# setup() before add_child, exactly as the sim suite does it: _ready() then sees a built
	# world and does not rebuild it, so the run is the scenario and nothing else.
	battle.setup({
		"seed": int(result["seed"]),
		"no_hud": true,
		"player_ai": false,
		"enemy_ai": false,
	})
	tree.add_child(battle)
	var trace := HashingContext.new()
	trace.start(HashingContext.HASH_SHA256)
	for i in range(int(result["steps"])):
		# The scripted actions come first, exactly as they are applied to the match; their
		# results are folded too, so a purchase that starts succeeding at a different step is
		# a different trajectory even if the state a step later looks alike.
		for entry in by_step.get(i, []):
			var record := _apply(battle, entry)
			result["actions"].append(record)
			trace.update(("action %s\n" % JSON.stringify(record)).to_utf8_buffer())
		trace.update(("step=%d\n%s\n" % [i, "\n".join(battle.state_lines())]).to_utf8_buffer())
		result["steps_folded"] = int(result["steps_folded"]) + 1
		battle.step(dt)
	result["final_state_fingerprint"] = battle.state_fingerprint()
	trace.update(("final\n%s\n" % "\n".join(battle.state_lines())).to_utf8_buffer())
	result["fingerprint"] = trace.finish().hex_encode()
	result["outcome"] = battle.snapshot()
	battle.free()
	return result


func _apply(battle: Battle, entry: Dictionary) -> Dictionary:
	## Every scripted action goes through the same public API the player's buttons use, and
	## its result is recorded whether it succeeded or not. A refused action is part of the
	## match that was hashed: it is written into the golden record rather than quietly
	## treated as a no-op.
	var name := String(entry.get("side", ""))
	var record := {
		"step": int(entry.get("step", 0)),
		"action": String(entry.get("action", "")),
		"side": name,
		"ok": false,
	}
	var side := _side_index(name)
	if side < 0:
		record["error"] = "unknown side: %s" % name
		return record
	match String(record["action"]):
		"train":
			record["unit"] = String(entry.get("unit", ""))
			record["ok"] = battle.train_unit(side, String(record["unit"]))
		"advance_era":
			record["ok"] = battle.advance_era(side)
		"upgrade_base":
			record["ok"] = battle.upgrade_base(side)
		"buy_turret":
			record["ok"] = battle.buy_turret(side)
		_:
			record["error"] = "unknown action: %s" % String(record["action"])
			return record
	record["era_after"] = battle.era_index(side)
	return record


func _side_index(name: String) -> int:
	match name:
		"player":
			return Battle.SIDE_PLAYER
		"enemy":
			return Battle.SIDE_ENEMY
		_:
			return -1
