"""Measure the opponent policy profiles: distinguishable, fair, and contested.

The three questions the Priority 1 package has to answer with numbers before it
ships as a GDScript candidate:

1. **Contested opening** - does a profile survive the measured rush exploit?
   The champion genome from the playtesting lab (a melee-only rush with no era
   fund) beats the shipped policy 12/12 at ~62 s. A profile that still loses
   to it has not fixed the defect the mission names first.
2. **Distinguishable** - do the profiles actually differ? Each profile is
   summarised by its opening composition, era timing and defence purchases;
   two profiles whose behaviour rows match have no reason to both exist.
3. **Fair** - does any profile dominate the pool? The acceptance bar from the
   production handoff (T-020): no profile exceeds 65 % decided wins against
   the balanced profile over a seeded pool.

Usage:
    python tools/profile_matrix.py [--seeds 8] [--quick]
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent / "simulator"))

from lab import harness, snapshot  # noqa: E402
from lab.strategies import Genome, GenomePolicy  # noqa: E402
from age_sim.policy_profiles import PROFILES, ProfilePolicy  # noqa: E402

POOL = ["aggressive", "defensive", "economic", "adaptive", "balanced"]


def profile_factory(profile_id: str):
    return lambda: ProfilePolicy(profile_id)


def side_summary(runs, side_key: str) -> dict:
    durations = [r.duration for r in runs]
    return {
        "n": len(runs),
        "wins": sum(1 for r in runs if r.winner == "player"),
        "losses": sum(1 for r in runs if r.winner == "enemy"),
        "draws": sum(1 for r in runs if r.winner == "draw"),
        "median_duration": round(statistics.median(durations), 1) if durations else 0.0,
        "first_era_median": _median_optional(
            r.player["first_era_time"] for r in runs),
        "turrets_median": _median_optional(
            r.player["turrets"] for r in runs),
        "upgrades_median": _median_optional(
            r.player["base_upgrades"] for r in runs),
        "era_end_median": _median_optional(r.player["era"] for r in runs),
        "composition": _median_composition(runs),
    }


def _median_optional(values):
    present = [v for v in values if v is not None]
    if not present:
        return None
    return round(statistics.median(present), 1)


def _median_composition(runs) -> dict:
    total: dict[str, float] = {}
    for r in runs:
        for uid, count in r.player.get("composition", {}).items():
            total[uid] = total.get(uid, 0.0) + count
    if not total:
        return {}
    n = float(len(runs))
    return {uid: round(v / n, 1) for uid, v in
            sorted(total.items(), key=lambda kv: -kv[1])[:4]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=8)
    ap.add_argument("--quick", action="store_true",
                    help="skip the pool-vs-pool matrix, measure only the rush")
    ap.add_argument("--out", default=str(ROOT / "results" / "profile_matrix.json"))
    args = ap.parse_args()
    seeds = list(range(1, args.seeds + 1))

    import dataclasses

    snap = snapshot.load()
    data = snapshot.load_game_data(snap)
    cfg = harness.config("shipped_efffda7", data)
    # PT-R07: under the shipped attrition rule an exact tie drops the
    # player-side base, so mirrored matchups are decided by lane position and
    # every "win rate" measured that way counts coin flips. The pool matrix is
    # measured under BOTH rules: the shipped one to show the contamination, the
    # fair seeded coin flip as the package's fairness evidence (with the
    # dependency stated in the manifest).
    fixed_cfg = dataclasses.replace(cfg, attrition_tiebreak="seed")

    def lane_endings(runs) -> int:
        return sum(1 for r in runs if any(
            e.get("event") == "attrition_tie" and e.get("resolved") == "lane"
            for e in r.events))

    champion = build_champion()
    payload = {
        "what": "opponent policy profiles vs the measured rush exploit and "
                "vs each other, on the shipped efffda7 rules",
        "snapshot": snap.short,
        "seeds": seeds,
        "attrition_tiebreak": cfg.attrition_tiebreak,
    }

    # 1. The contested opening: every profile against the champion rush.
    rush = {}
    for pid in POOL + ["shipped"]:
        runs = [harness.run_match(data, fixed_cfg,
                                  GenomePolicy(champion, "champion"),
                                  ProfilePolicy(pid), seed)
                for seed in seeds]
        s = harness.summarise(runs)
        rush[pid] = {
            "wins": s["wins"], "n": s["n"], "win_rate": s["win_rate"],
            "wilson": s["wilson"], "median_duration": s["median_duration"],
            "player_base_loss_median": s["player_base_loss_median"],
            "lane_ended": lane_endings(runs),
        }
        print("rush  vs %-10s champion %d/%d  med %s s  lane-ended %d" % (
            pid, s["wins"], s["n"], s["median_duration"], rush[pid]["lane_ended"]))
    payload["rush"] = rush

    # 2. Distinguishability: profile behaviour when it plays the shipped
    #    reference, so the rows are comparable.
    behaviour = {}
    for pid in POOL + ["shipped"]:
        runs = [harness.run_match(data, cfg, ProfilePolicy(pid),
                                  ProfilePolicy("shipped"), seed)
                for seed in seeds]
        behaviour[pid] = side_summary(runs, "player")
        print("behaviour %-10s era %s turrets %s comp %s" % (
            pid, behaviour[pid]["first_era_median"],
            behaviour[pid]["turrets_median"],
            list(behaviour[pid]["composition"].items())[:2]))
    payload["behaviour"] = behaviour

    # 3. Fairness: every ordered profile pair over the seed pool, under the
    #    shipped attrition rule (contaminated by lane endings) and under the
    #    PT-R07 candidate rule (kills, then a seeded coin flip).
    if not args.quick:
        for label, rules_cfg in (("shipped_rule", cfg),
                                 ("seed_coin_flip", fixed_cfg)):
            matrix = {}
            for a in POOL:
                for b in POOL:
                    if a == b:
                        continue
                    runs = [harness.run_match(data, rules_cfg,
                                              ProfilePolicy(a),
                                              ProfilePolicy(b), seed)
                            for seed in seeds]
                    s = harness.summarise(runs)
                    s["lane_ended"] = lane_endings(runs)
                    matrix["%s_vs_%s" % (a, b)] = s
            payload["matrix_%s" % label] = matrix
            print("pool under %s:" % label)
            for a in POOL:
                wins = sum(matrix["%s_vs_%s" % (a, b)]["wins"]
                           for b in POOL if b != a)
                games = sum(matrix["%s_vs_%s" % (a, b)]["n"]
                            for b in POOL if b != a)
                lanes = sum(matrix["%s_vs_%s" % (a, b)]["lane_ended"]
                            for b in POOL if b != a)
                print("  %-10s %d/%d vs the pool (%d lane-ended)" % (
                    a, wins, games, lanes))

    out = Path(args.out)
    out.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8",
                   newline="\n")
    print("wrote", out)
    return 0


def build_champion() -> Genome:
    """The search champion, or the melee rush archetype it always converges to."""
    search_file = ROOT / "results" / "search.json"
    if search_file.exists():
        with open(search_file, encoding="utf-8") as fh:
            return Genome.from_dict(json.load(fh)["champion"]["genome"])
    from lab.strategies import build_archetypes
    return build_archetypes()["rush_melee"]


if __name__ == "__main__":
    raise SystemExit(main())
