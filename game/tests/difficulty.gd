extends "res://tests/test_harness.gd"

## The five-tier difficulty ladder (docs/GAME_DESIGN_SPEC.md §3, task WP3).
##
## Run:
##   tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game \
##       --script res://tests/difficulty.gd
##
## Three kinds of claim, in the order they are worth doubting:
##
##   1. The ladder is the spec's ladder. Five tiers, the spec's five names in the spec's
##      order, read out of the spec file itself rather than copied here so the two cannot
##      drift; and the numbers move in one direction - a later tier hesitates less, thinks
##      more often, earns a little more, defends with more turrets and answers the player's
##      composition.
##   2. A tier is a decision, not a multiplier. The same seed and the same policy produce a
##      different match on a different tier, and the same seed and tier produce the same
##      match twice. That is what makes "the AI is harder" a checkable statement instead of an
##      opinion, and it is also the guard against a difficulty that quietly multiplies health.
##   3. The ladder is a progression a player can feel: a basic opponent beats Easy and
##      does not beat Impossible, a single-unit spammer loses to Impossible, and the damage
##      a passive player takes grows from tier to tier.
##   4. The tier a match starts on is the owner's default, and that tier is a game a person
##      would play: it ends on a base falling rather than on the clock, and it lasts long
##      enough that its decisions had time to matter.
##
## Claim 3 runs whole matches to their end, with the player driven by a script through the
## same public calls a human uses (train_unit / advance_era / use_special). The script is
## deliberately naive: it is the floor of human play, not an optimal agent. If the ladder
## cannot tell a naive player from a spammer, it is not a ladder.
##
## Claim 4 is the Spass-Check of issue #18 and the pacing gate of issue #25. It is deliberately a
## measurement and not an opinion: an era-saving script plays the default tier across five seeds,
## and the match has to resolve on a destroyed base inside the 10-15 minute (600-900 s) band,
## with the player reaching Era 1 partway through and both sides actively fighting.

const BATTLE_SCENE := preload("res://scenes/battle.tscn")
const SPEC_PATH := "../docs/GAME_DESIGN_SPEC.md"

## The owner's locked rules. The default tier is one of them, so it is read from there instead
## of being asserted from memory: the decision file and the data may not disagree.
const DECISIONS_PATH := "../docs/factory/BETA_DECISIONS.md"

## Target match-pacing window on the default tier, in simulated seconds
## (docs/factory/BETA_DECISIONS.md: 10-15 minutes on default difficulty, issue #25).
const FUN_MINIMUM_SECONDS := 600.0
const FUN_MAXIMUM_SECONDS := 900.0

## Default-tier seeds verified by `_test_default_tier_is_fun()`. Includes the original three
## Spass-Check seeds plus 41 and 59 from the T-014 balance report.
const DEFAULT_TIER_SEEDS := [11, 23, 37, 41, 59]

## How many units each side must lose before a match on the default tier can be called a game.
## The floor is a check against a silent lane: an AI that walks past the other side and kills a
## base without a fight would pass every other check in this file.
const FUN_MINIMUM_LOSSES := 10

## The five names the spec gives, in the order the spec gives them. Read from the file by
## `_spec_tier_names()`; this constant is only the shape of what is expected there, used when
## the file is not reachable (an exported build has no docs/ beside it).
const EXPECTED_TIERS := ["Easy", "Normal", "Harder", "Nightmare", "Impossible"]

## The internal ids predate the display rename and stay stable so saved or scripted tier
## choices keep working. They are not player-facing names.
const EXPECTED_TIER_IDS := ["initiate", "soldier", "veteran", "tactician", "grandmaster"]

## One simulated step. The matches below are deterministic and headless; 1/60th of a second is
## the step the game itself runs at, so a scripted player and the AI see the same clock.
const DT := 1.0 / 60.0

## How often a scripted player acts. A human does not click sixty times a second.
const PLAYER_INTERVAL := 0.75

var _data: GameData
## The default-tier measurement of issue #25, published in this suite's JSON line so the table
## in a pull request is a reading of a committed run rather than a number typed by hand.
var default_tier: Dictionary = {}


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	_data = GameData.shared()
	check(_data.ok(), "the game data loads", str(_data.errors))
	if not _data.ok():
		_report()
		return
	_test_ladder_is_the_specs()
	_test_tiers_are_decisions()
	_test_normal_income_and_reinforcement()
	_test_special_policy()
	_test_special_policy_requires_units()
	_test_progression()
	_test_default_tier_is_fun()
	_report()


