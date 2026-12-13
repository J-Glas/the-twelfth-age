"""Deterministic checks on the Sun Archer's lane role (issue #24).

The stat bump was measured and rejected (docs/decisions/2026-12-13-default-tier-and-fun-check.md),
so this suite does not assert numbers getting bigger. It asserts the *role*: the Sun Archer
declares a preferred target armour class, that preference is a real counter in the combat
matrix (strong against the preferred class, weak against the armoured ones), the targeting
rule in battle.gd actually reads the preference, and the other ranged units keep their
different answers. The movement half of the role is asserted too: the Sun Archer is the
only unit declaring a `kite_radius` inside its own firing range, `_kite_threat` reads it,
and `_unit_think` retreats from a closing enemy through it.

Run:
    tools/venv/Scripts/python.exe tests/sun_archer_role_check.py
Exit code 0 means every check passed; 1 means at least one failed.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "game" / "data"
SCRIPTS = ROOT / "game" / "scripts"

failures: list[str] = []
checks = 0


def check(condition: bool, label: str, detail: str = "") -> None:
    global checks
    checks += 1
    if condition:
        print(f"ok    {label}")
    else:
        failures.append(label if not detail else f"{label} ({detail})")
        print(f"FAIL  {label}  {detail}")


def load(name: str) -> dict:
    path = DATA / name
    if not path.is_file():
        failures.append(f"missing data file {name}")
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:  # pragma: no cover - only on a broken edit
        failures.append(f"{name} is not valid JSON: {exc}")
        return {}


def function_body(script: str, name: str) -> str:
    """The text of one GDScript function, from its `func` line to the next one."""
    match = re.search(rf"^func {re.escape(name)}\b.*?(?=^func |\Z)", script, re.M | re.S)
    return match.group(0) if match else ""


def main() -> int:
    balance = load("balance.json")
    units = load("units.json")
    unit_rows = units.get("units", [])
    by_id = {row["id"]: row for row in unit_rows}
    battle_gd = (SCRIPTS / "battle.gd").read_text(encoding="utf-8")

    combat = balance.get("combat", {})
    armor_classes = combat.get("armor_classes", [])
    multipliers = combat.get("multipliers", {})

    archer = by_id.get("mythic_sun_archer", {})
    check(bool(archer), "the Sun Archer row exists")
    if not archer:
        print(json.dumps({"suite": "sun_archer_role", "checks": checks,
                          "failures": len(failures), "failed": failures, "status": "FAIL"}))
        return 1
    check(archer.get("role") == "ranged" and int(archer.get("era_index", -1)) == 0,
          "the Sun Archer is the era 0 ranged unit",
          f"{archer.get('role')} era {archer.get('era_index')}")

    # --- the declared role: a preferred target that is a real armour class ------------
    preferred = str(archer.get("preferred_target", ""))
    check(preferred != "", "the Sun Archer declares a preferred_target")
    check(preferred in armor_classes,
          "the preferred target is a declared armour class", preferred)

    attack = str(archer.get("attack_type", ""))
    row = multipliers.get(attack, {})
    vs_preferred = float(row.get(preferred, 0.0))
    check(vs_preferred > 1.0,
          f"{attack} beats the preferred armour class {preferred}",
          f"multiplier {vs_preferred}")
    for armoured in ("plate", "shielded"):
        if armoured in armor_classes:
            vs_armoured = float(row.get(armoured, 1.0))
            check(vs_armoured < 1.0,
                  f"{attack} is wasted on {armoured}, so the counter has a cost",
                  f"multiplier {vs_armoured}")

    # --- the targeting rule implements the preference, in code and not in a stat --------
    acquire = function_body(battle_gd, "_acquire_target")
    check("preferred_target" in acquire,
          "_acquire_target reads the declared preferred_target")
    check("target_preference_bonus" in acquire,
          "_acquire_target reads the preference bonus from the data")
    spawn = function_body(battle_gd, "_spawn_unit")
    check('preferred_target' in spawn,
          "_spawn_unit copies preferred_target from the unit row")
    check("mythic_sun_archer" not in battle_gd,
          "no unit id is hard-coded in battle.gd; the role lives in data")

    # --- the bonus dominates any gap inside a weapon's range ---------------------------
    bonus = float(combat.get("target_preference_bonus", 0.0))
    max_range = max(float(r.get("attack_range", 0)) for r in unit_rows)
    unit_radius = float(balance.get("battlefield", {}).get("unit_radius", 40))
    check(bonus > max_range + 2 * unit_radius + 1,
          "the preference bonus outranks any in-range gap but not reach itself",
          f"bonus {bonus} vs max range {max_range} + radii {2 * unit_radius}")

    # --- scoping and differentiation from the other ranged units -----------------------
    declaring = [r["id"] for r in unit_rows if str(r.get("preferred_target", "")) != ""]
    check(declaring == ["mythic_sun_archer"],
          "exactly the Sun Archer declares a preferred target", str(declaring))
    ranged = [r for r in unit_rows if r.get("role") == "ranged"]
    check(len(ranged) == 3, "three ranged units across the eras", str(len(ranged)))
    others = [r for r in ranged if r["id"] != "mythic_sun_archer"]
    for other in others:
        check(str(other.get("preferred_target", "")) != preferred,
              f"{other['id']} does not share the Sun Archer's preference")
    by_role = {r["id"]: r for r in ranged}
    alchemist = by_role.get("arcane_alchemist", {})
    siege_radius = float(balance.get("recruitment", {}).get("siege_splash_radius", 40))
    check(float(alchemist.get("splash_radius", 0)) >= siege_radius,
          "the Alchemist stays the anti-pack splash answer")
    railgun = by_role.get("orbital_railgun", {})
    check(float(railgun.get("attack_range", 0)) > float(archer.get("attack_range", 0)),
          "the Railgun stays the extreme-reach single-target answer")

    # --- the movement trait: the skirmisher keeps its distance from closing melee --------
    kite = float(archer.get("kite_radius", 0.0))
    check(0.0 < kite < float(archer.get("attack_range", 0)),
          "the Sun Archer declares a kite radius inside its own firing range", str(kite))
    kiting = [r["id"] for r in unit_rows if float(r.get("kite_radius", 0.0)) > 0.0]
    check(kiting == ["mythic_sun_archer"],
          "exactly the Sun Archer kites", str(kiting))
    think = function_body(battle_gd, "_unit_think")
    check("_kite_threat" in think,
          "_unit_think retreats from a closing enemy via _kite_threat")
    threat_fn = function_body(battle_gd, "_kite_threat")
    check("kite_radius" in threat_fn,
          "_kite_threat reads the declared kite radius, so the trait is a data edit")
    check("kite_radius" in spawn,
          "_spawn_unit copies kite_radius from the unit row")

    print(json.dumps({
        "suite": "sun_archer_role",
        "checks": checks,
        "failures": len(failures),
        "failed": failures,
        "status": "PASS" if not failures else "FAIL",
    }))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
