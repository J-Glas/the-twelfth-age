#!/usr/bin/env python3
"""The structure footprint contract, measured instead of declared.

Why this file exists. Two gates screened structure art and both passed a take that a player
would call undersized or padded:

  1. `pipelines/phase08_import_ready_batches.py` compared the delivery manifest's own
     `rendered_gameplay_size` with its own `target_gameplay_footprint`. Both numbers are
     written by whoever produced the art, so the gate asked the delivery to grade itself.
  2. `game/tests/scene_smoke.gd` compared the *loaded texture's* dimensions with the box.
     Godot serves dimensions from `.godot/imported/`, so a replaced PNG whose import had not
     run since still reported the previous take's size - the measured recipe passed on the
     strength of art that was no longer in the tree.

What the game actually promises. `battle.gd: _add_structure_art` fits a texture into the era's
declared footprint by the smaller of the two ratios and pins the texture's bottom edge to the
ground line:

    scale = min(box_height / texture_height, box_width / texture_width)
    drawn_height = texture_height * scale          # one axis lands exactly on the box

A texture is a canvas, not a drawing: transparent padding is invisible but still costs
footprint. A drawing with a tenth of its canvas empty above the roof renders a tenth shorter
than the era declares, while the fitted-size arithmetic still reports 100 % of the box on the
axis it filled. That is why a delivered take can report "100 % box fill" and still stand on
the field 87 % of the height its neighbours get.

What is measured here, all of it from the delivered bytes:

  `visible`      the alpha bounding box at or above `ALPHA_SOLID`, scaled by the fit ratio:
                 what a player sees, in the footprint's units.
  `fill`         visible height over declared height. This is the vertical contract, and it is
                 the number the old gate was trying to approximate with texture size.
  `padding`      the transparent band on each edge of the delivery, in source pixels.
  `ground`       whether the drawing's lowest opaque row is the canvas's last row. `battle.gd`
                 pins that row to the ground line, so padding below the feet sinks the
                 building into the field.
  `centring`     whether the drawing's horizontal centre matches the canvas's. The sprite is
                 centred on its canvas, never on its ink, so asymmetric side padding pushes
                 the building sideways off its own hit box.
  `width_share`  visible width over declared width. Reported, and bounded only from below and
                 only against a sliver: the five eras legitimately range from a 0.56 to a 0.75
                 aspect, so requiring a share of the *width* would penalise a tall keep.

Readability is not judged here and never should be: `structure_import_check.py` prints the ink
share next to the game's own floor and a human decides.

Usage:
  tools/venv/Scripts/python.exe pipelines/ae_structure_contract.py --self-test
  tools/venv/Scripts/python.exe pipelines/ae_structure_contract.py --measure PATH --box WxH
"""

from __future__ import annotations

import argparse
import io
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image

## What "opaque" means for a silhouette, everywhere in this tree.
ALPHA_SOLID = 128

## Visible drawn height as a share of the footprint the era declares. Unchanged from the
## contract the tree already enforced (`tests/structure_import_check.py`, D74): a tenth of the
## box is left for the label and the health bar that hang above a structure. What changes is
## that it is now measured on visible pixels instead of on the canvas.
MIN_VISIBLE_FILL = 0.90

## A drawing has to sit on the canvas's last row: `battle.gd` pins that row to `ground_y`, so
## any transparent band below the feet is a building sunk into the field.
MAX_BOTTOM_PAD = 0

## The sprite is centred on its canvas, not on its ink, so side padding that differs by more
## than this share of the canvas width slides the building off its own hit box. The delivered
## takes carry a symmetric 2 px border, which is 0.6-1.3 % on the smallest canvases.
MAX_SIDE_IMBALANCE = 0.02

## Below this the delivery is not a building with a different aspect, it is a sliver: the
## narrowest take the five eras are held to is `base_classical` at 0.56 aspect, which still
## renders 57.9 % of its box width. 0.30 is a floor against degenerate art, not a style gate.
MIN_VISIBLE_WIDTH_SHARE = 0.30


