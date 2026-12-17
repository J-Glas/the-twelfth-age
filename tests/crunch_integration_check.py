#!/usr/bin/env python3
"""Crunch 2026-12-16 integration validation (owner acceptance 2026-12-17 09:00).

One headless, stdlib-only command checks the crunch contract against the real
data and scripts and prints an honest PASS/FAIL matrix per area:

    python3 tests/crunch_integration_check.py

Exit code 0 means every area passes; 1 means at least one area FAILs. On the
2026-12-16 base the speed-steps and 4-unit-roster areas FAIL (those lanes had
not landed) -- that is the expected, honest result until they do. This check
never papers over a missing lane: each area is evaluated from the files as
they are, and the per-area detail lines say exactly what is missing.

Contract checked (order given for owner acceptance 2026-12-17):

* speed steps 1.00-4.00 in 0.25 via ``set_game_speed(float)`` in battle.gd;
* 4 units per age across all 12 ages;
* shortcuts: 1-4 units, Q/W/T turrets, E sell, +/- speed, Space pause, Enter evolve;
* HUD cost badge vs shortcut keycap are visually distinct elements;
* HUD layout bounds: the contract (4-card) roster fits the bottom panel at
  the declared viewport without dropping below the card minimum width;
* web export: a Web preset exists in game/export_presets.cfg.

The HUD checks are static-source proxies (they parse the declared constants
and control constructions in hud.gd / roster_card.gd), not rendered
screenshots -- a headless run has no rasteriser. Pixel verification stays the
documented manual Windows step, never a CI PASS.

``--web-smoke`` additionally attempts a real headless Web export with the
Godot binary on PATH (or ``--godot PATH``) and reports it as its own area.
It needs the Godot export templates installed; without them it reports FAIL
with the engine's own error tail instead of guessing.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_AGES = 12
EXPECTED_UNITS_PER_AGE = 4
SPEED_MIN = 1.0
SPEED_MAX = 4.0
SPEED_STEP = 0.25
EXPECTED_UNIT_KEYS = ["1", "2", "3", "4"]
EXPECTED_TURRET_KEYS = ["Q", "W", "T"]


def expected_speed_steps() -> list[float]:
    """The 13 contract speeds: 1.00, 1.25, ..., 4.00."""
    return [round(SPEED_MIN + SPEED_STEP * i, 2)
            for i in range(int(round((SPEED_MAX - SPEED_MIN) / SPEED_STEP)) + 1)]


def _close(values: set[float], target: float) -> bool:
    return any(abs(v - target) < 1e-9 for v in values)


def extract_function_body(source: str, name: str) -> str:
    """One top-level GDScript function's text (its `func` line to the next `func`)."""
    match = re.search(
        rf"^(?:static\s+)?func {re.escape(name)}\b.*?(?=^(?:static\s+)?func |\Z)",
        source, re.M | re.S)
    return match.group(0) if match else ""


def _strip_gdscript_comments(source: str) -> str:
    """Remove GDScript `#` comments, preserving `#` inside string literals."""
    out: list[str] = []
    quote: str | None = None
    escaped = False
    i = 0
    while i < len(source):
        if quote is not None:
            if escaped:
                out.append(source[i])
                escaped = False
                i += 1
                continue
            if source[i] == "\\" and len(quote) == 1:
                out.append(source[i])
                escaped = True
                i += 1
                continue
            if source.startswith(quote, i):
                out.append(quote)
                i += len(quote)
                quote = None
                continue
            out.append(source[i])
            i += 1
            continue
        if source.startswith('"""', i) or source.startswith("'''", i):
            quote = source[i:i + 3]
            out.append(quote)
            i += 3
            continue
        ch = source[i]
        if ch in ("'", '"'):
            quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "#":
            while i < len(source) and source[i] != "\n":
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def numeric_consts(source: str) -> dict[str, float]:
    """`const NAME := <number>` / `const NAME: float = <number>` declarations."""
    consts: dict[str, float] = {}
    for match in re.finditer(
            r"^\s*const\s+([A-Za-z_][A-Za-z0-9_]*)\b[^=\n]*=\s*(-?\d+(?:\.\d+)?)\s*$",
            source, re.M):
        consts[match.group(1)] = float(match.group(2))
    return consts


