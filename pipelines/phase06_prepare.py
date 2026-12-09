#!/usr/bin/env python3
"""Phase 06 prepare - stage the externally generated battlefield batch for the game.

The batch was produced outside this project by the independent art studio working on Age
Evolution and delivered as `age-evolution-art/manifests/batch01_battlefields_READY.json`,
five illustrated 1280x720 backdrops and five transparent 1280x720 midground layers. The
delivery cannot be regenerated here - its generator is a hosted service with a quota - so the
originals are committed under `assets/source/phase06/` and this script is the only thing that
reads them. It writes into `assets/phase06/`, never into `game/`:
`scripts/sync_game_assets.py` remains the one path from `assets/` into the Godot project (D50).

What it does, per era, with a number recorded for each step:

  field  validated as exactly the battlefield the rules declare (1280x720), then a
         readability pass. The delivery's lane sits on `ground_y` like the brief asked, but
         its bodies would read at only 8-22 luma against the art, so everything from the
         stage line down is pulled towards one dark tone until the measured separation from a
         unit sprite clears `DELTA_L_TARGET`. The sky and the midground above the stage are
         left alone: that is the picture, and the units do not stand in it.
  mid    the white sky that was keyed out at delivery left near-white residue inside the
         shapes (7.3% of the futuristic layer was opaque white). Every near-white pixel is
         keyed out here too, so a hole shows the plate behind it instead of glowing, and the
         layer is cropped to the band that is actually drawn - the part below the ground band
         would be covered by the ground tile anyway. Cropping is worth 64% of its texture.
  ground derived from the plate's own band below `ground_y`, mirror-halved so the seam does
         not exist. Taking it from the plate it sits under is why the two read as one
         material; an unrelated tile needs a tone correction and never matches exactly.

Every output is a CANDIDATE and the manifest says `PROVISIONAL` for each: nothing here
approves art (D17). The provenance of the delivery - studio, generator, source hash - is
copied into the manifest, because art that cannot be regenerated has to carry its history.

Usage:
  tools/venv/Scripts/python.exe pipelines/phase06_prepare.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from PIL import ImageFilter

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "assets" / "source" / "phase06"
OUT = ROOT / "assets" / "phase06"
REPORT = ROOT / "reports" / "phase06_prepare.json"
BALANCE = json.loads((ROOT / "game" / "data" / "balance.json").read_text(encoding="utf-8"))

FIELD_W = int(BALANCE["battlefield"]["width"])
FIELD_H = int(BALANCE["battlefield"]["height"])
GROUND_Y = int(BALANCE["battlefield"]["ground_y"])
UNIT_HEIGHT = int(BALANCE["battlefield"]["unit_display_height"])
## How far above the ground line the game's ground band starts (`GROUND_BAND_LIFT` in
## battlefield_background.gd). From here down the plate is covered by the ground tile, so this
## is also where the plate's own contrast stops mattering.
GROUND_BAND_TOP = GROUND_Y - 28

ERAS = ["stone", "classical", "medieval", "industrial", "futuristic"]

## The one unit sprite each era's bodies are drawn from, used to measure readability. The
## mean luma of its opaque pixels is the tone a background has to separate itself from.
UNIT_FOR_ERA = {
    "stone": "prehistoric_melee",
    "classical": "classical_spearman",
    "medieval": "medieval_knight",
    "industrial": "industrial_rifle",
    "futuristic": "futuristic_scout",
}

## Readability target: mean luma separation between a unit body and the art behind it, in the
## band a body actually stands in. The delivery measured 8.0 (classical) to 21.5 (medieval)
## as delivered, which is camouflage; `DELTA_L_FLOOR` is where a body stops separating from
## its back at all. The target is deliberately modest: it is the smallest separation that
## reads, because every gram of extra pull is art the stage loses.
DELTA_L_TARGET = 28.0
DELTA_L_FLOOR = 24.0

## The dark tone the stage is pulled towards, and how hard it is allowed to pull. The ramp
## starts above the tallest body so a unit's head already sits on corrected ground, and it
## reaches full strength where the ground tile takes over, so the correction never has to be
## carried by the tile and the floor keeps its own material.
STAGE_TONE = (26, 28, 36)
STAGE_RAMP_TOP = 430
STAGE_WEIGHT_MAX = 0.65
## How quickly the pull arrives: an ease-out, because the band a body stands in is nearer the
## ramp's start than its end and an even ramp would under-correct there.
STAGE_EASE = 0.5
## After the ground band's top edge the pull fades out, so a plate drawn without a tile under
## it does not show a step at the equator.
STAGE_TAPER_PX = 12

## Near-white pixels the delivery left opaque inside the shapes. Above this threshold the
## pixel is keying residue, not a drawn highlight.
WHITE_KEY = 236

## The band of a midground layer that is actually drawn: from above the tallest content in
## any era (372) to just past the ground line, where the ground tile takes over. The game
## asserts the shipped layer is exactly this tall, so the two cannot drift apart silently.
MID_CROP_TOP = 340
MID_CROP_BOTTOM = GROUND_Y - 16
MID_SIZE = (FIELD_W, MID_CROP_BOTTOM - MID_CROP_TOP)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_delivery_manifest() -> dict:
    path = SOURCE / "batch01_battlefields_READY.json"
    if not path.is_file():
        raise SystemExit(f"missing delivery manifest: {path.relative_to(ROOT)}")
    return json.loads(path.read_text(encoding="utf-8"))


def validate(manifest: dict) -> list[dict]:
    """Check the delivery against what it promises, and return one row per asset.

    A promise that is not met is fatal here rather than later: an art file that arrives at
    the wrong size would be silently resampled by the game and the brief's ground line would
    stop being the ground line.
    """
    rows: list[dict] = []
    for asset in manifest.get("assets", []):
        relative = asset.get("filename", "")
        path = SOURCE / relative
        if not path.is_file():
            raise SystemExit(f"delivered asset missing: {relative}")
        image = Image.open(path)
        image.load()
        promised = tuple(int(v) for v in asset.get("dimensions", []))
        if image.size != promised:
            raise SystemExit(f"{relative}: {image.size} on disk, {promised} promised")
        if image.size != (FIELD_W, FIELD_H):
            raise SystemExit(f"{relative}: {image.size}, the battlefield is {FIELD_W}x{FIELD_H}")
        transparent = bool(asset.get("transparent", False))
        if transparent and image.mode not in ("RGBA", "LA"):
            raise SystemExit(f"{relative}: promised transparent, delivered {image.mode}")
        if not transparent and image.mode not in ("RGB", "L"):
            raise SystemExit(f"{relative}: promised opaque, delivered {image.mode}")
        rows.append({
            "filename": relative,
            "era": asset.get("era", ""),
            "transparent": transparent,
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
            "mode": image.mode,
            "dimensions": list(image.size),
            "provenance": asset.get("provenance", ""),
        })
    if len(rows) != len(ERAS) * 2:
        raise SystemExit(f"expected {len(ERAS) * 2} assets, the manifest lists {len(rows)}")
    return rows


def by_kind(rows: list[dict], kind: str) -> dict[str, dict]:
    return {row["era"]: row for row in rows
            if row["filename"].endswith(f"{kind}_{row['era']}.png")}


def unit_luma(era: str) -> float:
    """Mean luma of the opaque pixels of the era's idle unit frame."""
    frame = ROOT / "game" / "assets" / "units" / UNIT_FOR_ERA[era] / "idle" / "blue" / "idle_00.png"
    if not frame.is_file():
        raise SystemExit(f"missing unit frame to measure readability against: {frame.name}")
    image = Image.open(frame).convert("RGBA")
    alpha = np.asarray(image)[..., 3]
    grey = np.asarray(image.convert("L"), np.float32)
    return float(grey[alpha > 200].mean())


