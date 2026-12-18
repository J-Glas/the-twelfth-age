"""Generate issue #247 before/after turret tuning and counterplay evidence."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from balance_sim import ROOT, load_data, run_turret_counterplay


def baseline_data(ref: str) -> dict:
    names = ("balance", "units", "ages", "structures", "specials")
    return {
        name: json.loads(subprocess.check_output(
            ["git", "show", f"{ref}:game/data/{name}.json"], cwd=ROOT, text=True))
        for name in names
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-ref", default="origin/crunch/tta-20261216")
    parser.add_argument("--output", type=Path,
                        default=ROOT / "docs" / "balance" / "ISSUE_247_TURRETS.md")
    args = parser.parse_args()
    before = baseline_data(args.baseline_ref)
    after = load_data()
    old = {row["id"]: row for row in before["structures"]["structures"]}
    lines = [
        "# Issue #247 — turret counterplay evidence", "",
        f"Baseline: `{args.baseline_ref}`. Current: working tree. "
        "Measured with `python3 scripts/turret_balance_sim.py`.", "",
        "The simulator now applies the shipped range multiplier and base-gap cap, "
        "and treats turrets as indestructible. Army attacks spend the same gold as "
        "the mounted turrets; composition is balanced by role within the population "
        "cap. Each wave starts 30% across the lane and runs for at most 90 seconds. "
        "The equivalent-cost table disables base retaliation to isolate mounted turrets; "
        "the full-army tables enable it unless stated otherwise.", "",
        "## Per-era damage", "",
        "| Era | Turret | Variant | Damage before → after | DPS before → after | DPS cut |",
        "| --- | --- | --- | ---: | ---: | ---: |",
    ]
    for row in after["structures"]["structures"]:
        previous = old[row["id"]]
        old_dps = previous["damage"] / previous["attack_interval"]
        new_dps = row["damage"] / row["attack_interval"]
        era = after["ages"]["eras"][row["era_index"]]["name"]
        lines.append(f"| {era} | {row['id']} | {row['variant']} | "
                     f"{previous['damage']} → {row['damage']} | "
                     f"{old_dps:.2f} → {new_dps:.2f} | {1 - new_dps / old_dps:.1%} |")
    lines += [
        "", "Range remains data-driven at the already-merged x4 multiplier in "
        "`balance.json`; this pass does not change range again. The issue's x8 "
        "observation predates that merged reduction.", "",
        "## Heavy-choice army counterplay", "",
        "| Era | Turrets | Army cost / turret cost | Army | Base damage before → after | "
        "Survivors before → after |",
        "| --- | ---: | ---: | --- | ---: | ---: |",
    ]
    for era_index in (0, 3, 10, 11):
        era = after["ages"]["eras"][era_index]
        turret_id = era["turrets"][-1]
        for count in (1, 2, 3):
            first = run_turret_counterplay(before, era_index, count, turret_id=turret_id,
                                           base_retaliation=False)
            second = run_turret_counterplay(after, era_index, count, turret_id=turret_id,
                                            base_retaliation=False)
            lines.append(
                f"| {era['name']} | {count} | {second['army_cost']:g} / "
                f"{second['turret_cost']:g} | {second['army_size']} "
                f"({second['army_composition']}) | {first['base_damage']:g} → "
                f"{second['base_damage']:g} | {first['army_survivors']} → "
                f"{second['army_survivors']} |")
    lines += [
        "", "A one-turret budget can field only a small early army, which cannot "
        "destroy an indestructible turret to open a path to the base. With base "
        "retaliation disabled to isolate the turrets, two- and three-turret "
        "equivalent-cost waves deal base damage and leave survivors in every "
        "representative era.", "",
        "## Full army versus heavy turrets, with base retaliation", "",
        "| Era | Turrets | Base damage before → after | Survivors before → after |",
        "| --- | ---: | ---: | ---: |",
    ]
    for era_index in (0, 3, 10, 11):
        era = after["ages"]["eras"][era_index]
        for count in (1, 2, 3):
            options = {"turret_id": era["turrets"][-1], "full_army": True}
            first = run_turret_counterplay(before, era_index, count, **options)
            second = run_turret_counterplay(after, era_index, count, **options)
            lines.append(f"| {era['name']} | {count} | {first['base_damage']:g} → "
                         f"{second['base_damage']:g} | {first['army_survivors']} → "
                         f"{second['army_survivors']} |")
    lines += [
        "", "## Three heavy turrets versus a full army, no base retaliation", "",
        "This isolates the issue requirement that three indestructible turrets alone "
        "must not delete a full army. The army fields the population cap with a "
        "balanced role mix; this is deliberately not gold-limited.", "",
        "| Era | Base damage before → after | Survivors before → after |",
        "| --- | ---: | ---: |",
    ]
    for era_index in (0, 3, 10, 11):
        era = after["ages"]["eras"][era_index]
        options = {"turret_id": era["turrets"][-1], "full_army": True,
                   "base_retaliation": False}
        first = run_turret_counterplay(before, era_index, 3, **options)
        second = run_turret_counterplay(after, era_index, 3, **options)
        lines.append(f"| {era['name']} | {first['base_damage']:g} → "
                     f"{second['base_damage']:g} | {first['army_survivors']} → "
                     f"{second['army_survivors']} |")
    lines += [
        "", "## Coordination", "",
        "- #240: difficulty tiers, unit stats and mega-unit stats are unchanged. "
        "The late-era rows include the age 10–12 heavy/mega turret choices and the "
        "same equivalent-cost army method can be reused for mega duels.",
        "- #241: mount anchors, shot origins and turret visuals are unchanged. "
        "Gameplay reach remains owned by `balance.json`, not mount geometry.",
        "- Turret cost, health, projectile speed, slots and indestructibility are "
        "unchanged. Only turret damage is tuned in `structures.json`.", "",
    ]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(lines), encoding="utf-8")
    print(args.output)


if __name__ == "__main__":
    main()
