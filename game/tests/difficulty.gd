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
##   3. The ladder is a progression a player can feel: a basic opponent beats Initiate and
##      does not beat Grandmaster, a single-unit spammer loses to Grandmaster, and the damage
##      a passive player takes grows from tier to tier.
##
## Claim 3 runs whole matches to their end, with the player driven by a script through the
## same public calls a human uses (train_unit / advance_era / use_special). The script is
## deliberately naive: it is the floor of human play, not an optimal agent. If the ladder
## cannot tell a naive player from a spammer, it is not a ladder.

const BATTLE_SCENE := preload("res://scenes/battle.tscn")
const SPEC_PATH := "../docs/GAME_DESIGN_SPEC.md"

## The spot-check artefact, one level above the Godot project, beside the duel matrix.
const LADDER_RELATIVE_PATH := "../reports/difficulty_ladder.json"

## The five names the spec gives, in the order the spec gives them. Read from the file by
## `_spec_tier_names()`; this constant is only the shape of what is expected there, used when
## the file is not reachable (an exported build has no docs/ beside it).
const EXPECTED_TIERS := ["Initiate", "Soldier", "Veteran", "Tactician", "Grandmaster"]

## One simulated step. The matches below are deterministic and headless; 1/60th of a second is
## the step the game itself runs at, so a scripted player and the AI see the same clock.
const DT := 1.0 / 60.0

## How often a scripted player acts. A human does not click sixty times a second.
const PLAYER_INTERVAL := 0.75

var _data: GameData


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
	_test_progression()
	_report()


func _report() -> void:
	var summary := summary("difficulty")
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
		# "  1. **Initiate:** passive AI, ..."
		var start := line.find("**")
		if start < 0:
			continue
		var end := line.find("**", start + 2)
		if end < 0:
			continue
		var name := line.substr(start + 2, end - start - 2).strip_edges()
		# "**Initiate:**" - the colon belongs to the sentence, not to the name.
		name = name.trim_suffix(":")
		# The spec writes one tier as "Tactician (Hard)"; the data keeps the name and the hint
		# apart, so the parenthesised hint is dropped here.
		var bracket := name.find(" (")
		if bracket > 0:
			name = name.substr(0, bracket)
		names.append(name)
	return names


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
	var ids := {}
	var hinted := 0
	for tier in tiers:
		var name := String(tier.get("name", ""))
		var id := String(tier.get("id", ""))
		names.append(name)
		check(id != "" and not ids.has(id), "REQ-G04 every tier has its own id", id)
		ids[id] = true
		check(String(tier.get("blurb", "")) != "", "REQ-G04 %s says what it is" % name)
		if String(tier.get("hint", "")) != "":
			hinted += 1
	check(names == EXPECTED_TIERS, "REQ-G04 the data names the tiers in the spec's order",
		", ".join(PackedStringArray(names)))
	check(hinted == 1, "REQ-G04 exactly one tier carries a parenthesised hint", str(hinted))
	check(not _data.difficulty_tier(_data.difficulty_default()).is_empty(),
		"REQ-G04 the declared default tier exists",
		_data.difficulty_default())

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
			"income": float(tier.get("income_scale", 1.0)),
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
	# longer is not a tactician.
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
		"REQ-G04 Tactician and Grandmaster read the player, defend and spend their special",
		", ".join(PackedStringArray(tactical)))
	check(tiers.size() == 5 and not bool(tiers[0].get("counter_aware", true)),
		"REQ-G04 Initiate does not counter, so the bottom of the ladder is a real floor")
	check(tiers.size() == 5 and float(tiers[4].get("hesitation_chance", 1.0)) == 0.0,
		"REQ-G04 Grandmaster leaves nothing to chance")


# --- 2. a tier is a decision -------------------------------------------------------------

