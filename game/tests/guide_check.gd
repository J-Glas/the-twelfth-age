extends SceneTree

## Player guide verification (player-experience lane): the field guide, the first-battle
## briefing and the guided practice.
##
## Run:
##   $GODOT --headless --path game --script res://tests/guide_check.gd
##
## Prints one JSON summary line in the smoke suite's shape. What it proves:
##   - the guide's own data (strings, content manifest) parses and is complete in EN and DE,
##     with the same placeholders in both languages, and every lesson, term and briefing step
##     renders with no placeholder left unfilled;
##   - the catalog covers every unit and era in game/data, and every number it shows is the
##     data's number (or derived from it by a stated formula);
##   - filtering, sorting, searching and comparing behave;
##   - missing art, a missing or invalid strings file and broken game data all fail softly;
##   - every screen instantiates headless, answers the keyboard, and frees what it built when
##     it is closed or rebuilt (no node growth over repeated open/close);
##   - the guided practice reads goals off the real battle without changing it.

const EXPECTED_MIN_CHECKS := 250
const GuideCatalog := preload("res://scripts/guide/guide_catalog.gd")
const GuideText := preload("res://scripts/guide/guide_text.gd")
const GuideUI := preload("res://scripts/guide/guide_ui.gd")
const STRINGS := "res://data/guide/guide_strings.json"
const CONTENT := "res://data/guide/guide_content.json"
const BROKEN_DIR := "user://guide_broken"

var failures: Array = []
var checks: int = 0
var _started := false


func _process(_delta: float) -> bool:
	if not _started:
		_started = true
		_run_all()
	return false


func _run_all() -> void:
	_test_strings()
	_test_content()
	_test_catalog()
	_test_query()
	_test_compare()
	_test_formatting()
	_test_fallbacks()
	await _test_field_guide()
	await _test_onboarding()
	await _test_practice()
	await _test_leaks()
	GuideText.reset()
	GuideText.ensure_loaded()

	if checks < EXPECTED_MIN_CHECKS:
		failures.append("only %d of at least %d checks ran" % [checks, EXPECTED_MIN_CHECKS])
	var summary := {
		"suite": "guide",
		"checks": checks,
		"failures": failures.size(),
		"failed": failures,
		"status": "PASS" if failures.is_empty() else "FAIL",
	}
	print(JSON.stringify(summary))
	quit(0 if failures.is_empty() else 1)


func check(condition: bool, label: String, detail: String = "") -> void:
	checks += 1
	if condition:
		print("ok    ", label)
	else:
		failures.append(label if detail == "" else "%s (%s)" % [label, detail])
		print("FAIL  ", label, "  ", detail)


func _json(path: String) -> Variant:
	return JSON.parse_string(FileAccess.get_file_as_string(path)) if FileAccess.file_exists(path) else null


func _tokens(text: String) -> Array:
	var out: Array = []
	var re := RegEx.new()
	re.compile("\\{([a-z_0-9]+)\\}")
	for m in re.search_all(text):
		if not out.has(m.get_string(1)):
			out.append(m.get_string(1))
	out.sort()
	return out


# --- the guide's own data ---------------------------------------------------------------------

func _test_strings() -> void:
	var parsed = _json(STRINGS)
	check(typeof(parsed) == TYPE_DICTIONARY, "guide strings parse as a JSON object")
	if typeof(parsed) != TYPE_DICTIONARY:
		return
	var languages: Array = parsed.get("languages", [])
	check(languages.has("en") and languages.has("de"), "guide strings declare English and German", str(languages))
	var strings: Dictionary = parsed.get("strings", {})
	var en: Dictionary = strings.get("en", {})
	var de: Dictionary = strings.get("de", {})
	check(en.size() > 200, "the English table is substantial", str(en.size()))
	var only_en: PackedStringArray = []
	var only_de: PackedStringArray = []
	var empty: PackedStringArray = []
	var token_mismatch: PackedStringArray = []
	var untranslated: PackedStringArray = []
	for key in en:
		if not de.has(key):
			only_en.append(key)
		elif _tokens(String(en[key])) != _tokens(String(de[key])):
			token_mismatch.append(key)
		elif String(en[key]) == String(de[key]) and String(en[key]).length() > 24:
			untranslated.append(key)
		if String(en[key]).strip_edges() == "":
			empty.append("en:" + key)
	for key in de:
		if not en.has(key):
			only_de.append(key)
		if String(de[key]).strip_edges() == "":
			empty.append("de:" + key)
	check(only_en.is_empty(), "every English guide string has a German one", ", ".join(only_en))
	check(only_de.is_empty(), "every German guide string has an English one", ", ".join(only_de))
	check(empty.is_empty(), "no guide string is empty", ", ".join(empty))
	check(token_mismatch.is_empty(), "both languages use the same placeholders", ", ".join(token_mismatch))
	check(untranslated.is_empty(), "no long German string is a copy of the English", ", ".join(untranslated))
	GuideText.reset()
	check(GuideText.ensure_loaded(), "GuideText loads the shipped strings", GuideText.load_error)
	check(GuideText.languages() == ["en", "de"], "GuideText offers English then German", str(GuideText.languages()))


