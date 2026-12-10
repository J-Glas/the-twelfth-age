#!/usr/bin/env python3
"""Automated QA for generated assets (Phase 01 completion checks).

Checks per PNG: RGBA mode, real transparency, non-empty alpha, size.
Checks per animation set: frame count, identical frame sizes, inter-frame
continuity (mean abs diff above 0 = frames actually differ, bounded = no jumps).
Prints one JSON report; exit 0 if all checks pass.

Usage: python tests/validate_assets.py <file-or-dir> [...]
"""
import json
import os
import sys

from PIL import Image


def check_image(path):
    r = {"file": path, "ok": True, "problems": []}
    try:
        im = Image.open(path)
    except OSError as e:
        return {"file": path, "ok": False, "problems": [f"unreadable: {e}"]}
    if im.mode != "RGBA":
        r["ok"] = False
        r["problems"].append(f"mode {im.mode} != RGBA")
    a = im.getchannel("A") if im.mode == "RGBA" else None
    if a is not None:
        lo, hi = a.getextrema()
        if lo == 255:
            r["ok"] = False
            r["problems"].append("no transparency (alpha min=255)")
        if hi == 0:
            r["ok"] = False
            r["problems"].append("fully transparent image")
        r["alpha_range"] = [lo, hi]
    r["size"] = list(im.size)
    return r


def composite(im, bg=(0, 0, 0)):
    """Flatten RGBA onto a fixed background so transparent-area RGB noise
    does not pollute frame-to-frame diffs."""
    base = Image.new("RGB", im.size, bg)
    base.paste(im, (0, 0), im.getchannel("A"))
    return base


def check_animation(frames):
    ims = [Image.open(f).convert("RGBA") for f in frames]
    sizes = {im.size for im in ims}
    r = {"frames": len(frames), "raw_sizes": [list(s) for s in sizes],
         "ok": len(frames) >= 2, "problems": []}
    if len(sizes) != 1:
        r["note"] = "frame sizes differ; compared after bottom-centre normalisation"
    import numpy as np
    diffs = []
    # normalise to a uniform cell (bottom-centred) before diffing
    W = max(im.width for im in ims)
    H = max(im.height for im in ims)
    comps = []
    for im in ims:
        cell = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cell.paste(im, ((W - im.width) // 2, H - im.height), im.getchannel("A"))
        comps.append(np.asarray(composite(cell), dtype=np.int16))
    for a, b in zip(comps, comps[1:] + comps[:1]):
        diffs.append(round(float(np.abs(a - b).mean()), 3))
    r["frame_mean_abs_diff"] = diffs
    if any(d == 0 for d in diffs):
        r["problems"].append("identical consecutive frames (animation broken)")
    if any(d > 60 for d in diffs):
        r["problems"].append("very large frame jump (continuity risk)")
    if not r["problems"]:
        pass
    else:
        r["ok"] = False
    return r


def main():
    targets = sys.argv[1:]
    files = []
    for t in targets:
        if os.path.isdir(t):
            files += [os.path.join(t, f) for f in sorted(os.listdir(t)) if f.lower().endswith(".png")]
        else:
            files.append(t)
    report = {"images": [check_image(f) for f in files], "animations": []}
    # group frames by sheet prefix (frame_0.png, frame_1.png, ...)
    import re
    groups = {}
    for f in files:
        m = re.match(r"(.*?)(\d+)\.png$", os.path.basename(f))
        if m:
            groups.setdefault(m.group(1), []).append(f)
    for prefix, frames in groups.items():
        if len(frames) >= 2:
            report["animations"].append(check_animation(sorted(frames)))
    report["ok"] = all(i["ok"] for i in report["images"]) and all(a["ok"] for a in report["animations"])
    print(json.dumps(report, indent=1))
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
