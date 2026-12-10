#!/usr/bin/env python3
"""Stage verified READY art batches from the independent studio into `assets/phase08/`.

The studio works in its own repository (`../age-evolution-art`, LOCAL_ONLY, no remote) and
delivers batches as `manifests/<batch>_READY.json`: per asset a filename, dimensions, a
declared gameplay footprint, the size it renders at, and a sha256. Nothing here is
regenerable in this project - the generator is a hosted service with a quota - so the
delivery has to carry its provenance and this script has to check it rather than trust it.

Three things are checked before a byte is staged, and a failure is a refusal, not a warning:

  1. the file exists and its sha256 equals the manifest's;
  2. it is RGBA PNG at exactly the declared dimensions (a resized file is not the delivery);
  3. it fills the footprint box it declares - measured on the delivery's visible alpha
     bounds, not on its own claim. `rendered_gameplay_size` is a number the delivery writes
     about itself, so a gate that compares it with `target_gameplay_footprint` asks the
     studio to grade its own homework: batch02b declared 156 px into a 236 px box and passed
     while the drawing inside the canvas was still short. `ae_structure_contract` measures the
     alpha bounding box, fits it by the same ratio `battle.gd` applies, and requires the
     *visible* drawing to clear `MIN_VISIBLE_FILL` of the box, to stand on the canvas's last
     row, to be centred on it, and not to be a sliver. A batch that declares a 236 px box and
     draws 205 px is not shipped at a smaller size to make the number pass; it is refused and
     named. The manifest's own claim is still read, as a second opinion: a delivery whose
     declared rendered size disagrees with what its bytes show is refused too.

Staged, not integrated: this writes `assets/phase08/`, and `scripts/sync_game_assets.py`
remains the only path into `game/` (D50). The phase manifest it leaves behind records the
studio, the source commit, the delivery manifests and every excluded asset with its reason,
so a caller cannot tell half the story.

Usage:
  tools/venv/Scripts/python.exe pipelines/phase08_import_ready_batches.py --batches batch02b
  tools/venv/Scripts/python.exe pipelines/phase08_import_ready_batches.py --batches batch02b,batch04,batch06,batch03
  tools/venv/Scripts/python.exe pipelines/phase08_import_ready_batches.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT.parent / "age-evolution-art"
STAGE = ROOT / "assets" / "phase08"
sys.path.insert(0, str(ROOT / "pipelines"))
import ae_structure_contract as contract  # noqa: E402

## The contract numbers live in one module, so the staging screen, `tests/structure_import_check.py`
## and the suite the game ships cannot disagree about what "fills its footprint" means.
MIN_BOX_FILL = contract.MIN_VISIBLE_FILL
## How far the delivery's own declared render size may sit from the measurement before it is
## refused as a mis-statement rather than a rounding difference.
MANIFEST_TOLERANCE = 0.03

# The batch key the caller names -> the delivery manifest it resolves to. The art repository
# publishes `data/ART_INTEGRATION_INDEX.json` as the authoritative list; this map is the subset
# this pipeline has been taught to screen, and a batch that is not here is refused by name
# rather than passed through unchecked.
BATCHES = {
    "batch01d": "batch01d_atmosphere_READY.json",
    "batch01e": "batch01e_env_animations_READY.json",
    "batch02b": "batch02b_structures_READY.json",
    "batch03": "batch03_environment_READY.json",
    "batch03b": "batch03b_destruction_READY.json",
    "batch04": "batch04_vfx_READY.json",
    "batch04b": "batch04b_advanced_vfx_READY.json",
    "batch04c": "batch04c_reduced_motion_and_ground_READY.json",
    "batch04d": "batch04d_era_combat_vfx_READY.json",
    "batch05b": "batch05b_units_refinement_READY.json",
    "batch06": "batch06_icons_READY.json",
    "batch06b": "batch06b_portrait_candidates_READY.json",
    "batch06c": "batch06c_ui_chrome_READY.json",
    "batch06d": "batch06d_hud_micro_icons_READY.json",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_commit() -> str:
    """The studio checkpoint the delivery came from, or 'unknown' rather than a guess."""
    try:
        out = subprocess.run(["git", "-C", str(ART), "rev-parse", "--short=12", "HEAD"],
                             capture_output=True, text=True, timeout=30)
        return out.stdout.strip() if out.returncode == 0 else "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def manifest_commit(name: str) -> str:
    """The commit that last changed this delivery manifest: the delivery's own checkpoint."""
    try:
        out = subprocess.run(["git", "-C", str(ART), "log", "-1", "--format=%h", "--",
                              f"manifests/{name}"], capture_output=True, text=True, timeout=30)
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def screen(asset: dict) -> tuple[bool, str, str]:
    """(ok, reason, sha) for one manifest entry."""
    path = ART / asset["filename"]
    if not path.is_file():
        return False, f"missing file {asset['filename']}", ""
    digest = sha256(path)
    if digest != str(asset.get("sha256", "")).lower():
        return False, "sha256 differs from the manifest", digest
    try:
        with Image.open(path) as image:
            if image.mode != "RGBA":
                return False, f"mode is {image.mode}, not RGBA", digest
            if list(image.size) != list(asset["dimensions"]):
                return False, (f"dimensions {list(image.size)} but the manifest declares "
                               f"{asset['dimensions']}"), digest
    except OSError as exc:
        return False, f"unreadable PNG: {exc}", digest

    # A footprint the delivery is fitted into - a structure - is measured on its visible
    # pixels. Everything else (an icon, a sheet, a scenery prop) is drawn at its own size, so
    # there is no fit to contract and the fill rule would be measuring a box nobody declared.
    footprint = asset.get("target_gameplay_footprint")
    if footprint and len(footprint) == 2 and footprint[1]:
        box = (float(footprint[0]), float(footprint[1]))
        measured = contract.measure(path, box)
        ok, reason = contract.passes(measured)
        if not ok:
            return False, (f"visible drawing is {measured.visible[1]:.0f}x{measured.visible[0]:.0f} "
                           f"px inside a {box[0]:.0f}x{box[1]:.0f} px box "
                           f"({measured.fill * 100:.1f} % of the height, the contract is "
                           f"{MIN_BOX_FILL * 100:.0f} %) - {reason}"), digest
        # The delivery's own arithmetic is a claim, not evidence: hold it against the bytes.
        rendered = asset.get("rendered_gameplay_size")
        if rendered and rendered[1]:
            claimed = rendered[1] / box[1]
            if abs(claimed - measured.fill) > MANIFEST_TOLERANCE:
                return False, (f"the manifest claims {rendered[1]} px into a {box[1]} px box but "
                               f"the bytes measure {measured.visible[1]:.1f} px "
                               f"({measured.fill * 100:.1f} %)"), digest
    else:
        measured = contract.measure(path, (float(asset["dimensions"][0]),
                                           float(asset["dimensions"][1])))
        if measured.bbox is None:
            return False, f"nothing opaque at or above alpha {contract.ALPHA_SOLID}", digest
    return True, "", digest


