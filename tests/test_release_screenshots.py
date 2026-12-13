"""Exercise the match launcher and PNG checks without a display."""

import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

import release_screenshots as shots


def frame(color):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    header = struct.pack(">IIBBBBB", 1280, 720, 8, 2, 0, 0, 0)
    row = b"\0" + b"".join(bytes([color, x % 256, x // 5]) for x in range(1280))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(row * 720, 1)) + chunk(b"IEND", b""))


class MatchScreenshots(unittest.TestCase):
    def test_capture_then_validate(self):
        with tempfile.TemporaryDirectory(dir=shots.ROOT) as folder:
            output = Path(folder)
            paths = [output / name for name in
                     ("match_start.png", "first_advance.png", "late_match.png")]

            def render(executable, *args):
                if args == ("--headless", "--import"):
                    return
                self.assertIn("res://tests/match_capture.gd", args)
                self.assertEqual(args[-3:], tuple(path.as_posix() for path in paths))
                for index, path in enumerate(paths):
                    path.write_bytes(frame(100 + index))

            with patch.object(shots, "OUTPUT", output), patch.object(
                shots, "run_godot", side_effect=render
            ) as launch, patch.object(sys, "argv", ["capture", "--match", "-Interactive"]):
                shots.main()
                sys.argv[-1] = "--check"
                shots.main()
                self.assertEqual(launch.call_count, 2)
                paths[-1].write_bytes(paths[0].read_bytes())
                with self.assertRaisesRegex(ValueError, "Duplicate"):
                    shots.main()

    def test_invalid_images(self):
        data = frame(128)
        for invalid in (data[:100], data[:16] + bytes(8) + data[24:], data[:-1]):
            with self.subTest(length=len(invalid)), tempfile.TemporaryDirectory(dir=shots.ROOT) as folder:
                path = Path(folder) / "bad.png"
                path.write_bytes(invalid)
                with self.assertRaises(ValueError):
                    shots.check_png(path)