func _report() -> void:
	var summary := summary("difficulty")
	if not default_tier.is_empty():
		summary["default_tier"] = default_tier
	print(JSON.stringify(summary))
	quit(0 if failures.is_empty() else 1)


# --- 1. the ladder is the spec's ladder ---------------------------------------------------

func _spec_tier_names() -> Array:
	## The five bold names in the spec's difficulty list, in the order they appear. Reading the
	## spec is the point: a rename in one file and not the other is exactly the drift this
	## suite exists to catch.
	var path := ProjectSettings.globalize_path("res://").path_join(SPEC_PATH)
	if not FileAccess.file_exists(path):
		return []
	var text := FileAccess.get_file_as_string(path)
	var names: Array = []
	var in_ladder := false
	for line in text.split("\n"):
		if line.contains("Difficulty Ladder"):
			in_ladder = true
			continue
		if not in_ladder:
			continue
		if line.begins_with("## ") or line.begins_with("## 4"):
			break
		# "  1. **Easy:** passive AI, ..."
		var start := line.find("**")
		if start < 0:
			continue
		var end := line.find("**", start + 2)
		if end < 0:
			continue
		var name := line.substr(start + 2, end - start - 2).strip_edges()
		# "**Easy:**" - the colon belongs to the sentence, not to the name.
		name = name.trim_suffix(":")
		names.append(name)
	return names


func _locked_default_tier() -> Dictionary:
	## The default tier the owner locked, read out of docs/factory/BETA_DECISIONS.md.
	## The line there is: "- **Difficulty**: 5 tiers (`Easy` to `Impossible`), default
	## Tier 3 (`Harder`)." The number and the name in brackets are both taken from the file,
	## so a decision that moves the default is a red suite until the data follows it.
	var path := ProjectSettings.globalize_path("res://").path_join(DECISIONS_PATH)
	if not FileAccess.file_exists(path):
		return {}
	var text := FileAccess.get_file_as_string(path)
	for line in text.split("\n"):
		var marker := line.find("default Tier ")
		if marker < 0:
			continue
		var rest := line.substr(marker + "default Tier ".length()).strip_edges()
		var number := ""
		for index in range(rest.length()):
			var character := rest.substr(index, 1)
			if not character.is_valid_int():
				break
			number += character
		var open := rest.find("(")
		var close := rest.find(")")
		if number == "" or open < 0 or close < open:
			return {}
		var locked_name := rest.substr(open + 1, close - open - 1).strip_edges()
		# The decision file marks names as code ("(`Harder`)"); the quotes are markup.
		return {"number": int(number), "name": locked_name.replace("`", "")}
	return {}


