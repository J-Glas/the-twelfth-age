#!/usr/bin/env python3
"""Self-test for scripts/error_sweep.py, the default-match error/crash top-3 sweep.

Builds a synthetic default-match log with known error shapes, then asserts the parser and
ranker behave: error markers are detected (WARNING and ordinary output are not), repeated
failures at different script lines/seeds group into one bucket, crash signatures classify as
crashes, the ranking is frequency-descending with a deterministic tie-break, --top truncates,
an empty log yields an empty report, and the CLI end-to-end is byte-identical across runs.

Runs without a Godot binary (pure parser + CLI on a temp log), so it is a Linux CI gate:

    python tests/error_sweep_check.py

Prints ok/FAIL lines and a final JSON summary via tests/checklib.py.
Exit code 0: all checks passed. Exit code 1: at least one check failed.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "scripts"))

from checklib import check, finish  # noqa: E402
import error_sweep  # noqa: E402

SYNTHETIC_LOG = """\
Godot Engine v4.7.2.stable.official - https://godotengine.org
WARNING: benign warning that is not an error-log entry
ERROR: Failed to load resource res://assets/packs/missing_0.png at line 3
SCRIPT ERROR: Invalid access to property "hp" on base "Node2D (unit.gd:87)" at: battle.gd:142
SCRIPT ERROR: Invalid access to property "hp" on base "Node2D (unit.gd:88)" at: battle.gd:150
SCRIPT ERROR: Invalid access to property "hp" on base "Node2D (unit.gd:91)" at: battle.gd:160
ERROR: Condition "gold < 0" is true. Returning: 0 at: train (battle.gd:12)
ERROR: Condition "gold < 0" is true. Returning: 0 at: train (battle.gd:15)
Parse Error: could not resolve member "cooldown" in "0x7f3a91c2"
ordinary stdout from the match
Segmentation fault (core dumped)
"""

# Expected ranking of the synthetic log: (count, class) per group, most frequent first;
# the three single-count groups tie-break by key ascending ("ERROR:" < "Parse Error" <
# "Segmentation fault").
EXPECTED_TOP = [(3, "error"), (2, "error"), (1, "error"), (1, "error"), (1, "crash")]


def main() -> int:
    parsed = error_sweep.parse_log(SYNTHETIC_LOG)

    check(parsed["lines"] == 11, "every log line is counted", str(parsed["lines"]))
    check(len(parsed["entries"]) == 8,
          "exactly the 8 error/crash lines are entries (WARNING and stdout are not)",
          str(len(parsed["entries"])))
    check(len(parsed["groups"]) == 5, "repeated shapes group into 5 buckets",
          str(len(parsed["groups"])))
    check(sum(1 for e in parsed["entries"] if e["class"] == "crash") == 1,
          "the segmentation-fault line classifies as a crash")
    check(all(e["class"] == "error" for e in parsed["entries"] if e["class"] != "crash"),
          "the remaining entries classify as errors")

    # Grouping: the three SCRIPT ERROR lines differ only in file:line and must share a key.
    ranked = error_sweep.rank_groups(parsed["groups"])
    hp_key = next(key for key, group in ranked if "Invalid access" in key)
    check(parsed["groups"][hp_key]["count"] == 3,
          "three SCRIPT ERROR lines at different lines/seeds form one group of 3",
          f"count={parsed['groups'][hp_key]['count']}")
    check("<file>" in hp_key and "#" in hp_key and "87" not in hp_key and "142" not in hp_key,
          "the group key has locations and numbers normalized away", hp_key)
    check(all("unit.gd" not in key and "battle.gd" not in key for key, _ in ranked),
          "no group key retains a script location")

    # Ranking: frequency descending; the singletons tie-break deterministically by key.
    shape = [(group["count"], group["class"]) for _, group in ranked]
    check(shape == EXPECTED_TOP, "groups rank by frequency, ties by key", str(shape))
    check(error_sweep.rank_groups(parsed["groups"]) == ranked,
          "ranking is deterministic across repeated calls")

    # top-N truncation.
    _, summary = error_sweep.top_report(parsed, "synthetic", 3)
    check(len(summary["top"]) == 3 and [t["count"] for t in summary["top"]] == [3, 2, 1],
          "top 3 truncates to the three most frequent groups",
          json.dumps([t["count"] for t in summary["top"]]))
    check(summary["top"][0]["rank"] == 1 and summary["top"][2]["rank"] == 3,
          "ranks are 1-based in report order")
    check(summary["crashes"] == 1 and summary["error_lines"] == 8 and summary["groups"] == 5,
          "the JSON summary carries crash/entry/group totals")

    # Empty and clean logs.
    empty = error_sweep.parse_log("just stdout\nand a WARNING: nothing\n")
    check(not empty["entries"] and not empty["groups"],
          "a log without error entries yields an empty report")
    lines, clean = error_sweep.top_report(empty, "empty", 3)
    check(not clean["top"] and any("no error or crash entries" in line for line in lines),
          "an empty report says so in the human-readable output")

    # CLI end-to-end on a captured log, twice, for determinism.
    with tempfile.TemporaryDirectory() as tmp:
        log_path = Path(tmp) / "match.log"
        log_path.write_text(SYNTHETIC_LOG, encoding="utf-8")
        runs = []
        for _ in range(2):
            proc = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "error_sweep.py"),
                 "--log", str(log_path), "--top", "3"],
                cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60,
            )
            check(proc.returncode == 0, "CLI exits 0 on a captured log", proc.stderr.strip())
            runs.append(proc.stdout)
        check(runs[0] == runs[1], "CLI output is byte-identical across runs")
        report = json.loads(runs[0].splitlines()[-1])
        check(report["suite"] == "error_sweep" and report["status"] == "PASS",
              "CLI prints one JSON summary line with suite and status")
        check([t["count"] for t in report["top"]] == [3, 2, 1],
              "CLI top-3 report matches the expected ranking",
              json.dumps([t["count"] for t in report["top"]]))
        check(report["crashes"] == 1, "CLI counts the crash signature")
        check(runs[0].splitlines()[1].startswith("top 3 of 5"),
              "the human-readable header names the top-N and group total")

    return finish("error_sweep_check")


if __name__ == "__main__":
    sys.exit(main())
