#!/usr/bin/env python3
"""Phase 02.1 track T1 benchmark - is targeted single-frame editing safe?

Runs a small, fixed set of one-frame edits (different bases, instructions and
seeds) and measures what actually matters: does the result still look like the
same character?

Acceptance is explicit and measured, not judged by the script's opinion:
  * silhouette IoU against the canonical reference >= 0.55  (shape preserved)
  * colour histogram overlap (Bhattacharyya) >= 0.60        (palette preserved)

Writes reports/_phase021_t1.json with every attempt, its measurements and the
acceptance decision, so the failure rate is auditable.

Usage: python scripts/phase021_t1_benchmark.py [--attempts 6]
"""
import argparse
import glob
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipelines"))
import ae_metrics as M  # noqa: E402

PY = os.path.join(ROOT, "tools", "venv", "Scripts", "python.exe")
EDITOR = os.path.join(ROOT, "scripts", "phase021_edit_frames.py")
REF = "assets/generated/characters/warrior_side_A.png"

# micro edit = fixing an angle, pose edit = what a broken frame actually needs
ATTEMPTS = [
    ("micro", "assets/generated/phase021/selected/idle/idle_02.png", 4210601,
     "exactly this character and this club, only rotate the wrist slightly so the stone head sits a little lower"),
    ("micro", "assets/generated/phase021/selected/idle/idle_01.png", 4210602,
     "exactly this character and this club, keep everything identical and just lower the arm by a few degrees"),
    ("pose", "assets/generated/phase021/selected/idle/idle_02.png", 4210603,
     "same character, same club, same colours: now stand with both feet together and the club resting on the shoulder"),
    ("pose", "assets/generated/phase021/selected/attack/attack_02.png", 4210604,
     "same character, same club, same colours: now show the impact pose with the club head low in front of the knees"),
    ("pose", "assets/generated/phase021/character_ref_missing.png", 4210605,
     "same character, same club, same colours: now show the windup pose with the club behind the shoulder"),
    ("micro", "assets/generated/phase021/selected/attack/attack_01.png", 4210606,
     "exactly this character, same club, only straighten the near elbow a little"),
]


def build_palette():
    """The cycle palette: what the refinement stage locks every frame to."""
    frames = [M.load_rgba(f) for f in sorted(glob.glob(os.path.join(
        ROOT, "assets/phase021/refined/walk/walk_0*.png")))]
    if not frames:
        return None
    mosaic = Image.new("RGB", (len(frames) * frames[0].shape[1], frames[0].shape[0]), (0, 0, 0))
    for i, f in enumerate(frames):
        mosaic.paste(Image.fromarray(M.flatten(f), "RGB"), (i * f.shape[1], 0))
    return mosaic.quantize(colors=48, method=Image.MEDIANCUT, dither=Image.NONE)


def lock_to(a, pal):
    if pal is None:
        return a
    clean = a.copy()
    m = M.mask_of(a)
    clean[~m, :3] = (238, 234, 226)
    q = Image.fromarray(clean[..., :3], "RGB").quantize(palette=pal, dither=Image.NONE).convert("RGB")
    return np.dstack([np.asarray(q, np.uint8), a[..., 3]])


def run_edit(name, base, seed, instruction):
    if not os.path.isfile(os.path.join(ROOT, base)):
        return None
    cached = os.path.join(ROOT, "assets/generated/phase021/edits", f"{name}.png")
    if os.path.isfile(cached):
        return {"name": name, "status": "ok", "file": os.path.relpath(cached, ROOT), "cached": True}
    argv = [PY, EDITOR, "--name", name, "--base", base, "--seed", str(seed),
            "--instruction", instruction]
    p = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True)
    if p.returncode != 0:
        return {"name": name, "status": "error", "stderr": p.stderr[-800:]}
    return json.loads(p.stdout[p.stdout.index("{"):])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--attempts", type=int, default=len(ATTEMPTS))
    a = ap.parse_args()

    ref = M.load_rgba(os.path.join(ROOT, REF))
    ref_n = M.normalise_for_compare(ref)
    pal = build_palette()
    out = []
    for i, (kind, base, seed, instruction) in enumerate(ATTEMPTS[:a.attempts]):
        name = f"t1_{kind}_{i}"
        res = run_edit(name, base, seed, instruction)
        if res is None:
            out.append({"attempt": name, "kind": kind, "status": "skipped: base missing"})
            continue
        if res.get("status") == "error":
            out.append({"attempt": name, "kind": kind, "status": "error", "detail": res.get("stderr")})
            continue
        img = M.load_rgba(os.path.join(ROOT, res["file"]))
        got = M.normalise_for_compare(img)
        shape = M.iou(M.mask_of(ref_n), M.mask_of(got))
        colour = M.hist_similarity(ref, img)
        colour_locked = M.hist_similarity(ref, lock_to(img, pal))
        accepted = shape >= 0.55 and colour >= 0.60
        rescued = shape >= 0.55 and colour_locked >= 0.60
        out.append({"attempt": name, "kind": kind, "file": res["file"], "seed": seed,
                    "generation_s": res.get("generation_s"),
                    "silhouette_iou": round(shape, 3),
                    "colour_overlap": round(colour, 3),
                    "colour_overlap_after_palette_lock": round(colour_locked, 3),
                    "accepted": accepted, "rescued_by_palette_lock": rescued,
                    "status": "accepted" if accepted else (
                        "identity lost (palette drift)" if shape >= 0.55 else "shape and palette lost")})

    valid = [o for o in out if "silhouette_iou" in o]
    accepted = [o for o in valid if o["accepted"]]
    rescued = [o for o in valid if o.get("rescued_by_palette_lock")]
    by_kind = {}
    for o in valid:
        k = by_kind.setdefault(o["kind"], {"attempts": 0, "accepted": 0})
        k["attempts"] += 1
        k["accepted"] += 1 if o["accepted"] else 0
    report = {
        "method": "one Klein edit of a base image at 768 px, 4 steps, cfg 1.0, style text appended",
        "acceptance": "silhouette IoU >= 0.55 and colour overlap >= 0.60 against the canonical reference",
        "attempts": len(valid),
        "accepted": len(accepted),
        "acceptance_rate": round(len(accepted) / len(valid), 3) if valid else 0.0,
        "rescued_by_palette_lock": len(rescued),
        "mean_silhouette_iou": round(float(np.mean([o["silhouette_iou"] for o in valid])), 3) if valid else None,
        "mean_colour_overlap": round(float(np.mean([o["colour_overlap"] for o in valid])), 3) if valid else None,
        "mean_colour_overlap_locked": round(float(np.mean([o["colour_overlap_after_palette_lock"] for o in valid])), 3) if valid else None,
        "by_kind": by_kind,
        "results": out,
    }
    json.dump(report, open(os.path.join(ROOT, "reports", "_phase021_t1.json"), "w", encoding="utf-8"), indent=1)
    print(json.dumps({k: report[k] for k in ("attempts", "accepted", "acceptance_rate", "by_kind")}, indent=1))


if __name__ == "__main__":
    main()