@dataclass
class Measurement:
    """What the delivered bytes show, and what the fit makes of it."""

    path: str
    texture: tuple[int, int]
    bbox: tuple[int, int, int, int] | None
    ink: float
    ratio: float
    box: tuple[float, float]
    visible: tuple[float, float] = (0.0, 0.0)
    fitted: tuple[float, float] = (0.0, 0.0)

    @property
    def fill(self) -> float:
        """Visible drawn height over declared height - the vertical contract."""
        return self.visible[1] / self.box[1] if self.box[1] else 0.0

    @property
    def width_share(self) -> float:
        return self.visible[0] / self.box[0] if self.box[0] else 0.0

    @property
    def padding(self) -> tuple[int, int, int, int]:
        """Transparent band on each edge, (top, bottom, left, right) in source pixels."""
        if self.bbox is None:
            return (0, 0, 0, 0)
        w, h = self.texture
        left, top, right, bottom = self.bbox
        return (top, h - 1 - bottom, left, w - 1 - right)

    @property
    def side_imbalance(self) -> float:
        _top, _bottom, left, right = self.padding
        return abs(left - right) / self.texture[0] if self.texture[0] else 0.0

    @property
    def ground_flush(self) -> bool:
        return self.bbox is not None and self.bbox[3] == self.texture[1] - 1

    def summary(self) -> str:
        return (f"{self.path}: canvas {self.texture[0]}x{self.texture[1]}"
                f" box {self.box[0]:.0f}x{self.box[1]:.0f} ratio {self.ratio:.4f}"
                f" visible {self.visible[0]:.1f}x{self.visible[1]:.1f}"
                f" fill {self.fill * 100:.1f}% width {self.width_share * 100:.1f}%"
                f" padding {self.padding} ground_flush {self.ground_flush}")


def measure(source: str | Path | bytes | Image.Image, box: tuple[float, float]) -> Measurement:
    """Fit `source` into `box` exactly as `battle.gd` does, and measure the visible pixels."""
    if isinstance(source, Image.Image):
        image, name = source.convert("RGBA"), "<memory>"
    elif isinstance(source, bytes):
        image, name = Image.open(io.BytesIO(source)).convert("RGBA"), "<bytes>"
    else:
        path = Path(source)
        image, name = Image.open(path).convert("RGBA"), str(path)
    width, height = image.size
    alpha = np.array(image)[:, :, 3]
    solid = alpha >= ALPHA_SOLID
    ratio = min(box[1] / height, box[0] / width) if width and height else 0.0
    result = Measurement(path=name, texture=(width, height), bbox=None,
                         ink=float(solid.mean()) if solid.size else 0.0,
                         ratio=ratio, box=(float(box[0]), float(box[1])),
                         fitted=(width * ratio, height * ratio))
    if not solid.any():
        return result
    rows = np.where(solid.any(axis=1))[0]
    cols = np.where(solid.any(axis=0))[0]
    result.bbox = (int(cols[0]), int(rows[0]), int(cols[-1]), int(rows[-1]))
    result.visible = ((result.bbox[2] - result.bbox[0] + 1) * ratio,
                      (result.bbox[3] - result.bbox[1] + 1) * ratio)
    return result


def verdicts(m: Measurement) -> list[tuple[bool, str, str]]:
    """The contract, as (ok, what, detail) rows. Every row is a measurement, not an opinion."""
    top, bottom, left, right = m.padding
    return [
        (m.bbox is not None, "the delivery has an opaque silhouette",
         f"nothing at or above alpha {ALPHA_SOLID}, ink {m.ink:.4f}"),
        (m.fill >= MIN_VISIBLE_FILL, "the visible drawing fills its declared footprint",
         f"visible height is {m.visible[1]:.1f} of the {m.box[1]:.0f} px box "
         f"({m.fill * 100:.1f} %, the contract is {MIN_VISIBLE_FILL * 100:.0f} %)"),
        (bottom <= MAX_BOTTOM_PAD, "the drawing stands on the bottom of its canvas",
         f"{bottom} px of transparent padding below the feet; battle.gd pins that row to "
         f"the ground line"),
        (m.side_imbalance <= MAX_SIDE_IMBALANCE, "the drawing is centred on its canvas",
         f"{left} px left and {right} px right ({m.side_imbalance * 100:.1f} % of the canvas "
         f"width, the bound is {MAX_SIDE_IMBALANCE * 100:.0f} %)"),
        (m.visible[0] > 0 and m.width_share >= MIN_VISIBLE_WIDTH_SHARE,
         "the drawing is a building and not a sliver",
         f"visible width is {m.width_share * 100:.1f} % of the {m.box[0]:.0f} px box, the "
         f"floor is {MIN_VISIBLE_WIDTH_SHARE * 100:.0f} %"),
    ]


def passes(m: Measurement) -> tuple[bool, str]:
    """(ok, the first failing row) so a caller can refuse with the reason, not a score."""
    for ok, what, detail in verdicts(m):
        if not ok:
            return False, f"{what}: {detail}"
    return True, ""


# --------------------------------------------------------------------------------------------
# The gate has to be able to fail. These fixtures are drawn here, so no delivered file has to
# be damaged to prove it: one candidate that must pass and four that must be refused, each for
# a different reason, plus the specific take that started this - a padded canvas that reports
# full box fill on the axis it happened to fill.
# --------------------------------------------------------------------------------------------