def readability_pass(plate: Image.Image, unit: float) -> tuple[Image.Image, dict]:
    """Pull the stage down until a body separates from it, and measure the result.

    The weight eases out from `STAGE_RAMP_TOP` and reaches full strength at the top edge of
    the ground band, so the band a body stands in is corrected while the ground the game draws
    from the plate stays the plate's own material.
    """
    original = np.asarray(plate.convert("RGB"), np.float32)
    tone = np.array(STAGE_TONE, np.float32)
    band_top = GROUND_BAND_TOP
    span = max(band_top - STAGE_RAMP_TOP, 1)

    def weights(weight_max: float) -> np.ndarray:
        weight = np.zeros(original.shape[0], np.float32)
        for y in range(STAGE_RAMP_TOP, weight.shape[0]):
            if y < band_top:
                ramp = min(1.0, (y - STAGE_RAMP_TOP) / span) ** STAGE_EASE
                weight[y] = weight_max * ramp
            else:
                weight[y] = weight_max * max(0.0, 1.0 - (y - band_top) / STAGE_TAPER_PX)
        return weight

    def blend(weight_max: float) -> np.ndarray:
        w = weights(weight_max)
        return original * (1.0 - w[:, None, None]) + tone * w[:, None, None]

    def separation(arr: np.ndarray) -> float:
        grey = arr @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        return float(abs(unit - grey[GROUND_Y - UNIT_HEIGHT:band_top].mean()))

    # The smallest pull that clears the target, so the picture keeps as much of itself as it
    # can. A plate already above the target is not touched at all.
    chosen = 0.0
    arr = original
    if separation(original) < DELTA_L_TARGET:
        chosen = STAGE_WEIGHT_MAX
        arr = blend(chosen)
        for candidate in np.linspace(0.05, STAGE_WEIGHT_MAX, 49):
            attempt = blend(float(candidate))
            if separation(attempt) >= DELTA_L_TARGET:
                chosen, arr = float(candidate), attempt
                break

    result = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    grey = np.asarray(result.convert("L"), np.float32)
    band = grey[GROUND_Y - UNIT_HEIGHT:band_top]
    floor = np.asarray(plate.convert("L"), np.float32)[GROUND_Y:]
    delta = float(abs(unit - band.mean()))
    stats = {
        "unit_luma": round(unit, 1),
        "band_luma": round(float(band.mean()), 1),
        "band_detail_std": round(float(band.std()), 1),
        "delta_l": round(delta, 1),
        "ground_band_luma": round(float(floor.mean()), 1),
        "delta_l_floor": round(float(abs(unit - floor.mean())), 1),
        "darken_weight": round(chosen, 3),
        "readable": bool(delta >= DELTA_L_FLOOR),
        "targets": {"delta_l_target": DELTA_L_TARGET, "delta_l_floor": DELTA_L_FLOOR},
    }
    return result, stats


