"""Crunch gate for the ages 7-12 ambient detail/animation pass.

The general `tools/verify_bgfx.py` gate proves format, palette, seams and size. This gate is
stricter for the six eras in this task: each sheet must carry enough readable pixel detail,
measured as palette/luminance separation and non-empty coverage, and enough frame-to-frame
motion to read as an animation rather than a static overlay. Ages 1-6 must remain bit-exact
against the pre-pass baseline recorded in docs/crunch/bgfx_baseline_hashes.json.
"""

import colorsys
import hashlib
import json
import unittest
from pathlib import Path
from statistics import mean

from PIL import Image, ImageChops, ImageStat

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "game/data/ambient.json").read_text(encoding="utf-8"))
OUT = ROOT / "game/assets/battlefield/ambient"
BASELINE = ROOT / "docs/crunch/bgfx_baseline_hashes.json"

SCOPED_ERAS = ("world_war", "modern_age", "near_future", "cyberpunk", "orbital", "cosmic_age")
SCIFI_ERAS = ("near_future", "cyberpunk", "orbital", "cosmic_age")

# Floors are deliberately modest: they are a regression floor for readability and motion,
# not a taste judgement. `colors` counts RGBA entries in the whole strip and is capped at 24
# by the general verifier. `coverage` is the mean share of pixels with alpha > 30.
# `activity` is the mean premultiplied RGBA difference between consecutive frames.
DETAIL_FLOORS = {
    "world_war/flak": {"colors": 7, "luma_bins": 5, "coverage": 0.058, "activity": 0.018},
    "world_war/searchlight": {"colors": 12, "luma_bins": 2, "coverage": 0.121, "activity": 0.013},
    "world_war/tracer": {"colors": 5, "luma_bins": 3, "coverage": 0.0020, "activity": 0.0045},
    "modern_age/jet": {"colors": 8, "luma_bins": 3, "coverage": 0.0090, "activity": 0.0080},
    "modern_age/flare": {"colors": 9, "luma_bins": 4, "coverage": 0.047, "activity": 0.017},
    "near_future/drone": {"colors": 8, "luma_bins": 5, "coverage": 0.0165, "activity": 0.011},
    "near_future/holo_ring": {"colors": 8, "luma_bins": 4, "coverage": 0.054, "activity": 0.041},
    "cyberpunk/neon_rain": {"colors": 7, "luma_bins": 2, "coverage": 0.0275, "activity": 0.020},
    "cyberpunk/drone": {"colors": 11, "luma_bins": 5, "coverage": 0.116, "activity": 0.023},
    "cyberpunk/neon_flicker": {"colors": 7, "luma_bins": 4, "coverage": 0.060, "activity": 0.008},
    "orbital/orbital_laser": {"colors": 7, "luma_bins": 3, "coverage": 0.056, "activity": 0.015},
    "orbital/meteor": {"colors": 7, "luma_bins": 3, "coverage": 0.0145, "activity": 0.019},
    "orbital/satellite": {"colors": 9, "luma_bins": 5, "coverage": 0.083, "activity": 0.030},
    "cosmic_age/singularity": {"colors": 10, "luma_bins": 6, "coverage": 0.220, "activity": 0.054},
    "cosmic_age/rift": {"colors": 8, "luma_bins": 5, "coverage": 0.162, "activity": 0.043},
    "cosmic_age/shooting_stars": {"colors": 8, "luma_bins": 4, "coverage": 0.195, "activity": 0.044},
}


def sheet_frames(path: Path, spec: dict) -> list[Image.Image]:
    image = Image.open(path).convert("RGBA")
    size = int(spec["size"])
    return [image.crop((index * size, 0, (index + 1) * size, size)) for index in range(int(spec["frames"]))]


def difference(first: Image.Image, second: Image.Image) -> float:
    diff = ImageChops.difference(first.convert("RGBa"), second.convert("RGBa"))
    return mean(ImageStat.Stat(diff).mean) / 255


def sheet_metrics(path: Path, spec: dict) -> dict:
    frames = sheet_frames(path, spec)
    colors = set()
    luma_bins = set()
    coverage = []
    accent_energy = 0
    unsafe_red_green = 0
    for frame in frames:
        alpha = frame.getchannel("A").histogram()
        coverage.append(sum(alpha[31:]) / (frame.width * frame.height))
        for red, green, blue, alpha_value in frame.getdata():
            colors.add((red, green, blue, alpha_value))
            if alpha_value <= 30:
                continue
            luma_bins.add((red + green + blue) // 3 // 32)
            hue, saturation, value = colorsys.rgb_to_hsv(red / 255, green / 255, blue / 255)
            hue *= 360
            if alpha_value > 80 and saturation > 0.35 and value > 0.55:
                if 35 <= hue <= 60 or 175 <= hue <= 320:
                    accent_energy += 1
                if hue < 15 or hue > 345 or 70 < hue < 165:
                    unsafe_red_green += 1
    steps = [difference(first, second) for first, second in zip(frames, frames[1:])]
    return {
        "colors": len(colors),
        "luma_bins": len(luma_bins),
        "coverage": mean(coverage),
        "activity": mean(steps),
        "accent_energy": accent_energy,
        "unsafe_red_green": unsafe_red_green,
    }


class BgfxCrunchDetailTest(unittest.TestCase):
    def test_detail_and_animation_floors(self):
        failures = []
        measured = {}
        for era in SCOPED_ERAS:
            for key, spec in DATA[era].items():
                label = f"{era}/{key}"
                metrics = sheet_metrics(OUT / spec["file"], spec)
                measured[label] = metrics
                for metric, floor in DETAIL_FLOORS[label].items():
                    if metrics[metric] < floor:
                        failures.append(f"{label} {metric}={metrics[metric]:.4f} < {floor}")
        self.assertEqual([], failures)

    def test_scifi_energy_accents_never_use_red_or_green_coding(self):
        failures = []
        for era in SCIFI_ERAS:
            for key, spec in DATA[era].items():
                label = f"{era}/{key}"
                metrics = sheet_metrics(OUT / spec["file"], spec)
                if metrics["accent_energy"] < 200:
                    failures.append(f"{label} accent_energy={metrics['accent_energy']} < 200")
                if metrics["unsafe_red_green"]:
                    failures.append(f"{label} unsafe_red_green={metrics['unsafe_red_green']}")
        self.assertEqual([], failures)

    def test_ages_1_to_6_remain_bit_exact(self):
        baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
        failures = []
        for filename, row in sorted(baseline.items()):
            if row["era"] in SCOPED_ERAS:
                continue
            digest = hashlib.sha256((OUT / filename).read_bytes()).hexdigest()
            if digest != row["sha256"]:
                failures.append(f"{row['era']}/{row['key']} changed out of scope")
        self.assertEqual([], failures)


if __name__ == "__main__":
    unittest.main()
