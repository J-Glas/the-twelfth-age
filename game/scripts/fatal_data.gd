extends Control

## The screen a data failure puts in front of the player instead of a match (REQ-H05).
##
## A missing or unreadable file under `res://data/` used to leave the game running on zeroed
## values: no eras, no roster, a battle that started and did nothing. This is the other
## ending, and the only one: the menu offers no Play button when it is shown, and the
## battlefield never builds one.
##
## It is built in code rather than as a scene on purpose. It has to work in the exported
## build, where the test harness is not packed, and a checker that reports a missing file
## must not itself be a missing file.

const INK := Color(0.94, 0.90, 0.88)
const DIM := Color(0.66, 0.64, 0.66)
const WARN := Color(1.0, 0.52, 0.42)
const PANEL := Color(0.09, 0.07, 0.08)

## The screen names the first failures in full and counts the rest: a list that runs off the
## viewport hides the very information it exists to show.
const MAX_DETAILS := 10

var reason: String = ""
var details: PackedStringArray = PackedStringArray()


func show_failure(reason_text: String, details_text: PackedStringArray) -> void:
	## Build the screen. Call it before or after adding it to the tree; nothing here needs a
	## running scene.
	name = "FatalDataScreen"
	reason = reason_text
	details = details_text
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	_build()


func _build() -> void:
	var backdrop := ColorRect.new()
	backdrop.name = "Backdrop"
	backdrop.color = PANEL
	backdrop.mouse_filter = Control.MOUSE_FILTER_IGNORE
	backdrop.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(backdrop)

	var box := VBoxContainer.new()
	box.name = "Box"
	box.position = Vector2(120, 120)
	box.size = Vector2(1040, 480)
	box.add_theme_constant_override("separation", 12)
	add_child(box)

	var title := Label.new()
	title.name = "FatalTitle"
	title.text = "DATA ERROR"
	title.add_theme_font_size_override("font_size", 52)
	title.add_theme_color_override("font_color", WARN)
	box.add_child(title)

	var lead := Label.new()
	lead.name = "FatalReason"
	lead.text = reason
	lead.add_theme_font_size_override("font_size", 20)
	lead.add_theme_color_override("font_color", INK)
	box.add_child(lead)

	var heading := Label.new()
	heading.name = "FatalHeading"
	heading.text = "%d data %s could not be read:" % [details.size(),
		"file" if details.size() == 1 else "files"]
	heading.add_theme_font_size_override("font_size", 16)
	heading.add_theme_color_override("font_color", DIM)
	box.add_child(heading)

	var shown := mini(details.size(), MAX_DETAILS)
	for i in range(shown):
		var line := Label.new()
		line.name = "FatalDetail%d" % i
		line.text = "  - %s" % String(details[i])
		line.add_theme_font_size_override("font_size", 15)
		line.add_theme_color_override("font_color", INK)
		box.add_child(line)
	if details.size() > shown:
		var rest := Label.new()
		rest.name = "FatalDetailMore"
		rest.text = "  ... and %d more" % (details.size() - shown)
		rest.add_theme_font_size_override("font_size", 15)
		rest.add_theme_color_override("font_color", DIM)
		box.add_child(rest)

	var advice := Label.new()
	advice.name = "FatalAdvice"
	advice.text = ("The game reads eras, units, structures and balance from game/data/.\n"
		+ "Restore those files from a complete copy of the build; this is a data\n"
		+ "fault, not a crash in the game itself.")
	advice.add_theme_font_size_override("font_size", 14)
	advice.add_theme_color_override("font_color", DIM)
	box.add_child(advice)

	var quit := Button.new()
	quit.name = "FatalQuit"
	quit.text = "Quit"
	quit.custom_minimum_size = Vector2(160, 40)
	quit.add_theme_font_size_override("font_size", 18)
	quit.pressed.connect(_quit)
	box.add_child(quit)


func _quit() -> void:
	var tree := get_tree()
	if tree != null:
		tree.quit(1)
