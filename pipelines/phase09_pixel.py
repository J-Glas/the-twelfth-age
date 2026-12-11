"""Put the three era backdrops and the menu cover on one crisp pixel grid.

The owner locked "Pixel Art Everywhere": a 1280 px plate painted at one pixel per window pixel
is a landscape behind sprites drawn from 16 px art, and the two densities read as two games.
This pass re-grids the winning plate, midground band, ground tile and menu cover onto a fixed
block, locks every colour of the era art to the era's sixteen, and blows the result back up
with nearest-neighbour - so the picture is drawn on a grid the engine never interpolates across.

The order of operations is the whole contract:

1. **One colour per block.** Each block of `BLOCK` x `BLOCK` window pixels becomes one art
   pixel, averaged in premultiplied space: a cut-out's transparent black must not be averaged
   into the colour of the pixels that are actually there, or every silhouette gets a dark rim.
2. **A locked palette.** Era art is snapped to `assets/packs/palettes.json` in OKLab, the same
   rule `scripts/compose_era_packs.py` applies. The menu cover carries all three eras at once,
   so no single era palette applies to it; it is reduced by median cut with dithering off, which
   keeps the colours the drawing already has instead of a ramp this repository would invent.
3. **Binary alpha.** 0 or 255. A soft edge resampled by the engine is a halo.
4. **Integer scaling only.** The result is resized back to the canvas the engine draws with
   using NEAREST, so every art pixel is exactly `BLOCK` x `BLOCK` window pixels and no block
   ever straddles a boundary.

What it does not do: it draws nothing. Every pixel it writes is a pixel that was already in the
frame, or one of the sixteen the era declares.

Why a separate pass instead of a change to `compose_era_packs.py`: the plate the game draws is
not always the one this repository composed - a pack staged under `assets/packs/era_*_plates/`
wins over every phase. This pass reads whichever plate won, so the grid is applied to the art
that is on screen rather than to the art that was expected.

Usage:
    tools/venv/Scripts/python.exe pipelines/phase09_pixel.py [--block N] [--dry-run]
                                                            [--report FILE]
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

PACKS = ROOT / "assets" / "packs"
PALETTES = PACKS / "palettes.json"
OUT = ROOT / "assets" / "phase09"
MANIFEST = OUT / "phase09_manifest.json"
MENU_SOURCE = ROOT / "assets" / "phase05" / "ui" / "menu_keyart.png"

## The eras the beta ships, in the order `game/data/ages.json` declares them.
ERAS = ("mythic_dawn", "arcane_empire", "orbital")

## The canvases the engine already draws with. A plate is one window, the midground is the band
## the renderer places at `MID_CROP_TOP`, and the ground band is a 512x140 tile repeated along
## the lane. `game/tests/scene_smoke.gd` measures all three.
CANVASES = {
    "field": (1280, 720),
    "mid": (1280, 224),
    "ground": (512, 140),
    "menu": (1280, 720),
}

## Art pixels per window pixel. The units are drawn from 16 px art at roughly three window
## pixels per art pixel, so four puts the backdrop on the same density without inventing a
## fraction: 1280 / 4 = 320 art pixels across the window, which is a readable pixel-art plate.
BLOCK = 4

## Colours the menu cover is reduced to. It is not era art, so it is not locked to an era
## palette; 32 is enough for a set of dark silhouettes on a warm sky and few enough that the
## cover reads as a drawing rather than as a photograph.
MENU_COLOURS = 32


def source_dirs(era: str) -> list[Path]:
    """Where a plate can come from, in the order the sync applies them.

    A staged pack wins over every phase and a later phase wins over an earlier one, so the pass
    reads the file the game will draw. Anything else would grid art that is not on screen.
    """
    return [
        PACKS / f"era_{era}_plates" / "plates",
        ROOT / "assets" / "phase08" / "battlefield",
        ROOT / "assets" / "phase07" / "battlefield",
        ROOT / "assets" / "phase06" / "battlefield",
        ROOT / "assets" / "phase05" / "battlefield",
    ]


def source_for(name: str, era: str) -> Path | None:
    for directory in source_dirs(era):
        candidate = directory / f"{name}_{era}.png"
        if candidate.is_file():
            return candidate
    return None


def load_rgba(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGBA"), np.float32) / 255.0


def reduce_blocks(rgba: np.ndarray, block: int) -> tuple[np.ndarray, np.ndarray]:
    """One colour and one coverage per block, averaged in premultiplied space."""
    height, width = rgba.shape[0] // block, rgba.shape[1] // block
    alpha = rgba[..., 3]
    premultiplied = np.concatenate([rgba[..., :3] * alpha[..., None], alpha[..., None]], axis=2)
    blocks = premultiplied[:height * block, :width * block].reshape(
        height, block, width, block, 4).mean(axis=(1, 3))
    coverage = blocks[..., 3]
    colour = np.where(coverage[..., None] > 0.0,
                      blocks[..., :3] / np.maximum(coverage[..., None], 1e-6), 0.0)
    return np.clip(colour, 0.0, 1.0), np.clip(coverage, 0.0, 1.0)


def lock_palette(colour: np.ndarray, pal: np.ndarray) -> np.ndarray:
    """Every colour snapped to the era's sixteen, matched in OKLab like the pack composer."""
    index = pixel.nearest(colour.reshape(-1, 3), pal)
    return pal[index].reshape(colour.shape)


