"""Crunch contract check for the 2026-12-16 owner-acceptance build (task-456).

Deterministic, Godot-free assertions of the locked crunch contract against the
shipped data (`game/data/*.json`) and scripts (`game/scripts/*.gd`):

  * 4 units per age, 12 ages (48 units), every era unit defined and filed under
    its own era, each era still fielding melee + ranged + siege(Heavy);
  * game speed 1.00-4.00 in 0.25 steps through `set_game_speed(float)` in
    battle.gd, with +/- keys routed through it from hud.gd (no direct writes to
    `battle.time_scale` from the HUD);
  * shortcuts: units `1`-`4`, turrets `Q`/`W`/`T`, `E` sell, Space pause,
    Enter evolve, `+`/`-` speed - all keys pairwise disjoint;
  * HUD: the cost badge and the shortcut keycap are distinct widgets, not one
    combined button text;
  * colourblind-safe identity: blue/orange teams plus text/shape labels, never
    a red/green-only distinction (docs/qa/COLORBLIND_AUDIT.md).

Static by design (same convention as player_docs_check.py / era_feedback_check.py):
on a machine without Godot this is the gate that can run. The live behaviour of
`set_game_speed` (exact 0.25 stepping at runtime) still needs a headless Godot
harness in game/tests/ - outside this suite's scope; what is asserted here is
that the declared API, its bounds/step constants, and the key bindings exist and
agree with the data, so a renamed key or a removed clamp fails loudly.

Run:
    python3 tests/crunch_contract_check.py
Exit code 0 means every contract clause passed; 1 means at least one failed.
"""

from __future__ import annotations

import re

from checklib import SCRIPTS, check, failures, finish, function_body, load

UNITS_PER_AGE = 4
EXPECTED_ERAS = 12
EXPECTED_UNIT_KEYS = ["1", "2", "3", "4"]
EXPECTED_TURRET_KEYS = ["Q", "W", "T"]
SPEED_MIN = 1.0
SPEED_MAX = 4.0
SPEED_STEP = 0.25
CORE_ROLES = {"melee", "ranged", "siege"}


def _script(name: str) -> str:
    path = SCRIPTS / name
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def _const_numbers(src: str) -> dict[str, float]:
    """Numeric `const NAME := value` / `const NAME = value` declarations in a script."""
    found: dict[str, float] = {}
    for name, value in re.findall(r"^const\s+(\w+)\s*:?=\s*(-?[0-9][0-9_.]*)\s*(?:#.*)?$", src, re.M):
        try:
            found[name] = float(value.replace("_", ""))
        except ValueError:
            continue
    return found


def _resolved_numbers(body: str, consts: dict[str, float]) -> set[float]:
    """Every numeric literal in `body`, plus the values of consts it names."""
    values = {float(token) for token in re.findall(r"(?<![\w.])-?[0-9]+\.[0-9]+|(?<![\w.])-?[0-9]+(?![\w.])", body)}
    values |= {consts[name] for name in re.findall(r"\b[A-Z][A-Z0-9_]+\b", body) if name in consts}
    return values


def _key_branch(body: str, key_token: str) -> str:
    """The slice of a handle_key_code-style body that answers one keycode."""
    match = re.search(rf"\bcode\s*==\s*{re.escape(key_token)}\b", body)
    if not match:
        return ""
    tail = body[match.end():]
    nxt = re.search(r"\bcode\s*==", tail)
    return tail[:nxt.start()] if nxt else tail[:400]


def _binding(shortcuts_src: str, action: str) -> str:
    """The Godot key token bound to one canonical shortcut action."""
    match = re.search(rf'"{re.escape(action)}"\s*:\s*(KEY_[A-Z0-9_]+)', shortcuts_src)
    return match.group(1) if match else ""


def _action_branch(body: str, action: str) -> str:
    """The slice of a handle_key_code-style body that answers one mapped action."""
    match = re.search(
        rf'\bcode\s*==\s*Shortcuts\.BINDINGS\["{re.escape(action)}"\]', body)
    if not match:
        return ""
    tail = body[match.end():]
    nxt = re.search(r"\bcode\s*==", tail)
    return tail[:nxt.start()] if nxt else tail[:400]


