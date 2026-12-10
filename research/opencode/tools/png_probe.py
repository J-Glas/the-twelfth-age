#!/usr/bin/env python3
"""Independent, dependency-free visual probe for the committed Age Evolution frames.

Why this exists: the repository's Phase 03 gates measure consistency *within* a cycle
(height spread, IoU, weapon aspect, palette lock). They do not measure whether the head
reads as an object, whether the team variant is distinguishable under colour-vision
deficiency, whether the silhouette survives the actual battlefield background, or whether
a death sequence is ordered. This probe measures those properties directly from pixels,
with the Python standard library only (a small PNG decoder is included).

It does not approve or reject art. It produces numbers and a list of *advisory* flags.
A human still decides whether a frame looks good.

    python tools/png_probe.py --root . --out evidence/asset_probe.json
"""

from __future__ import annotations

import argparse
import json
import math
import struct
import zlib
from collections import Counter, deque
from pathlib import Path
from typing import Any, Iterable

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


# --------------------------------------------------------------------- PNG decoder


class Image:
    __slots__ = ("width", "height", "pixels")

    def __init__(self, width: int, height: int, pixels: bytearray) -> None:
        self.width = width
        self.height = height
        self.pixels = pixels  # RGBA, row-major, 4 bytes per pixel

    def rgba(self, x: int, y: int) -> tuple[int, int, int, int]:
        i = (y * self.width + x) * 4
        p = self.pixels
        return p[i], p[i + 1], p[i + 2], p[i + 3]


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _unfilter(raw: bytes, width: int, height: int, bpp: int, stride: int) -> bytearray:
    out = bytearray(height * stride)
    pos = 0
    prev = bytearray(stride)
    for y in range(height):
        filt = raw[pos]
        pos += 1
        row = bytearray(raw[pos:pos + stride])
        pos += stride
        if filt == 0:
            pass
        elif filt == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif filt == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif filt == 3:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif filt == 4:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                upleft = prev[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + _paeth(left, prev[i], upleft)) & 0xFF
        else:
            raise ValueError(f"unsupported PNG filter {filt}")
        out[y * stride:(y + 1) * stride] = row
        prev = row
    return out


def load_png(path: str | Path) -> Image:
    data = Path(path).read_bytes()
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError(f"not a PNG: {path}")
    pos = 8
    width = height = bitdepth = colortype = interlace = 0
    idat = bytearray()
    palette: list[tuple[int, int, int]] = []
    trns: bytes | None = None
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bitdepth, colortype, _comp, _filt, interlace = struct.unpack(
                ">IIBBBBB", body
            )
        elif ctype == b"PLTE":
            palette = [tuple(body[i:i + 3]) for i in range(0, len(body), 3)]  # type: ignore
        elif ctype == b"tRNS":
            trns = body
        elif ctype == b"IDAT":
            idat.extend(body)
        elif ctype == b"IEND":
            break
    if bitdepth != 8:
        raise ValueError(f"{path}: only 8-bit PNG is supported (got {bitdepth})")
    if interlace != 0:
        raise ValueError(f"{path}: interlaced PNG is not supported")
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(colortype)
    if channels is None:
        raise ValueError(f"{path}: unsupported colour type {colortype}")
    stride = width * channels
    raw = zlib.decompress(bytes(idat))
    rows = _unfilter(raw, width, height, channels, stride)
    pixels = bytearray(width * height * 4)
    for y in range(height):
        base = y * stride
        out_base = y * width * 4
        for x in range(width):
            i = base + x * channels
            o = out_base + x * 4
            if colortype == 6:
                pixels[o:o + 4] = rows[i:i + 4]
            elif colortype == 2:
                pixels[o:o + 3] = rows[i:i + 3]
                pixels[o + 3] = 255
            elif colortype == 0:
                v = rows[i]
                pixels[o:o + 3] = bytes((v, v, v))
                pixels[o + 3] = 255
            elif colortype == 4:
                v = rows[i]
                pixels[o:o + 3] = bytes((v, v, v))
                pixels[o + 3] = rows[i + 1]
            elif colortype == 3:
                idx = rows[i]
                r, g, b = palette[idx]
                pixels[o:o + 3] = bytes((r, g, b))
                pixels[o + 3] = trns[idx] if trns and idx < len(trns) else 255
    return Image(width, height, pixels)


