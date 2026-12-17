"""Deterministic checks for the era-advance player feedback (task-41, REQ-I04).

PR #29 made an era advance cost experience only; this task adds the player-facing
feedback on top of master without touching that logic: a banner, a sound cue and an
event-log entry, all fired from the battle's `era_advanced` signal.

There is no Godot binary in every environment this runs in, so - like
tests/controller_check.py - this suite checks the real code statically: it reads
the GDScript sources and the JSON data and asserts the UI/event code path is wired:

  * battle.gd declares `era_advanced` and emits it from `advance_era` only after the
    era index actually moved (the signal means "reached", not "affordable")
  * hud.gd connects the signal to `_on_era_advanced`
  * `_on_era_advanced` raises the celebration banner for the player and the smaller
    warning for the enemy (issue #235), sets the era texts/symbol, takes the duration
    from the data, and appends a stamped line to the event log - for both sides
  * the "era" sound cue is played by the battle itself, exactly once:
    `advance_era()` calls `_spawn_era_change()`, and `_spawn_era_change()` calls
    `_audio.play("era")`; the HUD handler must not duplicate that call
  * the event log exists (`EventLog` container, capped at EVENT_LOG_LINES, newest line
    moved to the top with `move_child(line, 0)`), sits in the upper HUD margin
    outside the open lane, and the banner takes itself away when its timer expires
  * the "era" cue resolves to real files: era-scoped variants in
    game/data/audio_cues.json exist on disk, and the legacy fallback
    game/assets/audio/era_advance.wav exists
  * balance.json declares `presentation.era_banner_seconds` and ages.json has a named
    era 1 with a finite `advance_experience`, so a default match can actually reach
    the moment this feedback is for
  * the HUD handler never calls `advance_era` itself: the UI reads the event, it does
    not write the rule (scope: no changes to the XP/advance logic)

    python tests/era_feedback_check.py

Prints one JSON line: {"suite": "era_feedback", "status": ..., "checks": N, "failed": [...]}
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BATTLE = ROOT / "game" / "scripts" / "battle.gd"
HUD = ROOT / "game" / "scripts" / "hud.gd"
AUDIO_DIRECTOR = ROOT / "game" / "scripts" / "audio_director.gd"
AUDIO_CUES = ROOT / "game" / "data" / "audio_cues.json"
BALANCE = ROOT / "game" / "data" / "balance.json"
AGES = ROOT / "game" / "data" / "ages.json"

CHECKS = 0
FAILED: list[str] = []


def expect(condition: object, message: str) -> None:
    global CHECKS
    CHECKS += 1
    if not condition:
        FAILED.append(message)


def read(path: Path) -> str:
    if not path.is_file():
        expect(False, f"missing file: {path.relative_to(ROOT)}")
        return ""
    return path.read_text(encoding="utf-8")


def read_json(path: Path) -> dict:
    text = read(path)
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        expect(False, f"{path.relative_to(ROOT)} is not valid JSON: {exc}")
        return {}


def func_body(source: str, name: str) -> str:
    """The body of a top-level GDScript `func name(...)` block, by indentation."""
    lines = source.splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith(f"func {name}(")), -1)
    if start < 0:
        return ""
    body: list[str] = []
    for line in lines[start + 1:]:
        if re.match(r"^(func |class |const |var |signal |@)", line):
            break
        body.append(line)
    return "\n".join(body)


def main() -> int:
    battle = read(BATTLE)
    hud = read(HUD)
    director = read(AUDIO_DIRECTOR)

    # --- The simulation announces the era change, and only when it happened. ---
    expect(re.search(r"signal era_advanced\(side: int, era_index: int\)", battle) is not None,
           "battle.gd declares no `era_advanced(side, era_index)` signal")
    advance = func_body(battle, "advance_era")
    expect(advance != "", "battle.gd has no advance_era()")
    expect("era_advanced.emit(" in advance,
           "advance_era() never emits era_advanced")
    bump_at = advance.find('economy[side]["era_index"]')
    emit_at = advance.find("era_advanced.emit(")
    expect(0 <= bump_at < emit_at,
           "era_advanced is emitted before the era index moves (signal would mean 'affordable')")

    # --- The HUD is connected to the signal. ---
    expect("battle.era_advanced.connect(_on_era_advanced)" in hud,
           "hud.gd never connects battle.era_advanced to _on_era_advanced")

    # --- The banner: shown, labelled, and it takes itself away (issue #235). ---
    handler = func_body(hud, "_on_era_advanced")
    expect(handler != "", "hud.gd has no _on_era_advanced()")
    expect("_show_era_banner(" in handler,
           "_on_era_advanced does not raise the player's celebration banner")
    expect("_show_era_warning(" in handler,
           "_on_era_advanced does not raise the enemy warning variant")
    banner_show = func_body(hud, "_show_era_banner")
    expect("_era_banner.visible = true" in banner_show,
           "_show_era_banner never makes the banner visible")
    expect("_era_banner_title.text" in banner_show and "_era_banner_sub.text" in banner_show,
           "_show_era_banner does not set the banner's era number/name texts")
    expect("EraSym.texture(" in banner_show,
           "_show_era_banner does not put the era's symbol on the banner")
    expect("era_banner_duration(" in banner_show,
           "_show_era_banner does not take the banner duration from the data")
    duration = func_body(hud, "era_banner_duration")
    expect("era_banner_seconds" in duration and "era_banner_late_seconds" in duration,
           "era_banner_duration does not read the standard and late-ages durations from the data")
    warning_show = func_body(hud, "_show_era_warning")
    expect("_era_warning.visible = true" in warning_show
           and "_era_warning_label.text" in warning_show
           and "ENEMY" in warning_show,
           "_show_era_warning does not show a labelled enemy warning")
    process = func_body(hud, "_process")
    expect("_era_banner_timer <= 0.0" in process and "_era_banner.visible = false" in process,
           "the celebration banner never hides itself when its timer expires")
    expect("_era_warning_timer <= 0.0" in process and "_era_warning.visible = false" in process,
           "the enemy warning never hides itself when its timer expires")
    banner_build = func_body(hud, "_build_era_banner")
    expect('name = "EraBanner"' in banner_build and "MOUSE_FILTER_IGNORE" in banner_build,
           "the banner is not built as a non-blocking EraBanner")
    warning_build = func_body(hud, "_build_era_warning")
    expect('name = "EraWarning"' in warning_build and 'set_meta("shape", "triangle")' in warning_build,
           "the enemy warning is not built as a triangle-marked EraWarning")
    expect('name = "PlayerEraChip"' in hud and 'name = "EnemyEraChip"' in hud,
           "the persistent player/enemy era chips are not built")
    chips = func_body(hud, "_update_era_chips")
    expect("EraSym.texture(" in chips and "%d/%d" in chips,
           "the era chips do not follow each side's era symbol and x/12 counter")

    # --- The sound cue: the battle itself plays "era" on the era change, once. ---
    spawn_era = func_body(battle, "_spawn_era_change")
    expect("_spawn_era_change(" in advance,
           "advance_era() never calls _spawn_era_change() - no era sound, no field redress")
    expect(spawn_era != "" and '_audio.play("era"' in spawn_era,
           "_spawn_era_change() does not play the 'era' cue")
    expect('_ui_sound("era")' not in handler,
           "_on_era_advanced duplicates the 'era' cue _spawn_era_change() already played")

    # --- The event log: an entry is appended on the era change. ---
    expect("_log_event(" in handler,
           "_on_era_advanced does not append to the event log")
    expect("battle.match_time" in func_body(hud, "_log_event"),
           "event log lines are not stamped with the match clock")
    expect("_event_log = _build_event_log()" in func_body(hud, "_build"),
           "the event log is never built")
    log_build = func_body(hud, "_build_event_log")
    expect('name = "EventLog"' in log_build,
           "the event log container is not named EventLog")
    expect("panel_box" not in log_build,
           "the event log is still positioned from the bottom panel edge, inside the open lane")
    log_place = func_body(hud, "_place_corner")
    upper_margin = re.search(
        r"_event_log\.position\s*=\s*Vector2\(overview_left,\s*"
        r"TOP_EDGE_Y\s*\+\s*(\d+(?:\.\d+)?)\)",
        log_place,
    )
    expect(upper_margin is not None,
           "_place_corner does not place the event log in the TOP_EDGE_Y-derived upper HUD margin")
    expect("_corner.position.y + _corner.size.y" not in log_place,
           "the event log is still positioned below the corner controls")
    top_edge = re.search(r"const TOP_EDGE_Y\s*:=\s*(\d+(?:\.\d+)?)", hud)
    log_height = re.search(r"const EVENT_LOG_HEIGHT\s*:=\s*(\d+(?:\.\d+)?)", hud)
    expect(top_edge is not None and log_height is not None and upper_margin is not None,
           "event log upper-margin geometry constants are missing")
    if top_edge is not None and log_height is not None and upper_margin is not None:
        log_top = float(top_edge.group(1)) + float(upper_margin.group(1))
        log_bottom = log_top + float(log_height.group(1))
        expect(log_bottom <= 110.0,
               f"event log bottom ({log_bottom:g} px) overlaps the open lane's 110 px clearance boundary")
    log_write = func_body(hud, "_log_event")
    expect("EVENT_LOG_LINES" in log_write and ("pop_back" in log_write or "remove_at" in log_write),
           "the event log is not capped at EVENT_LOG_LINES")
    expect("move_child(line, 0)" in log_write,
           "_log_event does not move the newest line to the top of the log")
    expect("remove_child(old)" in log_write,
           "_log_event frees a trimmed line without removing it from the container first")

    # --- Both sides are announced. ---
    expect("Battle.SIDE_PLAYER" in handler and "ENEMY" in handler.upper(),
           "_on_era_advanced handles only one side")

    # --- The UI reads the event, it does not write the rule. ---
    expect("advance_era(" not in handler,
           "_on_era_advanced calls advance_era - the UI must not write the XP/advance logic")

    # --- The data the feedback reads: banner seconds, a reachable named era 1. ---
    balance = read_json(BALANCE)
    seconds = balance.get("presentation", {}).get("era_banner_seconds")
    expect(isinstance(seconds, (int, float)) and seconds > 0,
           "balance.json presentation.era_banner_seconds is missing or not positive")
    expect(isinstance(balance.get("presentation", {}).get("era_banner_late_seconds"), (int, float)),
           "balance.json presentation.era_banner_late_seconds is missing")
    expect(float(balance.get("presentation", {}).get("era_banner_late_seconds", 0)) > float(seconds or 0),
           "balance.json late-ages banner time is not longer than the standard one")
    expect(isinstance(balance.get("presentation", {}).get("era_warning_seconds"), (int, float)),
           "balance.json presentation.era_warning_seconds is missing")
    era_symbols = read(ROOT / "game" / "scripts" / "era_symbols.gd")
    expect('class_name EraSymbols' in era_symbols,
           "game/scripts/era_symbols.gd does not declare EraSymbols")
    ages = read_json(AGES)
    eras = ages.get("eras", [])
    symbols = [str(e.get("symbol", "")) for e in eras]
    accents = [str(e.get("accent", "")).lower() for e in eras]
    expect(len(eras) == 12 and all(symbols) and len(set(symbols)) == 12,
           "ages.json does not declare twelve distinct era symbols: %s" % symbols)
    expect(len(set(accents)) == 12 and all(accents),
           "ages.json does not declare twelve distinct era accents: %s" % accents)
    glitter = balance.get("fx", {}).get("era_glitter", {})
    expect(float(glitter.get("lifetime_seconds", 0)) > 0 and int(glitter.get("particles", 0)) >= 1,
           "balance.json fx.era_glitter is not declared for the player-base burst")
    expect(len(eras) >= 2, "ages.json has fewer than two eras")
    era1 = next((e for e in eras if e.get("index") == 1), None)
    expect(era1 is not None, "ages.json has no era index 1")
    if era1 is not None:
        expect(isinstance(era1.get("advance_experience"), (int, float)),
               "era 1 has no finite advance_experience - a default match could not reach it")
        expect(bool(era1.get("name")),
               "era 1 has no name for the banner and the log to show")

    # --- The "era" sound cue resolves to real files. ---
    cues = read_json(AUDIO_CUES)
    era_cue = cues.get("cues", {}).get("era")
    expect(era_cue is not None, "audio_cues.json has no 'era' cue")
    if era_cue is not None:
        variants = era_cue.get("variants", [])
        expect(len(variants) > 0, "the 'era' cue lists no variant files")
        for variant in variants:
            rel = str(variant.get("file", "")).replace("res://", "game/", 1)
            expect((ROOT / rel).is_file(), f"era cue file missing on disk: {rel}")
    expect('"era": "era_advance.wav"' in director,
           "audio_director.gd legacy cue table has no 'era' fallback")
    expect((ROOT / "game" / "assets" / "audio" / "era_advance.wav").is_file(),
           "legacy fallback game/assets/audio/era_advance.wav is missing")

    status = "PASS" if not FAILED else "FAIL"
    payload = {
        "suite": "era_feedback",
        "status": status,
        "checks": CHECKS,
        "failed": FAILED,
        "detail": ("the era-advance banner, sound cue and event log are wired"
                   if not FAILED else f"{len(FAILED)} check(s) broken: " + "; ".join(FAILED)),
    }
    print(json.dumps(payload))
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
