#!/usr/bin/env python3
"""Phase 03 production driver - declarative, resumable, sequential, local only.

One unit = one JSON file in units/specs. Everything shared (view wording, model
parameters, seed counts, action names) lives in pipelines/phase03_defaults.json,
every cycle pose list lives in units/templates/cycles.json. This script only
expands that declaration into Sprite Forge CLI calls and records what happened.

Properties the production rules ask for:

  * resumable       - state in reports/_p03_state.json, one entry per job; a job
                      whose output exists and whose parameters hash matches is
                      skipped unless --force
  * isolated        - a failed job is recorded and the queue continues; a failed
                      unit only blocks its own remaining cycles
  * selective       - --only unit, --only unit/cycle, --only unit/ref
  * reproducible    - nothing random: seeds, prompts and parameters are all in
                      the spec/defaults, so the same declaration regenerates the
                      same output
  * sequential      - one GPU job at a time, VRAM sampled per job

Usage:
  tools/venv/Scripts/python.exe scripts/phase03_produce.py [--only SEL ...] [--stage ref|cycles|all]
      [--dry-run] [--force] [--list]
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from phase02_generate import build_argv, VramSampler  # noqa: E402

SPECS = os.path.join(ROOT, "units", "specs")
TEMPLATES = os.path.join(ROOT, "units", "templates", "cycles.json")
BEARDS = os.path.join(ROOT, "units", "templates", "beards.json")
DEFAULTS = os.path.join(ROOT, "pipelines", "phase03_defaults.json")
STATE = os.path.join(ROOT, "reports", "_p03_state.json")


# --------------------------------------------------------------------------- declaration


def load_defaults():
    return json.load(open(DEFAULTS, encoding="utf-8"))


def load_templates():
    return json.load(open(TEMPLATES, encoding="utf-8"))["cycles"]


def load_beards():
    return json.load(open(BEARDS, encoding="utf-8"))["eras"]


def load_specs(only=None, specs_dir=None):
    specs = []
    directory = specs_dir or SPECS
    for fn in sorted(os.listdir(directory)):
        if not fn.endswith(".json"):
            continue
        spec = json.load(open(os.path.join(directory, fn), encoding="utf-8"))
        specs.append(spec)
    if only:
        wanted = {s.split("/")[0] for s in only}
        specs = [s for s in specs if s["id"] in wanted]
    return specs


def fill(text, tokens):
    for key, value in tokens.items():
        text = text.replace("{" + key + "}", value)
    return " ".join(text.split())


def cycle_poses(spec, cycle, templates, defaults):
    """Explicit poses in the spec win over the shared template."""
    entry = spec["cycles"][cycle]
    poses = entry.get("poses")
    if not poses:
        tpl = templates[entry["template"]]
        poses = tpl["poses"]
    tokens = dict(spec["tokens"])
    poses = [fill(p, tokens) for p in poses]
    return poses


def cycle_hold(spec, cycle, templates, defaults):
    """The weapon-hold sentence that is repeated in every frame of a cycle.

    This is the part that stopped the weapon from changing shape, size and
    orientation between frames: the pose text says what the body does, the hold
    text says what the weapon does not.
    """
    entry = spec["cycles"][cycle]
    template = templates.get(entry.get("template"))
    text = (template or {}).get("hold") or defaults["hold_fallback"]
    return fill(text, spec["tokens"])


def offhand_clause(tokens):
    """A second piece of equipment is only restated when the unit actually has one.

    Measured on medieval_armored: the kite shield on the far arm appeared in three
    of eight walk frames, because nothing in the prompt mentioned it. The main
    weapon gets the hold sentence; the offhand gets this.
    """
    off = (tokens.get("offhand") or "").strip()
    if not off:
        return ""
    return f"{off} stays on the far arm in every frame, the same size and the same shape"


def beard_entry(spec, beards):
    """The era's beard declaration, or None when the unit does not wear one."""
    if not spec.get("beard"):
        return None
    entry = beards.get(spec.get("era"))
    if entry is None:
        raise SystemExit(f"{spec['id']}: beard requested but era {spec.get('era')!r} has no beard entry")
    return entry