func _test_ladder_is_the_specs() -> void:
	var tiers: Array = _data.difficulty_tiers()
	check(tiers.size() == 5, "REQ-G04 the ladder has five tiers", str(tiers.size()))

	var spec_names := _spec_tier_names()
	check(spec_names.size() == 5,
		"REQ-G04 docs/GAME_DESIGN_SPEC.md §3 states five tiers",
		", ".join(PackedStringArray(spec_names)))
	if spec_names.size() == 5:
		check(spec_names == EXPECTED_TIERS,
			"REQ-G04 the spec's five names are the five this suite expects",
			", ".join(PackedStringArray(spec_names)))

	var names: Array = []
	var tier_ids: Array = []
	var ids := {}
	for tier in tiers:
		var name := String(tier.get("name", ""))
		var id := String(tier.get("id", ""))
		names.append(name)
		tier_ids.append(id)
		check(id != "" and not ids.has(id), "REQ-G04 every tier has its own id", id)
		ids[id] = true
		check(String(tier.get("blurb", "")) != "", "REQ-G04 %s says what it is" % name)
		check(not tier.has("hint"), "REQ-G04 %s carries no parenthesised hint" % name,
			str(tier.get("hint", "")))
	check(names == EXPECTED_TIERS, "REQ-G04 the data names the tiers in the spec's order",
		", ".join(PackedStringArray(names)))
	check(tier_ids == EXPECTED_TIER_IDS,
		"REQ-G04 the internal tier ids survive the display rename",
		", ".join(PackedStringArray(tier_ids)))
	check(not _data.difficulty_tier(_data.difficulty_default()).is_empty(),
		"REQ-G04 the declared default tier exists",
		_data.difficulty_default())

	# The default is an owner decision and not a programmer's guess
	# (docs/factory/BETA_DECISIONS.md: "default Tier 3 (Harder)"). The decision file is read
	# and the data is compared with it, so a default that drifts back to the middle rung of a
	# list is caught here instead of on the owner's first launch.
	var locked := _locked_default_tier()
	check(not locked.is_empty(),
		"REQ-G04 docs/factory/BETA_DECISIONS.md states the locked default tier",
		str(locked))
	if not locked.is_empty():
		var rung := int(locked.get("number", 0)) - 1
		var locked_id := ""
		if rung >= 0 and rung < tiers.size():
			locked_id = String(tiers[rung].get("id", ""))
			check(String(tiers[rung].get("name", "")) == String(locked.get("name", "")),
				"REQ-G04 the locked tier number and the locked tier name agree",
				"%s vs %s" % [tiers[rung].get("name", ""), locked.get("name", "")])
		check(_data.difficulty_default() == locked_id,
			"REQ-G04 a new match starts on the locked Tier %d" % int(locked.get("number", 0)),
			"data says %s, the decision says %s" % [_data.difficulty_default(), locked_id])

	# The numbers move one way and only one way. A ladder whose fifth rung is gentler than its
	# first is a list, not a ladder.
	var previous: Dictionary = {}
	var monotone := true
	var details: Array = []
	for tier in tiers:
		var name := String(tier.get("name", ""))
		var row := {
			"hesitation": float(tier.get("hesitation_chance", 0.0)),
			"think": float(tier.get("think_interval_seconds", 0.0)),
			"income": float(tier.get("passive_income_mult", 1.0)),
			"turrets": int(tier.get("max_turrets", 0)),
			"army": int(tier.get("min_army_before_era_up", 0)),
		}
		if not previous.is_empty():
			if row["hesitation"] > previous["hesitation"] \
					or row["think"] > previous["think"] \
					or row["income"] < previous["income"] \
					or row["turrets"] < previous["turrets"] \
					or row["army"] > previous["army"]:
				monotone = false
				details.append(name)
		previous = row
	check(monotone, "REQ-G04 the ladder gets harder rung by rung, not sideways",
		", ".join(PackedStringArray(details)))

	# Tiers four and five are the ones the brief calls "genuine": they must read the player's
	# composition, defend with a turret and spend their era special. A tier that only waits
	# longer is not a hard opponent.
	var tactical: Array = []
	for index in range(tiers.size()):
		var tier: Dictionary = tiers[index]
		if index >= 3:
			var ok := bool(tier.get("counter_aware", false)) \
				and String(tier.get("special_policy", "never")) != "never" \
				and int(tier.get("max_turrets", 0)) >= 2
			if ok:
				tactical.append(String(tier.get("name", "")))
	check(tactical.size() == 2,
		"REQ-G04 Nightmare and Impossible read the player, defend and spend their special",
		", ".join(PackedStringArray(tactical)))
	check(tiers.size() == 5 and not bool(tiers[0].get("counter_aware", true)),
		"REQ-G04 Easy does not counter, so the bottom of the ladder is a real floor")
	check(tiers.size() == 5 and float(tiers[4].get("hesitation_chance", 1.0)) == 0.0,
		"REQ-G04 Impossible leaves nothing to chance")


# --- 2. a tier is a decision -------------------------------------------------------------

func _new_battle(tier_id: String, seed_value: int) -> Battle:
	var battle := BATTLE_SCENE.instantiate() as Battle
	battle.setup({"seed": seed_value, "no_hud": true, "player_ai": false,
		"enemy_ai": true, "show_effects": false, "difficulty": tier_id})
	root.add_child(battle)
	return battle


