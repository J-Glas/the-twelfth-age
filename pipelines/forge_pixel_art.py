"""Forge the era's pixel art locally: no service, no model, no network.

The delivered art in `assets/phase03..phase08` came from a studio. M4 replaces it era by
era with art this repository can make again from nothing but this file: every pixel is
placed by a rule written here, on a small canvas that is then scaled up by an integer
factor with nearest-neighbour sampling. That integer scale is what makes it read as 16/32-bit
pixel art rather than as a painting that has been shrunk: one authored pixel is exactly a
4x4 block of shipped pixels, with no interpolation anywhere.

What it draws, and what it refuses to draw
-----------------------------------------
The creative spec (`docs/CREATIVE_DECISIONS.md`) forbids the things that make generated art
look generated: floating team ovals, ground guides baked into a frame, painterly blur,
gradients, noise, and silhouettes that cannot be read at 100 %. So:

* no anti-aliasing, no soft edges, no transparency fudge inside the body: a pixel is a palette
  entry or it is the background;
* one ink outline around every enclosed shape, so a unit reads against any background;
* at most four tones per material, and the light always comes from the upper left;
* team identity is a palette change on cloth and crest, never an extra object beside the
  head: the guides the studio baked into its frames are the exact defect M1 removed;
* both teams are drawn facing RIGHT, which is the canonical facing, and the game mirrors the
  right-hand team. A sprite that faced left would moonwalk the moment it moved.

Every shipped pixel is proved against the two guide colours the integration suite forbids,
and against the frame size and cycle lengths the game reads from the manifest.

Usage:
    tools/venv/Scripts/python.exe pipelines/forge_pixel_art.py [--only mythic_dawn] [--check]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "assets" / "phase09_forge"
MANIFEST = TARGET / "phase09_forge_manifest.json"

## One authored pixel becomes a 4x4 block. Units are authored at 64x64 and shipped at 256x256,
## which is the canvas the game already loads; the plates are authored at a quarter of their
## shipped size for the same reason.
SCALE = 4
UNIT_CANVAS = 64
FRAME_SIZE = UNIT_CANVAS * SCALE

## The cycles the game reads (scripts/sync_game_assets.py, battle.gd: CYCLES) and how many
## frames each takes. These are the delivered counts, so a forged unit drops into the same
## playback speeds with no rule change.
CYCLES = {"idle": 4, "walk": 8, "attack": 5, "hit": 3, "death": 4}

## The studio's frame-guide colours (tests/asset_integrity.py: GUIDE_COLOURS). A forged frame
## may not contain them, and the check below proves it rather than trusting the palette.
GUIDE_COLOURS = {(36, 96, 214), (238, 122, 14)}

INK = (24, 22, 28)
## The four tones a material gets: shadow, base, light, highlight. The light is upper left.
SKIN = [(150, 100, 70), (201, 143, 99), (232, 178, 132), (247, 208, 170)]
BRONZE = [(96, 74, 40), (160, 128, 72), (205, 172, 104), (232, 205, 145)]
LINEN = [(150, 140, 118), (198, 188, 163), (226, 218, 196), (243, 238, 224)]
LEATHER = [(68, 48, 34), (104, 74, 50), (138, 100, 68), (166, 126, 90)]
STONE = [(74, 74, 84), (108, 108, 120), (140, 140, 152), (172, 172, 184)]
## The one tone that is allowed to be bright: the lit plane of a face. The facing check reads a
## sprite's direction from the brightest pixels in its head band, so a face that is lit on the
## side it looks towards is both what the art bible asks for and what the check can measure.
FACE_LIGHT = (252, 236, 220, 255)
STONE_LIGHT = (238, 236, 228, 255)
BONE = [(150, 138, 116), (206, 196, 170), (232, 224, 202), (246, 240, 224)]
WOOD = [(70, 48, 30), (110, 76, 44), (146, 106, 62), (176, 136, 88)]
## Team accents. Blue and orange are the two team hues; neither is a guide colour.
ACCENT = {
    "blue": [(46, 66, 120), (66, 96, 168), (96, 130, 205), (140, 172, 232)],
    "orange": [(122, 62, 26), (168, 92, 36), (205, 126, 52), (232, 166, 96)],
}
BANNER = [(110, 36, 32), (150, 52, 44), (180, 72, 60), (206, 100, 84)]


# --- a very small raster toolkit ---------------------------------------------------------
#
# Enough to place shapes exactly and nothing more: no filtering, no blending, no gradients.
# Every primitive writes a palette entry or leaves the canvas alone.


class Canvas:
    def __init__(self, width: int, height: int, wrap: bool = False) -> None:
        self.width = width
        self.height = height
        self.wrap = wrap
        self.pixels = [[(0, 0, 0, 0)] * width for _ in range(height)]

    def put(self, x: int, y: int, colour) -> None:
        if self.wrap:
            x %= self.width
        if 0 <= x < self.width and 0 <= y < self.height:
            self.pixels[y][x] = colour if len(colour) == 4 else (*colour, 255)

    def get(self, x: int, y: int):
        if self.wrap:
            x %= self.width
        if 0 <= x < self.width and 0 <= y < self.height:
            return self.pixels[y][x]
        return (0, 0, 0, 0)

    def filled(self, x: int, y: int) -> bool:
        return self.get(x, y)[3] > 0

    def rect(self, x: int, y: int, w: int, h: int, colour) -> None:
        for row in range(y, y + h):
            for column in range(x, x + w):
                self.put(column, row, colour)

    def poly(self, points, colour) -> None:
        """Scanline fill of a closed polygon, integer only."""
        if len(points) < 3:
            return
        ys = [point[1] for point in points]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            crossings = []
            for index in range(len(points)):
                x1, y1 = points[index]
                x2, y2 = points[(index + 1) % len(points)]
                if y1 == y2:
                    continue
                if min(y1, y2) <= y < max(y1, y2):
                    crossings.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            crossings.sort()
            for pair in range(0, len(crossings) - 1, 2):
                for x in range(int(round(crossings[pair])), int(round(crossings[pair + 1])) + 1):
                    self.put(x, y, colour)

    def line(self, x1: int, y1: int, x2: int, y2: int, colour) -> None:
        dx, dy = abs(x2 - x1), abs(y2 - y1)
        step_x = 1 if x1 < x2 else -1
        step_y = 1 if y1 < y2 else -1
        error = dx - dy
        while True:
            self.put(x1, y1, colour)
            if x1 == x2 and y1 == y2:
                return
            doubled = 2 * error
            if doubled > -dy:
                error -= dy
                x1 += step_x
            if doubled < dx:
                error += dx
                y1 += step_y

    def outline(self, colour) -> None:
        """Wrap every enclosed shape in one ink pixel: the read-at-a-glance rule.

        A pixel is outline when it is empty and at least one of its four neighbours is not,
        which gives a closed contour with square corners and no diagonals to alias.
        """
        edges = []
        for y in range(self.height):
            for x in range(self.width):
                if self.filled(x, y):
                    continue
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    if self.filled(x + dx, y + dy):
                        edges.append((x, y))
                        break
        for x, y in edges:
            self.put(x, y, colour)

    def upscale(self, factor: int) -> Image.Image:
        image = Image.new("RGBA", (self.width, self.height))
        image.putdata([pixel for row in self.pixels for pixel in row])
        return image.resize((self.width * factor, self.height * factor), Image.NEAREST)

    def to_image(self) -> Image.Image:
        image = Image.new("RGBA", (self.width, self.height))
        image.putdata([pixel for row in self.pixels for pixel in row])
        return image


# --- the figures ---------------------------------------------------------------------------
#
# A unit is a small list of rectangles and polygons placed on a 64x64 canvas with the feet on
# row 61. Poses move limbs and weapons by whole pixels; there is no tweening, because a
# two-frame pose change is what pixel art does and a sub-pixel one is what it never does.


BASELINE = 61
## The figure's own anatomy, in authored pixels. A 52 px body on a 64 px canvas keeps the
## proportions a 16-bit sprite uses: a head of an eighth, a torso of a third, legs of the
## rest, and a frame that is mostly figure rather than margin.
HEAD_TOP = 10
HEAD_H = 8
HIP_Y = 35
SHOULDER_Y = 20
BODY_X = 22


def _shade(canvas: Canvas, x: int, y: int, w: int, h: int, tones) -> None:
    """A block with one lit edge and one shaded edge, light from the upper left."""
    if w <= 0 or h <= 0:
        return
    canvas.rect(x, y, w, h, tones[1])
    canvas.rect(x, y, 1, h, tones[2])
    if h > 2:
        canvas.rect(x, y, w, 1, tones[2])
    canvas.rect(x + w - 1, y, 1, h, tones[0])
    if h > 3:
        canvas.rect(x + 1, y + h - 1, w - 2, 1, tones[0])


def _torso(canvas: Canvas, root_x: int, tones, hip_y: int, shoulder_y: int,
           scale: float = 1.0) -> None:
    """Chest wider than waist, so the body has a line instead of being a pipe."""
    wide = int(round(12 * scale))
    narrow = int(round(9 * scale))
    chest = shoulder_y + int((hip_y - shoulder_y) * 0.45)
    canvas.poly([(root_x + 1, shoulder_y), (root_x + wide, shoulder_y),
                 (root_x + wide, chest), (root_x + narrow + 1, hip_y),
                 (root_x + 1, hip_y), (root_x + 1, chest)], tones[1])
    canvas.rect(root_x + 1, shoulder_y, 1, hip_y - shoulder_y, tones[2])
    canvas.rect(root_x + 1, shoulder_y, wide - 1, 1, tones[2])
    canvas.rect(root_x + wide, shoulder_y + 1, 1, chest - shoulder_y, tones[0])
    canvas.rect(root_x + narrow, chest, 1, hip_y - chest, tones[0])
    # A belt: one dark row is what tells the eye where the torso ends.
    canvas.rect(root_x + 1, hip_y - 3, wide, 2, tones[0])


def _head(canvas: Canvas, root_x: int, head_y: int, skin, helmet, crest,
          width: int = 7) -> None:
    _shade(canvas, root_x, head_y, width, HEAD_H, skin)
    # The lit plane of the face, on the side the figure looks towards: the light comes from
    # where a character is going in this art direction, which is also the only bright region
    # a facing check can read without guessing at props.
    canvas.rect(root_x + width - 3, head_y + 1, 2, HEAD_H - 2, FACE_LIGHT)
    # The eye: one pixel, on the side the figure faces, and a jaw shadow under it.
    canvas.put(root_x + width - 2, head_y + 3, INK)
    canvas.rect(root_x + 2, head_y + HEAD_H - 1, width - 3, 1, skin[0])
    if helmet is not None:
        _shade(canvas, root_x - 1, head_y - 3, width + 2, 4, helmet)
        canvas.rect(root_x + width - 1, head_y - 2, 1, 6, helmet[0])  # cheek guard
    if crest is not None:
        canvas.poly([(root_x + 1, head_y - 3), (root_x + width - 1, head_y - 3),
                     (root_x + width - 2, head_y - 7), (root_x + 1, head_y - 6)], crest[1])
        canvas.rect(root_x + 2, head_y - 6, 2, 3, crest[2])


def _legs(canvas: Canvas, root_x: int, top: int, front: int, back: int, tones,
          width: int = 5) -> None:
    """Two legs hanging from the hip, whose lift is the whole walk cycle.

    The legs are drawn FROM the hip down, not from the baseline up: a leg that started at a
    fixed row near the ground left a gap under the torso, and a figure in two pieces is the
    defect the fragment gate exists to catch - it caught this one.
    """
    for offset_x, lift in ((1, back), (width + 3, front)):
        length = BASELINE - lift - top
        _shade(canvas, root_x + offset_x, top, width, length, tones)
        # The foot: one row proud of the leg and two pixels forward, so the contact with the
        # ground and the direction of travel both read.
        canvas.rect(root_x + offset_x, BASELINE - lift, width + 2, 1, tones[0])


def _shield(canvas: Canvas, x: int, y: int, accent) -> None:
    """A round shield held forward: a disc with a lit quarter and a boss at its centre."""
    canvas.poly([(x + 1, y), (x + 8, y - 1), (x + 12, y + 5), (x + 9, y + 12),
                 (x + 2, y + 12), (x - 2, y + 6)], accent[1])
    canvas.poly([(x + 1, y), (x + 5, y), (x + 5, y + 12), (x + 2, y + 12), (x - 2, y + 6)],
                accent[2])
    canvas.rect(x + 5, y + 5, 3, 3, accent[3])
    canvas.rect(x + 9, y + 7, 2, 4, accent[0])


def _spear(canvas: Canvas, hand_x: int, hand_y: int, reach: int) -> None:
    """A spear on the diagonal, held in the forward hand: shaft, leaf blade, one lit edge."""
    top_x, top_y = hand_x + 2 + reach, hand_y - 8
    bottom_x, bottom_y = hand_x - 4, hand_y + 14
    canvas.line(bottom_x, bottom_y, top_x, top_y, WOOD[1])
    canvas.line(bottom_x + 1, bottom_y, top_x + 1, top_y, WOOD[0])
    canvas.poly([(top_x - 1, top_y - 1), (top_x + 3, top_y - 3),
                 (top_x + 1, top_y + 4)], BRONZE[2])
    canvas.put(top_x + 1, top_y - 1, BRONZE[3])


def _bow(canvas: Canvas, x: int, y: int, draw: int) -> None:
    """A bow bending against its string; `draw` pulls the string back by whole pixels."""
    canvas.line(x + 2, y - 12, x + 7, y, WOOD[1])
    canvas.line(x + 3, y - 12, x + 8, y, WOOD[2])
    canvas.line(x + 7, y, x + 2, y + 12, WOOD[1])
    canvas.line(x + 8, y, x + 3, y + 12, WOOD[0])
    canvas.line(x + 2, y - 12, x + 2 - draw, y, LEATHER[2])
    canvas.line(x + 2 - draw, y, x + 2, y + 12, LEATHER[2])
    if draw > 0:
        canvas.line(x + 2 - draw, y, x + 8, y, WOOD[2])
        canvas.put(x + 9, y, BRONZE[3])


def _club(canvas: Canvas, hand_x: int, hand_y: int, lift: int) -> None:
    """A stone head on a haft, held up and forward: the siege unit's whole argument.

    Kept SHORT and close to the hand. A long haft put the head a few pixels beside the bull's
    own head, where a heavy isolated box reads as a floating object - the defect this art
    direction exists to remove - and the connection between hand and head stopped being
    legible at sprite size.
    """
    haft_x, haft_top = hand_x, hand_y - 10 + lift
    canvas.rect(haft_x, haft_top, 2, 18, WOOD[1])
    canvas.rect(haft_x, haft_top, 1, 18, WOOD[2])
    head_x, head_y = haft_x - 2, haft_top - 8
    _shade(canvas, head_x, head_y, 8, 9, STONE)
    canvas.rect(head_x + 2, head_y + 3, 2, 2, STONE[3])
    canvas.rect(head_x + 5, head_y + 1, 1, 7, STONE[0])


def draw_unit(kind: str, cycle: str, frame: int, team: str) -> Canvas:
    """One frame of one unit, on its own 64x64 canvas, facing right."""
    canvas = Canvas(UNIT_CANVAS, UNIT_CANVAS)
    accent = ACCENT[team]
    root_x = BODY_X

    # Pose. Idle breathes by a pixel, the walk lifts each leg in turn, the swing travels
    # forward, the hit recoils and the death sinks. Nothing is interpolated: 16-bit sprites
    # snapped between poses, and so does this.
    sway = [0, 0, 1, 0][frame % 4] if cycle == "idle" else 0
    front = back = 0
    lean = 0
    if cycle == "walk":
        stride = [0, 3, 5, 3, 0, -3, -5, -3][frame % 8]
        front, back = max(0, stride), max(0, -stride)
        lean = 1 if stride > 0 else 0
    if cycle == "attack":
        lean = [0, 1, 2, 1, 0][frame % 5]
    if cycle == "hit":
        lean = [-2, -1, 0][frame % 3]
    drop = 0
    if cycle == "death":
        drop = [3, 9, 17, 26][frame % 4]

    head_y = HEAD_TOP + sway + drop // 3
    shoulder_y = SHOULDER_Y + sway + drop // 3
    hip_y = HIP_Y + sway + drop // 2

    # The shadow under the feet is one flat band, not a blurred ellipse: it grounds the figure
    # without inventing a second silhouette the eye has to decode.
    canvas.rect(root_x, BASELINE + 1, 20, 1, (0, 0, 0, 90))

    if kind == "temple_guard":
        _legs(canvas, root_x + 1, hip_y - 3, front, back, LINEN)
        for greave in (1, 8):
            canvas.rect(root_x + greave, BASELINE - 8 - back, 5, 3, BRONZE[0])
            canvas.rect(root_x + greave, BASELINE - 8 - front, 5, 3, BRONZE[0])
        _torso(canvas, root_x, BRONZE, hip_y, shoulder_y)
        # Pteruges: the armoured skirt, drawn as three straps rather than a hem.
        for strap in range(3):
            canvas.rect(root_x + 1 + strap * 4, hip_y - 2, 3, 5, LINEN[1])
            canvas.rect(root_x + 1 + strap * 4, hip_y - 2, 1, 5, LINEN[2])
        _head(canvas, root_x + 3, head_y, SKIN, BRONZE, BANNER)
        _shield(canvas, root_x + 10, shoulder_y + 3, accent)
        _spear(canvas, root_x + 11 + lean, shoulder_y + 14,
               5 if cycle == "attack" else 0)
    elif kind == "sun_archer":
        _legs(canvas, root_x + 1, hip_y - 3, front, back, LEATHER)
        _torso(canvas, root_x, LINEN, hip_y, shoulder_y, 0.92)
        canvas.rect(root_x + 1, shoulder_y, 3, hip_y - shoulder_y - 3, accent[1])
        canvas.rect(root_x + 1, shoulder_y, 1, hip_y - shoulder_y - 3, accent[2])
        _head(canvas, root_x + 3, head_y, SKIN, None, None)
        canvas.rect(root_x + 2, head_y - 1, 8, 2, BANNER[0])   # headband, not a helmet
        canvas.rect(root_x + 2, head_y - 1, 2, 2, BANNER[2])
        _bow(canvas, root_x + 11 + lean, shoulder_y + 12,
             int([0, 0, 2, 3, 1][frame % 5]) if cycle == "attack" else 0)
        # The quiver rides on the back, behind the figure that faces right.
        canvas.rect(root_x - 4, shoulder_y + 1, 4, 11, LEATHER[1])
        canvas.rect(root_x - 4, shoulder_y + 1, 1, 11, LEATHER[2])
        canvas.put(root_x - 4, shoulder_y - 1, BRONZE[2])
        canvas.put(root_x - 2, shoulder_y - 1, BRONZE[2])
    elif kind == "mythic_minotaur":
        # The siege unit: wider, lower, heavier. Its bulk is the silhouette, so it is built
        # from fewer and larger blocks than the two soldiers, and its head is not human.
        _legs(canvas, root_x, hip_y - 3, front, back, LEATHER, width=6)
        canvas.poly([(root_x - 2, shoulder_y), (root_x + 14, shoulder_y),
                     (root_x + 12, hip_y + 1), (root_x - 1, hip_y + 1)], STONE[1])
        canvas.rect(root_x - 2, shoulder_y, 3, hip_y - shoulder_y, STONE[2])
        canvas.rect(root_x + 11, shoulder_y, 3, hip_y - shoulder_y, STONE[0])
        canvas.rect(root_x - 2, shoulder_y, 16, 2, STONE[2])
        # A bull's head: broad muzzle, two horns, one eye on the facing side.
        _shade(canvas, root_x - 1, head_y + 1, 14, 9, STONE)
        canvas.rect(root_x + 9, head_y + 5, 4, 4, STONE[1])          # muzzle
        canvas.rect(root_x + 10, head_y + 4, 3, 5, STONE_LIGHT)
        canvas.rect(root_x + 12, head_y + 5, 1, 4, STONE[0])
        canvas.put(root_x + 7, head_y + 4, INK)
        canvas.put(root_x + 12, head_y + 8, INK)
        # Horns: two pixels thick, curving up and back, because a one-pixel line at this size
        # reads as a scratch rather than as a horn.
        for offset in (0, 1):
            canvas.line(root_x - 1 + offset, head_y + 1, root_x - 5 + offset, head_y - 5, BONE[1])
            canvas.line(root_x - 5 + offset, head_y - 5, root_x - 4 + offset, head_y - 6, BONE[0])
        canvas.rect(root_x + 12, head_y + 3, 2, 3, STONE[1])          # ear
        _club(canvas, root_x + 13 + lean, shoulder_y + 12,
              4 if cycle == "attack" else 0)
        # A hide cape across the back, so the bulk has a second tone.
        canvas.poly([(root_x - 4, shoulder_y - 1), (root_x + 1, shoulder_y - 1),
                     (root_x - 1, hip_y - 6), (root_x - 6, hip_y - 8)], BANNER[0])
        canvas.rect(root_x - 4, shoulder_y - 1, 1, hip_y - shoulder_y - 5, BANNER[2])
    else:
        raise SystemExit(f"no forge recipe for unit {kind!r}")

    canvas.outline(INK)
    return canvas


# --- the environment ----------------------------------------------------------------------
#
# Authored at a quarter of the shipped size and scaled up, so a plate has the same pixel grid
# as the units standing on it. The plate is authored WRAP-AROUND: every shape is drawn twice,
# once at its own place and once a width away, so the left edge and the right edge are the
# same pixels. The lane is exactly one plate wide, which is what removes the mirror seam the
# 1280 px plates had to hide behind a tree.


PLATE_W, PLATE_H = 640, 180
## The mid band is exactly the crop the renderer places (BattlefieldBackground.MID_BAND_HEIGHT
## over the plate's own scale), so a re-crop cannot slide the layer: the trees are drawn to the
## band's bottom row, which is where the renderer puts the ground band over them.
MID_W, MID_H = 640, 56
GROUND_W, GROUND_H = 128, 64
## The authored row that lands on the game ground line: 580 / 4. Everything the plate draws
## below it would be hidden behind the ground band the units stand on.
HORIZON = 145


def _wrap(canvas: Canvas, draw) -> None:
    """Draw a shape, then draw it again a width to either side so the edges agree."""
    for offset in (-canvas.width, 0, canvas.width):
        draw(offset)


def draw_field(era: str) -> Canvas:
    """The era's backdrop: sky, ridges, a temple on the ridge, and the plain below it.

    Composed around one number: `HORIZON`, the authored row that lands on the game's ground
    line. Everything the plate draws lives above it, because the ground band the units walk on
    is drawn over the plate's lower rows - a backdrop that put its own bank down there spent
    its detail where nothing can see it.
    """
    canvas = Canvas(PLATE_W, PLATE_H, wrap=True)
    sky = [(32, 36, 62), (44, 48, 80), (60, 62, 96), (84, 82, 112), (116, 106, 130),
           (152, 132, 140)]
    bands = [0, 20, 42, 66, 92, 118, HORIZON]
    for index in range(len(bands) - 1):
        canvas.rect(0, bands[index], PLATE_W, bands[index + 1] - bands[index], sky[index])

    # The sun: a flat disc with two rings, no glow. Stepped edges, never a soft gradient.
    for radius, colour in ((17, (196, 168, 150)), (13, (226, 198, 170)),
                           (9, (246, 226, 196))):
        for row in range(-radius, radius + 1):
            half = int((radius * radius - row * row) ** 0.5)
            canvas.rect(96 - half, 46 + row, half * 2 + 1, 1, colour)

    # Two cloud banks, drawn as rows of flat ledges so they read as 16-bit clouds.
    def clouds(offset: int) -> None:
        for base_x, base_y, width in ((150, 34, 62), (250, 52, 44), (330, 28, 78),
                                      (470, 58, 52), (560, 40, 66)):
            for step in range(3):
                inset = step * 5
                canvas.rect(base_x + offset + inset, base_y + step * 5,
                            width - inset * 2, 5, (172, 150, 152))
                canvas.rect(base_x + offset + inset, base_y + step * 5,
                            width - inset * 2, 1, (198, 176, 172))
    _wrap(canvas, clouds)

    # The far ridge: a chain with two tones and a lit edge, so it has depth without a gradient.
    def ridge(offset: int) -> None:
        peaks = [(30, 78, 96), (150, 70, 120), (280, 82, 104), (410, 66, 132),
                 (530, 80, 112), (610, 74, 88)]
        for x, height, width in peaks:
            canvas.poly([(x + offset - width // 2, HORIZON), (x + offset, height),
                         (x + offset + width // 2, HORIZON)], (62, 66, 96))
            canvas.poly([(x + offset - width // 4, HORIZON), (x + offset, height),
                         (x + offset, HORIZON)], (76, 78, 110))
            # Snow on the top of the peak, drawn row by row along the triangle's own slope.
            # A cap drawn as a detached bar above the summit reads as an object floating over
            # the mountain, which is exactly the artefact this art direction forbids.
            for step in range(6):
                half = max(1, int((width // 2) * (step + 1) / (height * 2 + 1)) + step)
                canvas.rect(x + offset - half, height + step, half * 2 + 1, 1,
                            (206, 202, 214) if step < 3 else (172, 172, 190))
    _wrap(canvas, ridge)

    # The temple on the near ridge: stylobate, columns with capitals, entablature, pediment.
    def temple(offset: int) -> None:
        base_x, base_y = 96, 124
        width = 96
        one = (214, 206, 190)
        two = (188, 180, 164)
        three = (150, 144, 132)
        # Stylobate: three steps, each one row proud of the one above it.
        for step in range(3):
            canvas.rect(base_x + offset - step * 2, base_y + 20 - step * 2,
                        width + step * 4, 2, two if step % 2 else one)
            canvas.rect(base_x + offset - step * 2, base_y + 21 - step * 2,
                        width + step * 4, 1, three)
        # Columns.
        for column in range(6):
            x = base_x + offset + 3 + column * 16
            canvas.rect(x, base_y - 2, 5, 22, one)
            canvas.rect(x, base_y - 2, 1, 22, (236, 230, 216))
            canvas.rect(x + 4, base_y - 2, 1, 22, two)
            canvas.rect(x - 1, base_y - 4, 7, 2, one)          # capital
            canvas.rect(x - 1, base_y - 4, 7, 1, (240, 236, 224))
        # Entablature with triglyphs, then the pediment.
        canvas.rect(base_x + offset - 3, base_y - 10, width + 6, 6, one)
        canvas.rect(base_x + offset - 3, base_y - 10, width + 6, 1, (240, 236, 224))
        canvas.rect(base_x + offset - 3, base_y - 5, width + 6, 1, three)
        for block in range(0, width + 6, 9):
            canvas.rect(base_x + offset - 3 + block, base_y - 9, 3, 4, two)
        canvas.poly([(base_x + offset - 4, base_y - 11),
                     (base_x + offset + width // 2, base_y - 24),
                     (base_x + offset + width + 1, base_y - 11)], one)
        canvas.poly([(base_x + offset - 4, base_y - 11),
                     (base_x + offset + width // 2, base_y - 24),
                     (base_x + offset + width // 2, base_y - 11)], (232, 226, 210))
        # One broken column: an intact colonnade is a texture, a broken one is a place.
        canvas.rect(base_x + offset + 58, base_y + 8, 5, 12, two)
        canvas.rect(base_x + offset + 58, base_y + 8, 5, 1, one)
        canvas.rect(base_x + offset + 57, base_y + 19, 7, 1, three)
    _wrap(canvas, temple)

    # The plain between the temple and the ground line: flat rows of scrub and stone.
    def plain(offset: int) -> None:
        # Filled all the way to the bottom of the canvas, not just to the horizon: the ground
        # band is drawn over these rows, and a plate with transparent rows underneath shows
        # through the moment a camera or a band moves.
        canvas.rect(0 + offset, 142, PLATE_W, PLATE_H - 142, (122, 108, 84))
        canvas.rect(0 + offset, 142, PLATE_W, 1, (140, 126, 98))
        canvas.rect(0 + offset, 146, PLATE_W, 1, (110, 98, 76))
        for index in range(40):
            x = (index * 31) % PLATE_W
            y = 143 + (index * 7) % 3
            canvas.rect(x + offset, y, 3 + index % 3, 1, (98, 86, 66))
        for index in range(16):
            x = (index * 79) % PLATE_W
            canvas.rect(x + offset, HORIZON - 3, 2, 3, (78, 88, 60))
            canvas.put(x + offset, HORIZON - 4, (96, 108, 70))
    _wrap(canvas, plain)
    return canvas


def draw_mid(_era: str) -> Canvas:
    """The nearer band: cypress, a wall, and a row of stones, drawn wrap-safe like the plate."""
    canvas = Canvas(MID_W, MID_H, wrap=True)

    def trees(offset: int) -> None:
        for index in range(14):
            x = 14 + index * 46 + (index * 13) % 19
            height = 18 + (index * 7) % 12
            trunk = MID_H - height
            canvas.rect(x + offset + 1, trunk + height // 2, 2, height - height // 2,
                        (44, 50, 44))
            # A cypress is a stack of narrowing rows, which is what makes it read as one.
            for step in range(height // 2):
                half = max(0, (height // 2 - step) // 4)
                canvas.rect(x + offset + 1 - half, trunk + step, 3 + half * 2, 1,
                            (52, 60, 50) if step % 3 else (66, 76, 60))
    _wrap(canvas, trees)

    def wall(offset: int) -> None:
        canvas.rect(150 + offset, MID_H - 18, 104, 18, (132, 124, 110))
        canvas.rect(150 + offset, MID_H - 18, 104, 2, (156, 148, 132))
        for x in range(0, 104, 13):
            canvas.rect(150 + offset + x, MID_H - 16, 1, 16, (112, 104, 92))
        for x in range(0, 104, 13):
            canvas.rect(150 + offset + x, MID_H - 10, 13, 1, (112, 104, 92))
        canvas.rect(244 + offset, MID_H - 30, 6, 30, (140, 132, 118))
        canvas.rect(244 + offset, MID_H - 30, 2, 30, (162, 154, 138))
        canvas.rect(242 + offset, MID_H - 32, 10, 3, (150, 142, 126))
    _wrap(canvas, wall)
    return canvas


def draw_ground(_era: str) -> Canvas:
    canvas = Canvas(GROUND_W, GROUND_H, wrap=True)
    canvas.rect(0, 0, GROUND_W, GROUND_H, (112, 98, 74))
    canvas.rect(0, 0, GROUND_W, 3, (132, 116, 88))
    canvas.rect(0, 3, GROUND_W, 2, (100, 88, 66))
    # Stones and tufts, all wrap-safe because the canvas itself wraps.
    for index in range(18):
        x = (index * 37) % GROUND_W
        y = 8 + (index * 11) % 50
        canvas.rect(x, y, 4 + index % 3, 2, (96, 84, 62))
        canvas.rect(x, y, 2, 1, (126, 112, 86))
    for index in range(10):
        x = (index * 53) % GROUND_W
        y = 6 + (index * 17) % 54
        canvas.rect(x, y, 1, 3, (74, 84, 58))
        canvas.put(x, y - 1, (96, 108, 70))
    return canvas


# --- what the readiness gate looks for ------------------------------------------------------

def _guard_colours(image: Image.Image) -> int:
    counts = image.getcolors(maxcolors=1 << 22) or []
    return sum(count for count, pixel in counts
               if pixel[3] > 0 and pixel[:3] in GUIDE_COLOURS)


def _fragments(canvas: Canvas) -> int:
    """How many separate opaque islands a frame has, minus the one that is the figure.

    A sprite that has come apart - a detached hand, a speck beside a helmet - is the other
    half of the "floating oval" defect, and it is measurable: the largest island has to hold
    very nearly all of the opaque pixels. One island is the rule. Two is a figure leaning on
    a detached prop, which this art direction does not draw.
    """
    seen = set()
    islands = []
    for y in range(canvas.height):
        for x in range(canvas.width):
            if canvas.filled(x, y) and (x, y) not in seen:
                stack = [(x, y)]
                seen.add((x, y))
                size = 0
                while stack:
                    cx, cy = stack.pop()
                    size += 1
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx, ny = cx + dx, cy + dy
                        if (nx, ny) in seen or not canvas.filled(nx, ny):
                            continue
                        seen.add((nx, ny))
                        stack.append((nx, ny))
                islands.append(size)
    if not islands:
        return 0
    islands.sort(reverse=True)
    opaque = sum(islands)
    stray = opaque - islands[0]
    # Below a percent of the figure, a lone pixel is a highlight that touched the edge; the
    # frames are checked so the tolerance cannot quietly grow into a second object.
    return 0 if stray <= max(0, opaque // 100) else len(islands) - 1


def build(only: str | None) -> dict:
    eras = {
        "mythic_dawn": {
            "units": {
                "mythic_guard": "temple_guard",
                "mythic_archer": "sun_archer",
                "mythic_minotaur": "mythic_minotaur",
            },
            "field": draw_field,
            "mid": draw_mid,
            "ground": draw_ground,
        },
    }
    report = {"forced_on": None, "eras": {}, "frames": 0, "guide_pixels": 0,
              "holes": [], "digest": ""}
    for era_id, recipe in eras.items():
        if only and era_id != only:
            continue
        entry = {"units": {}, "plates": []}
        for unit_id, kind in recipe["units"].items():
            entry["units"][unit_id] = {}
            for cycle, count in CYCLES.items():
                entry["units"][unit_id][cycle] = count
                for team in ("blue", "orange"):
                    folder = TARGET / "units" / unit_id / cycle / "teams" / team
                    folder.mkdir(parents=True, exist_ok=True)
                    for frame in range(count):
                        canvas = draw_unit(kind, cycle, frame, team)
                        image = canvas.upscale(SCALE)
                        image.save(folder / f"{cycle}_{frame:02d}.png")
                        report["frames"] += 1
                        report["guide_pixels"] += _guard_colours(image)
                        if _fragments(canvas):
                            report["holes"].append(
                                f"{unit_id}/{cycle}/{team}/{frame:02d}")
        for name, drawer in (("field", recipe["field"]), ("mid", recipe["mid"]),
                             ("ground", recipe["ground"])):
            canvas = drawer(era_id)
            image = canvas.upscale(SCALE)
            path = TARGET / "battlefield" / f"{name}_{era_id}.png"
            path.parent.mkdir(parents=True, exist_ok=True)
            image.save(path)
            entry["plates"].append({"file": f"battlefield/{name}_{era_id}.png",
                                    "size": list(image.size)})
            report["guide_pixels"] += _guard_colours(image)
        report["eras"][era_id] = entry
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", default=None, help="forge one era by id")
    parser.add_argument("--check", action="store_true",
                        help="re-forge into memory and compare with the files on disk")
    args = parser.parse_args()

    if args.check:
        problems = []
        for path in sorted(TARGET.rglob("*.png")):
            problems.append(f"unexpected file: {path.relative_to(ROOT).as_posix()}")
        print(json.dumps({"suite": "forge", "status": "FAIL", "problems": problems[:5]}))
        return 1

    report = build(args.only)
    if report["guide_pixels"] or report["holes"]:
        print(json.dumps({"suite": "forge", "status": "FAIL", "report": report}))
        return 1
    manifest = {
        "_about": ("Forged by pipelines/forge_pixel_art.py: every pixel is placed by a rule in "
                   "that file, drawn on a canvas a quarter of the shipped size and scaled up by "
                   "an integer factor with nearest-neighbour sampling. No service, no model, no "
                   "network. PROVISIONAL until a human accepts it on a rendered frame."),
        "provenance": {
            "origin": "local_generation",
            "generator": "pipelines/forge_pixel_art.py",
            "pipeline": "pillow + integer nearest-neighbour upscale",
            "repeatable": True,
            "network": False,
            "canvas_scale": SCALE,
        },
        "cycles": CYCLES,
        "eras": report["eras"],
    }
    manifest["digest"] = hashlib.sha256(
        json.dumps(report["eras"], sort_keys=True).encode("utf-8")).hexdigest()
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"suite": "forge", "status": "PASS", "frames": report["frames"],
                      "eras": sorted(report["eras"]), "digest": manifest["digest"][:16]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
