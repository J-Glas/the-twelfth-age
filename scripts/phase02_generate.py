#!/usr/bin/env python3
"""Phase 02 generation driver - reproducible, sequential, local only.

Reads a phase-02 job list (pipelines/phase02_*.json), resolves the shared
character description + view into per-job parameters and runs Sprite Forge's
CLI once per job, strictly sequentially (one GPU job at a time).

Every run's full JSON manifest is written to reports/_phase02_<stage>.json so
model, seed, prompt, LoRA state, timings and VRAM samples stay reproducible.

Usage:
  tools/venv/Scripts/python.exe scripts/phase02_generate.py <joblist.json> [--stage NAME] [--only NAME ...]

Job list schema:
  {
    "character_description": "...",     # optional shared prompt prefix
    "view": "...",                      # optional shared view wording
    "style": "...",                     # optional per-file style override
    "jobs": [ {"name","profile","preset","seed","style_preset",
               "prompt"?,"params"?,"character"?, "poses"? } ]
  }
"""
import argparse
import json
import os
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = os.path.join(ROOT, "tools", "venv", "Scripts", "python.exe")
FORGE = os.path.join(ROOT, "tools", "sprite-forge", "forge.py")


def build_argv(job, spec):
    name = job["name"]
    profile = job.get("profile", "sprite")
    prompt = job.get("prompt") or spec.get("character_description", "")
    view = job.get("view") or spec.get("view")

    params = dict(spec.get("base_params") or {})
    params.update(job.get("params") or {})
    if view:
        params.setdefault("view", view)

    if profile == "character":
        argv = [PY, FORGE, "character", name, prompt]
    else:
        argv = [PY, FORGE, "sprite", name, prompt or "", "-p", profile]

    if job.get("preset"):
        argv += ["--preset", job["preset"]]
    if job.get("style_preset"):
        argv += ["--style-preset", job["style_preset"]]
    elif spec.get("style_preset"):
        argv += ["--style-preset", spec["style_preset"]]
    if job.get("seed") is not None:
        argv += ["--seed", str(job["seed"])]
    if job.get("character"):
        argv += ["--character", job["character"]]
    if job.get("character_description"):
        argv += ["--character-description", job["character_description"]]
    if job.get("out") or spec.get("out"):
        argv += ["--out", job.get("out") or spec["out"]]
    if job.get("frames"):
        params["frames"] = job["frames"]
    if job.get("poses"):
        params["poses"] = job["poses"]
    for k, v in params.items():
        argv += ["--set", f"{k}={json.dumps(v)}"]
    argv += ["--project", ROOT]
    return argv


class VramSampler(threading.Thread):
    """Samples nvidia-smi memory.used while a generation runs (one GPU job at a time)."""

    def __init__(self, interval=0.5):
        super().__init__(daemon=True)
        self.interval = interval
        self.samples = []
        self.stop_flag = threading.Event()
        # Why the last sample failed; a run with no reading is not a run that used no VRAM.
        self.error = None

    def run(self):
        while not self.stop_flag.is_set():
            try:
                out = subprocess.run(
                    ["nvidia-smi", "--query-gpu=memory.used,power.draw", "--format=csv,noheader,nounits"],
                    capture_output=True, text=True, timeout=10)
                line = out.stdout.strip().splitlines()[0]
                mem, _, power = line.partition(",")
                self.samples.append((int(mem), float(power)))
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                self.error = str(exc)
            self.stop_flag.wait(self.interval)

    def stop(self):
        self.stop_flag.set()
        self.join(timeout=15)
        if not self.samples:
            return {}
        mems = [s[0] for s in self.samples]
        pows = [s[1] for s in self.samples if s[1]]
        return {"peak_vram_mb": max(mems), "median_vram_mb": int(sorted(mems)[len(mems) // 2]),
                "peak_power_w": round(max(pows), 1) if pows else None, "samples": len(self.samples)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("joblist")
    ap.add_argument("--stage", default=None)
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    spec = json.load(open(a.joblist, encoding="utf-8"))
    stage = a.stage or os.path.splitext(os.path.basename(a.joblist))[0]
    results = []
    for job in spec["jobs"]:
        if a.only and job["name"] not in a.only:
            continue
        argv = build_argv(job, spec)
        print(f"\n=== {job['name']} ===")
        print(" ".join(argv[3:]))
        if a.dry_run:
            continue
        sampler = VramSampler()
        sampler.start()
        started = time.time()
        p = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True)
        vram = sampler.stop()
        try:
            body = json.loads(p.stdout)
        except ValueError:
            body = {"status": "error", "raw_stdout": p.stdout[-4000:], "raw_stderr": p.stderr[-4000:]}
        results.append({"name": job["name"], "exit": p.returncode, "wall_s": round(time.time() - started, 1),
                        "gpu": vram, **body})
        print(json.dumps({k: body.get(k) for k in ("status", "file", "problems", "timings", "seed")}, indent=1))
        if p.returncode not in (0, 2):
            print(p.stderr[-2000:])

    os.makedirs(os.path.join(ROOT, "reports"), exist_ok=True)
    out = os.path.join(ROOT, "reports", f"_phase02_{stage}.json")
    json.dump(results, open(out, "w", encoding="utf-8"), indent=1, default=str)
    print(f"\nmanifest: {out}")
    return 0 if all(r.get("exit") in (0, 2) for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