def beard_clause(spec, beards, part="beard"):
    """Restate the era-scaled beard wherever it can drift.

    Same reason the offhand clause exists: a piece of the character that no prompt
    mentions does not survive an edit. The beard goes into the reference drawing
    (`part="beard"`) and, separately, into every frame instruction (`part="hold"`),
    because a beard that is only in the reference is re-invented per frame.
    """
    entry = beard_entry(spec, beards)
    if entry is None:
        return ""
    if part == "hold":
        return entry["hold"]
    return f"the profile face is visible and carries {entry['beard']}"


def ref_prompt(spec, beards):
    """Character description plus the era-scaled beard, if the unit has one."""
    clause = beard_clause(spec, beards)
    return ", ".join(x for x in (spec["character_prompt"], clause) if x)


def cycle_frames(spec, cycle, templates):
    entry = spec["cycles"][cycle]
    poses = entry.get("poses")
    if poses:
        return len(poses)
    return templates[entry["template"]]["frames"]


def jobs_for_unit(spec, defaults, templates, chosen_ref, beards, stages=("ref", "cycles")):
    """Expand one spec into the ordered list of Sprite Forge jobs."""
    spec_id = spec["id"]
    tokens = spec["tokens"]
    out_ref = os.path.join(ROOT, defaults["paths"]["characters"])
    out_cycles = os.path.join(ROOT, defaults["paths"]["cycles"], spec_id)
    jobs = []

    if "ref" in stages:
        for i in range(defaults["seeds"]["ref"]):
            jobs.append({
                "name": f"{spec_id}_{chr(ord('a') + i)}",
                "stage": "ref",
                "unit": spec_id,
                "cycle": None,
                "profile": "character",
                "preset": "standard",
                "seed": spec["seed"] + i,
                "style_preset": spec.get("style_preset") or defaults["style_preset"],
                "prompt": ref_prompt(spec, beards),
                "view": defaults["view"],
                "params": dict(defaults["character_params"]),
                "out": out_ref,
            })

    if "cycles" in stages:
        for cycle in defaults["cycle_order"]:
            poses = cycle_poses(spec, cycle, templates, defaults)
            frames = cycle_frames(spec, cycle, templates)
            nseeds = spec["cycles"][cycle].get("seeds") or defaults["seeds"].get(cycle, 1)
            prompt = ", ".join(x for x in (
                fill(spec["keep_clause"], tokens),
                offhand_clause(tokens),
                beard_clause(spec, beards, part="hold"),
                cycle_hold(spec, cycle, templates, defaults),
                defaults["keep_suffix"],
            ) if x)
            for k in range(nseeds):
                jobs.append({
                    "name": f"{spec_id}_{cycle}_s{k}",
                    "stage": "cycles",
                    "unit": spec_id,
                    "cycle": cycle,
                    "profile": "animation",
                    "preset": "standard",
                    "seed": spec["seed"] + 10 + k,
                    "prompt": prompt,
                    "character": chosen_ref,
                    "params": dict(defaults["animation_params"], action=defaults["actions"][cycle]),
                    "frames": frames,
                    "poses": poses,
                    "out": out_cycles,
                })
    return jobs


def job_outputs(job):
    """Paths whose existence means the job is done."""
    if job["profile"] == "character":
        return [os.path.join(job["out"], job["name"] + ".png")]
    d = os.path.join(job["out"], job["name"])
    return [d] if os.path.isdir(d) else []


def save_state(state):
    """Atomic write: a reader (the selector, the QA) must never see a half-written file."""
    tmp = STATE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=1, default=str)
    os.replace(tmp, STATE)


def params_hash(job, defaults):
    payload = {k: job[k] for k in ("profile", "preset", "seed", "style_preset", "prompt", "params",
                                   "frames", "poses", "character", "view") if job.get(k) is not None}
    payload["defaults"] = hashlib.sha256(
        json.dumps(defaults, sort_keys=True).encode()).hexdigest()[:16]
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


# --------------------------------------------------------------------------- reference selection


