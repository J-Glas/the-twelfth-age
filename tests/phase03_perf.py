#!/usr/bin/env python3
"""Phase 03 performance probe - where the GPU time and VRAM actually go.

Benchmarks one fixed cycle of one fixed unit under a small number of parameter
variants, one after the other (never two GPU jobs at once), and measures the same
quality proxies the selector uses, so a cheaper setting can be rejected on
evidence rather than on taste.

Variants:
  baseline    cell 256, steps 4      - what every Phase 03 unit used
  steps3      cell 256, steps 3      - fewer sampling steps
  cell192     cell 192, steps 4      - smaller output cell
  no_candidates frame_candidates 1 -> already forced by the 8 GB tier, recorded for honesty

Usage:
  tools/venv/Scripts/python.exe tests/phase03_perf.py [--unit medieval_armored --cycle attack]
"""
import argparse
import json
import os
import subprocess
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipelines"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from phase02_generate import build_argv, VramSampler  # noqa: E402
import ae_metrics as M  # noqa: E402

PY = os.path.join(ROOT, "tools", "venv", "Scripts", "python.exe")
DEFAULTS = os.path.join(ROOT, "pipelines", "phase03_defaults.json")
TEMPLATES = os.path.join(ROOT, "units", "templates", "cycles.json")
OUT = os.path.join(ROOT, "reports", "_p03_perf.json")
GEN = os.path.join(ROOT, "assets", "generated", "phase03", "perf")


def fill(text, tokens):
    for k, v in tokens.items():
        text = text.replace("{" + k + "}", v)
    return " ".join(text.split())


def quality(frame_dir, action):
    files = sorted(f for f in os.listdir(frame_dir) if f.startswith(action + "_right_"))
    if not files:
        return None
    rows = []
    for f in files:
        a = M.load_rgba(os.path.join(frame_dir, f))
        m = M.mask_of(a)
        if not m.any():
            continue
        fm = M.frame_metrics(a)
        val = a[..., :3].max(axis=2)
        rows.append({"height": fm["height"], "aspect": fm["width"] / float(fm["height"]),
                     "ink": float(((val < 80) & m).sum() / m.sum()),
                     "dominant": fm["largest_share"]})
    if not rows:
        return None
    heights = [r["height"] for r in rows]
    aspects = [r["aspect"] for r in rows]
    return {"frames": len(rows),
            "height_spread": round(float((max(heights) - min(heights)) / np.median(heights)), 4),
            "aspect_spread": round(float((max(aspects) - min(aspects)) / np.median(aspects)), 4),
            "ink_median": round(float(np.median([r["ink"] for r in rows])), 4),
            "cohesion_min": round(float(min(r["dominant"] for r in rows)), 4)}


def run_variant(name, unit, cycle, spec, params_override, seeds_override=None):
    defaults = json.load(open(DEFAULTS, encoding="utf-8"))
    templates = json.load(open(TEMPLATES, encoding="utf-8"))["cycles"]
    entry = spec["cycles"][cycle]
    poses = entry.get("poses") or templates[entry["template"]]["poses"]
    poses = [fill(p, spec["tokens"]) for p in poses]
    params = dict(defaults["animation_params"], action=defaults["actions"][cycle])
    params.update(params_override)
    job = {
        "name": f"perf_{unit}_{cycle}_{name}", "profile": "animation", "preset": "standard",
        "seed": spec["seed"] + 900, "prompt": fill(spec["keep_clause"], spec["tokens"]),
        "character": f"{unit}_a", "params": params, "frames": len(poses), "poses": poses,
        "out": GEN,
    }
    argv = build_argv(job, {"out": GEN})
    sampler = VramSampler()
    sampler.start()
    t0 = time.time()
    p = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True)
    gpu = sampler.stop()
    wall = round(time.time() - t0, 1)
    try:
        body = json.loads(p.stdout)
    except ValueError:
        body = {"status": "error", "raw_stderr": p.stderr[-1500:]}
    frames = body.get("timings", {}).get("generation_s")
    q = quality(os.path.join(GEN, job["name"]), defaults["actions"][cycle]) if p.returncode in (0, 2) else None
    n = len(poses) + 1  # key poses + the base turn edit
    return {
        "variant": name, "exit": p.returncode, "status": body.get("status"),
        "params": {k: params[k] for k in ("cell", "steps", "frame_candidates", "cfg")},
        "wall_s": wall, "generation_s": frames,
        "s_per_generation": round(frames / n, 2) if frames else None,
        "peak_vram_mb": gpu.get("peak_vram_mb"), "peak_power_w": gpu.get("peak_power_w"),
        "quality": q, "problems": body.get("problems"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--unit", default="medieval_armored")
    ap.add_argument("--cycle", default="attack")
    a = ap.parse_args()

    spec = json.load(open(os.path.join(ROOT, "units", "specs", a.unit + ".json"), encoding="utf-8"))
    variants = [
        ("baseline", {}),
        ("steps3", {"steps": 3}),
        ("cell192", {"cell": 192}),
    ]
    results = []
    for name, override in variants:
        print(f"== {name} ({a.unit}/{a.cycle})", flush=True)
        r = run_variant(name, a.unit, a.cycle, spec, override)
        print(json.dumps({k: r[k] for k in ("status", "s_per_generation", "peak_vram_mb", "quality")}), flush=True)
        results.append(r)
    base = next((r for r in results if r["variant"] == "baseline" and r["s_per_generation"]), None)
    for r in results:
        if base and r["s_per_generation"]:
            r["speedup_vs_baseline"] = round(base["s_per_generation"] / r["s_per_generation"], 3)
    json.dump({"unit": a.unit, "cycle": a.cycle, "variants": results,
               "note": "one GPU job at a time; quality proxies are the selector's own metrics"},
              open(OUT, "w", encoding="utf-8"), indent=1)
    print(f"\n{os.path.relpath(OUT, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
