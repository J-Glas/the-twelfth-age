"""Compare two duel matrices (committed baseline vs a candidate run).

    python tools/compare_matrices.py <baseline.json> <candidate.json>
"""

import json
import sys

base = json.load(open(sys.argv[1], encoding="utf-8"))
cand = json.load(open(sys.argv[2], encoding="utf-8"))


def duels(matrix):
    out = {}
    for row in matrix.get("duels", []):
        out[(row["a"], row["b"])] = row
    return out


base_d = duels(base)
cand_d = duels(cand)

flips = []
for key in sorted(base_d):
    b = base_d[key]
    c = cand_d.get(key)
    if c is None:
        continue
    if b["winner"] != c["winner"]:
        flips.append((key, b["winner"], c["winner"]))

print("pairings: %d, winner flips: %d" % (len(base_d), len(flips)))
for (a, b), before, after in flips:
    print("  %-22s vs %-22s %s -> %s" % (a, b, before, after))

for label, matrix in (("baseline", base), ("candidate", cand)):
    dom = matrix.get("dominance", {})
    if not dom:
        continue
    print("%s dominance worst: %s" % (label, dom.get("worst")))
    # The duel.gd matrix stores per-unit scores under "scores" as
    # {unit_id: {"melee": x, "ranged": y}}; older drafts called it "rows".
    scores = dom.get("scores", {})
    for unit, row in scores.items():
        print("  %-22s melee %.3f ranged %.3f" % (
            unit, float(row.get("melee", 0)),
            float(row.get("ranged", 0))))
