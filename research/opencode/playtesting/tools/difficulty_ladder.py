"""Difficulty as decision quality, measured as a ladder (Priority 4).

The mission's rule: "Do not label arbitrary numerical multipliers as
intelligent difficulty. Prefer meaningful differences in opponent decisions."
A tier here changes only what the opponent knows and how cleanly it acts:
mistake chance, think interval, hesitation - never income, costs or caps.
The base opponent is the `balanced` profile (the reference opponent the
profile package ships); the tiers scale its quality down and up.

Acceptance bars, stated before the run:
  1. monotonic: commander total wins >= veteran >= cadet against the same
     reference strategy set (a ladder that is not monotonic is not a ladder);
  2. no tier is a boss: the best tier stays under 90 % of decided wins against
     the whole set, because difficulty that beats every play is a wall, not a
     setting;
  3. every tier is a game: each tier's matches end decided (the attrition phase
     plus the profiles' own behaviour see to that; the check proves it).

Usage:
    python tools/difficulty_ladder.py [--seeds 6]
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent / "simulator"))

from lab import harness, snapshot  # noqa: E402
from lab.strategies import Genome, GenomePolicy, build_archetypes  # noqa: E402
from age_sim.policy_profiles import PROFILES, Profile, ProfilePolicy, Tempo  # noqa: E402

# Decision quality per tier. Nothing here touches the economy.
TIERS = {
    "cadet": Tempo(mistake_chance=0.12, think_interval_multiplier=1.4,
                   hesitation_multiplier=1.5),
    "veteran": Tempo(mistake_chance=0.04, think_interval_multiplier=1.0,
                     hesitation_multiplier=1.0),
    "commander": Tempo(mistake_chance=0.0, think_interval_multiplier=0.8,
                       hesitation_multiplier=0.7),
}

# The reference strategy set a player might actually bring. All are scripted
# genomes from the lab: passive, the measured rush, a ranged opening, a
# turtle, and the balanced archetype.
REFERENCE = ["passive", "rush_melee", "rush_ranged", "turtle", "balanced"]


def tiered_profile(base_id: str, tier_id: str) -> Profile:
    base = PROFILES[base_id]
    return dataclasses.replace(base, id="%s/%s" % (base_id, tier_id),
                               tempo=TIERS[tier_id])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=6)
    ap.add_argument("--base", default="balanced")
    args = ap.parse_args()
    seeds = list(range(1, args.seeds + 1))

    snap = snapshot.load()
    data = snapshot.load_game_data(snap)
    cfg = dataclasses.replace(harness.config("shipped_efffda7", data),
                              attrition_tiebreak="seed")
    table = build_archetypes()
    champion = build_champion()

    ladder = {}
    for tier_id in TIERS:
        profile = tiered_profile(args.base, tier_id)
        total_wins = 0
        total_games = 0
        total_draws = 0
        rows = {}
        for name in REFERENCE + ["champion"]:
            reference = GenomePolicy(champion, name="champion") \
                if name == "champion" else GenomePolicy(table[name], name=name)
            # The tier is the thing measured, so it plays the player side and
            # `wins` counts tier wins - the ladder bars are stated in tier wins.
            runs = [harness.run_match(data, cfg, ProfilePolicy(profile),
                                      reference, seed)
                    for seed in seeds]
            s = harness.summarise(runs)
            rows[name] = {"wins": s["wins"], "losses": s["losses"],
                          "draws": s["draws"], "n": s["n"],
                          "median_duration": s["median_duration"]}
            total_wins += s["wins"]
            total_games += s["n"]
            total_draws += s["draws"]
        ladder[tier_id] = {
            "rows": rows,
            "total_wins": total_wins,
            "total_draws": total_draws,
            "total_games": total_games,
            "win_rate": round(total_wins / total_games, 3) if total_games else 0.0,
        }
        print("tier %-9s total %d/%d (%s)" % (
            tier_id, total_wins, total_games,
            ", ".join("%s %d/%d" % (k, v["wins"], v["n"])
                      for k, v in rows.items())))

    payload = {
        "what": "difficulty as decision quality: mistake chance, think "
                "interval and hesitation on the %s profile, against a fixed "
                "reference strategy set" % args.base,
        "snapshot": snap.short,
        "tiers": {k: {"tempo": dataclasses.asdict(v)} for k, v in TIERS.items()},
        "reference": REFERENCE + ["champion"],
        "ladder": ladder,
    }

    monotonic = (ladder["commander"]["total_wins"] >= ladder["veteran"]["total_wins"]
                 >= ladder["cadet"]["total_wins"])
    boss = max(v["win_rate"] for v in ladder.values()) < 0.9
    # Bar 3: every tier is a game. A match that ends on the clock with both
    # bases standing is not a difficulty reading, so draws fail the ladder.
    all_decided = all(v["total_draws"] == 0 for v in ladder.values())
    payload["monotonic"] = monotonic
    payload["no_boss"] = boss
    payload["all_decided"] = all_decided
    print("monotonic: %s, no tier above 90%%: %s, every match decided: %s"
          % (monotonic, boss, all_decided))

    out = ROOT / "results" / "difficulty_ladder.json"
    out.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8",
                   newline="\n")
    print("wrote", out)
    return 0 if monotonic and boss and all_decided else 1


def build_champion() -> Genome:
    search_file = ROOT / "results" / "search.json"
    if search_file.exists():
        with open(search_file, encoding="utf-8") as fh:
            return Genome.from_dict(json.load(fh)["champion"]["genome"])
    return build_archetypes()["rush_melee"]


if __name__ == "__main__":
    raise SystemExit(main())
