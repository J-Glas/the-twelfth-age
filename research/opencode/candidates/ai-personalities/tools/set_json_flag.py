"""Flip a boolean key in a JSON data file (patch-preparation helper).

    python tools/set_json_flag.py <path> <key> <true|false>
"""

import json
import sys

path, key, value = sys.argv[1], sys.argv[2], sys.argv[3] == "true"
with open(path, encoding="utf-8") as fh:
    data = json.load(fh)

target = data["combat"] if "combat" in data and key in data["combat"] else data
if key not in target:
    print("key %r not found" % key)
    raise SystemExit(1)
target[key] = value
with open(path, "w", encoding="utf-8", newline="\n") as fh:
    json.dump(data, fh, indent=2)
    fh.write("\n")
print("%s: %s -> %s" % (path, key, value))
