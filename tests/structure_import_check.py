#!/usr/bin/env python3
"""Structure import check - screens a delivered structure batch against this game's contract.

Why this exists. Two independent batches arrived "technically READY" and neither claim meant
what an integrator needs. The `age-evolution-art` batch 02 passed its own QA with
`technical_validation: PASS`, and eight of its ten assets render far short of the height their
era declares, because the batch was fitted to a generic 360x360 box (bases) and 216x216
(turrets) while the game fits a texture into each era's own footprint by the smaller of the two
ratios: `game/scripts/battle.gd: _add_structure_art`:

    scale = min(declared_height / texture_height, declared_width / texture_width)

A drawing wider than its box fills the width and comes out short, and the era is left with a
building that reads as a toy - the shipped stone base is drawn at 130 px inside a 210 px box.
"READY" therefore says the files exist and are transparent; it says nothing about whether the
art can stand in the box the rules give it.

The check is deliberately narrow: every rule is one this game already relies on, and the
numbers it prints are the ones an integration decision needs.

  1. the file exists, is RGBA, and matches the manifest's dimensions and sha256
  2. its corners are transparent and its silhouette is bottom-flush on the last row, because
     `battle.gd` anchors the texture's bottom edge to `ground_y`
  3. it carries one significant component: a second one is debris or smoke the art bible's
     one-component rule does not allow for a building (D72's bound is for a muzzle flash only)
  4. it fills its box: the *visible* drawing is at least MIN_VISIBLE_FILL of the declared
     height, so the era does not get a building with an empty band above it

The box-fill rule used to compare the fitted *canvas* height with the box, which a canvas that
is a tenth transparent satisfies while drawing a tenth short. `pipelines/ae_structure_contract.py`
measures the alpha bounding box instead, and this check reads its verdicts rather than keeping
a second copy of the numbers: the vertical contract, the bottom-flush rule, the centring rule
and the sliver floor are all in one place, together with the fixtures that prove the gate can
still fail. MIN_VISIBLE_FILL stays 0.90: a tenth of the box is left for the label and the health
bar that sit above a structure, and it is the smallest value that rejects the eight assets
measured on 2026-12-09 (they reach 34.5-48.5 % of the declared height). It is not an art-bible
gate and it is not in `tests/phase03_qa.py`; that file measures units and its numbers are
unchanged. A tolerance below this one would be a threshold chosen to make a batch pass, which is
the thing this check exists to prevent.

Readability is reported but not gated: the ink share at the size the building is actually drawn
at is printed next to the game's own in-game floor (`MIN_INGAME_INK` = 0.03 from
`tests/phase03_qa.py`) so a human review has the number, without a script pretending to judge
how a building looks.

Usage:
  tools/venv/Scripts/python.exe tests/structure_import_check.py \\
      --manifest ../age-evolution-art/manifests/batch02_structures_READY.json
  tools/venv/Scripts/python.exe tests/structure_import_check.py --shipped
      (audit what is in game/assets/structures right now)
"""
import argparse
import hashlib
import json
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipelines"))
import ae_metrics as M  # noqa: E402
import ae_structure_contract as C  # noqa: E402

VISUALS = os.path.join(ROOT, "game", "data", "visuals.json")
SHIPPED = os.path.join(ROOT, "game", "assets", "structures")
REPORT_DIR = os.path.join(ROOT, "reports")

MIN_BOX_FILL = C.MIN_VISIBLE_FILL  # visible drawn height as a share of the declared height
MIN_BOTTOM_CONTACT = 1       # any silhouette on the last row: the texture is not padded below
                             # its own feet, because battle.gd pins that row to the ground line.
                             # The width of the contact is reported, not gated: a keep tapers to a
                             # narrow footing and is still flush.
ALPHA_SOLID = C.ALPHA_SOLID  # what "opaque" means for a silhouette everywhere else in the tree


def declared_boxes():
    eras = json.load(open(VISUALS, encoding="utf-8"))["eras"]
    boxes = {}
    for era, profile in eras.items():
        for kind in ("base", "turret"):
            if kind in profile:
                boxes[(kind, era)] = (float(profile[kind]["width"]),
                                      float(profile[kind]["height"]))
    return boxes


def components(mask):
    lab, n = ndimage.label(mask)
    if n == 0:
        return []
    sizes = ndimage.sum(mask, lab, range(1, n + 1))
    return sorted((int(s) for s in sizes), reverse=True)


