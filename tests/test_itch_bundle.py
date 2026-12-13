"""Checks for scripts/build_itch_bundle.py, the itch.io packaging script.

Runs the real build twice into temporary directories and asserts the acceptance
criteria of issue #9: the version stamp comes from game/project.godot, dev/test
files never reach the bundle, the ZIP layout is the single-top-folder layout butler
push expects, and the archive is byte-reproducible.
"""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD_SCRIPT = ROOT / "scripts" / "build_itch_bundle.py"


def load_build_module():
    spec = importlib.util.spec_from_file_location("build_itch_bundle", BUILD_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["build_itch_bundle"] = module
    spec.loader.exec_module(module)
    return module


def main() -> int:
    build = load_build_module()
    checks = 0
    failed: list[str] = []

    def expect(condition: bool, name: str) -> None:
        nonlocal checks
        checks += 1
        if not condition:
            failed.append(name)

    # 1. The version is read from the single source, game/project.godot.
    godot = (ROOT / "game" / "project.godot").read_text(encoding="utf-8")
    godot_version = re.search(r'^config/version="([^"]+)"$', godot, re.MULTILINE).group(1)
    version = build.read_version(ROOT)
    expect(version == godot_version, "read_version matches game/project.godot config/version")
    expect(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version) is not None,
           "version is MAJOR.MINOR.PATCH")

    # 2. Dev/test files are excluded, player files are not.
    expect(build.is_excluded(Path("tests/scene_smoke.gd")), "tests/ is excluded")
    expect(build.is_excluded(Path("export/windows/AgeEvolution.exe")), "export/ is excluded")
    expect(build.is_excluded(Path(".godot/imported/x")), ".godot/ is excluded")
    expect(build.is_excluded(Path("scripts/__pycache__/x.pyc")), "__pycache__ is excluded")
    expect(not build.is_excluded(Path("project.godot")), "project.godot ships")
    expect(not build.is_excluded(Path("scripts/battle.gd")), "game scripts ship")
    expect(not build.is_excluded(Path("THIRD_PARTY_NOTICES.txt")), "notices ship")

    included = {rel.as_posix() for rel in build.iter_bundle_files(ROOT / "game")}
    expect("project.godot" in included, "bundle file list contains project.godot")
    expect("THIRD_PARTY_NOTICES.txt" in included, "bundle file list contains the notices")
    expect(not any(rel.startswith(("tests/", "export/", ".godot/")) for rel in included),
           "bundle file list has no dev/test paths")

    # 3. A full build into a temp dir: stamp, layout, manifest, sidecar.
    with tempfile.TemporaryDirectory() as tmp:
        out1 = Path(tmp) / "one"
        result = build.build_bundle(ROOT, out1)
        top = f"AgeEvolution-v{version}"
        bundle_dir = out1 / top
        zip_path = out1 / f"{top}.zip"

        expect(result["version"] == version, "build result carries the project.godot version")
        expect((bundle_dir / "VERSION.txt").read_text(encoding="utf-8").strip()
               == f"Age Evolution v{version}", "VERSION.txt stamps the bundle")
        expect(zip_path.is_file(), "the ZIP exists")

        manifest = json.loads((out1 / f"{top}.manifest.json").read_text(encoding="utf-8"))
        expect(manifest["version"] == version, "manifest stamps the version")
        expect(manifest["version_source"].startswith("game/project.godot"),
               "manifest names project.godot as the version source")

        with zipfile.ZipFile(zip_path) as archive:
            names = archive.namelist()
        file_names = [n for n in names if not n.endswith("/")]
        expect(all(n.startswith(top + "/") for n in names),
               "every ZIP entry sits under the single top folder")
        expected_order = [
            f"{top}/{p.relative_to(bundle_dir).as_posix()}" + ("/" if p.is_dir() else "")
            for p in sorted(bundle_dir.rglob("*"))
        ]
        expect(names == expected_order, "ZIP entry order follows the sorted bundle walk")
        expect(f"{top}/project.godot" in file_names, "ZIP contains project.godot")
        expect(f"{top}/VERSION.txt" in file_names, "ZIP contains the version stamp")
        expect(not any("/tests/" in n or n.startswith(top + "/tests") for n in file_names),
               "ZIP contains no test files")
        expect(not any("/.godot/" in n or "/export/" in n for n in file_names),
               "ZIP contains no editor cache or prior export")

        # No stray files: the bundle folder and the archive hold the same files.
        folder_files = sorted(
            p.relative_to(bundle_dir).as_posix() for p in bundle_dir.rglob("*") if p.is_file()
        )
        zip_files = sorted(n[len(top) + 1:] for n in file_names)
        expect(folder_files == zip_files, "bundle folder and ZIP hold identical files")

        sidecar = (out1 / f"{top}.zip.sha256").read_text(encoding="utf-8").split()[0]
        actual = hashlib.sha256(zip_path.read_bytes()).hexdigest()
        expect(sidecar == actual, "sha256 sidecar matches the archive")

        # 4. Reproducibility: a second build is byte-identical.
        out2 = Path(tmp) / "two"
        build.build_bundle(ROOT, out2)
        expect((out2 / f"{top}.zip").read_bytes() == zip_path.read_bytes(),
               "two runs produce a byte-identical ZIP")

        export = Path(tmp) / "windows"
        export.mkdir()
        exe = export / "AgeEvolution.exe"
        exe.write_bytes(b"fixture")
        (export / "debug.pdb").touch()
        (export / "tests").mkdir()
        (export / "tests" / "test.gd").touch()
        command = [sys.executable, str(BUILD_SCRIPT), "--executable", str(exe),
                   "--output-dir", str(Path(tmp) / "player")]
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        result = json.loads(subprocess.check_output(command, creationflags=flags))
        expect(Path(result["archive"]).name == f"AgeEvolution-OpenBeta-v{version}-win64.zip",
               "player archive name uses the project version")
        log = Path(result["fileLog"]).read_text(encoding="utf-8").splitlines()
        expect("EXCLUDE debug.pdb" in log and "EXCLUDE tests/" in log, "excluded export files logged")
        with zipfile.ZipFile(result["archive"]) as archive:
            stamp = archive.read("VERSION.txt").decode("utf-8").splitlines()
            expect(f"release_label=OpenBeta-v{version}" in stamp and f"product_version={version}" in stamp,
                   "player release label and product version match the archive")
            expect(archive.read("AgeEvolution.exe") == exe.read_bytes(), "Windows entry point")
            expect(b'path = "AgeEvolution.exe"' in archive.read(".itch.toml"), "itch play action")
            expect(set(archive.namelist()) == {"AgeEvolution.exe", ".itch.toml", "README.txt",
                                               "VERSION.txt", "THIRD_PARTY_NOTICES.txt"}, "player files only")
            expect(all(f"INCLUDE {name}" in log for name in archive.namelist()), "all entries logged")
        repeat = json.loads(subprocess.check_output(command, creationflags=flags))
        expect(repeat["sha256"] == result["sha256"], "repeated player ZIP hash")

        with redirect_stdout(io.StringIO()) as stdout:
            status = build.main(command[2:])
        expect(status == 0 and json.loads(stdout.getvalue())["sha256"] == result["sha256"],
               "imported main produces the same player ZIP")

        (export / "player.txt").write_text("README", encoding="utf-8")
        (export / "licenses.txt").write_text("Notices", encoding="utf-8")
        for output in ("release", "."):
            # Keep each export independent so previous outputs are never unrelated siblings.
            package = [sys.executable, str(BUILD_SCRIPT.with_name("package_release.py")),
                       "--executable", str(exe.resolve()), "--readme", "player.txt",
                       "--notices", "licenses.txt", "--output-dir", output]
            logs = []
            for _ in range(2):
                run = json.loads(subprocess.check_output(package, cwd=export, creationflags=flags))
                logs.append((export / run["fileLog"]).read_bytes())
            excluded = [line for line in logs[0].splitlines() if line.startswith(b"EXCLUDE ")]
            expect(excluded == [b"EXCLUDE debug.pdb", b"EXCLUDE tests/"],
                   f"only unrelated siblings excluded for {output}")
            expect(logs[0] == logs[1], f"stable file log for {output}")
            if output == "release":
                (export / output).rename(Path(tmp) / "nested-release")

    print(json.dumps({
        "suite": "itch_bundle",
        "checks": checks,
        "failed": failed,
        "status": "PASS" if not failed else "FAIL",
    }))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