def median_cut(colour: np.ndarray, coverage: np.ndarray, count: int) -> np.ndarray:
    """The grid reduced to `count` colours taken from the drawing, no dither.

    Median cut answers with colours that are already in the image's own histogram, so the cover
    is reduced to its own palette rather than to a ramp nobody chose. Dithering is off on
    purpose: a dithered pixel is noise once it is four window pixels wide.
    """
    solid = coverage >= 0.5
    if not solid.any():
        return colour
    flat = (np.clip(colour, 0.0, 1.0) * 255.0).round().astype(np.uint8)
    strip = Image.fromarray(flat.reshape(-1, 1, 3), "RGB")
    reduced = strip.quantize(colors=count, method=Image.MEDIANCUT, dither=Image.NONE)
    quantised = np.asarray(reduced.convert("RGB"), np.float32).reshape(colour.shape) / 255.0
    return np.where(solid[..., None], quantised, 0.0)


def compose(colour: np.ndarray, coverage: np.ndarray, size: tuple[int, int]) -> Image.Image:
    """Blow the one-colour-per-block grid back up with nearest-neighbour."""
    solid = coverage >= 0.5
    small = np.concatenate([np.where(solid[..., None], colour, 0.0),
                            solid.astype(np.float32)[..., None]], axis=2)
    image = Image.fromarray((small * 255.0).round().astype(np.uint8), "RGBA")
    return image.resize(size, Image.NEAREST)


def compose_era(name: str, era: str, pal: np.ndarray, block: int) -> Image.Image | None:
    source = source_for(name, era)
    if source is None:
        return None
    colour, coverage = reduce_blocks(load_rgba(source), block)
    return compose(lock_palette(colour, pal), coverage, CANVASES[name])


def compose_menu(block: int) -> Image.Image | None:
    if not MENU_SOURCE.is_file():
        return None
    colour, coverage = reduce_blocks(load_rgba(MENU_SOURCE), block)
    return compose(median_cut(colour, coverage, MENU_COLOURS), coverage, CANVASES["menu"])


def write(image: Image.Image, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target, optimize=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--block", type=int, default=BLOCK)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--report", default=None)
    args = parser.parse_args(argv)
    if args.block < 2:
        print("block must be at least 2", file=sys.stderr)
        return 1

    palettes = json.loads(PALETTES.read_text(encoding="utf-8"))
    written: list[dict] = []
    missing: list[str] = []
    sources: dict[str, str] = {}

    # One record per file the game draws, in the order the eras are declared.
    jobs: list[tuple[str, str, str, Path | None, tuple[int, int]]] = []
    for era in ERAS:
        for name in ("field", "mid", "ground"):
            jobs.append((f"battlefield/{name}_{era}.png", name, era, source_for(name, era),
                         CANVASES[name]))
    jobs.append(("ui/menu_keyart.png", "menu", "",
                 MENU_SOURCE if MENU_SOURCE.is_file() else None, CANVASES["menu"]))

    for relative, name, era, source, size in jobs:
        if source is None:
            missing.append(relative)
            continue
        if name == "menu":
            image = compose_menu(args.block)
        else:
            pal = pixel.palette_colours(palettes["eras"][era]["colours"])
            image = compose_era(name, era, pal, args.block)
        if image is None:
            missing.append(relative)
            continue
        sources[relative] = source.relative_to(ROOT).as_posix()
        if not args.dry_run:
            write(image, OUT / relative)
        written.append({"file": (OUT / relative).relative_to(ROOT).as_posix(),
                        "canvas": list(size), "block": args.block, "source": sources[relative]})

    if not args.dry_run and written:
        manifest = {
            "_about": (
                "Generated by pipelines/phase09_pixel.py. Do not edit by hand: the files beside "
                "this manifest are the winning plate, midground band, ground tile and menu cover "
                "re-gridded onto one pixel block, with the era art locked to the era palette. "
                "Every entry is PROVISIONAL until a person accepts it."),
            "provenance": {
                "origin": "local_pixel_regrid",
                "block": args.block,
                "palette": ("assets/packs/palettes.json -> eras.<era> for era art; median cut "
                            f"({MENU_COLOURS} colours, no dither) for the menu cover"),
                "sources": sources,
            },
            "files": written,
        }
        MANIFEST.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n",
                            encoding="utf-8")

    for entry in written:
        print(json.dumps({"pixel": entry["file"], "canvas": entry["canvas"],
                          "block": entry["block"]}))
    if args.report:
        Path(args.report).write_text(
            json.dumps({"written": written, "missing": missing}, indent=1) + "\n",
            encoding="utf-8")
    print(json.dumps({"suite": "pixel_grid", "files": len(written), "missing": missing,
                      "block": args.block, "status": "PASS" if not missing else "FAIL"}))
    return 0 if not missing else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
