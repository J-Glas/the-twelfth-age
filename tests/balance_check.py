"""Deterministic checks on the balance data (REQ-B06, B09, D01).

This is not a playtest. It answers questions that are objectively answerable from
`game/data/`: are the eras coherent, does every era unlock something playable, do two units
have the same identity, is a tuned number hiding in a script instead of in the data.

Run:
    tools/venv/Scripts/python.exe tests/balance_check.py
Exit code 0 means every check passed; 1 means at least one failed.
"""

from __future__ import annotations

import hashlib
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


def load_report(name: str) -> dict:
    """A committed measurement artefact. A missing one is a failure, not a skip: the published
    balance table is built from these files, and a file that is not there is a report nobody
    can reproduce."""
    path = ROOT / "reports" / name
    if not path.is_file():
        failures.append(f"missing measurement artefact reports/{name}")
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:  # pragma: no cover - only on a broken write
        failures.append(f"reports/{name} is not valid JSON: {exc}")
        return {}


def _balance_sha256() -> str:
    """The digest the artefacts record, canonicalised the way Godot computes it: a CRLF
    checkout must not change a number that says "the data is unchanged"."""
    raw = (DATA / "balance.json").read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()


def main() -> int:
    balance = load("balance.json")
    ages = load("ages.json")
    units = load("units.json")
    structures = load("structures.json")

    eras = ages.get("eras", [])
    unit_rows = units.get("units", [])
    structure_rows = structures.get("structures", [])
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

    # --- eras --------------------------------------------------------------------------
    indices = [int(era.get("index", -1)) for era in eras]
    check(indices == list(range(len(eras))), "era indices are 0..n-1 in order", str(indices))
    previous_cost = -1.0
    previous_health = -1.0
    previous_rate = -1.0
    for era in eras:
        cost = float(era.get("advance_cost", 0))
        check(cost >= previous_cost, f"era {era['id']} does not get cheaper", str(cost))
        previous_cost = cost
        health = float(era.get("base_health", 0))
        check(health > previous_health, f"era {era['id']} raises base health", str(health))
        previous_health = health
        rate = float(era.get("supply_per_second", 0))
        check(rate > previous_rate, f"era {era['id']} raises the supply rate", str(rate))
        previous_rate = rate
        check(len(era.get("units", [])) >= 1, f"era {era['id']} unlocks at least one unit")
        check(era.get("turret", "") in {row["id"] for row in structure_rows},
              f"era {era['id']} names a defined turret")

    # A cap below the most expensive era makes that era unreachable, and an AI that banks
    # toward an unaffordable era stops buying units entirely. This is exactly the failure
    # the first autonomous run hit, so it is a check now.
    cap = float(balance.get("economy", {}).get("supply_cap", 0))
    dearest = max(float(era.get("advance_cost", 0)) for era in eras)
    check(cap > dearest * 1.15,
          "the supply cap leaves room above the most expensive era", f"{cap} vs {dearest}")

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

    # --- roster affordability (REQ-B09, REQ-D01) ---------------------------------------
    # T-D08: a roster entry a player cannot pay for is dead content. It happens two ways,
    # and both are objectively checkable: a cost above the supply cap, which no bank can
    # ever hold, and a cost the era's own trickle reaches so late that nobody waits for it.
    # The wait is expressed as a share of the match length rather than as an absolute
    # second count, so retuning the match keeps this check meaningful instead of pinning a
    # number that has to be edited whenever the time limit moves.
    match_seconds = float(balance.get("match", {}).get("time_limit_seconds", 0))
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
        turret = turret_by_id.get(era.get("turret", ""))
        if turret is not None:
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

    # --- the evidence a balance decision is read from (issue #5) -----------------------
    # The two artefacts are committed measurements, not source: `reports/duel_matrix.json`
    # (written by game/tests/duel.gd) and `reports/difficulty_ladder.json` (written by
    # game/tests/difficulty.gd). Both pin themselves to the data they were measured from, and
    # `scripts/balance_playtest.py` builds the published table out of them. A report cannot be
    # judged here - only whether the evidence it reads is complete, closed and current.
    duel = load_report("duel_matrix.json")
    playtest = (duel.get("summary") or {}).get("playtest") or {}
    roster = [row for row in playtest.get("units", []) if isinstance(row, dict)]
    seeds = len((duel.get("rules") or {}).get("seeds") or [])
    check(len(roster) == len(unit_rows),
          "the duel matrix measures every roster unit", f"{len(roster)} of {len(unit_rows)}")
    check(sorted(str(row.get("id")) for row in roster) == sorted(by_id),
          "the duel matrix measures the units the roster declares")
    wins = sum(int(row.get("wins", 0)) for row in roster)
    losses = sum(int(row.get("losses", 0)) for row in roster)
    draws = sum(int(row.get("draws", 0)) for row in roster)
    check(wins == losses, "every duel in the matrix has one winner and one loser",
          f"{wins} wins, {losses} losses")
    expected_matchups = 2 * (len(unit_rows) - 1)
    check(all(int(row.get("matchups", -1)) == expected_matchups for row in roster),
          "every unit in the matrix met the whole roster from both sides",
          str(expected_matchups))
    check(wins + losses + draws == len(unit_rows) * expected_matchups,
          "the matrix winrate ledger accounts for every matchup")
    check(all(0.0 <= float(row.get("winrate", -1)) <= 1.0 for row in roster),
          "every winrate in the matrix is a fraction")
    check(all(int((row.get("ttk") or {}).get("runs", -1)) == expected_matchups * seeds
              for row in roster),
          "every unit in the matrix carries a time to kill for every run it was in")
    eras_measured = [row for row in playtest.get("eras", []) if isinstance(row, dict)]
    check(sorted(int(row.get("era_index", -1)) for row in eras_measured)
          == sorted(int(era.get("index", -1)) for era in eras),
          "the matrix measures every era the ages declare")
    check(sum(int(row.get("units", 0)) for row in eras_measured) == len(unit_rows),
          "every unit in the matrix belongs to exactly one era")

    ladder = load_report("difficulty_ladder.json")
    ladder_tiers = [row for row in ladder.get("tiers", []) if isinstance(row, dict)]
    basic = [row for row in ladder_tiers if str(row.get("policy")) == "basic"]
    check(sorted(str(row.get("tier")) for row in basic)
          == sorted(str(tier.get("id")) for tier in balance.get("difficulty", {})
                    .get("tiers", [])),
          "the ladder spot check samples every declared tier")
    check(len(ladder.get("matches", [])) == len(ladder_tiers)
          * len((ladder.get("rules") or {}).get("seeds") or []),
          "the ladder artefact holds one row per sampled match",
          f"{len(ladder.get('matches', []))} rows for {len(ladder_tiers)} tier rows")
    check(str(ladder.get("balance_sha256", "")) == _balance_sha256(),
          "the ladder spot check was measured from the current balance.json")

    # A declared inversion is a recorded defect. It has to match the matchups table beside
    # it, so a declaration cannot linger after the tier it names was fixed - the same rule the
    # `difficulty` suite enforces from the other side.
    declared = {
        (str(entry.get("tier")), str(entry.get("easier_than")))
        for entry in balance.get("difficulty", {}).get("spot_check", {})
        .get("known_inversions", [])
        if isinstance(entry, dict)
    }
    measured = {
        (str(basic[index]["tier"]), str(basic[index - 1]["tier"]))
        for index in range(1, len(basic))
        if float(basic[index].get("player_base", 0.0))
        > float(basic[index - 1].get("player_base", 0.0))
    }
    check(declared == measured,
          "every declared difficulty inversion is one the ladder artefact still measures",
          f"declared {sorted(declared)}, measured {sorted(measured)}")

    print(json.dumps({
        "suite": "balance",
        "checks": checks,
        "failures": len(failures),
        "failed": failures,
        "status": "PASS" if not failures else "FAIL",
    }))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
