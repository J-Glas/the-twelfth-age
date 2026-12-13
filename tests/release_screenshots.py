"""Capture release evidence with -Interactive or validate existing PNGs with --check."""

import argparse
import struct
import subprocess
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "reports" / "_release_screenshots"
GODOT = ROOT / "tools/godot/Godot_v4.7.2-stable_win64_console.exe"
SHOTS = {
    "menu": ["--scene=menu"],
    "mythic_dawn": ["--era=0", "--camera=0.5"],
    "arcane_empire": ["--era=1", "--camera=0.5"],
    "orbital": ["--era=2", "--camera=0.5"],
    "victory": ["--era=2", "--camera=1", "--end=victory"],
}


def check_png(path):
    data = path.read_bytes()
    if len(data) < 16384 or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError(f"{path} is too small or missing its PNG signature")
    if data[12:16] != b"IHDR" or struct.unpack(">II", data[16:24]) != (1280, 720):
        raise ValueError(f"{path} must be 1280x720")
    # Verify chunk integrity without requiring a graphics driver or Pillow.
    pos = 8
    compressed = bytearray()
    while pos + 12 <= len(data):
        size = int.from_bytes(data[pos:pos + 4], "big")
        chunk = data[pos + 4:pos + 8 + size]
        pos += 12 + size
        if pos > len(data) or zlib.crc32(chunk) != int.from_bytes(data[pos - 4:pos], "big"):
            raise ValueError(f"Corrupt PNG chunk in {path}")
        if chunk.startswith(b"IDAT"):
            compressed.extend(chunk[4:])
        if chunk == b"IEND" and pos == len(data):
            pixels = zlib.decompress(compressed)
            if len(pixels) in (720 * (1280 * 3 + 1), 720 * (1280 * 4 + 1)):
                return
    raise ValueError(f"Incomplete or unexpected PNG in {path}")


def run_godot(executable, *args):
    subprocess.run(
        [executable, "--path", "game", *args], cwd=ROOT, timeout=180, check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("-Interactive", action="store_true", dest="capture")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--godot", default=str(GODOT))
    args = parser.parse_args()
    if args.capture:
        OUTPUT.mkdir(parents=True, exist_ok=True)
        for name in SHOTS:
            (OUTPUT / f"{name}.png").unlink(missing_ok=True)
        run_godot(args.godot, "--headless", "--import")
    for name, options in SHOTS.items():
        path = OUTPUT / f"{name}.png"
        if args.capture:
            run_godot(
                args.godot, "--fixed-fps", "60", "--resolution", "1280x720",
                "--script", "res://tests/capture.gd", "--", "--release", "--sim=0.25",
                f"--out={path.relative_to(ROOT).as_posix()}", *options,
            )
        check_png(path)
        print(f"PASS {path.relative_to(ROOT)}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, zlib.error, subprocess.SubprocessError) as error:
        raise SystemExit(f"FAIL {error}") from error
