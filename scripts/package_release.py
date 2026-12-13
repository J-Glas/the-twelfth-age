#!/usr/bin/env python3
"""Build the reproducible itch.io Windows release bundle for The Twelfth Age.

The script packages an already exported Windows executable; it deliberately does not build or
upload the game. Run scripts/export_windows.ps1 first on the Windows release machine, then run
this script. The output is a clean versioned directory, a deterministic ZIP, a SHA256 file,
a machine-readable manifest, and itch.io channel notes.

    python scripts/package_release.py

The only runtime dependency is the Python standard library.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EXE = ROOT / "game" / "export" / "windows" / "TheTwelfthAge.exe"
README_SOURCE = ROOT / "docs" / "release" / "PLAYER_README.txt"
NOTICES_SOURCE = ROOT / "game" / "THIRD_PARTY_NOTICES.txt"
CHANGELOG_SOURCE = ROOT / "CHANGELOG.md"
DEFAULT_BETA_PLAYER_DOCS = (
    ROOT / "docs" / "PLAYER_GUIDE.md",
    ROOT / "docs" / "KNOWN_ISSUES.md",
)
DRY_RUN_EXE_PAYLOAD = (
    b"DRY-RUN PLACEHOLDER: build game/export/windows/TheTwelfthAge.exe "
    b"on Windows via scripts/export_windows.ps1\n"
)
PROJECT_FILE = ROOT / "game" / "project.godot"
EXPORT_PRESET = ROOT / "game" / "export_presets.cfg"
DEFAULT_OUTPUT = ROOT / "game" / "export" / "release"
FIXED_ZIP_TIME = (1980, 1, 1, 0, 0, 0)
EXPECTED_PLAYER_FILES = {
    ".itch.toml",
    "TheTwelfthAge.exe",
    "README.txt",
    "THIRD_PARTY_NOTICES.txt",
    "VERSION.txt",
}
FORBIDDEN_PARTS = {
    ".git",
    "__pycache__",
    "reports",
    "scratch",
    "tests",
    "tools",
}
FORBIDDEN_SUFFIXES = {
    ".bak",
    ".env",
    ".gd",
    ".log",
    ".pdb",
    ".py",
    ".safetensors",
    ".tmp",
}


class PackagingError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_write_text(path: Path, text: str) -> None:
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    temporary.replace(path)


def product_version(project_file: Path) -> str:
    if not project_file.is_file():
        raise PackagingError(f"required project file is missing: {project_file}")
    match = re.search(r'^config/version="([^"]+)"', project_file.read_text(encoding="utf-8"), re.MULTILINE)
    if not match:
        raise PackagingError(f"{project_file} does not define application config/version")
    return match.group(1)


def preset_versions(preset_file: Path) -> tuple[str, str]:
    if not preset_file.is_file():
        raise PackagingError(f"required export preset is missing: {preset_file}")
    text = preset_file.read_text(encoding="utf-8")
    product = re.search(r'^application/product_version="([^"]+)"', text, re.MULTILINE)
    file_version = re.search(r'^application/file_version="([^"]+)"', text, re.MULTILINE)
    if not product or not file_version:
        raise PackagingError(f"{preset_file} does not define both application version fields")
    return product.group(1), file_version.group(1)


def current_git_commit(root: Path) -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    if result.returncode != 0:
        return "unknown"
    return result.stdout.strip() or "unknown"


def require_file(path: Path, label: str) -> None:
    if not path.is_file():
        raise PackagingError(f"required {label} is missing: {path}")


def validate_release_label(label: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*", label):
        raise PackagingError(
            "release label may only contain letters, digits, dots and hyphens: " + repr(label)
        )


def validate_date_stamp(date_stamp: str) -> None:
    if not re.fullmatch(r"\d{8}", date_stamp):
        raise PackagingError(
            "date stamp must use YYYYMMDD format: " + repr(date_stamp)
        )


def resolve_build_name(release_label: str, build_name: str, date_stamp: str) -> str:
    if build_name:
        validate_release_label(build_name)
        return build_name
    if date_stamp:
        validate_date_stamp(date_stamp)
        return f"the-twelfth-age-beta-{date_stamp}"
    return f"TheTwelfthAge-{release_label}-win64"


def validate_staged_file(relative_path: str) -> None:
    lower_parts = [part.lower() for part in Path(relative_path).parts]
    if any(part in FORBIDDEN_PARTS for part in lower_parts):
        raise PackagingError(f"forbidden development directory in release tree: {relative_path}")
    lower_name = lower_parts[-1]
    if Path(lower_name).suffix in FORBIDDEN_SUFFIXES or lower_name == "console.exe":
        raise PackagingError(f"forbidden development artifact in release tree: {relative_path}")


def stage_release(
    staging_root: Path,
    build_name: str,
    executable: Path | None,
    readme: Path,
    notices: Path,
    release_label: str,
    version: str,
    commit: str,
    channel: str,
    *,
    changelog: Path | None = None,
    player_docs: list[Path] | None = None,
    dry_run: bool = False,
) -> list[dict[str, object]]:
    build_dir = staging_root / build_name
    build_dir.mkdir(parents=True)
    if executable is not None:
        shutil.copyfile(executable, build_dir / "TheTwelfthAge.exe")
    else:
        (build_dir / "TheTwelfthAge.exe").write_bytes(DRY_RUN_EXE_PAYLOAD)
    shutil.copyfile(readme, build_dir / "README.txt")
    shutil.copyfile(notices, build_dir / "THIRD_PARTY_NOTICES.txt")

    expected_files = set(EXPECTED_PLAYER_FILES)
    if changelog is not None:
        shutil.copyfile(changelog, build_dir / "CHANGELOG.md")
        expected_files.add("CHANGELOG.md")

    docs_to_stage = list(player_docs or [])
    if docs_to_stage:
        docs_dir = build_dir / "docs"
        docs_dir.mkdir(parents=True, exist_ok=True)
        for doc_path in docs_to_stage:
            rel_doc = f"docs/{doc_path.name}"
            if rel_doc in expected_files:
                raise PackagingError(f"duplicate player doc filename: {doc_path.name}")
            shutil.copyfile(doc_path, docs_dir / doc_path.name)
            expected_files.add(rel_doc)

    version_lines = [
        f"release_label={release_label}",
        f"product_version={version}",
        f"git_commit={commit}",
        f"itch_channel={channel}",
    ]
    if dry_run:
        source_kind = "exported-binary" if executable is not None else "dry-run-placeholder"
        version_lines.append("dry_run=true")
        version_lines.append(f"executable_source={source_kind}")
    version_lines.append("")
    version_stamp = "\n".join(version_lines)
    (build_dir / "VERSION.txt").write_text(version_stamp, encoding="utf-8", newline="\n")
    itch_manifest = "# Generated by scripts/package_release.py.\n[[actions]]\nname = \"play\"\npath = \"TheTwelfthAge.exe\"\n"
    (build_dir / ".itch.toml").write_text(itch_manifest, encoding="utf-8", newline="\n")

    actual_player_files = {
        path.relative_to(build_dir).as_posix()
        for path in build_dir.rglob("*")
        if path.is_file()
    }
    if actual_player_files != expected_files:
        raise PackagingError(
            "staged player file mismatch: expected "
            + repr(sorted(expected_files))
            + ", got "
            + repr(sorted(actual_player_files))
        )

    entries: list[dict[str, object]] = []
    for path in sorted(build_dir.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(build_dir).as_posix()
        validate_staged_file(relative)
        entries.append(
            {
                "path": relative,
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
        )
    return entries


def write_deterministic_zip(archive_path: Path, build_dir: Path, entries: list[dict[str, object]]) -> None:
    temporary = archive_path.with_name(archive_path.name + ".tmp")
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for entry in sorted(entries, key=lambda item: str(item["path"])):
                relative = str(entry["path"])
                source = build_dir / relative
                info = zipfile.ZipInfo(relative, FIXED_ZIP_TIME)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                with source.open("rb") as input_stream, archive.open(info, "w") as output_stream:
                    shutil.copyfileobj(input_stream, output_stream, 1024 * 1024)
        temporary.replace(archive_path)
    finally:
        if temporary.exists():
            temporary.unlink()


def write_channel_notes(
    path: Path,
    build_name: str,
    archive_name: str,
    channel: str,
    *,
    dry_run: bool = False,
) -> None:
    dry_run_banner = ""
    if dry_run:
        dry_run_banner = (
            "\n> WARNING: DRY-RUN ARTIFACT ONLY. Do NOT upload this bundle to itch.io.\n"
            "> Build `game/export/windows/TheTwelfthAge.exe` on Windows via `scripts/export_windows.ps1`\n"
            "> and follow `docs/release-checklist.md` before publishing.\n"
        )
    notes = f"""# itch.io channel notes — {build_name}
{dry_run_banner}
- Channel: `{channel}`
- Upload artifact: `{archive_name}`
- Player executable inside the ZIP: `TheTwelfthAge.exe`
- The `.itch.toml` manifest in the build directory marks `TheTwelfthAge.exe` as the `play` action.