def seamless_from_band(plate: Image.Image) -> tuple[Image.Image, dict]:
    """The ground band of the plate, mirror-halved into a tile that has no seam.

    The left column of the tile and its right column are the same column of the source, so
    the seam is not small - it does not exist. Measured below rather than claimed.

    The band is taken from the plate *before* the readability pass: the pull is there to
    separate bodies from what stands behind them, and the floor they stand on is not behind
    them. Taking it from the corrected plate instead would sink the floor into the darkening.
    """
    band = plate.crop((0, GROUND_Y, FIELD_W, FIELD_H))
    half = band.resize((256, 256), Image.LANCZOS)
    tile = Image.new("RGB", (512, 256))
    tile.paste(half, (0, 0))
    tile.paste(half.transpose(Image.FLIP_LEFT_RIGHT), (256, 0))
    arr = np.asarray(tile, np.float32)
    seam = float(np.abs(arr[:, 0] - arr[:, -1]).mean())
    interior = float(np.abs(np.diff(arr, axis=1)).mean())
    stats = {
        "source_px": [band.width, band.height],
        "size_px": [tile.width, tile.height],
        "method": "mirror-halved-from-plate-band",
        "seam_energy_x": round(seam, 2),
        "interior_energy": round(interior, 2),
        "seamless": bool(seam < 1.0),
        "mean_luma": round(float(np.asarray(tile.convert("L"), np.float32).mean()), 1),
    }
    return tile, stats


def key_white(layer: Image.Image) -> tuple[Image.Image, dict]:
    """Key the near-white sky residue out of a delivered midground layer.

    The delivery was produced by keying a white sky, which leaves the pixels the key did not
    reach: near-white areas fully enclosed by drawn content (inside arches, between
    buildings). Left in, they read as blown-out holes against a dusk plate. Keyed out, the
    plate shows through the gap, which is what a midground layer means.

    The edge is then feathered by one pixel: a hard alpha step against a bright neighbour
    shows as a white rim on every silhouette.
    """
    rgba = layer.convert("RGBA")
    arr = np.asarray(rgba).astype(np.int16)
    rgb = arr[..., :3]
    alpha = arr[..., 3]

    white = (rgb.min(axis=2) >= WHITE_KEY) & (alpha > 0)
    removed = int(white.sum())
    before_opaque = float((alpha > 0).mean())

    arr[..., 3] = np.where(white, 0, alpha)
    keyed = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")

    # Feather the alpha edge so the remaining bright pixels do not sit on a hard step.
    a = keyed.split()[3].filter(ImageFilter.MinFilter(3))
    a = a.filter(ImageFilter.GaussianBlur(0.6))
    keyed.putalpha(a)

    arr2 = np.asarray(keyed)
    stats = {
        "white_pixels_keyed": removed,
        "white_fraction_of_frame": round(removed / float(arr.shape[0] * arr.shape[1]), 4),
        "opaque_before": round(before_opaque, 4),
        "opaque_after": round(float((arr2[..., 3] > 0).mean()), 4),
    }
    return keyed, stats


