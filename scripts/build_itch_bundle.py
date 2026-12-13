"""Assemble the itch.io release bundle for Age Evolution.

One script, three products, all derived from one version source:

1. A clean export folder `game/export/itch/AgeEvolution-v<version>/` containing the
   `game/` project minus every dev/test file (`tests/`, `export/`, `.godot/`, Python
   caches, OS files) - the same exclusion list the Godot preset declares in
   `game/export_presets.cfg` (`exclude_filter="tests/*,export/*"`) plus the editor
   cache `docs/RELEASE_PROCESS.md` forbids in a release.
2. A version stamp: `VERSION.txt` inside the bundle and a `.manifest.json` next to
   the archive, both reading the version from the single source `game/project.godot`
   (`config/version`). Nothing else in the repository is consulted for the version.
3. A deterministic ZIP `AgeEvolution-v<version>.zip` (sorted entries, fixed 1980
   timestamps, one top-level folder) plus a `.sha256` sidecar. Same input tree gives
   the same archive bytes, which is what makes a butler push diffable.

The archive layout is the one itch.io butler push expects from this project: a ZIP
whose single top-level folder extracts cleanly on the player's machine. The push
itself is Windows-only and is NOT run here; the exact command is printed at the end:

    butler push "game\\export\\itch\\AgeEvolution-v<version>.zip" <itch-user>/age-evolution:<channel>

Usage (3 lines):
    python scripts/build_itch_bundle.py                  # build bundle + ZIP + sidecars into game/export/itch/
    python scripts/build_itch_bundle.py --output-dir release   # same build, written to another folder
    python tests/test_itch_bundle.py                     # verify the bundle (version stamp, layout, idempotency)

Full options: --output-dir DIR, --channel CHANNEL, --itch-user USER (printed butler push command only).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "game" / "export" / "itch"

VERSION_RE = re.compile(r'^config/version="([0-9]+\.[0-9]+\.[0-9]+)"$', re.MULTILINE)
PRESET_VERSION_RE = re.compile(r'^application/(?:file|product)_version="([^"]+)"$', re.MULTILINE)

# Dev/test files that never reach a player bundle. Top-level directories are matched
# against the first path segment; the rest match anywhere in the tree. This mirrors
# export_presets.cfg exclude_filter ("tests/*,export/*") plus game/.godot/ and the
# OS/Python scratch entries in .gitignore.
EXCLUDED_TOP_DIRS = {"tests", "export", ".godot"}
EXCLUDED_ANY_DIRS = {"__pycache__"}
EXCLUDED_FILE_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
EXCLUDED_FILE_SUFFIXES = (".pyc", ".pyo", ".tmp", ".bak")

# Fixed ZIP metadata: the oldest timestamp a ZIP can hold, so the archive bytes do
# not depend on when the build ran.
ZIP_EPOCH = (1980, 1, 1, 0, 0, 0)


def read_version(root: Path = ROOT) -> str:
    """Read the game version from its single source, game/project.godot."""
    text = (root / "game" / "project.godot").read_text(encoding="utf-8")
    match = VERSION_RE.search(text)
    if match is None:
        raise ValueError("game/project.godot has no config/version=\"MAJOR.MINOR.PATCH\" line")
    return match.group(1)


def preset_versions_match(root: Path, version: str) -> bool:
    """True when export_presets.cfg stamps the same version as project.godot.

    The binary stamp alignment is owned by the queued release-metadata task; a
    mismatch is reported, not hidden, but it does not fail the bundle build.
    """
    text = (root / "game" / "export_presets.cfg").read_text(encoding="utf-8")
    stamps = PRESET_VERSION_RE.findall(text)
    return bool(stamps) and all(stamp == version for stamp in stamps)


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


def iter_bundle_files(game_dir: Path, extra_exclude: Path | None = None) -> list[Path]:
    """All game-relative paths that belong in the bundle, sorted for determinism."""
    files = [
        path.relative_to(game_dir)
        for path in sorted(game_dir.rglob("*"))
        if path.is_file() and not is_excluded(path.relative_to(game_dir))
    ]
    if extra_exclude is not None:
        resolved = extra_exclude.resolve()
        files = [
            rel for rel in files
            if not (game_dir / rel).resolve().is_relative_to(resolved)
        ]
    return sorted(files)


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_zip_deterministic(bundle_dir: Path, top: str, zip_path: Path) -> list[str]:
    """Write the bundle folder to a ZIP with fixed metadata; return the entry names."""
    entries: list[tuple[str, bool]] = []
    for path in sorted(bundle_dir.rglob("*")):
        rel = path.relative_to(bundle_dir)
        entries.append((f"{top}/{rel.as_posix()}", path.is_dir()))
    with zipfile.ZipFile(zip_path, "w") as archive:
        for name, is_dir in entries:
            info = zipfile.ZipInfo(name + ("/" if is_dir else ""), date_time=ZIP_EPOCH)
            info.create_system = 3
            if is_dir:
                info.external_attr = (0o755 << 16) | 0x10
                archive.writestr(info, b"")
            else:
                info.external_attr = 0o644 << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(info, (bundle_dir / name[len(top) + 1:]).read_bytes())
    return [name + ("/" if is_dir else "") for name, is_dir in entries]


def build_bundle(root: Path = ROOT, output_dir: Path | None = None) -> dict:
    """Assemble the export folder, stamp the version, and write the ZIP + sidecars."""
    version = read_version(root)
    game_dir = root / "game"
    out = (output_dir or DEFAULT_OUTPUT).resolve()
    out.mkdir(parents=True, exist_ok=True)

    top = f"AgeEvolution-v{version}"
    bundle_dir = out / top
    if bundle_dir.exists():
        shutil.rmtree(bundle_dir)
    bundle_dir.mkdir(parents=True)

    files = iter_bundle_files(game_dir, extra_exclude=out)
    for rel in files:
        dest = bundle_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(game_dir / rel, dest)

    # The version stamp travels inside the bundle and beside the archive.
    (bundle_dir / "VERSION.txt").write_text(f"Age Evolution v{version}\n", encoding="utf-8")

    zip_path = out / f"{top}.zip"
    entries = write_zip_deterministic(bundle_dir, top, zip_path)
    zip_sha = sha256_of(zip_path)
    (out / f"{top}.zip.sha256").write_text(f"{zip_sha}  {zip_path.name}\n", encoding="utf-8")

    manifest = {
        "name": "Age Evolution",
        "version": version,
        "top_folder": top,
        "zip": zip_path.name,
        "zip_sha256": zip_sha,
        "file_count": len(files) + 1,  # + VERSION.txt
        "zip_entries": len(entries),
        "version_source": "game/project.godot config/version",
        "preset_version_matches": preset_versions_match(root, version),
    }
    manifest_path = out / f"{top}.manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    return {
        "version": version,
        "output_dir": str(out),
        "bundle_dir": str(bundle_dir),
        "zip": str(zip_path),
        "zip_sha256": zip_sha,
        "manifest": str(manifest_path),
        "file_count": manifest["file_count"],
        "preset_version_matches": manifest["preset_version_matches"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", type=Path, default=None,
                        help="where to write the bundle (default: game/export/itch)")
    parser.add_argument("--channel", default="beta",
                        help="itch.io butler channel for the printed push command (default: beta)")
    parser.add_argument("--itch-user", default="<itch-user>",
                        help="itch.io username for the printed push command")
    args = parser.parse_args(argv)

    result = build_bundle(ROOT, args.output_dir)
    if not result["preset_version_matches"]:
        print("WARNING: game/export_presets.cfg stamps a different version than "
              "game/project.godot; align them in the release-metadata task before upload.",
              file=sys.stderr)

    try:
        zip_rel = Path(result["zip"]).relative_to(ROOT).as_posix()
    except ValueError:
        zip_rel = result["zip"]  # --output-dir outside the repository
    print(json.dumps({"build": "itch_bundle", "status": "PASS", **result}))
    print("bundle folder : " + result["bundle_dir"])
    print("archive       : " + result["zip"])
    print("sha256        : " + result["zip_sha256"])
    print("files         : " + str(result["file_count"]))
    print("butler push (Windows only, run manually - not executed by this script):")
    print(f'  butler push "{zip_rel.replace("/", "\\")}" '
          f"{args.itch_user}/age-evolution:{args.channel}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
