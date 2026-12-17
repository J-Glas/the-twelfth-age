"""Game-speed contract (crunch 2026-12-16): 13 steps from 1.00 to 4.00 in 0.25.

The contract under test lives in game/scripts/battle.gd:

  * ``set_game_speed(value: float)`` snaps to the nearest 0.25 step and clamps to
    [1.00, 4.00]; it returns the applied speed and emits ``game_speed_changed``
    only when the applied value actually changes.
  * ``game_speed_steps()`` enumerates exactly the 13 steps.
  * ``speed_up()`` / ``speed_down()`` move one step and saturate at the bounds.
  * The +/- shortcuts (KEY_PLUS / KEY_EQUAL / KEY_KP_ADD and KEY_MINUS /
    KEY_KP_SUBTRACT, or unicode '+'/'-') reach the same steppers through
    ``_unhandled_input``; Shift is allowed, Ctrl/Alt/Meta chords and any input
    after the match ended are ignored, and a key whose glossed keycode is some
    other key (e.g. German ``ß`` on the physical '-' key) never steps.
  * The applied speed stays mirrored on ``time_scale``, which ``_process``
    multiplies into the delta handed to ``step()`` - so pacing/AI timers keep
    consuming simulation time and nothing switches the engine-global clock.

Static source checks run first; the dynamic half writes a throwaway probe
script, runs it headless, and removes it. Run:

    python tests/game_speed_check.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from checklib import ROOT, SCRIPTS, check, finish, run_godot  # noqa: E402

BATTLE = SCRIPTS / "battle.gd"
PROBE = ROOT / "game" / "tests" / "game_speed_probe.gd"
PROBE_UID = ROOT / "game" / "tests" / "game_speed_probe.gd.uid"

EXPECTED_STEPS = [1.0 + 0.25 * i for i in range(13)]

PROBE_SOURCE = '''extends SceneTree

func _key(code: int) -> InputEventKey:
\tvar ev := InputEventKey.new()
\tev.keycode = code
\tev.pressed = true
\treturn ev

func _key_full(code: int, phys: int, uni: int = 0) -> InputEventKey:
\tvar ev := InputEventKey.new()
\tev.keycode = code
\tev.physical_keycode = phys
\tev.unicode = uni
\tev.pressed = true
\treturn ev

func _init() -> void:
\tvar battle = Battle.new()
\tvar missing: Array = []
\tfor method in ["set_game_speed", "game_speed", "game_speed_steps", "speed_up", "speed_down"]:
\t\tif not battle.has_method(method):
\t\t\tmissing.append(method)
\tif not battle.has_signal("game_speed_changed"):
\t\tmissing.append("signal game_speed_changed")
\tif not missing.is_empty():
\t\tprint("GAMESPEED " + JSON.stringify({"missing": missing}))
\t\tbattle.free()
\t\tquit()
\t\treturn
\tvar emitted: Array = []
\tbattle.game_speed_changed.connect(func(speed: float) -> void: emitted.append(speed))
\tvar ups: Array = []
\tfor i in range(15):
\t\tups.append(battle.speed_up())
\tvar downs: Array = []
\tfor i in range(15):
\t\tdowns.append(battle.speed_down())
\tbattle.set_game_speed(1.0)
\temitted.clear()
\tbattle.set_game_speed(1.5)
\tbattle.set_game_speed(1.5)
\tbattle.set_game_speed(2.0)
\tvar signal_values: Array = emitted.duplicate()
\tbattle.set_game_speed(1.0)
\tbattle._unhandled_input(_key(KEY_EQUAL))
\tbattle._unhandled_input(_key(KEY_EQUAL))
\tbattle._unhandled_input(_key(KEY_KP_ADD))
\tvar after_plus: float = battle.game_speed()
\tbattle._unhandled_input(_key(KEY_MINUS))
\tbattle._unhandled_input(_key(KEY_MINUS))
\tbattle._unhandled_input(_key(KEY_MINUS))
\tbattle._unhandled_input(_key(KEY_KP_SUBTRACT))
\tvar after_minus: float = battle.game_speed()
\tbattle._unhandled_input(_key_full(KEY_PLUS, KEY_BRACKETRIGHT))
\tvar after_key_plus: float = battle.game_speed()
\tbattle._unhandled_input(_key_full(KEY_NONE, KEY_BRACKETRIGHT, 43))
\tvar after_unicode_plus: float = battle.game_speed()
\tbattle._unhandled_input(_key_full(KEY_NONE, KEY_SLASH, 45))
\tvar after_unicode_minus: float = battle.game_speed()
\tvar shift_ev := _key_full(KEY_EQUAL, KEY_EQUAL, 43)
\tshift_ev.shift_pressed = true
\tbattle._unhandled_input(shift_ev)
\tvar after_shift_plus: float = battle.game_speed()
\tbattle.set_game_speed(2.0)
\tbattle._unhandled_input(_key_full(0x00DF, KEY_MINUS, 0x00DF))
\tbattle._unhandled_input(_key_full(0x00B4, KEY_EQUAL, 0x00B4))
\tvar after_hijack: float = battle.game_speed()
\tbattle.set_game_speed(1.0)
\tvar ctrl_ev := _key_full(KEY_EQUAL, KEY_EQUAL, 43)
\tctrl_ev.ctrl_pressed = true
\tbattle._unhandled_input(ctrl_ev)
\tvar alt_ev := _key_full(KEY_EQUAL, KEY_EQUAL, 43)
\talt_ev.alt_pressed = true
\tbattle._unhandled_input(alt_ev)
\tvar meta_ev := _key_full(KEY_EQUAL, KEY_EQUAL, 43)
\tmeta_ev.meta_pressed = true
\tbattle._unhandled_input(meta_ev)
\tvar after_modified: float = battle.game_speed()
\tbattle.set_game_speed(2.0)
\tvar ctrl_minus_ev := _key_full(KEY_MINUS, KEY_MINUS, 45)
\tctrl_minus_ev.ctrl_pressed = true
\tbattle._unhandled_input(ctrl_minus_ev)
\tvar after_ctrl_minus: float = battle.game_speed()
\tbattle.set_game_speed(2.0)
\tbattle.ended = true
\tbattle._unhandled_input(_key(KEY_EQUAL))
\tbattle._unhandled_input(_key_full(KEY_PLUS, KEY_BRACKETRIGHT, 43))
\tbattle._unhandled_input(_key(KEY_MINUS))
\tvar after_ended: float = battle.game_speed()
\tbattle.ended = false
\tbattle.set_game_speed(2.0)
\tvar nan_result: float = battle.set_game_speed(NAN)
\tbattle.set_game_speed(2.0)
\tvar inf_result: float = battle.set_game_speed(INF)
\tbattle.set_game_speed(2.0)
\tvar neg_inf_result: float = battle.set_game_speed(-INF)
\tprint("GAMESPEED " + JSON.stringify({
\t\t"steps": battle.game_speed_steps(),
\t\t"default": battle.game_speed(),
\t\t"time_scale_mirror": battle.time_scale,
\t\t"ups": ups,
\t\t"downs": downs,
\t\t"clamp_low": battle.set_game_speed(0.0),
\t\t"clamp_high": battle.set_game_speed(99.0),
\t\t"snap_up": battle.set_game_speed(1.13),
\t\t"snap_down": battle.set_game_speed(1.12),
\t\t"signal_values": signal_values,
\t\t"after_plus": after_plus,
\t\t"after_minus": after_minus,
\t\t"after_key_plus": after_key_plus,
\t\t"after_unicode_plus": after_unicode_plus,
\t\t"after_unicode_minus": after_unicode_minus,
\t\t"after_shift_plus": after_shift_plus,
\t\t"after_hijack": after_hijack,
\t\t"after_modified": after_modified,
\t\t"after_ctrl_minus": after_ctrl_minus,
\t\t"after_ended": after_ended,
\t\t"nan_result": nan_result,
\t\t"inf_result": inf_result,
\t\t"neg_inf_result": neg_inf_result,
\t}))
\tbattle.free()
\tquit()
'''


def check_source() -> None:
    src = BATTLE.read_text(encoding="utf-8")
    check(re.search(r"^signal game_speed_changed\(speed: float\)", src, re.M) is not None,
          "battle.gd declares signal game_speed_changed(speed)")
    check(re.search(r"^func set_game_speed\(\w+: float\)", src, re.M) is not None,
          "battle.gd declares set_game_speed(float)")
    check(re.search(r"^func speed_up\(\)", src, re.M) is not None
          and re.search(r"^func speed_down\(\)", src, re.M) is not None,
          "battle.gd declares speed_up()/speed_down()")
    check(re.search(r"GAME_SPEED_MIN\s*:=\s*1\.0\b", src) is not None,
          "GAME_SPEED_MIN is 1.0")
    check(re.search(r"GAME_SPEED_MAX\s*:=\s*4\.0\b", src) is not None,
          "GAME_SPEED_MAX is 4.0")
    check(re.search(r"GAME_SPEED_STEP\s*:=\s*0\.25\b", src) is not None,
          "GAME_SPEED_STEP is 0.25")
    check(re.search(r"Engine\.time_scale\s*=", src) is None,
          "battle.gd never assigns the engine-global time scale")
    check("delta * maxf(time_scale" in src,
          "_process still scales the step delta by time_scale")
    check("not key.ctrl_pressed" in src and "not key.alt_pressed" in src
          and "not key.meta_pressed" in src,
          "_unhandled_input ignores Ctrl/Alt/Meta-modified speed presses")
    check("var code: int = key.keycode if key.keycode != KEY_NONE "
          "else key.physical_keycode" in src,
          "_unhandled_input trusts the glossed keycode over the physical code")
    check("code in [KEY_PLUS, KEY_EQUAL, KEY_KP_ADD] or key.unicode == 43" in src
          and "code in [KEY_MINUS, KEY_KP_SUBTRACT] or key.unicode == 45" in src,
          "_unhandled_input accepts KEY_PLUS and unicode +/- as speed presses")


def near_list(got: object, want: list[float]) -> bool:
    return (isinstance(got, list) and len(got) == len(want)
            and all(abs(float(a) - b) < 1e-9 for a, b in zip(got, want)))


def check_dynamic() -> None:
    PROBE.write_text(PROBE_SOURCE, encoding="utf-8")
    try:
        output = run_godot(["--script", "res://tests/game_speed_probe.gd"])
    finally:
        PROBE.unlink(missing_ok=True)
        PROBE_UID.unlink(missing_ok=True)
    line = next((s for s in output.splitlines() if s.startswith("GAMESPEED ")), "")
    check(bool(line), "probe printed a GAMESPEED line")
    if not line:
        return
    data = json.loads(line[len("GAMESPEED "):])
    check("missing" not in data, "battle.gd exposes the whole game-speed API",
          str(data.get("missing", "")))
    if "missing" in data:
        return
    check(near_list(data["steps"], EXPECTED_STEPS),
          "game_speed_steps() enumerates exactly 13 steps 1.00..4.00 by 0.25",
          str(data["steps"]))
    check(abs(float(data["default"]) - 1.0) < 1e-9, "default speed is 1.00")
    check(abs(float(data["time_scale_mirror"]) - float(data["default"])) < 1e-9,
          "time_scale mirrors game_speed()")
    check(near_list(data["ups"], EXPECTED_STEPS[1:] + [4.0, 4.0, 4.0]),
          "speed_up() cycles to 4.00 and clamps there", str(data["ups"]))
    check(near_list(data["downs"], list(reversed(EXPECTED_STEPS[:-1])) + [1.0, 1.0, 1.0]),
          "speed_down() cycles to 1.00 and clamps there", str(data["downs"]))
    check(abs(float(data["clamp_low"]) - 1.0) < 1e-9, "set_game_speed(0) clamps to 1.00")
    check(abs(float(data["clamp_high"]) - 4.0) < 1e-9, "set_game_speed(99) clamps to 4.00")
    check(abs(float(data["snap_up"]) - 1.25) < 1e-9, "set_game_speed(1.13) snaps to 1.25")
    check(abs(float(data["snap_down"]) - 1.0) < 1e-9, "set_game_speed(1.12) snaps to 1.00")
    check(near_list(data["signal_values"], [1.5, 2.0]),
          "game_speed_changed fires once per actual change", str(data["signal_values"]))
    check(abs(float(data["after_plus"]) - 1.75) < 1e-9,
          "+ key (and keypad +) steps up through _unhandled_input", str(data["after_plus"]))
    check(abs(float(data["after_minus"]) - 1.0) < 1e-9,
          "- key (and keypad -) steps down and clamps at 1.00", str(data["after_minus"]))
    check(abs(float(data["after_key_plus"]) - 1.25) < 1e-9,
          "KEY_PLUS steps up even when the physical key is KEY_BRACKETRIGHT",
          str(data["after_key_plus"]))
    check(abs(float(data["after_unicode_plus"]) - 1.5) < 1e-9,
          "unicode '+' steps up when keycode/physical code do not gloss '+'",
          str(data["after_unicode_plus"]))
    check(abs(float(data["after_unicode_minus"]) - 1.25) < 1e-9,
          "unicode '-' steps down when keycode/physical code do not gloss '-'",
          str(data["after_unicode_minus"]))
    check(abs(float(data["after_shift_plus"]) - 1.5) < 1e-9,
          "Shift+= still steps up (Shift stays allowed)", str(data["after_shift_plus"]))
    check(abs(float(data["after_hijack"]) - 2.0) < 1e-9,
          "physical '-'/'=' keys glossed as another key (ß/´) never step",
          str(data["after_hijack"]))
    check(abs(float(data["after_modified"]) - 1.0) < 1e-9,
          "Ctrl/Alt/Meta-modified '+' presses are ignored", str(data["after_modified"]))
    check(abs(float(data["after_ctrl_minus"]) - 2.0) < 1e-9,
          "Ctrl-modified '-' press is ignored", str(data["after_ctrl_minus"]))
    check(abs(float(data["after_ended"]) - 2.0) < 1e-9,
          "speed keys are ignored once the match has ended", str(data["after_ended"]))
    check(abs(float(data["nan_result"]) - 1.0) < 1e-9,
          "set_game_speed(NAN) falls back to 1.00", str(data["nan_result"]))
    check(abs(float(data["inf_result"]) - 1.0) < 1e-9,
          "set_game_speed(INF) falls back to 1.00", str(data["inf_result"]))
    check(abs(float(data["neg_inf_result"]) - 1.0) < 1e-9,
          "set_game_speed(-INF) falls back to 1.00", str(data["neg_inf_result"]))


def main() -> int:
    check_source()
    check_dynamic()
    return finish("game_speed")


if __name__ == "__main__":
    sys.exit(main())