func _new_battle(tier_id: String, seed_value: int) -> Battle:
	var battle := BATTLE_SCENE.instantiate() as Battle
	battle.setup({"seed": seed_value, "no_hud": true, "player_ai": false,
		"enemy_ai": true, "show_effects": false, "difficulty": tier_id})
	root.add_child(battle)
	return battle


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
	## when it may, fire the special when it is ready. `spam` trains one unit and nothing else,
	## which is the behaviour the top of the ladder is meant to punish.
	var battle := _new_battle(tier_id, seed_value)
	var timer := 0.0
	var steps := 0
	var limit := float(battle.data.balance.get("match", {}).get("time_limit_seconds", 600.0)) + 30.0
	while not battle.ended and float(steps) * DT < limit:
		battle.step(DT)
		steps += 1
		timer -= DT
		if timer > 0.0:
			continue
		timer = PLAYER_INTERVAL
		if battle.ended:
			break
		if policy == "spam":
			_train_first_affordable(battle, true)
			continue
		# basic
		if bool(battle.can_use_special(Battle.SIDE_PLAYER)["ok"]):
			battle.use_special(Battle.SIDE_PLAYER)
		if bool(battle.can_advance_era(Battle.SIDE_PLAYER)["ok"]):
			battle.advance_era(Battle.SIDE_PLAYER)
			continue
		_train_first_affordable(battle, false)

	var result := {
		"tier": tier_id,
		"policy": policy,
		"seed": seed_value,
		"seconds": snappedf(battle.match_time, 0.01),
		"era_reached": battle.era_index(Battle.SIDE_PLAYER),
		"result": battle.result,
		"ended": battle.ended,
		"player_base": battle.base_of(Battle.SIDE_PLAYER).health,
		"enemy_base": battle.base_of(Battle.SIDE_ENEMY).health,
		"player_base_max": battle.base_of(Battle.SIDE_PLAYER).max_health,
		"enemy_base_max": battle.base_of(Battle.SIDE_ENEMY).max_health,
		"player_lost": int(battle.economy[Battle.SIDE_PLAYER].get("units_lost", 0)),
		"enemy_lost": int(battle.economy[Battle.SIDE_ENEMY].get("units_lost", 0)),
		"player_specials": int(battle.economy[Battle.SIDE_PLAYER].get("specials_fired", 0)),
		"enemy_specials": int(battle.economy[Battle.SIDE_ENEMY].get("specials_fired", 0)),
		"fingerprint": battle.state_fingerprint(),
	}
	battle.free()
	return result


func _train_first_affordable(battle: Battle, cheapest_only: bool) -> bool:
	## The naive player's whole strategy: walk the roster and train the first unit it can pay
	## for. `cheapest_only` is the spammer: it never looks past the first card, which is the
	## melee unit in every era - one role, no answer to anything.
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
		if bool(battle.can_train(Battle.SIDE_PLAYER, String(unit_id))["ok"]):
			battle.train_unit(Battle.SIDE_PLAYER, String(unit_id))
			return true
		if cheapest_only:
			# One card, every time. If it cannot be paid for, the spammer waits.
			return false
	return false