def check_roster(eras: list, units: list, balance: dict) -> None:
    check(len(eras) == EXPECTED_ERAS, f"crunch contract: {EXPECTED_ERAS} ages", str(len(eras)))
    check(len(units) == UNITS_PER_AGE * len(eras),
          f"crunch contract: {UNITS_PER_AGE} units per age ({UNITS_PER_AGE * len(eras)} total)",
          str(len(units)))
    by_id = {row.get("id"): row for row in units}
    role_labels = balance.get("recruitment", {}).get("role_labels", {})
    vocabulary = {k for k in role_labels if not k.startswith("_")}
    seen: set[str] = set()
    for position, era in enumerate(eras):
        era_id = era.get("id", f"era[{position}]")
        roster = era.get("units", [])
        check(isinstance(roster, list) and len(roster) == UNITS_PER_AGE
              and len(set(roster)) == len(roster),
              f"crunch contract: {era_id} fields exactly {UNITS_PER_AGE} distinct units",
              str(roster))
        roles: set[str] = set()
        for unit_id in roster if isinstance(roster, list) else []:
            check(unit_id not in seen, f"{unit_id} is fielded by one era only", str(era_id))
            seen.add(unit_id)
            row = by_id.get(unit_id)
            check(row is not None, f"{era_id} unit {unit_id} is defined in units.json")
            if row is None:
                continue
            check(row.get("era_index") == era.get("index"),
                  f"{unit_id} is filed under its own era {era_id}", str(row.get("era_index")))
            role = str(row.get("role", ""))
            check(bool(role), f"{unit_id} declares a role")
            if vocabulary:
                check(role in vocabulary, f"{unit_id} role is in the declared vocabulary", role)
            roles.add(role)
            check(type(row.get("cost")) in (int, float) and float(row.get("cost", 0)) > 0,
                  f"{unit_id} has a positive cost", str(row.get("cost")))
        check(CORE_ROLES <= roles,
              f"crunch contract: {era_id} still fields melee + ranged + siege(Heavy)",
              str(sorted(roles)))
    for row in units:
        check(row.get("id") in seen, f"{row.get('id')} is reachable through an era roster")


def check_balance_against_contract(eras: list, units: list, structures: list, balance: dict) -> None:
    """The affordability rules balance_check.py applies, re-aimed at every roster
    entry the contract ages field (so a 4th unit that cannot be bought fails here
    even before balance_check.py's count assertions are updated for it)."""
    economy = balance.get("economy", {})
    cap = float(economy.get("supply_cap", 0))
    starting = float(economy.get("starting_supplies", 0))
    match_seconds = float(balance.get("match", {}).get("time_limit_seconds", 0))
    budget = match_seconds * 0.25
    by_id = {row.get("id"): row for row in units}
    turret_by_id = {row.get("id"): row for row in structures}
    dearest = max([float(r.get("cost", 0)) for r in units + structures] or [0])
    check(cap > dearest * 1.15, "crunch contract: supply cap clears the dearest roster body",
          f"{cap} vs {dearest}")
    for era in eras:
        rate = float(era.get("supply_per_second", 0))
        rows = [(uid, by_id.get(uid)) for uid in era.get("units", [])]
        rows += [(tid, turret_by_id.get(tid)) for tid in era.get("turrets", [])]
        for row_id, row in rows:
            if row is None:
                continue
            cost = float(row.get("cost", 0))
            wait = cost / rate if rate > 0 else float("inf")
            check(cost <= cap and wait <= budget,
                  f"crunch contract: era {era.get('id')} income reaches {row_id} in time",
                  f"cost {cost:g}, wait {wait:.1f}s of {budget:.0f}s")
    if eras:
        opening = [float(by_id[u]["cost"]) for u in eras[0].get("units", [])
                   if u in by_id and "cost" in by_id[u]]
        if opening:
            check(min(opening) <= starting,
                  "crunch contract: starting supplies buy an era 0 unit immediately",
                  f"{min(opening):g} vs {starting:g}")