func _test_normal_income_and_reinforcement() -> void:
	var battle := _new_battle("soldier", 34)
	var side := Battle.SIDE_ENEMY
	check(is_equal_approx(battle._income_multiplier(side),
		battle._income_multiplier(Battle.SIDE_PLAYER)),
		"PLAYTEST Normal and the player have equal passive income")
	var base: Battle.Fighter = battle.bases[side]
	var reserve := float(battle.data.unit(battle.data.roster(0).back())["cost"])
	var cost := battle.base_upgrade_cost(side)
	battle.economy[side]["supplies"] = cost + reserve
	check(not battle._ai_should_reinforce(side, battle._ai_cfg()),
		"PLAYTEST the AI does not reinforce a healthy base")
	base.health = base.max_health * 0.7
	check(not battle._ai_should_reinforce(side, battle._ai_cfg()),
		"PLAYTEST the AI tolerates light damage before attrition")
	var attrition: Dictionary = battle.data.balance["match"]["attrition"]
	battle.match_time = float(attrition["starts_after_seconds"])
	battle.economy[side]["supplies"] = cost
	check(not battle._ai_should_reinforce(side, battle._ai_cfg()),
		"PLAYTEST the AI protects its training reserve even during attrition")
	battle.economy[side]["supplies"] = cost + reserve
	var before := base.health
	for index in range(16):
		battle._ai_decide(side)
		if int(battle.economy[side]["base_upgrades"]) > 0:
			break
	check(base.health > before and is_equal_approx(battle.supplies(side), reserve),
		"PLAYTEST Normal reinforces during attrition and still has gold to train")
	battle.free()


func _test_special_policy() -> void:
	## The special policy itself, given the conditions it names: a full bank, a
	## ready ability and three enemy bodies inside the strike radius. This direct
	## setup isolates the tier rule from the scripted opponent; the whole-match
	## progression below still proves the tier reaches that moment in play. The
	## policy is the requirement: Impossible (clustered) fires, Easy (never) does
	## not, in the same setup.
	for tier_id in ["grandmaster", "initiate"]:
		var battle := _new_battle(tier_id, 99)
		battle.economy[Battle.SIDE_ENEMY]["supplies"] = 10000.0
		for offset in [0.0, 60.0, 120.0]:
			battle.spawn_unit_at(Battle.SIDE_PLAYER, "mythic_hoplite", 1200.0 + offset)
		for step in range(240):
			battle.step(DT)
			if battle.ended:
				break
		var fired := int(battle.economy[Battle.SIDE_ENEMY].get("specials_fired", 0))
		if tier_id == "grandmaster":
			check(fired >= 1, "REQ-G04 Impossible fires its special into a cluster",
				str(fired))
		else:
			check(fired == 0, "REQ-G04 Easy never fires its special, even into a cluster",
				str(fired))
		battle.free()


func _test_special_policy_requires_units() -> void:
	for tier_id in ["soldier", "grandmaster"]:
		var battle := _new_battle(tier_id, 99)
		var caster := Battle.SIDE_ENEMY
		var defender := Battle.SIDE_PLAYER
		var cfg := battle._ai_cfg()
		battle.economy[caster]["supplies"] = 10000.0
		battle.economy[defender]["supplies"] = 10000.0
		var first_turret := battle.buy_turret(defender)
		var second_turret := battle.buy_turret(defender)
		var x := battle.base_of(defender).x
		var defeated := battle.spawn_unit_at(defender, "mythic_hoplite", x)
		battle.force_damage(defeated, defeated.max_health * 10.0, caster)
		battle.spawn_unit_at(caster, "mythic_hoplite", x)
		check(first_turret and second_turret and not battle._ai_wants_special(caster, cfg),
			"PLAYTEST %s ignores structures, dead enemies, and allies for specials" % tier_id)
		battle.spawn_unit_at(defender, "mythic_hoplite", x)
		check(battle._ai_wants_special(caster, cfg) == (tier_id == "soldier"),
			"PLAYTEST %s special distinguishes one enemy from a cluster" % tier_id)
		battle.spawn_unit_at(defender, "mythic_hoplite", x + 60.0)
		check(battle._ai_wants_special(caster, cfg),
			"PLAYTEST %s special fires at two nearby enemy units" % tier_id)
		battle.free()


func _fingerprint_after(tier_id: String, seed_value: int, seconds: float) -> String:
	var battle := _new_battle(tier_id, seed_value)
	battle.step(seconds)
	var printed := battle.state_fingerprint()
	battle.free()
	return printed


