"""Regression tests for CRLF checkouts of the generated audio text files."""

import contextlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
GENERATOR_PATH = ROOT / "pipelines" / "regenerate_audio.py"
SPEC = importlib.util.spec_from_file_location("regenerate_audio", GENERATOR_PATH)
if SPEC is None or SPEC.loader is None:
    raise ImportError(f"cannot load {GENERATOR_PATH}")
regenerate_audio = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(regenerate_audio)


def run_check(root: Path, assets: dict[str, bytes]) -> tuple[int, str, str]:
    stdout = io.StringIO()
    stderr = io.StringIO()
    with patch.object(regenerate_audio, "ROOT", root):
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = regenerate_audio.check_assets(assets)
    return code, stdout.getvalue(), stderr.getvalue()


class GeneratedAudioLineEndings(unittest.TestCase):
    def test_crlf_text_checkout_matches_lf_render(self):
        expected = b'{\n "status": "PENDING_OWNER_APPROVAL"\n}\n'
        relatives = (
            "assets/phase07/audio/SOUND_MANIFEST.json",
            "assets/audio_review/sfx_sheet.json",
            "assets/audio_review/README.txt",
            "assets/audio_review/report.json",
        )
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            root = Path(folder)
            assets = {}
            for relative in relatives:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(expected.replace(b"\n", b"\r\n"))
                assets[relative] = expected

            code, stdout, _stderr = run_check(root, assets)

        self.assertEqual(code, 0)
        self.assertIn("PASS 4 generated audio files", stdout)

    def test_text_content_mismatch_still_fails(self):
        expected = b'{\n "status": "PENDING_OWNER_APPROVAL"\n}\n'
        relative = "assets/audio_review/report.json"
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            root = Path(folder)
            path = root / relative
            path.parent.mkdir(parents=True)
            path.write_bytes(expected.replace(b"\n", b"\r\n") + b"extra\n")

            code, _stdout, stderr = run_check(root, {relative: expected})

        self.assertEqual(code, 1)
        self.assertIn(f"stale: {relative}", stderr)

    def test_wav_bytes_remain_exact(self):
        expected = b"RIFF\x00\x00\x00\x00WAVE\r\n\x00"
        relative = "assets/phase07/audio/sfx/example.wav"
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            root = Path(folder)
            path = root / relative
            path.parent.mkdir(parents=True)
            path.write_bytes(expected)
            exact_code, _stdout, _stderr = run_check(root, {relative: expected})

            path.write_bytes(expected.replace(b"\r\n", b"\n"))
            converted_code, _stdout, stderr = run_check(root, {relative: expected})

        self.assertEqual(exact_code, 0)
        self.assertEqual(converted_code, 1)
        self.assertIn(f"stale: {relative}", stderr)


if __name__ == "__main__":
    unittest.main()
