"""Validate the delivery independently of Godot. Run after generate_bgfx.py."""

from colorsys import rgb_to_hsv
from statistics import mean

from PIL import Image, ImageChops, ImageStat

from generate_bgfx import DATA, OUT


def difference(a, b):
    # Premultiplication discounts faint glows and invisible RGB.
    diff = ImageChops.difference(a.convert("RGBa"), b.convert("RGBa"))
    return mean(ImageStat.Stat(diff).mean) / 255


def team(color):
    h, s, v = rgb_to_hsv(*(x / 255 for x in color[:3]))
    return s > 0.62 and v > 0.5 and (200 <= h * 360 <= 245 or 15 <= h * 360 <= 40)


def check(path, spec):
    s, n = spec["size"], spec["frames"]
    errors = []
    with Image.open(path) as im:
        if im.format != "PNG" or im.size != (s * n, s) or "A" not in im.getbands():
            raise ValueError("format/geometry/alpha")
        colors = im.convert("RGBA").getcolors(24)
        if colors is None:
            raise ValueError(">24 colors")
        ink = sum(count * c[3] for count, c in colors)
        if not ink or sum(count * c[3] for count, c in colors if team(c)) >= ink * 0.4:
            errors.append("empty/team")
        frames = [im.crop((i * s, 0, (i + 1) * s, s)).convert("RGBA") for i in range(n)]
        if any(f.getpixel((x, y))[3] for f in frames for x in (0, s - 1) for y in (0, s - 1)):
            errors.append("corners")
        seam = difference(frames[0], frames[-1])
        if spec["copies"]:
            steps = [difference(a, b) for a, b in zip(frames, frames[1:])]
            if not mean(steps) or seam > min(0.08, mean(steps) * 2):
                errors.append("seam")
        elif any(ImageStat.Stat(f.getchannel("A")).mean[0] > 0.255 for f in frames[:: n - 1]):
            errors.append("endpoints")
        if path.stat().st_size > 300000:
            errors.append("bytes")
        return len(colors), seam, errors


def main():
    expected = {
        f"bgfx_{era}_{key}_sheet.png": spec
        for era, effects in DATA.items()
        for key, spec in effects.items()
    }
    files = set(OUT.glob("*.png"))
    total = sum(p.stat().st_size for p in files)
    failed = (
        len(DATA) != 12
        or len(expected) != 29
        or {p.name for p in files} != set(expected)
        or total >= 1500000
    )
    print("| Sheet | Frames | px/frame | kB | RGBA colors | Seam % | Result |")
    print("|---|---:|---:|---:|---:|---:|---|")
    for name, spec in expected.items():
        path = OUT / name
        try:
            colors, seam, errors = check(path, spec)
            if name != spec["file"]:
                errors.append("filename")
            result = "FAIL " + ",".join(errors) if errors else "PASS"
            print(
                f"| {name} | {spec['frames']} | {spec['size']} | {path.stat().st_size / 1000:.2f} | {colors} | {100 * seam:.3f} | {result} |"
            )
            failed |= bool(errors)
        except (OSError, ValueError) as exc:
            print(f"| {name} | | | | | | FAIL {exc} |")
            failed = True
    print(f"\n{len(files)} PNGs, {total} bytes, {'FAIL' if failed else 'PASS'}")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