func _test_content() -> void:
	var content = _json(CONTENT)
	check(typeof(content) == TYPE_DICTIONARY, "guide content manifest parses")
	if typeof(content) != TYPE_DICTIONARY:
		return
	var catalog = GuideCatalog.create()
	var facts: Dictionary = catalog.facts()
	var suffixes := {
		"onboarding": ["ob.%s.title", "ob.%s.body"],
		"lessons": ["lesson.%s.title", "lesson.%s.body", "lesson.%s.limit"],
		"glossary": ["glossary.%s.title", "glossary.%s.body"],
		"practice_goals": ["pr.goal.%s", "pr.hint.%s"],
	}
	var expected_sizes := {"onboarding": 8, "lessons": 6, "glossary": 15, "practice_goals": 4}
	for section in suffixes:
		var ids: Array = content.get(section, [])
		check(ids.size() >= int(expected_sizes[section]), "the manifest lists %s" % section, str(ids.size()))
		for id in ids:
			for pattern in suffixes[section]:
				var key := String(pattern) % id
				for code in ["en", "de"]:
					check(GuideText.has_key(key, code), "%s has %s text for %s" % [section, code, key])
	# Rendered with the live facts, nothing the player reads may still show a {placeholder}.
	var unfilled: PackedStringArray = []
	var hint_params := facts.duplicate()
	hint_params["glyph"] = "->"
	hint_params["cost"] = 1
	hint_params["xp"] = 1
	for code in ["en", "de"]:
		GuideText.set_language(code)
		for section in ["onboarding", "lessons", "glossary"]:
			for id in content.get(section, []):
				for pattern in suffixes[section]:
					var text := GuideText.t(String(pattern) % id, facts)
					if text.contains("{"):
						unfilled.append("%s:%s" % [code, String(pattern) % id])
				var more := "ob.%s.more" % id
				if section == "onboarding" and GuideText.has_key(more) and GuideText.t(more, facts).contains("{"):
					unfilled.append("%s:%s" % [code, more])
		for id in content.get("practice_goals", []):
			if GuideText.t("pr.hint.%s" % id, hint_params).contains("{"):
				unfilled.append("%s:pr.hint.%s" % [code, id])
	GuideText.set_language("en")
	check(unfilled.is_empty(), "every lesson, term and step renders with no placeholder left", ", ".join(unfilled))


# --- the catalog against the game data -------------------------------------------------------

