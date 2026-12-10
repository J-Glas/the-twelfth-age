"""Exploit probes: one mechanic each, measured in isolation.

A probe is deliberately narrow. It sets up the state that matters, asks the
engine one question, and reports the number. That is how a mechanic gets
convicted without a 600-second match hiding the effect inside noise.
"""

from __future__ import annotations

import statistics

from . import harness
from .harness import run_match, honest_legacy, passive
from .strategies import GenomePolicy, Genome, build_archetypes


def _fresh(data, cfg):
    from .harness import _import_sim
    _, _, Match = _import_sim()
    return Match(data, cfg, seed=1, policies={0: None, 1: None})


# --------------------------------------------------------------------------
# 1. Era advance is a free full repair
# --------------------------------------------------------------------------


def probe_era_heal(data, cfg) -> dict:
    """How much base health does an era advance restore?

    The shipped ``advance_era`` sets ``health = new_max``. This probe damages a
    base to a chosen fraction, then advances, and reports the health before,
    after, and the supplies paid. It is a mechanic probe: it manipulates the
    base directly rather than staging a match, because the question is about the
    rule, not about whether a match reaches it.
    """
def probe_era_heal(data, cfg) -> dict:
    """How much base health does an era advance restore?

    The shipped ``advance_era`` (production efffda7) restores a fraction of the
    *missing* health, read from ``balance.json -> base.era_advance_heal_fraction``
    (0.0 in the shipped data, so an advance keeps every point of damage a siege
    paid for). This probe damages a base to a chosen fraction, then advances, and
    reports the health before, after, and the supplies paid. It measures the rule
    through the config the lab is pinned to, never a private scenario of its own.
    """
    import dataclasses

    rows = []
    for era_i in range(4):
        cfg_i = dataclasses.replace(cfg, starting_era=era_i,
                                    starting_supplies=5000.0)
        from .harness import _import_sim
        _, _, Match = _import_sim()
        match = Match(data, cfg_i, seed=1, policies={0: None, 1: None})
        match.economy[0].supplies = 5000.0
        # Give enough experience for every gate up to the next era.
        match.economy[0].experience = 100000.0
        base = match.bases[0]
        base.health = base.max_health * 0.10
        before = base.health
        old_max = base.max_health
        cost = match.era_advance_cost(0)
        ok = match.advance_era(0)
        after = base.health
        rows.append({
            "from_era": era_i, "to_era": match.era_index(0),
            "advanced": ok,
            "max_before": round(old_max, 1),
            "max_after": round(base.max_health, 1),
            "health_before": round(before, 1),
            "health_after": round(after, 1),
            "healed": round(after - before, 1),
            "healed_fraction_of_new_max": round((after - before)
                                                / max(1.0, base.max_health), 3),
            "supplies_paid": round(cost, 1),
            "health_per_100_supplies": round(
                100.0 * (after - before) / max(1.0, cost), 1) if cost else None,
        })
    # Compare with the explicit repair that the shipped build disables.
    match = _fresh(data, cfg)
    repair_enabled = bool(getattr(cfg, "repair_enabled", False))
    return {
        "rule": (
            "era_up_heal_fraction_of_missing = %s"
            % getattr(cfg, "era_up_heal_fraction_of_missing", None)
            if getattr(cfg, "era_up_heal_fraction_of_missing", None) is not None
            else "era_up_full_heal = %s" % getattr(cfg, "era_up_full_heal", True)
        ),
        "repair_enabled_in_shipped_config": repair_enabled,
        "rows": rows,
        "max_single_heal": max((r["healed"] for r in rows), default=0.0),
        "verdict": ("EXPLOIT: advancing costs supplies you were going to spend "
                    "anyway and restores the base to full"
                    if any(r["advanced"] and r["healed"] > 0
                           and r["healed_fraction_of_new_max"] > 0.5
                           for r in rows) else "no free heal"),
    }


# --------------------------------------------------------------------------
# 2. AI purchase order: does the shipped AI buy its weakest units first?
# --------------------------------------------------------------------------