func _test_progression() -> void:
	## The whole ladder, sampled once. Every tier is played by the naive player; the two tiers
	## the brief calls unforgiving are played by the spammer as well, because "Tiers 4-5 punish
	## single-unit spam" is the claim the top of the ladder is sold on. The sample is played
	## once and then read by both the checks below and reports/difficulty_ladder.json, so a
	## number the report quotes and a number a check compares cannot come from two runs.
	var sample := _sample_ladder()
	var matches: Array = sample["matches"]
	var digest := _write_ladder(sample)
	var spot: Dictionary = _data.balance.get("difficulty", {}).get("spot_check", {})
	print("ladder: %d matches, %d tiers, %d seeds, file %s"
		% [matches.size(), _data.difficulty_tiers().size(), sample["seeds"].size(),
			digest.substr(0, 12)])

	var recorded := _read_ladder()
	check(not recorded.is_empty(), "REQ-G04 the ladder spot check is recorded in reports/",
		_ladder_path())
	check(int(recorded.get("matches", []).size()) == matches.size(),
		"REQ-G04 the recorded spot check holds every match",
		"%d of %d" % [int(recorded.get("matches", []).size()), matches.size()])
	# Pinned to the data it was measured from, for the same reason as the duel matrix: a tuned
	# balance.json beside a stale spot check is a claim about a ladder that no longer exists.
	check(String(recorded.get("balance_sha256", "")) == _balance_sha256(),
		"REQ-G04 the recorded spot check was measured from the current balance.json",
		"recorded %s, now %s" % [String(recorded.get("balance_sha256", "")), _balance_sha256()])

	# --- every tier was sampled ---------------------------------------------------------
	var tiers: Array = _data.difficulty_tiers()
	var missing: Array = []
	for tier in tiers:
		var id := String(tier.get("id", ""))
		if _tier_matches(matches, id, "basic").size() != 3:
			missing.append(id)
	check(missing.is_empty(), "REQ-G04 every tier is sampled by the naive player",
		", ".join(PackedStringArray(missing)))
	var top_spam := _tier_matches(matches, "grandmaster", "spam").size() \
		+ _tier_matches(matches, "tactician", "spam").size()
	check(top_spam == 6, "REQ-G04 both unforgiving tiers are sampled by the spammer",
		str(top_spam))

	# --- no tier is trivial ---------------------------------------------------------------
	# A match that ends in a few seconds is not a difficulty, it is a collision: one side was
	# removed before either could play. The floor is data, because the number a collapse is
	# told apart from belongs to the design, not to this suite.
	var floor_seconds := float(spot.get("min_match_seconds", -1.0))
	check(floor_seconds > 0.0, "REQ-G04 the triviality floor is a number in balance.json",
		str(spot.get("min_match_seconds", "missing")))
	var brief: Array = []
	var shortest := -1.0
	for match in matches:
		var seconds := float(match["seconds"])
		shortest = seconds if shortest < 0.0 else min(shortest, seconds)
		if seconds < floor_seconds:
			brief.append("%s/%s/%d: %.1f s" % [String(match["tier"]), String(match["policy"]),
				int(match["seed"]), seconds])
	check(brief.is_empty(), "REQ-G04 no tier is decided before the field is met",
		"shortest %.1f s, floor %.1f s: %s" % [shortest, floor_seconds,
			", ".join(PackedStringArray(brief.slice(0, 4)))])

	# --- no tier is impossible ------------------------------------------------------------
	# An impossible tier is one whose match never ends: the scripted player is neither beaten
	# nor able to beat, so the ladder delivers a stalemate instead of an opponent. Every match
	# therefore has to reach its own ending, and Initiate has to stay winnable.
	var unended: Array = []
	for match in matches:
		if not bool(match["ended"]):
			unended.append("%s/%s/%d" % [String(match["tier"]), String(match["policy"]),
				int(match["seed"])])
	check(unended.is_empty(), "REQ-G04 every scripted match on the ladder reaches its own ending",
		", ".join(PackedStringArray(unended.slice(0, 4))))

	var initiate := _tier_matches(matches, "initiate", "basic")
	var initiate_wins := _victories(initiate)
	check(initiate_wins == initiate.size(), "REQ-G04 Initiate is beatable by basic play",
		"%d of %d" % [initiate_wins, initiate.size()])

	var grandmaster := _tier_matches(matches, "grandmaster", "basic")
	var grandmaster_wins := _victories(grandmaster)
	check(grandmaster_wins == 0, "REQ-G04 Grandmaster is not beaten by the same basic play",
		"%d of %d" % [grandmaster_wins, grandmaster.size()])

	var spam := _tier_matches(matches, "grandmaster", "spam")
	var spam_wins := _victories(spam)
	check(spam_wins == 0, "REQ-G04 one-role spam does not beat Grandmaster",
		"%d of %d" % [spam_wins, spam.size()])

	var tactician_spam := _tier_matches(matches, "tactician", "spam")
	var tactician_spam_wins := _victories(tactician_spam)
	check(tactician_spam_wins == 0, "REQ-G04 one-role spam does not beat Tactician either",
		"%d of %d" % [tactician_spam_wins, tactician_spam.size()])

	# --- the ladder is a ramp, not five labels -------------------------------------------
	# The measure is the bases, because a body count is not comparable between a grind the
	# player wins slowly and a rout the player loses quickly: on losses alone Initiate looked
	# harder than Grandmaster simply because the winning match lasted longer.
	var ramp: Array = []
	for tier in tiers:
		ramp.append(_tier_summary(String(tier.get("id", "")), tier, "basic",
			_tier_matches(matches, String(tier.get("id", "")), "basic")))
	for row in ramp:
		print("  %-12s %-7s base %6.0f/%-6.0f enemy base %6.0f  %5.1f s  era %d  W%d L%d"
			% [String(row["tier"]), String(row["policy"]), float(row["player_base"]),
				float(row["player_base_max"]), float(row["enemy_base"]),
				float(row["seconds"]), int(row["era_reached"]), int(row["victories"]),
				int(row["defeats"])])
	var breaks: Array = []
	for index in range(1, ramp.size()):
		if float(ramp[index]["player_base"]) > float(ramp[index - 1]["player_base"]):
			breaks.append("%s|%s" % [String(ramp[index]["tier"]),
				String(ramp[index - 1]["tier"])])
	# The two ends of the ladder, measured on the bases rather than on a body count. The same
	# scripted play has to keep its own base healthier on the gentlest tier than on the
	# cruellest one, and has to leave the AI's base standing on the cruellest and not on the
	# gentlest. On losses alone Initiate once looked harder than Grandmaster, because the match
	# the player won lasted longer than the match it lost.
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
		"REQ-G04 the same play keeps its own base healthier on Initiate than on Grandmaster",
		"%.0f vs %.0f" % [initiate_player_base, grandmaster_player_base])
	check(grandmaster_enemy_base > initiate_enemy_base,
		"REQ-G04 the same play leaves the AI's base standing on Grandmaster and not on Initiate",
		"%.0f vs %.0f" % [grandmaster_enemy_base, initiate_enemy_base])
	# A tier easier than the one below it makes the ladder a list. The measurement is allowed
	# to find one - this one was found by this check - but it is not allowed to pass silently:
	# every inversion has to be declared in `difficulty.spot_check.known_inversions` with the
	# issue that owns it, so a new one fails the suite and a fixed one has to be undeclared.
	# A declaration that names neither the issue that owns the defect nor the measurement that
	# found it is an excuse, not a record. Both fields are required, so the entry someone reads
	# later can still say who owes the fix and what the ladder looked like when it was declared.
	var declared: Array = []
	var incomplete: Array = []
	for entry in spot.get("known_inversions", []):
		declared.append("%s|%s" % [String(entry.get("tier", "")),
			String(entry.get("easier_than", ""))])
		if int(entry.get("issue", 0)) <= 0 or String(entry.get("measured", "")) == "":
			incomplete.append(String(entry.get("tier", "")))
	check(incomplete.is_empty(),
		"REQ-G04 a declared inversion names its issue and what was measured",
		", ".join(PackedStringArray(incomplete)))
	var undeclared: Array = []
	for pair in breaks:
		if not declared.has(String(pair)):
			undeclared.append(String(pair).replace("|", " is easier than "))
	var stale: Array = []
	for pair in declared:
		if not breaks.has(String(pair)):
			stale.append(String(pair).replace("|", " is easier than "))
	if not breaks.is_empty():
		print("ramp: measured inversions %s, declared %s" % [str(breaks), str(declared)])
	check(undeclared.is_empty(),
		"REQ-G04 no tier is easier than the one below it unless the defect is declared",
		", ".join(PackedStringArray(undeclared)))
	check(stale.is_empty(), "REQ-G04 no declared inversion outlives the defect it records",
		", ".join(PackedStringArray(stale)))

	# The specials are actually fired by the tiers that declare one and never by Initiate.
	var initiate_specials := 0
	for match in initiate:
		initiate_specials += int(match["enemy_specials"])
	var grandmaster_specials := 0
	for match in grandmaster:
		grandmaster_specials += int(match["enemy_specials"])
	check(initiate_specials == 0,
		"REQ-G04 Initiate never fires an era special", str(initiate_specials))
	check(grandmaster_specials > 0,
		"REQ-G04 Grandmaster fires the era special it is given", str(grandmaster_specials))