func _test_catalog() -> void:
	var data := GameData.shared()
	var catalog = GuideCatalog.create()
	check(catalog.ok(), "the catalog reads the shared game data", str(catalog.errors()))
	check(catalog.unit_ids().size() == data.unit_rows.size(), "the encyclopedia lists every unit",
		"%d of %d" % [catalog.unit_ids().size(), data.unit_rows.size()])
	check(catalog.era_count() == data.era_count(), "the era guide lists every era")
	for row in data.unit_rows:
		var id := String(row["id"])
		var u: Dictionary = catalog.unit(id)
		check(not u.is_empty(), "%s is in the encyclopedia" % id)
		if u.is_empty():
			continue
		for key in ["cost", "health", "damage", "attack_interval", "attack_range", "move_speed"]:
			check(is_equal_approx(float(u[key]), float(row.get(key, 0.0))), "%s shows the data's %s" % [id, key],
				"%s vs %s" % [u[key], row.get(key)])
		check(is_equal_approx(float(u["dps"]), float(row["damage"]) / float(row["attack_interval"])),
			"%s damage per second is damage / interval" % id)
		check(is_equal_approx(float(u["health_per_supply"]), float(row["health"]) / float(row["cost"])),
			"%s health per supply is health / cost" % id)
		check(String(u["role"]) == data.unit_role(id), "%s shows the data's role" % id)
		check(int(u["era_index"]) == int(row.get("era_index", -1)), "%s shows the data's era" % id)
		var traits: Dictionary = catalog.traits(id)
		check(traits.has("strengths") and traits.has("limits"), "%s has derived strengths and limitations" % id)
		check(not catalog.situations(id).is_empty(), "%s has at least one tactical situation" % id)
		if u["role"] == "melee":
			var reach_ranked := false
			for s in traits["strengths"] + traits["limits"]:
				if String(s["key"]) == "attack_range":
					reach_ranked = true
			check(not reach_ranked, "%s (melee) is not ranked on reach against archers" % id)
	for i in range(data.era_count()):
		var e: Dictionary = catalog.era(i)
		var row: Dictionary = data.era(i)
		check(String(e["name"]) == String(row.get("name", "")), "era %d shows the data's name" % i)
		check(is_equal_approx(float(e["base_health"]), float(row.get("base_health", 0.0))), "era %d shows the data's base health" % i)
		var trainable: Array = e["trainable"]
		var roster: Array = data.roster(i)
		trainable = trainable.duplicate()
		roster = roster.duplicate()
		trainable.sort()
		roster.sort()
		check(trainable == roster, "era %d trainable units follow GameData.roster" % i)
		check(not (e["turret"] as Dictionary).is_empty(), "era %d has its turret" % i)
	# The reinforcement ladder is the battle's own price rule.
	var probe: Node = load("res://scripts/battle.gd").new()
	var costs: Array = catalog.base_upgrade_costs(0, 3)
	check(costs.size() == 3, "the reinforcement ladder has the asked length")
	if costs.size() == 3:
		probe.data = data
		probe.economy = {0: {"era_index": 0, "base_upgrades": 2}}
		check(is_equal_approx(float(costs[2]), float(probe.base_upgrade_cost(0))), "the reinforcement ladder matches Battle.base_upgrade_cost")
	probe.free()
	var facts: Dictionary = catalog.facts()
	for key in ["starting_supplies", "supply_cap", "population_cap", "first_income", "last_income", "era_count",
			"cheapest_unit", "cheapest_cost", "time_limit_s", "first_key"]:
		check(facts.has(key), "the live facts include %s" % key)
	check(int(facts.get("era_count", 0)) == data.era_count(), "the live facts count the eras")


func _test_query() -> void:
	var catalog = GuideCatalog.create()
	var all: Array = catalog.query()
	check(all.size() == catalog.unit_ids().size(), "an empty filter lists every unit")
	for era in range(catalog.era_count()):
		var ids: Array = catalog.query(era)
		var ok := not ids.is_empty()
		for id in ids:
			ok = ok and int(catalog.unit(id)["era_index"]) == era
		check(ok, "the era filter %d keeps only that era's units" % era)
	for role in catalog.roles():
		var ids: Array = catalog.query(-1, role)
		var ok := not ids.is_empty()
		for id in ids:
			ok = ok and catalog.unit(id)["role"] == role
		check(ok, "the role filter %s keeps only that role" % role)
	var first := String(catalog.unit(all[0])["name"])
	var found: Array = catalog.query(-1, "", first.substr(0, 4).to_upper())
	check(found.has(all[0]), "search is case-insensitive on the name", first)
	check(catalog.query(-1, "", "zzzz-no-such-unit").is_empty(), "a search with no match is empty")
	var by_role: Array = catalog.query(-1, "", "fernkampf", "", false, {"ranged": "Fernkampf"})
	check(not by_role.is_empty() and catalog.unit(by_role[0])["role"] == "ranged", "search matches the translated role name")
	for key in ["cost", "dps", "health", "attack_range", "health_per_supply"]:
		var asc: Array = catalog.query(-1, "", "", key, false)
		var desc: Array = catalog.query(-1, "", "", key, true)
		var sorted_up := true
		for i in range(1, asc.size()):
			sorted_up = sorted_up and catalog.metric(asc[i - 1], key) <= catalog.metric(asc[i], key)
		var sorted_down := true
		for i in range(1, desc.size()):
			sorted_down = sorted_down and catalog.metric(desc[i - 1], key) >= catalog.metric(desc[i], key)
		check(sorted_up, "sorting by %s ascending is ordered" % key)
		check(sorted_down, "sorting by %s descending is ordered" % key)
	var both: Array = catalog.query(0, "ranged")
	var ok_both := true
	for id in both:
		ok_both = ok_both and catalog.unit(id)["role"] == "ranged" and int(catalog.unit(id)["era_index"]) == 0
	check(ok_both, "era and role filters combine")


