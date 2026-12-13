"""Deterministic checks on the balance data (REQ-B06, B09, D01).

This is not a playtest. It answers questions that are objectively answerable from
`game/data/`: are the eras coherent, does every era unlock something playable, do two units
have the same identity, is a tuned number hiding in a script instead of in the data.

Run:
    tools/venv/Scripts/python.exe tests/balance_check.py
Exit code 0 means every check passed; 1 means at least one failed.
"""

from __future__ import annotations

import json
import re

from checklib import ROOT, SCRIPTS, check, failures, finish, load


def report() -> int:
    return finish("balance")


def check_tables(eras: list, units: list, structures: list) -> None:
    seen = set()
    for table, rows in (("eras", eras), ("units", units), ("structures", structures)):
        for position, row in enumerate(rows):
            key = row.get("id")
            label = f"{table}[{position}]"
            if not isinstance(key, str) or not key.strip():
                check(False, f"{label} needs a nonempty id")
                continue
            check(key not in seen, f"{label} has a unique id", key)
            seen.add(key)
            if table == "eras":
                check(type(row.get("index")) is int and row["index"] == position,
                      f"{key} has the correct era index")
                roster = row.get("units")
                check(isinstance(roster, list) and all(isinstance(u, str) for u in roster)
                      and len(roster) == len(set(roster)), f"{key} lists distinct unit ids")
                continue

            cost = row.get("cost")
            check(type(cost) in (int, float) and cost > 0, f"{key} has a positive numeric cost", str(cost))
            index = row.get("era_index")
            if type(index) is not int or not 0 <= index < len(eras):
                check(False, f"{key} needs a valid era_index", str(index))
                continue
            era = eras[index]
            if table == "units":
                roster = era.get("units")
                check(isinstance(roster, list) and key in roster,
                      f"{key} appears in its unlock era", str(index))
            else:
                # Three turret choices per era (issue #170): the row must be one of its
                # era's exactly-three `turrets`, never another era's. No fallback to
                # the single `turret` field - that field names the default among the
                # three, it is not a one-turret schema.
                choices = era.get("turrets")
                check(isinstance(choices, list) and len(choices) == 3
                      and len(set(choices)) == 3,
                      f"era {era.get('id')} declares exactly 3 distinct turret choices",
                      str(choices))
                check(row.get("kind") == "turret" and isinstance(choices, list)
                      and key in choices,
                      f"{key} is a turret choice of its unlock era", str(index))


def check_animations(eras: list, units: list, structures: list) -> None:
    assets = ROOT / "game" / "assets"
    directory = assets / "units"
    sheets = json.loads((directory / "units_manifest.json").read_text(encoding="utf-8"))["units"]
    for row in units:
        key = row["id"]
        sheet = row.get("art") or key
        if not isinstance(sheet, str) or sheet not in sheets:
            check(False, f"{key} resolves to a unit sheet", str(sheet))
            continue
        cycles = sheets[sheet].get("cycles", {})
        # Match battle.gd frames_for: a missing PNG silently shortens the cycle.
        for cycle in ("idle", "walk", "attack", "hit", "death"):
            info = cycles.get(cycle, {})
            count = info.get("frames")
            if type(count) is not int or count <= 0:
                check(False, f"{key} needs a positive frame count for {cycle}", str(count))
                continue
            for team in ("blue", "orange"):
                folder = directory / sheet / cycle / team
                missing = [i for i in range(count) if not (folder / f"{cycle}_{i:02}.png").is_file()]
                check(team in info.get("teams", []) and not missing,
                      f"{key} has all frames for {sheet}/{cycle}/{team}", f"missing indices {missing}")

    for row in structures:
        # The legacy still uses art_era. ArtLibrary loads animated sheets by playable era.
        era = eras[row["era_index"]]["id"]
        for suffix in ("", "_orange"):
            path = assets / "structures" / f"turret_{era}{suffix}_sheet.png"
            check(path.is_file(), f"{row['id']} resolves to {path.name}")
        alias = row.get("art_era", "")
        check((assets / "structures" / f"turret_{alias}.png").is_file(),
              f"{row['id']} has a valid art_era", str(alias))


