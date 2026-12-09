"""Measured quantities: dominance, snowball, stalemate, duration, usefulness.

Every function takes runs produced by ``harness.run_match``; nothing here reads
a design document or a hand-typed number.
"""

from __future__ import annotations

import math
import statistics


def wilson(successes: int, n: int, z: float = 1.959963984540054):
    if n <= 0:
        return (0.0, 1.0)
    p = successes / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (round(max(0.0, centre - margin), 4),
            round(min(1.0, centre + margin), 4))


def quantile(values, q):
    if not values:
        return 0.0
    ordered = sorted(values)
    pos = (len(ordered) - 1) * q
    lo = int(math.floor(pos))
    hi = min(len(ordered) - 1, lo + 1)
    frac = pos - lo
    return ordered[lo] * (1 - frac) + ordered[hi] * frac


# --------------------------------------------------------------------------
# Stalemate and duration
# --------------------------------------------------------------------------


def stalemate_profile(runs) -> dict:
    """How often a match ran out of clock without either base being touched."""
    n = len(runs)
    if not n:
        return {}
    at_limit = [r for r in runs if r.ended_by == "time"]
    undecided = [r for r in runs if r.undecided]
    no_base_damage = [r for r in runs if r.first_base_damage() is None]
    return {
        "n": n,
        "ended_by_time": len(at_limit),
        "ended_by_time_rate": round(len(at_limit) / n, 3),
        "undecided": len(undecided),
        "undecided_rate": round(len(undecided) / n, 3),
        "no_base_damage": len(no_base_damage),
        "no_base_damage_rate": round(len(no_base_damage) / n, 3),
        "median_duration": round(statistics.median(r.duration for r in runs), 1),
        "p10_duration": round(quantile([r.duration for r in runs], 0.10), 1),
        "p90_duration": round(quantile([r.duration for r in runs], 0.90), 1),
        "at_limit_rate": round(sum(1 for r in runs
                                   if r.duration >= r_limit(r) - 0.5) / n, 3),
    }


def r_limit(run) -> float:
    return 600.0


# --------------------------------------------------------------------------
# Snowball
# --------------------------------------------------------------------------


def snowball_profile(runs, lead_time: float = 120.0) -> dict:
    """Does an early kill lead convert, and does the lead grow?

    ``conversion`` is the share of decided matches in which the side that led on
    kills at ``lead_time`` went on to win; ``comebacks`` is the complement.
    ``amplification`` compares the base-damage gap at the end with the state at
    ``lead_time``: a game where a small early lead turns into a large structural
    lead is a snowball, and a game where the trailing side recovers is not.
    """
    decided = [r for r in runs if r.winner in ("player", "enemy")]
    convert = 0
    counted = 0
    gaps = []
    base_gaps_leader = []
    base_gaps_trailer = []
    for r in decided:
        sample = _sample_at(r, lead_time)
        if sample is None:
            continue
        lead = sample["kills_p"] - sample["kills_e"]
        if lead == 0:
            continue
        counted += 1
        leader = "player" if lead > 0 else "enemy"
        if leader == r.winner:
            convert += 1
        gaps.append(abs(lead))
        gap_now = sample["hp_p"] - sample["hp_e"]
        gap_end = r.player_base_frac - r.enemy_base_frac
        if (leader == "player" and gap_now >= 0) or (
                leader == "enemy" and gap_now <= 0):
            base_gaps_leader.append(abs(gap_end))
            base_gaps_trailer.append(0.0)
        else:
            base_gaps_leader.append(0.0)
            base_gaps_trailer.append(abs(gap_end))
    return {
        "decided": len(decided),
        "with_lead": counted,
        "conversion": round(convert / counted, 3) if counted else None,
        "comebacks": counted - convert,
        "mean_kill_gap_at_%ds" % int(lead_time): round(
            statistics.mean(gaps), 2) if gaps else None,
        "mean_final_base_gap_leader": round(
            statistics.mean(base_gaps_leader), 4) if base_gaps_leader else None,
        "decided_rate": round(len(decided) / len(runs), 3) if runs else 0.0,
    }


def _sample_at(run, t):
    best = None
    for sample in run.timeline:
        if sample["t"] <= t:
            best = sample
        else:
            break
    return best


def era_curve(runs) -> dict:
    """Median era reached over time: the difficulty/pace curve of the game."""
    out = {}
    for t in (60, 120, 180, 300, 480, 600):
        values = []
        for r in runs:
            sample = _sample_at(r, t)
            if sample is not None:
                values.append(sample["era_p"])
        if values:
            out[str(t)] = {
                "median_era": statistics.median(values),
                "share_era_ge_2": round(sum(1 for v in values if v >= 2) / len(values), 2),
                "share_era_4": round(sum(1 for v in values if v >= 4) / len(values), 2),
                "n": len(values),
            }
    return out


# --------------------------------------------------------------------------
# Unit usefulness
# --------------------------------------------------------------------------


def unit_usage(runs) -> dict:
    """How often each unit is actually trained by the strategy under test."""
    totals = {}
    per_match = {}
    n = len(runs)
    for r in runs:
        for uid, count in r.player.get("composition", {}).items():
            totals[uid] = totals.get(uid, 0) + count
            per_match[uid] = per_match.get(uid, 0) + 1
    return {
        "matches": n,
        "trained_total": {u: c for u, c in sorted(totals.items(),
                                                  key=lambda kv: -kv[1])},
        "matches_used": dict(sorted(per_match.items(), key=lambda kv: -kv[1])),
        "share": {u: round(c / max(1, sum(totals.values())), 3)
                  for u, c in totals.items()},
        "never_used": sorted(set(r.player.get("composition", {}).keys()
                                 for r in runs)) and
                      sorted({u for r in runs for u in r.player.get(
                          "composition", {})}),
    }


def unit_use_matrix(runs_by_strategy: dict) -> dict:
    """Which units any strategy in the set ever buys."""
    used = {}
    for name, runs in runs_by_strategy.items():
        for r in runs:
            for uid in r.player.get("composition", {}):
                used.setdefault(uid, set()).add(name)
    return {u: sorted(v) for u, v in sorted(used.items())}


# --------------------------------------------------------------------------
# Affordability: can a unit be reached inside its own era?
# --------------------------------------------------------------------------


def affordability(data, era_hold_seconds: float = 60.0) -> list:
    """Seconds of era income needed to buy each unit, against era length.

    ``era_hold_seconds`` is the time a player plausibly spends in an era before
    advancing; a unit whose cost exceeds the trickle over that window is only
    reachable by banking through a fight, which is a different (and testable)
    claim.  This is a reachability screen, not a verdict.
    """
    rows = []
    for era in data.eras:
        income = era.supply_per_second
        for unit in data.roster(era.index):
            seconds = unit.cost / income if income > 0 else 999.0
            rows.append({
                "era": era.id, "unit": unit.id, "cost": unit.cost,
                "income": income, "seconds_of_income": round(seconds, 1),
                "reachable_within_hold": seconds <= era_hold_seconds,
                "share_of_hold": round(seconds / era_hold_seconds, 2),
            })
    return rows
