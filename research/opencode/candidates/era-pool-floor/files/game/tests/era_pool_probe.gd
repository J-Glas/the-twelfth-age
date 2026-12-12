extends SceneTree

## Era-advance base reinforcement probe: does the advance discard purchases?
##
## Run (unpatched and patched trees, no arguments needed):
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/era_pool_probe.gd
##
## The scenario is the honest minimal case for the reported finding: one side,
## no fighting, a wallet that can afford anything. The probe walks the side to
## each era, buys `Reinforce base` 2, 3 and 4 times at that era's flat pool,
## then advances one era and records the pool and health before and after. On
## the unpatched tree the advance overwrites the pool with the next era's flat
## value, so three or more purchases lose pool and health (era 0, three
## upgrades: 2281 -> 2100, a ~230-supply purchase erased). Two purchases stay
## below the next era's flat value and are topped up for free - the rows are
## measured too, because a floor fix must preserve that path exactly. The probe
## asserts nothing: it is a measurement, and the patch that fixes the finding
## is the one that turns the discarded column to zero while leaving the
## two-upgrade rows unchanged.

var _started := false


func _process(_delta: float) -> bool:
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	var rows: Array = []
	for start_era in range(4):
		for upgrades in [2, 3, 4]:
			rows.append(_probe_row(start_era, upgrades))
	var discarded_rows: int = 0
	var total_discarded: float = 0.0
	for row in rows:
		if float(row["discarded"]) > 0.0:
			discarded_rows += 1
			total_discarded += float(row["discarded"])
	print(JSON.stringify({
		"what": "era-advance base reinforcement: pool and health before and "
			+ "after an advance that follows 2/3/4 `Reinforce base` purchases, "
			+ "per starting era, no fighting",
		"rows": rows,
		"rows_with_discard": discarded_rows,
		"total_pool_discarded": total_discarded,
	}))
	quit(0)


func _probe_row(start_era: int, upgrades: int) -> Dictionary:
	var scene: PackedScene = load("res://scenes/battle.tscn")
	var node := scene.instantiate()
	var battle := node as Battle
	battle.setup({"seed": 1, "no_hud": true, "player_ai": false,
		"enemy_ai": false})
	root.add_child(battle)
	battle.economy[Battle.SIDE_PLAYER]["supplies"] = 50000.0
	battle.economy[Battle.SIDE_PLAYER]["experience"] = 50000.0
	var base := battle.base_of(Battle.SIDE_PLAYER)
	# Walk to the starting era; each advance is affordable by construction.
	while battle.era_index(Battle.SIDE_PLAYER) < start_era:
		if not battle.advance_era(Battle.SIDE_PLAYER):
			battle.free()
			return {"start_era": start_era, "upgrades": upgrades,
				"error": "could not reach the starting era"}
	var flat_at_start: float = float(battle.data.era(start_era).get(
		"base_health", base.max_health))
	var spent: float = 0.0
	for i in range(upgrades):
		var cost: float = battle.base_upgrade_cost(Battle.SIDE_PLAYER)
		if not battle.upgrade_base(Battle.SIDE_PLAYER):
			break
		spent += cost
	var pool_after_upgrades: float = base.max_health
	var health_after_upgrades: float = base.health
	var advanced: bool = battle.advance_era(Battle.SIDE_PLAYER)
	var row := {
		"start_era": start_era,
		"upgrades": upgrades,
		"advanced": advanced,
		"flat_at_start": flat_at_start,
		"next_flat": float(battle.data.era(battle.era_index(
			Battle.SIDE_PLAYER)).get("base_health", pool_after_upgrades)),
		"spent_on_upgrades": spent,
		"pool_after_upgrades": pool_after_upgrades,
		"pool_after_advance": base.max_health,
		"health_after_upgrades": health_after_upgrades,
		"health_after_advance": base.health,
		"discarded": maxf(0.0, pool_after_upgrades - base.max_health),
	}
	battle.free()
	return row
