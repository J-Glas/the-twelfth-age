"""Unit tests for version-stamped, doc-inclusive, and Linux dry-run release packaging."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "package_release.py"
COMMIT = "0123456789abcdef0123456789abcdef01234567"
EXPECTED_BETA_FILES = {
    ".itch.toml",
    "TheTwelfthAge.exe",
    "CHANGELOG.md",
    "README.txt",
    "THIRD_PARTY_NOTICES.txt",
    "VERSION.txt",
    "docs/KNOWN_ISSUES.md",
    "docs/PLAYER_GUIDE.md",
}


def run_packager(*extra_args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *extra_args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


class PackageReleaseExtensionTests(unittest.TestCase):
    def test_linux_dry_run_date_stamped_beta_bundle_is_reproducible(self) -> None:
        with tempfile.TemporaryDirectory(prefix="the_twelfth_age_dry_run_") as tmp:
            work = Path(tmp)
            missing_exe = work / "absent" / "TheTwelfthAge.exe"
            out1 = work / "run1"
            out2 = work / "run2"

            common = (
                "--dry-run",
                "--executable", str(missing_exe),
                "--date-stamp", "20261213",
                "--include-beta-docs",
                "--git-commit", COMMIT,
            )
            first = run_packager(*common, "--output-dir", str(out1))
            second = run_packager(*common, "--output-dir", str(out2))

            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(second.returncode, 0, second.stderr)

            payload = json.loads(first.stdout.strip().splitlines()[-1])
            self.assertEqual(payload["status"], "PASS")
            self.assertTrue(payload["dryRun"])
            self.assertEqual(payload["executableSource"], "dry-run-placeholder")
            self.assertEqual(payload["files"], len(EXPECTED_BETA_FILES))

            build_name = "the-twelfth-age-beta-20261213"
            zip1 = out1 / f"{build_name}.zip"
            zip2 = out2 / f"{build_name}.zip"
            self.assertTrue(zip1.is_file())
            self.assertEqual(zip1.read_bytes(), zip2.read_bytes())

            with zipfile.ZipFile(zip1) as archive:
                self.assertEqual(set(archive.namelist()), EXPECTED_BETA_FILES)
                version_txt = archive.read("VERSION.txt").decode("utf-8")
                self.assertIn("dry_run=true", version_txt)
                self.assertIn("executable_source=dry-run-placeholder", version_txt)
                self.assertEqual(
                    archive.read("CHANGELOG.md"),
                    (ROOT / "CHANGELOG.md").read_bytes(),
                )
                self.assertEqual(
                    archive.read("docs/PLAYER_GUIDE.md"),
                    (ROOT / "docs" / "PLAYER_GUIDE.md").read_bytes(),
                )
                self.assertEqual(
                    archive.read("docs/KNOWN_ISSUES.md"),
                    (ROOT / "docs" / "KNOWN_ISSUES.md").read_bytes(),
                )

            manifest = json.loads((out1 / f"{build_name}.manifest.json").read_text(encoding="utf-8"))
            self.assertTrue(manifest["dryRun"])
            self.assertEqual(manifest["buildDirectory"], build_name)
            self.assertEqual(manifest["archiveName"], f"{build_name}.zip")
            self.assertEqual({item["path"] for item in manifest["files"]}, EXPECTED_BETA_FILES)

            notes = (out1 / f"{build_name}.itch.md").read_text(encoding="utf-8")
            self.assertIn("DRY-RUN ARTIFACT ONLY", notes)
            self.assertIn("docs/release-checklist.md", notes)

    def test_custom_build_name_and_explicit_docs_without_dry_run(self) -> None:
        with tempfile.TemporaryDirectory(prefix="the_twelfth_age_custom_") as tmp:
            work = Path(tmp)
            exe = work / "TheTwelfthAge.exe"
            exe.write_bytes(b"real-like fixture payload\n")
            out = work / "out"

            result = run_packager(
                "--executable", str(exe),
                "--build-name", "the-twelfth-age-beta-v0.1",
                "--changelog", str(ROOT / "CHANGELOG.md"),
                "--player-doc", str(ROOT / "docs" / "PLAYER_GUIDE.md"),
                "--git-commit", COMMIT,
                "--output-dir", str(out),
            )
            self.assertEqual(result.returncode, 0, result.stderr)

            payload = json.loads(result.stdout.strip().splitlines()[-1])
            self.assertNotIn("dryRun", payload)
            archive_path = out / "the-twelfth-age-beta-v0.1.zip"
            self.assertTrue(archive_path.is_file())
            with zipfile.ZipFile(archive_path) as archive:
                self.assertEqual(
                    set(archive.namelist()),
                    {
                        ".itch.toml",
                        "TheTwelfthAge.exe",
                        "CHANGELOG.md",
                        "README.txt",
                        "THIRD_PARTY_NOTICES.txt",
                        "VERSION.txt",
                        "docs/PLAYER_GUIDE.md",
                    },
                )
                self.assertNotIn("dry_run=true", archive.read("VERSION.txt").decode("utf-8"))

            manifest = json.loads(
                (out / "the-twelfth-age-beta-v0.1.manifest.json").read_text(encoding="utf-8")
            )
            self.assertNotIn("dryRun", manifest)

    def test_invalid_date_stamp_rejected(self) -> None:
        with tempfile.TemporaryDirectory(prefix="the_twelfth_age_bad_date_") as tmp:
            result = run_packager(
                "--dry-run",
                "--date-stamp", "2026-12-13",
                "--output-dir", tmp,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("YYYYMMDD", result.stderr)

    def test_duplicate_player_doc_filename_rejected(self) -> None:
        with tempfile.TemporaryDirectory(prefix="the_twelfth_age_dup_doc_") as tmp:
            work = Path(tmp)
            doc_a = work / "a" / "GUIDE.md"
            doc_b = work / "b" / "GUIDE.md"
            doc_a.parent.mkdir()
            doc_b.parent.mkdir()
            doc_a.write_text("a\n", encoding="utf-8")
            doc_b.write_text("b\n", encoding="utf-8")

            result = run_packager(
                "--dry-run",
                "--player-doc", str(doc_a),
                "--player-doc", str(doc_b),
                "--output-dir", str(work / "out"),
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("duplicate player doc filename", result.stderr)

    def test_missing_executable_still_fails_without_dry_run(self) -> None:
        with tempfile.TemporaryDirectory(prefix="the_twelfth_age_missing_exe_") as tmp:
            work = Path(tmp)
            result = run_packager(
                "--executable", str(work / "missing.exe"),
                "--output-dir", str(work / "out"),
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("required exported executable is missing", result.stderr)


if __name__ == "__main__":
    unittest.main()