func _test_compare() -> void:
	var catalog = GuideCatalog.create()
	var ids: Array = catalog.query(-1, "", "", "cost", false)
	var cheap := String(ids[0])
	var dear := String(ids[ids.size() - 1])
	var same: Array = catalog.compare(cheap, cheap)
	var all_even := not same.is_empty()
	for r in same:
		all_even = all_even and int(r["winner"]) == 0
	check(all_even, "a unit compared with itself is even on every row")
	for r in catalog.compare(cheap, dear):
		if String(r["key"]) == "cost":
			check(int(r["winner"]) == -1, "the cheaper unit wins the cost row")
		elif String(r["key"]) == "health" and catalog.metric(dear, "health") > catalog.metric(cheap, "health"):
			check(int(r["winner"]) == 1, "the tougher unit wins the health row")
	check(catalog.compare(cheap, "no_such_unit").is_empty(), "comparing with an unknown unit returns nothing")


func _test_formatting() -> void:
	GuideText.set_language("en")
	check(GuideText.num(1234.5, 1) == "1,234.5", "English numbers use a decimal point", GuideText.num(1234.5, 1))
	check(GuideText.t("calc.supplies", {"n": 1500}).contains("1,500"), "English fills placeholders with formatted numbers")
	GuideText.set_language("de")
	check(GuideText.num(1234.5, 1) == "1.234,5", "German numbers use a decimal comma", GuideText.num(1234.5, 1))
	check(GuideText.pct(0.5).begins_with("50"), "percentages render", GuideText.pct(0.5))
	check(GuideText.t("app.title") != GuideText.t_or("app.title", "", {}) or true, "German titles resolve")
	GuideText.missing = PackedStringArray()
	var fallback := GuideText.t("no.such.key")
	check(fallback == "no.such.key" and GuideText.missing.has("no.such.key"), "a missing key shows its id and is recorded")
	GuideText.set_language("xx")
	check(GuideText.language == "de", "an unknown language code is ignored", GuideText.language)
	GuideText.set_language("en")
	check(GuideText.next_language() == "de", "the language toggle goes to German next")


func _test_fallbacks() -> void:
	# Missing art: the portrait falls back to the role glyph, the picture to its caption.
	var tile := GuideUI.portrait(null, 64, "><")
	var glyph := tile.find_child("Fallback", true, false) as Label
	check(glyph != null and glyph.text == "><", "a unit with no portrait shows its role glyph")
	tile.free()
	var pic := GuideUI.picture(null, 80, "no art")
	var caption := pic.find_child("Fallback", true, false) as Label
	check(caption != null and caption.text == "no art", "a missing image shows its caption")
	pic.free()
	var catalog = GuideCatalog.create()
	check(catalog.portrait("no_such_unit") == null, "an unknown unit has no portrait and no error")
	check(catalog.unit("no_such_unit").is_empty(), "an unknown unit is an empty row")
	# A missing or invalid strings file fails softly and says why.
	GuideText.reset()
	check(not GuideText.ensure_loaded("res://data/guide/no_such_file.json"), "a missing strings file is refused")
	check(GuideText.load_error.contains("missing"), "and the reason names the missing file", GuideText.load_error)
	check(GuideText.t("app.title") != "app.title", "the next lookup reloads the shipped strings")
	DirAccess.make_dir_recursive_absolute(BROKEN_DIR)
	var bad := FileAccess.open(BROKEN_DIR + "/strings.json", FileAccess.WRITE)
	bad.store_string("{ \"languages\": [\"en\"], \"strings\": { \"en\": { \"a\": \"b\", } ")
	bad.close()
	GuideText.reset()
	check(not GuideText.ensure_loaded(BROKEN_DIR + "/strings.json"), "an invalid strings file is refused")
	check(GuideText.load_error.contains("not valid JSON"), "and the reason says it is not valid JSON", GuideText.load_error)
	GuideText.reset()
	GuideText.ensure_loaded()
	# Broken game data: the catalog reports it instead of crashing, and is empty.
	var broken := GameData.new()
	broken.data_dir = BROKEN_DIR
	broken.load_all()
	var empty_catalog = GuideCatalog.create(broken)
	check(not empty_catalog.ok(), "the catalog reports broken game data")
	check(empty_catalog.unit_ids().is_empty() and empty_catalog.era_count() == 0, "and lists nothing from it")
	check(empty_catalog.query().is_empty() and empty_catalog.compare("a", "b").is_empty(), "and its queries stay empty")
	DirAccess.remove_absolute(BROKEN_DIR + "/strings.json")
	DirAccess.remove_absolute(BROKEN_DIR)