# --- the ladder sample and its artefact ---------------------------------------------------

func _sample_ladder() -> Dictionary:
	## Five tiers x three seeds for the naive player, plus the two unforgiving tiers for the
	## spammer. Seeds are the acceptance parameters of this suite, not game tuning, so they are
	## constants here and not in `game/data/`.
	var seeds := [11, 23, 37]
	var matches: Array = []
	for tier in _data.difficulty_tiers():
		var id := String(tier.get("id", ""))
		for seed_value in seeds:
			matches.append(_play_match(id, int(seed_value), "basic"))
	for id in ["tactician", "grandmaster"]:
		for seed_value in seeds:
			matches.append(_play_match(id, int(seed_value), "spam"))
	return {"seeds": seeds, "matches": matches}


func _tier_matches(matches: Array, tier_id: String, policy: String) -> Array:
	var picked: Array = []
	for match in matches:
		if String(match["tier"]) == tier_id and String(match["policy"]) == policy:
			picked.append(match)
	return picked


func _victories(matches: Array) -> int:
	var total := 0
	for match in matches:
		if String(match["result"]) == "victory":
			total += 1
	return total


func _tier_summary(tier_id: String, tier: Dictionary, policy: String,
		matches: Array) -> Dictionary:
	## One line of the table: how the scripted player finished against this tier, averaged over
	## the seeds. Bases are averaged in their own right - they are the measure a grind and a
	## rout can both be read from.
	var player_base := 0.0
	var player_base_max := 0.0
	var enemy_base := 0.0
	var enemy_base_max := 0.0
	var seconds := 0.0
	var era_reached := 0
	var victories := 0
	var defeats := 0
	for match in matches:
		player_base += float(match["player_base"])
		player_base_max += float(match["player_base_max"])
		enemy_base += float(match["enemy_base"])
		enemy_base_max += float(match["enemy_base_max"])
		seconds += float(match["seconds"])
		era_reached += int(match["era_reached"])
		if String(match["result"]) == "victory":
			victories += 1
		elif String(match["result"]) == "defeat":
			defeats += 1
	var count: int = max(matches.size(), 1)
	return {
		"tier": tier_id,
		"name": String(tier.get("name", "")),
		"policy": policy,
		"matches": matches.size(),
		"victories": victories,
		"defeats": defeats,
		"winrate": snappedf(float(victories) / float(count), 0.001),
		"seconds": snappedf(seconds / float(count), 0.01),
		"player_base": snappedf(player_base / float(count), 0.1),
		"player_base_max": snappedf(player_base_max / float(count), 0.1),
		"enemy_base": snappedf(enemy_base / float(count), 0.1),
		"enemy_base_max": snappedf(enemy_base_max / float(count), 0.1),
		"era_reached": snappedf(float(era_reached) / float(count), 0.01),
	}


