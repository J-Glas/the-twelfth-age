"""Deterministic checks on the Sun Archer's lane role (issue #24).

The stat bump was measured and rejected (docs/decisions/2026-12-13-default-tier-and-fun-check.md),
so this suite does not assert numbers getting bigger. It asserts the *role*: the Sun Archer
declares a preferred target armour class, that preference is a real counter in the combat
matrix (strong against the preferred class, weak against the armoured ones), the targeting
rule in battle.gd actually reads the preference, and the other ranged units keep their
different answers. The shape of the role is asserted as well: no splash radius (it cannot
siege), a firing range past every melee body (it fires over the front line), and the lowest
sustained DPS of its era (it trades damage for the counter and the kite).
The movement half of the role is asserted too: the Sun Archer declares a
`kite_radius` inside its own firing range (as do the other first-three-era ranged units), `_kite_threat` reads it,
and `_unit_think` retreats from a closing enemy through it.

The fourth role per era (the skirmisher, added 2026-12-16) also declares a `preferred_target`,
so the scoping assertion moves from exactly one row in the roster to exactly one *ranged* row,
plus the rule that every other declaring row is a skirmisher whose preference is a real counter
in the combat matrix.

Run:
    tools/venv/Scripts/python.exe tests/sun_archer_role_check.py
Exit code 0 means every check passed; 1 means at least one failed.
"""

from __future__ import annotations

from checklib import SCRIPTS, check, finish, function_body, load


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
        return finish("sun_archer_role", status="FAIL")
    ages = load("ages.json").get("eras", [])
    mythic_index = next((int(e["index"]) for e in ages if e.get("id") == "mythic_dawn"), -1)
    check(archer.get("role") == "ranged" and int(archer.get("era_index", -1)) == mythic_index,
          "the Sun Archer is the Mythic Dawn ranged unit",
          f"{archer.get('role')} era {archer.get('era_index')} vs mythic_dawn {mythic_index}")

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
    ranged = [r for r in unit_rows if r.get("role") == "ranged"]
    ranged_declaring = [r["id"] for r in ranged if str(r.get("preferred_target", "")) != ""]
    check(ranged_declaring == ["mythic_sun_archer"],
          "among the ranged units exactly the Sun Archer declares a preferred target",
          str(ranged_declaring))
    check(len(ranged) == len(ages) == 12,
          "one ranged unit in each of the twelve eras", str(len(ranged)))
    others = [r for r in ranged if r["id"] != "mythic_sun_archer"]
    for other in others:
        check(str(other.get("preferred_target", "")) != preferred,
              f"{other['id']} does not share the Sun Archer's preference")
    # Every other row that declares a preference is its era's skirmisher, and that
    # preference has to be a real counter in the matrix as well: the field stays a counter
    # declaration and never leaks into a melee, siege or second ranged row.
    for row in unit_rows:
        if row.get("role") == "ranged" or str(row.get("preferred_target", "")) == "":
            continue
        other_pref = str(row["preferred_target"])
        other_attack = str(row.get("attack_type", ""))
        other_mult = multipliers.get(other_attack, {})
        check(row.get("role") == "skirmisher",
              f"{row['id']} declares a preference only because it is a skirmisher",
              str(row.get("role")))
        check(other_pref in armor_classes,
              f"{row['id']} prefers a declared armour class", other_pref)
        check(float(other_mult.get(other_pref, 0.0)) > 1.0,
              f"{other_attack} beats {row['id']}'s preferred armour class {other_pref}",
              f"multiplier {other_mult.get(other_pref)}")
        check(any(float(value) < 1.0 for value in other_mult.values()),
              f"{row['id']}'s attack type is resisted somewhere, so its counter has a cost")
    by_role = {r["id"]: r for r in ranged}
    alchemist = by_role.get("arcane_alchemist", {})
    siege_radius = float(balance.get("recruitment", {}).get("siege_splash_radius", 40))
    check(float(alchemist.get("splash_radius", 0)) >= siege_radius,
          "the Alchemist stays the anti-pack splash answer")
    railgun = by_role.get("orbital_railgun", {})
    check(float(railgun.get("attack_range", 0)) > float(archer.get("attack_range", 0)),
          "the Railgun stays the extreme-reach single-target answer")

    # --- the role in numbers: no siege, fire over the front line, fragile DPS ------------
    check(float(archer.get("splash_radius", 0)) == 0.0,
          "the Sun Archer cannot siege: its splash radius is zero",
          f"splash {archer.get('splash_radius')} vs siege_splash_radius {siege_radius}")
    melee_ranges = [float(r.get("attack_range", 0)) for r in unit_rows if r.get("role") == "melee"]
    check(float(archer.get("attack_range", 0)) > max(melee_ranges),
          "the Sun Archer fires over the melee front line",
          f"range {archer.get('attack_range')} vs melee {max(melee_ranges)}")
    dps = {r["id"]: float(r.get("damage", 0)) / float(r.get("attack_interval", 1))
           for r in ranged}
    # Ranged DPS scales up the twelve-era ladder, so "fragile" is era-relative: below
    # every ranged unit of its own and later eras, lowest DPS inside its own era, and
    # the ladder itself strictly rising (only the earlier Stone Slinger sits below it).
    later = [r for r in ranged if int(r["era_index"]) >= mythic_index
             and r["id"] != "mythic_sun_archer"]
    era_peers = [r for r in unit_rows if int(r["era_index"]) == mythic_index
                 and r["id"] != "mythic_sun_archer"]
    peer_dps = [float(r["damage"]) / float(r["attack_interval"]) for r in era_peers]
    ladder = [dps[r["id"]] for r in sorted(ranged, key=lambda r: int(r["era_index"]))]
    check(0.0 < dps["mythic_sun_archer"] < min(dps[r["id"]] for r in later)
          and dps["mythic_sun_archer"] < min(peer_dps)
          and all(b > a for a, b in zip(ladder, ladder[1:])),
          "the Sun Archer is the fragile one: lowest sustained DPS of its era and of "
          "every ranged unit from its era on, it trades damage for the counter and the kite",
          str({k: round(v, 2) for k, v in dps.items()}))

    # --- the movement trait: the skirmisher keeps its distance from closing melee --------
    kite = float(archer.get("kite_radius", 0.0))
    check(0.0 < kite < float(archer.get("attack_range", 0)),
          "the Sun Archer declares a kite radius inside its own firing range", str(kite))
    kiting = [r["id"] for r in unit_rows if float(r.get("kite_radius", 0.0)) > 0.0]
    # The twelve-era data declares the kite for the first three eras' ranged units and
    # for nobody later; hold exactly that set, each radius inside its firing range.
    early_ranged = [r["id"] for r in sorted(ranged, key=lambda r: int(r["era_index"]))
                    if int(r["era_index"]) <= mythic_index + 1]
    check(kiting == early_ranged and "mythic_sun_archer" in kiting
          and all(0.0 < float(by_id[k]["kite_radius"]) < float(by_id[k]["attack_range"])
                  for k in kiting),
          "exactly the first three eras' ranged units kite, radius inside range",
          str(kiting))
    think = function_body(battle_gd, "_unit_think")
    check("_kite_threat" in think,
          "_unit_think retreats from a closing enemy via _kite_threat")
    threat_fn = function_body(battle_gd, "_kite_threat")
    check("kite_radius" in threat_fn,
          "_kite_threat reads the declared kite radius, so the trait is a data edit")
    check("kite_radius" in spawn,
          "_spawn_unit copies kite_radius from the unit row")

    return finish("sun_archer_role")


if __name__ == "__main__":
    raise SystemExit(main())
