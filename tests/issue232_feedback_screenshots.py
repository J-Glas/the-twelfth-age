"""Capture or validate issue #232 feedback and one-era pixel-grid A/B evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from release_screenshots import check_png

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "reports" / "screenshots"
MANIFEST = OUTPUT / "issue232_feedback.json"
GODOT = shutil.which("godot") or str(
    ROOT / "tools" / "godot" / "Godot_v4.7.2-stable_win64_console.exe"
)
SHOTS = {
    "issue232_card_gold_short": "gold_short",
    "issue232_card_gold_ready": "gold_ready",
    "issue232_card_queue_full": "queue_full",
    "issue232_card_population_full": "population_full",
    "issue232_reinforce_blocked": "reinforce_blocked",
    "issue232_reinforce_success": "reinforce_success",
    "issue232_pixel_ab_before": "ab_original",
    "issue232_pixel_ab_after": "ab_candidate",
}


def run_godot(*args: str) -> None:
    subprocess.run(
        [GODOT, *args], cwd=ROOT, timeout=180, check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def commit_hash() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, check=True,
        capture_output=True, text=True,
    ).stdout.strip()


def main() -> int:
    global GODOT
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("-Interactive", action="store_true", dest="capture")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--godot", default=GODOT)
    args = parser.parse_args()
    GODOT = args.godot
    paths = {name: OUTPUT / f"{name}.png" for name in SHOTS}
    if args.capture:
        OUTPUT.mkdir(parents=True, exist_ok=True)
        MANIFEST.unlink(missing_ok=True)
        for path in paths.values():
            path.unlink(missing_ok=True)
        run_godot("--headless", "--path", "game", "--import")
        for name, state in SHOTS.items():
            run_godot(
                "--fixed-fps", "60", "--resolution", "1280x720",
                "--rendering-driver", "opengl3", "--audio-driver", "Dummy",
                "--path", "game", "--script", "res://tests/issue232_feedback_capture.gd",
                "--", f"--state={state}", f"--out={paths[name].relative_to(ROOT).as_posix()}",
            )
    seen: set[bytes] = set()
    records = []
    for name, path in paths.items():
        check_png(path)
        data = path.read_bytes()
        if data in seen:
            raise ValueError(f"Duplicate evidence frame: {path}")
        seen.add(data)
        records.append({
            "name": name,
            "state": SHOTS[name],
            "path": path.relative_to(ROOT).as_posix(),
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "width": 1280,
            "height": 720,
        })
        print(f"PASS {path.relative_to(ROOT)} ({len(data)} bytes, 1280x720)")
    if args.capture:
        command = shlex.join([
            sys.executable, str(Path(__file__).relative_to(ROOT)), "-Interactive",
            "--godot", GODOT,
        ])
        MANIFEST.write_text(json.dumps({
            "issue": 232,
            "commit": commit_hash(),
            "command": command,
            "capture_status": "PASS",
            "visual_review": "NOT VERIFIED",
            "candidate_status": "CANDIDATE_NOT_APPROVED",
            "screenshots": records,
        }, indent=1) + "\n", encoding="utf-8")
        print(f"PASS {MANIFEST.relative_to(ROOT)} (owner visual acceptance pending)")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        raise SystemExit(f"FAIL {error}")