Manual upload: upload the ZIP in the itch.io dashboard and mark it as Windows.

Butler is intentionally not run by the packaging script. If Jens chooses a butler upload later,
push the generated build directory rather than the repository root. From the directory containing
that build directory, the command shape is:

```sh
butler push {build_name} <itch-user>/<project>:{channel}
```

Windows-only verification after extraction is documented in docs/release/PACKAGING.md and
docs/release-checklist.md.
"""
    atomic_write_text(path, notes)


def replace_build_directory(staged_dir: Path, output_dir: Path, build_name: str) -> Path:
    destination = output_dir / build_name
    temporary_copy = output_dir / ("." + build_name + ".tmp")
    if temporary_copy.exists():
        shutil.rmtree(temporary_copy)
    shutil.copytree(staged_dir, temporary_copy)
    if destination.exists():
        shutil.rmtree(destination)
    temporary_copy.replace(destination)
    return destination


def package_release(args: argparse.Namespace) -> dict[str, object]:
    release_label = args.release_label
    validate_release_label(release_label)
    build_name = resolve_build_name(release_label, args.build_name, args.date_stamp)
    dry_run = bool(args.dry_run)
    executable = args.executable
    readme = args.readme
    notices = args.notices

    staged_executable: Path | None = executable
    if not executable.is_file():
        if dry_run:
            staged_executable = None
        else:
            require_file(executable, "exported executable")
    require_file(readme, "player README")
    require_file(notices, "third-party notices")

    changelog: Path | None = args.changelog
    player_docs: list[Path] = list(args.player_doc or [])
    if args.include_beta_docs:
        if changelog is None:
            changelog = CHANGELOG_SOURCE
        existing_resolved = {doc.resolve() for doc in player_docs}
        for default_doc in DEFAULT_BETA_PLAYER_DOCS:
            if default_doc.resolve() not in existing_resolved:
                player_docs.append(default_doc)
                existing_resolved.add(default_doc.resolve())

    if changelog is not None:
        require_file(changelog, "changelog")
    for doc_path in player_docs:
        require_file(doc_path, "player documentation")

    version = product_version(args.project_file)
    preset_product, preset_file_version = preset_versions(args.export_preset)
    if version != preset_product or preset_product != preset_file_version:
        raise PackagingError(
            "version mismatch: project.godot config/version is "
            + repr(version)
            + ", export product_version is "
            + repr(preset_product)
            + ", export file_version is "
            + repr(preset_file_version)
        )
    commit = args.git_commit or current_git_commit(ROOT)
    archive_name = f"{build_name}.zip"
    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="the_twelfth_age_package_") as temporary:
        staging_root = Path(temporary)
        entries = stage_release(
            staging_root,
            build_name,
            staged_executable,
            readme,
            notices,
            release_label,
            version,
            commit,
            args.channel,
            changelog=changelog,
            player_docs=player_docs,
            dry_run=dry_run,
        )

        archive_path = output_dir / archive_name
        write_deterministic_zip(archive_path, staging_root / build_name, entries)
        archive_sha256 = sha256_file(archive_path)
        archive_bytes = archive_path.stat().st_size
        sha_name = archive_name + ".sha256"
        atomic_write_text(output_dir / sha_name, f"{archive_sha256} *{archive_name}\n")

        manifest_path = output_dir / f"{build_name}.manifest.json"
        notes_path = output_dir / f"{build_name}.itch.md"
        write_channel_notes(notes_path, build_name, archive_name, args.channel, dry_run=dry_run)
        build_dir = replace_build_directory(staging_root / build_name, output_dir, build_name)

    log_path = output_dir / f"{build_name}.files.log"
    decisions = [f"INCLUDE {entry['path']}" for entry in entries]
    # The executable is the only input selected from the export directory.
    skip_candidates = [
        executable, readme, notices, output_dir, archive_path, output_dir / sha_name,
        manifest_path, notes_path, build_dir, log_path,
    ]
    if changelog is not None:
        skip_candidates.append(changelog)
    skip_candidates.extend(player_docs)
    skip_paths = {path.resolve() for path in skip_candidates}
    if executable.parent.is_dir():
        for sibling in sorted(executable.parent.iterdir(), key=lambda path: path.name):
            if sibling.resolve() not in skip_paths:
                suffix = "/" if sibling.is_dir() else ""
                decisions.append(f"EXCLUDE {sibling.name}{suffix}")
    atomic_write_text(log_path, "\n".join(decisions) + "\n")

    manifest: dict[str, object] = {
        "archiveBytes": archive_bytes,
        "archiveName": archive_name,
        "archiveSha256": archive_sha256,
        "buildDirectory": build_name,
        "channel": args.channel,
        "files": entries,
        "gitCommit": commit,
        "itchManifest": ".itch.toml",
        "productVersion": version,
        "releaseLabel": release_label,
        "schema": 1,
    }
    if dry_run:
        manifest["dryRun"] = True
        manifest["executableSource"] = (
            "exported-binary" if staged_executable is not None else "dry-run-placeholder"
        )
    atomic_write_text(manifest_path, json.dumps(manifest, indent=2, sort_keys=True) + "\n")

    result: dict[str, object] = {
        "archive": str(archive_path),
        "archiveBytes": archive_bytes,
        "buildDirectory": str(build_dir),
        "channelNotes": str(notes_path),
        "files": len(entries),
        "fileLog": str(log_path),
        "manifest": str(manifest_path),
        "sha256": archive_sha256,
        "sha256File": str(output_dir / sha_name),
        "status": "PASS",
        "suite": "package_release",
    }
    if dry_run:
        result["dryRun"] = True
        result["executableSource"] = manifest["executableSource"]
    return result


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--executable", type=Path, default=DEFAULT_EXE,
                        help="exported Windows executable to package")
    parser.add_argument("--readme", type=Path, default=README_SOURCE,
                        help="player README copied into the bundle as README.txt")
    parser.add_argument("--notices", type=Path, default=NOTICES_SOURCE,
                        help="third-party notices copied into the bundle")
    parser.add_argument("--changelog", type=Path, default=None,
                        help="optional changelog file copied into the bundle as CHANGELOG.md")
    parser.add_argument("--player-doc", type=Path, action="append", default=[],
                        help="optional player doc copied into docs/ inside the bundle (repeatable)")
    parser.add_argument("--include-beta-docs", action="store_true",
                        help="include CHANGELOG.md and player docs (docs/PLAYER_GUIDE.md, docs/KNOWN_ISSUES.md)")
    parser.add_argument("--project-file", type=Path, default=PROJECT_FILE,
                        help="Godot project file used to read the product version")
    parser.add_argument("--export-preset", type=Path, default=EXPORT_PRESET,
                        help="Windows export preset whose version fields must match the project")
    parser.add_argument("--release-label", default="OpenBeta-v0.1",
                        help="release label used in output names")
    parser.add_argument("--date-stamp", default="",
                        help="optional YYYYMMDD date stamp to name outputs the-twelfth-age-beta-YYYYMMDD")
    parser.add_argument("--build-name", default="",
                        help="optional explicit build directory and archive base name")
    parser.add_argument("--dry-run", action="store_true",
                        help="allow packaging a non-shippable dry-run bundle without a Windows .exe")
    parser.add_argument("--channel", default="windows",
                        help="itch.io channel name recorded in the packaging metadata")
    parser.add_argument("--git-commit", default="",
                        help="override the commit recorded in VERSION.txt and the manifest")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT,
                        help="directory receiving the build directory, ZIP, checksum and manifest")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not re.fullmatch(r"[a-z0-9-]+", args.channel):
        print(f"package_release: error: invalid itch.io channel name: {args.channel!r}", file=sys.stderr)
        return 1
    try:
        result = package_release(args)
    except PackagingError as exc:
        print(f"package_release: error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
