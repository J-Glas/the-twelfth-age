"""Re-check the headline claims on seeds the search never saw.

The search and the probes use seeds 1-12. This script re-runs the three claims
that matter on seeds 500-511 and writes the result to
``results/independent_check.json``. If the findings only hold on the seeds that
produced them, this is where it shows.

    python tools/verify_claims.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from lab import snapshot, harness, probes  # noqa: E402
from lab.strategies import Genome, GenomePolicy  # noqa: E402

FRESH = list(range(500, 512))
OUT = HERE / "results" / "independent_check.json"


def main() -> int:
    snap = snapshot.load()
    data = snapshot.load_game_data(snap)
    cfg = harness.config("shipped_efffda7", data)
    with open(HERE / "results" / "search.json", encoding="utf-8") as fh:
        champion = Genome.from_dict(json.load(fh)["champion"]["genome"])

    runs = [harness.run_match(data, cfg, GenomePolicy(champion, name="champion"),
                              harness.honest_legacy(), seed) for seed in FRESH]
    summary = harness.summarise(runs)
    order = probes.probe_ai_purchase_order(data, cfg, seeds=range(501, 504))
    heal = probes.probe_era_heal(data, cfg)

    payload = {
        "about": "Headline claims re-measured on seeds 500-511, which the search "
                 "and the probes never use.",
        "data_commit": snap.commit,
        "units_sha256": snap.blobs["units.json"]["sha256"],
        "seeds": FRESH,
        "champion_vs_shipped_ai": {
            "wins": summary["wins"], "n": summary["n"],
            "win_rate": summary["win_rate"], "wilson": summary["wilson"],
            "median_duration": summary["median_duration"],
            "undecided": summary["undecided"],
            "all_by_base": all(r.ended_by == "base" for r in runs),
        },
        "ai_first_purchase": order["first_choice"],
        "ai_first_purchase_counts": order["first_purchase_counts"],
        "era_heal_max": heal["max_single_heal"],
        "era_heal_verdict": heal["verdict"],
    }
    OUT.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8",
                   newline="\n")
    print(json.dumps(payload["champion_vs_shipped_ai"], indent=1))
    print("AI first purchase:", payload["ai_first_purchase"])
    print("era heal max:", payload["era_heal_max"])
    print("wrote", OUT)
    return 0 if summary["wins"] == summary["n"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