func _test_tiers_are_decisions() -> void:
	# The tier reaches the battlefield and names itself.
	for tier in _data.difficulty_tiers():
		var id := String(tier.get("id", ""))
		var battle := _new_battle(id, 7)
		check(battle.difficulty().get("name", "") == tier.get("name", ""),
			"REQ-G04 a match runs at %s and says so" % String(tier.get("name", "")),
			String(battle.difficulty().get("name", "")))
		check(battle.difficulty_id == id, "REQ-G04 the tier id is the one that was asked for", id)
		battle.free()

	# An id the data does not declare falls back to the declared default instead of quietly
	# behaving like a tier the player cannot see.
	var unknown := _new_battle("not_a_tier", 7)
	check(unknown.difficulty_id == _data.difficulty_default(),
		"REQ-G04 an unknown tier falls back to the declared default", unknown.difficulty_id)
	unknown.free()

	# Determinism, the property the whole suite stands on: same tier and seed, same match.
	var first := _fingerprint_after("grandmaster", 4242, 90.0)
	var second := _fingerprint_after("grandmaster", 4242, 90.0)
	check(first == second, "REQ-G02 a tier replays exactly", first.substr(0, 12))

	# And a different tier is a different match, not a relabelled one.
	var initiate := _fingerprint_after("initiate", 4242, 90.0)
	check(initiate != first, "REQ-G04 two tiers do not play the same match",
		"%s vs %s" % [initiate.substr(0, 12), first.substr(0, 12)])

	# The economy knob is the only number a tier moves, and it moves the AI's side only: after
	# the same ninety seconds the enemy's supplies differ between the coldest and the warmest
	# tier while the player's do not.
	var cold := _new_battle("initiate", 99)
	cold.step(60.0)
	var cold_player := cold.supplies(Battle.SIDE_PLAYER)
	var cold_enemy := cold.supplies(Battle.SIDE_ENEMY)
	cold.free()
	var warm := _new_battle("grandmaster", 99)
	warm.step(60.0)
	var warm_player := warm.supplies(Battle.SIDE_PLAYER)
	warm.step(0.0)
	var warm_enemy := warm.supplies(Battle.SIDE_ENEMY)
	warm.free()
	check(is_equal_approx(cold_player, warm_player),
		"REQ-G04 the ladder does not touch the player's income",
		"%.1f vs %.1f" % [cold_player, warm_player])
	check(warm_enemy != cold_enemy,
		"REQ-G04 the ladder moves the AI's economy",
		"%.1f vs %.1f" % [cold_enemy, warm_enemy])


# --- 3. the ladder is a progression ------------------------------------------------------

func _play_match(tier_id: String, seed_value: int, policy: String) -> Dictionary:
	## Play one whole match against `tier_id` with the player driven by `policy`, and return
	## what happened. `basic` is a floor-of-human-play script: train what it can afford, advance
	## when it may, fire the special when it is ready. `saving` reserves supplies for the next
	## era once experience is met and a small front line exists, matching how a human or the AI
	## reaches Era 1 under the supply+XP rule (and reducing to `basic` when Era Advance is
	## XP-only). `spam` trains one unit and nothing else, which is the behaviour the top of the
	## ladder is meant to punish.
	var battle := _new_battle(tier_id, seed_value)
	var timer := 0.0
	var era_one_seconds := -1.0
	var steps := 0
	var player_era1_at := -1.0
	var limit_seconds := float(battle.data.balance.get("match", {}).get("time_limit_seconds", 600.0))
	var limit := limit_seconds + 30.0
	while not battle.ended and float(steps) * DT < limit:
		battle.step(DT)
		steps += 1
		timer -= DT
		if timer > 0.0:
			continue
		timer = PLAYER_INTERVAL
		if battle.ended:
			break
		_step_player_policy(battle, policy)
		if player_era1_at < 0.0 and battle.era_index(Battle.SIDE_PLAYER) >= 1:
			player_era1_at = snappedf(float(steps) * DT, 0.01)
			era_one_seconds = player_era1_at

	var snap := battle.snapshot()
	var result := {
		"tier": tier_id,
		"seed": seed_value,
		"result": battle.result,
		"ended": battle.ended,
		"seconds": snappedf(float(steps) * DT, 0.01),
		"era_one_seconds": era_one_seconds,
		"time_limit_seconds": limit_seconds,
		"decided_by_the_time_limit": float(battle.match_time) >= limit_seconds,
		"player_era": int(snap["sides"]["player"]["era"]),
		"enemy_era": int(snap["sides"]["enemy"]["era"]),
		"player_base": battle.base_of(Battle.SIDE_PLAYER).health,
		"enemy_base": battle.base_of(Battle.SIDE_ENEMY).health,
		"player_era1_at": player_era1_at,
		"player_lost": int(battle.economy[Battle.SIDE_PLAYER].get("units_lost", 0)),
		"enemy_lost": int(battle.economy[Battle.SIDE_ENEMY].get("units_lost", 0)),
		"player_specials": int(battle.economy[Battle.SIDE_PLAYER].get("specials_fired", 0)),
		"enemy_specials": int(battle.economy[Battle.SIDE_ENEMY].get("specials_fired", 0)),
		"fingerprint": battle.state_fingerprint(),
	}
	battle.free()
	return result


