#!/usr/bin/env python3
"""Phase 05 benchmarks - what the generation actually cost on this machine.

Writes `reports/phase05/BENCHMARKS.md` from the manifests the pipeline already recorded, so
the numbers in the run report are read back rather than remembered.

Usage:
  tools/venv/Scripts/python.exe pipelines/phase05_benchmarks.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / "reports" / "_p05_environment.json"
STRUCTURES_REPORT = ROOT / "reports" / "_phase02_p05_structures.json"
PREPARED = ROOT / "assets" / "phase05" / "phase05_manifest.json"
OUT = ROOT / "reports" / "phase05" / "BENCHMARKS.md"


def main() -> int:
    takes = json.loads(ENV.read_text(encoding="utf-8"))["takes"] if ENV.is_file() else []
    structures = (json.loads(STRUCTURES_REPORT.read_text(encoding="utf-8"))
                  if STRUCTURES_REPORT.is_file() else [])
    prepared = json.loads(PREPARED.read_text(encoding="utf-8")) if PREPARED.is_file() else {}

    total = sum(float(t["seconds"]) for t in takes)
    peak_vram = max((int(t["vram_peak_mb"]) for t in takes), default=0)
    peak_temp = max((int(t["gpu_temp_c"]) for t in takes), default=0)
    structure_wall = sum(float(s.get("wall_s", 0)) for s in structures)

    lines = [
        "# Phase 05 generation benchmarks",
        "",
        "Every number here was recorded while the work ran: one GPU job at a time, VRAM and",
        "temperature sampled once a second from `nvidia-smi`. The seconds are the wall time",
        "ComfyUI reported for the job that produced the file.",
        "",
        "| kind | asset | pixels | seconds | VRAM peak (MB) | GPU peak (C) |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for take in takes:
        kind = Path(take["file"]).parent.name
        lines.append(f"| {kind} | {Path(take['file']).stem} | {take['width']}x{take['height']} | "
                     f"{take['seconds']} | {take['vram_peak_mb']} | {take['gpu_temp_c']} |")
    lines += [
        "",
        f"**Environment takes:** {len(takes)} images, {total:.1f} s of GPU time, peak VRAM",
        f"{peak_vram} MB of 8192 MB, peak GPU temperature {peak_temp} C. Model FLUX.2 Klein 4B",
        "fp8, 4 steps, CFG 1.0, on an RTX 4060 Ti 8 GB. Nothing was generated twice: a take",
        "that already existed was skipped.",
        "",
        "**Read one row honestly:** `backdrops/stone_001` shows 1.0 s because ComfyUI served it",
        "from its execution cache in the run that wrote the manifest (the same prompt and seed",
        "had just been used). It is a cache hit, not a generation. A cold 1536x768 take measured",
        "7.0-7.1 s on this card, which is what the other four backdrops show.",
        "",
        "## Structures",
        "",
        "Sprite Forge's `sprite` profile adds BiRefNet cutout, defringe, crop and centring to the",
        "same graph: two candidates at 1024x1024 per building, best take kept.",
        "",
        "| building | wall time (s) | VRAM peak (MB) |",
        "|---|---:|---:|",
    ]
    for row in structures:
        gpu = row.get("gpu", {})
        lines.append(f"| {row['name']} | {row.get('wall_s', '-')} | "
                     f"{gpu.get('peak_vram_mb', '-')} |")
    if structures:
        lines.append("")
        lines.append(f"**Structure totals:** {len(structures)} buildings, {structure_wall:.1f} s, "
                     f"mean {structure_wall / len(structures):.1f} s each.")

    counts = prepared.get("counts", {})
    field_px = prepared.get("field_px", ["-", "-"])
    lines += [
        "",
        "## Prepared output",
        "",
        f"- backdrops: {counts.get('backdrops', 0)} at {field_px[0]}x{field_px[1]}, darkened",
        f"  below the ground line at y={prepared.get('ground_y', '-')} for readability",
        f"- ground bands: {counts.get('ground', 0)}, mirror-halved so the seam is zero",
        "  rather than small",
        f"- structures: {counts.get('structures', 0)}, fitted to the footprint their era declares",
        f"- key art: {counts.get('keyart', 0)}",
        "",
        f"**Total GPU time for the whole visual pass: {total + structure_wall:.1f} s** "
        f"({(total + structure_wall) / 60:.1f} minutes) for "
        f"{len(takes) + len(structures)} assets.",
        "",
    ]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"written: {OUT.relative_to(ROOT).as_posix()}")
    print(f"{len(takes)} environment takes, {len(structures)} structures, "
          f"{total + structure_wall:.1f} s GPU total")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