def main() -> int:
    balance = load("balance.json")
    ages = load("ages.json")
    units = load("units.json")
    structures = load("structures.json")

    eras = ages.get("eras", [])
    unit_rows = units.get("units", [])
    structure_rows = structures.get("structures", [])
    # Validate before indexing: a duplicate id would otherwise overwrite a row.
    check_tables(eras, unit_rows, structure_rows)
    if failures:
        return report()
    check_animations(eras, unit_rows, structure_rows)
    by_id = {row["id"]: row for row in unit_rows}

    # --- shape -------------------------------------------------------------------------
    for section in ("economy", "match", "battlefield", "ai", "base", "combat"):
        check(section in balance, f"balance has a {section} section")
    # The prototype matrix the owner locked: 3 eras x 3 roles (docs/GAME_DESIGN_SPEC.md §2).
    check(len(eras) == 3, "three playable prototype eras", str(len(eras)))
    check(len(unit_rows) == 9, "nine units, three roles in each era", str(len(unit_rows)))
    for era in eras:
        roles = sorted(unit_rows[i].get("role", "") for i, row in enumerate(unit_rows)
                       if row.get("era_index") == era.get("index"))
        check(roles == ["melee", "ranged", "siege"],
              f"{era.get('id')} fields exactly one melee, one ranged and one siege",
              str(roles))

    # --- the duel thresholds are data (REQ-G03, REQ-G04) --------------------------------
    # The measurement lives in the `duel` suite, which judges the matrix it just produced.
    # This side checks the numbers that judge it: a ceiling that exists, sits between an
    # even matchup and a guaranteed win, and a counter floor nobody can soften in data.
    duel = balance.get("duel", {})
    check("duel" in balance, "balance has a duel section")
    ceiling = float(duel.get("dominance_ceiling", -1))
    check(0.0 < ceiling < 1.0,
          "the dominance ceiling is a fraction between an even matchup and a certain win",
          str(duel.get("dominance_ceiling")))
    floor_pairs = int(duel.get("counter_pairs_minimum", 0))
    check(floor_pairs >= 4,
          "the counter floor is not below the four pairs REQ-G04 requires", str(floor_pairs))

    # --- attack and armour types (REQ-H07, T-J05, D73) ----------------------------------
    # The mechanism is adopted with a neutral baseline, and these checks are what keeps that
    # honest. They are about the data, not about play: whether a counter is *good* is judged
    # by the duel matrix, whether it is *expressible* is judged here.
    #
    # Three of them are gates the adoption could otherwise erode:
    #   - every declared attack type and armour class is used by a row, so the vocabulary
    #     cannot run ahead of the measurement (a type nobody fields is a design note dressed
    #     as data);
    #   - every pair has an explicit multiplier, so no exchange is decided by a silent
    #     fallback;
    #   - the neutral cell stays exactly 1.0, so the baseline the game shipped with cannot
    #     drift while a future counter is being tuned.
    combat = balance.get("combat", {})
    attack_types = combat.get("attack_types", [])
    armor_classes = combat.get("armor_classes", [])
    multipliers = combat.get("multipliers", {})
    check(isinstance(attack_types, list) and len(attack_types) >= 1,
          "combat declares at least one attack type", str(attack_types))
    check(isinstance(armor_classes, list) and len(armor_classes) >= 1,
          "combat declares at least one armour class", str(armor_classes))
    default_attack = combat.get("default_attack_type", "")
    default_armor = combat.get("default_armor_class", "")
    check(default_attack in attack_types,
          "the default attack type is a declared attack type", str(default_attack))
    check(default_armor in armor_classes,
          "the default armour class is a declared armour class", str(default_armor))

    for attack in attack_types:
        row = multipliers.get(attack)
        check(isinstance(row, dict), f"attack type {attack} has a multiplier row")
        if not isinstance(row, dict):
            continue
        for armor in armor_classes:
            value = row.get(armor)
            check(isinstance(value, (int, float)) and float(value) > 0.0,
                  f"{attack} against {armor} has a positive multiplier", str(value))
        extra = sorted(set(row) - set(armor_classes))
        check(not extra, f"{attack} has no multiplier for an undeclared armour class",
              str(extra))
    extra_attack = sorted(set(multipliers) - set(attack_types))
    check(not extra_attack, "no multiplier row for an undeclared attack type",
          str(extra_attack))
    neutral = multipliers.get("neutral", {})
    check(isinstance(neutral, dict) and float(neutral.get("neutral", -1)) == 1.0,
          "the neutral pair multiplies by exactly 1, the baseline the game ships with",
          str(neutral.get("neutral") if isinstance(neutral, dict) else neutral))

    # Issue #24: protected fire support against the Mythic heavy.
    archer = by_id.get("mythic_sun_archer", {})
    guard = by_id.get("mythic_hoplite", {})
    heavy = by_id.get("mythic_minotaur", {})
    check((archer.get("role"), archer.get("attack_type"), archer.get("armor_class"))
          == ("ranged", "fire", "cloth"), "Sun Archer is cloth-armoured fire support")
    fire = multipliers.get(archer.get("attack_type"), {})
    check(heavy.get("armor_class") == "hide" and guard.get("armor_class") == "bronze"
          and fire.get("hide", 0) > 1 and fire.get("cloth", 0) > 1
          and fire.get("bronze", 1) < 1 and fire.get("neutral") == 1,
          "Sun Archer counters Minotaurs and cloth but bronze resists its arrows")
    check(multipliers.get(guard.get("attack_type"), {}).get("cloth", 0) > 1,
          "Temple Guard punishes an exposed Sun Archer")
    check(archer.get("projectile") is True and archer.get("projectile_speed", 0) > 0
          and archer.get("splash_radius") == 0 and archer.get("damage", 0) > 0
          and archer.get("attack_interval", 0) > 0,
          "Sun Archer fires damaging single-target projectiles")
    check(all(archer.get("attack_range", 0) > front.get("attack_range", float("inf"))
              and 0 < archer.get("health", 0) < front.get("health", 0)
              for front in (guard, heavy)),
          "Sun Archer outranges both Mythic frontliners but has less health")

    used_attacks: set[str] = {str(combat.get("default_attack_type", ""))}
    used_classes: set[str] = {str(combat.get("default_armor_class", ""))}
    for rows in (unit_rows, structure_rows):
        for row in rows:
            attack = row.get("attack_type")
            armor = row.get("armor_class")
            check(isinstance(attack, str) and attack in attack_types,
                  f"{row['id']} declares a known attack type", str(attack))
            check(isinstance(armor, str) and armor in armor_classes,
                  f"{row['id']} declares a known armour class", str(armor))
            used_attacks.add(attack)
            used_classes.add(armor)
    check(set(attack_types) <= used_attacks,
          "every declared attack type is carried by a row that fields it",
          str(sorted(set(attack_types) - used_attacks)))
    check(set(armor_classes) <= used_classes,
          "every declared armour class is carried by a row that wears it",
          str(sorted(set(armor_classes) - used_classes)))

    # --- optional preferred_target and the preference bonus (issue #24) -----------------
    # A row's optional preferred_target must be empty or a declared armour class, and the
    # bonus the targeting rule subtracts for it must be a positive number. A typo in either
    # would read as "no preference" and turn the declared counter into a silent no-op, which
    # is exactly what this file exists to name (same failure mode as an undeclared type).
    bonus = combat.get("target_preference_bonus")
    check(isinstance(bonus, (int, float)) and float(bonus) > 0.0,
          "combat declares a positive target_preference_bonus", str(bonus))
    for rows in (unit_rows, structure_rows):
        for row in rows:
            if "preferred_target" not in row:
                continue
            preferred = row.get("preferred_target")
            check(preferred == "" or preferred in armor_classes,
                  f"{row['id']} preferred_target is empty or a declared armour class",
                  str(preferred))

    # --- eras --------------------------------------------------------------------------
    indices = [int(era.get("index", -1)) for era in eras]
    check(indices == list(range(len(eras))), "era indices are 0..n-1 in order", str(indices))
    previous_experience = -1.0
    previous_health = -1.0
    previous_rate = -1.0
    for era in eras:
        # The advance is bought with experience and nothing else
        # (docs/factory/BETA_DECISIONS.md: "XP only for Era Advance; Gold only for units and
        # turrets"), so the table may not price it in gold and the XP gate may not fall.
        check("advance_cost" not in era,
              f"era {era['id']} charges no gold for the advance",
              str(era.get("advance_cost")))
        experience = float(era.get("advance_experience", 0))
        check(experience >= previous_experience,
              f"era {era['id']} does not get cheaper in experience", str(experience))
        previous_experience = experience
        health = float(era.get("base_health", 0))
        check(health > previous_health, f"era {era['id']} raises base health", str(health))
        previous_health = health
        rate = float(era.get("supply_per_second", 0))
        check(rate > previous_rate, f"era {era['id']} raises the supply rate", str(rate))
        previous_rate = rate
        check(len(era.get("units", [])) >= 1, f"era {era['id']} unlocks at least one unit")
        check(era.get("turret", "") in {row["id"] for row in structure_rows},
              f"era {era['id']} names a defined turret")
        # Turret-default contract (issue #170): the era declares exactly three
        # turret choices, the default named by `turret` is one of them, and
        # every choice is a defined structure of this era. Readers that buy
        # without choosing (Q/AI/Python mirrors) resolve that named default;
        # list position is never the contract.
        turret_choices = era.get("turrets")
        check(isinstance(turret_choices, list) and len(turret_choices) == 3
              and len(set(turret_choices)) == 3,
              f"era {era['id']} declares exactly 3 distinct turret choices",
              str(turret_choices))
        if isinstance(turret_choices, list):
            check(era.get("turret", "") in turret_choices,
                  f"era {era['id']} default turret is one of its 3 choices",
                  str(era.get("turret")))
            by_turret_id = {row["id"]: row for row in structure_rows}
            for choice_id in turret_choices:
                choice_row = by_turret_id.get(choice_id)
                check(choice_row is not None
                      and int(choice_row.get("era_index", -1)) == int(era["index"]),
                      f"era {era['id']} choice {choice_id} is a defined turret of this era",
                      str(choice_row.get("era_index") if choice_row else None))

    # A cap below the dearest thing a bank must hold makes that body impossible to field, and
    # an AI that banks toward an unaffordable purchase stops buying. The advance is no longer
    # part of this: it costs experience, so what the cap has to clear is the dearest unit or
    # turret on the roster, not an era price.
    cap = float(balance.get("economy", {}).get("supply_cap", 0))
    dearest = max(float(row.get("cost", 0)) for row in list(unit_rows) + list(structure_rows))
    check(cap > dearest * 1.15,
          "the supply cap leaves room above the dearest body on the field", f"{cap} vs {dearest}")

    # --- unit / era consistency --------------------------------------------------------
    for era in eras:
        for unit_id in era.get("units", []):
            check(unit_id in by_id, f"era {era['id']} lists a defined unit", unit_id)
            if unit_id in by_id:
                check(int(by_id[unit_id]["era_index"]) <= int(era["index"]),
                      f"{unit_id} is not listed before its era unlocks it")

    unlocked_ever = set()
    for era in eras:
        unlocked_ever.update(era.get("units", []))
    for row in unit_rows:
        check(row["id"] in unlocked_ever,
              f"{row['id']} is reachable through some era roster")

    # --- match pacing (docs/factory/BETA_DECISIONS.md, issue #25) ----------------------
    # Default-tier matches target the 10-15 minute (600-900 s) band and resolve on a
    # destroyed base rather than on the clock. The hard time limit must sit above the
    # 15-minute pacing ceiling and symmetric attrition must begin inside the 10-15 minute
    # window so mid-game Era 1 fights play out naturally before late decay closes a stall.
    match_cfg = balance.get("match", {})
    attrition_cfg = match_cfg.get("attrition", {})
    match_seconds = float(match_cfg.get("time_limit_seconds", 0))
    attrition_start = float(attrition_cfg.get("starts_after_seconds", 0))
    attrition_rate = float(attrition_cfg.get("base_decay_fraction_per_second", 0))
    check(match_seconds > 900.0,
          "match time_limit_seconds exceeds the 15-minute (900 s) pacing ceiling",
          f"{match_seconds:.0f}s")
    check(600.0 <= attrition_start <= 900.0,
          "match attrition starts inside the 10-15 minute (600-900 s) pacing band",
          f"{attrition_start:.0f}s")
    check(attrition_start < match_seconds,
          "match attrition starts before the hard time limit",
          f"{attrition_start:.0f}s vs {match_seconds:.0f}s")
    check(attrition_rate > 0.0,
          "match attrition rate is positive so late stalemates end on a destroyed base",
          str(attrition_rate))

    # --- roster affordability (REQ-B09, REQ-D01) ---------------------------------------
    # T-D08: a roster entry a player cannot pay for is dead content. It happens two ways,
    # and both are objectively checkable: a cost above the supply cap, which no bank can
    # ever hold, and a cost the era's own trickle reaches so late that nobody waits for it.
    # The wait is expressed as a share of the match length rather than as an absolute
    # second count, so retuning the match keeps this check meaningful instead of pinning a
    # number that has to be edited whenever the time limit moves.
    budget_seconds = match_seconds * 0.25
    turret_by_id = {row["id"]: row for row in structure_rows}
    for era in eras:
        rate = float(era.get("supply_per_second", 0))
        for unit_id in era.get("units", []):
            if unit_id not in by_id:
                continue
            cost = float(by_id[unit_id]["cost"])
            check(cost <= cap,
                  f"{unit_id} costs no more than the supply cap in era {era['id']}",
                  f"{cost} vs {cap}")
            wait = cost / rate if rate > 0 else float("inf")
            check(wait <= budget_seconds,
                  f"era {era['id']} income reaches {unit_id} in time",
                  f"{wait:.1f}s of {budget_seconds:.0f}s")
        # Every offered turret choice must be reachable, not only the default:
        # a choice the bank can never reach is a dead button on the bar.
        for turret_id in era.get("turrets", [era.get("turret", "")]):
            turret = turret_by_id.get(turret_id)
            if turret is None:
                continue
            cost = float(turret["cost"])
            check(cost <= cap,
                  f"{turret['id']} costs no more than the supply cap in era {era['id']}",
                  f"{cost} vs {cap}")
            wait = cost / rate if rate > 0 else float("inf")
            check(wait <= budget_seconds,
                  f"era {era['id']} income reaches {turret['id']} in time",
                  f"{wait:.1f}s of {budget_seconds:.0f}s")

    # The opening bank buys nothing if it is below the cheapest era 0 roster entry, and the
    # first seconds of the match become a spectator sport that no player can act in.
    starting = float(balance.get("economy", {}).get("starting_supplies", 0))
    opening = [float(by_id[u]["cost"]) for u in eras[0].get("units", []) if u in by_id]
    if opening:
        check(min(opening) <= starting,
              "the starting supplies buy an era 0 unit immediately",
              f"{min(opening)} vs {starting}")

    # --- every era offers a real choice (REQ-G10) --------------------------------------
    # An era with one unit offers no decision, and an era with two units that do the same
    # job at nearly the same price also offers none. Two observable properties satisfy the
    # bar, and a roster needs only one of them: at least two distinct roles, so a player
    # buys reach or a body instead of the same answer twice, or a cost spread of 2x or more,
    # so a cheap wave and an expensive answer are two purchases at two bank sizes. The bar
    # itself is data (`roster` in balance.json), but data may only make it stricter than the
    # requirement - the two floors below are what stop a future edit from softening it.
    roster_rules = balance.get("roster", {})
    check(bool(roster_rules), "balance has a roster section")
    roles_min = int(roster_rules.get("distinct_roles_minimum", 0))
    spread_min = float(roster_rules.get("cost_spread_minimum", 0))
    check(roles_min >= 2,
          "the roster role floor is not below the two roles REQ-G10 requires", str(roles_min))
    check(spread_min >= 2.0,
          "the roster cost spread is not below the 2x REQ-G10 requires", str(spread_min))
    for era in eras:
        roster = [by_id[unit_id] for unit_id in era.get("units", []) if unit_id in by_id]
        if len(roster) < 2:
            continue
        era_roles = sorted({row["role"] for row in roster})
        costs = [float(row["cost"]) for row in roster]
        cheapest, dearest = min(costs), max(costs)
        spread = dearest / cheapest if cheapest > 0 else 0.0
        check(len(era_roles) >= roles_min or spread >= spread_min,
              f"era {era['id']} offers a real choice",
              f"{len(era_roles)} distinct roles {era_roles}, cost spread {spread:.2f}x"
              f" on {len(roster)} units")

    # --- unit identity -----------------------------------------------------------------
    for row in unit_rows:
        for field in ("cost", "health", "damage", "attack_range", "attack_interval",
                      "move_speed", "bounty"):
            check(float(row.get(field, -1)) > 0, f"{row['id']} has a positive {field}")
        gap = float(row["attack_range"])
        role = str(row.get("role", ""))
        if row.get("projectile") or role == "ranged":
            check(gap >= 100.0, f"{row['id']} is ranged but has a short range", str(gap))
        elif role == "siege":
            # A siege body swings from just outside a melee body's reach and splashes, so its
            # reach is short but not a swordsman's.
            check(gap <= 60.0, f"{row['id']} is siege but has a ranged reach", str(gap))
        else:
            check(gap <= 40.0, f"{row['id']} is melee but has a long range", str(gap))

    signatures: dict[tuple, str] = {}
    for row in unit_rows:
        signature = (
            row["cost"], row["health"], row["damage"], row["attack_range"],
            row["attack_interval"], row["move_speed"], bool(row["projectile"]),
        )
        check(signature not in signatures, f"{row['id']} has a distinct stat line",
              signatures.get(signature, ""))
        signatures[signature] = row["id"]

    roles = {row["role"] for row in unit_rows}
    check({"melee", "ranged"} <= roles, "both melee and ranged units exist", str(roles))

    # --- structures --------------------------------------------------------------------
    for row in structure_rows:
        for field in ("cost", "health", "damage", "attack_range", "attack_interval"):
            check(float(row.get(field, -1)) > 0, f"{row['id']} has a positive {field}")

    # --- no tuning hidden in a script (REQ-B09) ----------------------------------------
    script_text = "\n".join(
        path.read_text(encoding="utf-8", errors="replace")
        for path in sorted(SCRIPTS.glob("*.gd"))
    )
    for row in unit_rows:
        check(row["id"] not in script_text,
              f"{row['id']} is referenced by id only through data, not in a script")
    for row in structure_rows:
        check(row["id"] not in script_text,
              f"{row['id']} is referenced by id only through data, not in a script")
    # A tuned stat written into GDScript would show up as an assignment of a number to a
    # field the data owns. This looks for the plain shape `damage = 17` in a script.
    for field in ("cost", "bounty", "attack_interval"):
        hits = re.findall(rf"\b{field}\s*=\s*[0-9]", script_text)
        check(not hits, f"no script hard-codes a {field} value", str(hits))

    return report()


if __name__ == "__main__":
    raise SystemExit(main())
