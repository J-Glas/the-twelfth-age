import argparse
import hashlib
import json
import shlex
import subprocess
import sys
from pathlib import Path

from release_screenshots import check_png

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "reports" / "screenshots"
MANIFEST = OUTPUT / "issue_175_turrets.json"
GODOT = ROOT / "tools" / "godot" / "Godot_v4.7.2-stable_win64_console.exe"
LINUX_GODOT = ROOT / "tools" / "godot" / "Godot_v4.7.2-stable_linux.x86_64"
SHOTS = {
    "issue_175_mythic_dawn_player": (0, 0.0),
    "issue_175_mythic_dawn_enemy": (0, 1.0),
    "issue_175_arcane_empire_player": (1, 0.0),
    "issue_175_arcane_empire_enemy": (1, 1.0),
    "issue_175_orbital_player": (2, 0.0),
    "issue_175_orbital_enemy": (2, 1.0),
}


def run_godot(executable, *args):
    subprocess.run(
        [executable, "--path", "game", *args],
        cwd=ROOT,
        timeout=180,
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def commit_hash():
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def main():
    parser = argparse.ArgumentParser(
        description="Capture or validate issue #175 player/enemy turret evidence."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("-Interactive", action="store_true", dest="capture")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--godot", default=str(LINUX_GODOT if LINUX_GODOT.is_file() else GODOT))
    args = parser.parse_args()
    paths = {name: OUTPUT / f"{name}.png" for name in SHOTS}
    if args.capture:
        OUTPUT.mkdir(parents=True, exist_ok=True)
        MANIFEST.unlink(missing_ok=True)
        for path in paths.values():
            path.unlink(missing_ok=True)
        run_godot(args.godot, "--headless", "--import")
        for name, (era, camera) in SHOTS.items():
            run_godot(
                args.godot,
                "--fixed-fps", "60",
                "--resolution", "1280x720",
                "--script", "res://tests/capture.gd",
                "--",
                "--release",
                "--sim=0.25",
                f"--era={era}",
                "--turrets=3",
                f"--camera={camera}",
                f"--out={paths[name].relative_to(ROOT).as_posix()}",
            )
    seen = set()
    records = []
    for name, path in paths.items():
        check_png(path)
        data = path.read_bytes()
        if data in seen:
            raise ValueError(f"Duplicate turret evidence frame in {path}")
        seen.add(data)
        records.append({
            "name": name,
            "path": path.relative_to(ROOT).as_posix(),
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "width": 1280,
            "height": 720,
        })
        print(f"PASS {path.relative_to(ROOT)} ({len(data)} bytes, 1280x720)")
    if args.capture:
        command = shlex.join([
            sys.executable,
            str(Path(__file__).relative_to(ROOT)),
            "-Interactive",
            "--godot", args.godot,
        ])
        MANIFEST.write_text(json.dumps({
            "issue": 175,
            "commit": commit_hash(),
            "command": command,
            "capture_status": "PASS",
            "inspection_scale": "100%",
            "visual_review": "NOT VERIFIED",
            "screenshots": records,
        }, indent=1) + "\n", encoding="utf-8")
        print(f"PASS {MANIFEST.relative_to(ROOT)} (visual review NOT VERIFIED)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        raise SystemExit(f"FAIL {error}") from error
