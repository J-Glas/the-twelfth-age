#!/usr/bin/env python3
"""Error/crash sweep for default match runs: ranked top-3 report (bug-sweep input).

Queued playability bug sweep support: this tool produces a reliable, deterministic list of
the top 3 crash/error-log issues seen in a default match run, without fixing anything. It
either replays a captured log or runs the default match headless itself, parses the game
log, groups error/crash lines into normalized buckets (so the same failure at different
script lines, seeds or node ids counts once per shape), ranks the buckets by frequency and
prints the top 3.

Log sources, in order:
  1. --log FILE: a captured default-match log (deterministic, CI-friendly replay);
  2. --run: a live headless default match through game/tests/match_duration.gd with the
     pinned tools/godot console exe or godot/godot4 on PATH, captured to
     reports/_error_sweep/match.log (git-ignored) and then parsed. On Windows the pinned
     exe is the default; the engine run is the documented manual step
     (`powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite all`), never a
     CI blocker - without a Godot binary, use --log with a captured log.

Error-log entries are the same markers tests/release_smoke.py gates on: lines starting with
"ERROR:" plus "SCRIPT ERROR" / "Parse Error" lines (WARNING lines are not errors), and
crash signatures (segmentation fault / SIGSEGV / SIGABRT / engine crash) as used by
scripts/soak_test.py. Each entry is normalized into a group key by stripping script
locations (file.gd:NN, res://...:NN), hex addresses and numbers, so one logical issue
ranks once no matter how often or where it fired.

Run (from the repository root):
    python scripts/error_sweep.py --log reports/_error_sweep/match.log
    python scripts/error_sweep.py --run [--godot PATH] [--top 3]

Prints a human-readable top-3 report followed by one JSON summary line:
{"suite": "error_sweep", "status": "PASS", "error_lines": N, "groups": M, "crashes": C,
 "top": [{"rank", "count", "class", "key", "sample"}, ...]}
The report is deterministic: groups rank by count descending, then by key ascending, so
repeated runs on the same log produce byte-identical output.

Exit code 0: the report was produced (the tool reports, it does not gate). Exit code 2:
no log and no engine available, so no report could be produced.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PINNED_GODOT = ROOT / "tools" / "godot" / "Godot_v4.7.2-stable_win64_console.exe"
HARNESS = ROOT / "game" / "tests" / "match_duration.gd"
DEFAULT_LOG = ROOT / "reports" / "_error_sweep" / "match.log"

# Same markers as tests/release_smoke.py / tests/test_smoke_evidence.py: Godot prints
# engine errors as "ERROR:" lines and script failures as "SCRIPT ERROR:" / "Parse Error:".
ERROR_MARKERS = ("SCRIPT ERROR", "Parse Error")
# Same crash signatures as scripts/soak_test.py CRASH_RE.
CRASH_RE = re.compile(r"segmentation fault|SIGSEGV|SIGABRT|engine crash", re.IGNORECASE)

# Normalization for grouping: one logical issue must map to one key regardless of where
# (script file:line) or on what (instance id, seed, number) it fired.
FILE_LINE_RE = re.compile(r"(?:res://)?[^\s:()]*\.(?:gd|tscn):\d+")
HEX_RE = re.compile(r"0x[0-9a-fA-F]+")
NUM_RE = re.compile(r"\d+")
WS_RE = re.compile(r"\s+")

SAMPLE_MAX = 200


def classify(line: str) -> str | None:
    """Classify one log line: "crash", "error" or None (ordinary output / WARNING)."""
    stripped = line.strip()
    if CRASH_RE.search(stripped):
        return "crash"
    if stripped.startswith("ERROR:") or any(marker in stripped for marker in ERROR_MARKERS):
        return "error"
    return None


def normalize(line: str) -> str:
    """The group key for one error/crash line: locations, ids and numbers removed."""
    text = FILE_LINE_RE.sub("<file>", line)
    # The hex placeholder must contain no digit, or the number pass below would mangle it.
    text = HEX_RE.sub("0xH", text)
    text = NUM_RE.sub("#", text)
    return WS_RE.sub(" ", text).strip()


def parse_log(text: str) -> dict:
    """Group every error/crash line of a log by its normalized key.

    Returns {"lines": total, "entries": [...], "groups": {key: {"count", "class",
    "sample"}}}. A group's class is "crash" when any of its lines is a crash signature.
    """
    entries: list[dict] = []
    groups: dict[str, dict] = {}
    total = 0
    for raw in text.splitlines():
        total += 1
        kind = classify(raw)
        if kind is None:
            continue
        key = normalize(raw)
        entries.append({"class": kind, "raw": raw.strip(), "key": key})
        group = groups.setdefault(key, {"count": 0, "class": kind, "sample": raw.strip()})
        group["count"] += 1
        if kind == "crash":
            group["class"] = "crash"
    return {"lines": total, "entries": entries, "groups": groups}


def rank_groups(groups: dict) -> list[tuple[str, dict]]:
    """Deterministic ranking: frequency descending, then key ascending as tie-break."""
    return sorted(groups.items(), key=lambda item: (-item[1]["count"], item[0]))


def top_report(parsed: dict, source: str, top: int) -> tuple[list[str], dict]:
    """Build the human-readable top-N lines and the JSON summary dict."""
    ranked = rank_groups(parsed["groups"])
    crashes = sum(1 for entry in parsed["entries"] if entry["class"] == "crash")
    lines = [
        f"error sweep: {source} ({parsed['lines']} log lines, "
        f"{len(parsed['entries'])} error/crash lines, {len(ranked)} groups, {crashes} crashes)"
    ]
    selected = ranked[: max(0, top)]
    if not selected:
        lines.append("no error or crash entries in the log")
    else:
        lines.append(f"top {len(selected)} of {len(ranked)} error/crash groups by frequency:")
        for rank, (key, group) in enumerate(selected, start=1):
            sample = group["sample"]
            if len(sample) > SAMPLE_MAX:
                sample = sample[: SAMPLE_MAX - 3] + "..."
            lines.append(f"  {rank}. x{group['count']}  [{group['class']}]  {key}")
            lines.append(f"     e.g. {sample}")
    top_json = [
        {"rank": rank, "count": group["count"], "class": group["class"],
         "key": key, "sample": group["sample"]}
        for rank, (key, group) in enumerate(selected, start=1)
    ]
    summary = {
        "suite": "error_sweep",
        "status": "PASS",
        "source": source,
        "log_lines": parsed["lines"],
        "error_lines": len(parsed["entries"]),
        "groups": len(ranked),
        "crashes": crashes,
        "top": top_json,
    }
    return lines, summary


def find_engine(override: str | None) -> str | None:
    if override:
        return override if Path(override).is_file() else None
    if PINNED_GODOT.is_file():
        return str(PINNED_GODOT)
    for name in ("godot", "godot4"):
        found = shutil.which(name)
        if found:
            return found
    return None


def run_match(engine: str, out_path: Path) -> str:
    """Play the default match headless and capture the full log. Returns the log text."""
    if not HARNESS.is_file():
        raise FileNotFoundError(f"the default-match harness {HARNESS} is missing")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    chunks: list[str] = []
    for args in (["--headless", "--import"],
                 ["--headless", "--script", "res://tests/match_duration.gd"]):
        run = subprocess.run(
            [engine, "--path", "game", *args], cwd=ROOT, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=600,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        chunks.append(run.stdout or "")
        chunks.append(run.stderr or "")
    text = "\n".join(chunks)
    out_path.write_text(text, encoding="utf-8")
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--log", type=Path, default=None,
                        help="parse a captured default-match log instead of running one")
    parser.add_argument("--run", action="store_true",
                        help="play the default match headless first, then parse its log")
    parser.add_argument("--godot", default=None, help="Godot executable for --run")
    parser.add_argument("--top", type=int, default=3, help="how many groups to report (default 3)")
    parser.add_argument("--out", type=Path, default=DEFAULT_LOG,
                        help="where --run writes the captured log")
    args = parser.parse_args()

    if args.run:
        engine = find_engine(args.godot)
        if engine is None:
            print("no Godot binary on this host (pinned tools/godot console exe or "
                  "godot/godot4 on PATH); use --log with a captured log - the engine run is "
                  "the documented Windows step, never a CI blocker", file=sys.stderr)
            return 2
        text = run_match(engine, args.out)
        source = f"live headless default match, log captured to {args.out}"
    elif args.log is not None:
        if not args.log.is_file():
            print(f"no log at {args.log}", file=sys.stderr)
            return 2
        text = args.log.read_text(encoding="utf-8", errors="replace")
        source = str(args.log)
    else:
        print("nothing to parse: pass --log FILE or --run (see --help)", file=sys.stderr)
        return 2

    lines, summary = top_report(parse_log(text), source, args.top)
    for line in lines:
        print(line)
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