def check_speed_api(battle_src: str, hud_src: str, shortcuts_src: str) -> None:
    check(re.search(r"^func\s+set_game_speed\s*\(\s*\w+\s*:\s*float\s*\)", battle_src, re.M) is not None,
          "crunch contract: battle.gd declares set_game_speed(float)")
    body = function_body(battle_src, "set_game_speed")
    check(bool(body), "crunch contract: set_game_speed has a body in battle.gd")
    check("time_scale" in body, "crunch contract: set_game_speed drives the time_scale multiplier")
    snap_body = function_body(battle_src, "_snap_game_speed")
    values = _resolved_numbers(snap_body, _const_numbers(battle_src)) if snap_body else set()
    check(SPEED_MIN in values, "crunch contract: speed floor 1.00 is in the snapping path", str(sorted(values)))
    check(SPEED_MAX in values, "crunch contract: speed ceiling 4.00 is in the snapping path", str(sorted(values)))
    check(SPEED_STEP in values, "crunch contract: speed step 0.25 is in the snapping path", str(sorted(values)))
    check("_snap_game_speed(value)" in battle_src,
          "crunch contract: time_scale uses the canonical speed snapper")
    check("set_game_speed" in hud_src, "crunch contract: hud.gd routes game speed through set_game_speed")
    check(re.search(r"\bbattle\.time_scale\s*=", hud_src) is None,
          "crunch contract: hud.gd does not write battle.time_scale directly")
    up = _binding(shortcuts_src, "speed_up") in {"KEY_EQUAL", "KEY_PLUS", "KEY_KP_ADD"}
    down = _binding(shortcuts_src, "speed_down") in {"KEY_MINUS", "KEY_KP_SUBTRACT"}
    check(up, "crunch contract: canonical map binds a speed-up key (+)")
    check(down, "crunch contract: canonical map binds a speed-down key (-)")
    hud_body = function_body(hud_src, "handle_key_code")
    check("_adjust_speed(1)" in _action_branch(hud_body, "speed_up"),
          "crunch contract: HUD dispatches speed-up through the speed API")
    check("_adjust_speed(-1)" in _action_branch(hud_body, "speed_down"),
          "crunch contract: HUD dispatches speed-down through the speed API")


def check_shortcuts(hud_src: str, shortcuts_src: str, balance: dict) -> None:
    recruitment = balance.get("recruitment", {})
    unit_keys = recruitment.get("shortcut_keys", [])
    turret_keys = recruitment.get("turret_shortcut_keys", [])
    check(unit_keys == EXPECTED_UNIT_KEYS,
          "crunch contract: unit shortcuts are 1-4", str(unit_keys))
    check(turret_keys == EXPECTED_TURRET_KEYS,
          "crunch contract: turret shortcuts are Q/W/T", str(turret_keys))
    expected_bindings = {
        "train_1": "KEY_1", "train_2": "KEY_2", "train_3": "KEY_3", "train_4": "KEY_4",
        "turret_1": "KEY_Q", "turret_2": "KEY_W", "turret_3": "KEY_T",
        "sell": "KEY_E", "pause": "KEY_SPACE", "advance": "KEY_ENTER",
    }
    for action, key_token in expected_bindings.items():
        check(_binding(shortcuts_src, action) == key_token,
              f"crunch contract: canonical map binds {action} to {key_token}",
              _binding(shortcuts_src, action))
    body = function_body(hud_src, "handle_key_code")
    check(bool(body), "hud.gd handle_key_code exists to bind the contract keys")
    space = _action_branch(body, "pause")
    check("toggle_pause" in space or "pause" in space.lower(),
          "crunch contract: Space pauses", space[:120].replace("\n", " "))
    enter = _action_branch(body, "advance")
    check("_advance_era" in enter or "advance_era" in enter,
          "crunch contract: Enter evolves (advance era)", enter[:120].replace("\n", " "))
    check("turret_%d" in body and "_buy_turret(slot)" in body,
          "crunch contract: T buys the third turret choice", body[:120].replace("\n", " "))
    sell = _action_branch(body, "sell")
    check("_sell_turret" in sell,
          "crunch contract: E opens the turret sell-choice sheet", sell[:120].replace("\n", " "))
    bound_tokens = re.findall(r'"([^"]+)"\s*:\s*(KEY_[A-Z0-9_]+)', shortcuts_src)
    action_keys = {action: key for action, key in bound_tokens}
    check(len(set(action_keys.values())) == len(action_keys),
          "crunch contract: canonical action keys are pairwise disjoint", str(action_keys))
    claimed = set(map(str, unit_keys)) | set(map(str, turret_keys))
    check(len(claimed) == len(unit_keys) + len(turret_keys),
          "crunch contract: unit and turret shortcut keys are disjoint", str(sorted(claimed)))
    check(not ({"SPACE", "ENTER", "KP_ENTER", "EQUAL", "MINUS", "PLUS"} & claimed),
          "crunch contract: Space/Enter/+/- are not reused as unit or turret keys",
          str(sorted(claimed)))