func _step_player_policy(battle: Battle, policy: String) -> void:
	if policy == "spam":
		_train_first_affordable(battle, true)
		return
	if policy == "saving":
		if bool(battle.can_advance_era(Battle.SIDE_PLAYER)["ok"]):
			battle.advance_era(Battle.SIDE_PLAYER)
			return
		var reserve := _era_save_reserve(battle)
		var special_cost := float(battle.special_of(Battle.SIDE_PLAYER).get("cost", 0.0))
		if bool(battle.can_use_special(Battle.SIDE_PLAYER)["ok"]) \
				and battle.supplies(Battle.SIDE_PLAYER) - reserve >= special_cost:
			battle.use_special(Battle.SIDE_PLAYER)
		_train_first_affordable(battle, false, reserve)
		return
	# basic
	if bool(battle.can_use_special(Battle.SIDE_PLAYER)["ok"]):
		battle.use_special(Battle.SIDE_PLAYER)
	if bool(battle.can_advance_era(Battle.SIDE_PLAYER)["ok"]):
		battle.advance_era(Battle.SIDE_PLAYER)
		return
	_train_first_affordable(battle, false)


func _era_save_reserve(battle: Battle) -> float:
	## Hold supplies for the next era once experience is met and a small front line exists,
	## matching the savings rule the AI itself uses (`battle.gd`, `_ai_decide`). When an era
	## advance has no supply cost (XP-only), the reserve is zero.
	var next_era := battle.era_index(Battle.SIDE_PLAYER) + 1
	if next_era >= battle.data.era_count():
		return 0.0
	var next_cost := float(battle.data.era(next_era).get("advance_cost", 0.0))
	var next_xp := battle.era_advance_experience(Battle.SIDE_PLAYER)
	if next_cost > 0.0 and battle.experience(Battle.SIDE_PLAYER) >= next_xp \
			and battle.units_of(Battle.SIDE_PLAYER).size() >= 3:
		return next_cost
	return 0.0


func _train_first_affordable(battle: Battle, cheapest_only: bool, reserve: float = 0.0) -> bool:
	## The naive player's whole strategy: walk the roster and train the first unit it can pay
	## for above `reserve`. `cheapest_only` is the spammer: it never looks past the first card,
	## which is one role with no answer to anything.
	var roster := battle.data.roster(battle.era_index(Battle.SIDE_PLAYER))
	if roster.is_empty():
		return false
	var order := roster.duplicate()
	if not cheapest_only:
		# The basic player prefers the dearest it can pay for, which is what a player does
		# after reading the cards once. The spammer never gets here.
		order.sort_custom(func(a, b) -> bool:
			return float(battle.data.unit(String(a)).get("cost", 0)) \
				> float(battle.data.unit(String(b)).get("cost", 0)))
	for unit_id in order:
		var cost := float(battle.data.unit(String(unit_id)).get("cost", 0.0))
		if reserve > 0.0 and battle.supplies(Battle.SIDE_PLAYER) - reserve < cost:
			continue
		if bool(battle.can_train(Battle.SIDE_PLAYER, String(unit_id))["ok"]):
			battle.train_unit(Battle.SIDE_PLAYER, String(unit_id))
			return true
		if cheapest_only:
			# One card, every time. If it cannot be paid for, the spammer waits.
			return false
	return false


