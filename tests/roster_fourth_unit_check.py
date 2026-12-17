"""Lock the four-role era rosters, skirmisher counterplay and recruitment keys.

Reads only game/data. Run with python tests/roster_fourth_unit_check.py;
the exit status is 0 for a pass and 1 for a failure.
"""

from __future__ import annotations

from collections import Counter

from checklib import check, failures, finish, load


def main() -> int:
    ages = load("ages.json")
    units = load("units.json")
    balance = load("balance.json")
    if failures:
        return finish("roster_fourth_unit")

    eras = ages.get("eras", [])
    rows = units.get("units", [])
    by_id = {row.get("id"): row for row in rows}
    roster_ids = [unit_id for era in eras for unit_id in era.get("units", [])]
    check(len(rows) == 4 * len(eras), "four unit rows per era", str(len(rows)))
    check(len(by_id) == len(rows), "unit row ids are distinct")
    check(Counter(roster_ids) == Counter(row.get("id") for row in rows),
          "every unit row is reachable from exactly one era roster")

    recruitment = balance.get("recruitment", {})
    roles = [key for key in recruitment.get("role_labels", {}) if not key.startswith("_")]
    glyphs = recruitment.get("role_glyphs", {})
    check(len(roles) == 4 and "skirmisher" in roles,
          "four declared roles include skirmisher", str(roles))
    check(all(glyphs.get(role) for role in roles), "every role has a glyph")
    check(recruitment.get("shortcut_keys") == ["1", "2", "3", "4"],
          "four recruitment shortcut keys")

    multipliers = balance.get("combat", {}).get("multipliers", {})
    costs: dict[str, list[float]] = {role: [] for role in roles}
    for era in eras:
        era_id = era.get("id", "?")
        roster = era.get("units", [])
        check(len(roster) == 4 and len(set(roster)) == 4,
              f"era {era_id} lists four distinct units", str(roster))
        era_rows = [by_id[unit_id] for unit_id in roster if unit_id in by_id]
        era_roles = [row.get("role") for row in era_rows]
        check(Counter(era_roles) == Counter(roles),
              f"era {era_id} fields one unit per declared role", str(era_roles))
        role_rows = {row.get("role"): row for row in era_rows}
        order = ("melee", "skirmisher", "ranged", "siege")
        check(all(role in role_rows for role in order)
              and all(role_rows[a]["cost"] < role_rows[b]["cost"]
                      for a, b in zip(order, order[1:])),
              f"era {era_id} costs increase melee to siege")
        for role in roles:
            if role in role_rows:
                costs[role].append(role_rows[role]["cost"])

        skirmisher = role_rows.get("skirmisher")
        if not skirmisher:
            check(False, f"era {era_id} has a skirmisher to validate")
            continue
        melee = role_rows.get("melee", {})
        ranged = role_rows.get("ranged", {})
        check(skirmisher.get("splash_radius") == 0, f"era {era_id} skirmisher has no splash")
        check(skirmisher.get("projectile") is False, f"era {era_id} skirmisher has no projectile")
        check(skirmisher.get("attack_range", float("inf")) <= 40,
              f"era {era_id} skirmisher has melee reach")
        check(skirmisher.get("health", float("inf")) < melee.get("health", 0),
              f"era {era_id} skirmisher is more fragile than melee")
        check(skirmisher.get("move_speed", 0) > melee.get("move_speed", float("inf")),
              f"era {era_id} skirmisher is faster than melee")
        preferred = skirmisher.get("preferred_target")
        check(bool(preferred) and preferred == ranged.get("armor_class"),
              f"era {era_id} skirmisher prefers ranged armour")
        attack_row = multipliers.get(skirmisher.get("attack_type"), {})
        check(attack_row.get(preferred, 0) > 1.0,
              f"era {era_id} skirmisher beats its preferred target")
        check(any(value < 1.0 for value in attack_row.values()),
              f"era {era_id} skirmisher attack is resisted")

    for role, ladder in costs.items():
        check(len(ladder) == len(eras) and all(a < b for a, b in zip(ladder, ladder[1:])),
              f"{role} costs increase strictly along the era ladder", str(ladder))
    return finish("roster_fourth_unit")


if __name__ == "__main__":
    raise SystemExit(main())