def _result(failures: list[str]) -> dict:
    return {"status": "PASS" if not failures else "FAIL", "details": failures}


# --------------------------------------------------------------------------
# Area: speed steps 1.00-4.00 in 0.25 via set_game_speed(float) in battle.gd
# --------------------------------------------------------------------------

def evaluate_speed(battle_src: str) -> dict:
    failures: list[str] = []
    api = re.search(r"^func\s+set_game_speed\s*\(\s*\w+\s*:\s*float", battle_src, re.M)
    if not api:
        failures.append("battle.gd declares no `func set_game_speed(<name>: float)`")
        return _result(failures)
    body = extract_function_body(battle_src, "set_game_speed")
    if not body:
        failures.append("set_game_speed has no extractable body")
        return _result(failures)
    body = _strip_gdscript_comments(body)
    if not re.search(r"(?<![\w.])time_scale\s*=(?!=)", body):
        failures.append("set_game_speed never assigns time_scale (the sim speed)")
    speed_body = body
    snap_helper = extract_function_body(battle_src, "_snap_game_speed")
    property_block = re.search(
        r"^var\s+time_scale\b.*?(?=^(?:static\s+)?func |\Z)", battle_src, re.M | re.S)
    uses_snap_helper = "_snap_game_speed" in body or bool(
        snap_helper and property_block and "_snap_game_speed(" in property_block.group(0))
    if uses_snap_helper:
        speed_body = _strip_gdscript_comments(snap_helper)
        if not speed_body:
            failures.append("set_game_speed calls a missing _snap_game_speed helper")
    values = {float(v) for v in re.findall(r"(?<![\w.])(\d+\.\d+|\d+)(?![\w])", speed_body)}
    consts = numeric_consts(battle_src)
    for ident, value in consts.items():
        if re.search(rf"\b{re.escape(ident)}\b", speed_body):
            values.add(value)
    for label, target in (("minimum 1.0", SPEED_MIN), ("maximum 4.0", SPEED_MAX),
                          ("step 0.25", SPEED_STEP)):
        if not _close(values, target):
            failures.append(
                f"set_game_speed effective values lack {label} (saw {sorted(values)})")
    if not re.search(r"round|floor|ceil|snap", speed_body):
        failures.append("set_game_speed does not snap/round, so 0.25 steps are not enforced")
    return _result(failures)


# --------------------------------------------------------------------------
# Area: 4 units per age x 12 ages
# --------------------------------------------------------------------------

