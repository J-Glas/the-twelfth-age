"""Exercise the per-era animation capture driver without a display or Godot binary."""

import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

import era_animation_screenshots as shots


def frame(color):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    header = struct.pack(">IIBBBBB", 1280, 720, 8, 2, 0, 0, 0)
    row = b"\0" + b"".join(bytes([color, x % 256, x // 5]) for x in range(1280))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(row * 720, 1)) + chunk(b"IEND", b""))


class EraAnimationScreenshots(unittest.TestCase):
    def test_capture_then_validate(self):
        with tempfile.TemporaryDirectory(dir=shots.ROOT) as folder:
            output = Path(folder)
            calls = []

            def render(executable, *args):
                calls.append(args)
                if args == ("--headless", "--import"):
                    return
                self.assertIn("res://tests/capture.gd", args)
                out = next(a for a in args if a.startswith("--out=")).split("=", 1)[1]
                stem = out.rsplit(".", 1)[0]
                self.assertIn("--burst=%d" % shots.FRAMES, args)
                for index in range(shots.FRAMES):
                    (output / ("%s_frame%d.png" % (Path(stem).name, index))).write_bytes(
                        frame(40 + index))

            with patch.object(shots, "OUTPUT", output), patch.object(
                shots, "resolve_godot", return_value=["godot"]
            ), patch.object(shots, "run_godot", side_effect=render):
                with patch.object(sys, "argv", ["capture", "-Interactive"]):
                    shots.main()
                # One import plus one burst run per era.
                self.assertEqual(len(calls), 1 + len(shots.ERAS))
                for name, era in shots.ERAS:
                    self.assertTrue(all((output / f"{name}_frame{i}.png").exists()
                                        for i in range(shots.FRAMES)), name)
                    self.assertIn(f"--era={era}", calls[1 + shots.ERAS.index((name, era))])
                with patch.object(sys, "argv", ["check", "--check"]):
                    shots.main()
                # Two identical frames in one era means the animation did not move.
                first, last = (output / "era0_mythic_dawn_frame0.png",
                               output / "era0_mythic_dawn_frame2.png")
                last.write_bytes(first.read_bytes())
                with patch.object(sys, "argv", ["check", "--check"]):
                    with self.assertRaisesRegex(ValueError, "no motion"):
                        shots.main()

    def test_frames_must_show_motion(self):
        with tempfile.TemporaryDirectory(dir=shots.ROOT) as folder:
            output = Path(folder)
            with patch.object(shots, "OUTPUT", output):
                for name, _era in shots.ERAS:
                    for index in range(shots.FRAMES):
                        (output / f"{name}_frame{index}.png").write_bytes(frame(7))
                with patch.object(sys, "argv", ["check", "--check"]):
                    with self.assertRaisesRegex(ValueError, "no motion"):
                        shots.main()


if __name__ == "__main__":
    unittest.main()