func _test_progression() -> void:
	var seeds := [11, 23, 37]
	var initiate := []
	var grandmaster := []
	var spam := []
	var tactician_spam := []
	for seed_value in seeds:
		initiate.append(_play_match("initiate", int(seed_value), "basic"))
		grandmaster.append(_play_match("grandmaster", int(seed_value), "basic"))
		spam.append(_play_match("grandmaster", int(seed_value), "spam"))
		tactician_spam.append(_play_match("tactician", int(seed_value), "spam"))

	var initiate_wins := 0
	for match in initiate:
		if String(match["result"]) == "victory":
			initiate_wins += 1
	check(initiate_wins == seeds.size(),
		"REQ-G04 Easy is beatable by basic play",
		"%d of %d" % [initiate_wins, seeds.size()])

	var grandmaster_wins := 0
	for match in grandmaster:
		if String(match["result"]) == "victory":
			grandmaster_wins += 1
	check(grandmaster_wins == 0,
		"REQ-G04 Impossible is not beaten by the same basic play",
		"%d of %d" % [grandmaster_wins, seeds.size()])

	var spam_wins := 0
	for match in spam:
		if String(match["result"]) == "victory":
			spam_wins += 1
	check(spam_wins == 0,
		"REQ-G04 one-role spam does not beat Impossible",
		"%d of %d" % [spam_wins, seeds.size()])

	var tactician_spam_wins := 0
	for match in tactician_spam:
		if String(match["result"]) == "victory":
			tactician_spam_wins += 1
	check(tactician_spam_wins == 0,
		"REQ-G04 one-role spam does not beat Nightmare either",
		"%d of %d" % [tactician_spam_wins, seeds.size()])

	# The same script ends in a different place on the two ends of the ladder. The measure is
	# the two bases, because a body count is not comparable between a grind the player wins slowly
	# and a rout the player loses quickly: measured on losses alone, Easy looked harder than
	# Impossible simply because the winning match lasted longer.
	var initiate_player_base := 0.0
	var grandmaster_player_base := 0.0
	var initiate_enemy_base := 0.0
	var grandmaster_enemy_base := 0.0
	for match in initiate:
		initiate_player_base += float(match["player_base"])
		initiate_enemy_base += float(match["enemy_base"])
	for match in grandmaster:
		grandmaster_player_base += float(match["player_base"])
		grandmaster_enemy_base += float(match["enemy_base"])
	check(initiate_player_base > grandmaster_player_base,
		"REQ-G04 the same play keeps its own base healthier on Easy than on Impossible",
		"%.0f vs %.0f" % [initiate_player_base, grandmaster_player_base])
	check(grandmaster_enemy_base > initiate_enemy_base,
		"REQ-G04 the same play leaves the AI's base standing on Impossible and not on Easy",
		"%.0f vs %.0f" % [grandmaster_enemy_base, initiate_enemy_base])

	# The specials are actually fired by the tiers that declare one and never by Easy.
	# _test_special_policy isolates the rule; this is the whole-match end-to-end half.
	var initiate_specials := 0
	for match in initiate:
		initiate_specials += int(match["enemy_specials"])
	var grandmaster_specials := 0
	for match in grandmaster:
		grandmaster_specials += int(match["enemy_specials"])
	check(initiate_specials == 0,
		"REQ-G04 Easy never fires an era special", str(initiate_specials))
	check(grandmaster_specials > 0,
		"REQ-G04 Impossible fires the era special it is given", str(grandmaster_specials))

	# The spammer's own report: it must be a real match, not a script that never resolved. A
	# suite that "wins" because the loop exited early would be the cheapest way to fake this.
	var played := 0
	for match in spam:
		if bool(match["ended"]):
			played += 1
	check(played == spam.size(),
		"REQ-G04 every scripted match reaches its own ending",
		"%d of %d" % [played, spam.size()])


# --- 4. the default tier is a game worth playing -------------------------------------------

