"""The gate on art that arrives from outside the repository (Hybrid Option C intake).

Two sources feed `assets/packs/`: ComfyUI renders of plates and structures, and curated CC0
unit sprite sheets. Neither is produced by this repository, so neither can be trusted to have
the canvas, the anchor, the scale or the facing the game assumes. This script is the check
that runs before a pack is allowed to reach `game/assets/`, and it blocks rather than warns on
the four things that would otherwise be found by a player:

1. **Scale.** A frame whose canvas is not the declared canvas is a sprite drawn at another
   size. It is blocked: the alternative is art that is silently stretched to fit.
2. **Anchor.** A unit frame's feet must sit on the bottom row of its 256 px canvas, and a
   structure must stand on the bottom row, centred on the canvas. A sheet exported with
   padding under the feet floats above the ground line, and the ground line is where the
   collision radius is measured.
3. **Facing.** The game's convention is that every unit sheet faces RIGHT and the runtime
   mirrors the left side. A pack declares its facing, and the declaration is corroborated
   against the pixels with the same measurement `game/tests/scene_smoke.gd::_face_bias` uses:
   the bright region of the head sits on the side the drawing looks towards. A pack that reads
   as facing left against a "right" declaration is blocked. A pack the measurement cannot read
   is reported, not silently passed - the declaration stands and a person looks at it.
4. **Completeness.** A pack that means to supply units must carry all five cycles and both
   teams, or the game falls back to another source for half a unit.

What this gate cannot do is stated in `assets/packs/README.md`: a mirrored sheet whose own
face reads the other way cannot be distinguished from a right-facing one by any pixel rule
this project has. That is why the pack carries a declaration and why `--self-test` prints how
many mirrored sheets the measurement does catch.

Usage:
    tools/venv/Scripts/python.exe scripts/validate_asset_packs.py [--self-test] [--json]
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

try:
    from PIL import Image
except ImportError:  # pragma: no cover - the interpreter that lacks Pillow is reported
    Image = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parents[1]
PACKS = ROOT / "assets" / "packs"
DELIVERED_UNITS = ROOT / "game" / "assets" / "units"
## The art the facing rule is calibrated on and `--self-test` mirrors: the cleaned delivery, not
## the shipped tree. The shipped roster draws from the pixel package since task T-013, whose
## 64 px frames carry no lit face region for the rule to read (`tests/asset_integrity.py`
## records that gap); the delivered sheets are committed, declare their facing in units.json
## and are the art the rule was measured against.
FACING_REFERENCE = ROOT / "assets" / "phase03_clean"

# --- the contract the game is built on, all of it measured from the shipped art ----------

## The lane is 2560x720 and one window shows 1280 of it (balance.json battlefield.width).
LANE = (2560, 720)
WINDOW = (1280, 720)
## The ground band: a 512x140 tile repeated along the lane, and the line it is drawn on.
GROUND_TILE = (512, 140)
GROUND_Y = 580
## The mid layer is a band of the field frame that starts at this row.
MID_BAND = (1280, 224)
MID_TOP_ROW = 340
## Unit frames, measured over all 576 delivered frames: a 256x256 canvas, the last row that
## carries pixels is row 254 in every one of them (row 255 stays transparent), the body's
## centre column sits within 48 px of 128 (the delivered range is 100.5-169.5, because a
## spear held out drags the box), and the drawn height is between 88 and 217 px.
UNIT_CANVAS = (256, 256)
UNIT_FEET_ROW = 254
## A single row of difference under the feet is invisible and blocking on it is pedantry; a
## sheet two rows off is padding, and padding under the feet is a figure that floats.
UNIT_FEET_TOLERANCE = 1
UNIT_CENTRE = 128.0
UNIT_CENTRE_TOLERANCE = 48.0
UNIT_HEIGHT_BAND = (80, 232)
CYCLES = ("idle", "walk", "attack", "hit", "death")
TEAMS = ("blue", "orange")
## Interface marks the game also reads from a pack.
PORTRAIT = (64, 64)
ROLE_ICON = (32, 32)
## A structure stands on its canvas' bottom row and is centred on it.
STRUCTURE_CENTRE_TOLERANCE = 2.0

## How far the head's bright region has to sit off the head's own axis before the measurement
## is read as a direction rather than as noise. Measured: the delivered roster's twelve idle
## sheets average +0.283, and their mirrored copies average exactly -0.283.
FACING_MARGIN = 0.05
LICENCES = ("cc0-1.0", "cc-by-4.0", "apache-2.0", "mit", "public-domain")

KINDS = ("plates", "structures", "units")


@dataclass
class Report:
    """What the gate found, split by what it does about it."""

    blocking: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    packs: list[str] = field(default_factory=list)
    frames: int = 0

    def block(self, message: str) -> None:
        self.blocking.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    def as_dict(self) -> dict:
        return {
            "packs": self.packs,
            "frames": self.frames,
            "blocking": self.blocking,
            "warnings": self.warnings,
            "status": "PASS" if not self.blocking else "FAIL",
        }


# --- the measurement ----------------------------------------------------------------


def face_bias(image) -> float | None:
    """Positive when the FACE sits right of the head's own axis: the way the drawing looks.

    The same measurement as `scene_smoke.gd::_face_bias`, ported so the intake gate and the
    suite that certifies the shipped roster cannot disagree about what a frame looks like.
    It measures the bright pixels of the head (the eye and the lit side of the face) against
    the head's own horizontal axis, because a club behind a hip and a spear held forward drag
    a silhouette centroid in opposite directions - which is how an earlier centroid rule
    certified a moonwalking army.

    Returns None when the frame has no readable bright head region, so a caller can say it
    could not read a frame instead of reading noise as a direction.
    """
    image = image.convert("RGBA")
    width, height = image.size
    pixels = image.load()
    top = bottom = -1
    for y in range(height):
        for x in range(width):
            if pixels[x, y][3] > 30:
                if top < 0:
                    top = y
                bottom = y
                break
    if top < 0:
        return None
    limit = top + max(2, int(float(bottom - top) * 0.26))
    total = 0.0
    count = 0
    xmin = width
    xmax = -1
    for y in range(top, min(limit, height)):
        for x in range(width):
            red, green, blue, alpha = pixels[x, y]
            if alpha <= 30:
                continue
            xmin = min(xmin, x)
            xmax = max(xmax, x)
            brightest = max(red, green, blue)
            dimmest = min(red, green, blue)
            if dimmest > 196 and brightest - dimmest < 40:
                total += float(x)
                count += 1
    if count < 4 or xmax <= xmin:
        return None
    centre = total / float(count)
    axis = 0.5 * (float(xmin) + float(xmax))
    return (centre - axis) / max(float(xmax - xmin), 1.0)


def alpha_box(image):
    """The drawn rectangle of a frame, or None when the frame is empty."""
    return image.convert("RGBA").getbbox()


# --- the gate -----------------------------------------------------------------------


def load_manifest(pack: Path, report: Report) -> dict | None:
    path = pack / "pack.json"
    if not path.is_file():
        report.block("%s: no pack.json (a pack without a manifest has no canvas, anchor, "
                     "facing or licence, and cannot be imported)" % pack.name)
        return None
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        report.block("%s: pack.json is not JSON (%s)" % (pack.name, error))
        return None
    if not isinstance(manifest, dict):
        report.block("%s: pack.json is not an object" % pack.name)
        return None

    kind = str(manifest.get("kind", ""))
    if kind not in KINDS:
        report.block("%s: kind %r is not one of %s" % (pack.name, kind, ", ".join(KINDS)))
        return None
    if not isinstance(manifest.get("canvas"), list) or len(manifest["canvas"]) != 2:
        report.block("%s: canvas must be [width, height]" % pack.name)
    if not isinstance(manifest.get("anchor"), dict):
        report.block("%s: anchor must be an object, e.g. {\"x\": \"centre\", \"y\": \"bottom\"}"
                     % pack.name)
    if str(manifest.get("licence", "")).strip().lower() not in LICENCES:
        report.block("%s: licence %r is not one this repository may import (%s)"
                     % (pack.name, manifest.get("licence"), ", ".join(LICENCES)))
    if str(manifest.get("source", "")).strip() == "":
        report.block("%s: the pack does not say where the art came from" % pack.name)
    facing = str(manifest.get("facing", "")).strip().lower()
    if kind == "plates":
        if facing not in ("not-applicable", "n/a", "right"):
            report.block("%s: plates must declare facing not-applicable or right, not %r"
                         % (pack.name, facing))
    elif facing != "right":
        report.block("%s: facing must be \"right\" (the game mirrors the left side); this "
                     "pack declares %r" % (pack.name, manifest.get("facing")))
    return manifest


def frames_of(pack: Path) -> list[Path]:
    return sorted(pack.rglob("*.png"))


def check_plates(pack: Path, manifest: dict, report: Report) -> None:
    declared = tuple(manifest.get("canvas", [0, 0]))
    for path in frames_of(pack):
        image = Image.open(path)
        name = path.name
        expected = declared
        if name.startswith("field_"):
            expected = LANE if declared == LANE else declared
        elif name.startswith("mid_"):
            expected = (declared[0], MID_BAND[1])
        elif name.startswith("ground_"):
            expected = GROUND_TILE
        report.frames += 1
        if tuple(image.size) != tuple(expected):
            report.block("%s: %s is %dx%d, the contract for that file is %dx%d"
                         % (pack.name, name, image.size[0], image.size[1],
                            expected[0], expected[1]))


def check_structures(pack: Path, manifest: dict, report: Report) -> None:
    declared = tuple(manifest.get("canvas", [0, 0]))
    # One pack may hold more than one kind of structure - a base is a different box from a
    # turret - so a pack may declare `canvases` per role. Without it, every file in the pack
    # is held to the single `canvas`.
    per_role = {str(role): tuple(size)
                for role, size in (manifest.get("canvases") or {}).items()}
    for path in frames_of(pack):
        expected = declared
        for role, size in per_role.items():
            if path.name.startswith(role + "_"):
                expected = size
                break
        image = Image.open(path)
        report.frames += 1
        if tuple(image.size) != expected:
            report.block("%s: %s is %dx%d, the pack declares %dx%d for it"
                         % (pack.name, path.relative_to(pack), image.size[0], image.size[1],
                            expected[0], expected[1]))
            continue
        box = alpha_box(image)
        if box is None:
            report.block("%s: %s has no visible pixels" % (pack.name, path.relative_to(pack)))
            continue
        x0, _, x1, y1 = box
        if y1 != image.size[1]:
            report.block("%s: %s stands on row %d of %d; a structure must sit on the bottom "
                         "row so it lands on the ground line"
                         % (pack.name, path.relative_to(pack), y1, image.size[1]))
        centre = 0.5 * (x0 + x1)
        if abs(centre - image.size[0] / 2.0) > STRUCTURE_CENTRE_TOLERANCE:
            report.block("%s: %s is centred on column %.1f of %d"
                         % (pack.name, path.relative_to(pack), centre, image.size[0]))


def check_units(pack: Path, manifest: dict, report: Report) -> None:
    declared = tuple(manifest.get("canvas", [0, 0]))
    if declared != UNIT_CANVAS:
        report.block("%s: unit packs must declare the %dx%d canvas the game renders at, not "
                     "%dx%d" % (pack.name, UNIT_CANVAS[0], UNIT_CANVAS[1],
                                declared[0], declared[1]))
    biases: list[float] = []
    unreadable = 0
    units = sorted(p for p in pack.glob("units/*") if p.is_dir())
    if not units:
        report.block("%s: declares kind units but carries no units/ directory" % pack.name)
        return
    for unit in units:
        for cycle in CYCLES:
            for team in TEAMS:
                directory = unit / cycle / team
                found = sorted(directory.glob("*.png")) if directory.is_dir() else []
                if not found:
                    report.block("%s: %s has no %s frames for the %s team"
                                 % (pack.name, unit.name, cycle, team))
                    continue
                for path in found:
                    report.frames += 1
                    image = Image.open(path)
                    if tuple(image.size) != UNIT_CANVAS:
                        report.block("%s: %s is %dx%d; a unit frame must be %dx%d (any other "
                                     "canvas is the same sprite at another scale)"
                                     % (pack.name, path.relative_to(pack), image.size[0],
                                        image.size[1], UNIT_CANVAS[0], UNIT_CANVAS[1]))
                        continue
                    box = alpha_box(image)
                    if box is None:
                        report.block("%s: %s has no visible pixels"
                                     % (pack.name, path.relative_to(pack)))
                        continue
                    x0, y0, x1, y1 = box
                    # PIL's box is exclusive on the right and the bottom: the last drawn row
                    # is y1 - 1.
                    feet = y1 - 1
                    if abs(feet - UNIT_FEET_ROW) > UNIT_FEET_TOLERANCE:
                        report.block("%s: %s has its feet on row %d, the anchor is row %d "
                                     "(padding under the feet floats the figure)"
                                     % (pack.name, path.relative_to(pack), feet,
                                        UNIT_FEET_ROW))
                    centre = 0.5 * (x0 + x1)
                    if abs(centre - UNIT_CENTRE) > UNIT_CENTRE_TOLERANCE:
                        report.block("%s: %s is centred on column %.1f, more than %.0f px "
                                     "from %.0f" % (pack.name, path.relative_to(pack),
                                                    centre, UNIT_CENTRE_TOLERANCE,
                                                    UNIT_CENTRE))
                    height = y1 - y0
                    if not (UNIT_HEIGHT_BAND[0] <= height <= UNIT_HEIGHT_BAND[1]):
                        report.block("%s: %s is %d px tall, outside the %d-%d px band the "
                                     "game's display height assumes"
                                     % (pack.name, path.relative_to(pack), height,
                                        UNIT_HEIGHT_BAND[0], UNIT_HEIGHT_BAND[1]))
                    bias = face_bias(image)
                    if bias is None:
                        unreadable += 1
                    else:
                        biases.append(bias)
    if biases:
        mean = sum(biases) / float(len(biases))
        if mean <= -FACING_MARGIN:
            report.block("%s: the sheet reads as facing LEFT (mean face bias %+.3f over %d "
                         "frames) while the pack declares right-facing"
                         % (pack.name, mean, len(biases)))
        elif abs(mean) <= FACING_MARGIN:
            report.warn("%s: the facing measurement could not read this sheet (mean bias "
                        "%+.3f); the declaration stands and a person must confirm it"
                        % (pack.name, mean))
    if unreadable:
        report.warn("%s: %d frame(s) carried no readable face region; the declaration stands "
                    "for those" % (pack.name, unreadable))


def check_interface(pack: Path, report: Report) -> None:
    for path in sorted((pack / "ui" / "portraits").glob("*.png")):
        image = Image.open(path)
        if tuple(image.size) != PORTRAIT:
            report.block("%s: portrait %s is %dx%d, the slot reads 64x64"
                         % (pack.name, path.name, image.size[0], image.size[1]))
    for path in sorted((pack / "ui" / "icons").glob("*.png")):
        image = Image.open(path)
        if tuple(image.size) != ROLE_ICON:
            report.block("%s: icon %s is %dx%d, the bar reads 32x32"
                         % (pack.name, path.name, image.size[0], image.size[1]))


def validate(root: Path = None) -> Report:
    """Check every pack under `assets/packs/`, in name order, and return the findings."""
    report = Report()
    if Image is None:
        report.block("Pillow is not importable in this interpreter, so no pack can be "
                     "measured")
        return report
    directory = Path(root) if root is not None else PACKS
    if not directory.is_dir():
        report.warn("no %s directory: no outside art is staged" % directory.name)
        return report
    packs = sorted(p for p in directory.iterdir() if p.is_dir())
    for pack in packs:
        report.packs.append(pack.name)
        manifest = load_manifest(pack, report)
        if manifest is None:
            continue
        kind = str(manifest.get("kind", ""))
        if kind == "plates":
            check_plates(pack, manifest, report)
        elif kind == "structures":
            check_structures(pack, manifest, report)
        elif kind == "units":
            check_units(pack, manifest, report)
        check_interface(pack, report)
    return report


def self_test() -> int:
    """Prove the facing rule moves: mirror the shipped roster and see what the gate catches.

    The cleaned delivery is the committed art whose facing is declared and whose frames the
    brightness rule can read, so its mirror is a right-facing sheet turned into a left-facing
    one. This prints how many of those the measurement catches and how many it cannot read,
    because a rule that catches nothing would pass every pack silently.
    """
    if Image is None:
        print(json.dumps({"status": "BLOCKED", "detail": "Pillow is not importable"}))
        return 1
    caught = 0
    unreadable = 0
    passed_anyway = 0
    checked = 0
    teams = sorted({path.parent for path in FACING_REFERENCE.glob("*/idle/teams/blue/*.png")})
    for team_dir in teams:
        checked += 1
        biases = []
        for frame in sorted(team_dir.glob("*.png")):
            bias = face_bias(Image.open(frame).transpose(Image.FLIP_LEFT_RIGHT))
            if bias is None:
                unreadable += 1
            else:
                biases.append(bias)
        if not biases:
            continue
        mean = sum(biases) / float(len(biases))
        if mean <= -FACING_MARGIN:
            caught += 1
        else:
            passed_anyway += 1
    ok = caught > 0 and passed_anyway < checked
    print(json.dumps({
        "suite": "asset_packs_self_test",
        "units_mirrored": checked,
        "mirrors_blocked": caught,
        "mirrors_the_rule_cannot_read": passed_anyway,
        "unreadable_frames": unreadable,
        "status": "PASS" if ok else "FAIL",
        "detail": "a mirrored sheet that the head-brightness rule cannot read is caught by "
                  "nothing but the declaration; the count above is how much of the roster "
                  "the measurement covers",
    }))
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Validate assets/packs/ before import.")
    parser.add_argument("--self-test", action="store_true",
                        help="prove the facing rule catches mirrored sheets")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument("--root", default=None, help="check another directory instead")
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()

    report = validate(Path(args.root) if args.root else None)
    summary = report.as_dict()
    summary["suite"] = "asset_packs"
    if args.json:
        print(json.dumps(summary))
    else:
        print("asset packs: %d pack(s), %d frame(s)" % (len(report.packs), report.frames))
        for message in report.blocking:
            print("BLOCK  " + message)
        for message in report.warnings:
            print("warn   " + message)
        print("%s: %d blocking" % (summary["status"], len(report.blocking)))
    return 0 if not report.blocking else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