def _integer_index(value: object) -> int | None:
    """`value` as an era index, or None if it is not a genuine integer index.

    Bools (a subclass of int), null, strings (numeric or not) and other
    non-numeric types are malformed here rather than coerced, so a malformed
    era_index/index yields a FAIL detail instead of a crash or a silent pass.
    Integral floats (JSON `0.0`) are accepted as the same numeric value.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None


def evaluate_roster(ages: dict, units: dict) -> dict:
    failures: list[str] = []
    if isinstance(ages, dict):
        eras_raw = ages.get("eras", [])
    else:
        failures.append(f"ages data is not an object: {ages!r}")
        eras_raw = []
    if isinstance(units, dict):
        rows_raw = units.get("units", [])
    else:
        failures.append(f"units data is not an object: {units!r}")
        rows_raw = []
    eras = eras_raw if isinstance(eras_raw, list) else []
    if not isinstance(eras_raw, list):
        failures.append(f"ages eras is not a list: {eras_raw!r}")
    rows = rows_raw if isinstance(rows_raw, list) else []
    if not isinstance(rows_raw, list):
        failures.append(f"units list is not a list: {rows_raw!r}")
    by_id: dict[object, dict] = {}
    for row in rows:
        if not isinstance(row, dict):
            failures.append(f"unit row is not an object: {row!r}")
            continue
        unit_id = row.get("id")
        if unit_id is None:
            failures.append(f"unit row declares no id: {row!r}")
            continue
        try:
            hash(unit_id)
        except TypeError:
            failures.append(f"unit row has unhashable id: {unit_id!r}")
            continue
        by_id[unit_id] = row
    if len(eras) != EXPECTED_AGES:
        failures.append(f"expected {EXPECTED_AGES} ages, found {len(eras)}")
    for era in eras:
        if not isinstance(era, dict):
            failures.append(f"era row is not an object: {era!r}")
            continue
        era_id = era.get("id", "?")
        roster_raw = era.get("units", [])
        if isinstance(roster_raw, list):
            roster = roster_raw
        else:
            failures.append(f"era {era_id} roster is not a list: {roster_raw!r}")
            roster = []
        if len(roster) != EXPECTED_UNITS_PER_AGE:
            failures.append(
                f"era {era_id} fields {len(roster)} units, contract needs "
                f"{EXPECTED_UNITS_PER_AGE}: {roster}")
        hashable_roster: list[object] = []
        for entry in roster:
            try:
                hash(entry)
            except TypeError:
                failures.append(f"era {era_id} roster entry is unhashable: {entry!r}")
            else:
                hashable_roster.append(entry)
        if len(set(hashable_roster)) != len(hashable_roster):
            failures.append(f"era {era_id} roster has duplicate units: {roster}")
        era_index = _integer_index(era.get("index"))
        if era_index is None:
            failures.append(
                f"era {era_id} index {era.get('index')!r} is not a valid integer index")
        for unit_id in roster:
            try:
                hash(unit_id)
            except TypeError:
                continue
            row = by_id.get(unit_id)
            if row is None:
                failures.append(f"era {era_id} unit {unit_id} missing from units.json")
                continue
            unit_era_index = _integer_index(row.get("era_index"))
            if unit_era_index is None:
                failures.append(f"{unit_id} era_index {row.get('era_index')!r} "
                                "is not a valid integer index")
            elif era_index is not None and unit_era_index != era_index:
                failures.append(f"{unit_id} era_index {row.get('era_index')} "
                                f"does not match era {era_id} index {era.get('index')}")
            if not isinstance(row.get("role"), str) or not row.get("role"):
                failures.append(f"{unit_id} declares no role")
            cost = row.get("cost")
            if isinstance(cost, bool) or not isinstance(cost, (int, float)) or not cost > 0:
                failures.append(f"{unit_id} declares no positive cost: {row.get('cost')!r}")
    return _result(failures)


# --------------------------------------------------------------------------
# Area: shortcuts 1-4 / Q,W,E / +/- / Space pause / Enter evolve
# --------------------------------------------------------------------------

def _windows_after(source: str, key_names: list[str], lines: int = 4) -> str:
    """Joined text of the `lines` lines following each `KEY_<name>` mention."""
    src_lines = source.splitlines()
    wanted = set(key_names)
    windows: list[str] = []
    for idx, line in enumerate(src_lines):
        if wanted & set(re.findall(r"\b(KEY_\w+)\b", line)):
            windows.append("\n".join(src_lines[idx:idx + lines + 1]))
    return "\n".join(windows)


def _binding(shortcuts_src: str, action: str) -> str:
    match = re.search(rf'"{re.escape(action)}"\s*:\s*(KEY_[A-Z0-9_]+)', shortcuts_src)
    return match.group(1) if match else ""


def _action_branch(body: str, action: str) -> str:
    match = re.search(
        rf'\bcode\s*==\s*Shortcuts\.BINDINGS\["{re.escape(action)}"\]', body)
    if not match:
        return ""
    tail = body[match.end():]
    nxt = re.search(r"\bcode\s*==", tail)
    return tail[:nxt.start()] if nxt else tail[:400]


def evaluate_shortcuts(balance: dict, hud_src: str, shortcuts_src: str = "") -> dict:
    failures: list[str] = []
    recruitment = balance.get("recruitment", {}) if isinstance(balance, dict) else {}
    unit_keys = [str(k).upper() for k in recruitment.get("shortcut_keys", [])]
    turret_keys = [str(k).upper() for k in recruitment.get("turret_shortcut_keys", [])]
    if unit_keys != EXPECTED_UNIT_KEYS:
        failures.append(f"unit shortcut_keys {unit_keys} != contract {EXPECTED_UNIT_KEYS}")
    if turret_keys != EXPECTED_TURRET_KEYS:
        failures.append(f"turret_shortcut_keys {turret_keys} != contract {EXPECTED_TURRET_KEYS}")

    if shortcuts_src:
        expected_bindings = {
            "train_1": "KEY_1", "train_2": "KEY_2", "train_3": "KEY_3", "train_4": "KEY_4",
            "turret_1": "KEY_Q", "turret_2": "KEY_W", "turret_3": "KEY_T",
            "sell": "KEY_E", "pause": "KEY_SPACE", "advance": "KEY_ENTER",
        }
        bound_tokens = re.findall(r'"([^"]+)"\s*:\s*(KEY_[A-Z0-9_]+)', shortcuts_src)
        bindings = dict(bound_tokens)
        for action, token in expected_bindings.items():
            if bindings.get(action) != token:
                failures.append(
                    f"canonical map binds {action} to {bindings.get(action)!r}, expected {token}")
        if _binding(shortcuts_src, "speed_up") not in {
                "KEY_EQUAL", "KEY_PLUS", "KEY_KP_ADD"}:
            failures.append("canonical map has no + speed-up binding")
        if _binding(shortcuts_src, "speed_down") not in {
                "KEY_MINUS", "KEY_KP_SUBTRACT"}:
            failures.append("canonical map has no - speed-down binding")
        if len(set(bindings.values())) != len(bindings):
            failures.append("canonical action keys are not pairwise disjoint")

        body = extract_function_body(hud_src, "handle_key_code")
        if not body:
            failures.append("hud.gd has no handle_key_code dispatcher")
            return _result(failures)
        pause = _action_branch(body, "pause")
        if "toggle_pause" not in pause:
            failures.append("Space action does not call toggle_pause (contract: Space = pause)")
        advance = _action_branch(body, "advance")
        if "advance_era" not in advance:
            failures.append("Enter action does not call advance_era (contract: Enter = evolve)")
        speed_up = _action_branch(body, "speed_up")
        if "_adjust_speed(1)" not in speed_up and "set_game_speed" not in speed_up:
            failures.append("speed-up action does not call the speed API")
        speed_down = _action_branch(body, "speed_down")
        if "_adjust_speed(-1)" not in speed_down and "set_game_speed" not in speed_down:
            failures.append("speed-down action does not call the speed API")
        sell = _action_branch(body, "sell")
        if "_sell_turret" not in sell:
            failures.append("E action does not open the turret sell-choice sheet")
        return _result(failures)

    space = _windows_after(hud_src, ["KEY_SPACE"])
    if "toggle_pause" not in space:
        failures.append("Space does not call toggle_pause (contract: Space = pause)")
    if "_use_special" in space or "use_special" in space:
        failures.append("Space still calls use_special (contract: Space = pause, not special)")

    enter = _windows_after(hud_src, ["KEY_ENTER", "KEY_KP_ENTER"])
    if not enter:
        failures.append("no KEY_ENTER/KEY_KP_ENTER handling (contract: Enter = evolve)")
    elif "advance_era" not in enter:
        failures.append("Enter handling does not call advance_era (contract: Enter = evolve)")

    plus = _windows_after(hud_src, ["KEY_EQUAL", "KEY_PLUS", "KEY_KP_ADD"])
    if not plus:
        failures.append("no +/- speed-up key handling (KEY_EQUAL/KEY_PLUS/KEY_KP_ADD)")
    elif "set_game_speed" not in plus:
        failures.append("speed-up key does not call set_game_speed")
    minus = _windows_after(hud_src, ["KEY_MINUS", "KEY_KP_SUBTRACT"])
    if not minus:
        failures.append("no '-' speed-down key handling (KEY_MINUS/KEY_KP_SUBTRACT)")
    elif "set_game_speed" not in minus:
        failures.append("speed-down key does not call set_game_speed")

    if "T" in turret_keys:
        t_window = _windows_after(hud_src, ["KEY_T"])
        if "_buy_turret" not in t_window:
            failures.append("KEY_T does not buy the third turret choice")
    e_window = _windows_after(hud_src, ["KEY_E"])
    if "_sell_turret" not in e_window:
        failures.append("KEY_E does not open the turret sell-choice sheet")
    return _result(failures)


# --------------------------------------------------------------------------
# Area: HUD cost badge vs shortcut keycap visually distinct
# --------------------------------------------------------------------------

KEYCAP_RE = re.compile(r"keycap|shortcut_?key|key_?badge", re.I)
COST_BADGE_RE = re.compile(r"cost_?.*badge|badge.*cost|price_?.*badge", re.I)


def _badge_parts(src: str, pattern: re.Pattern) -> list[str]:
    """Variables whose name (or node `name = "..."`) matches `pattern`, that are
    created controls, theme-styled and actually added to the tree."""
    created = {m.group(1) for m in re.finditer(r"(\w+)\s*:?=\s*\w+\.new\(\)", src)}
    node_names: dict[str, str] = {}
    for m in re.finditer(r'(\w+)\.name\s*=\s*"([^"]+)"', src):
        node_names[m.group(1)] = m.group(2)
    parts: list[str] = []
    for var in created:
        label = f"{var} {node_names.get(var, '')}"
        if not pattern.search(label):
            continue
        styled = re.search(rf"\b{re.escape(var)}\.add_theme_\w+\(", src)
        added = re.search(rf"add_child\(\s*{re.escape(var)}\b", src)
        if styled and added:
            parts.append(var)
    return parts


def evaluate_hud_badges(roster_card_src: str) -> dict:
    failures: list[str] = []
    keycaps = _badge_parts(roster_card_src, KEYCAP_RE)
    costs = _badge_parts(roster_card_src, COST_BADGE_RE)
    if not keycaps:
        failures.append("no distinct shortcut keycap control (created, theme-styled, "
                        "added child named like a keycap) on the roster card")
    if not costs:
        failures.append("no distinct cost badge control (created, theme-styled, "
                        "added child named like a cost badge) on the roster card")
    if keycaps and costs and set(keycaps) == set(costs):
        failures.append("cost badge and keycap are the same control, not distinct elements")
    return _result(failures)


# --------------------------------------------------------------------------
# Area: HUD layout bounds for the contract (4-card) roster bar
# --------------------------------------------------------------------------

def _vector2_heights_after(lines: list[str], needle: str) -> list[tuple[float, float]]:
    pairs: list[tuple[float, float]] = []
    for line in lines:
        if needle in line:
            pairs = [(float(a), float(b)) for a, b in
                     re.findall(r"Vector2\(\s*([\d.]+)\s*,\s*([\d.]+)\s*\)", line)]
    return pairs


def evaluate_hud_layout(project_text: str, hud_src: str, roster_card_src: str,
                        balance: dict) -> dict:
    failures: list[str] = []
    lines = hud_src.splitlines()
    vw_m = re.search(r"viewport_width=(\d+)", project_text)
    vh_m = re.search(r"viewport_height=(\d+)", project_text)
    view_w = float(vw_m.group(1)) if vw_m else 1280.0
    view_h = float(vh_m.group(1)) if vh_m else 720.0

    consts = numeric_consts(hud_src)
    roster_width = consts.get("ROSTER_WIDTH")
    gap = consts.get("ROSTER_GAP", 6.0)
    max_columns = int(consts.get("ROSTER_MAX_COLUMNS", 0))
    card_width_max = consts.get("ROSTER_CARD_WIDTH_MAX", 260.0)
    card_height = numeric_consts(roster_card_src).get("CARD_HEIGHT", 52.0)
    if roster_width is None:
        failures.append("hud.gd declares no ROSTER_WIDTH constant (layout unmeasurable)")
        return _result(failures)
    if max_columns < 1:
        failures.append("hud.gd declares no positive ROSTER_MAX_COLUMNS")
        return _result(failures)

    recruitment = balance.get("recruitment", {}) if isinstance(balance, dict) else {}
    battlefield = balance.get("battlefield", {}) if isinstance(balance, dict) else {}
    card_min_width = float(recruitment.get("card_min_width", 132))
    panel_height = float(battlefield.get("hud_bottom_panel_height", 100))

    bottom = extract_function_body(hud_src, "_bottom_bar")
    sep_m = re.search(r'add_theme_constant_override\("separation",\s*([\d.]+)\)', bottom)
    column_sep = float(sep_m.group(1)) if sep_m else 3.0
    turret_sep_m = re.search(
        r'_turret_row\.add_theme_constant_override\("separation",\s*([\d.]+)\)', bottom)
    turret_sep = float(turret_sep_m.group(1)) if turret_sep_m else 6.0
    vsep_m = re.search(r'"v_separation",\s*([\d.]+)', bottom)
    v_sep = float(vsep_m.group(1)) if vsep_m else 2.0

    special_pairs = _vector2_heights_after(lines, "_special_button.custom_minimum_size")
    actions_height = special_pairs[-1][1] if special_pairs else 26.0
    notice_pairs = _vector2_heights_after(lines, "_notice.custom_minimum_size")
    notice_height = notice_pairs[-1][1] if notice_pairs else 16.0

    turret_width = 150.0
    # The turret buttons are the wide Vector2(150, RosterCard.CARD_HEIGHT) ones.
    for m in re.finditer(r"Vector2\((\d+),\s*RosterCard\.CARD_HEIGHT\)", hud_src):
        turret_width = float(m.group(1))

    columns = min(EXPECTED_UNITS_PER_AGE, max_columns)
    rows = math.ceil(EXPECTED_UNITS_PER_AGE / columns)
    card_width = min(card_width_max,
                     (roster_width * 0.5 - (columns - 1) * gap) / columns)
    roster_height = rows * card_height + max(0, rows - 1) * v_sep
    height_budget = panel_height - actions_height - notice_height - 2 * column_sep
    turret_row_width = 3 * turret_width + 2 * turret_sep

    if card_width < card_min_width:
        failures.append(
            f"contract {EXPECTED_UNITS_PER_AGE}-card roster needs card width "
            f"{card_width:.1f}px < card_min_width {card_min_width:.0f}px "
            f"(columns={columns}, ROSTER_WIDTH={roster_width})")
    if roster_height > height_budget:
        failures.append(
            f"contract roster is {roster_height:.0f}px tall (columns={columns}, "
            f"rows={rows}) but the bottom panel budget is {height_budget:.0f}px "
            f"(panel {panel_height:.0f} - actions {actions_height:.0f} - "
            f"notice {notice_height:.0f} - separations)")
    if roster_width > view_w:
        failures.append(f"ROSTER_WIDTH {roster_width} exceeds viewport width {view_w}")
    if turret_row_width > roster_width * 0.5:
        failures.append(
            f"turret row needs {turret_row_width:.0f}px > right half of the "
            f"recruitment row ({roster_width * 0.5:.0f}px)")
    if panel_height > view_h:
        failures.append(f"bottom panel height {panel_height} exceeds viewport height {view_h}")
    return _result(failures)


# --------------------------------------------------------------------------
# Area: Web export preset
# --------------------------------------------------------------------------

def parse_export_presets(text: str) -> list[dict]:
    presets: list[dict] = []
    for block in re.split(r"(?m)^\[preset\.\d+\]\s*$", text)[1:]:
        options = block.split("[preset.", 1)[0]
        preset: dict[str, str] = {}
        for key in ("name", "platform", "runnable", "export_path"):
            m = re.search(rf"(?m)^{re.escape(key)}=(.*)$", options)
            if m:
                preset[key] = m.group(1).strip().strip('"')
        presets.append(preset)
    return presets


def evaluate_web_export(presets_text: str) -> dict:
    failures: list[str] = []
    webs = [p for p in parse_export_presets(presets_text) if p.get("platform") == "Web"]
    if not webs:
        return _result(["game/export_presets.cfg declares no Web preset"])
    web = webs[0]
    if web.get("runnable") != "true":
        failures.append(f"Web preset {web.get('name')!r} is not runnable=true")
    if not str(web.get("export_path", "")).endswith(".html"):
        failures.append(
            f"Web preset export_path {web.get('export_path')!r} does not end in .html")
    return _result(failures)


# --------------------------------------------------------------------------
# Assembly + CLI
# --------------------------------------------------------------------------

def _load_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def build_matrix(root: Path) -> dict[str, dict]:
    ages = _load_json(root / "game" / "data" / "ages.json")
    units = _load_json(root / "game" / "data" / "units.json")
    balance = _load_json(root / "game" / "data" / "balance.json")

    def read(rel: str) -> str:
        path = root / rel
        return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""

    battle_src = read("game/scripts/battle.gd")
    hud_src = read("game/scripts/hud.gd")
    shortcuts_src = read("game/scripts/keyboard_shortcuts.gd")
    card_src = read("game/scripts/roster_card.gd")
    return {
        "speed_steps": evaluate_speed(battle_src),
        "roster_4_per_age": evaluate_roster(ages, units),
        "shortcuts": evaluate_shortcuts(balance, hud_src, shortcuts_src),
        "hud_cost_badge_vs_keycap": evaluate_hud_badges(card_src),
        "hud_layout_bounds": evaluate_hud_layout(
            read("game/project.godot"), hud_src, card_src, balance),
        "web_export_preset": evaluate_web_export(read("game/export_presets.cfg")),
    }


def run_web_smoke(root: Path, godot: str, timeout: int) -> dict:
    """Attempt a real headless Web export; FAIL with the engine tail on error."""
    failures: list[str] = []
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    with tempfile.TemporaryDirectory(prefix="tta_web_smoke_") as tmp:
        out = str(Path(tmp) / "index.html")
        try:
            for args in (["--import"],
                         ["--export-release", "Web", out]):
                run = subprocess.run(
                    [godot, "--headless", "--path", "game", *args],
                    cwd=root, capture_output=True, text=True, encoding="utf-8",
                    errors="replace", creationflags=flags, timeout=timeout)
                combined = (run.stdout or "") + (run.stderr or "")
                if run.returncode or "SCRIPT ERROR:" in combined:
                    tail = "\\n".join(combined.strip().splitlines()[-8:])
                    failures.append(f"godot {' '.join(args)} exited {run.returncode}: {tail}")
                    break
            else:
                produced = sorted(p.name for p in Path(tmp).iterdir())
                if "index.html" not in produced or not any(
                        n.endswith(".wasm") for n in produced):
                    failures.append(f"export produced no index.html/.wasm: {produced}")
        except (OSError, subprocess.TimeoutExpired) as exc:
            failures.append(f"web export smoke could not run: {exc}")
    return _result(failures)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT,
                        help="repository root (default: parent of tests/)")
    parser.add_argument("--web-smoke", action="store_true",
                        help="also attempt a real headless Web export (needs templates)")
    parser.add_argument("--godot", default=os.environ.get("GODOT", ""),
                        help="Godot binary for --web-smoke (default: $GODOT, godot, godot4)")
    parser.add_argument("--web-smoke-timeout", type=int, default=600)
    args = parser.parse_args(argv)

    matrix = build_matrix(args.root)
    if args.web_smoke:
        godot = args.godot or shutil.which("godot") or shutil.which("godot4") or ""
        if not godot:
            matrix["web_export_smoke"] = _result(
                ["no Godot binary found ($GODOT, godot, godot4) for the web smoke"])
        else:
            matrix["web_export_smoke"] = run_web_smoke(
                args.root, godot, args.web_smoke_timeout)

    overall = "PASS" if all(a["status"] == "PASS" for a in matrix.values()) else "FAIL"
    print("CRUNCH INTEGRATION MATRIX (2026-12-16 contract)")
    for area, result in matrix.items():
        print(f"{result['status']:4}  {area}")
        for detail in result["details"]:
            print(f"      - {detail}")
    print(json.dumps({
        "suite": "crunch_integration",
        "status": overall,
        "areas": {area: r["status"] for area, r in matrix.items()},
        "failed": [area for area, r in matrix.items() if r["status"] != "PASS"],
    }))
    return 0 if overall == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
