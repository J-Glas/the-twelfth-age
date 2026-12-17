#!/usr/bin/env python3
"""Issue #241 art composite: shipped PNGs at the game's declared mount geometry.

This is not an engine screenshot: Godot's headless display has no rasterizer. It uses
only the standard library and mirrors battle.gd's base fit, turret module crop, scale,
team mirroring and ages.json anchors so the owner can inspect every mounted turret.
"""

import json
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "game/assets/structures"
ALIASES = {
    "stone_age": "stone", "mythic_dawn": "classical", "iron_empire": "classical",
    "arcane_empire": "medieval", "gunpowder_age": "medieval",
    "industrial_age": "industrial", "world_war": "industrial",
    "modern_age": "futuristic", "near_future": "futuristic", "cyberpunk": "futuristic",
    "orbital": "futuristic", "cosmic_age": "futuristic",
}
FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "G": ["01111", "10000", "10000", "10111", "10001", "10001", "01111"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "10101", "01010"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "10000", "11110", "00001", "00001", "11110"],
    "6": ["01110", "10000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    " ": ["00000"] * 7,
}


def read_png(path):
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos, raw = 8, b""
    while pos < len(data):
        size = struct.unpack(">I", data[pos:pos + 4])[0]
        kind, payload = data[pos + 4:pos + 8], data[pos + 8:pos + 8 + size]
        if kind == b"IHDR":
            w, h, depth, color, _, _, interlace = struct.unpack(">IIBBBBB", payload)
            assert depth == 8 and color in (2, 6) and interlace == 0
        elif kind == b"IDAT":
            raw += payload
        pos += size + 12
    channels = 4 if color == 6 else 3
    stride = w * channels
    raw = zlib.decompress(raw)
    rows, previous = [], bytearray(stride)
    offset = 0
    for _ in range(h):
        mode = raw[offset]
        assert len(raw) >= offset + stride + 1, (path, offset, stride, len(raw))
        row = bytearray(raw[offset + 1:offset + 1 + stride])
        offset += stride + 1
        for x in range(stride):
            a = row[x - channels] if x >= channels else 0
            b = previous[x]
            c = previous[x - channels] if x >= channels else 0
            if mode == 1:
                row[x] = (row[x] + a) & 255
            elif mode == 2:
                row[x] = (row[x] + b) & 255
            elif mode == 3:
                row[x] = (row[x] + (a + b) // 2) & 255
            elif mode == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                row[x] = (row[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        pixels = []
        for x in range(0, stride, channels):
            pixels.append(tuple(row[x:x + 4]) if channels == 4 else (*row[x:x + 3], 255))
        rows.append(pixels)
        previous = row
    return w, h, rows


def write_png(path, width, height, pixels):
    raw = b"".join(b"\0" + bytes(c for pixel in row for c in pixel) for row in pixels)
    def chunk(kind, payload):
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def canvas(width, height, color=(24, 28, 36, 255)):
    return [[color for _ in range(width)] for _ in range(height)]


def blit(dst, src, x, y, scale=1.0, flip=False, crop_height=None, frame=0):
    sw, sh, rows = src
    if crop_height:
        sh, rows = crop_height, rows[:crop_height]
    if frame:
        sw //= 4
        rows = [row[frame * sw:(frame + 1) * sw] for row in rows]
    x, y = round(x), round(y)
    for sy in range(sh):
        for sx in range(sw):
            px = rows[sy][sw - 1 - sx if flip else sx]
            if px[3] == 0:
                continue
            dx0 = x + int(sx * scale)
            dy0 = y + int(sy * scale)
            for dy in range(dy0, y + int((sy + 1) * scale)):
                for dx in range(dx0, x + int((sx + 1) * scale)):
                    if 0 <= dx < len(dst[0]) and 0 <= dy < len(dst):
                        dst[dy][dx] = px


def text(dst, value, x, y, color=(235, 240, 247, 255)):
    for char in value.upper():
        glyph = FONT.get(char, FONT[" "])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1" and 0 <= y + gy < len(dst) and 0 <= x + gx < len(dst[0]):
                    dst[y + gy][x + gx] = color
        x += 6


def art_path(kind, era, enemy):
    names = [era] + ([ALIASES[era]] if ALIASES[era] != era else [])
    suffix = "_orange" if enemy else ""
    for name in names:
        sheet = ASSETS / f"{kind}_{name}{suffix}_sheet.png"
        if kind == "turret" and sheet.exists():
            return sheet
        still = ASSETS / f"{kind}_{name}{suffix}.png"
        if still.exists():
            return still
        still = ASSETS / f"{kind}_{name}.png"
        if still.exists():
            return still
    raise FileNotFoundError((kind, era, enemy))


def draw_age(dst, ages, visuals, structures, era, enemy, ox, oy):
    row = ages["eras"][era]
    era_id = row["id"]
    base_profile = visuals["eras"][era_id]["base"]
    base = read_png(art_path("base", era_id, enemy))
    bw, bh = float(base_profile["width"]), float(base_profile["height"])
    factor = min(bh / base[1], bw / base[0])
    ground = oy + 250
    blit(dst, base, ox - base[0] * factor / 2, ground - base[1] * factor,
         factor, flip=enemy)
    profile = visuals["eras"][era_id]["turret"]
    direction = -1 if enemy else 1
    for slot, turret_id in enumerate(row["turrets"]):
        turret = structures[turret_id]
        image = read_png(art_path("turret", era_id, enemy))
        frame_width = image[0] // 4 if "sheet" in str(art_path("turret", era_id, enemy)) else image[0]
        crop = int(profile["module_height"])
        fit = min(crop / crop, float(row.get("turret_draw_width", profile["width"])) / frame_width)
        fit *= float(row["turret_scale"])
        if turret["variant"] == "heavy":
            fit *= float(row["turret_heavy_scale"]) / float(row["turret_scale"])
        mx, my = row["turret_mounts"][slot]
        x = ox + direction * mx
        plate_y = ground + my
        half = min(float(row["turret_draw_width"]) * 0.42, 38.0)
        for dx in range(round(x - half), round(x + half)):
            dst[plate_y - 1][dx] = (4, 5, 7, 255)
            dst[plate_y - 2][dx] = (4, 5, 7, 255)
        accent = (70, 150, 255, 255) if not enemy else (255, 140, 60, 255)
        for dx in range(round(x - half + 3), round(x + half - 3)):
            dst[plate_y - 3][dx] = accent
        back = (22, 54, 92, 255) if not enemy else (92, 48, 22, 255)
        left, right = round(x - frame_width * fit / 2 - 3), round(x + frame_width * fit / 2 + 3)
        top, bottom = round(ground + my - crop * fit - 3), round(ground + my)
        for py in range(top, bottom):
            for px in range(left, right):
                if px in (left, left + 1, left + 2, right - 3, right - 2, right - 1) or py in (top, top + 1, top + 2, bottom - 3, bottom - 2, bottom - 1):
                    dst[py][px] = back
        blit(dst, image, x - frame_width * fit / 2, ground + my - crop * fit,
             fit, flip=enemy, crop_height=crop, frame=0)


def main():
    ages = json.loads((ROOT / "game/data/ages.json").read_text())
    visuals = json.loads((ROOT / "game/data/visuals.json").read_text())
    structures = {row["id"]: row for row in json.loads((ROOT / "game/data/structures.json").read_text())["structures"]}
    out = ROOT / "reports/screenshots"
    out.mkdir(parents=True, exist_ok=True)
    for enemy, indices, name in [(False, range(12), "issue241_turret_mounts_all_ages.png"),
                                 (True, [0, 5, 11], "issue241_turret_mounts_enemy_spotcheck.png")]:
        sheet = canvas(1140, 4 * 290 + 40)
        text(sheet, "ISSUE 241 - ENEMY MIRROR" if enemy else "ISSUE 241 - THREE TURRET CHOICES PER AGE", 12, 12)
        for cell, era in enumerate(indices):
            ox, oy = (cell % 3) * 380 + 190, (cell // 3) * 290 + 40
            text(sheet, f"{era:02d} {ages['eras'][era]['name']}", ox - 170, oy + 4)
            draw_age(sheet, ages, visuals, structures, era, enemy, ox, oy)
        path = out / name
        write_png(path, len(sheet[0]), len(sheet), sheet)
        print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
