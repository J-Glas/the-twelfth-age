"""Build the issue #232 pixel-grid candidate for the first shipped era (Stone Age) only.

The rendered Stone Age plates use 1 px art pixels; units use 2 px blocks. This candidate
halves each plate once with a box filter, producing 2 px art pixels that the capture harness
renders at 2x with nearest-neighbour. Originals and the other eras are never written.

Usage:
    python pipelines/issue232_pixel_grid_candidate.py
    python pipelines/issue232_pixel_grid_candidate.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "assets" / "issue232_candidate" / "stone_age"
MANIFEST = OUTPUT / "manifest.json"
ERA = "stone_age"
SOURCES = {
    "field": (ROOT / "assets" / "phase06" / "battlefield" / "field_stone.png", (640, 360)),
    "mid": (ROOT / "assets" / "phase06" / "battlefield" / "mid_stone.png", (640, 112)),
    "ground": (ROOT / "assets" / "phase08" / "battlefield" / "ground_stone.png", (256, 70)),
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def expected() -> dict[str, dict]:
    records: dict[str, dict] = {}
    for kind, (source, size) in SOURCES.items():
        with Image.open(source) as image:
            rgba = image.convert("RGBA")
            reduced = rgba.resize(size, Image.Resampling.BOX, reducing_gap=None)
            target = OUTPUT / f"{kind}_{ERA}_2px.png"
            records[kind] = {
                "source": source.relative_to(ROOT).as_posix(),
                "source_sha256": sha256(source),
                "source_size": list(rgba.size),
                "target": target.relative_to(ROOT).as_posix(),
                "target_size": list(reduced.size),
                "target_sha256": hashlib.sha256(reduced.tobytes()).hexdigest(),
                "image": reduced,
            }
    return records


def write_candidates() -> dict[str, dict]:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    records = expected()
    files = []
    for kind, record in records.items():
        target = ROOT / record["target"]
        record["image"].save(target, optimize=True)
        files.append({
            "kind": kind,
            "path": record["target"],
            "source": record["source"],
            "source_sha256": record["source_sha256"],
            "source_size": record["source_size"],
            "size": record["target_size"],
            "sha256": sha256(target),
            "render_scale": 2,
            "filter": "nearest",
        })
    manifest = {
        "issue": 232,
        "era": ERA,
        "status": "CANDIDATE_NOT_APPROVED",
        "art_pixel_px": 2,
        "render_scale": 2,
        "notes": (
            "Candidate only. Mid remains a proportional crop band (640x112), not a full-frame "
            "640x360 plate. No file is synced into game/assets and no unit art is regenerated."
        ),
        "files": files,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def check_candidates() -> list[str]:
    problems: list[str] = []
    records = expected()
    for kind, record in records.items():
        target = ROOT / record["target"]
        if not target.is_file():
            problems.append(f"missing: {record['target']}")
            continue
        with Image.open(target) as image:
            if image.size != tuple(record["target_size"]):
                problems.append(f"wrong size: {record['target']}")
            elif image.convert("RGBA").tobytes() != record["image"].tobytes():
                problems.append(f"stale pixels: {record['target']}")
    if not MANIFEST.is_file():
        problems.append(f"missing: {MANIFEST.relative_to(ROOT).as_posix()}")
    else:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        if manifest.get("status") != "CANDIDATE_NOT_APPROVED" or manifest.get("era") != ERA:
            problems.append("candidate manifest lost its one-era/unapproved status")
        for row in manifest.get("files", []):
            target = ROOT / row["path"]
            if not target.is_file() or sha256(target) != row["sha256"]:
                problems.append(f"manifest hash differs: {row['path']}")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify without writing")
    args = parser.parse_args()
    problems = check_candidates() if args.check else []
    if problems:
        for problem in problems:
            print(problem)
        return 1
    if not args.check:
        write_candidates()
    print(json.dumps({"suite": "issue232_pixel_candidate", "era": ERA, "status": "PASS"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