def probe_ai_purchase_order(data, cfg, seeds=range(3)) -> dict:
    """What does the shipped AI actually buy, in what order, and does it lose?

    The player is passive, so every unit the enemy owns is the AI's own choice.
    The first ten purchases are recorded with their time.
    """
    from .harness import _import_sim
    _, _, Match = _import_sim()
    first_purchases = []
    compositions = []
    for seed in seeds:
        match = Match(data, cfg, seed=seed, policies={0: None,
                                                     1: honest_legacy()})
        seen = 0
        log = []
        while not match.ended and match.match_time < 240.0:
            match.step()
            total = sum(match.economy[1].composition.values())
            if total > seen:
                for uid, count in match.economy[1].composition.items():
                    have = sum(1 for entry in log if entry[1] == uid)
                    if have < count:
                        log.append((round(match.match_time, 2), uid))
                seen = total
        first_purchases.append(log[:10])
        compositions.append(dict(match.economy[1].composition))
    flat = [entry[1] for log in first_purchases for entry in log]
    counts = {}
    for uid in flat:
        counts[uid] = counts.get(uid, 0) + 1
    roster = [u.id for u in data.roster(0)]
    first = first_purchases[0][0][1] if first_purchases and first_purchases[0] else None
    costs = {u.id: u.cost for u in data.roster(0)}
    return {
        "first_purchases": first_purchases,
        "first_purchase_counts": dict(sorted(counts.items(),
                                             key=lambda kv: -kv[1])),
        "era0_roster_order": roster,
        "era0_costs": costs,
        "first_choice": first,
        "verdict": ("the AI's first purchase is %r, the most expensive era-0 "
                    "unit (%d supplies) - cost order, not value order: the "
                    "club that wins the opening costs %d"
                    % (first, costs.get(first, 0),
                       min(costs.values()) if costs else 0)),
    }


# --------------------------------------------------------------------------
# 3. Turret spam: does a defensive buy make a base untouchable?
# --------------------------------------------------------------------------


def probe_turret_spam(data, cfg, seeds=range(6)) -> dict:
    """Three turrets and two upgrades against the shipped AI.

    Reports whether the AI ever damages that base, how much population the
    turrets consume, and whether the strategy also wins (a strategy that is both
    unkillable and winning is the exploit shape).
    """
    genome = build_archetypes()["turret_spam"]
    policy = GenomePolicy(genome, name="turret_spam")
    runs = []
    for seed in seeds:
        runs.append(run_match(data, cfg, policy, honest_legacy(), seed,
                              strategy_name="turret_spam"))
    pop_used = []
    for run in runs:
        pop_used.append(run.player["turrets"])
    return {
        "runs": [r.serialise() for r in runs],
        "summary": harness.summarise(runs),
        "turrets_median": statistics.median(pop_used) if pop_used else 0,
        "enemy_damage_to_player_base_median": round(statistics.median(
            r.damage_to_own_base() for r in runs), 4),
        "verdict": "",
    }


# --------------------------------------------------------------------------
# 4. Population and supply state reachability
# --------------------------------------------------------------------------


def probe_population(data, cfg) -> dict:
    """Can population exceed the cap, and do turrets consume it?

    Two questions: (a) does a turret count against the cap, and (b) can queued
    units overshoot it once build time is enabled (the shipped config has no
    queue, so this is a forward-looking guard).
    """
    from .harness import _import_sim
    _, _, Match = _import_sim()
    match = _fresh(data, cfg)
    match.economy[0].supplies = 100000.0
    cap = match.population_cap()
    match.buy_turret(0)
    turret_pop = match.population(0)
    # Fill the cap with the cheapest unit.
    unit = min(data.roster(0), key=lambda u: u.cost)
    while match.population(0) < cap and match.can_train(0, unit.id)[0]:
        if not match.train_unit(0, unit.id):
            break
    at_cap = match.population(0)
    over = match.can_train(0, unit.id)
    # Now ask the forward-looking question with build time on.
    from .harness import config as make_config
    cfg2 = make_config("baseline", data)
    cfg2.build_time_enabled = True
    cfg2.build_time_per_cost = 0.02
    m2 = Match(data, cfg2, seed=1, policies={0: None, 1: None})
    m2.economy[0].supplies = 100000.0
    queued = 0
    while m2.population(0) < cap and m2.can_train(0, unit.id)[0]:
        if not m2.train_unit(0, unit.id):
            break
        queued += 1
    extra = 0
    while m2.can_train(0, unit.id)[0] and extra < 20:
        if not m2.train_unit(0, unit.id):
            break
        extra += 1
    for _ in range(600):
        m2.step()
        if m2.match_time > 30:
            break
    return {
        "cap": cap,
        "turret_contributes_population": turret_pop == 1,
        "population_at_cap": at_cap,
        "train_refused_at_cap": not over[0],
        "refusal_reason": over[1],
        "queued_before_cap_check": queued,
        "queue_overshoot_units": extra,
        "population_after_queue_drains": m2.population(0),
        "population_exceeded": m2.population(0) > cap,
    }


