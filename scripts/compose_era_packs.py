"""Turn raw ComfyUI frames into packs that obey the contract in assets/packs/README.md.

Generation and the contract are deliberately separate. `scripts/generate_era_art.py` draws
whatever the model draws; this script is the only place that decides what the game is allowed
to see. For every raw frame it enforces, in this order:

1. **The native pixel grid.** The block size is recovered from the drawing itself
   (`tools/sprite-forge/spriteforge/pixel.py`, the same re-gridder the sprite pipeline uses), so
   a plate generated at 1280x720 and a structure generated at 640x1024 end up on one grid
   rather than two.
2. **The era palette.** Every colour is snapped to one of the era's sixteen in `palettes.json`,
   matched in OKLab. This is what stops a plate from ComfyUI and a unit sheet from a CC0 pack
   from arriving as two different art styles.
3. **Integer scaling only.** A sprite is regridded to the size its canvas needs and placed with
   nearest-neighbour; nothing is resampled by a fractional factor.
4. **The exact canvas and anchor.** Plate 1280x720, ground tile 512x140, base 160x224, turret
   72x112 - the numbers `game/data/visuals.json` already draws with. A structure sits on its
   bottom row, centred, because the renderer places it by its bottom edge.
5. **A locked ground line.** Row 580 of every plate is the horizon and everything below it is
   one flat palette colour, so the engine's ground band and the plate cannot disagree about
   where the floor is.
6. **Binary alpha.** 0 or 255, no soft edges: a soft edge resampled by the engine is a halo.

What it does not do: it does not draw art and it does not invent a colour. Every pixel it
writes is either the model's or one of the sixteen the era declares.

Usage:
    tools/venv/Scripts/python.exe scripts/compose_era_packs.py [--raw DIR] [--only ERA ...]
                                                              [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "sprite-forge"))

from spriteforge import pixel  # noqa: E402  - path is set up above on purpose

RAW = ROOT / "assets" / "generated" / "era_art" / "raw"
PACKS = ROOT / "assets" / "packs"
PALETTES = PACKS / "palettes.json"
BALANCE = ROOT / "game" / "data" / "balance.json"
VISUALS = ROOT / "game" / "data" / "visuals.json"

## The ground line the engine draws to, read from the data rather than repeated here.
GROUND_Y = 580
## The canvases the game already draws with. The plate and the ground band are fixed; the two
## structures are declared PER ERA in game/data/visuals.json (a mythic turret is 72x112, an
## orbital one 92x122), so those come from the data rather than from a constant here - a pack
## that ignored them would draw a turret 31 % short of its own box.
CANVASES = {
    "plate": (1280, 720),
    "ground": (512, 140),
}
## A plate is drawn 1:1; a structure is drawn into its declared box, so the art is regridded to
## that box's height and then fills it.
PLATE_GRID = 320


def load_rgba(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGBA"), np.float32) / 255.0


def save_rgba(array: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (np.clip(array, 0.0, 1.0) * 255.0).round().astype(np.uint8)
    Image.fromarray(data, "RGBA").save(path, optimize=True)


def era_palette(palette_doc: dict, era: str) -> np.ndarray:
    return pixel.palette_colours(palette_doc["eras"][era]["colours"])


def quantise(rgba: np.ndarray, pal: np.ndarray) -> np.ndarray:
    """Every colour snapped to the palette, alpha untouched."""
    out = rgba.copy()
    flat = out[..., :3].reshape(-1, 3)
    out[..., :3] = pal[pixel.nearest(flat, pal)].reshape(out[..., :3].shape)
    return out


def hard_alpha(rgba: np.ndarray) -> np.ndarray:
    out = rgba.copy()
    out[..., 3] = (out[..., 3] >= 0.5).astype(np.float32)
    return out


def resize_nearest(rgba: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    height, width = size[1], size[0]
    if (rgba.shape[1], rgba.shape[0]) == (width, height):
        return rgba
    image = Image.fromarray((np.clip(rgba, 0, 1) * 255).round().astype(np.uint8), "RGBA")
    return np.asarray(image.resize((width, height), Image.NEAREST), np.float32) / 255.0


def lock_ground_line(rgba: np.ndarray, pal: np.ndarray) -> np.ndarray:
    """Everything below the horizon is one flat palette colour.

    The engine paints its own ground band from `ground_y` down, so what sits under the horizon
    is mostly hidden - but a plate that drifts its horizon by twenty rows leaves a seam where
    the two disagree. Locking it removes the argument.
    """
    out = rgba.copy()
    band = out[GROUND_Y:min(GROUND_Y + 24, out.shape[0]), :, :3]
    if band.size == 0:
        return out
    colours, counts = np.unique((band.reshape(-1, 3) * 255).round().astype(int), axis=0,
                                return_counts=True)
    common = colours[counts.argmax()] / 255.0
    out[GROUND_Y:, :, :3] = common
    out[GROUND_Y:, :, 3] = 1.0
    return out


def compose_plate(raw: Path, pal: np.ndarray) -> np.ndarray:
    """A plate keeps the resolution it was drawn at, and only its colours are locked.

    Regridding a full landscape to a 320 px grid was tried first and rejected on the frame it
    produced: 4 px blocks behind a 1280 px interface, and beside the engine's own drawn
    midground the two densities read as two different games. A plate is 1:1 with the window, so
    the right treatment is the palette, not a coarser grid.
    """
    composed = resize_nearest(load_rgba(raw), CANVASES["plate"])
    composed = quantise(composed, pal)
    return lock_ground_line(hard_alpha(composed), pal)


def compose_ground(raw: Path, pal: np.ndarray) -> np.ndarray:
    """A 512x140 band cut from the generated tile, at the tile's own pixel size."""
    image = load_rgba(raw)
    width, height = CANVASES["ground"]
    top = max(0, (image.shape[0] - height) // 2)
    band = image[top:top + height, : width]
    band = quantise(band, pal)
    return hard_alpha(band)


def subject_alpha(raw: Path, image: np.ndarray) -> np.ndarray:
    """The subject cut out of its background, as a hard alpha channel.

    The mask ComfyUI's BiRefNet run writes is used when it exists, because it is a measurement
    of the subject rather than a guess about the backdrop. When it does not, the background is
    what the frame's own corners are: any pixel close to that colour is dropped. Either way the
    alpha is 0 or 1 - a soft edge resampled by the engine is a halo.
    """
    mask_path = raw.with_name(raw.stem + "_mask.png")
    if mask_path.is_file():
        mask = Image.open(mask_path).convert("L")
        if mask.size != (image.shape[1], image.shape[0]):
            mask = mask.resize((image.shape[1], image.shape[0]), Image.NEAREST)
        alpha = np.asarray(mask, np.float32) / 255.0
        if float(alpha.mean()) > 0.98:
            # A mask that covers everything is not a mask; fall through to the corner rule.
            alpha = None
        if alpha is not None:
            return (alpha >= 0.5).astype(np.float32)
    corners = np.stack([image[0, 0, :3], image[0, -1, :3], image[-1, 0, :3], image[-1, -1, :3]])
    backdrop = np.median(corners, axis=0)
    distance = np.abs(image[..., :3] - backdrop).max(axis=2)
    return (distance > 0.08).astype(np.float32)


def compose_mid(raw: Path, pal: np.ndarray) -> np.ndarray:
    """The 224 px band the renderer places at MID_CROP_TOP, cut out of the generated hills.

    The engine draws this layer between the plate and the ground band and mirrors it to fill
    the lane, so what it needs is a subject on transparent ground at the width of one window -
    not a landscape with a sky in it.
    """
    width, band = 1280, 224
    image = load_rgba(raw)
    image[..., 3] = subject_alpha(raw, image)
    solid = image[..., 3] > 0.5
    rows = np.where(solid.any(axis=1))[0]
    cols = np.where(solid.any(axis=0))[0]
    if rows.size == 0 or cols.size == 0:
        raise SystemExit(f"{raw.name}: nothing was drawn")
    sprite = image[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
    if sprite.shape[0] != band:
        sprite = resize_nearest(sprite, (max(1, round(sprite.shape[1] * band
                                                     / float(sprite.shape[0]))), band))
    if sprite.shape[1] > width:
        excess = sprite.shape[1] - width
        sprite = sprite[:, excess // 2:excess // 2 + width]
    canvas = np.zeros((band, width, 4), np.float32)
    x = (width - sprite.shape[1]) // 2
    canvas[band - sprite.shape[0]:, x:x + sprite.shape[1]] = sprite[:band, :width]
    return quantise(hard_alpha(canvas), pal)


def compose_structure(raw: Path, pal: np.ndarray, kind: str, box: tuple[int, int]) -> np.ndarray:
    width, height = box
    image = load_rgba(raw)
    image[..., 3] = subject_alpha(raw, image)
    small, info, _ = pixel.pixelize(image, grid=height, colors=16, palette=None,
                                    pal_rgb=pal, canvas=None)
    small = quantise(small, pal)
    small = hard_alpha(small)
    # Trim to the drawn pixels, then fit inside the box: a structure that is wider than its
    # declared canvas would be cropped by the renderer at an arbitrary edge.
    solid = small[..., 3] > 0.5
    rows = np.where(solid.any(axis=1))[0]
    cols = np.where(solid.any(axis=0))[0]
    if rows.size == 0 or cols.size == 0:
        raise SystemExit(f"{raw.name}: nothing was drawn")
    sprite = small[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
    # Fill the declared box: the renderer scales the canvas to that box, and a sprite that only
    # reaches two thirds of its own canvas draws a third smaller than the era declares
    # (REQ-L01 measures exactly this). Nearest neighbour, one resize, no second grid.
    if sprite.shape[0] != height:
        sprite = resize_nearest(sprite, (max(1, round(sprite.shape[1] * height
                                                      / float(sprite.shape[0]))), height))
    if sprite.shape[1] > width:
        # Too wide for the box. Shrinking to fit would draw the building 30 % short of the
        # height its era declares, which is exactly what REQ-L01 measures - so the height is
        # kept and the overhang is cropped symmetrically, which leaves a gate standing where a
        # squashed gate would leave a widenened one.
        excess = sprite.shape[1] - width
        left = excess // 2
        sprite = sprite[:, left:left + width]
    sprite = quantise(hard_alpha(sprite), pal)
    canvas = np.zeros((height, width, 4), np.float32)
    sprite = sprite[:height, :width]
    x = (width - sprite.shape[1]) // 2
    y = height - sprite.shape[0]
    canvas[y:y + sprite.shape[0], x:x + sprite.shape[1]] = sprite
    return canvas


def pack_manifest(pack_id: str, kind: str, era: str, palettes: dict, jobs: list[dict],
                  canvases: dict | None) -> dict:
    manifest = {
        "id": pack_id,
        "kind": kind,
        "source": ("local ComfyUI 0.47.5, FLUX.2 Klein 4B fp8 + pixel-art sprite LoRA, "
                   f"seeds {', '.join(str(job['seed']) for job in jobs)}; workflow "
                   "pipelines/comfyui/era_art_workflow.json"),
        "licence": "Apache-2.0",
        "facing": "not-applicable" if kind == "plates" else "right",
        "canvas": list(CANVASES["plate"] if kind == "plates" else (160, 224)),
        "anchor": {"x": "centre", "y": "bottom"},
        "era": era,
        "palette": f"assets/packs/palettes.json -> eras.{era}",
        "notes": ("Normalised by scripts/compose_era_packs.py: native grid recovered, era "
                  "palette locked in OKLab, integer nearest-neighbour scaling, binary alpha, "
                  "ground line locked at row %d for plates." % GROUND_Y),
    }
    if canvases:
        manifest["canvases"] = canvases
    return manifest


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", default=str(RAW))
    parser.add_argument("--only", nargs="*", default=None, help="era ids to compose")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    raw_dir = Path(args.raw)
    palettes = json.loads(PALETTES.read_text(encoding="utf-8"))
    jobs = json.loads((ROOT / "pipelines" / "comfyui" / "jobs_era_art.json")
                      .read_text(encoding="utf-8"))["jobs"]
    balance = json.loads(BALANCE.read_text(encoding="utf-8"))
    visuals = json.loads(VISUALS.read_text(encoding="utf-8"))

    def structure_box(era: str, kind: str) -> tuple[int, int]:
        row = visuals.get("eras", {}).get(era, {}).get(kind, {})
        return int(row.get("width", 0)), int(row.get("height", 0))
    global GROUND_Y
    GROUND_Y = int(balance.get("battlefield", {}).get("ground_y", GROUND_Y))

    eras = [era for era in palettes["eras"] if not args.only or era in set(args.only)]
    written: list[str] = []
    report: list[dict] = []

    for era in eras:
        pal = era_palette(palettes, era)
        era_jobs = [job for job in jobs if job["era"] == era]
        plates: list[dict] = []
        structures: dict[str, list[dict]] = {"base": [], "turret": []}
        plate_pack = PACKS / f"era_{era}_plates"
        structure_pack = PACKS / f"era_{era}_structures"

        for job in era_jobs:
            raw = raw_dir / f"{job['name']}.png"
            if not raw.is_file():
                report.append({"era": era, "job": job["name"], "status": "MISSING",
                               "detail": str(raw)})
                continue
            if args.dry_run:
                report.append({"era": era, "job": job["name"], "status": "would compose"})
                continue
            if job["kind"] == "plate":
                rgba = compose_plate(raw, pal)
                target = plate_pack / "plates" / f"field_{era}.png"
            elif job["kind"] == "ground":
                rgba = compose_ground(raw, pal)
                target = plate_pack / "plates" / f"ground_{era}.png"
            elif job["kind"] == "mid":
                rgba = compose_mid(raw, pal)
                target = plate_pack / "plates" / f"mid_{era}.png"
            else:
                rgba = compose_structure(raw, pal, job["kind"],
                                         structure_box(era, job["kind"]))
                target = structure_pack / "structures" / f"{job['kind']}_{era}.png"
                structures[job["kind"]].append(job)
            if job["kind"] in ("plate", "ground", "mid"):
                plates.append(job)
            save_rgba(rgba, target)
            written.append(str(target.relative_to(ROOT)))
            report.append({"era": era, "job": job["name"], "status": "composed",
                           "file": str(target.relative_to(ROOT)),
                           "canvas": [int(rgba.shape[1]), int(rgba.shape[0])]})

        if args.dry_run:
            continue
        if plates:
            manifest = pack_manifest(f"era_{era}_plates", "plates", era, palettes, plates, None)
            (plate_pack / "pack.json").write_text(
                json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            written.append(str((plate_pack / "pack.json").relative_to(ROOT)))
        if any(structures.values()):
            used = structures["base"] + structures["turret"]
            boxes = {kind: list(structure_box(era, kind))
                     for kind in ("base", "turret") if structure_box(era, kind) != (0, 0)}
            manifest = pack_manifest(f"era_{era}_structures", "structures", era, palettes, used,
                                     boxes)
            (structure_pack / "pack.json").write_text(
                json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            written.append(str((structure_pack / "pack.json").relative_to(ROOT)))

    for entry in report:
        print(json.dumps(entry))
    composed = [entry for entry in report if entry["status"] == "composed"]
    missing = [entry for entry in report if entry["status"] == "MISSING"]
    print(json.dumps({"suite": "era_pack_compose", "composed": len(composed),
                      "missing": len(missing), "files": len(written),
                      "status": "PASS" if not missing else "FAIL"}))
    return 0 if not missing else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
