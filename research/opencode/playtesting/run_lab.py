"""Run the playtesting laboratory.

    python run_lab.py --suite all            # everything, writes results/
    python run_lab.py --suite probes         # one suite
    python run_lab.py --suite search --scale full

Every suite writes a JSON evidence file and prints a short console summary. The
Markdown reports are generated from those files, never typed by hand.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"

sys.path.insert(0, str(ROOT))

from lab import snapshot, harness, probes, invariants, metrics, search  # noqa: E402
from lab.strategies import build_archetypes, Genome, GenomePolicy  # noqa: E402


def _write(name: str, payload: dict) -> Path:
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / name
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, indent=1)
        fh.write("\n")
    return path


def prepare():
    snap = snapshot.load()
    data = snapshot.load_game_data(snap)
    # The lab measures the production baseline with the model that carries the shipped
    # rules (attrition, era-up heal formula, draw band). "baseline" stays available for
    # comparison with the lab's original measurements.
    cfg = harness.config("shipped_efffda7", data)
    previous = RESULTS / "snapshot.json"
    if previous.exists():
        try:
            with open(previous, encoding="utf-8") as fh:
                old = json.load(fh)["meta"]["snapshot"]["commit"]
        except (KeyError, ValueError):
            old = None
        if old and old != snap.commit:
            print("WARNING: existing results were measured at data commit %s; "
                  "the current data commit is %s. Re-run --suite all before "
                  "quoting them." % (old[:12], snap.commit[:12]))
    meta = {
        "snapshot": snap.serialise(),
        "data": {
            "blobs": {name: info["sha256"]
                      for name, info in snap.blobs.items()},
            "units": len(data.units),
            "eras": len(data.eras),
        },
        "config": {"name": cfg.name, "dt": cfg.dt,
                   "time_limit": cfg.time_limit_seconds,
                   "population_cap": cfg.population_cap,
                   "ai_hesitation": cfg.ai_hesitation_chance},
    }
    return snap, data, cfg, meta


# --------------------------------------------------------------------------
# Suite: invariants
# --------------------------------------------------------------------------


def suite_invariants(data, cfg, meta) -> dict:
    t0 = time.time()
    checks = invariants.illegal_action_checks(data, cfg)
    fuzz = invariants.fuzz(data, cfg, trials=60, actions_per_trial=140,
                           seed=11)
    payload = {
        "suite": "invariants",
        "meta": meta,
        "illegal_actions": checks,
        "fuzz": fuzz,
        "seconds": round(time.time() - t0, 2),
        "status": "PASS" if all(c["pass"] for c in checks) and fuzz["ok"]
                  else "FAIL",
    }
    _write("invariants.json", payload)
    failed = [c["label"] for c in checks if not c["pass"]]
    print("invariants: %d checks, %d failed, fuzz %s (accepted %d / refused %d)"
          % (len(checks), len(failed), "clean" if fuzz["ok"] else
             "%d violations" % len(fuzz["violations"]),
             fuzz["accepted"], fuzz["refused"]))
    if failed:
        print("  failed checks: " + ", ".join(failed))
    return payload


# --------------------------------------------------------------------------
# Suite: probes
# --------------------------------------------------------------------------


def suite_probes(data, cfg, meta, seeds=6) -> dict:
    t0 = time.time()
    era = probes.probe_era_heal(data, cfg)
    ai = probes.probe_ai_purchase_order(data, cfg, seeds=range(3))
    turret = probes.probe_turret_spam(data, cfg, seeds=range(seeds))
    pop = probes.probe_population(data, cfg)
    supply = probes.probe_supply_cap(data, cfg, seeds=range(2))
    reach = probes.probe_unit_reachability(data, cfg, seeds=range(4))
    # Ablate the best strategy the search found, or the turret archetype if the
    # search has not been run yet.
    champion = build_archetypes()["turret_spam"]
    search_file = RESULTS / "search.json"
    if search_file.exists():
        with open(search_file, encoding="utf-8") as fh:
            champion = Genome.from_dict(json.load(fh)["champion"]["genome"])
    ablation = probes.probe_ablation(data, cfg, champion, seeds=range(12))
    breaker = probes.probe_stalemate_breaker(data, cfg, champion,
                                             seeds=range(8))
    gradient = probes.probe_snowball_gradient(
        data, cfg, build_archetypes()["rush_melee"], seeds=range(6))
    payload = {
        "suite": "probes", "meta": meta,
        "era_heal": era, "ai_purchase_order": ai, "turret_spam": turret,
        "population": pop, "supply_cap": supply, "unit_reachability": reach,
        "ablation": ablation, "stalemate_breaker": breaker,
        "snowball_gradient": gradient,
        "seconds": round(time.time() - t0, 2),
    }
    _write("probes.json", payload)
    print("probes: era heal %s, AI first buy %r, turret-spam win %d/%d, "
          "pop ok %s, never-trained %s, ablation drop %r"
          % (era["verdict"].split(":")[0],
             ai["first_choice"],
             turret["summary"]["wins"], turret["summary"]["n"],
             not pop["population_exceeded"],
             reach["never_trained_by_archetypes"],
             ablation["largest_drop"]))
    return payload


# --------------------------------------------------------------------------
# Suite: strategy search
# --------------------------------------------------------------------------


def suite_search(data, cfg, meta, scale="normal", seeds=6) -> dict:
    t0 = time.time()
    import random
    rng = random.Random(20261209)
    n = 160 if scale == "full" else 90
    seed_list = list(range(1, seeds + 1))

    def progress(done, total):
        print("  random search %d/%d" % (done, total))

    random_results = search.random_search(data, cfg, n, seed_list, rng,
                                          progress=progress)
    climb = search.hill_climb(data, cfg, seed_list, rounds=6, width=4, rng=rng)
    landscape = search.landscape(random_results)
    champion = climb[-1]
    champion_genome = Genome.from_dict(champion["genome"])
    # Re-validate the champion on a disjoint seed set so the headline is not
    # a search-set artefact.
    verdict_runs = search.evaluate(data, cfg, champion_genome,
                                   list(range(100, 112)),
                                   name="champion")
    baseline_runs = {name: search.evaluate(data, cfg, genome, seed_list,
                                           name=name)
                     for name, genome in build_archetypes().items()
                     if not name.startswith("mono:")}
    payload = {
        "suite": "search", "meta": meta, "scale": scale,
        "random": [{"label": r["label"], "win_rate": r["win_rate"],
                    "median_win_duration": r["median_win_duration"],
                    "mean_margin": r["mean_margin"],
                    "genome": r["genome"].to_dict()}
                   for r in random_results],
        "landscape": landscape,
        "climb": climb,
        "champion": {
            "genome": champion_genome.to_dict(),
            "description": champion_genome.describe(),
            "search_win_rate": champion["win_rate"],
            "validation": {k: v for k, v in verdict_runs.items()
                           if k not in ("genome", "runs")},
            "validation_runs": [r.serialise() for r in verdict_runs["runs"]],
        },
        "archetypes": {name: {k: v for k, v in result.items()
                              if k not in ("genome", "runs")}
                       for name, result in baseline_runs.items()},
        "seconds": round(time.time() - t0, 2),
    }
    _write("search.json", payload)
    print("search: %d sampled, %.0f%% winning, best archetype %s, champion "
          "%.0f%% on %d fresh seeds (%.1fs)"
          % (landscape["sampled"], 100 * landscape["share_winning"],
             max(baseline_runs.items(), key=lambda kv: kv[1]["win_rate"])[0],
             100 * verdict_runs["win_rate"], verdict_runs["n"],
             payload["seconds"]))
    return payload


# --------------------------------------------------------------------------
# Suite: symmetric and difficulty measurements
# --------------------------------------------------------------------------


def suite_depth(data, cfg, meta, seeds=8) -> dict:
    """Symmetric play, difficulty ladder and the counter-play question.

    * legacy vs legacy measures the shipped game's self-play: a fair mirror.
    * a ladder of player competences measures difficulty progression.
    * every non-mono archetype is played against every other to look for a
      strategy that *beats the rush*, which is what strategic depth means.
    """
    t0 = time.time()
    from lab.harness import double_hesitation, run_match
    _, _, Match = _import_sim_mod()
    seed_list = list(range(1, seeds + 1))

    # 1. mirror: shipped AI on both sides, honest and double-hesitation.
    #    Run through the harness (not Match.run) so the timeline is available
    #    for the snowball and duration measurements.
    mirror = {}
    mirror_runs = {}
    for label, factory in (("honest", harness.honest_legacy),
                           ("double_hesitation", double_hesitation)):
        runs = [harness.run_match(data, cfg, factory(), factory(), seed,
                                  strategy_name="legacy",
                                  opponent_name="legacy")
                for seed in seed_list]
        mirror_runs[label] = runs
        profiles = metrics.stalemate_profile(runs)
        mirror[label] = {
            "n": len(runs),
            "wins_p0": sum(1 for r in runs if r.winner == "player"),
            "wins_p1": sum(1 for r in runs if r.winner == "enemy"),
            "draws": sum(1 for r in runs if r.winner == "draw"),
            "ended_by_time": sum(1 for r in runs if r.ended_by == "time"),
            "median_duration": profiles["median_duration"],
            "p10_duration": profiles["p10_duration"],
            "p90_duration": profiles["p90_duration"],
            "undecided_rate": profiles["undecided_rate"],
            "median_base_loss_p0": round(statistics.median(
                r.damage_to_own_base() for r in runs), 4),
        }

    # 2. difficulty ladder
    ladder = {}
    ladder_runs = []
    table = build_archetypes()
    ladder_names = ["passive", "rush_ranged", "balanced", "rush_melee"]
    for name in ladder_names:
        runs = [run_match(data, cfg, GenomePolicy(table[name], name=name),
                          harness.honest_legacy(), seed)
                for seed in seed_list]
        ladder_runs.extend(runs)
        ladder[name] = harness.summarise(runs)

    # 3. counter-play matrix between archetypes (no mono)
    names = [n for n in table if not n.startswith("mono:")]
    matrix = {}
    for a in names:
        for b in names:
            if a == b:
                continue
            policy = GenomePolicy(table[a], name=a)
            opp = GenomePolicy(table[b], name=b)
            runs = [run_match(data, cfg, policy, GenomePolicy(table[b], name=b),
                              seed) for seed in range(1, 4)]
            matrix["%s_vs_%s" % (a, b)] = harness.summarise(runs)

    payload = {
        "suite": "depth", "meta": meta, "mirror": mirror, "ladder": ladder,
        "matrix": matrix,
        "snowball_ladder": metrics.snowball_profile(ladder_runs, 120.0),
        "durations_ladder": metrics.stalemate_profile(ladder_runs),
        "snowball_mirror": metrics.snowball_profile(mirror_runs["honest"],
                                                    120.0),
        "era_curve_mirror": metrics.era_curve(mirror_runs["honest"]),
        "seconds": round(time.time() - t0, 2),
    }
    _write("depth.json", payload)
    print("depth: mirror time-limit %.2f, ladder melee %.2f vs passive %.2f, "
          "%d matrix cells"
          % (mirror["honest"]["ended_by_time"] / mirror["honest"]["n"],
             ladder["rush_melee"]["win_rate"],
             ladder["passive"]["win_rate"], len(matrix)))
    return payload


def _import_sim_mod():
    from lab.harness import _import_sim
    return _import_sim()


def suite_fixes(data, cfg, meta, seeds=8) -> dict:
    """Measure the candidate AI fixes against the exploit they target.

    The champion genome (or the melee rush archetype if the search has not run)
    is played against each intervention on identical seeds. The shipped policy
    is the control.
    """
    from lab import interventions
    t0 = time.time()
    champion = build_archetypes()["rush_melee"]
    search_file = RESULTS / "search.json"
    if search_file.exists():
        with open(search_file, encoding="utf-8") as fh:
            champion = Genome.from_dict(json.load(fh)["champion"]["genome"])
    seed_list = list(range(1, seeds + 1))
    rows = {}
    for label, factory in interventions.INTERVENTIONS.items():
        policy = GenomePolicy(champion, name="champion")
        runs = [harness.run_match(data, cfg, policy, factory(), seed,
                                  strategy_name="champion")
                for seed in seed_list]
        summary = harness.summarise(runs)
        rows[label] = {
            "win_rate": summary["win_rate"],
            "wins": summary["wins"], "n": summary["n"],
            "wilson": summary["wilson"],
            "median_duration": summary["median_duration"],
            "player_base_loss_median": summary["player_base_loss_median"],
            "enemy_base_loss_median": summary["enemy_base_loss_median"],
            "undecided": summary["undecided"],
        }
    payload = {
        "suite": "fixes", "meta": meta,
        "champion": champion.to_dict(),
        "champion_description": champion.describe(),
        "results": rows,
        "seconds": round(time.time() - t0, 2),
    }
    _write("fixes.json", payload)
    print("fixes: champion win rate shipped %.2f -> melee_first %.2f, "
          "best_affordable %.2f, ranged_first %.2f"
          % (rows["shipped"]["win_rate"], rows["melee_first"]["win_rate"],
             rows["best_affordable"]["win_rate"],
             rows["ranged_first"]["win_rate"]))
    return payload


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Age Evolution playtesting lab")
    ap.add_argument("--suite", default="all",
                    choices=("invariants", "probes", "search", "depth",
                             "fixes", "all"))
    ap.add_argument("--scale", default="normal", choices=("quick", "normal",
                                                          "full"))
    ap.add_argument("--seeds", type=int, default=6)
    args = ap.parse_args(argv)

    t0 = time.time()
    snap, data, cfg, meta = prepare()
    print("snapshot %s (%s) dirty=%s; units.json sha256 %s"
          % (snap.short, snap.source, snap.dirty,
             meta["data"]["blobs"]["units.json"][:12]))
    _write("snapshot.json", {"meta": meta})

    if args.suite in ("invariants", "all"):
        suite_invariants(data, cfg, meta)
    if args.suite in ("probes", "all"):
        suite_probes(data, cfg, meta, seeds=args.seeds)
    if args.suite in ("depth", "all"):
        suite_depth(data, cfg, meta, seeds=max(4, args.seeds))
    if args.suite in ("search", "all"):
        suite_search(data, cfg, meta, scale=args.scale, seeds=args.seeds)
    if args.suite in ("fixes", "all"):
        suite_fixes(data, cfg, meta, seeds=max(6, args.seeds))
    print("done in %.1fs" % (time.time() - t0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
