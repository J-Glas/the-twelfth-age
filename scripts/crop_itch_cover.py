#!/usr/bin/env python3
"""Create the deterministic 630x500 itch.io cover crop.

The source is a current 1280x720 gameplay capture. The crop is centred on the
action and never resized, so pixel art keeps its original grid.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "reports" / "screenshots" / "m4a_mythic_action.png"
DEFAULT_OUTPUT = ROOT / "reports" / "screenshots" / "itch_cover.png"
SIZE = (630, 500)


def crop_cover(source: Path, output: Path) -> None:
    with Image.open(source) as image:
        if image.size != (1280, 720):
            raise ValueError(f"expected a 1280x720 source, got {image.size}")
        left = (image.width - SIZE[0]) // 2
        top = (image.height - SIZE[1]) // 2
        cover = image.crop((left, top, left + SIZE[0], top + SIZE[1]))
        output.parent.mkdir(parents=True, exist_ok=True)
        cover.save(output, format="PNG", optimize=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--check", action="store_true", help="verify the committed crop without writing")
    args = parser.parse_args()

    if args.check:
        with Image.open(args.output) as image:
            if image.size != SIZE:
                raise SystemExit(f"unexpected cover size: {image.size}")
        with Image.open(args.source) as source, Image.open(args.output) as cover:
            left = (source.width - SIZE[0]) // 2
            top = (source.height - SIZE[1]) // 2
            expected = source.crop((left, top, left + SIZE[0], top + SIZE[1]))
            if cover.convert("RGBA").tobytes() != expected.convert("RGBA").tobytes():
                raise SystemExit("itch_cover.png is not the documented centre crop")
        print("itch.io cover crop is up to date (630x500)")
        return 0

    crop_cover(args.source, args.output)
    print(f"wrote {args.output.relative_to(ROOT)} ({SIZE[0]}x{SIZE[1]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
