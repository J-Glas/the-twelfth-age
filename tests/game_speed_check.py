"""Game-speed contract (crunch 2026-12-16): 13 steps from 1.00 to 4.00 in 0.25.

The contract under test lives in game/scripts/battle.gd:

  * ``set_game_speed(value: float)`` snaps to the nearest 0.25 step and clamps to
    [1.00, 4.00]; it returns the applied speed and emits ``game_speed_changed``
    only when the applied value actually changes.
  * ``game_speed_steps()`` enumerates exactly the 13 steps.
  * ``speed_up()`` / ``speed_down()`` move one step and saturate at the bounds.
  * The +/- shortcuts (KEY_EQUAL / KEY_KP_ADD and KEY_MINUS / KEY_KP_SUBTRACT)
    reach the same steppers through ``_unhandled_input``.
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
\t}))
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


def main() -> int:
    check_source()
    check_dynamic()
    return finish("game_speed")


if __name__ == "__main__":
    sys.exit(main())
