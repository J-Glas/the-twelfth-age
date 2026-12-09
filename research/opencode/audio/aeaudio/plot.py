"""Inspection figures: waveform and spectrum montages as PNG, no dependencies.

A quality report that only says PASS is hard to argue with and hard to trust.
These montages let a person look at every file in the pack: the envelope (is
there an attack? does it stop dead?), and the spectrum on a log frequency axis
(is there anything above 2 kHz? is it all rumble?).

PNG is written directly (IHDR/IDAT/IEND + zlib), which keeps the pipeline free
of Pillow.  Text uses a 5x7 bitmap font so each cell can carry its own id.
"""

from __future__ import annotations

import math
import os
import struct
import zlib

from . import spectral, wavio

BG = (16, 20, 26)
GRID = (38, 45, 54)
AXIS = (70, 82, 96)
LABEL = (198, 210, 224)
WAVE = (96, 176, 255)
WAVE_ALT = (255, 156, 74)
SEAM = (120, 230, 150)
SPEC = (150, 120, 255)

FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00010", "00100", "01000", "11111"),
    "3": ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    "_": ("00000", "00000", "00000", "00000", "00000", "00000", "11111"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "00000", "00100"),
    ":": ("00000", "00100", "00000", "00000", "00100", "00000", "00000"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    " ": ("00000",) * 7,
}


def write_png(path: str, width: int, height: int, rows) -> None:
    raw = bytearray()
    for row in rows:
        raw.append(0)
        raw.extend(row)
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


class Canvas:
    def __init__(self, w: int, h: int):
        self.w = w
        self.h = h
        self.rows = [bytearray(w * 3) for _ in range(h)]
        self.fill(BG)

    def fill(self, color):
        r, g, b = color
        row = bytes((r, g, b)) * self.w
        for y in range(self.h):
            self.rows[y][:] = row

    def px(self, x: int, y: int, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = x * 3
            self.rows[y][i] = color[0]
            self.rows[y][i + 1] = color[1]
            self.rows[y][i + 2] = color[2]

    def vline(self, x: int, y0: int, y1: int, color):
        if y1 < y0:
            y0, y1 = y1, y0
        for y in range(max(0, y0), min(self.h - 1, y1) + 1):
            self.px(x, y, color)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(max(0, y0), min(self.h, y1)):
            for x in range(max(0, x0), min(self.w, x1)):
                self.px(x, y, color)

    def text(self, x: int, y: int, s: str, color=LABEL, scale: int = 1):
        cx = x
        for ch in s.upper():
            glyph = FONT.get(ch, FONT[" "])
            for gy, line in enumerate(glyph):
                for gx, bit in enumerate(line):
                    if bit == "1":
                        for sy in range(scale):
                            for sx in range(scale):
                                self.px(cx + gx * scale + sx,
                                        y + gy * scale + sy, color)
            cx += 6 * scale

    def save(self, path: str):
        write_png(path, self.w, self.h, self.rows)


def _wave_cell(cv: Canvas, x0, y0, w, h, samples, loop=False):
    n = len(samples)
    mid = y0 + h // 2
    cv.vline(x0, mid, mid, GRID)
    for x in range(w):
        a = int(x * n / w)
        b = int((x + 1) * n / w)
        if b <= a:
            b = a + 1
        lo = 1.0
        hi = -1.0
        for i in range(a, min(b, n)):
            v = samples[i]
            if v < lo:
                lo = v
            if v > hi:
                hi = v
        if hi < lo:
            continue
        y_hi = mid - int(hi * (h / 2 - 2))
        y_lo = mid - int(lo * (h / 2 - 2))
        cv.vline(x0 + x, y_hi, y_lo, WAVE_ALT if loop else WAVE)
    if loop:
        cv.vline(x0, y0, y0 + h - 1, SEAM)
        cv.vline(x0 + w - 1, y0, y0 + h - 1, SEAM)


def _spec_cell(cv: Canvas, x0, y0, w, h, mags, sr, fft_n):
    bin_hz = sr / float(fft_n)
    top = max(1e-9, max(mags))
    lo_f, hi_f = 40.0, 16000.0
    prev_y = None
    for x in range(w):
        f = lo_f * (hi_f / lo_f) ** (x / max(1, w - 1))
        i = min(len(mags) - 1, int(f / bin_hz))
        db = 20.0 * math.log10(max(mags[i], 1e-9) / top)
        db = max(-72.0, min(0.0, db))
        y = y0 + int((1.0 - (db + 72.0) / 72.0) * (h - 2))
        if prev_y is not None:
            cv.vline(x0 + x, y, prev_y, SPEC)
        prev_y = y
    # decade grid
    for f in (100.0, 1000.0, 10000.0):
        x = int(w * math.log(f / lo_f) / math.log(hi_f / lo_f))
        cv.vline(x0 + x, y0, y0 + h - 1, GRID)


def montage(entries, path: str, mode: str = "wave", cols: int = 4,
            cell_w: int = 300, cell_h: int = 92, title: str = "") -> None:
    """Draw a grid of waveforms or spectra. ``entries`` = [(label, path, loop)]."""
    gap = 8
    pad = 10
    rows = max(1, (len(entries) + cols - 1) // cols)
    head = 22 if title else 0
    w = pad * 2 + cols * cell_w + (cols - 1) * gap
    h = head + pad * 2 + rows * cell_h + (rows - 1) * gap
    cv = Canvas(w, h)
    if title:
        cv.text(pad, 7, title.upper(), LABEL, 1)
    for idx, (label, file_path, loop) in enumerate(entries):
        cx = pad + (idx % cols) * (cell_w + gap)
        cy = head + pad + (idx // cols) * (cell_h + gap)
        cv.text(cx, cy, label.upper()[:46],
                LABEL if not loop else SEAM)
        plot_y = cy + 11
        plot_h = cell_h - 12
        samples, sr = wavio.read_mono(file_path)
        if mode == "wave":
            step = max(1, len(samples) // 200000)
            _wave_cell(cv, cx, plot_y, cell_w, plot_h,
                       samples[::step] if step > 1 else samples, loop)
        else:
            mags, used = spectral.average_spectrum(samples, sr, 2048, 3)
            _spec_cell(cv, cx, plot_y, cell_w, plot_h, mags, sr, used)
        cv.rect(cx - 1, plot_y - 1, cx + cell_w + 1, plot_y, GRID)
    cv.save(path)


def figures(manifest: dict, root: str, out_dir: str,
            batch_of: dict) -> list:
    """Write one waveform and one spectrum montage per batch. Returns paths."""
    os.makedirs(out_dir, exist_ok=True)
    groups = {}
    for s in manifest["sounds"]:
        b = batch_of.get(s["event"], "other")
        groups.setdefault(b, []).append(s)
    written = []
    for batch, items in sorted(groups.items()):
        entries = [(s["id"], os.path.join(root, s["file"]), s["loop"])
                   for s in sorted(items, key=lambda s: s["id"])]
        for mode, name in (("wave", "waveforms"), ("spec", "spectra")):
            path = os.path.join(out_dir, "%s_%s.png" % (name, batch))
            montage(entries, path, mode=mode,
                    title="%s - %s (%d files)" % (batch, name, len(entries)))
            written.append(path)
    return written