def main() -> int:
    delivery = load_delivery_manifest()
    rows = validate(delivery)
    fields = by_kind(rows, "field")
    mids = by_kind(rows, "mid")
    for era in ERAS:
        if era not in fields:
            raise SystemExit(f"no delivered backdrop for era {era}")
        if era not in mids:
            raise SystemExit(f"no delivered midground layer for era {era}")

    for sub in ("battlefield",):
        (OUT / sub).mkdir(parents=True, exist_ok=True)

    prepared: dict[str, dict] = {"backdrops": {}, "ground": {}, "midground": {}}

    for era in ERAS:
        unit = unit_luma(era)
        original = Image.open(SOURCE / fields[era]["filename"]).convert("RGB")
        plate, stats = readability_pass(original, unit)
        plate_path = OUT / "battlefield" / f"field_{era}.png"
        plate.save(plate_path, optimize=True)

        tile, tstats = seamless_from_band(original)
        tile_path = OUT / "battlefield" / f"ground_{era}.png"
        tile.save(tile_path, optimize=True)

        layer, lstats = key_white(Image.open(SOURCE / mids[era]["filename"]))
        band = layer.crop((0, MID_CROP_TOP, FIELD_W, MID_CROP_BOTTOM))
        mid_path = OUT / "battlefield" / f"mid_{era}.png"
        band.save(mid_path, optimize=True)

        prepared["backdrops"][era] = {
            "file": plate_path.relative_to(ROOT).as_posix(),
            "source": fields[era]["filename"],
            "source_sha256": fields[era]["sha256"],
            "field_px": [plate.width, plate.height],
            **stats,
        }
        prepared["ground"][era] = {
            "file": tile_path.relative_to(ROOT).as_posix(),
            "derived_from": fields[era]["filename"],
            **tstats,
        }
        prepared["midground"][era] = {
            "file": mid_path.relative_to(ROOT).as_posix(),
            "source": mids[era]["filename"],
            "source_sha256": mids[era]["sha256"],
            "crop_box": [0, MID_CROP_TOP, FIELD_W, MID_CROP_BOTTOM],
            "size_px": [band.width, band.height],
            **lstats,
        }
        print(f"{era:11s} plate delta_l {stats['delta_l']:5.1f} (w {stats['darken_weight']:.2f})"
              f"  tile seam {tstats['seam_energy_x']:4.2f} seamless={tstats['seamless']}"
              f"  mid {band.width}x{band.height} keyed {lstats['white_pixels_keyed']}px")

    unreadable = [era for era, row in prepared["backdrops"].items() if not row["readable"]]
    seam = [era for era, row in prepared["ground"].items() if not row["seamless"]]

    manifest = {
        "_about": "Staged phase 06 art prepared from the studio's delivered batch. CANDIDATE "
                  "only: the game may use these as PROVISIONAL art, and nothing here is "
                  "approved. The delivery itself cannot be regenerated here, so the originals "
                  "are committed under assets/source/phase06 and their hashes are recorded.",
        "status": "CANDIDATE",
        "batch_id": delivery.get("batch_id", ""),
        "delivered_at": delivery.get("generated_at", ""),
        "style": delivery.get("style", ""),
        "provenance": {
            "studio": "Age Evolution Independent Cloud Art Studio",
            "generator": "Nano Banana (Google AI), as declared by the delivery manifest",
            "origin": "external_cloud",
            "regenerable_here": False,
            "delivery_manifest": (SOURCE / "batch01_battlefields_READY.json").relative_to(ROOT).as_posix(),
            "note": "Generated outside this project on a hosted service, unlike the locally "
                    "generated art staged by phase05. Recorded rather than approved: the "
                    "project's art claim and the licence of this generator are an owner "
                    "decision, not a pipeline decision.",
        },
        "field_px": [FIELD_W, FIELD_H],
        "ground_y": GROUND_Y,
        "unit_display_height": UNIT_HEIGHT,
        "readability": {
            "_about": "Every era's body-to-back separation, measured, not asserted.",
            "delta_l_target": DELTA_L_TARGET,
            "delta_l_floor": DELTA_L_FLOOR,
            "unreadable": unreadable,
        },
        "counts": {"backdrops": len(prepared["backdrops"]),
                   "ground": len(prepared["ground"]),
                   "midground": len(prepared["midground"])},
        "seams_open": seam,
        **prepared,
    }
    (OUT / "phase06_manifest.json").write_text(json.dumps(manifest, indent=1) + "\n",
                                               encoding="utf-8")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")

    print(f"\nstaged: {manifest['counts']}")
    if unreadable:
        print(f"WARNING unreadable eras: {', '.join(unreadable)}")
    print(f"manifest: {(OUT / 'phase06_manifest.json').relative_to(ROOT)}")
    return 1 if (unreadable or seam) else 0


if __name__ == "__main__":
    sys.exit(main())
