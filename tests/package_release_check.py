"""Regression checks for the reproducible itch.io release packager.

The Windows export itself is platform-specific, so this suite uses a small fixture executable.
It still exercises the real command line, the real player README and notices, the ZIP writer,
the checksum file, the manifest, the itch manifest, and reproducibility across two independent
output directories. Everything is written inside a temporary directory that is removed by the
standard library.

    python tests/package_release_check.py

Prints one JSON line: {"suite": "package_release", "status": ..., "checks": N, "failed": [...]}
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "package_release.py"
FIXED_ZIP_TIME = (1980, 1, 1, 0, 0, 0)
BUILD_NAME = "AgeEvolution-OpenBeta-v0.1-win64"
EXPECTED_PLAYER_FILES = {
    ".itch.toml",
    "AgeEvolution.exe",
    "README.txt",
    "THIRD_PARTY_NOTICES.txt",
    "VERSION.txt",
}
EXPECTED_ARCHIVE_FILES = set(EXPECTED_PLAYER_FILES)
FORBIDDEN_PARTS = {".git", "__pycache__", "reports", "scratch", "tests", "tools"}
FORBIDDEN_SUFFIXES = {
    ".bak",
    ".env",
    ".gd",
    ".log",
    ".pdb",
    ".ps1",
    ".py",
    ".pyc",
    ".pyo",
    ".safetensors",
    ".sh",
    ".tmp",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_packager(executable: Path, output_dir: Path, extra_args: list[str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--executable",
            str(executable),
            "--output-dir",
            str(output_dir),
            "--git-commit",
            "0123456789abcdef0123456789abcdef01234567",
            *(extra_args or []),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def main() -> int:
    checks = 0
    failed: list[str] = []
    project_text = (ROOT / "game" / "project.godot").read_text(encoding="utf-8")
    version_match = re.search(r'^config/version="([^"]+)"', project_text, re.MULTILINE)
    expected_version = version_match.group(1) if version_match else ""

    def expect(condition: bool, name: str) -> None:
        nonlocal checks
        checks += 1
        if not condition:
            failed.append(name)

    with tempfile.TemporaryDirectory(prefix="age_evolution_package_check_") as temporary:
        work = Path(temporary)
        fixture_exe = work / "FixtureExecutable.exe"
        fixture_exe.write_bytes(b"fixture executable payload\n")

        first_out = work / "out-first"
        second_out = work / "out-second"
        first = run_packager(fixture_exe, first_out)
        second = run_packager(fixture_exe, second_out)

        expect(first.returncode == 0, "first packaging command exits 0")
        expect(second.returncode == 0, "second packaging command exits 0")
        if first.returncode != 0:
            print(json.dumps({
                "suite": "package_release",
                "status": "FAIL",
                "checks": checks,
                "failed": failed + ["first stderr: " + first.stderr.strip()],
            }))
            return 1

        payload = json.loads(first.stdout.strip().splitlines()[-1])
        expect(payload.get("status") == "PASS", "packager reports PASS")
        expect(payload.get("files") == len(EXPECTED_PLAYER_FILES), "packager reports five player files")

        archive = first_out / f"{BUILD_NAME}.zip"
        sha_file = first_out / f"{BUILD_NAME}.zip.sha256"
        manifest_file = first_out / f"{BUILD_NAME}.manifest.json"
        notes_file = first_out / f"{BUILD_NAME}.itch.md"
        build_dir = first_out / BUILD_NAME
        for path, label in (
            (archive, "ZIP archive"),
            (sha_file, "SHA256 file"),
            (manifest_file, "JSON manifest"),
            (notes_file, "itch channel notes"),
            (build_dir, "versioned build directory"),
        ):
            expect(path.exists(), label + " exists")

        build_files = {path.relative_to(build_dir).as_posix() for path in build_dir.rglob("*") if path.is_file()}
        expect(build_files == EXPECTED_PLAYER_FILES, "build directory contains exactly the expected player files")

        with zipfile.ZipFile(archive) as bundle:
            archive_files = set(bundle.namelist())
            infos = {info.filename: info for info in bundle.infolist()}
        expect(archive_files == EXPECTED_ARCHIVE_FILES, "ZIP contains exactly the expected root-level player files")
        expect(all(not info.is_dir() for info in infos.values()), "ZIP has no synthetic directory entries")
        expect(all(info.date_time == FIXED_ZIP_TIME for info in infos.values()), "ZIP timestamps are fixed")

        for name in sorted(archive_files):
            parts = [part.lower() for part in name.split("/")]
            leaf = parts[-1]
            expect(not any(part in FORBIDDEN_PARTS for part in parts), f"no development directory in {name}")
            expect(Path(leaf).suffix not in FORBIDDEN_SUFFIXES, f"no development artifact suffix in {name}")
            expect("scratch" not in leaf and not leaf.startswith("_"), f"no scratch filename in {name}")

        archive_hash = sha256_file(archive)
        sha_line = sha_file.read_text(encoding="utf-8").strip()
        expect(sha_line == f"{archive_hash} *{archive.name}", "SHA256 file matches the archive bytes")

        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
        expect(manifest.get("schema") == 1, "manifest schema is versioned")
        expect(manifest.get("releaseLabel") == "OpenBeta-v0.1", "manifest records the release label")
        expect(bool(expected_version), "project.godot defines the product version")
        expect(manifest.get("productVersion") == expected_version, "manifest records the Godot product version")
        expect(manifest.get("gitCommit") == "0123456789abcdef0123456789abcdef01234567",
               "manifest records the supplied commit")
        expect(manifest.get("channel") == "windows", "manifest records the itch.io Windows channel")
        expect(manifest.get("platforms") == ["windows-x86_64"], "manifest targets Windows x64")
        expect(manifest.get("versionNote") == manifest["releaseLabel"], "itch version matches release")
        expect(manifest.get("archiveSha256") == archive_hash, "manifest records the archive SHA256")
        expect(manifest.get("archiveBytes") == archive.stat().st_size, "manifest records the archive size")
        expect(manifest.get("itchManifest") == ".itch.toml", "manifest names the itch manifest")

        manifest_paths = {entry["path"] for entry in manifest.get("files", [])}
        expect(manifest_paths == EXPECTED_ARCHIVE_FILES, "manifest file list matches the ZIP file list")
        hashes_match = True
        for entry in manifest.get("files", []):
            bundled_path = build_dir / str(entry["path"])
            if not bundled_path.is_file() or sha256_file(bundled_path) != entry["sha256"]:
                hashes_match = False
        expect(hashes_match, "manifest file hashes match the versioned build directory")

        version_text = (build_dir / "VERSION.txt").read_text(encoding="utf-8")
        expect("release_label=OpenBeta-v0.1" in version_text, "VERSION.txt carries the release label")
        expect(f"product_version={expected_version}" in version_text, "VERSION.txt carries the product version")
        expect("git_commit=0123456789abcdef0123456789abcdef01234567" in version_text,
               "VERSION.txt carries the commit stamp")
        expect("itch_channel=windows" in version_text, "VERSION.txt carries the itch channel")

        itch_text = (build_dir / ".itch.toml").read_text(encoding="utf-8")
        expect("[[actions]]" in itch_text and 'path = "AgeEvolution.exe"' in itch_text,
               ".itch.toml names AgeEvolution.exe as the play action")
        itch_toml = tomllib.loads(itch_text)
        expect(itch_toml.get("actions", [{}])[0].get("name") == "play"
               and itch_toml.get("actions", [{}])[0].get("path") == "AgeEvolution.exe",
               ".itch.toml is valid TOML with the expected play action")
        notes_text = notes_file.read_text(encoding="utf-8")
        expect(f'butler push "{archive.name}" "$($env:ITCH_PROJECT):windows" --userversion "OpenBeta-v0.1"'
               in notes_text, "Windows upload command uses the versioned ZIP and release label")
        expect("`windows`" in notes_text and "butler push" in notes_text and "not run" in notes_text,
               "channel notes document the Windows channel without performing upload")

        second_archive = second_out / f"{BUILD_NAME}.zip"
        expect(second_archive.is_file(), "second reproducibility archive exists")
        if second_archive.is_file():
            expect(sha256_file(second_archive) == archive_hash,
                   "two independent packaging runs produce the same archive SHA256")
            expect(second_archive.read_bytes() == archive.read_bytes(),
                   "two independent packaging runs produce byte-identical archives")

        repeat = run_packager(fixture_exe, first_out)
        expect(repeat.returncode == 0, "rerunning into the same output directory exits 0")
        if repeat.returncode == 0:
            expect(sha256_file(archive) == archive_hash,
                   "rerunning into the same output directory preserves the archive SHA256")

        preset_text = (ROOT / "game" / "export_presets.cfg").read_text(encoding="utf-8")
        bad_preset = work / "bad_export_presets.cfg"
        bad_preset.write_text(
            preset_text.replace(f'application/product_version="{expected_version}"',
                                'application/product_version="9.9.9"', 1),
            encoding="utf-8",
        )
        mismatch = run_packager(fixture_exe, work / "out-mismatch",
                                ["--export-preset", str(bad_preset)])
        expect(mismatch.returncode == 1, "mismatched export preset version exits 1")
        expect("version mismatch" in mismatch.stderr,
               "mismatched export preset error names the version mismatch")

        missing = run_packager(work / "does-not-exist.exe", work / "out-missing")
        expect(missing.returncode == 1, "missing executable exits 1")
        expect("required exported executable is missing" in missing.stderr,
               "missing executable error names the required input")

    print(json.dumps({
        "suite": "package_release",
        "status": "PASS" if not failed else "FAIL",
        "checks": checks,
        "failed": failed,
    }, sort_keys=True))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
