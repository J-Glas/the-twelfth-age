"""Print the sim-suite decision block from a match_sim log (evidence helper)."""
import json
import re
import sys

src = open(sys.argv[1], encoding="utf-8", errors="replace").read()
match = re.search(r'^\{"checks":\d+,.*\}\s*$', src, re.MULTILINE)
if not match:
    print("no JSON line found")
    raise SystemExit(1)
data = json.loads(match.group(0))
print("status:", data.get("status"), "checks:", data.get("checks"),
      "failures:", data.get("failures"))
decision = data.get("decision", {})
for row in decision.get("rows", []):
    print("seed %d: %-8s %7.2f s  player_base %4d  enemy_base %4d" % (
        row["seed"], row["result"], row["decision_seconds"],
        row["player_base"], row["enemy_base"]))
print("outcomes:", decision.get("outcomes"))