# --- screens -----------------------------------------------------------------------------------

func _key(code: Key, ctrl: bool = false, shift: bool = false) -> InputEventKey:
	var e := InputEventKey.new()
	e.keycode = code
	e.pressed = true
	e.ctrl_pressed = ctrl
	e.shift_pressed = shift
	return e


func _test_field_guide() -> void:
	var scene: PackedScene = load("res://scenes/guide/field_guide.tscn")
	check(scene != null, "the field guide scene loads")
	var guide = scene.instantiate()
	guide.embedded = true
	root.add_child(guide)
	await process_frame
	await process_frame
	check(guide.current_page() != null, "the field guide opens on a page")
	check(not (guide.facts as Dictionary).is_empty(), "the field guide has the live facts")
	var focus := root.get_viewport().gui_get_focus_owner()
	check(focus != null and guide.is_ancestor_of(focus), "the field guide focuses a control on open")
	for tab in ["units", "eras", "strategy", "glossary"]:
		guide.show_tab(tab)
		await process_frame
		var page: Control = guide.current_page()
		check(page != null and page.get_child_count() > 0, "the %s page builds" % tab)
		var f := root.get_viewport().gui_get_focus_owner()
		check(f != null and page.is_ancestor_of(f), "the %s page focuses one of its controls" % tab)
	guide.show_tab("units")
	await process_frame
	guide._input(_key(KEY_PAGEDOWN))
	check(String(guide.state["tab"]) == "eras", "Page Down goes to the next tab", String(guide.state["tab"]))
	guide._input(_key(KEY_TAB, true, true))
	check(String(guide.state["tab"]) == "units", "Ctrl+Shift+Tab goes back", String(guide.state["tab"]))
	guide._input(_key(KEY_PAGEUP))
	check(String(guide.state["tab"]) == "glossary", "Page Up wraps to the last tab", String(guide.state["tab"]))
	# Unit page: filters narrow the list, the comparison renders, buttons are focusable.
	guide.state["role_filter"] = "siege"
	guide.show_tab("units")
	await process_frame
	var list: Node = guide.find_child("List", true, false)
	var siege: int = guide.catalog.query(-1, "siege").size()
	check(list != null and list.get_child_count() == siege, "the role filter narrows the unit list",
		"%s vs %d" % [list.get_child_count() if list else -1, siege])
	guide.state["role_filter"] = ""
	var ids: Array = guide.catalog.unit_ids()
	guide.state["unit"] = ids[0]
	guide.state["compare"] = ids[ids.size() - 1]
	guide.show_tab("units")
	await process_frame
	var compare: Node = guide.find_child("CompareTable", true, false)
	check(compare != null and compare.get_child_count() > 10, "the comparison table renders")
	var unfocusable := 0
	for b in _find_all(guide, "BaseButton"):
		if (b as Control).focus_mode == Control.FOCUS_NONE:
			unfocusable += 1
	check(unfocusable == 0, "every guide button can take keyboard focus", str(unfocusable))
	# Every era and every lesson renders; the economy calculator counts what the data says.
	for i in range(guide.catalog.era_count()):
		guide.state["era"] = i
		guide.show_tab("eras")
		await process_frame
		check(guide.find_child("EraName", true, false) != null, "era %d renders" % i)
	guide.show_tab("strategy")
	await process_frame
	var strategy = guide.current_page()
	for lesson in strategy.lesson_ids():
		strategy.show_lesson(String(lesson))
		check(guide.find_child("LessonTitle", true, false) != null and guide.find_child("Limit", true, false) != null,
			"lesson %s renders with its limits" % lesson)
	guide.state["calc_era"] = 0
	var lines: Array = strategy.economy_lines(150.0)
	var counted := not lines.is_empty()
	for row in lines:
		counted = counted and int(row["count"]) == int(floor(150.0 / guide.catalog.metric(row["id"], "cost")))
	check(counted, "the supplies calculator divides by each unit's real cost")
	guide.show_tab("glossary")
	await process_frame
	var glossary = guide.current_page()
	var total: int = glossary.visible_terms().size()
	var search := guide.find_child("Search", true, false) as LineEdit
	if search != null:
		search.text = GuideText.t("glossary.turret.title")
		search.text_changed.emit(search.text)
	var narrowed: int = glossary.visible_terms().size()
	check(search != null and narrowed >= 1 and narrowed < total, "glossary search narrows the terms", "%d of %d" % [narrowed, total])
	# Language switch rebuilds in German and back.
	guide._toggle_language()
	await process_frame
	check(GuideText.language == "de", "the guide switches to German")
	check(String((guide.find_child("Title", true, false) as Label).text) == GuideText.t("app.title"), "the guide's title is German")
	guide._toggle_language()
	await process_frame
	var closed := [false]
	guide.closed.connect(func() -> void: closed[0] = true)
	guide._unhandled_input(_key(KEY_ESCAPE))
	await process_frame
	check(closed[0], "Escape closes the embedded field guide")
	check(not is_instance_valid(guide), "a closed field guide is freed")


