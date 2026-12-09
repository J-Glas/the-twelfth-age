#!/usr/bin/env python3
"""Phase 03 candidate selection - weapon-agnostic, two seeds per cycle.

Phase 02.1's selector scored frames by looking for the stone club head. That
only ever worked for one unit: a mail hauberk, a longbow and a plasma cannon are
not low-saturation blobs. This selector does not try to recognise the weapon at
all. It measures whether a frame is consistent with the rest of its cycle:

  aspect ratio         - a vanished or duplicated weapon changes the silhouette
                         width immediately, so width/height is the persistence
                         proxy that works for every weapon shape
  character height     - proportions must not drift between frames
  silhouette area      - catches a frame that lost an arm or a club
  ink fraction         - catches a frame that came back as line art
  cohesion             - one dominant component, at most two islands

Hard gates reject a candidate outright; the soft score picks between survivors.

Usage:
  tools/venv/Scripts/python.exe tests/phase03_select.py --all
  tools/venv/Scripts/python.exe tests/phase03_select.py --unit medieval_archer --cycle walk
"""
import argparse
import json
import os
import shutil
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipelines"))
import ae_metrics as M  # noqa: E402

DEFAULTS = os.path.join(ROOT, "pipelines", "phase03_defaults.json")
STATE = os.path.join(ROOT, "reports", "_p03_state.json")

GATES = {
    "height_dev": 0.12,     # +-12 % of the cycle median height
    "aspect_dev": 0.35,     # +-35 % of the cycle median width/height
    "area_dev": 0.30,       # +-30 % of the cycle median silhouette area
    "ink_min": 0.008,       # at least 0.8 % of the silhouette is ink outline
    "dominant_min": 0.90,   # one component carries at least 90 % of the pixels
    "islands_max": 2,       # at most two additional islands of >= 1 % area
}


def measure(png):
    a = M.load_rgba(png)
    m = M.mask_of(a)
    if not m.any():
        return None
    fm = M.frame_metrics(a)
    val = a[..., :3].max(axis=2)
    ink = float(((val < 80) & m).sum() / m.sum())
    from scipy import ndimage
    lab, n = ndimage.label(m)
    sizes = ndimage.sum(m, lab, range(1, n + 1)) if n else np.array([0.0])
    total = float(m.sum())
    islands = int(sum(1 for s in sizes if s / total >= 0.01)) - 1
    core = M.body_core(m) or {}
    ys = np.nonzero(m)[0]
    band = m[int(ys.max() - 0.10 * (ys.max() - ys.min())):]
    bottom_share = float(band.sum() / m.sum())
    return {
        "file": png,
        "bottom_share": round(bottom_share, 4),
        "core_height": core.get("height"), "core_aspect": core.get("aspect"),
        "height": fm["height"],
        "width": fm["width"],
        "aspect": round(fm["width"] / float(fm["height"]), 4),
        "area": int(total),
        "ink_fraction": round(ink, 4),
        "dominant": round(float(sizes.max() / total), 4),
        "islands": max(0, islands),
        "mask": m,
    }