def _canvas(draw_height_px: int, canvas: tuple[int, int], *, spires: bool = True,
            bottom_pad: int = 0, side_pad: int = 2, off_centre: int = 0,
            width_px: int | None = None) -> Image.Image:
    """A transparent canvas with an opaque tower of a known size, in a known place."""
    w, h = canvas
    image = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    body_w = width_px if width_px is not None else max(1, int(w * 0.62))
    body_w = min(body_w, max(1, w - 2 * side_pad))
    top = h - bottom_pad - draw_height_px
    # Centred on the canvas, which is what a delivery has to be: the sprite is placed by its
    # canvas width, so a body that is not centred lands off its own hit box.
    left = (w - body_w) // 2 + off_centre
    pixels = image.load()
    for y in range(max(top, 0), h - bottom_pad):
        for x in range(left, min(left + body_w, w)):
            pixels[x, y] = (150, 140, 130, 255)
    if spires and draw_height_px > 40:
        # A tapered roof, so the fixture is not a plain rectangle.
        for i in range(min(40, draw_height_px // 3)):
            y = top + i
            half = max(1, int((body_w // 2) * (i / 40) ** 0.5))
            for x in range(left + body_w // 2 - half, left + body_w // 2 + half):
                if 0 <= x < w and 0 <= y < h:
                    pixels[x, y] = (120, 130, 140, 255)
    return image


BOX = (168.0, 236.0)


def self_test() -> int:
    failures = 0

    def expect(ok_expected: bool, label: str, image: Image.Image, box=BOX) -> None:
        nonlocal failures
        m = measure(image, box)
        ok, reason = passes(m)
        good = ok == ok_expected
        failures += 0 if good else 1
        print(f"{'ok   ' if good else 'FAIL '} {'accepts' if ok_expected else 'refuses'} "
              f"{label}")
        print(f"      {m.summary()}")
        if not ok:
            print(f"      {reason}")

    # 1. The shape of an acceptable delivery: a 2x take, symmetric 2 px border, filling the
    #    box on the height axis. This is the corrected batch02b base_medieval's own geometry.
    expect(True, "a 313x474 take that fills its box height",
           _canvas(470, (313, 474), side_pad=2))

    # 2. The defect BL-2 was: a wider canvas whose drawing renders at 87 % of the declared
    #    height while the fitted-size arithmetic still reports 100 % on the width axis.
    expect(False, "a 296x362 take whose drawing is short of the box",
           _canvas(358, (296, 362), side_pad=2))

    # 3. The same drawing, padded top and bottom: the canvas is taller, the drawing is not.
    expect(False, "a padded canvas around a correct drawing",
           _canvas(300, (313, 474), bottom_pad=0, side_pad=90))

    # 4. Correct content, transparent band below the feet: the building sinks into the field.
    expect(False, "a drawing that floats above the bottom of its canvas",
           _canvas(380, (313, 474), bottom_pad=60, side_pad=2))

    # 5. Correct content, asymmetric side padding: the sprite is centred on its canvas, so
    #    the building lands off its own hit box.
    expect(False, "a drawing pushed to one side of its canvas",
           _canvas(470, (313, 474), side_pad=2, off_centre=40))

    # 6. A sliver: fills the height, but is not a building.
    expect(False, "a sliver that fills the height but not the plan",
           _canvas(470, (313, 474), side_pad=60, width_px=24))

    # 7. An empty canvas must not pass as a silhouette.
    expect(False, "an empty canvas", Image.new("RGBA", (313, 474), (0, 0, 0, 0)))

    print()
    print(f"self-test: {7 - failures} of 7 fixtures behaved as the contract requires")
    return 0 if failures == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true",
                        help="run the positive and negative fixtures")
    parser.add_argument("--measure", metavar="PATH", help="measure one delivered file")
    parser.add_argument("--box", default="168x236", help="declared footprint, WxH")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args()

    if args.self_test:
        return self_test()
    if not args.measure:
        parser.error("name --self-test or --measure")
    width, height = (float(v) for v in args.box.lower().split("x"))
    m = measure(args.measure, (width, height))
    ok, reason = passes(m)
    if args.json:
        import json
        print(json.dumps({
            "path": m.path, "texture": m.texture, "bbox": m.bbox, "ink": m.ink,
            "ratio": m.ratio, "visible": m.visible, "fitted": m.fitted,
            "fill": m.fill, "width_share": m.width_share, "padding": m.padding,
            "ground_flush": m.ground_flush, "passes": ok, "reason": reason,
        }))
    else:
        print(m.summary())
        for good, what, detail in verdicts(m):
            print(f"  {'ok   ' if good else 'FAIL '} {what}" + ("" if good else f"  {detail}"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