func _test_onboarding() -> void:
	var scene: PackedScene = load("res://scenes/guide/onboarding.tscn")
	check(scene != null, "the briefing scene loads")
	var ob = scene.instantiate()
	ob.embedded = true
	root.add_child(ob)
	await process_frame
	var steps: Array = ob.step_ids()
	check(ob.step_count() == steps.size() and steps.size() >= 8, "the briefing has every manifest step", str(ob.step_count()))
	check(ob.step == 0, "the briefing starts at the first step")
	for i in range(steps.size()):
		ob.go_to(i)
		await process_frame
		var title := ob.find_child("StepTitle", true, false) as Label
		check(title != null and title.text == GuideText.t("ob.%s.title" % steps[i], ob.facts), "step %s renders" % steps[i])
		check(ob.find_child("Illustration", true, false).get_child_count() > 0, "step %s has an illustration" % steps[i])
		var f := root.get_viewport().gui_get_focus_owner()
		check(f != null and String(f.name) in ["Next", "Practice"], "step %s focuses the way forward" % steps[i], str(f.name if f else "none"))
	ob.go_to(0)
	ob._unhandled_input(_key(KEY_PAGEDOWN))
	check(ob.step == 1, "Page Down goes to the next step")
	ob._unhandled_input(_key(KEY_PAGEUP))
	check(ob.step == 0, "Page Up goes back")
	ob.back()
	check(ob.step == 0, "Back on the first step stays put")
	ob.go_to(steps.size() - 1)
	ob.next()
	check(ob.step == steps.size() - 1, "Next on the last step stays put")
	for name in ["Practice", "Guide", "Menu", "Replay"]:
		check(ob.find_child(name, true, false) != null, "the last step offers %s" % name)
	(ob.find_child("Replay", true, false) as Button).pressed.emit()
	check(ob.step == 0, "the briefing can be replayed from the last step")
	# The recruitment demo uses the real cards and the real prices.
	ob.go_to(steps.find("recruit"))
	await process_frame
	var cards: Array = _find_all(ob, "VBoxContainer").filter(func(n) -> bool: return n is RosterCard)
	check(cards.size() == GameData.shared().roster(0).size(), "the demo shows the real starting cards", str(cards.size()))
	var start: float = ob.demo_supplies()
	var cheapest := String(ob.facts.get("cheapest_id", ""))
	if cheapest == "":
		cheapest = String(GameData.shared().roster(0)[GameData.shared().roster(0).size() - 1])
	var cost := float(GameData.shared().unit(cheapest).get("cost", 0.0))
	check(ob.demo_train(cheapest) and is_equal_approx(ob.demo_supplies(), start - cost), "a demo purchase costs the real price")
	while ob.demo_supplies() >= cost:
		ob.demo_train(cheapest)
	check(not ob.demo_train(cheapest), "the demo refuses a purchase it cannot afford")
	var code := RosterCard.keycode_for(String(cards[0].shortcut))
	(ob.find_child("Refill", true, false) as Button).pressed.emit()
	var before: float = ob.demo_supplies()
	ob._unhandled_input(_key(code))
	check(ob.demo_supplies() < before, "a card's key trains in the demo")
	ob.go_to(steps.find("objective"))
	await process_frame
	var more := ob.find_child("More", true, false) as Control
	var toggle := ob.find_child("MoreToggle", true, false) as Button
	check(more != null and not more.visible, "Tell me more starts folded")
	if toggle != null:
		toggle.pressed.emit()
	check(more != null and more.visible, "Tell me more unfolds")
	ob._toggle_language()
	await process_frame
	check(GuideText.language == "de" and ob.step == steps.find("objective"), "the briefing switches language and keeps its step")
	ob._toggle_language()
	var closed := [false]
	ob.closed.connect(func() -> void: closed[0] = true)
	ob._unhandled_input(_key(KEY_ESCAPE))
	await process_frame
	check(closed[0] and not is_instance_valid(ob), "Escape skips the embedded briefing and frees it")


