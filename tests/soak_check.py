#!/usr/bin/env python3
"""Beta-threshold check for a recorded soak log (docs/qa/SOAK_TEST.md).

Parses the committed soak log `tests/fixtures/soak_default_match.txt` with the same parser and
THRESHOLDS that `scripts/soak_test.py` uses on a live run, and asserts every beta gate: avg and
worst-sample FPS, frame-time spikes, memory growth, crash count, and that the log covers a full
default-match soak window with at least one finished match. Two negative checks prove the gate
is not vacuous: a log with its SOAK-END terminators stripped must count a crash and fail, and a
log with halved FPS must fail the FPS gates.

    python tests/soak_check.py

Prints one JSON line: {"suite": "soak", "status": ..., "checks": N, "metrics": {...}, "failed": [...]}
and exits non-zero when any check failed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import soak_test  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "soak_default_match.txt"

CHECKS = 0
FAILURES: list[str] = []


def expect(condition: bool, label: str) -> None:
    global CHECKS
    CHECKS += 1
    if not condition:
        FAILURES.append(label)


def rewrite_samples(text: str, mutate) -> str:
    """Re-emit the log with every SOAK line's JSON passed through `mutate`."""
    out = []
    for line in text.splitlines():
        if line.startswith("SOAK {"):
            payload = json.loads(line[len("SOAK "):])
            out.append("SOAK " + json.dumps(mutate(payload)))
        else:
            out.append(line)
    return "\n".join(out) + "\n"


def main() -> int:
    text = FIXTURE.read_text(encoding="utf-8")
    parsed = soak_test.parse_soak_log(text)
    metrics = soak_test.summarize(parsed)
    t = soak_test.THRESHOLDS
    failed = soak_test.evaluate(metrics)

    # One check per documented threshold (the same nine gates scripts/soak_test.py reports).
    expect(metrics["samples"] >= t["min_samples"],
           f"samples {metrics['samples']} >= {t['min_samples']}")
    expect(metrics["wall_s"] >= t["min_wall_seconds"],
           f"wall_s {metrics['wall_s']} >= {t['min_wall_seconds']}")
    expect(metrics["matches_with_result"] >= 1, "at least one finished match with a result")
    expect(metrics["avg_fps"] >= t["min_avg_fps"],
           f"avg_fps {metrics['avg_fps']} >= {t['min_avg_fps']}")
    expect(metrics["min_fps"] >= t["min_worst_sample_fps"],
           f"min_fps {metrics['min_fps']} >= {t['min_worst_sample_fps']}")
    expect(metrics["spike_share"] <= t["max_spike_sample_share"],
           f"spike_share {metrics['spike_share']} <= {t['max_spike_sample_share']}")
    expect(metrics["worst_frame_ms"] <= t["max_worst_frame_ms"],
           f"worst_frame_ms {metrics['worst_frame_ms']} <= {t['max_worst_frame_ms']}")
    expect(metrics["mem_growth_fraction"] <= t["max_memory_growth_fraction"]
           and metrics["mem_growth_mb"] <= t["max_memory_growth_mb"],
           f"memory growth after warm-up {metrics['mem_growth_mb']} MB / "
           f"{metrics['mem_growth_fraction']} within budget")
    expect(metrics["crashes"] <= t["max_crashes"], f"crashes {metrics['crashes']} <= {t['max_crashes']}")

    # Structural checks: the log is well-formed and complete, not just metric-shaped.
    expect(len(parsed["ends"]) >= 1, "log carries at least one SOAK-END terminator")
    expect(all(str(e.get("result", "")) for e in parsed["ends"]),
           "every SOAK-END names a match result")
    expect(metrics["malformed_lines"] == 0, "no malformed SOAK lines")
    expect(not failed, "evaluate() reports no broken threshold: " + "; ".join(failed))

    # Negative checks: the gate must bite. Strip the terminators -> a crash is counted and
    # the thresholds fail; halve the FPS -> the FPS gates fail.
    stripped = "\n".join(line for line in text.splitlines() if not line.startswith("SOAK-END")) + "\n"
    bad_crash = soak_test.summarize(soak_test.parse_soak_log(stripped))
    expect(bad_crash["crashes"] >= 1, "log without SOAK-END counts as a crash")
    expect(soak_test.evaluate(bad_crash), "log without SOAK-END fails evaluate()")
    halved = rewrite_samples(text, lambda s: {**s, "fps": round(s["fps"] * 0.5, 1)})
    bad_fps = soak_test.summarize(soak_test.parse_soak_log(halved))
    expect(bad_fps["avg_fps"] < t["min_avg_fps"], "halved-FPS log has avg_fps below the floor")
    expect(soak_test.evaluate(bad_fps), "halved-FPS log fails evaluate()")

    report = {"suite": "soak", "status": "FAIL" if FAILURES else "PASS",
              "checks": CHECKS, "log": str(FIXTURE.relative_to(ROOT)),
              "metrics": metrics, "failed": FAILURES}
    print(json.dumps(report))
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
