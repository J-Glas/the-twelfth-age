import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from verify_bgfx import check  # noqa: E402


class PaletteTest(unittest.TestCase):
    def test_palette_limit(self):
        spec = {"size": 8, "frames": 3, "copies": 0}
        sheet = Image.new("RGBA", (24, 8))
        # Keep endpoints and corners transparent. Transparency counts as one color.
        with TemporaryDirectory(dir=".") as directory:
            path = Path(directory) / "sheet.png"
            for i in range(23):
                sheet.putpixel((9 + i % 6, 1 + i // 6), (i, i, i, 255))
            sheet.save(path)
            self.assertEqual(check(path, spec), (24, 0, []))

            sheet.putpixel((14, 4), (23, 23, 23, 255))
            sheet.save(path)
            with self.assertRaisesRegex(ValueError, "^>24 colors$"):
                check(path, spec)
