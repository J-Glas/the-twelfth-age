#!/usr/bin/env python3
"""Phase 05 environment generation - backdrops and seamless ground textures.

Runs one FLUX.2 Klein 4B take at a time against the project-local ComfyUI
(`tools/comfyui`, localhost only) and writes the raw takes into
`assets/generated/phase05/`. Nothing here touches `game/`; the game only sees
what `pipelines/phase05_prepare.py` has measured, cut and normalised.

The graph is the same one Sprite Forge uses (`tools/sprite-forge/graphs/
klein_t2i.json`) with the background-removal branch left out, because a
landscape is the subject rather than an object on a flat plate. Everything is
sequential: one GPU job at a time, and a VRAM sample per job so the run report
can state what the card actually did.

Usage:
  tools/venv/Scripts/python.exe pipelines/phase05_environment.py [--only stone]
"""
import argparse
import json
import os
import shutil
import threading
import time
import urllib.parse
import urllib.request
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GRAPH = os.path.join(ROOT, "tools", "sprite-forge", "graphs", "klein_t2i.json")
JOBS = os.path.join(ROOT, "pipelines", "phase05_environment.json")
OUT = os.path.join(ROOT, "assets", "generated", "phase05")
REPORT = os.path.join(ROOT, "reports", "_p05_environment.json")
COMFY = "http://127.0.0.1:8188"


def get(path, timeout=30):
    with urllib.request.urlopen(f"{COMFY}{path}", timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def post(path, body, timeout=60):
    req = urllib.request.Request(
        f"{COMFY}{path}", data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build(prompt, width, height, seed, steps, cfg, prefix):
    graph = json.load(open(GRAPH, encoding="utf-8-sig"))
    # Drop the cutout branch: a backdrop has no flat plate to cut against.
    for node in ("21", "22", "23", "24"):
        graph.pop(node, None)
    graph["5"]["inputs"]["text"] = prompt
    graph["7"]["inputs"].update({"width": width, "height": height, "batch_size": 1})
    graph["8"]["inputs"]["noise_seed"] = seed
    graph["10"]["inputs"].update({"steps": steps, "width": width, "height": height})
    graph["11"]["inputs"]["cfg"] = cfg
    graph["20"]["inputs"]["filename_prefix"] = prefix
    return graph


class Vram(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.peak = 0
        self.temp = 0.0
        self.running = True
        # Why the last sample failed, so a summary can say "no reading" instead of "0 MB".
        self.error = None

    def run(self):
        import subprocess
        while self.running:
            try:
                out = subprocess.run(
                    ["nvidia-smi", "--query-gpu=memory.used,temperature.gpu",
                     "--format=csv,noheader,nounits"],
                    capture_output=True, text=True, timeout=10,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip()
                used, temp = (int(float(x)) for x in out.split(","))
                self.peak = max(self.peak, used)
                self.temp = max(self.temp, temp)
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                # Losing one sample is not a reason to abandon the run, but a sampler that
                # was never able to read the GPU must not report a comfortable peak of 0.
                self.error = str(exc)
            time.sleep(1.0)


def run_one(graph):
    client = uuid.uuid4().hex
    body = post("/prompt", {"prompt": graph, "client_id": client})
    if "prompt_id" not in body:
        raise RuntimeError("ComfyUI rejected the graph: " + json.dumps(body)[:800])
    prompt_id = body["prompt_id"]
    started = time.time()
    while time.time() - started < 900:
        hist = get(f"/history/{prompt_id}")
        entry = hist.get(prompt_id)
        if entry:
            status = entry.get("status", {})
            if status.get("status_str") == "error":
                raise RuntimeError("generation failed: " + json.dumps(status)[:800])
            if status.get("completed"):
                images = []
                for node_out in entry.get("outputs", {}).values():
                    for image in node_out.get("images", []):
                        images.append(image)
                return images, time.time() - started
        time.sleep(1.0)
    raise RuntimeError("timed out waiting for ComfyUI")


def fetch(image, dest):
    tmp = dest + ".part"
    query = (f"filename={urllib.parse.quote(image['filename'])}"
             f"&subfolder={urllib.parse.quote(image.get('subfolder') or '')}"
             f"&type={image.get('type') or 'output'}")
    with urllib.request.urlopen(f"{COMFY}/view?{query}", timeout=120) as resp, \
            open(tmp, "wb") as fh:
        shutil.copyfileobj(resp, fh)
    os.replace(tmp, dest)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default=None, help="one era id")
    parser.add_argument("--kind", choices=["backdrops", "ground_textures", "keyart"], default=None)
    args = parser.parse_args()

    spec = json.load(open(JOBS, encoding="utf-8-sig"))
    style = spec["style"] + ", " + spec["negative_free"]
    os.makedirs(os.path.join(OUT, "backdrops"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "ground"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "keyart"), exist_ok=True)

    plan = []
    for job in spec["backdrops"]:
        plan.append({"kind": "backdrops", "dir": "backdrops", "era": job["era"],
                     "seed": job["seed"], "width": spec["width"], "height": spec["height"],
                     "prompt": job["prompt"] + ", " + style})
    for job in spec["ground_textures"]:
        plan.append({"kind": "ground_textures", "dir": "ground", "era": job["era"],
                     "seed": job["seed"], "width": spec["tile_width"], "height": spec["tile_height"],
                     "prompt": job["prompt"] + ", " + style})

    for job in spec.get("keyart") or []:
        plan.append({"kind": "keyart", "dir": "keyart", "era": job["era"],
                     "seed": job["seed"], "width": spec["keyart_width"],
                     "height": spec["keyart_height"],
                     "prompt": job["prompt"] + ", " + style})
    if args.kind:
        plan = [p for p in plan if p["kind"] == args.kind]
    if args.only:
        plan = [p for p in plan if p["era"] == args.only]

    rows = []
    for item in plan:
        dest = os.path.join(OUT, item["dir"], f"{item['era']}_001.png")
        if os.path.isfile(dest) and not os.environ.get("AE_REGEN"):
            print(f"{item['dir']}/{item['era']}: exists, skipped (set AE_REGEN=1 to redo)")
            continue
        prefix = f"phase05/{item['dir']}_{item['era']}"
        graph = build(item["prompt"], item["width"], item["height"], item["seed"],
                      4, 1.0, prefix)
        sample = Vram()
        sample.start()
        print(f"{item['dir']}/{item['era']}: generating {item['width']}x{item['height']} ...", flush=True)
        images, seconds = run_one(graph)
        sample.running = False
        fetch(images[0], dest)
        rows.append({**item, "file": os.path.relpath(dest, ROOT), "seconds": round(seconds, 1),
                     "vram_peak_mb": sample.peak, "gpu_temp_c": sample.temp})
        print(f"  -> {dest}  {seconds:.1f}s  vram peak {sample.peak} MB  {sample.temp} C", flush=True)

    if rows:
        previous = []
        if os.path.isfile(REPORT):
            previous = json.load(open(REPORT, encoding="utf-8-sig")).get("takes", [])
        merged = {row["file"]: row for row in previous}
        for row in rows:
            merged[row["file"]] = row
        json.dump({"note": "raw takes only; the game never loads these",
                   "comfyui_graph": os.path.relpath(GRAPH, ROOT),
                   "takes": list(merged.values())},
                  open(REPORT, "w", encoding="utf-8"), indent=1)
        print(f"manifest: {REPORT} ({len(merged)} takes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


