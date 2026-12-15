"""Draw the ambient strips on a half-resolution pixel grid, then double with nearest."""

import json
from math import cos, sin, tau
from pathlib import Path
from random import Random

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
FIELD = ROOT / "game/assets/battlefield"
OUT = FIELD / "ambient"
DATA = json.loads((ROOT / "game/data/ambient.json").read_text())
WHITE, CYAN, PINK, GOLD = "#fffdec", "#85fafa", "#ff76de", "#ffe892"
INK, STEEL, SILVER = "#201d36", "#564f72", "#bcc5d4"
VIOLET, LILAC, HAZE = "#9750ed", "#debaff", "#9854ed44"


def frame(key, i, spec):
    rng = Random(442)
    size = spec["size"] // 2
    im = Image.new("RGBA", (size, size))
    d = ImageDraw.Draw(im)
    n = spec["frames"]
    t = i / n
    phase = tau * t
    pulse = sin(phase)
    if not spec["copies"] and i in (0, n - 1):
        return im

    def oval(x, y, a, b, color):
        d.ellipse((x - a, y - b, x + a, y + b), color)

    def spark(x, y, r, color):
        d.line((x - r, y, x + r, y), color)
        d.line((x, y - r, x, y + r), color)
        d.point((x, y), WHITE)

    if key == "neon_rain":
        # Eight translated copies of each path close the loop on the torus.
        for row in range(24):
            u, v = rng.randrange(256), (row * 5 + rng.randrange(5)) % 128
            h = rng.choice([4, 8, 12])
            color = rng.choice([CYAN, PINK])
            for j in range(8):
                x, y = (u - 4 * (i + 8 * j)) % 256, (v + 16 * (i + 8 * j)) % 256
                for a in (x, x + 256):
                    for b in (y, y - 256):
                        d.line((a, b, a - h // 4, b + h), color + "60")
                        d.point((a - h // 4, b + h), color + "cb")
    elif key in ("drone", "satellite"):
        for j in range(2 if key == "drone" else 1):
            x = 64 + int(13 * pulse) + (j * 48 - 24 if key == "drone" else 0)
            y = int(52 + 4 * cos(phase + j) + j * 17)
            lamp = PINK if (i + j * 3) % 6 in (0, 1, 5) else STEEL
            if key == "drone":
                for w, alpha in [(16, "29"), (8, "41")]:
                    d.polygon(
                        [(x, y), (x - w - 10, y + 42), (x + w - 10, y + 42)], "#ccfffa" + alpha
                    )
                d.line((x - 14, y - 3, x + 14, y - 3), INK, 2)
                for a in (x - 12, x + 12):
                    oval(a, y - 4, 6, 1, STEEL)
                    d.line((a - 3, y - 5, a + 3, y - 5), SILVER)
                d.polygon(
                    [
                        (x - 9, y - 4),
                        (x - 4, y - 8),
                        (x + 5, y - 8),
                        (x + 9, y - 4),
                        (x + 5, y + 2),
                        (x - 5, y + 2),
                    ],
                    INK,
                )
                d.line((x - 5, y - 6, x + 4, y - 6), STEEL, 2)
                d.line((x - 3, y + 1, x + 2, y + 1), CYAN)
            else:
                d.line((x - 35, y + 7, x + 35, y - 7), INK, 3)
                for a in (-38, 12):
                    for col in range(5):
                        u = x + a + col * 5
                        v = y - (u - x) // 5
                        d.rectangle((u, v - 8, u + 5, v + 8), STEEL, INK)
                        d.line((u + 1, v - 7, u + 4, v - 7), LILAC)
                        d.line((u, v, u + 4, v), INK)
                d.rectangle((x - 7, y - 10, x + 7, y + 10), SILVER, INK, 2)
                d.rectangle((x + 1, y - 8, x + 5, y + 8), STEEL)
                d.line((x, y - 10, x, y - 21), INK, 2)
                d.chord((x - 9, y + 7, x + 9, y + 19), 0, 180, SILVER, INK)
            spark(x, y - 3 if key == "drone" else y - 21, 2, lamp)
    elif key == "neon_flicker":
        for r, color in [(32, HAZE), (26, PINK), (20, CYAN), (10, WHITE)]:
            points = [(64 + r * cos(k * tau / 6), 64 + r * sin(k * tau / 6)) for k in range(7)]
            d.line(points, color, 3 if r > 20 else 1)
        for y in range(30, 99):
            if y % 4 == 0:
                d.line((0, y, 127, y), 0)
            elif i in (3, 4, 8) and (y + i * 5) % 23 < 7:
                im.paste(im.crop((14, y, 110, y + 1)), (20, y))
    elif key == "singularity":
        for r, c in [
            (46, HAZE),
            (37, "#ba52f68a"),
            (32, VIOLET),
            (29, LILAC),
            (27, WHITE),
            (25, "#0e071b"),
        ]:
            oval(96, 96, r, r, c)
        for j in range(105):
            u = (rng.random() - t) % 1
            a = rng.random() * tau + phase
            x, y = 96 + (32 + 61 * u) * cos(a), 96 + (31 + 49 * u) * sin(a)
            if 0.06 < u < 0.94:
                spark(x, y, j % 2, LILAC if j % 4 else PINK)
        for j in range(9):
            points = []
            for k in range(110):
                a = phase + j * tau / 9 + k * 0.033
                r = 85 - k * 0.58
                x = r * cos(a)
                y = 0.26 * r * sin(a)
                if y < 0 and abs(x) < 28:
                    points = []
                    continue
                pos = (96 + x, 96 + y - 0.29 * x + 6)
                if points:
                    d.line(
                        [points[-1], pos],
                        [HAZE, VIOLET, PINK, LILAC, WHITE][k // 22],
                        3 if k < 44 else 2,
                    )
                points.append(pos)
    elif key in ("rift", "lightning"):
        bolt = key == "lightning"
        path = [
            (64 + rng.randrange(-7, 8) + (0 if bolt else int(3 * sin(phase + j))), 5 + j * 7)
            for j in range(17)
        ]
        if bolt:
            for j in (3, 6, 8, 11):
                x, y = path[j]
                u = 1 if j % 2 else -1
                d.line(
                    [(x, y), (x + 17 * u, y + 9), (x + 14 * u, y + 14), (x + 29 * u, y + 26)],
                    GOLD,
                    1,
                )
        else:
            for j in range(42):
                a = phase + j
                x, y = (
                    64 + (-1) ** j * (rng.randrange(12, 46) + 4 * cos(a)),
                    rng.randrange(12, 115) + 4 * sin(a),
                )
                if j % 5:
                    spark(x, y, j % 2, LILAC)
                else:
                    d.polygon([(x - 4, y), (x, y - 6), (x + 4, y + 2), (x - 2, y + 5)], INK, LILAC)
        w = [0, 2, 6, 3, 1, 5, 2, 0][i] if bolt else int(8 + 3 * pulse)
        for width, c in [
            (w * 2, "#ffff9233" if bolt else HAZE),
            (w, GOLD if bolt else VIOLET),
            (max(1, w // 2), WHITE),
        ]:
            d.line(path, c, width, joint="curve")
    elif key == "orbital_laser":
        w = [0, 1, 2, 4, 6, 5, 4, 3, 2, 1, 0, 0][i]
        for m, c in [(5, CYAN + "33"), (3, CYAN + "77"), (2, CYAN), (1, WHITE)]:
            if w:
                d.line((123, 0, 83, 147), c, w * m)
            if i >= 3:
                oval(83, 147, m * w, max(1, m * w // 3), c)
        if i >= 4:
            for j in range(17):
                a = j * 0.19
                r = (i - 3) * rng.randrange(3, 10)
                d.point((83 + r * cos(a), 147 - r * sin(a) * 0.55), WHITE)
    elif key in ("meteor", "shooting_stars"):
        meteor = key == "meteor"
        if not meteor:
            for j in range(22):
                r = int(18 * sin(tau * t / 2))
                oval(rng.randrange(24, 104), rng.randrange(38, 90), r, r // 2, HAZE)
        for j in range(5 if meteor else 8):
            f = (i - 1 - j % 3) / 8
            x = int(size * (0.53 - f * 0.43) + j * size / (11 if meteor else 18))
            y = int(size * (0.12 + f * 0.62) + rng.randrange(-14, 17))
            if 0 <= f <= 1:
                h = max(0, min(int(34 * sin(f * 3.14)), (size - x - 4) * 2 // 3, (y - 4) * 2 // 3))
                c = GOLD if meteor else LILAC
                for m, alpha in [(3, "44"), (2, "88"), (1, "ff")]:
                    d.line((x, y, x + m * h // 2, y - m * h // 2), c + alpha, 5 - m)
                spark(x, y, 4 if meteor else 2, WHITE)
    elif key == "runes":
        for r in (27, 33, 38):
            for j in range(8):
                start = j * 45 + 360 * t * (-1 if r == 33 else 1)
                d.arc(
                    (64 - r, 64 - r, 64 + r, 64 + r),
                    start,
                    start + 37,
                    CYAN if r == 33 else LILAC,
                    2,
                )
        for j in range(6):
            a = j * tau / 6 + phase
            spark(64 + 33 * cos(a), 64 + 33 * sin(a), 3, WHITE)
            d.line(
                [
                    (64 + 23 * cos(a + k * tau / 3), 64 + 23 * sin(a + k * tau / 3))
                    for k in range(4)
                ],
                VIOLET,
            )
        oval(64, 64, int(6 + 3 * pulse), int(6 + 3 * pulse), CYAN)
    elif key == "flak":
        for j, (x, y) in enumerate([(33, 55), (85, 33), (76, 87)]):
            age = i - j
            if age < 1:
                continue
            for k in range(10):
                a = k * tau / 10
                r = min(9, age * 2, 10 - age)
                oval(
                    x + age * 2 * cos(a),
                    y + age * 2 * sin(a) - age,
                    r,
                    r,
                    INK if k % 2 else "#43404dcc",
                )
            if age < 5:
                oval(x, y - age, 7 - age, 7 - age, GOLD)
                spark(x, y - age, 9 - age, WHITE)
    return im.resize((size * 2, size * 2), Image.Resampling.NEAREST)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for effects in DATA.values():
        for key, spec in effects.items():
            s = spec["size"]
            strip = Image.new("RGBA", (s * spec["frames"], s))
            for i in range(spec["frames"]):
                strip.paste(frame(key, i, spec), (i * s, 0))
            strip.save(OUT / spec["file"], optimize=True)