def measure(path, box):
    """Everything one structure can be judged on, from the file alone."""
    image = Image.open(path)
    rgba = np.asarray(image.convert("RGBA"), np.uint8)
    mask = rgba[..., 3] >= ALPHA_SOLID
    rows = np.where(mask.any(axis=1))[0]
    cols = np.where(mask.any(axis=0))[0]
    contact = int(mask[-1].sum())
    # The scale the game will apply, from the same formula battle.gd uses.
    declared_w, declared_h = box
    texture_h, texture_w = rgba.shape[0], rgba.shape[1]
    scale = min(declared_h / float(max(texture_h, 1)), declared_w / float(max(texture_w, 1)))
    drawn_w, drawn_h = texture_w * scale, texture_h * scale
    ink = float(((rgba[..., :3].max(axis=2) < 80) & mask).sum() / max(1, mask.sum()))
    sizes = components(mask)
    # The fit and the visible pixels, from the one module that owns the contract. `drawn` above
    # is the canvas the fit produces; `visible` is the ink inside it, which is what a player sees
    # and the only number the fill gate may use.
    contract = C.measure(path, box)
    return {
        "file": os.path.relpath(path, ROOT) if str(path).startswith(ROOT) else str(path),
        "mode": image.mode,
        "texture": [texture_w, texture_h],
        "declared_box": [declared_w, declared_h],
        "scale": round(scale, 4),
        "drawn": [round(drawn_w, 1), round(drawn_h, 1)],
        "visible": [round(contract.visible[0], 1), round(contract.visible[1], 1)],
        "box_fill": round(contract.fill, 4),
        "width_share": round(contract.width_share, 4),
        "padding_px": list(contract.padding),
        "side_imbalance": round(contract.side_imbalance, 4),
        "bottom_contact_px": contact,
        "component_count": len(sizes),
        "component_areas": sizes[:5],
        "ink_share": round(ink, 3),
        "corners_transparent": bool(rgba[0, 0, 3] == 0 and rgba[0, -1, 3] == 0
                                    and rgba[-1, 0, 3] == 0 and rgba[-1, -1, 3] == 0),
        "texture_top_gap_px": int(rows[0]) if len(rows) else None,
        "texture_side_margin_px": [int(cols[0]), int(texture_w - 1 - cols[-1])] if len(cols) else None,
    }


def judge(measured, path=None, box=None):
    """PASS only when every rule holds; otherwise the list of what failed.

    The footprint rules come from `ae_structure_contract.verdicts`, measured on the visible
    pixels; the rules above are this checker's own. A caller that can hand over the file and box
    gets the contract rows too, so a batch screen and a shipped audit cannot drift apart.
    """
    failures = []
    if measured["mode"] != "RGBA":
        failures.append("not RGBA (%s)" % measured["mode"])
    if not measured["corners_transparent"]:
        failures.append("corners are not transparent")
    if measured["bottom_contact_px"] < MIN_BOTTOM_CONTACT:
        failures.append("not bottom-flush on the last row (%d px of contact, need %d)"
                        % (measured["bottom_contact_px"], MIN_BOTTOM_CONTACT))
    if measured["component_count"] != 1:
        failures.append("%d detached components (areas %s)"
                        % (measured["component_count"], measured["component_areas"]))
    if measured["box_fill"] < MIN_BOX_FILL:
        failures.append("the visible drawing is %.1f px, %.1f %% of the declared %.0f px box "
                        "(need %d %%; the canvas fits at %.1f px, so %.1f px of it is padding)"
                        % (measured["visible"][1], 100.0 * measured["box_fill"],
                           measured["declared_box"][1], int(MIN_BOX_FILL * 100),
                           measured["drawn"][1],
                           max(0.0, measured["drawn"][1] - measured["visible"][1])))
    if path is not None and box is not None:
        contract = C.measure(path, box)
        for ok, what, detail in C.verdicts(contract):
            # The fill row is already reported above, in this checker's own wording.
            if ok or what.startswith("the visible drawing fills"):
                continue
            failures.append("%s: %s" % (what, detail))
    return failures