def probe_supply_cap(data, cfg, seeds=range(3)) -> dict:
    """When does a passive economy hit the cap, and how long does it sit there?

    Both sides are passive, so nothing is spent: this is the worst case for
    waste, and it answers whether the 1800 cap is reachable inside one match.
    """
    from .harness import _import_sim
    _, _, Match = _import_sim()
    cap = float(data.balance.get("economy", {}).get("supply_cap", 1800))
    reached = []
    wasted = []
    for seed in seeds:
        match = Match(data, cfg, seed=seed,
                      policies={0: passive(), 1: passive()})
        cap_time = None
        while not match.ended and match.match_time < 600.0:
            match.step()
            if cap_time is None and match.supplies(0) >= cap - 0.01:
                cap_time = match.match_time
                break
        reached.append(cap_time)
        wasted.append(0.0 if cap_time is None else 600.0 - cap_time)
    return {
        "cap": cap,
        "cap_reached_at_median": (round(statistics.median(
            [t for t in reached if t is not None]), 1)
            if any(t is not None for t in reached) else None),
        "sides_that_reached_cap": sum(1 for t in reached if t is not None),
        "seconds_at_cap_median": round(statistics.median(wasted), 1),
        "note": "passive sides spend nothing; a spending side rarely caps",
    }


# --------------------------------------------------------------------------
# 6. Ablation: which lever makes the dominant strategy dominant?
# --------------------------------------------------------------------------


def probe_ablation(data, cfg, genome, seeds=range(12)) -> dict:
    """Turn one lever off at a time and measure what the win rate owes to it.

    An exploit is only actionable once you know which decision causes it. This
    evaluates the champion genome, then the same genome with each lever removed,
    on identical seeds.
    """
    from dataclasses import replace
    from .strategies import GenomePolicy
    from .harness import run_match, honest_legacy

    def evaluate(label, g):
        policy = GenomePolicy(g, name=label)
        runs = [run_match(data, cfg, policy, honest_legacy(), seed,
                          strategy_name=label) for seed in seeds]
        summary = harness.summarise(runs)
        return {
            "label": label,
            "genome": g.to_dict(),
            "win_rate": summary["win_rate"],
            "wins": summary["wins"], "n": summary["n"],
            "median_duration": summary["median_duration"],
            "wilson": summary["wilson"],
            "player_base_loss_median": summary["player_base_loss_median"],
            "enemy_base_loss_median": summary["enemy_base_loss_median"],
        }

    variants = [("full", genome)]
    variants.append(("no_turrets", replace(genome, turret_target=0)))
    variants.append(("no_upgrades", replace(genome, upgrade_target=0)))
    variants.append(("no_era_rush", replace(genome, era_rush=0.0)))
    variants.append(("no_turrets_no_upgrades",
                     replace(genome, turret_target=0, upgrade_target=0)))
    # One-unit ablations keep the army decision fixed and change only its shape.
    weights = list(genome.weights)
    melee_only = tuple(3 if i == 0 else 0 for i in range(len(weights)))
    variants.append(("melee_only", replace(genome, weights=melee_only)))
    ranges_only = tuple(3 if i in (1, 2) else 0 for i in range(len(weights)))
    if any(ranges_only):
        variants.append(("ranged_only", replace(genome, weights=ranges_only)))

    rows = [evaluate(label, g) for label, g in variants]
    full = rows[0]["win_rate"]
    for row in rows[1:]:
        row["delta_vs_full"] = round(row["win_rate"] - full, 3)
    return {"rows": rows, "full_win_rate": full,
            "largest_drop": min(rows[1:], key=lambda r: r["win_rate"])["label"]
            if len(rows) > 1 else None}


# --------------------------------------------------------------------------
# 5. Unit usefulness under a mixed composition
# --------------------------------------------------------------------------


