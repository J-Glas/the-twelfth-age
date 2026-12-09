"""Automated strategy search.

Two searches, both cheap because a match costs about 0.15 s:

* ``random_search`` samples genomes uniformly, which answers "how big is the
  space of winning strategies?" — a flat landscape means the game has no
  strategic depth to discover.
* ``hill_climb`` mutates the best genomes, which answers "what is the strongest
  strategy this game allows?" — that is the exploit ceiling.

Fitness is lexicographic: win rate, then how fast the win arrives, then the
damage margin. A strategy that wins slowly is not the same as one that wins in
90 seconds, and the brief cares about both.
"""

from __future__ import annotations

import random
import statistics

from . import harness
from .harness import run_match, honest_legacy
from .strategies import Genome, GenomePolicy


def evaluate(data, cfg, genome: Genome, seeds, opponent_factory=honest_legacy,
             name: str = "") -> dict:
    policy = GenomePolicy(genome, name=name or "genome")
    runs = [run_match(data, cfg, policy, opponent_factory(), seed,
                      strategy_name=name or "genome") for seed in seeds]
    wins = sum(1 for r in runs if r.winner == "player")
    losses = sum(1 for r in runs if r.winner == "enemy")
    durations = [r.duration for r in runs if r.winner == "player"]
    margins = [r.damage_to_enemy_base() - r.damage_to_own_base() for r in runs]
    return {
        "genome": genome,
        "wins": wins, "losses": losses, "n": len(runs),
        "win_rate": round(wins / len(runs), 4) if runs else 0.0,
        "median_win_duration": round(statistics.median(durations), 1)
        if durations else None,
        "mean_margin": round(statistics.mean(margins), 4) if margins else 0.0,
        "undecided": sum(1 for r in runs if r.undecided),
        "runs": runs,
    }


def _key(result: dict):
    # win rate, then shorter wins, then margin
    return (result["win_rate"],
            -(result["median_win_duration"] or 1e9),
            result["mean_margin"])


def random_search(data, cfg, n: int, seeds, rng: random.Random | None = None,
                  opponent_factory=honest_legacy, progress=None) -> list:
    rng = rng or random.Random(20261209)
    results = []
    for i in range(n):
        genome = Genome.random(rng)
        result = evaluate(data, cfg, genome, seeds, opponent_factory,
                          name="random-%03d" % i)
        result["label"] = "random-%03d" % i
        results.append(result)
        if progress and (i + 1) % max(1, n // 10) == 0:
            progress(i + 1, n)
    results.sort(key=_key, reverse=True)
    return results


def hill_climb(data, cfg, seeds, rounds: int = 6, width: int = 4,
               rng: random.Random | None = None,
               opponent_factory=honest_legacy) -> list:
    """Seed with the archetypes, then mutate the best few each round."""
    from .strategies import build_archetypes
    rng = rng or random.Random(4242)
    pool = []
    for name, genome in build_archetypes().items():
        result = evaluate(data, cfg, genome, seeds, opponent_factory, name=name)
        result["label"] = name
        pool.append(result)
    pool.sort(key=_key, reverse=True)
    champion = pool[0]
    history = [{"round": 0, "label": champion["label"],
                "win_rate": champion["win_rate"],
                "duration": champion["median_win_duration"],
                "description": champion["genome"].describe(),
                "genome": champion["genome"].to_dict()}]
    for r in range(1, rounds + 1):
        parents = pool[:width]
        candidates = []
        for parent in parents:
            for k in range(3):
                child = parent["genome"].mutate(rng)
                result = evaluate(data, cfg, child, seeds, opponent_factory,
                                  name="r%d-%s-%d" % (r, parent["label"], k))
                result["label"] = "r%d-%s-%d" % (r, parent["label"], k)
                candidates.append(result)
        candidates.sort(key=_key, reverse=True)
        pool = sorted(pool + candidates, key=_key, reverse=True)[:width]
        champion = pool[0]
        history.append({"round": r, "label": champion["label"],
                        "win_rate": champion["win_rate"],
                        "duration": champion["median_win_duration"],
                        "description": champion["genome"].describe(),
                        "genome": champion["genome"].to_dict()})
    return history


def landscape(random_results: list) -> dict:
    """Describe the shape of the strategy space the search sampled."""
    rates = [r["win_rate"] for r in random_results]
    if not rates:
        return {}
    wins = sum(1 for r in rates if r > 0.5)
    return {
        "sampled": len(rates),
        "mean_win_rate": round(statistics.mean(rates), 3),
        "median_win_rate": round(statistics.median(rates), 3),
        "share_winning": round(wins / len(rates), 3),
        "share_losing": round(sum(1 for r in rates if r < 0.5) / len(rates), 3),
        "min": min(rates), "max": max(rates),
        "std": round(statistics.pstdev(rates), 3),
        "distinct_best": len({tuple(sorted(r["genome"].to_dict()["weights"].items()))
                              for r in random_results[:5]}),
    }
