extends SceneTree

const BATTLE_SCENE := preload("res://scenes/battle.tscn")
const ORDERS := ["mythic_minotaur", "mythic_sun_archer"]
const DT := 1.0 / 60.0


func _process(_delta: float) -> bool:
	# Wait for the first frame so adding the scene runs Battle._ready().
	var battle := BATTLE_SCENE.instantiate() as Battle
	battle.setup({"seed": 37, "no_hud": true, "player_ai": false, "enemy_ai": true,
		"show_effects": false})
	root.add_child(battle)
	var passed := _play_opening(battle)
	battle.free()
	quit(0 if passed else 1)
	return false


func _play_opening(battle: Battle) -> bool:
	if not battle.data.ok() or battle.ended or battle.match_time != 0.0:
		return false
	for side in Battle.SIDES:
		if not battle.bases.has(side) or not battle.economy.has(side):
			return false
	print("OPENING match_initialized")
	for unit_id in ORDERS:
		if not battle.train_unit(Battle.SIDE_PLAYER, unit_id):
			return false

	var player: Dictionary = battle.economy[Battle.SIDE_PLAYER]
	var trained := false
	var deployed := false
	for _tick in range(int(60.0 / DT)):
		battle.step(DT)
		# Base retaliation also credits damage_dealt. Require a unit hit first.
		if battle.ended or battle.bases[Battle.SIDE_PLAYER].cooldown > 0.0:
			return false
		if not trained and int(player["units_trained"]) == ORDERS.size():
			trained = true
			print("OPENING player_trained")
		if not deployed and not battle.units_of(Battle.SIDE_ENEMY).is_empty():
			deployed = true
			print("OPENING enemy_deployed")
		if trained and deployed and float(player["damage_dealt"]) > 0.0:
			print("OPENING player_hit")
			print("time=%f player_damage=%f" % [battle.match_time, player["damage_dealt"]])
			return true
	return false