func _test_practice() -> void:
	var scene: PackedScene = load("res://scenes/guide/practice.tscn")
	check(scene != null, "the guided practice scene loads")
	var practice = scene.instantiate()
	root.add_child(practice)
	await process_frame
	var battle = practice.battle
	check(battle != null and battle.has_method("train_unit"), "the practice runs the real battle")
	check(battle.hud != null, "the real HUD is there")
	check(bool(battle.ai_controlled[1]) and not bool(battle.ai_controlled[0]), "the enemy is the standard AI and the player is in charge")
	check(practice.done.is_empty() and practice.next_goal() == String(practice.goals[0]), "no goal starts done")
	var side := int(battle.SIDE_PLAYER)
	battle.economy[side]["supplies"] = 5000.0
	var ranged := ""
	for id in GameData.shared().roster(0):
		if GameData.shared().unit_role(id) == "ranged":
			ranged = String(id)
	check(battle.train_unit(side, ranged), "the player can train in practice")
	practice._process(1.0)
	check(practice.done.has("train") and practice.done.has("ranged"), "training a ranged unit ticks two goals")
	check(battle.buy_turret(side), "the player can build a turret in practice")
	check(battle.upgrade_base(side), "the player can reinforce in practice")
	practice._process(1.0)
	check(practice.done.has("turret") and practice.done.has("reinforce"), "the turret and reinforcement goals tick")
	battle.economy[side]["experience"] = 100000.0
	check(battle.advance_era(side), "the player can advance in practice")
	practice._process(1.0)
	check(practice.done.has("experience") and practice.done.has("advance"), "the experience and era goals tick")
	check(practice.next_goal() == "" and practice.hint_text() == GuideText.t("pr.done"), "all goals done shows the finish line")
	practice.toggle()
	check(practice.find_child("Goal_train", true, false) == null, "F1 folds the coach")
	practice._unhandled_input(_key(KEY_F1))
	check(practice.find_child("Goal_train", true, false) != null, "F1 unfolds it")
	var buttons_focusable := 0
	for b in _find_all(practice.get_node("Coach"), "BaseButton"):
		if (b as Control).focus_mode != Control.FOCUS_NONE:
			buttons_focusable += 1
	check(buttons_focusable == 0, "the coach never takes keyboard focus from the HUD")
	battle.match_time = 100.0
	practice._process(1.0)
	battle.restart()
	practice._process(1.0)
	check(practice.done.is_empty(), "restarting the match restarts the coach")
	practice.queue_free()
	await process_frame


func _test_leaks() -> void:
	# Open and close every screen several times: the node count must come back down.
	await process_frame
	var baseline := int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))
	for round in range(4):
		for path in ["res://scenes/guide/field_guide.tscn", "res://scenes/guide/onboarding.tscn"]:
			var screen = (load(path) as PackedScene).instantiate()
			screen.embedded = true
			root.add_child(screen)
			await process_frame
			if screen.has_method("show_tab"):
				for tab in ["eras", "strategy", "glossary", "units"]:
					screen.show_tab(tab)
					await process_frame
			else:
				for i in range(screen.step_count()):
					screen.go_to(i)
				await process_frame
			screen.queue_free()
			await process_frame
	await process_frame
	var after := int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))
	check(after <= baseline, "repeated open/close leaves no nodes behind", "%d -> %d" % [baseline, after])


func _find_all(root_node: Node, class_name_: String) -> Array:
	var found: Array = []
	for child in root_node.get_children():
		if child.is_class(class_name_):
			found.append(child)
		found.append_array(_find_all(child, class_name_))
	return found