def check_batch(manifest_path):
    manifest = json.load(open(manifest_path, encoding="utf-8"))
    base = os.path.dirname(os.path.dirname(os.path.abspath(manifest_path)))
    boxes = declared_boxes()
    rows, failures_total = [], 0
    for asset in manifest.get("assets", []):
        era, kind = asset.get("era"), asset.get("kind")
        if kind not in ("base", "turret"):
            # A composite or a preview is not a structure slot; say so instead of judging it.
            rows.append({"asset_id": asset.get("asset_id"), "kind": kind,
                         "verdict": "NOT A STRUCTURE", "failures": [],
                         "note": "not judged: this batch item is not a base or a turret slot"})
            continue
        path = os.path.join(base, asset["filename"])
        if not os.path.isfile(path):
            rows.append({"asset_id": asset["asset_id"], "verdict": "FAIL",
                         "failures": ["file missing: %s" % path]})
            failures_total += 1
            continue
        digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
        measured = measure(path, boxes[(kind, era)])
        failures = judge(measured, path, boxes[(kind, era)])
        if digest != asset.get("sha256"):
            failures.insert(0, "sha256 differs from the manifest")
        texture_manifest = asset.get("dimensions")
        if texture_manifest and list(measured["texture"]) != list(texture_manifest):
            failures.insert(0, "dimensions %s differ from the manifest's %s"
                            % (measured["texture"], texture_manifest))
        if failures:
            failures_total += 1
        rows.append({"asset_id": asset.get("asset_id"), "era": era, "kind": kind,
                     "verdict": "FAIL" if failures else "PASS",
                     "failures": failures, **measured})
    return {
        "_about": "Structure import screen. Every rule is one this game already relies on; "
                  "MIN_VISIBLE_FILL is the contract number this check adds, measured on the "
                  "alpha bounding box and not on the canvas.",
        "batch": manifest.get("batch_id") or os.path.basename(manifest_path),
        "manifest": os.path.relpath(os.path.abspath(manifest_path), ROOT),
        "manifest_claims": {"status": manifest.get("status"),
                            "technical_validation": manifest.get("technical_validation"),
                            "subjective_visual_approval": manifest.get("subjective_visual_approval")},
        "min_box_fill": MIN_BOX_FILL,
        "min_bottom_contact_px": MIN_BOTTOM_CONTACT,
        "rows": rows,
        "summary": {"assets": len(rows),
                    "pass": sum(1 for r in rows if r["verdict"] == "PASS"),
                    "fail": failures_total,
                    "not_a_structure": sum(1 for r in rows if r["verdict"] == "NOT A STRUCTURE")},
    }


def check_shipped():
    """The same rules applied to what is in the tree right now."""
    boxes = declared_boxes()
    rows = []
    for (kind, era), box in sorted(boxes.items()):
        path = os.path.join(SHIPPED, "%s_%s.png" % (kind, era))
        if not os.path.isfile(path):
            rows.append({"asset_id": "%s_%s" % (kind, era), "verdict": "MISSING"})
            continue
        measured = measure(path, box)
        failures = judge(measured, path, box)
        rows.append({"asset_id": "%s_%s" % (kind, era), "era": era, "kind": kind,
                     "verdict": "FAIL" if failures else "PASS",
                     "failures": failures, **measured})
    return {"_about": "The shipped structure art measured against the same contract.",
            "batch": "shipped", "min_box_fill": MIN_BOX_FILL,
            "rows": rows,
            "summary": {"assets": len(rows),
                        "pass": sum(1 for r in rows if r["verdict"] == "PASS"),
                        "fail": sum(1 for r in rows if r["verdict"] == "FAIL")}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=None, help="a batch READY manifest to screen")
    ap.add_argument("--shipped", action="store_true",
                    help="measure the art in game/assets/structures instead")
    ap.add_argument("--json", action="store_true", help="print the report and nothing else")
    a = ap.parse_args()
    if not a.manifest and not a.shipped:
        ap.error("give --manifest <file> or --shipped")

    report = check_shipped() if a.shipped else check_batch(a.manifest)
    name = report["batch"].replace(" ", "_")
    os.makedirs(REPORT_DIR, exist_ok=True)
    out = os.path.join(REPORT_DIR, "structure_import_%s.json" % name)
    tmp = out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1)
    os.replace(tmp, out)

    if not a.json:
        print("%-18s %-6s %10s %7s %5s %5s  %s"
              % ("asset", "kind", "visible", "fill", "comp", "ink", "verdict"))
        for row in report["rows"]:
            if row["verdict"] in ("MISSING", "NOT A STRUCTURE"):
                print("%-18s %-6s %10s %7s %5s %5s  %s"
                      % (row.get("asset_id"), row.get("kind", ""), "-", "-", "-", "-",
                         row["verdict"]))
                continue
            print("%-18s %-6s %6.1fx%-5.1f %6.1f%% %5d %5.2f  %s"
                  % (row.get("asset_id"), row.get("kind", ""), row["visible"][0],
                     row["visible"][1], 100.0 * row["box_fill"], row["component_count"],
                     row["ink_share"], row["verdict"]))
            for failure in row["failures"]:
                print("%-18s   - %s" % ("", failure))
        summary = report["summary"]
        print("\n%d asset(s): %d PASS, %d FAIL"
              % (summary["assets"], summary["pass"], summary.get("fail", 0)))
        print("report: %s" % os.path.relpath(out, ROOT))
    return 0 if report["summary"].get("fail", 0) == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
