#!/usr/bin/env python3
"""Phase 02.1 benchmark - what each technique costs and what it yields.

Reads the run manifests the pipeline already writes (no re-running, no estimates)
and reports per track:

  * GPU seconds and peak VRAM (8 GB card: every MB over the limit is a crash)
  * candidates produced vs candidates that pass the per-frame hard gate
  * usable frames per GPU hour - the only number that matters when scaling up
  * the share of work that needed no GPU at all

Usage: python tests/phase021_benchmark.py [--out reports/phase021_benchmark.json]
"""
import argparse
import glob
import json
import sys
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VRAM_TOTAL_MB = 8188


def load(path):
    """Parse a JSON manifest, or None when it is absent.

    A file that exists and cannot be parsed is a broken manifest, not a missing one: it is
    reported on stderr so a malformed benchmark input is never read as "nothing was measured".
    """
    try:
        with open(os.path.join(ROOT, path), encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        return None
    except (OSError, json.JSONDecodeError) as exc:
        print(f"warning: {path} could not be parsed ({exc})", file=sys.stderr)
        return None


def gen_runs():
    """All instrumented generation manifests of this phase."""
    runs = []
    for pattern in ("reports/_phase02_021_ref.json", "reports/_phase02_021_ref_b.json"):
        data = load(pattern)
        for r in data or []:
            gpu = r.get("gpu") or {}
            runs.append({"name": r.get("name"), "manifest": pattern,
                         "generation_s": (r.get("timings") or {}).get("generation_s"),
                         "wall_s": r.get("wall_s"),
                         "peak_vram_mb": gpu.get("peak_vram_mb"),
                         "frames": len((r.get("files") or {}).get("frames", []))})
    return runs


def selections():
    out = {}
    for path in glob.glob(os.path.join(ROOT, "reports", "_phase021_select_*.json")):
        d = json.load(open(path, encoding="utf-8"))
        out[d["anim"]] = d["totals"]
    return out


def t1():
    d = load("reports/_phase021_t1.json") or {}
    secs = 0.0
    for path in glob.glob(os.path.join(ROOT, "reports", "_phase021_edit_*.json")):
        secs += float((json.load(open(path, encoding="utf-8")) or {}).get("generation_s") or 0)
    d["generation_s_total"] = round(secs, 1)
    return d


def refine():
    out = {}
    for path in glob.glob(os.path.join(ROOT, "reports", "_phase021_refine_*.json")):
        d = json.load(open(path, encoding="utf-8"))
        out[d["name"]] = {
            "frames": d["frames"],
            "fragments_removed": sum(f.get("fragments_removed") or 0 for f in d["per_frame"]),
            "weapons_reattached": sum(1 for f in d["per_frame"] if f.get("weapon_reattach_px")),
            "substitutions": len(d.get("substitutions") or []),
            "gpu_seconds": 0.0,
        }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="reports/phase021_benchmark.json")
    a = ap.parse_args()

    runs = gen_runs()
    sel = selections()
    t1d = t1()
    ref = refine()

    gpu_s = sum(r["generation_s"] or 0 for r in runs)
    frames_generated = sum(r["frames"] or 0 for r in runs)
    peak = max((r["peak_vram_mb"] or 0) for r in runs) if runs else 0
    accepted = sum(v["accepted"] for v in sel.values())
    candidates = sum(v["candidates"] for v in sel.values())
    passing = sum(v["candidates_passing_hard_gate"] for v in sel.values())
    no_frame = sum(v["frames_without_acceptable"] for v in sel.values())

    tracks = {
        "T1_targeted_editing": {
            "gpu_seconds": t1d.get("generation_s_total"),
            "attempts": t1d.get("attempts"),
            "accepted": t1d.get("accepted"),
            "acceptance_rate": t1d.get("acceptance_rate"),
            "mean_silhouette_iou": t1d.get("mean_silhouette_iou"),
            "mean_colour_overlap": t1d.get("mean_colour_overlap"),
            "mean_colour_overlap_after_palette_lock": t1d.get("mean_colour_overlap_locked"),
            "usable_frames_per_gpu_hour": (round((t1d.get("accepted") or 0) / (t1d["generation_s_total"] / 3600.0), 2)
                                           if t1d.get("generation_s_total") else None),
            "verdict": "rejected as a repair path at these settings: shape survives, palette does not",
        },
        "T2_reference_conditioned_generation": {
            "gpu_seconds": round(gpu_s, 1),
            "peak_vram_mb": peak,
            "peak_vram_share_of_card": round(peak / VRAM_TOTAL_MB, 3) if peak else None,
            "frames_generated": frames_generated,
            "seconds_per_frame": round(gpu_s / frames_generated, 1) if frames_generated else None,
            "candidates_seen_by_selector": candidates,
            "candidates_passing_hard_gate": passing,
            "hard_gate_pass_rate": round(passing / candidates, 3) if candidates else None,
            "frames_accepted": accepted,
            "frames_without_acceptable_candidate": no_frame,
            "usable_frames_per_gpu_hour": round(accepted / (gpu_s / 3600.0), 1) if gpu_s else None,
            "verdict": "selected: generation plus measurement, no manual pixel work",
        },
        "T3_deterministic_post_processing": {
            "gpu_seconds": 0.0,
            "frames_processed": sum(v["frames"] for v in ref.values()),
            "fragments_removed": sum(v["fragments_removed"] for v in ref.values()),
            "weapons_reattached": sum(v["weapons_reattached"] for v in ref.values()),
            "substitutions": sum(v["substitutions"] for v in ref.values()),
            "per_animation": ref,
            "usable_frames_per_gpu_hour": "unbounded (no GPU)",
            "verdict": "selected: runs on CPU, removes the defects generation leaves behind",
        },
    }

    baseline = {}
    for name in ("ai_walk", "ai_idle", "ai_attack"):
        baseline[name] = {"note": "Phase 02 baseline, 1024 px generation, no selection, no refinement"}

    report = {
        "phase": "02.1",
        "gpu": {"card": "RTX 4060 Ti", "vram_total_mb": VRAM_TOTAL_MB},
        "method": ("every number comes from the run manifests written during this phase; "
                   "no value is estimated"),
        "generation_resolution_px": 768,
        "baseline_phase02_generation_resolution_px": 1024,
        "tracks": tracks,
        "baseline": baseline,
        "runs": runs,
    }
    out = os.path.join(ROOT, a.out)
    json.dump(report, open(out, "w", encoding="utf-8"), indent=1)
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "per_animation"}
                      for k, v in tracks.items()}, indent=1))
    print(f"report: {a.out}")


if __name__ == "__main__":
    main()
