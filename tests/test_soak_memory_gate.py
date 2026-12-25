"""Regression tests for the warm-up-aware soak memory gate (issue #194)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import soak_test  # noqa: E402


def make_log(memory_for_second) -> str:
    lines = []
    for index in range(180):
        wall_s = float((index + 1) * 5)
        lines.append("SOAK " + json.dumps({
            "sample": index + 1,
            "wall_s": wall_s,
            "fps": 60.0,
            "frame_ms_avg": 16.7,
            "frame_ms_p95": 20.0,
            "frame_ms_max": 25.0,
            "mem_static_mb": memory_for_second(wall_s),
        }))
    lines.append('SOAK-END {"wall_s": 900.0, "result": "victory", "ended": true}')
    lines.append('SOAK-RUN {"exit_code": 0}')
    return "\n".join(lines) + "\n"


def memory_failures(text: str) -> list[str]:
    metrics = soak_test.summarize(soak_test.parse_soak_log(text))
    return [failure for failure in soak_test.evaluate(metrics) if failure.startswith("memory growth")]


def test_low_headless_baseline_with_warmup_plateau_passes() -> None:
    def memory(second: float) -> float:
        if second <= 60.0:
            return 49.0
        if second <= 120.0:
            return 49.0 + (second - 60.0) * (13.0 / 60.0)
        return 62.0 + min((second - 120.0) * (7.0 / 780.0), 7.0)

    text = make_log(memory)
    metrics = soak_test.summarize(soak_test.parse_soak_log(text))
    assert memory_failures(text) == []
    assert metrics["mem_start_mb"] == 49.0
    assert metrics["mem_baseline_mb"] == 55.5
    assert metrics["mem_growth_mb"] == 13.5
    assert metrics["mem_growth_fraction"] < soak_test.THRESHOLDS["max_memory_growth_fraction"]


def test_linear_unbounded_growth_after_warmup_fails() -> None:
    def memory(second: float) -> float:
        if second <= 120.0:
            return 62.0
        return 62.0 + (second - 120.0) * 0.1

    failures = memory_failures(make_log(memory))
    assert failures, "a sustained linear leak must still fail the memory gate"


def test_absolute_budget_remains_enforced() -> None:
    def memory(second: float) -> float:
        if second <= 120.0:
            return 3000.0
        return 3000.0 + (second - 120.0) * (600.0 / 780.0)

    failures = memory_failures(make_log(memory))
    assert failures, "the unchanged 512 MB absolute budget must remain a hard gate"
