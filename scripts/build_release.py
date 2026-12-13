#!/usr/bin/env python3
"""Build the deterministic, versioned release artifact for The Twelfth Age.

The artifact is a ZIP of the complete game client (every file under game/ the
Godot runtime needs to launch), a VERSION.txt stamp, a machine-readable manifest
and a SHA256 sidecar:

    python3 scripts/build_release.py [--output-dir DIR]

The version string is sourced from a single place, game/project.godot
(config/version); the Windows export preset must carry the same version or the
build fails. The ZIP uses fixed metadata (1980-01-01, sorted entries, deflate),
so two runs over the same checkout produce byte-identical archives.

Standard library only: no network, no Godot binary, no butler, no upload.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

VERSION_RE = re.compile(r'^config/version="([0-9]+\.[0-9]+\.[0-9]+)"$', re.MULTILINE)
PRESET_PRODUCT_RE = re.compile(r'^application/product_version="([^"]+)"$', re.MULTILINE)
PRESET_FILE_RE = re.compile(r'^application/file_version="([^"]+)"$', re.MULTILINE)
MAIN_SCENE_RE = re.compile(r'^run/main_scene="res://([^"]+)"$', re.MULTILINE)

# Dev/test files that never reach a player artifact. Top-level directories are
# matched against the first path segment; the rest match anywhere in the tree.
# This mirrors export_presets.cfg exclude_filter ("tests/*,export/*") plus the
# Godot editor cache and the OS/Python scratch entries in .gitignore.
EXCLUDED_TOP_DIRS = {"tests", "export", ".godot"}
EXCLUDED_ANY_DIRS = {"__pycache__"}
EXCLUDED_FILE_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
EXCLUDED_FILE_SUFFIXES = (".pyc", ".pyo", ".tmp", ".bak")

# Fixed ZIP metadata: the oldest timestamp a ZIP can hold, so the archive bytes
# do not depend on when the build ran.
ZIP_EPOCH = (1980, 1, 1, 0, 0, 0)


class BuildError(RuntimeError):
    pass


def read_version(root: Path = ROOT) -> str:
    """Read the game version from its single source, game/project.godot."""
    project_file = root / "game" / "project.godot"
    if not project_file.is_file():
        raise BuildError(f"required project file is missing: {project_file}")
    match = VERSION_RE.search(project_file.read_text(encoding="utf-8"))
    if match is None:
        raise BuildError('game/project.godot has no config/version="MAJOR.MINOR.PATCH" line')
    return match.group(1)


def check_preset_versions(root: Path, version: str) -> None:
    """Fail the build when the export preset stamps a different version."""
    preset_file = root / "game" / "export_presets.cfg"
    if not preset_file.is_file():
        raise BuildError(f"required export preset is missing: {preset_file}")
    text = preset_file.read_text(encoding="utf-8")
    product = PRESET_PRODUCT_RE.search(text)
    file_version = PRESET_FILE_RE.search(text)
    if product is None or file_version is None:
        raise BuildError(f"{preset_file} does not define both application version fields")
    if product.group(1) != version or file_version.group(1) != version:
        raise BuildError(
            "version mismatch: game/project.godot config/version is "
            + repr(version)
            + ", export product_version is "
            + repr(product.group(1))
            + ", export file_version is "
            + repr(file_version.group(1))
        )


def main_scene_rel(root: Path = ROOT) -> str:
    """The game-relative path of the scene the client launches into."""
    text = (root / "game" / "project.godot").read_text(encoding="utf-8")
    match = MAIN_SCENE_RE.search(text)
    if match is None:
        raise BuildError("game/project.godot does not define run/main_scene")
    return match.group(1)


def is_excluded(rel: Path) -> bool:
    """True when a game-relative path is a dev/test file that must not ship."""
    parts = rel.parts
    if not parts:
        return True
    if parts[0] in EXCLUDED_TOP_DIRS:
        return True
    if any(part in EXCLUDED_ANY_DIRS for part in parts[:-1]):
        return True
    name = rel.name
    if name in EXCLUDED_FILE_NAMES:
        return True
    return name.endswith(EXCLUDED_FILE_SUFFIXES)


def collect_files(game_dir: Path) -> list[Path]:
    """All game-relative paths that belong in the release artifact, sorted."""
    return sorted(
        path.relative_to(game_dir)
        for path in game_dir.rglob("*")
        if path.is_file() and not is_excluded(path.relative_to(game_dir))
    )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def version_stamp(version: str) -> bytes:
    text = (
        "name=The Twelfth Age\n"
        f"version={version}\n"
        "version_source=game/project.godot config/version\n"
    )
    return text.encode("utf-8")


def write_deterministic_zip(
    zip_path: Path,
    entries: list[tuple[str, Path | None]],
    payloads: dict[str, bytes],
) -> None:
    """Write the archive with fixed metadata; entries are (arcname, source)."""
    temporary = zip_path.with_name(zip_path.name + ".tmp")
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for arcname, source in entries:
                info = zipfile.ZipInfo(arcname, ZIP_EPOCH)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                if source is not None:
                    with source.open("rb") as input_stream, archive.open(info, "w") as output_stream:
                        shutil.copyfileobj(input_stream, output_stream, 1024 * 1024)
                else:
                    archive.writestr(info, payloads[arcname])
        temporary.replace(zip_path)
    finally:
        if temporary.exists():
            temporary.unlink()


def build_release(root: Path = ROOT, output_dir: Path | None = None) -> dict[str, object]:
    """Build the versioned ZIP, manifest and SHA256 sidecar; return a summary."""
    root = root.resolve()
    game_dir = root / "game"
    if not game_dir.is_dir():
        raise BuildError(f"game directory is missing: {game_dir}")
    version = read_version(root)
    check_preset_versions(root, version)

    out = (output_dir or (game_dir / "export" / "build")).resolve()
    out.mkdir(parents=True, exist_ok=True)

    top = f"TheTwelfthAge-v{version}"
    files = collect_files(game_dir)
    if not files:
        raise BuildError(f"no shippable files found under {game_dir}")

    stamp_name = f"{top}/VERSION.txt"
    entries: list[tuple[str, Path | None]] = [(f"{top}/{rel.as_posix()}", game_dir / rel) for rel in files]
    entries.append((stamp_name, None))
    entries.sort(key=lambda item: item[0])
    payloads = {stamp_name: version_stamp(version)}

    zip_path = out / f"{top}.zip"
    write_deterministic_zip(zip_path, entries, payloads)
    zip_sha256 = sha256_file(zip_path)
    (out / f"{top}.zip.sha256").write_text(f"{zip_sha256}  {zip_path.name}\n", encoding="utf-8")

    manifest_files = []
    for arcname, source in entries:
        if source is None:
            payload = payloads[arcname]
            manifest_files.append(
                {"path": arcname, "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
            )
        else:
            manifest_files.append(
                {"path": arcname, "bytes": source.stat().st_size, "sha256": sha256_file(source)}
            )
    manifest: dict[str, object] = {
        "archiveBytes": zip_path.stat().st_size,
        "archiveName": zip_path.name,
        "archiveSha256": zip_sha256,
        "fileCount": len(entries),
        "files": manifest_files,
        "name": "The Twelfth Age",
        "schema": 1,
        "topFolder": top,
        "version": version,
        "versionSource": "game/project.godot config/version",
    }
    manifest_path = out / f"{top}.manifest.json"
    manifest_text = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=out, delete=False) as handle:
        handle.write(manifest_text)
        temporary = Path(handle.name)
    temporary.replace(manifest_path)

    return {
        "archive": str(zip_path),
        "archiveBytes": manifest["archiveBytes"],
        "archiveSha256": zip_sha256,
        "fileCount": len(entries),
        "manifest": str(manifest_path),
        "sha256File": str(out / f"{top}.zip.sha256"),
        "status": "PASS",
        "suite": "build_release",
        "topFolder": top,
        "version": version,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=ROOT,
                        help="repository root containing game/ (default: this script's repo)")
    parser.add_argument("--output-dir", type=Path, default=None,
                        help="directory receiving ZIP, manifest and sidecar "
                             "(default: <root>/game/export/build)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        result = build_release(args.root, args.output_dir)
    except BuildError as exc:
        print(f"build_release: error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
