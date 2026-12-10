"""Generate the era art through ComfyUI, from the workflow in this repository.

Two files and one command, and the whole art set is reproducible:

    pipelines/comfyui/era_art_workflow.json   the graph (API format, POST as-is)
    pipelines/comfyui/jobs_era_art.json       one record per image: prompt, seed, size
    scripts/generate_era_art.py               this driver

It starts nothing and installs nothing: it talks to a ComfyUI that is already running
(`--url`, default http://127.0.0.1:8188) and refuses to invent a workflow of its own. Each job
patches the graph's declared inputs, queues it, waits, and writes the raw frames to
`assets/generated/era_art/raw/`. Normalising them into the pack contract - regridding to the
native pixel grid, locking the era palette, integer upscaling, exact canvas and anchor - is
`scripts/compose_era_packs.py`, so generation and the contract stay separate concerns.

A job is skipped when its output already exists and its recorded settings hash matches, so a
rerun after one failed job does not redraw the other eleven. `--force` redraws anyway.

Why not `python -I main.py` when starting ComfyUI: on Python 3.11+ `-I` implies `-P`, which
drops the script directory from sys.path, so ComfyUI cannot import its own `comfy` package.
Start it with `cd tools/comfyui && venv/Scripts/python.exe main.py`.

Usage:
    tools/venv/Scripts/python.exe scripts/generate_era_art.py [--url URL] [--only NAME ...]
                                                              [--force] [--dry-run]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / "pipelines" / "comfyui" / "era_art_workflow.json"
JOBS = ROOT / "pipelines" / "comfyui" / "jobs_era_art.json"
OUT = ROOT / "assets" / "generated" / "era_art" / "raw"
RECORD = OUT / "_generated.json"


def http(url: str, payload: dict | None = None, timeout: int = 30) -> dict:
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_bytes(url: str, timeout: int = 60) -> bytes:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return response.read()


def server_up(url: str) -> bool:
    try:
        http(url + "/system_stats", timeout=5)
        return True
    except Exception:
        return False


def settings_hash(job: dict) -> str:
    """Everything that changes the picture, and nothing that does not."""
    keys = ("prompt", "width", "height", "seed")
    text = json.dumps({key: job.get(key) for key in keys}, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def graph_for(job: dict, workflow: dict) -> dict:
    """The workflow with this job's inputs patched in.

    The node ids are read from the workflow's own `_inputs` map, so a changed graph does not
    silently produce art from stale wiring: if a node moves, the map moves with it.
    """
    graph = {key: value for key, value in workflow.items() if not key.startswith("_")}
    inputs = workflow["_inputs"]

    def patch(spec: str, value) -> None:
        # A spec is `node.field` and nothing else. This check exists because the first version
        # of the map wrote the explanation into the value ("5.text - the subject and ..."), the
        # split produced a key nobody reads, and a whole plate was generated from an empty
        # prompt: the model drew a photograph and the driver reported success.
        node_id, dot, field = spec.partition(".")
        if not dot or not node_id.isdigit() or not field.isidentifier():
            raise SystemExit(f"workflow _inputs has a malformed spec: {spec!r}")
        if node_id not in graph:
            raise SystemExit(f"workflow _inputs names node {node_id}, which is not in the graph")
        graph[node_id]["inputs"][field] = value

    if not job.get("cutout"):
        # No background removal for a plate or a tile: there is no subject to cut out, and
        # BiRefNet on a full landscape would eat the sky.
        for node in ("21", "22", "24", "25"):
            graph.pop(node, None)
    patch(inputs["prompt"], job["prompt"])
    patch(inputs["width"], int(job["width"]))
    patch(inputs["height"], int(job["height"]))
    patch(inputs["seed"], int(job["seed"]))
    patch(inputs["scheduler_width"], int(job["width"]))
    patch(inputs["scheduler_height"], int(job["height"]))
    return graph


def run_job(url: str, job: dict, workflow: dict, force: bool, records: dict) -> dict:
    name = job["name"]
    digest = settings_hash(job)
    target = OUT / f"{name}.png"
    if not force and target.is_file() and records.get(name, {}).get("settings") == digest:
        return {"name": name, "status": "cached", "file": str(target),
                "settings": digest}

    if not server_up(url):
        return {"name": name, "status": "error",
                "error": "ComfyUI is not answering; start it (see the module docstring)"}

    graph = graph_for(job, workflow)
    before = set()
    try:
        history = http(url + "/history?max_items=1", timeout=15)
        before = set(history.keys())
    except Exception:
        pass

    started = time.time()
    queued = http(url + "/prompt", {"prompt": graph, "client_id": "age-evolution"})
    prompt_id = queued.get("prompt_id", "")
    if not prompt_id:
        return {"name": name, "status": "error", "error": f"queue refused: {queued}"}

    images: list[dict] = []
    deadline = time.time() + 900
    while time.time() < deadline:
        time.sleep(2)
        entry = http(url + f"/history/{prompt_id}", timeout=20)
        record = entry.get(prompt_id)
        if record is None:
            continue
        status = record.get("status", {})
        outputs = record.get("outputs", {})
        for node in outputs.values():
            images.extend(node.get("images", []))
        if status.get("completed") or images:
            break
        if status.get("status_str") == "error":
            return {"name": name, "status": "error",
                    "error": json.dumps(status.get("messages", ""))[:400]}

    if not images:
        return {"name": name, "status": "error", "error": "no image came back before timeout"}

    OUT.mkdir(parents=True, exist_ok=True)

    def download(prefix: str, destination: Path) -> bool:
        match = next((image for image in images
                      if str(image.get("filename", "")).startswith(prefix)), None)
        if match is None:
            return False
        query = urllib.parse.urlencode({
            "filename": match["filename"],
            "subfolder": match.get("subfolder", ""),
            "type": match.get("type", "output"),
        })
        destination.write_bytes(fetch_bytes(url + "/view?" + query))
        return True

    # The frame always; the subject mask as well when the job asked for a cut-out, because the
    # mask is applied by the composer rather than by a node whose output order had to be
    # guessed (see the workflow's _what_this_workflow_does_not_do).
    if not download("raw", target):
        return {"name": name, "status": "error", "error": "the frame did not come back"}
    mask_note = ""
    if job.get("cutout"):
        mask = OUT / f"{name}_mask.png"
        if not download("mask", mask):
            mask_note = " (no mask came back; the composer will cut the background itself)"
    return {
        "name": name,
        "status": "generated",
        "file": str(target),
        "settings": digest,
        "seconds": round(time.time() - started, 1),
        "seed": int(job["seed"]),
        "size": [int(job["width"]), int(job["height"])],
        "mask": (str(OUT / f"{name}_mask.png") + mask_note) if job.get("cutout") else "",
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8188")
    parser.add_argument("--only", nargs="*", default=None, help="job names to run")
    parser.add_argument("--force", action="store_true", help="redraw cached jobs")
    parser.add_argument("--dry-run", action="store_true", help="list the jobs and stop")
    args = parser.parse_args(argv)

    workflow = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    jobs = json.loads(JOBS.read_text(encoding="utf-8"))["jobs"]
    if args.only:
        jobs = [job for job in jobs if job["name"] in set(args.only)]

    records = {}
    if RECORD.is_file():
        records = json.loads(RECORD.read_text(encoding="utf-8"))
    records = {key: value for key, value in records.items() if key != "_about"}

    if args.dry_run:
        for job in jobs:
            print(f"{job['name']:26s} {job['width']}x{job['height']} seed {job['seed']} "
                  f"{'cutout' if job.get('cutout') else 'full frame'}")
        return 0

    results = []
    for job in jobs:
        result = run_job(args.url, job, workflow, args.force, records)
        results.append(result)
        if result["status"] != "error":
            records[job["name"]] = {key: result[key] for key in
                                    ("status", "file", "settings") if key in result}
        print(json.dumps(result), flush=True)
        if result["status"] == "error":
            break

    OUT.mkdir(parents=True, exist_ok=True)
    RECORD.write_text(json.dumps(records, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    failed = [r for r in results if r["status"] == "error"]
    print(json.dumps({"suite": "era_art_generate", "jobs": len(results),
                      "failed": len(failed), "status": "PASS" if not failed else "FAIL"}))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
