"""Manifest validation and determinism checks for scripts/build_release.py (issue #9).

Runs the real build twice into temporary directories and asserts: the version is
sourced from game/project.godot (and matches the export preset), dev/test files
never reach the artifact, the ZIP contains everything the game needs to launch,
and the archive is byte-reproducible.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "build_release.py"


def load_build_module():
    spec = importlib.util.spec_from_file_location("build_release", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["build_release"] = module
    spec.loader.exec_module(module)
    return module


def godot_version() -> str:
    text = (ROOT / "game" / "project.godot").read_text(encoding="utf-8")
    return re.search(r'^config/version="([^"]+)"$', text, re.MULTILINE).group(1)


def test_version_is_sourced_from_project_godot() -> None:
    build = load_build_module()
    version = build.read_version(ROOT)
    assert version == godot_version()
    assert re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version) is not None
    # The single source is enforced: the export preset must agree.
    build.check_preset_versions(ROOT, version)


def test_dev_and_cache_files_are_excluded() -> None:
    build = load_build_module()
    assert build.is_excluded(Path("tests/scene_smoke.gd"))
    assert build.is_excluded(Path("export/windows/TheTwelfthAge.exe"))
    assert build.is_excluded(Path(".godot/imported/x"))
    assert build.is_excluded(Path("scripts/__pycache__/x.pyc"))
    assert build.is_excluded(Path("assets/.DS_Store"))
    assert not build.is_excluded(Path("project.godot"))
    assert not build.is_excluded(Path("scripts/battle.gd"))
    assert not build.is_excluded(Path("THIRD_PARTY_NOTICES.txt"))

    included = {rel.as_posix() for rel in build.collect_files(ROOT / "game")}
    assert "project.godot" in included
    assert "export_presets.cfg" in included
    assert "THIRD_PARTY_NOTICES.txt" in included
    assert not any(
        rel.startswith(("tests/", "export/", ".godot/")) or "__pycache__" in rel
        for rel in included
    )


def test_build_is_deterministic_and_manifest_is_valid(tmp_path: Path) -> None:
    build = load_build_module()
    version = godot_version()
    top = f"TheTwelfthAge-v{version}"

    first = build.build_release(ROOT, tmp_path / "one")
    second = build.build_release(ROOT, tmp_path / "two")
    assert first["version"] == version
    assert first["archiveSha256"] == second["archiveSha256"]
    zip_one = Path(first["archive"])
    zip_two = Path(second["archive"])
    assert zip_one.read_bytes() == zip_two.read_bytes()

    # SHA256 sidecar matches the archive.
    sidecar = Path(first["sha256File"]).read_text(encoding="utf-8").split()[0]
    assert sidecar == hashlib.sha256(zip_one.read_bytes()).hexdigest()

    # Manifest validation.
    manifest = json.loads(Path(first["manifest"]).read_text(encoding="utf-8"))
    assert manifest["schema"] == 1
    assert manifest["version"] == version
    assert manifest["versionSource"].startswith("game/project.godot")
    assert manifest["topFolder"] == top
    assert manifest["archiveName"] == f"{top}.zip"
    assert manifest["archiveSha256"] == sidecar
    assert manifest["archiveBytes"] == zip_one.stat().st_size
    assert manifest["fileCount"] == len(manifest["files"])

    with zipfile.ZipFile(zip_one) as archive:
        names = archive.namelist()
        assert all(name.startswith(top + "/") for name in names)
        assert len(names) == manifest["fileCount"]
        # Every manifest entry is in the ZIP with a matching hash and size.
        for entry in manifest["files"]:
            data = archive.read(entry["path"])
            assert len(data) == entry["bytes"]
            assert hashlib.sha256(data).hexdigest() == entry["sha256"]
        # The version stamp travels inside the archive.
        assert f"version={version}" in archive.read(f"{top}/VERSION.txt").decode("utf-8")
        # Everything the game needs to launch is present: project file, preset,
        # notices, the main scene named by run/main_scene, data and assets.
        required = {
            f"{top}/project.godot",
            f"{top}/export_presets.cfg",
            f"{top}/THIRD_PARTY_NOTICES.txt",
            f"{top}/{build.main_scene_rel(ROOT)}",
            f"{top}/data/units.json",
        }
        assert required <= set(names)
        assert any(name.startswith(f"{top}/assets/") for name in names)
        # No dev/test/editor-cache files leaked into the artifact.
        assert not any(
            "/tests/" in name or name.startswith(f"{top}/tests")
            or "/.godot/" in name or "/export/" in name or "__pycache__" in name
            for name in names
        )


def test_main_cli_emits_pass_json(tmp_path: Path, capsys) -> None:
    build = load_build_module()
    status = build.main(["--root", str(ROOT), "--output-dir", str(tmp_path)])
    assert status == 0
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert payload["status"] == "PASS"
    assert payload["suite"] == "build_release"
    assert payload["version"] == godot_version()
    assert Path(payload["archive"]).is_file()
    assert Path(payload["manifest"]).is_file()
