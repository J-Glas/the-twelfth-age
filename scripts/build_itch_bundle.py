"""Export and package the Windows itch.io release in one command.

On Linux this finds the Godot 4.7.2 binary (env THE_TWELFTH_AGE_GODOT, then
~/workspace/tools/godot-4.7.2/, then PATH), imports the project headless,
exports the "Windows Desktop" preset, and packages that exact executable with
scripts/package_release.py, so the Windows ZIP and the itch.io bundle are the
same build. On Windows without a Godot binary it falls back to
scripts/export_windows.ps1. Use --executable to package an existing export.
Nothing is uploaded; butler is never run.

The legacy build_bundle API produces a source snapshot for tooling only.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "game" / "export" / "itch"

VERSION_RE = re.compile(r'^config/version="([0-9]+\.[0-9]+\.[0-9]+)"$', re.MULTILINE)
PRESET_VERSION_RE = re.compile(r'^application/(?:file|product)_version="([^"]+)"$', re.MULTILINE)

# The exclude rules, ZIP epoch and file hash are single-sourced in
# scripts/build_release.py (loaded by path, as package_release is in main());
# the aliases below keep this module's names working for existing callers.
_spec = importlib.util.spec_from_file_location(
    "build_release", Path(__file__).with_name("build_release.py"))
_build_release = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_build_release)
EXCLUDED_TOP_DIRS = _build_release.EXCLUDED_TOP_DIRS
EXCLUDED_ANY_DIRS = _build_release.EXCLUDED_ANY_DIRS
EXCLUDED_FILE_NAMES = _build_release.EXCLUDED_FILE_NAMES
EXCLUDED_FILE_SUFFIXES = _build_release.EXCLUDED_FILE_SUFFIXES
ZIP_EPOCH = _build_release.ZIP_EPOCH
is_excluded = _build_release.is_excluded
sha256_of = _build_release.sha256_file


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

    top = f"TheTwelfthAge-v{version}"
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
    (bundle_dir / "VERSION.txt").write_text(f"The Twelfth Age v{version}\n", encoding="utf-8")

    zip_path = out / f"{top}.zip"
    entries = write_zip_deterministic(bundle_dir, top, zip_path)
    zip_sha = sha256_of(zip_path)
    (out / f"{top}.zip.sha256").write_text(f"{zip_sha}  {zip_path.name}\n", encoding="utf-8")

    manifest = {
        "name": "The Twelfth Age",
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


def find_godot() -> Path | None:
    """Locate a Godot binary usable for the Windows export on this host."""
    candidates: list[Path] = []
    env = os.environ.get("THE_TWELFTH_AGE_GODOT", "")
    if env:
        candidates.append(Path(env))
    candidates.append(Path.home() / "workspace/tools/godot-4.7.2/Godot_v4.7.2-stable_linux.x86_64")
    candidates.append(ROOT / "tools/godot/Godot_v4.7.2-stable_win64_console.exe")
    for name in ("godot", "godot4", "Godot_v4.7.2-stable_linux.x86_64"):
        found = shutil.which(name)
        if found:
            candidates.append(Path(found))
    for candidate in candidates:
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate
    return None


def export_windows(godot: Path) -> Path:
    """Import headless, then export the Windows preset; return the .exe path."""
    exe = ROOT / "game" / "export" / "windows" / "TheTwelfthAge.exe"
    exe.parent.mkdir(parents=True, exist_ok=True)
    steps = [
        [str(godot), "--headless", "--path", str(ROOT / "game"), "--import"],
        [str(godot), "--headless", "--path", str(ROOT / "game"),
         "--export-release", "Windows Desktop", str(exe)],
    ]
    for step in steps:
        print("+", " ".join(step), file=sys.stderr)
        run = subprocess.run(step, cwd=ROOT, check=False)
        if run.returncode:
            raise RuntimeError(f"command failed ({run.returncode}): {' '.join(step)}")
    if not exe.is_file() or exe.stat().st_size < 1_000_000:
        raise RuntimeError(f"export produced no usable executable: {exe}")
    with exe.open("rb") as handle:
        if handle.read(2) != b"MZ":
            raise RuntimeError(f"export is not a Windows PE executable: {exe}")
    return exe


def verify_package(result: dict) -> None:
    """The ZIP must hold exactly the manifest files, incl. the itch play action."""
    manifest = json.loads(Path(result["manifest"]).read_text(encoding="utf-8"))
    expected = {entry["path"] for entry in manifest["files"]}
    with zipfile.ZipFile(result["archive"]) as archive:
        names = set(archive.namelist())
        itch = archive.read(".itch.toml").decode("utf-8")
    if names != expected:
        raise RuntimeError(f"ZIP/manifest mismatch: zip={sorted(names)} manifest={sorted(expected)}")
    if 'path = "TheTwelfthAge.exe"' not in itch:
        raise RuntimeError(".itch.toml does not mark TheTwelfthAge.exe as the play action")
    if sha256_of(Path(result["archive"])) != manifest["archiveSha256"]:
        raise RuntimeError("archive SHA256 does not match the manifest")


def main(argv: list[str] | None = None) -> int:
    spec = importlib.util.spec_from_file_location(
        "package_release", Path(__file__).with_name("package_release.py")
    )
    package_release = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(package_release)

    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--channel", default="windows")
    parser.add_argument("--executable", type=Path, help="reuse a self-contained Windows export")
    parser.add_argument("--godot", type=Path, help="Godot binary for the export step")
    parser.add_argument("--build-name", default="", help="build directory / archive base name")
    parser.add_argument("--release-label", default="", help="release label, e.g. OpenBeta-v0.2")
    parser.add_argument("--git-commit", default="", help="commit recorded in VERSION.txt/manifest")
    parser.add_argument("--include-beta-docs", action="store_true",
                        help="include CHANGELOG.md, PLAYER_GUIDE.md, KNOWN_ISSUES.md")
    parser.add_argument("--standalone-exe-name", default="",
                        help="also copy the .exe to the output dir under this name")
    args = parser.parse_args(argv)

    executable = args.executable
    if executable is None:
        godot = args.godot or find_godot()
        if godot is not None:
            try:
                executable = export_windows(godot)
            except RuntimeError as exc:
                print(f"build_itch_bundle: error: {exc}", file=sys.stderr)
                return 1
        else:
            try:
                export = subprocess.run(
                    ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                     "-File", str(ROOT / "scripts" / "export_windows.ps1")],
                    cwd=ROOT, check=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    stdout=sys.stderr,
                )
            except OSError as exc:
                print(f"No Godot binary found and Windows PowerShell export unavailable ({exc}). "
                      "Set THE_TWELFTH_AGE_GODOT or use --executable.", file=sys.stderr)
                return 1
            if export.returncode:
                return export.returncode
            executable = ROOT / "game" / "export" / "windows" / "TheTwelfthAge.exe"

    options = ["--output-dir", str(args.output_dir), "--channel", args.channel,
               "--executable", str(executable)]
    if args.build_name:
        options.extend(["--build-name", args.build_name])
    if args.release_label:
        options.extend(["--release-label", args.release_label])
    if args.git_commit:
        options.extend(["--git-commit", args.git_commit])
    if args.include_beta_docs:
        options.append("--include-beta-docs")
    # package_release.main prints its JSON result; capture it so this script can
    # verify the package and print one final JSON line of its own.
    import contextlib
    import io
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = package_release.main(options)
    if code:
        print(buffer.getvalue(), end="")
        return code
    result = json.loads(buffer.getvalue().strip().splitlines()[-1])
    try:
        verify_package(result)
    except (RuntimeError, KeyError, OSError) as exc:
        print(f"build_itch_bundle: error: package verification failed: {exc}", file=sys.stderr)
        return 1
    result["verified"] = True
    if args.standalone_exe_name:
        standalone = Path(args.output_dir) / args.standalone_exe_name
        shutil.copyfile(executable, standalone)
        result["standaloneExe"] = str(standalone)
        result["standaloneExeSha256"] = sha256_of(standalone)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