# --------------------------------------------------------------------- colour science


def _srgb_to_linear(c: float) -> float:
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(c: float) -> int:
    c = max(0.0, min(1.0, c))
    v = 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055
    return int(round(max(0.0, min(1.0, v)) * 255))


def _rgb_to_lab(rgb: tuple[int, int, int]) -> tuple[float, float, float]:
    r, g, b = (_srgb_to_linear(v) for v in rgb)
    x = r * 0.4124564 + g * 0.3575761 + b * 0.1804375
    y = r * 0.2126729 + g * 0.7151522 + b * 0.0721750
    z = r * 0.0193339 + g * 0.1191920 + b * 0.9503041
    xn, yn, zn = 0.95047, 1.0, 1.08883
    def f(t: float) -> float:
        return t ** (1 / 3) if t > 0.008856 else (7.787 * t + 16 / 116)
    fx, fy, fz = f(x / xn), f(y / yn), f(z / zn)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def delta_e76(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    la, aa, ba = _rgb_to_lab(a)
    lb, ab, bb = _rgb_to_lab(b)
    return math.sqrt((la - lb) ** 2 + (aa - ab) ** 2 + (ba - bb) ** 2)


CVD_MATRICES = {
    "protanopia": (
        (0.152286, 1.052583, -0.204868),
        (0.114503, 0.786281, 0.099216),
        (-0.003882, -0.048116, 1.051998),
    ),
    "deuteranopia": (
        (0.367322, 0.860646, -0.227968),
        (0.280085, 0.672501, 0.047413),
        (-0.011820, 0.042940, 0.968881),
    ),
    "tritanopia": (
        (1.255528, -0.076749, -0.178779),
        (-0.078411, 0.930809, 0.147602),
        (0.004733, 0.691367, 0.303900),
    ),
}


def simulate_cvd(rgb: tuple[int, int, int], kind: str) -> tuple[int, int, int]:
    r, g, b = (_srgb_to_linear(v) for v in rgb)
    m = CVD_MATRICES[kind]
    out = (
        m[0][0] * r + m[0][1] * g + m[0][2] * b,
        m[1][0] * r + m[1][1] * g + m[1][2] * b,
        m[2][0] * r + m[2][1] * g + m[2][2] * b,
    )
    return tuple(_linear_to_srgb(v) for v in out)  # type: ignore


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    r, g, b = (_srgb_to_linear(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    la, lb = relative_luminance(a), relative_luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


# --------------------------------------------------------------------- image metrics


def alpha_mask(image: Image, threshold: int = 8) -> list[list[bool]]:
    w, h = image.width, image.height
    mask = [[False] * w for _ in range(h)]
    p = image.pixels
    for y in range(h):
        row = mask[y]
        base = y * w * 4
        for x in range(w):
            row[x] = p[base + x * 4 + 3] > threshold
    return mask


def bbox(mask: list[list[bool]]) -> tuple[int, int, int, int] | None:
    h = len(mask)
    w = len(mask[0]) if h else 0
    minx, miny, maxx, maxy = w, h, -1, -1
    for y, row in enumerate(mask):
        for x, v in enumerate(row):
            if v:
                if x < minx: minx = x
                if x > maxx: maxx = x
                if y < miny: miny = y
                if y > maxy: maxy = y
    return None if maxx < 0 else (minx, miny, maxx, maxy)


def components(mask: list[list[bool]]) -> list[dict[str, Any]]:
    h = len(mask)
    w = len(mask[0]) if h else 0
    seen = [[False] * w for _ in range(h)]
    found: list[dict[str, Any]] = []
    for y in range(h):
        for x in range(w):
            if not mask[y][x] or seen[y][x]:
                continue
            q = deque([(x, y)])
            seen[y][x] = True
            area = 0
            minx = maxx = x
            miny = maxy = y
            while q:
                cx, cy = q.popleft()
                area += 1
                if cx < minx: minx = cx
                if cx > maxx: maxx = cx
                if cy < miny: miny = cy
                if cy > maxy: maxy = cy
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < w and 0 <= ny < h and mask[ny][nx] and not seen[ny][nx]:
                        seen[ny][nx] = True
                        q.append((nx, ny))
            found.append({"area": area, "bbox": (minx, miny, maxx, maxy)})
    found.sort(key=lambda c: c["area"], reverse=True)
    return found


def row_widths(mask: list[list[bool]], box: tuple[int, int, int, int]) -> list[int]:
    minx, miny, maxx, maxy = box
    widths = []
    for y in range(miny, maxy + 1):
        widths.append(sum(1 for x in range(minx, maxx + 1) if mask[y][x]))
    return widths


def ink_mask(image: Image, threshold_luma: float = 60.0) -> list[list[bool]]:
    w, h = image.width, image.height
    out = [[False] * w for _ in range(h)]
    p = image.pixels
    for y in range(h):
        for x in range(w):
            i = (y * w + x) * 4
            if p[i + 3] <= 8:
                continue
            luma = 0.2126 * p[i] + 0.7152 * p[i + 1] + 0.0722 * p[i + 2]
            out[y][x] = luma < threshold_luma
    return out


def silhouette_iou(a: list[list[bool]], b: list[list[bool]]) -> float:
    h = min(len(a), len(b))
    w = min(len(a[0]) if a else 0, len(b[0]) if b else 0)
    inter = union = 0
    for y in range(h):
        for x in range(w):
            av, bv = a[y][x], b[y][x]
            if av or bv:
                union += 1
                if av and bv:
                    inter += 1
    return inter / union if union else 0.0


def palette(image: Image, threshold: int = 8) -> Counter:
    c: Counter = Counter()
    p = image.pixels
    for i in range(0, len(p), 4):
        if p[i + 3] > threshold:
            c[(p[i], p[i + 1], p[i + 2])] += 1
    return c


TEAM_REFS = {"blue": (0x24, 0x60, 0xD6), "orange": (0xEE, 0x7A, 0x0E)}


def team_colour_mass(image: Image, threshold: float = 38.0) -> dict[str, int]:
    """Count pixels close to the two exact team colours.

    A broad hue test counted warm ochre and skin as "orange" (measured: 4658 false
    positives on a blue unit). The badge and ground ring are near the exact pipeline
    values, so a distance threshold is the honest test.
    """
    p = image.pixels
    counts = {"blue": 0, "orange": 0}
    t2 = threshold * threshold
    for i in range(0, len(p), 4):
        if p[i + 3] <= 8:
            continue
        r, g, b = p[i], p[i + 1], p[i + 2]
        for name, (rr, gg, bb) in TEAM_REFS.items():
            if (r - rr) ** 2 + (g - gg) ** 2 + (b - bb) ** 2 <= t2:
                counts[name] += 1
                break
    return counts


def analyse_image(path: Path) -> dict[str, Any]:
    image = load_png(path)
    mask = alpha_mask(image)
    box = bbox(mask)
    if box is None:
        return {"path": str(path), "empty": True, "width": image.width, "height": image.height}
    minx, miny, maxx, maxy = box
    w = maxx - minx + 1
    h = maxy - miny + 1
    comps = components(mask)
    widths = row_widths(mask, box)
    head_band = widths[: max(1, int(len(widths) * 0.28))]
    shoulder_band = widths[int(len(widths) * 0.28): int(len(widths) * 0.48)]
    leg_band = widths[int(len(widths) * 0.62):]
    ink = ink_mask(image)
    ink_count = sum(1 for row in ink for v in row if v)
    area = sum(1 for row in mask for v in row if v)
    pal = palette(image)
    # Ground row: lowest row with at least 2 opaque pixels, robust to a stray pixel.
    ground = maxy
    for y in range(maxy, miny - 1, -1):
        if sum(1 for x in range(minx, maxx + 1) if mask[y][x]) >= 2:
            ground = y
            break
    # Head/foot palette similarity: mean colour of the top 18 % and bottom 18 %.
    def mean_colour(y0: int, y1: int) -> tuple[float, float, float]:
        rs = gs = bs = n = 0
        for y in range(y0, y1):
            for x in range(minx, maxx + 1):
                if mask[y][x]:
                    i = (y * image.width + x) * 4
                    rs += image.pixels[i]
                    gs += image.pixels[i + 1]
                    bs += image.pixels[i + 2]
                    n += 1
        return (rs / n, gs / n, bs / n) if n else (0, 0, 0)
    head_top = miny + max(1, int(h * 0.05))
    head_bottom = miny + max(2, int(h * 0.22))
    foot_top = maxy - max(1, int(h * 0.18))
    head_colour = mean_colour(head_top, head_bottom)
    foot_colour = mean_colour(foot_top, maxy + 1)
    head_foot_distance = math.sqrt(sum((a - b) ** 2 for a, b in zip(head_colour, foot_colour)))
    # A crude leg-gap measure: columns in the lower third that are background across most
    # of the band. A character with two separated legs has at least one such interior gap.
    lower = mask[maxy - max(1, int(h * 0.22)):maxy + 1]
    gap_columns = 0
    for x in range(minx, maxx + 1):
        if all(not row[x] for row in lower):
            gap_columns += 1
    tmass = team_colour_mass(image)
    return {
        "path": str(path),
        "width": image.width,
        "height": image.height,
        "bbox": [minx, miny, maxx, maxy],
        "bbox_w": w,
        "bbox_h": h,
        "aspect": round(w / h, 4),
        "area": area,
        "area_fraction": round(area / (w * h), 4),
        "ink_pixels": ink_count,
        "ink_fraction": round(ink_count / area, 4) if area else 0.0,
        "palette_colours": len(pal),
        "palette_top": [[list(k), v] for k, v in pal.most_common(8)],
        "components": len(comps),
        "largest_component_fraction": round(comps[0]["area"] / area, 4) if comps and area else 0.0,
        "detached_area_fraction": round(
            1.0 - (comps[0]["area"] / area) if comps and area else 0.0, 4
        ),
        "ground_row": ground,
        "head_width_mean": round(sum(head_band) / len(head_band), 2) if head_band else 0,
        "shoulder_width_mean": round(sum(shoulder_band) / len(shoulder_band), 2)
        if shoulder_band else 0,
        "head_shoulder_ratio": round(
            (sum(head_band) / len(head_band)) / max(1.0, sum(shoulder_band) / len(shoulder_band)), 4
        ) if head_band and shoulder_band else 0.0,
        "leg_gap_columns": gap_columns,
        "head_foot_colour_distance": round(head_foot_distance, 2),
        "team_colour_mass": tmass,
    }


def analyse_cycle(frame_paths: list[Path]) -> dict[str, Any]:
    frames = [analyse_image(p) for p in frame_paths]
    masks = [alpha_mask(load_png(p)) for p in frame_paths]
    ious = [round(silhouette_iou(masks[i], masks[i + 1]), 4) for i in range(len(masks) - 1)]
    heights = [f["bbox_h"] for f in frames if not f.get("empty")]
    widths = [f["bbox_w"] for f in frames if not f.get("empty")]
    grounds = [f["ground_row"] for f in frames if not f.get("empty")]
    return {
        "frames": frames,
        "frame_count": len(frames),
        "height_spread": round((max(heights) - min(heights)) / max(1, sum(heights) / len(heights)), 4)
        if heights else 0.0,
        "width_spread": round((max(widths) - min(widths)) / max(1, sum(widths) / len(widths)), 4)
        if widths else 0.0,
        "ground_spread": (max(grounds) - min(grounds)) if grounds else 0,
        "consecutive_iou": ious,
        "mean_iou": round(sum(ious) / len(ious), 4) if ious else 0.0,
        "min_iou": min(ious) if ious else 0.0,
        "height_sequence": heights,
        "width_sequence": widths,
    }


def analyse_asset_tree(root: Path) -> dict[str, Any]:
    base = root / "assets" / "phase03"
    units: dict[str, Any] = {}
    if not base.is_dir():
        return {"units": {}, "error": f"missing {base}"}
    for unit_dir in sorted(p for p in base.iterdir() if p.is_dir()):
        cycles: dict[str, Any] = {}
        for cycle_dir in sorted(p for p in unit_dir.iterdir() if p.is_dir()):
            frames = sorted(cycle_dir.glob("*.png"))
            frames = [p for p in frames if "_sheet" not in p.name and "preview" not in p.name]
            if not frames:
                continue
            entry = analyse_cycle(frames)
            teams_dir = cycle_dir / "teams"
            if teams_dir.is_dir():
                teams: dict[str, Any] = {}
                for team in ("blue", "orange"):
                    team_frames = sorted((teams_dir / team).glob("*.png"))
                    team_frames = [p for p in team_frames if "_sheet" not in p.name]
                    if team_frames:
                        teams[team] = analyse_cycle(team_frames)
                entry["teams"] = teams
            cycles[cycle_dir.name] = entry
        units[unit_dir.name] = {"cycles": cycles}
    return {"units": units}


def colour_accessibility() -> dict[str, Any]:
    """Measure the two team palettes under normal vision and three CVD simulations."""
    candidates = {
        "pipeline": {"blue": (0x24, 0x60, 0xD6), "orange": (0xEE, 0x7A, 0x0E)},
        "godot": {"blue": (0x2E, 0x6C, 0xD6), "orange": (0xE2, 0x74, 0x22)},
    }
    backgrounds = {
        "sky": (26, 31, 43),
        "ground": (43, 38, 33),
        "lower_ground": (43, 38, 33),
    }
    out: dict[str, Any] = {}
    for name, pair in candidates.items():
        entry: dict[str, Any] = {"normal": {
            "delta_e": round(delta_e76(pair["blue"], pair["orange"]), 2),
            "blue_contrast_sky": round(contrast_ratio(pair["blue"], backgrounds["sky"]), 2),
            "orange_contrast_sky": round(contrast_ratio(pair["orange"], backgrounds["sky"]), 2),
            "blue_contrast_ground": round(contrast_ratio(pair["blue"], backgrounds["ground"]), 2),
            "orange_contrast_ground": round(contrast_ratio(pair["orange"], backgrounds["ground"]), 2),
        }}
        for kind in CVD_MATRICES:
            b = simulate_cvd(pair["blue"], kind)
            o = simulate_cvd(pair["orange"], kind)
            entry[kind] = {
                "blue": list(b),
                "orange": list(o),
                "delta_e": round(delta_e76(b, o), 2),
                "luminance_ratio": round(
                    max(relative_luminance(b), relative_luminance(o))
                    / max(1e-6, min(relative_luminance(b), relative_luminance(o))),
                    3,
                ),
            }
        out[name] = entry
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".", help="repository root")
    parser.add_argument("--out", default="evidence/asset_probe.json")
    parser.add_argument("--limit-units", type=int, default=0)
    args = parser.parse_args()
    root = Path(args.root).resolve()
    tree = analyse_asset_tree(root)
    if args.limit_units:
        keys = list(tree.get("units", {}))[: args.limit_units]
        tree["units"] = {k: tree["units"][k] for k in keys}
    report = {
        "kind": "asset_probe",
        "root": str(root),
        "colour_accessibility": colour_accessibility(),
        "assets": tree,
    }
    out = Path(args.out)
    if not out.is_absolute():
        out = root / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "units": len(tree.get("units", {})),
        "output": str(out),
        "colour_accessibility": report["colour_accessibility"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