def reference_score(png):
    """Deterministic reference quality score: one body, sensible framing, ink outline present."""
    a = np.asarray(Image.open(png).convert("RGBA"), np.uint8)
    mask = a[..., 3] > 127
    if not mask.any():
        return -99.0, {"reason": "empty"}
    h, w = mask.shape
    coverage = float(mask.mean())
    val = a[..., :3].max(axis=2)
    ink = float(((val < 80) & mask).sum() / max(1, mask.sum()))
    ys, xs = np.nonzero(mask)
    bbox_fill = float(mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1].mean())
    touch = float((xs.min() < 2) or (ys.min() < 2) or (xs.max() > w - 3) or (ys.max() > h - 3))
    from scipy import ndimage
    lab, n = ndimage.label(mask)
    if n:
        sizes = ndimage.sum(mask, lab, range(1, n + 1))
        dominant = float(sizes.max() / mask.sum())
    else:
        dominant = 0.0
    score = (1.6 * dominant
             - 2.0 * abs(coverage - 0.34)
             - 1.5 * max(0.0, 0.012 - ink)
             - 0.8 * max(0.0, ink - 0.16)
             - 1.2 * max(0.0, 0.45 - bbox_fill)
             - 3.0 * touch)
    return round(score, 3), {"coverage": round(coverage, 3), "ink_fraction": round(ink, 3),
                             "bbox_fill": round(bbox_fill, 3), "dominant_component": round(dominant, 3),
                             "touches_edge": bool(touch), "components": int(n)}


def choose_reference(unit, defaults, state, pin=None):
    """Pick the reference drawing. A spec may pin one candidate by name.

    The automatic score measures framing and ink, not the art direction's facing
    rule ("only one eye visible"): a head turned towards the camera can score
    higher than a true profile. When that happens the spec pins the candidate
    (`"reference": "a"`), so the choice is reproducible data rather than a manual
    step repeated on every run.
    """
    candidates = []
    for i in range(defaults["seeds"]["ref"]):
        name = f"{unit}_{chr(ord('a') + i)}"
        png = os.path.join(ROOT, defaults["paths"]["characters"], name + ".png")
        if os.path.isfile(png):
            score, detail = reference_score(png)
            candidates.append({"name": name, "file": os.path.relpath(png, ROOT),
                               "score": score, **detail})
    if not candidates:
        return None
    candidates.sort(key=lambda c: (-c["score"], c["name"]))
    chosen = candidates[0]["name"]
    record = {"candidates": candidates, "chosen": chosen}
    if pin and any(c["name"] == pin for c in candidates):
        record.update({"chosen": pin, "pinned": True,
                       "automatic_choice": chosen,
                       "why": "pinned in the unit spec: the automatic score does not measure the "
                              "one-eye side-elevation rule, and this is the profile drawing"})
        chosen = pin
    state.setdefault("references", {})[unit] = record
    return chosen


# --------------------------------------------------------------------------- execution