func _test_default_tier_is_fun() -> void:
	## The Spass-Check of issue #18 and pacing gate of issue #25: the tier a new match starts on
	## has to behave like a game inside the owner's 10-15 minute (600-900 s) target band.
	## An era-saving script plays the default tier across five seeds, and the match must resolve
	## on a destroyed base inside 600-900 s, with the player reaching Era 1 partway through and
	## both sides fighting actively. The rows are published in the suite's JSON line under
	## `default_tier`, so the table in the pull request is a reading of a committed run and not
	## a number typed by hand. A match that ends on the time limit is a comparison of two health
	## bars, and a match that ends in ninety seconds is a rout: neither is the ten to fifteen
	## minute match the brief asks for.
	var tier_id := _data.difficulty_default()
	var matches: Array = []
	for seed_value in DEFAULT_TIER_SEEDS:
		matches.append(_play_match(tier_id, int(seed_value), "saving"))

	var decided := 0
	var decided_on_a_base := 0
	var player_reached_era1 := 0
	var shortest := -1.0
	var longest := 0.0
	var quiet := 0
	var era1_times := PackedStringArray()
	var climbed := 0
	var on_the_clock := 0
	for row in matches:
		var seconds := float(row["seconds"])
		shortest = seconds if shortest < 0.0 else minf(shortest, seconds)
		longest = maxf(longest, seconds)
		if mini(int(row["player_lost"]), int(row["enemy_lost"])) < FUN_MINIMUM_LOSSES:
			quiet += 1
		var era1_at := float(row["player_era1_at"])
		if int(row["player_era"]) >= 1 and era1_at > 0.0 and era1_at < seconds:
			player_reached_era1 += 1
		era1_times.append("%d:%.1fs" % [int(row["seed"]), era1_at])
		if int(row["player_era"]) >= 1 and int(row["enemy_era"]) >= 1:
			climbed += 1
		if bool(row["decided_by_the_time_limit"]):
			on_the_clock += 1
		if not bool(row["ended"]):
			continue
		decided += 1
		if float(row["player_base"]) <= 0.0 or float(row["enemy_base"]) <= 0.0:
			decided_on_a_base += 1

	check(decided == matches.size(),
		"REQ-G04 a match on the default tier reaches its own ending",
		"%d of %d, %.1f-%.1f s" % [decided, matches.size(), shortest, longest])
	check(decided_on_a_base == matches.size(),
		"REQ-G04 the default tier is decided by a base falling, not by the clock",
		"%d of %d" % [decided_on_a_base, matches.size()])
	check(on_the_clock == 0,
		"REQ-G04 no match on the default tier is decided by the time limit alone",
		"%d of %d" % [on_the_clock, matches.size()])
	check(shortest >= FUN_MINIMUM_SECONDS and longest <= FUN_MAXIMUM_SECONDS,
		"REQ-G04 the default tier resolves inside the 10-15 minute (600-900 s) target band",
		"%.1f-%.1f s, band %.0f-%.0f s"
			% [shortest, longest, FUN_MINIMUM_SECONDS, FUN_MAXIMUM_SECONDS])
	check(player_reached_era1 == matches.size(),
		"REQ-G04 the player reaches Era 1 partway through a default-tier match",
		"%d of %d (%s)" % [player_reached_era1, matches.size(), ", ".join(era1_times)])
	check(quiet == 0,
		"REQ-G04 both sides fight on the default tier instead of walking past each other",
		"%d of %d matches under %d losses a side"
			% [quiet, matches.size(), FUN_MINIMUM_LOSSES])
	check(climbed == matches.size(),
		"REQ-G04 both sides climb the era ladder on the default tier (issue #25)",
		"%d of %d" % [climbed, matches.size()])

	var rows: Array = []
	for row in matches:
		rows.append({
			"seed": int(row["seed"]),
			"result": String(row["result"]),
			"seconds": float(row["seconds"]),
			"era_one_seconds": float(row["era_one_seconds"]),
			"player_era": int(row["player_era"]),
			"enemy_era": int(row["enemy_era"]),
			"player_base": int(float(row["player_base"])),
			"enemy_base": int(float(row["enemy_base"])),
			"decided_by_the_time_limit": bool(row["decided_by_the_time_limit"]),
		})
	default_tier = {
		"what": "a whole match on the default tier, naive script, in simulated seconds",
		"tier": tier_id,
		"seeds": DEFAULT_TIER_SEEDS,
		"rows": rows,
		"seconds_min": shortest,
		"seconds_max": longest,
		"decided_by_the_time_limit": on_the_clock,
		"time_limit_seconds": float(matches[0]["time_limit_seconds"]) if not matches.is_empty() else 0.0,
		"pacing_target_seconds": [600.0, 900.0],
	}