def evaluate(cands, frames):
    """Pick one candidate per frame index. Returns the selection plus every rejection."""
    heights = [c["height"] for c in cands]
    aspects = [c["aspect"] for c in cands]
    areas = [c["area"] for c in cands]
    med = {"height": float(np.median(heights)), "aspect": float(np.median(aspects)),
           "area": float(np.median(areas))}

    chosen, rejections, per_frame = {}, [], {}
    for i in range(frames):
        pool = []
        for c in cands:
            if c["frame"] != i:
                continue
            reasons = []
            if abs(c["height"] - med["height"]) / med["height"] > GATES["height_dev"]:
                reasons.append(f"height {c['height']} vs median {med['height']:.0f}")
            if abs(c["aspect"] - med["aspect"]) / med["aspect"] > GATES["aspect_dev"]:
                reasons.append(f"aspect {c['aspect']} vs median {med['aspect']:.3f}")
            if abs(c["area"] - med["area"]) / med["area"] > GATES["area_dev"]:
                reasons.append(f"area {c['area']} vs median {med['area']:.0f}")
            if c["ink_fraction"] < GATES["ink_min"]:
                reasons.append(f"ink {c['ink_fraction']} - looks like line art")
            if c["dominant"] < GATES["dominant_min"]:
                reasons.append(f"cohesion {c['dominant']} - silhouette in pieces")
            if c["islands"] > GATES["islands_max"]:
                reasons.append(f"{c['islands']} detached islands")
            score = (-abs(c["height"] - med["height"]) / med["height"]
                     - abs(c["aspect"] - med["aspect"]) / med["aspect"]
                     - abs(c["area"] - med["area"]) / med["area"]
                     - 0.5 * max(0.0, c["ink_fraction"] - 0.12))
            pool.append({**c, "reasons": reasons, "score": round(score, 4)})
        if not pool:
            continue
        ok = [c for c in pool if not c["reasons"]]
        best = max(ok or pool, key=lambda c: c["score"])
        chosen[i] = best
        per_frame[i] = {"chosen": {"run": best["run"], "file": os.path.relpath(best["file"], ROOT),
                                   "score": best["score"]},
                        "candidates": [{k: c[k] for k in ("run", "height", "width", "aspect", "area",
                                                          "ink_fraction", "dominant", "islands", "score")}
                                       | {"rejected": bool(c["reasons"]), "reasons": c["reasons"]}
                                       for c in pool]}
        for c in pool:
            if c is not best:
                rejections.append({"frame": i, "run": c["run"], "reasons": c["reasons"] or ["lower score"]})
    return chosen, rejections, per_frame, med


def runs_for(unit, cycle, defaults, state):
    """All generated runs for one unit/cycle, taken from the production state."""
    out_dir = os.path.join(ROOT, defaults["paths"]["cycles"], unit)
    action = defaults["actions"][cycle]
    runs = []
    for name, rec in sorted(state["jobs"].items()):
        if rec.get("unit") != unit or rec.get("cycle") != cycle:
            continue
        if rec.get("exit") not in (0, 2):
            continue
        d = os.path.join(out_dir, name)
        frames = sorted(f for f in os.listdir(d) if f.startswith(f"{action}_right_"))
        if frames:
            runs.append((name, d, len(frames)))
    return runs


def death_cycle_score(run_frames, defaults):
    """Score a whole death cycle, not single frames.

    A death is a sequence: a per-frame pick from three different seed runs would
    give a body that stands, lies, kneels and stands again. So the run is judged
    as a unit - does the character actually go down and stay down?
    """
    rows = []
    for i, png in enumerate(run_frames):
        m = measure(png)
        if m is None:
            return None
        rows.append(m)
    cores = [r.get("core_height") for r in rows]
    aspects = [r.get("core_aspect") for r in rows]
    if any(c is None for c in cores):
        return None
    growth = sum(1 for i in range(len(cores) - 1) if cores[i + 1] > cores[i] * 1.08)
    ratio = cores[-1] / float(cores[0])
    islands = sum(1 for r in rows if r["islands"] > 0)
    # measured on the body core, not on the silhouette: a lying character is short
    # and wide (core aspect >= 1.4, height at most 65 % of the standing frame)
    down = ratio <= 0.65 and aspects[-1] >= 1.4
    score = (-2.0 * abs(ratio - 0.45) - 1.0 * max(0.0, 1.4 - aspects[-1])
             - 0.6 * growth - 0.3 * islands
             - (0.5 if min(r["dominant"] for r in rows) < 0.90 else 0.0))
    return {"score": round(score, 4), "core_heights": cores, "core_aspects": aspects,
            "core_height_ratio": round(ratio, 3), "frames_that_grow": growth,
            "island_frames": islands, "body_on_ground": bool(down),
            "passes": growth == 0 and down and islands <= 1}


