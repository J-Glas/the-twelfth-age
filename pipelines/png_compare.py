"""Shared PNG pixel comparison for the pipeline checkers (phase07, phase10)."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image


def same_png_pixels(path: Path, payload: bytes) -> bool:
    if not path.is_file():
        return False
    try:
        with Image.open(path) as actual, Image.open(io.BytesIO(payload)) as expected:
            return (actual.size == expected.size
                    and actual.convert("RGBA").tobytes() == expected.convert("RGBA").tobytes())
    except (OSError, ValueError):
        return False
