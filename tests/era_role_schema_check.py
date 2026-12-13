"""Schema-level check that every era's units declare a role and a counter relationship in the data.

Release-readiness evidence for the night run: this suite asserts the *shape* of the roster data,
not tuned numbers, so it stays green while tuning moves and it is the interface the Sun Archer
role PR (issue #24) satisfies. Per era in game/data/ages.json it asserts:

  * every listed unit exists in game/data/units.json with a matching era_index;
  * every unit declares a `role` from the declared role vocabulary
    (balance.json `recruitment.role_labels`), and each era fields one unit per role;
  * every unit declares an `attack_type` and an `armor_class` from balance.json `combat`, the
    multiplier row resolves against every declared armour class, and the row declares a real
    counter relationship: at least one armour class it beats (> 1.0) and at least one it is
    weak against (< 1.0).

The optional `preferred_target` field is the #24 interface: when a unit declares it, it must
be a declared armour class that the unit's attack type beats. When no unit declares it yet
(the role PR has not landed), that check is reported as xfail with a clear note instead of
failing, so this suite can land before or alongside #24.

Run:
    python tests/era_role_schema_check.py
Exit code 0 means every hard check passed (xfail entries are listed, not failed); 1 means at
least one hard check failed.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "game" / "data"

failures: list[str] = []
xfails: list[str] = []
checks = 0


def check(condition: bool, label: str, detail: str = "") -> None:
    global checks
    checks += 1
    if condition:
        print(f"ok    {label}")
    else:
        failures.append(label if not detail else f"{label} ({detail})")
        print(f"FAIL  {label}  {detail}")


def xfail(label: str, note: str) -> None:
    """A check that depends on behavior a separate PR has not landed yet."""
    xfails.append(f"{label} ({note})")
    print(f"xfail {label}  {note}")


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


def main() -> int:
    ages = load("ages.json")
    units = load("units.json")
    balance = load("balance.json")
    if failures:
        print(json.dumps({"suite": "era_role_schema", "checks": checks,
                          "failures": len(failures), "failed": failures,
                          "xfail": xfails, "status": "FAIL"}))
        return 1

    combat = balance.get("combat", {})
    attack_types = combat.get("attack_types", [])
    armor_classes = combat.get("armor_classes", [])
    multipliers = combat.get("multipliers", {})
    # role_labels carries an "_about" prose key; the vocabulary is the data keys only.
    role_vocabulary = [k for k in balance.get("recruitment", {}).get("role_labels", {})
                       if not k.startswith("_")]

    unit_rows = units.get("units", [])
    by_id = {row.get("id"): row for row in unit_rows}

    check(len(role_vocabulary) >= 3 and len(set(role_vocabulary)) == len(role_vocabulary),
          "the role vocabulary is declared in balance.json recruitment.role_labels",
          str(role_vocabulary))

    eras = ages.get("eras", [])
    check(len(eras) == 3, "three eras are declared", str(len(eras)))
    check([e.get("index") for e in eras] == [0, 1, 2], "era indexes are 0, 1, 2")

    for era in eras:
        era_id = era.get("id", "?")
        roster = era.get("units", [])
        check(len(roster) == 3, f"era {era_id} fields three units", str(roster))
        era_roles: list[str] = []
        for unit_id in roster:
            row = by_id.get(unit_id)
            check(row is not None, f"era {era_id} unit {unit_id} exists in units.json")
            if row is None:
                continue
            check(int(row.get("era_index", -1)) == int(era.get("index", -2)),
                  f"{unit_id} is filed under era {era_id}",
                  f"era_index {row.get('era_index')}")

            # --- the declared role ---------------------------------------------------
            role = str(row.get("role", ""))
            check(role in role_vocabulary,
                  f"{unit_id} declares a role from the declared vocabulary", role)
            era_roles.append(role)

            # --- the declared counter relationship, resolvable in the matrix -----------
            attack = str(row.get("attack_type", ""))
            armour = str(row.get("armor_class", ""))
            check(attack in attack_types, f"{unit_id} declares a known attack_type", attack)
            check(armour in armor_classes, f"{unit_id} declares a known armor_class", armour)
            mult_row = multipliers.get(attack, {})
            check(all(c in mult_row for c in armor_classes),
                  f"the {attack} multiplier row covers every declared armour class")
            if mult_row:
                values = [float(mult_row[c]) for c in armor_classes]
                check(any(v > 1.0 for v in values),
                      f"{unit_id} ({attack}) beats at least one armour class",
                      str(mult_row))
                check(any(v < 1.0 for v in values),
                      f"{unit_id} ({attack}) is weak against at least one armour class",
                      str(mult_row))
        check(sorted(era_roles) == sorted(role_vocabulary),
              f"era {era_id} fields exactly one unit per declared role",
              str(era_roles))

    # --- the optional preferred_target interface (issue #24) ---------------------------
    declaring = [r for r in unit_rows if str(r.get("preferred_target", "")) != ""]
    if not declaring:
        xfail("a unit declares preferred_target",
               "no units.json row declares preferred_target yet - pending the Sun Archer "
               "role PR (issue #24); the schema accepts the field when it lands")
    else:
        for row in declaring:
            preferred = str(row.get("preferred_target", ""))
            check(preferred in armor_classes,
                  f"{row.get('id')} preferred_target is a declared armour class", preferred)
            vs_preferred = float(multipliers.get(str(row.get("attack_type", "")), {})
                                 .get(preferred, 0.0))
            check(vs_preferred > 1.0,
                  f"{row.get('id')} beats its declared preferred target",
                  f"multiplier {vs_preferred}")

    print(json.dumps({
        "suite": "era_role_schema",
        "checks": checks,
        "failures": len(failures),
        "failed": failures,
        "xfail": xfails,
        "status": "PASS" if not failures else "FAIL",
    }))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