def run_job(job, defaults, regen=False):
    argv = build_argv(job, {"style_preset": job.get("style_preset"), "out": job["out"]})
    if regen:
        argv.append("--force")  # bypass Sprite Forge's own settings_key cache too
    sampler = VramSampler()
    sampler.start()
    t0 = time.time()
    p = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True)
    gpu = sampler.stop()
    wall = round(time.time() - t0, 1)
    try:
        body = json.loads(p.stdout)
    except ValueError:
        body = {"status": "error", "raw_stdout": p.stdout[-4000:], "raw_stderr": p.stderr[-4000:]}
    return {"exit": p.returncode, "wall_s": wall, "gpu": gpu,
            "status": body.get("status"), "problems": body.get("problems") or [],
            "file": body.get("file"), "timings": body.get("timings"), "seed": body.get("seed"),
            "cached": body.get("cached", False), "argv": " ".join(argv[3:]),
            "limited_by_vram": body.get("limited_by_vram"),
            "raw_tail": None if p.returncode in (0, 2) else (p.stderr or p.stdout)[-1500:]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--stage", choices=["ref", "cycles", "all"], default="all")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true",
                    help="ignore the driver's state cache")
    ap.add_argument("--regen", action="store_true",
                    help="also bypass Sprite Forge's own manifest cache (implies --force)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--specs-dir", default=None, help="unit spec directory (default units/specs)")
    a = ap.parse_args()

    defaults = load_defaults()
    templates = load_templates()
    beards = load_beards()
    stages = ("ref", "cycles") if a.stage == "all" else (a.stage,)
    only_cycles = {s.split("/")[1] for s in (a.only or []) if "/" in s}

    state = {"jobs": {}, "units": {}, "references": {}, "defaults_hash":
             hashlib.sha256(open(DEFAULTS, "rb").read()).hexdigest()[:16]}
    if os.path.isfile(STATE):
        old = json.load(open(STATE, encoding="utf-8"))
        if old.get("defaults_hash") == state["defaults_hash"]:
            state = old
        else:
            print("defaults changed - starting a fresh state file (old one kept as .bak)")
            shutil.copy(STATE, STATE + ".bak")
            state["history"] = old.get("jobs", {})

    specs = load_specs(a.only, a.specs_dir)
    for spec in specs:
        letter = spec.get("reference")
        pin = f"{spec['id']}_{letter}"
        if letter and os.path.isfile(os.path.join(ROOT, defaults["paths"]["characters"], pin + ".png")):
            choose_reference(spec["id"], defaults, state, pin=pin)
    queue = []
    for spec in specs:
        chosen = state.get("references", {}).get(spec["id"], {}).get("chosen")
        jobs = jobs_for_unit(spec, defaults, templates, chosen or f"{spec['id']}_a", beards, stages)
        for job in jobs:
            if only_cycles and job.get("cycle") and job["cycle"] not in only_cycles:
                continue
            queue.append(job)

    if a.list:
        for job in queue:
            print(f"{job['unit']:20s} {str(job['cycle']):7s} {job['name']:28s} seed={job['seed']}")
        print(f"{len(queue)} jobs")
        return 0

    print(f"{len(queue)} jobs, {len(specs)} unit(s), stage={a.stage}")
    failures = []
    started = time.time()
    for idx, job in enumerate(queue, 1):
        state["jobs"].setdefault(job["name"], {})
        rec = state["jobs"][job["name"]]
        h = params_hash(job, defaults)
        if not (a.force or a.regen) and rec.get("params_hash") == h and rec.get("exit") in (0, 2) and job_outputs(job):
            print(f"[{idx}/{len(queue)}] {job['name']}: cached")
            continue
        if a.dry_run:
            print(f"[{idx}/{len(queue)}] {job['name']}: would run")
            continue
        print(f"[{idx}/{len(queue)}] {job['name']} ...", flush=True)
        res = run_job(job, defaults, regen=a.regen)
        res["params_hash"] = h
        res["unit"] = job["unit"]
        res["cycle"] = job["cycle"]
        state["jobs"][job["name"]] = res
        ok = res["exit"] in (0, 2)
        print(f"    {'ok' if ok else 'FAILED'} {res['status']} {res['wall_s']}s "
              f"vram={res['gpu'].get('peak_vram_mb')}MB problems={len(res['problems'])}", flush=True)
        if not ok:
            failures.append(job["name"])
            print("    " + (res["raw_tail"] or "")[-600:])
        if job["stage"] == "ref" and ok:
            unit = job["unit"]
            have = [f"{unit}_{chr(ord('a') + i)}" for i in range(defaults["seeds"]["ref"])]
            if all(os.path.isfile(os.path.join(ROOT, defaults["paths"]["characters"], n + ".png")) for n in have):
                choose_reference(unit, defaults, state)
        save_state(state)

    choose_reference_state = state.get("references", {})
    save_state(state)

    print(f"\ndone in {round(time.time() - started, 1)}s, {len(failures)} failure(s)")
    for unit, info in choose_reference_state.items():
        print(f"  {unit}: reference {info['chosen']} "
              f"(scores {[c['score'] for c in info['candidates']]})")
    if failures:
        print("failed jobs: " + ", ".join(failures))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