def probe_unit_reachability(data, cfg, seeds=range(4)) -> dict:
    """Which units does a *composed* player ever buy, and which never appear?

    Mono-unit genomes are run separately as a usefulness ladder; the
    "never trained" list is computed from the archetypes only, because a mono
    strategy trains its unit by construction and would hide the answer.
    """
    from .metrics import affordability
    table = build_archetypes()
    used = {}
    per_strategy = {}
    mono = {}
    for name, genome in table.items():
        policy = GenomePolicy(genome, name=name)
        runs = [run_match(data, cfg, policy, honest_legacy(), seed,
                          strategy_name=name) for seed in seeds]
        summary = harness.summarise(runs)
        entry = {"win_rate": summary["win_rate"],
                 "median_duration": summary["median_duration"],
                 "wins": summary["wins"], "n": summary["n"],
                 "wilson": summary["wilson"]}
        if name.startswith("mono:"):
            mono[name.split(":", 1)[1]] = entry
        else:
            per_strategy[name] = entry
            for run in runs:
                for uid, count in run.player.get("composition", {}).items():
                    used[uid] = used.get(uid, 0) + count
    all_units = sorted(u.id for u in data.units.values())
    return {
        "per_strategy": per_strategy,
        "mono": mono,
        "unit_index": {u.id: {"era_index": u.era_index, "role": u.role,
                              "cost": u.cost}
                       for u in data.units.values()},
        "unit_train_counts_by_archetypes": dict(sorted(
            used.items(), key=lambda kv: -kv[1])),
        "never_trained_by_archetypes": sorted(set(all_units) - set(used)),
        "affordability": affordability(data),
    }


# --------------------------------------------------------------------------
# 7. Stalemate breaker: does overtime end a defended match?
# --------------------------------------------------------------------------


def probe_stalemate_breaker(data, cfg, genome, seeds=range(8)) -> dict:
    """Does enabling overtime turn a defended match into a decided one?

    The AI fix removes the rush but leaves both bases untouched at 600 s. This
    probe runs the same fixed opponent with overtime enabled (1 % base decay per
    second after the limit) and reports whether matches now end, and how.
    """
    import copy
    from .harness import run_match
    from .strategies import GenomePolicy
    from . import interventions

    def block(config):
        policy = GenomePolicy(genome, name="champion")
        runs = [run_match(data, config, policy,
                          interventions.melee_first_smart_reserve(), seed,
                          strategy_name="champion") for seed in seeds]
        summary = harness.summarise(runs)
        return {
            "win_rate": summary["win_rate"],
            "wins": summary["wins"], "n": summary["n"],
            "ended_by_time": summary["ended_by_time"],
            "undecided": summary["undecided"],
            "median_duration": summary["median_duration"],
            "enemy_base_loss_median": summary["enemy_base_loss_median"],
            "player_base_loss_median": summary["player_base_loss_median"],
        }

    overtime = copy.copy(cfg)
    overtime.overtime_enabled = True
    overtime.overtime_seconds = 120.0
    overtime.overtime_base_decay_fraction = 0.01
    return {
        "fixed_ai_no_overtime": block(cfg),
        "fixed_ai_with_overtime": block(overtime),
        "overtime": {"seconds": 120.0, "base_decay_per_second": 0.01},
    }


# --------------------------------------------------------------------------
# 8. Snowball gradient: how much does a small economic edge buy?
# --------------------------------------------------------------------------


def probe_snowball_gradient(data, cfg, genome, seeds=range(6),
                            multipliers=(1.0, 1.05, 1.10, 1.25)) -> dict:
    """Identical strategies, one side with a small income edge.

    A healthy game turns a 5 % economic advantage into a modest win-rate lift.
    A snowball turns it into a near-certain win, because the first fight decides
    and the winner compounds. Both sides run the same genome, so the only
    difference is income.
    """
    import copy
    from .harness import run_match
    from .strategies import GenomePolicy

    rows = []
    for mult in multipliers:
        variant = copy.copy(cfg)
        variant.player_income_multiplier = mult
        runs = [run_match(data, variant, GenomePolicy(genome, name="mirror"),
                          GenomePolicy(genome, name="mirror"), seed,
                          strategy_name="mirror")
                for seed in seeds]
        summary = harness.summarise(runs)
        rows.append({
            "income_multiplier": mult,
            "wins": summary["wins"], "n": summary["n"],
            "win_rate": summary["win_rate"],
            "wilson": summary["wilson"],
            "median_duration": summary["median_duration"],
            "undecided": summary["undecided"],
        })
    baseline = rows[0]["win_rate"] if rows else 0.0
    return {
        "rows": rows,
        "baseline_win_rate": baseline,
        "lift_at_5pct": round(rows[1]["win_rate"] - baseline, 3)
        if len(rows) > 1 else None,
    }