def select_unit_cycle(unit, cycle, defaults, state, out_root):
    runs = runs_for(unit, cycle, defaults, state)
    if not runs:
        return None
    frames = max(n for _, _, n in runs)
    cands = []
    for name, d, n in runs:
        for i in range(min(n, frames)):
            png = os.path.join(d, f"{defaults['actions'][cycle]}_right_{i}.png")
            if not os.path.isfile(png):
                continue
            m = measure(png)
            if m is None:
                continue
            cands.append({**m, "frame": i, "run": name})
    if cycle == "death":
        runs_eval = []
        for name, d, n in runs:
            files = [os.path.join(d, f"{defaults['actions'][cycle]}_right_{i}.png") for i in range(n)]
            sc = death_cycle_score([f for f in files if os.path.isfile(f)], defaults)
            if sc:
                runs_eval.append({"run": name, "dir": d, **sc})
        runs_eval.sort(key=lambda r: (not r["passes"], -r["score"]))
        best = runs_eval[0]
        out = os.path.join(out_root, unit, cycle)
        os.makedirs(out, exist_ok=True)
        files = [os.path.join(best["dir"], f"{defaults['actions'][cycle]}_right_{i}.png")
                 for i in range(len(best["core_heights"]))]
        for i, f in enumerate(files):
            shutil.copy(f, os.path.join(out, f"{defaults['actions'][cycle]}_right_{i}.png"))
        report = {
            "unit": unit, "cycle": cycle, "action": defaults["actions"][cycle],
            "selection": "whole cycle per seed run (a death is a sequence, not a set of frames)",
            "runs": runs_eval, "chosen_run": best["run"], "frames_selected": len(files),
            "frames_expected": frames, "frames_missing": [],
            "candidates_evaluated": sum(len(r["core_heights"]) for r in runs_eval),
            "candidates_rejected": sum(len(r["core_heights"]) for r in runs_eval) - len(files),
            "rejection_rate": round((sum(len(r["core_heights"]) for r in runs_eval) - len(files))
                                    / max(1, sum(len(r["core_heights"]) for r in runs_eval)), 4),
            "gates": GATES, "out": os.path.relpath(out, ROOT),
        }
        json.dump(report, open(os.path.join(ROOT, "reports", f"_p03_select_{unit}_{cycle}.json"),
                               "w", encoding="utf-8"), indent=1)
        return report

    chosen, rejections, per_frame, med = evaluate(cands, frames)
    missing = [i for i in range(frames) if i not in chosen]
    out = os.path.join(out_root, unit, cycle)
    os.makedirs(out, exist_ok=True)
    for i, c in sorted(chosen.items()):
        shutil.copy(c["file"], os.path.join(out, f"{defaults['actions'][cycle]}_right_{i}.png"))
    report = {
        "unit": unit, "cycle": cycle, "action": defaults["actions"][cycle],
        "runs": [{"name": n, "frames": k} for n, _, k in runs],
        "frames_expected": frames, "frames_selected": len(chosen), "frames_missing": missing,
        "candidates_evaluated": len(cands), "candidates_rejected": len(rejections),
        "rejection_rate": round(len(rejections) / len(cands), 4) if cands else None,
        "cycle_medians": {k: round(v, 4) for k, v in med.items()},
        "gates": GATES, "per_frame": {str(k): v for k, v in per_frame.items()},
        "rejections": rejections, "out": os.path.relpath(out, ROOT),
    }
    json.dump(report, open(os.path.join(ROOT, "reports", f"_p03_select_{unit}_{cycle}.json"),
                           "w", encoding="utf-8"), indent=1)
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--unit", default=None)
    ap.add_argument("--cycle", default=None)
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()

    defaults = json.load(open(DEFAULTS, encoding="utf-8"))
    state = json.load(open(STATE, encoding="utf-8"))
    out_root = os.path.join(ROOT, defaults["paths"]["selected"])

    units = [a.unit] if a.unit else sorted(os.listdir(os.path.join(ROOT, defaults["paths"]["cycles"])))
    cycles = [a.cycle] if a.cycle else defaults["cycle_order"]
    summary = []
    for unit in units:
        for cycle in cycles:
            rep = select_unit_cycle(unit, cycle, defaults, state, out_root)
            if not rep:
                print(f"{unit}/{cycle}: no generated runs")
                continue
            summary.append(rep)
            print(f"{unit:20s} {cycle:7s} {rep['frames_selected']}/{rep['frames_expected']} frames, "
                  f"{rep['candidates_rejected']}/{rep['candidates_evaluated']} candidates rejected, "
                  f"missing {rep['frames_missing']}")
    out = os.path.join(ROOT, "reports", "_p03_select_all.json")
    merged = {}
    if os.path.isfile(out):  # keep earlier runs: the cost report needs every unit
        for rep in json.load(open(out, encoding="utf-8")):
            merged[(rep["unit"], rep["cycle"])] = rep
    for rep in summary:
        merged[(rep["unit"], rep["cycle"])] = rep
    json.dump([merged[k] for k in sorted(merged)], open(out, "w", encoding="utf-8"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
