"""Extract the JSON summary line a Godot suite printed into an evidence file.

    python tools/extract_summary.py <log.txt> <out.json>
"""

import json
import re
import sys

src = open(sys.argv[1], encoding="utf-8", errors="replace").read()
found = None
for line in src.splitlines():
    line = line.strip()
    if not line.startswith("{"):
        continue
    try:
        candidate = json.loads(line)
    except ValueError:
        continue
    if isinstance(candidate, dict) and "status" in candidate and "checks" in candidate:
        found = candidate
        break
if found is None:
    print("no JSON summary line found")
    raise SystemExit(1)
data = found
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as fh:
    json.dump(data, fh, indent=1)
    fh.write("\n")
print("status:", data.get("status"), "checks:", data.get("checks"),
      "failures:", data.get("failures"))