def run(batches: list[str], check_only: bool, defer: dict[str, str] | None = None) -> int:
    staged: dict[str, dict] = {}
    excluded: dict[str, dict] = {}
    deferred: dict[str, dict] = {}
    defer = defer or {}
    manifests = []
    for key in batches:
        name = BATCHES.get(key)
        if name is None:
            print(f"unknown batch {key!r}; known: {', '.join(BATCHES)}")
            return 2
        manifest_path = ART / "manifests" / name
        if not manifest_path.is_file():
            print(f"delivery manifest missing: {manifest_path}")
            return 2
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("status") != "READY":
            print(f"{name}: status is {manifest.get('status')!r}, not READY")
            return 2
        manifests.append(name)
        for asset in manifest["assets"]:
            if asset["asset_id"] in defer:
                deferred[asset["asset_id"]] = {
                    "batch": key, "filename": asset["filename"],
                    "reason": defer[asset["asset_id"]], "verdict": "DEFERRED",
                }
                continue
            ok, reason, digest = screen(asset)
            if not ok:
                excluded[asset["asset_id"]] = {
                    "batch": key, "filename": asset["filename"], "reason": reason,
                    "verdict": "REFUSED",
                }
                continue
            staged[asset["filename"]] = {
                "asset_id": asset["asset_id"], "batch": key, "sha256": digest,
                "bytes": asset.get("bytes"), "dimensions": asset["dimensions"],
                "kind": asset.get("kind"), "era": asset.get("era"),
                "technical_validation": manifest.get("technical_validation"),
                "subjective_visual_approval": manifest.get("subjective_visual_approval"),
            }

    print(f"{sum(len(json.loads((ART / 'manifests' / n).read_text(encoding='utf-8'))['assets']) for n in manifests)}"
          f" asset(s) in {', '.join(manifests)}: {len(staged)} verified, {len(excluded)} refused,"
          f" {len(deferred)} deferred")
    for asset_id, row in sorted(deferred.items()):
        print(f"  DEFERRED {asset_id}: {row['reason']}")
    for asset_id, row in sorted(excluded.items()):
        print(f"  REFUSED {asset_id}: {row['reason']}")

    if check_only:
        return 0 if not excluded else 1
    if excluded and not staged:
        return 1

    for relative, row in staged.items():
        source = ART / relative
        target = STAGE / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    pruned = 0
    for existing in sorted(STAGE.rglob("*.png")):
        if existing.relative_to(STAGE).as_posix() not in staged:
            existing.unlink()
            pruned += 1
    if pruned:
        print(f"pruned {pruned} previously staged file(s) this run does not screen")

    payload = {
        "_about": "Externally delivered art, verified against its READY manifest and staged "
                  "for scripts/sync_game_assets.py. Every entry is PROVISIONAL: no human has "
                  "accepted it and a script may not approve art (D17).",
        "provenance": {
            "origin": "external_generation",
            "studio": "Antigravity (independent art studio, separate repository)",
            "source_repository": "../age-evolution-art",
            "source_repository_remote": None,
            "source_commit": source_commit(),
            "_source_commit_note": "the studio HEAD when this staging ran; the studio commits "
                                   "concurrently, so delivery_commits pins each manifest and "
                                   "the per-file sha256 pins the bytes.",
            "delivery_manifests": manifests,
            "delivery_commits": {name: manifest_commit(name) for name in manifests},
            "regenerable_here": False,
            "note": "The generator is a hosted image service with a quota, so these bytes "
                    "cannot be reproduced in this project. The manifest hash is the record.",
        },
        "min_box_fill": MIN_BOX_FILL,
        "files": staged,
        "refused": excluded,
        "deferred": deferred,
    }
    STAGE.mkdir(parents=True, exist_ok=True)
    (STAGE / "phase08_manifest.json").write_text(
        json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"staged {len(staged)} file(s) in assets/phase08 (source commit {source_commit()})")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batches", default="batch02b",
                        help=f"comma separated, from: {', '.join(BATCHES)}")
    parser.add_argument("--check", action="store_true",
                        help="screen the delivery; stage nothing")
    parser.add_argument("--exclude", action="append", default=[], metavar="ASSET_ID=REASON",
                        help="screen nothing about this asset and record why it is not placed; "
                             "repeatable. A deferral is a decision with a reason, not a silent "
                             "omission, and it is written into the staged manifest.")
    args = parser.parse_args()
    defer: dict[str, str] = {}
    for item in args.exclude:
        if "=" not in item:
            parser.error(f"--exclude wants ASSET_ID=REASON, got {item!r}")
        asset_id, _, reason = item.partition("=")
        defer[asset_id.strip()] = reason.strip() or "no reason given"
    return run([b.strip() for b in args.batches.split(",") if b.strip()], args.check, defer)


if __name__ == "__main__":
    sys.exit(main())
