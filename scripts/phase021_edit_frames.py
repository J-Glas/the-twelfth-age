#!/usr/bin/env python3
"""Phase 02.1 track T1 - targeted image editing.

Sprite Forge's CLI always regenerates a whole cycle. This script edits ONE frame,
using either the canonical side reference or the neighbouring good frame as the
image to edit, so the repair inherits the pose and continuity that already worked
instead of re-rolling them.

It calls the same Sprite Forge pipeline functions the CLI uses (same graph, same
cut-out, same parameters), so nothing about the model path is special-cased.

Usage:
  python scripts/phase021_edit_frames.py --name idle_fix3 --base canonical \
      --instruction "standing still in profile facing right, both feet planted flat,
      the club resting on the near shoulder in its original orientation, same
      proportions, same outline" --seed 4210501 --out assets/generated/phase021/edits
"""
import argparse
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "sprite-forge"))

from spriteforge import comfy, pipeline, profiles  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402


def load_rgba(path):
    return np.asarray(Image.open(path).convert("RGBA"), np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--instruction", required=True)
    ap.add_argument("--base", default="canonical",
                    help="'canonical' for the character reference, or a path to a frame")
    ap.add_argument("--character", default="warrior_side_A")
    ap.add_argument("--seed", type=int, default=4210501)
    ap.add_argument("--out", default="assets/generated/phase021/edits")
    a = ap.parse_args()

    info = pipeline.character_info(a.character, ROOT)
    if info is None:
        raise SystemExit(f"unknown character {a.character}")
    base_path = info["reference"] if a.base == "canonical" else a.base
    if not os.path.isfile(base_path):
        raise SystemExit(f"base image missing: {base_path}")
    base = load_rgba(base_path)

    p = profiles.resolve("animation", ROOT)
    p["params"].update({"cell": 256, "fps": 10, "width": 768, "height": 768,
                        "background": "plain flat light grey background"})
    ctx = {**p["params"], "seed": a.seed}
    ctx.setdefault("background", "plain flat light grey background")

    out = os.path.join(ROOT, a.out)
    work = os.path.join(out, ".spriteforge", a.name)
    os.makedirs(work, exist_ok=True)
    comfy.ensure_server()
    t0 = time.time()
    # the same style text the CLI appends to every frame instruction; without it
    # the model happily returns an untextured line sketch
    style_extra = ", ".join(t for t in (p.get("style_text"), p.get("style")) if t)
    jobs = [("0", pipeline._edit_instruction(a.instruction, style_extra))]
    chosen, gen_s = pipeline._edit_frames(p, jobs, base, ctx, a.name, work, t0)
    best = chosen["0"]
    dst = os.path.join(out, f"{a.name}.png")
    rgba = best["rgba"]
    if rgba.dtype != np.uint8:
        rgba = np.clip(rgba * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(dst)
    result = {"name": a.name, "status": "ok", "file": os.path.relpath(dst, ROOT),
              "base": os.path.relpath(base_path, ROOT), "seed": a.seed,
              "instruction": a.instruction, "generation_s": round(gen_s, 1),
              "width": p["params"].get("width"), "height": p["params"].get("height"),
              "model": p["params"].get("model"), "steps": p["params"].get("steps"),
              "cfg": p["params"].get("cfg"), "graph": os.path.basename(p["graph"])}
    json.dump(result, open(os.path.join(ROOT, "reports", f"_phase021_edit_{a.name}.json"), "w",
                           encoding="utf-8"), indent=1)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