func _write_ladder(sample: Dictionary) -> String:
	## The artefact. It is written from the sample this run played, never edited by hand, and
	## pinned to the balance data it was measured from.
	var matches: Array = sample["matches"]
	var table: Array = []
	for tier in _data.difficulty_tiers():
		var id := String(tier.get("id", ""))
		table.append(_tier_summary(id, tier, "basic", _tier_matches(matches, id, "basic")))
	for id in ["tactician", "grandmaster"]:
		table.append(_tier_summary(id, _data.difficulty_tier(id), "spam",
			_tier_matches(matches, id, "spam")))
	var report := {
		"_about": "The five-tier difficulty ladder, played out by a scripted naive player and "
			+ "by a single-role spammer (docs/GAME_DESIGN_SPEC.md section 3, docs/factory/"
			+ "BETA_DECISIONS.md). Generated by game/tests/difficulty.gd and regenerated by the "
			+ "`difficulty` suite; never edited by hand. One row per match, the tier table "
			+ "above it. A match is a whole game played to its own ending through the same "
			+ "public calls a human uses (train_unit, advance_era, use_special), so the numbers "
			+ "are what the shipped rules do, not a model of them.",
		"generated_by": "game/tests/difficulty.gd",
		"balance_sha256": _balance_sha256(),
		"rules": {
			"step_seconds": DT,
			"player_interval_seconds": PLAYER_INTERVAL,
			"seeds": sample["seeds"],
			"policies": ["basic", "spam"],
			"note": "The player is scripted, not human: `basic` trains the dearest unit it can "
				+ "afford, advances when it may and fires the special; `spam` trains the first "
				+ "card only. Both are a floor of human play, not an optimal agent.",
		},
		"tiers": table,
		"matches": matches,
	}
	var text := JSON.stringify(report, "  ") + "\n"
	var file := FileAccess.open(_ladder_path(), FileAccess.WRITE)
	if file == null:
		failures.append("could not write %s" % _ladder_path())
		check(false, "REQ-G04 the ladder spot check could be written", _ladder_path())
		return ""
	file.store_string(text)
	file.close()
	return text.sha256_text()


func _read_ladder() -> Dictionary:
	var path := _ladder_path()
	if not FileAccess.file_exists(path):
		return {}
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(path))
	return parsed if typeof(parsed) == TYPE_DICTIONARY else {}


func _ladder_path() -> String:
	return ProjectSettings.globalize_path("res://").path_join(LADDER_RELATIVE_PATH).simplify_path()


func _balance_sha256() -> String:
	## Canonicalised like the duel matrix's digest: the number says "the data is unchanged",
	## not "this machine checked the file out".
	return FileAccess.get_file_as_string("res://data/balance.json").replace("\r\n", "\n").sha256_text()
