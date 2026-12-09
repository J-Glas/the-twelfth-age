#!/usr/bin/env python3
"""Phase 05 animation pass - measure the foot line of every committed cycle.

The recurring defect in the twelve archetypes is temporal, not per-frame: the frames of one
cycle were generated separately, so their feet land on slightly different rows. At 108 px on
screen that reads as a body bobbing up and down the ground line while it walks, and no amount
of re-rolling a seed fixes it, because each roll is a new set of rows.

This script measures rather than redraws. For every frame it finds the lowest opaque row in
the 256 px source, takes the deepest foot in the cycle as the baseline, and records how far
each frame has to move to stand on it. The game applies that as `AnimatedSprite2D.offset`,
which is a draw-time shift: the committed art is untouched, so a human-accepted cycle keeps
every byte it was accepted with.

It also records, per cycle, the spread it had to correct and the frames that differ most from
their neighbours in body height - the numbers behind "the walk cycle still flickers" in the
run report, instead of an impression.

Usage:
  tools/venv/Scripts/python.exe pipelines/phase05_animation.py [--check]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
UNITS = ROOT / "game" / "assets" / "units"
TARGET = ROOT / "reports" / "phase05" / "unit_foot_offsets.json"
REPORT = ROOT / "reports" / "phase05" / "animation_measurements.json"

CYCLES = ("idle", "walk", "attack", "hit", "death")
TEAMS = ("blue", "orange")


def foot_row(path: Path) -> tuple[int, int, int] | None:
    """Lowest opaque row, highest opaque row and opaque width of one frame."""
    img = np.asarray(Image.open(path).convert("RGBA"))
    alpha = img[..., 3] > 16
    rows = np.nonzero(alpha.any(axis=1))[0]
    cols = np.nonzero(alpha.any(axis=0))[0]
    if rows.size == 0 or cols.size == 0:
        return None
    return int(rows.max()), int(rows.min()), int(cols.max() - cols.min() + 1)


def measure() -> tuple[dict, dict]:
    table: dict[str, dict] = {}
    report: dict[str, dict] = {}
    if not UNITS.is_dir():
        return table, report
    for unit_dir in sorted(p for p in UNITS.iterdir() if p.is_dir()):
        unit_id = unit_dir.name
        unit_table: dict[str, dict] = {}
        unit_report: dict[str, dict] = {}
        for cycle in CYCLES:
            cycle_table: dict[str, list[int]] = {}
            cycle_report: dict[str, dict] = {}
            for team in TEAMS:
                frames = sorted(p for p in (unit_dir / cycle / team).glob(f"{cycle}_*.png")
                                if not p.stem.endswith("_sheet"))
                if not frames:
                    continue
                measured = [foot_row(frame) for frame in frames]
                measured = [m for m in measured if m is not None]
                if not measured:
                    continue
                baseline = max(m[0] for m in measured)
                offsets = [int(baseline - m[0]) for m in measured]
                heights = [m[0] - m[1] for m in measured]
                widths = [m[2] for m in measured]
                jumps = [int(abs(heights[i] - heights[i - 1]))
                         for i in range(1, len(heights))]
                cycle_table[team] = offsets
                cycle_report[team] = {
                    "frames": len(frames),
                    "baseline_foot_row": baseline,
                    "max_correction_px": int(max(offsets)),
                    "mean_correction_px": round(float(np.mean(offsets)), 2),
                    "body_height_spread_px": int(max(heights) - min(heights)),
                    "body_width_spread_px": int(max(widths) - min(widths)),
                    "largest_height_jump_px": int(max(jumps)) if jumps else 0,
                }
            if cycle_table:
                unit_table[cycle] = cycle_table
                unit_report[cycle] = cycle_report
        if unit_table:
            table[unit_id] = unit_table
            report[unit_id] = unit_report
    return table, report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    table, report = measure()
    if not table:
        print("no cycles found under game/assets/units", file=sys.stderr)
        return 1

    payload = {
        "_about": "Per-frame draw offsets that put every frame of a cycle on one foot line. "
                  "Measured from the alpha channel of the committed frames; the frames "
                  "themselves are unchanged. Applied at draw time in battle.gd, so a cycle a "
                  "human accepted keeps every byte it was accepted with.",
        "source_px": 256,
        "cycles": list(CYCLES),
        "units": table,
    }
    text = json.dumps(payload, indent=1, sort_keys=True) + "\n"

    if args.check:
        if not TARGET.is_file() or TARGET.read_text(encoding="utf-8") != text:
            print("stale: unit_foot_offsets.json differs from what the frames measure",
                  file=sys.stderr)
            return 1
        print(f"foot offsets are up to date: {len(table)} units")
        return 0

    TARGET.write_text(text, encoding="utf-8")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    corrections = [row["max_correction_px"]
                   for unit in report.values() for cycle in unit.values()
                   for row in cycle.values()]
    jumps = [row["largest_height_jump_px"]
             for unit in report.values() for cycle in unit.values()
             for row in cycle.values()]
    print(f"measured {len(table)} units, {len(corrections)} unit-cycle-team measurements")
    print(f"max foot correction: {max(corrections)} px of 256 "
          f"(mean {sum(corrections) / len(corrections):.2f})")
    print(f"largest neighbour height jump: {max(jumps)} px")
    print(f"written: {TARGET.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
