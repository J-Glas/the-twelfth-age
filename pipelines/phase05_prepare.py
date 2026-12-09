#!/usr/bin/env python3
"""Phase 05 prepare - turn raw generation takes into staged game art.

Generation writes raw takes into `assets/generated/phase05/`. This script is the
only thing that reads them, and it writes into `assets/phase05/`, never into
`game/`: `scripts/sync_game_assets.py` remains the one path from `assets/` into
the Godot project (D50).

What it does, per kind, with a number recorded for each step:

  backdrops  cover-crop to the battlefield the rules use (1280x720), then a
             readability pass: the band below `ground_y` is darkened towards a
             single tone so units read against it, and the whole plate loses a
             little contrast, because a background's job is to sit behind the
             bodies rather than compete with them.
  ground     one seamless tile per era. The take is cut to a square, mirrored
             across the seam and cross-faded, and the result is measured for
             seam energy, so "seamless" is a number rather than a claim.
  structures the BiRefNet cutout is cropped to its alpha bounds, scaled to the
             height the era's row in `game/data/visuals.json` declares, and left
             right-facing; the game mirrors the enemy copy at runtime.
  keyart     the main-menu plate, cover-cropped to 1280x720.

Every output is a CANDIDATE. Nothing here writes an approval: approval is a human
edit in `reports/human_acceptance_phase03.json` (D17).

Usage:
  tools/venv/Scripts/python.exe pipelines/phase05_prepare.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "assets" / "generated" / "phase05"
OUT = ROOT / "assets" / "phase05"
REPORT = ROOT / "reports" / "_p05_environment.json"

ERAS = ["stone", "classical", "medieval", "industrial", "futuristic"]
BALANCE = json.loads((ROOT / "game" / "data" / "balance.json").read_text(encoding="utf-8"))
VISUALS = json.loads((ROOT / "game" / "data" / "visuals.json").read_text(encoding="utf-8"))
FIELD_W = int(BALANCE["battlefield"]["width"])
FIELD_H = int(BALANCE["battlefield"]["height"])
GROUND_Y = int(BALANCE["battlefield"]["ground_y"])

# Readability pass. `ground_tone` is the flat colour the band under the units is
# pulled towards; the fraction is how far it is pulled at the ground line, fading
# to nothing at the bottom of the frame. Chosen so the plate keeps its texture
# while a dark boot still reads against it.
GROUND_TONE = (28, 30, 38)
GROUND_PULL_AT_LINE = 0.34


def cover(path: Path, width: int, height: int) -> Image.Image:
    """Scale to fill, then centre-crop: no stretched horizon, no letterbox."""
    img = Image.open(path).convert("RGB")
    scale = max(width / img.width, height / img.height)
    resized = img.resize((max(width, int(round(img.width * scale))),
                          max(height, int(round(img.height * scale)))), Image.LANCZOS)
    left = (resized.width - width) // 2
    top = (resized.height - height) // 2
    return resized.crop((left, top, left + width, top + height))


def readability_pass(img: Image.Image) -> tuple[Image.Image, dict]:
    """Darken under the ground line so the bodies own the contrast."""
    arr = np.asarray(img, np.float32)
    height = arr.shape[0]
    tone = np.array(GROUND_TONE, np.float32)
    weight = np.zeros(height, np.float32)
    span = max(height - GROUND_Y, 1)
    for y in range(GROUND_Y, height):
        # full pull at the ground line, easing off towards the bottom edge
        weight[y] = GROUND_PULL_AT_LINE * (1.0 - 0.55 * (y - GROUND_Y) / span)
    arr = arr * (1.0 - weight[:, None, None]) + tone[None, None, :] * weight[:, None, None]
    # Two steps above the line, because a plate can be beautiful and still lose a fight with a
    # 108 px body in front of it. First a little less contrast everywhere, then a haze that
    # deepens towards the lane: the near midground is pushed back, the sky keeps its character.
    above = arr[:GROUND_Y]
    grey = above.mean(axis=2, keepdims=True)
    arr[:GROUND_Y] = grey + (above - grey) * 0.86
    haze_top = int(0.52 * GROUND_Y)
    for y in range(haze_top, GROUND_Y):
        progress = (y - haze_top) / max(GROUND_Y - haze_top, 1)
        weight = 0.30 * (progress ** 1.4)
        arr[y] = arr[y] * (1.0 - weight) + tone * weight
    result = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    stats = {
        "lane_haze": {"starts_at_fraction": 0.52, "max_pull": 0.30},
        "mean_luma_above_ground": round(float(np.asarray(result)[:GROUND_Y].mean()), 2),
        "mean_luma_below_ground": round(float(np.asarray(result)[GROUND_Y:].mean()), 2),
        "ground_tone": list(GROUND_TONE),
        "ground_pull_at_line": GROUND_PULL_AT_LINE,
    }
    return result, stats


def seamless_tile(path: Path, width: int = 512, height: int = 256) -> tuple[Image.Image, dict]:
    """A ground band that tiles exactly: the left half, then its mirror.

    Cross-fading a take into itself leaves a faint double image; mirroring leaves none, and a
    mirrored organic surface is not read as a pattern at ground scale. The left column of the
    tile and its right column are the same column of the source, so the seam is not "small" —
    it does not exist. That is measured below rather than claimed.
    """
    img = Image.open(path).convert("RGB")
    side = min(img.width, img.height)
    img = img.crop(((img.width - side) // 2, (img.height - side) // 2,
                    (img.width + side) // 2, (img.height + side) // 2))
    img = img.resize((width // 2, height), Image.LANCZOS)
    tile = Image.new("RGB", (width, height))
    tile.paste(img, (0, 0))
    tile.paste(img.transpose(Image.FLIP_LEFT_RIGHT), (width // 2, 0))
    a = np.asarray(tile, np.float32)
    seam_x = float(np.abs(a[:, 0] - a[:, -1]).mean())
    interior = float(np.abs(np.diff(a, axis=1)).mean())
    stats = {
        "size_px": [tile.width, tile.height],
        "method": "mirror-halved",
        "seam_energy_x": round(seam_x, 2),
        "interior_energy": round(interior, 2),
        "seamless": bool(seam_x < 1.0),
    }
    return tile, stats


def cut_structure(path: Path, target_height: int, target_width: int) -> tuple[Image.Image, dict]:
    """Crop to the alpha bounds and fit inside the footprint the era declares.

    The smaller of the two scales wins, which is the rule battle.gd applies at runtime: a wide
    drawing cannot grow past the width its era declares, and a tall one cannot grow past the
    height. The prepared file is therefore exactly the size the game draws.
    """
    img = Image.open(path).convert("RGBA")
    alpha = np.asarray(img)[..., 3]
    mask = alpha > 16
    if not mask.any():
        raise ValueError(f"{path.name}: empty cutout")
    ys, xs = np.nonzero(mask)
    cropped = img.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
    scale = min(target_height / float(cropped.height), target_width / float(cropped.width))
    small = cropped.resize((max(1, int(round(cropped.width * scale))),
                            max(1, int(round(cropped.height * scale)))), Image.LANCZOS)
    stats = {
        "source_px": [cropped.width, cropped.height],
        "game_px": [small.width, small.height],
        "footprint_px": [target_width, target_height],
        "scale": round(scale, 4),
        "alpha_coverage": round(float(mask.mean()), 4),
        "opaque_fraction_of_crop": round(float((np.asarray(small)[..., 3] > 16).mean()), 4),
    }
    return small, stats


def newest(directory: Path, era: str) -> Path | None:
    if not directory.is_dir():
        return None
    candidates = sorted(p for p in directory.glob(f"{era}_*.png") if not p.name.startswith("_"))
    return candidates[-1] if candidates else None


def main() -> int:
    rows: dict[str, dict] = {"backdrops": {}, "ground": {}, "structures": {}, "keyart": {}}
    for sub in ("battlefield", "structures", "ui"):
        (OUT / sub).mkdir(parents=True, exist_ok=True)

    for era in ERAS:
        raw = newest(GEN / "backdrops", era)
        if raw is None:
            print(f"backdrop {era}: no take, skipped")
            continue
        plate, stats = readability_pass(cover(raw, FIELD_W, FIELD_H))
        dest = OUT / "battlefield" / f"field_{era}.png"
        plate.save(dest, optimize=True)
        rows["backdrops"][era] = {"file": str(dest.relative_to(ROOT)), "source": str(raw.relative_to(ROOT)),
                                  "field_px": [plate.width, plate.height], **stats}
        print(f"backdrop {era:11s} -> {plate.width}x{plate.height}  luma below {stats['mean_luma_below_ground']}")

        raw_tile = newest(GEN / "ground", era)
        if raw_tile is not None:
            tile, tstats = seamless_tile(raw_tile)
            # Match the tile's tone to the plate's own ground where the two meet, so the band
            # under the feet reads as the same material rather than as a second surface.
            plate_arr = np.asarray(plate, np.float32)
            band_top = max(GROUND_Y - 28, 0)
            plate_tone = float(plate_arr[band_top:GROUND_Y].mean())
            tile_tone = max(float(np.asarray(tile, np.float32).mean()), 1.0)
            factor = float(min(max(plate_tone / tile_tone, 0.55), 1.9))
            tile = Image.fromarray(np.clip(np.asarray(tile, np.float32) * factor, 0, 255)
                                   .astype(np.uint8))
            tdest = OUT / "battlefield" / f"ground_{era}.png"
            tile.save(tdest, optimize=True)
            tstats["tone_match"] = {"plate": round(plate_tone, 2), "tile_before": round(tile_tone, 2),
                                    "factor": round(factor, 3)}
            rows["ground"][era] = {"file": str(tdest.relative_to(ROOT)),
                                   "source": str(raw_tile.relative_to(ROOT)), **tstats}
            print(f"ground   {era:11s} seam x {tstats['seam_energy_x']:5.2f} "
                  f"interior {tstats['interior_energy']:5.2f} seamless={tstats['seamless']}"
                  f" ({tstats['method']}), tone x{factor:.2f}")

    for era in ERAS:
        row = VISUALS["eras"][era]
        for kind in ("base", "turret"):
            raw = GEN / "structures" / f"{kind}_{era}.png"
            if not raw.is_file():
                alternatives = sorted((GEN / "structures").glob(f"{kind}_{era}*.png"))
                raw = alternatives[0] if alternatives else None
            if raw is None or not Path(raw).is_file():
                print(f"structure {kind}_{era}: no take, skipped")
                continue
            height = int(row[kind]["height"])
            width = int(row[kind]["width"])
            sprite, stats = cut_structure(Path(raw), height, width)
            dest = OUT / "structures" / f"{kind}_{era}.png"
            sprite.save(dest, optimize=True)
            rows["structures"][f"{kind}_{era}"] = {
                "file": str(dest.relative_to(ROOT)), "source": str(Path(raw).relative_to(ROOT)),
                "kind": kind, "era": era, **stats}
            print(f"structure {kind}_{era:11s} {stats['source_px'][0]}x{stats['source_px'][1]}"
                  f" -> {stats['game_px'][0]}x{stats['game_px'][1]}")

    keyart_raw = newest(GEN / "keyart", "keyart")
    if keyart_raw is not None:
        art = cover(keyart_raw, FIELD_W, FIELD_H)
        art = art.filter(ImageFilter.GaussianBlur(0.0))
        dest = OUT / "ui" / "menu_keyart.png"
        art.save(dest, optimize=True)
        rows["keyart"]["menu"] = {"file": str(dest.relative_to(ROOT)),
                                  "source": str(keyart_raw.relative_to(ROOT)),
                                  "px": [art.width, art.height]}
        print(f"keyart menu -> {art.width}x{art.height}")

    structure_count = len(rows["structures"])
    manifest = {
        "_about": "Staged phase 05 art prepared from local generation takes. CANDIDATE only: "
                  "the game may use these as PROVISIONAL art, and nothing here is approved.",
        "generated_from": str(REPORT.relative_to(ROOT)),
        "field_px": [FIELD_W, FIELD_H],
        "ground_y": GROUND_Y,
        "counts": {"backdrops": len(rows["backdrops"]), "ground": len(rows["ground"]),
                   "structures": structure_count, "keyart": len(rows["keyart"])},
        **rows,
    }
    (OUT / "phase05_manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(f"\nstaged: {manifest['counts']}")
    print(f"manifest: {(OUT / 'phase05_manifest.json').relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