def check_hud_badges(roster_src: str) -> None:
    """Cost badge vs shortcut keycap: distinct widgets, not one button string.

    Accepted signals (any one per side): a widget variable/node whose name
    contains keycap/shortcut for the key, cost/badge/price for the price. The
    old single-string card (`"[%s]  %d" % [shortcut, cost]`) fails all three.
    """
    keycap_widget = re.search(
        r"\b\w*(keycap|shortcut_key|shortcut_label|shortcut_badge)\w*\s*[:=][^\n]*"
        r"(Label|Button|Panel|Control|TextureRect)\b"
        r"|\bname\s*=\s*\"(Keycap|ShortcutKey|ShortcutBadge)\"",
        roster_src, re.I) is not None
    cost_widget = re.search(
        r"\b\w*(cost_badge|cost_label|price_badge|price_label|badge)\w*\s*[:=][^\n]*"
        r"(Label|Button|Panel|Control|TextureRect)\b"
        r"|\bname\s*=\s*\"(CostBadge|PriceBadge|CostLabel|PriceLabel)\"",
        roster_src, re.I) is not None
    combined = any("button.text" in line and "[%s]" in line and "%d" in line
                   and "shortcut" in line
                   for line in roster_src.splitlines())
    check(keycap_widget, "crunch contract: roster card has a distinct shortcut keycap widget")
    check(cost_widget, "crunch contract: roster card has a distinct cost badge widget")
    check(not combined, "crunch contract: roster card does not print shortcut and cost in one button text")


def check_colourblind(team_src: str, hud_src: str, roster_src: str) -> None:
    rows = re.findall(
        r"(SIDE_PLAYER|SIDE_ENEMY)\s*:\s*Color\(([\d.]+),\s*([\d.]+),\s*([\d.]+)\)", team_src)
    rgb = {k: (float(r), float(g), float(b)) for k, r, g, b in rows}
    player = rgb.get("SIDE_PLAYER", (0.0, 0.0, 0.0))
    enemy = rgb.get("SIDE_ENEMY", (0.0, 0.0, 0.0))
    check(player[2] > player[0] and player[2] > player[1],
          "crunch contract: player team colour is blue-dominant", str(player))
    check(enemy[0] > enemy[1] > enemy[2],
          "crunch contract: enemy team colour is orange (red > green > blue)", str(enemy))
    check('"blue"' in team_src and '"orange"' in team_src,
          "crunch contract: team names are the words blue/orange, not red/green")
    check("YOU" in hud_src and "ENEMY" in hud_src,
          "crunch contract: HUD team rows carry YOU/ENEMY text labels, not colour alone")

    def dominant(colour: tuple[float, float, float]) -> str:
        return "rgb"[colour.index(max(colour))]

    named: dict[str, tuple[float, float, float]] = {}
    for name, r, g, b in re.findall(
            r"const\s+(READY_COLOUR|BLOCKED_COLOUR)\s*:?=\s*Color\(([\d.]+),\s*([\d.]+),\s*([\d.]+)\)",
            roster_src):
        named[name] = (float(r), float(g), float(b))
    if "READY_COLOUR" in named and "BLOCKED_COLOUR" in named:
        pair = {dominant(named["READY_COLOUR"]), dominant(named["BLOCKED_COLOUR"])}
        check(pair != {"r", "g"},
              "crunch contract: card ready/blocked colours are not a red/green pair",
              str(named))


def main() -> int:
    balance = load("balance.json")
    ages = load("ages.json")
    units = load("units.json")
    structures = load("structures.json")
    eras = ages.get("eras", [])
    unit_rows = units.get("units", [])
    structure_rows = structures.get("structures", [])
    if failures:
        return finish("crunch_contract")

    battle_src = _script("battle.gd")
    hud_src = _script("hud.gd")
    shortcuts_src = _script("keyboard_shortcuts.gd")
    roster_src = _script("roster_card.gd")
    team_src = _script("team_badge.gd")
    check(bool(battle_src), "battle.gd is readable")
    check(bool(hud_src), "hud.gd is readable")
    check(bool(shortcuts_src), "keyboard_shortcuts.gd is readable")
    check(bool(roster_src), "roster_card.gd is readable")

    check_roster(eras, unit_rows, balance)
    check_balance_against_contract(eras, unit_rows, structure_rows, balance)
    check_speed_api(battle_src, hud_src, shortcuts_src)
    check_shortcuts(hud_src, shortcuts_src, balance)
    check_hud_badges(roster_src)
    check_colourblind(team_src, hud_src, roster_src)
    return finish("crunch_contract")


if __name__ == "__main__":
    raise SystemExit(main())
