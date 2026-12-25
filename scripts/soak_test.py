#!/usr/bin/env python3
"""Soak-test driver and soak-log parser for The Twelfth Age open beta (docs/qa/SOAK_TEST.md).

Two modes:

  parse   python scripts/soak_test.py --log reports/_soak/soak.log
  run     python scripts/soak_test.py --run --godot /path/to/godot --seconds 900

`--run` launches Godot headless with `game/tests/soak.gd`, which plays full default matches
through the real frame loop with `--soak` enabled, captures stdout into a log file, appends a
`SOAK-RUN {json}` line with the process exit code, and then parses the log exactly like `--log`.

Log format (emitted by game/scripts/battle.gd): one `SOAK {json}` line per 5 s of wall time
carrying fps, frame_ms_avg/p95/max and the engine memory monitors, one `SOAK-END {json}` line per
finished match, plus the runner's `SOAK-RUN {json}` line. From those, the metrics below are
computed and judged against THRESHOLDS, the documented beta thresholds; tests/soak_check.py
runs the same judgement on a recorded log.

Prints one JSON line: {"suite": "soak", "status": ..., "checks": N, "metrics": {...}, "failed": [...]}.
Exit code 0 when every threshold holds (or no --strict), 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LOG = ROOT / "reports" / "_soak" / "soak.log"

# Beta thresholds for a full default-match soak log. These are the documented gates of
# docs/qa/SOAK_TEST.md; tests/soak_check.py asserts the same numbers, so changing a threshold
# here and there drifting apart fails the check.
THRESHOLDS = {
    # Average FPS across all soak samples: the beta floor on the reference machine.
    "min_avg_fps": 30.0,
    # Worst 5 s sample: a soak may dip, but no sampled window may sit below 20 FPS.
    "min_worst_sample_fps": 20.0,
    # Share of samples whose p95 frame time exceeds spike_frame_ms (50 ms == 20 FPS).
    "max_spike_sample_share": 0.05,
    "spike_frame_ms": 50.0,
    # No single frame in any sample may exceed 100 ms (10 FPS).
    "max_worst_frame_ms": 100.0,
    # Static-memory growth after warm-up, relative and absolute. The first two minutes
    # fill engine caches and are not a leak baseline, especially on low-memory headless runs.
    "memory_warmup_seconds": 120.0,
    "memory_baseline_window_seconds": 60.0,
    "max_memory_growth_fraction": 0.25,
    "max_memory_growth_mb": 512.0,
    # A missing SOAK-END, a crash signature, or a non-zero runner exit each count as one crash.
    "max_crashes": 0,
    # A full 15-minute soak covers the window: 900 s at a 5 s sample interval is 180 samples.
    "min_samples": 150,
    "min_wall_seconds": 810.0,
}

SOAK_RE = re.compile(r"^SOAK (\{.*\})$")
END_RE = re.compile(r"^SOAK-END (\{.*\})$")
RUN_RE = re.compile(r"^SOAK-RUN (\{.*\})$")
CRASH_RE = re.compile(r"segmentation fault|SIGSEGV|SIGABRT|engine crash", re.IGNORECASE)


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(int(round(p * (len(ordered) - 1))), len(ordered) - 1)
    return ordered[idx]


def parse_soak_log(text: str) -> dict:
    """Split a soak log into its structured lines. Engine chatter and comments are ignored;
    a malformed SOAK line is counted, not fatal - a log that lies about its format must be
    visible in the metrics, not crash the parser."""
    samples: list[dict] = []
    ends: list[dict] = []
    runs: list[dict] = []
    malformed = 0
    crash_lines = 0
    for raw in text.splitlines():
        line = raw.strip()
        match = SOAK_RE.match(line)
        if match:
            try:
                samples.append(json.loads(match.group(1)))
            except ValueError:
                malformed += 1
            continue
        match = END_RE.match(line)
        if match:
            try:
                ends.append(json.loads(match.group(1)))
            except ValueError:
                malformed += 1
            continue
        match = RUN_RE.match(line)
        if match:
            try:
                runs.append(json.loads(match.group(1)))
            except ValueError:
                malformed += 1
            continue
        if CRASH_RE.search(line):
            crash_lines += 1
    crashes = crash_lines
    if any(int(r.get("exit_code", 0)) != 0 for r in runs):
        crashes += 1
    if samples and not ends:
        # Samples exist but no match ever reported its terminator: the process died mid-match.
        crashes += 1
    return {"samples": samples, "ends": ends, "runs": runs,
            "crashes": crashes, "malformed": malformed}


def summarize(parsed: dict) -> dict:
    """Reduce parsed soak lines to the metrics the beta gates judge."""
    samples = parsed["samples"]
    fps = [float(s.get("fps", 0.0)) for s in samples]
    avg_ms = [float(s.get("frame_ms_avg", 0.0)) for s in samples]
    p95_ms = [float(s.get("frame_ms_p95", 0.0)) for s in samples]
    max_ms = [float(s.get("frame_ms_max", 0.0)) for s in samples]
    mem = [float(s.get("mem_static_mb", 0.0)) for s in samples]
    wall = [float(s.get("wall_s", 0.0)) for s in samples]
    spikes = sum(1 for v in p95_ms if v > THRESHOLDS["spike_frame_ms"])
    warmup_s = THRESHOLDS["memory_warmup_seconds"]
    baseline_start_s = warmup_s - THRESHOLDS["memory_baseline_window_seconds"]
    baseline_values = [value for value, second in zip(mem, wall)
                       if baseline_start_s <= second <= warmup_s]
    if baseline_values:
        baseline_mb = statistics.median(baseline_values)
    elif mem:
        baseline_mb = mem[0]
    else:
        baseline_mb = 0.0
    post_warmup = [value for value, second in zip(mem, wall) if second > warmup_s]
    peak_after_warmup_mb = max(post_warmup) if post_warmup else (mem[-1] if mem else baseline_mb)
    growth_mb = peak_after_warmup_mb - baseline_mb
    if baseline_mb > 0.0:
        growth_fraction = growth_mb / baseline_mb
    else:
        growth_fraction = 0.0 if growth_mb <= 0.0 else 1.0
    ends = parsed["ends"]
    return {
        "samples": len(samples),
        "matches": len(ends),
        "matches_with_result": sum(1 for e in ends if e.get("result")),
        "wall_s": wall[-1] if wall else 0.0,
        "avg_fps": round(_mean(fps), 2),
        "min_fps": round(min(fps), 2) if fps else 0.0,
        "avg_frame_ms": round(_mean(avg_ms), 3),
        "p95_frame_ms": round(_percentile(p95_ms, 0.95), 3),
        "worst_frame_ms": round(max(max_ms), 3) if max_ms else 0.0,
        "spike_samples": spikes,
        "spike_share": round(spikes / len(samples), 4) if samples else 0.0,
        "mem_start_mb": round(mem[0], 1) if mem else 0.0,
        "mem_end_mb": round(mem[-1], 1) if mem else 0.0,
        "mem_baseline_mb": round(baseline_mb, 1),
        "mem_peak_after_warmup_mb": round(peak_after_warmup_mb, 1),
        "mem_growth_mb": round(growth_mb, 1),
        "mem_growth_fraction": round(growth_fraction, 4),
        "crashes": parsed["crashes"],
        "malformed_lines": parsed["malformed"],
    }


def evaluate(metrics: dict) -> list[str]:
    """Judge metrics against THRESHOLDS; returns one failure string per broken gate."""
    t = THRESHOLDS
    failed = []
    if metrics["samples"] < t["min_samples"]:
        failed.append(f"too few samples: {metrics['samples']} < {t['min_samples']}")
    if metrics["wall_s"] < t["min_wall_seconds"]:
        failed.append(f"soak window too short: {metrics['wall_s']}s < {t['min_wall_seconds']}s")
    if metrics["matches_with_result"] < 1:
        failed.append("no finished match with a result in the log")
    if metrics["avg_fps"] < t["min_avg_fps"]:
        failed.append(f"avg FPS {metrics['avg_fps']} < {t['min_avg_fps']}")
    if metrics["min_fps"] < t["min_worst_sample_fps"]:
        failed.append(f"worst sample FPS {metrics['min_fps']} < {t['min_worst_sample_fps']}")
    if metrics["spike_share"] > t["max_spike_sample_share"]:
        failed.append(f"spike share {metrics['spike_share']} > {t['max_spike_sample_share']} "
                      f"({metrics['spike_samples']} samples over {t['spike_frame_ms']} ms p95)")
    if metrics["worst_frame_ms"] > t["max_worst_frame_ms"]:
        failed.append(f"worst frame {metrics['worst_frame_ms']} ms > {t['max_worst_frame_ms']} ms")
    if (metrics["mem_growth_fraction"] > t["max_memory_growth_fraction"]
            or metrics["mem_growth_mb"] > t["max_memory_growth_mb"]):
        failed.append(f"memory growth after {t['memory_warmup_seconds']:.0f}s warm-up "
                      f"{metrics['mem_growth_mb']} MB "
                      f"({metrics['mem_growth_fraction']:.2%}) exceeds the beta budget")
    if metrics["crashes"] > t["max_crashes"]:
        failed.append(f"crashes: {metrics['crashes']} > {t['max_crashes']}")
    return failed


def run_soak(godot: str, seconds: int, seed: int, out_path: Path) -> int:
    """Run one headless soak window and capture its log. Returns the process exit code."""
    cmd = [godot, "--headless", "--path", "game", "--script", "res://tests/soak.gd",
           "--", "--soak", f"--seconds={int(seconds)}", f"--seed={seed}"]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as handle:
        proc = subprocess.Popen(cmd, cwd=ROOT, stdout=handle,
                                stderr=subprocess.STDOUT, text=True)
        code = proc.wait()
        handle.write('SOAK-RUN {"exit_code": %d}\n' % code)
    return code


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--log", type=Path, default=None,
                    help="parse an existing soak log instead of running one")
    ap.add_argument("--run", action="store_true", help="run the headless soak first")
    ap.add_argument("--godot", default=None, help="Godot executable for --run")
    ap.add_argument("--seconds", type=int, default=900, help="soak window in wall seconds")
    ap.add_argument("--seed", type=int, default=20261209, help="first match seed for --run")
    ap.add_argument("--out", type=Path, default=DEFAULT_LOG, help="log file written by --run")
    ap.add_argument("--json-out", type=Path, default=None, help="also write metrics JSON here")
    ap.add_argument("--strict", action="store_true", help="exit 1 when a threshold fails")
    args = ap.parse_args()

    if args.run:
        if not args.godot:
            print("--run needs --godot PATH (the pinned Godot executable)", file=sys.stderr)
            return 2
        run_soak(args.godot, args.seconds, args.seed, args.out)
        print(f"soak log: {args.out}")
    log_path = args.log or args.out
    if not log_path.exists():
        print(f"no soak log at {log_path} (run with --run --godot PATH first)", file=sys.stderr)
        return 2

    parsed = parse_soak_log(log_path.read_text(encoding="utf-8"))
    metrics = summarize(parsed)
    failed = evaluate(metrics)
    report = {"suite": "soak", "status": "FAIL" if failed else "PASS",
              "checks": 9, "log": str(log_path), "metrics": metrics, "failed": failed}
    print(json.dumps(report))
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    if failed and args.strict:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
