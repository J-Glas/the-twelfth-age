#!/usr/bin/env python3
"""Phase 03 anatomy probe - does the head still read as a head?

Two of the twelve Phase 03 candidates came back from the owner with the same
defect: the head and the legs read as swapped, the drawing is structurally wrong.
No Phase 03 gate could see that, because every gate there measures consistency
*within* a cycle (height drift, aspect drift, ink, cohesion, palette, ground line,
downscale survival) and none looks at what the head carries.

This probe adds the one property of that defect class that is honestly measurable,
and it refuses to pretend about the rest.

GATED
  open_face        A unit whose spec declares `face_visible: true` must show skin
                   in the head band. This is the root cause of both flagged units:
                   the knight's helmet carried two tan side flaps but no face, the
                   spearman's crest dominated a head whose face was a sliver. A
                   declaration plus a measurement, no guessing - units that
                   legitimately wear a closed visor simply do not declare it.

NOT VERIFIED (measured and reported, no threshold)
  head_over_foot   head band width / foot band width. Tempting as an inversion
                   detector, and it does fail on a vertically flipped frame - but
                   it also swings 0.4-3.2 *within* cycles of units nobody has
                   complained about, because an extended weapon or a striding leg
                   moves the band edges. A threshold on it would measure the pose.
  paint overlap    head band vs foot band palette overlap. The two flagged units
                   score 0.93 and 0.97, but so does an accepted heavy-armour unit
                   (0.95): grey plate is grey at both ends. It measures palette.
  jaw_hair_frac    warm dark hair in the jaw band, i.e. the beard cue, plus the
                   era ordering the art direction asks for (prehistoric beard >
                   classical > medieval). Reported per unit and per era; a helmet,
                   a hood or a beard share that band, so there is no honest
                   threshold and beard presence stays a human judgement in
                   reports/acceptance_phase03.html.

Usage:
  tools/venv/Scripts/python.exe tests/phase03_anatomy.py [--units a b]
"""
import argparse
import glob
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipelines"))
import ae_metrics as M  # noqa: E402

BASE = os.path.join(ROOT, "assets", "phase03")
REPORT = os.path.join(ROOT, "reports", "phase03_anatomy.json")
CYCLES = ["idle", "walk", "attack", "hit", "death"]
MIN_HEAD_SKIN = 0.02        # median skin share of the head band, declared open faces
BEARD_ORDER = {"stone age": 3, "prehistoric": 3, "classical": 2, "medieval": 1}


def load_spec(unit):
    for d in ("specs", "specs_ext"):
        path = os.path.join(ROOT, "units", d, unit + ".json")
        if os.path.isfile(path):
            return json.load(open(path, encoding="utf-8"))
    return {}


def unit_frames(unit):
    for cycle in CYCLES:
        for png in sorted(glob.glob(os.path.join(BASE, unit, cycle, f"{cycle}_[0-9][0-9].png"))):
            yield cycle, png


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--units", nargs="*", default=None)
    a = ap.parse_args()

    units = a.units or sorted(d for d in os.listdir(BASE) if os.path.isdir(os.path.join(BASE, d)))
    report = {"_about": "Phase 03 anatomy probe. One gate (a declared open face is visible), three "
                        "reported measurements, and the reason each of those is not a gate.",
              "gate": {"open_face": {"min_median_head_skin": MIN_HEAD_SKIN,
                                     "applies_to": "units whose spec sets face_visible: true"}},
              "units": {}, "beards": {}}
    for unit in units:
        spec = load_spec(unit)
        rows = []
        for cycle, png in unit_frames(unit):
            m = M.anatomy(M.load_rgba(png))
            if m is None:
                continue
            rows.append({"cycle": cycle, "frame": os.path.basename(png), **m})
        if not rows:
            continue
        med = lambda k: round(float(np.median([r[k] for r in rows])), 4)  # noqa: E731
        ratios = [r["head_over_foot"] for r in rows]
        head_skin = med("head_skin_frac")
        declares_face = bool(spec.get("face_visible"))
        report["units"][unit] = {
            "era": spec.get("era"),
            "beard_declared": bool(spec.get("beard")),
            "face_declared": declares_face,
            "frames": len(rows),
            "head_over_foot": {"min": round(min(ratios), 3), "median": round(float(np.median(ratios)), 3),
                               "max": round(max(ratios), 3)},
            "head_foot_colour_overlap": {"median": med("head_foot_colour_overlap")},
            "head_skin_frac": {"median": head_skin},
            "jaw_hair_frac": {"median": med("jaw_hair_frac")},
            "gates": {
                "open_face": ("PASS" if head_skin >= MIN_HEAD_SKIN else "FAIL") if declares_face
                else "NOT APPLICABLE",
                "head_foot_orientation": "NOT VERIFIED",
                "beard_present": "NOT VERIFIED",
            },
            "per_frame": rows,
        }
        print(f"{unit:22s} era={str(spec.get('era')):12s} head/foot {min(ratios):5.2f}-{max(ratios):5.2f} "
              f"skin {head_skin:5.3f} jaw-hair {med('jaw_hair_frac'):5.3f} "
              f"open_face {report['units'][unit]['gates']['open_face']}")

    # the art direction asks for a beard ordering by primitiveness; report where it stands
    eras = {}
    for unit, r in report["units"].items():
        if r["beard_declared"]:
            eras.setdefault(r["era"], []).append(r["jaw_hair_frac"]["median"])
    report["beards"] = {
        "declared": sorted(u for u, r in report["units"].items() if r["beard_declared"]),
        "jaw_hair_by_era": {e: round(float(np.mean(v)), 4) for e, v in eras.items()},
        "expected_order": "stone age > classical > medieval (beard length by primitiveness)",
        "status": "NOT VERIFIED - the jaw band is shared by helmets, hoods and beards, so this is "
                  "evidence for the reviewer, not a gate",
    }
    order = [(v, e) for e, v in report["beards"]["jaw_hair_by_era"].items()]
    order.sort(reverse=True)
    report["beards"]["measured_order"] = [e for _, e in order]

    failing = [u for u, r in report["units"].items() if r["gates"]["open_face"] == "FAIL"]
    applicable = sum(1 for r in report["units"].values() if r["gates"]["open_face"] != "NOT APPLICABLE")
    report["summary"] = {
        "units": len(report["units"]),
        "frames": sum(r["frames"] for r in report["units"].values()),
        "open_face": {"applies_to": applicable, "failed": failing,
                      "verdict": "PASS" if applicable and not failing else ("FAIL" if failing else "NOT APPLICABLE")},
        "not_verified": ["head_foot_orientation (pose and weapon extent dominate the band widths)",
                         "beard_present and beard length (jaw band shared with helmets and hoods)",
                         "facing_direction (see tests/phase03_qa.py)"],
    }
    json.dump(report, open(REPORT, "w", encoding="utf-8"), indent=1)
    print(f"\n{report['summary']['frames']} frames, open_face {report['summary']['open_face']['verdict']} "
          f"({applicable} units declared an open face), jaw-hair order "
          f"{' > '.join(report['beards']['measured_order'])}")
    print(f"-> {os.path.relpath(REPORT, ROOT)}")
    return 0 if report["summary"]["open_face"]["verdict"] != "FAIL" else 1


if __name__ == "__main__":
    sys.exit(main())
