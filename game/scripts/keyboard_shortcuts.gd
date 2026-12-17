extends RefCounted

## Canonical battle keyboard map (crunch contract, 2026-12-16). The HUD dispatches these
## actions and the briefing renders its key table from the same rows, so help cannot drift.
const BINDINGS := {
	"train_1": KEY_1, "train_2": KEY_2, "train_3": KEY_3, "train_4": KEY_4,
	"turret_1": KEY_Q, "turret_2": KEY_W, "turret_3": KEY_T, "sell": KEY_E,
	"speed_down": KEY_MINUS, "speed_up": KEY_EQUAL,
	"pause": KEY_SPACE, "advance": KEY_ENTER,
	"reinforce": KEY_B, "effects": KEY_V, "fullscreen": KEY_F11,
}

const KEY_LABELS := {
	KEY_1: "1", KEY_2: "2", KEY_3: "3", KEY_4: "4",
	KEY_Q: "Q", KEY_W: "W", KEY_T: "T", KEY_E: "E",
	KEY_MINUS: "-", KEY_EQUAL: "+", KEY_SPACE: "Space", KEY_ENTER: "Enter",
	KEY_B: "B", KEY_V: "V", KEY_F11: "F11",
}

const HELP_ACTIONS := [
	[["train_1", "train_2", "train_3", "train_4"], "ctl.train"],
	[["turret_1", "turret_2", "turret_3"], "ctl.turrets"],
	[["sell"], "ctl.sell"],
	[["speed_down", "speed_up"], "ctl.speed"],
	[["pause"], "ctl.pause"],
	[["advance"], "ctl.advance"],
	[["reinforce"], "ctl.b"],
	[["effects"], "ctl.v"],
	[["fullscreen"], "ctl.fullscreen"],
]


static func bindings() -> Dictionary:
	return BINDINGS.duplicate()


static func key_label(action: String) -> String:
	return String(KEY_LABELS.get(int(BINDINGS[action]), "?"))


static func help_rows() -> Array:
	var rows: Array = []
	for entry in HELP_ACTIONS:
		var actions: Array = entry[0]
		var labels: Array = []
		for action in actions:
			labels.append(key_label(String(action)))
		rows.append({"actions": actions, "key": " / ".join(labels), "text_id": entry[1]})
	return rows
