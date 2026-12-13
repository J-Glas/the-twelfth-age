"""Capture per-era animation evidence: FRAMES frames of a walking unit per era.

Issue #10 release evidence plus the queued pixel-art animation audit need to *see* motion,
not just a still: for each working era (0 mythic_dawn, 1 arcane_empire, 2 orbital) this
driver captures FRAMES frames of the same battle scene a few engine frames apart, so a
reviewer can see the unit's walk animation advance between frames. Artifacts land in
artifacts/screenshots/ as era<N>_<name>_frame<i>.png and every path is printed as a PASS
line; --check re-validates existing artifacts without a Godot binary.

Usage:
    python tests/era_animation_screenshots.py -Interactive [--godot PATH] [--frames N]
    python tests/era_animation_screenshots.py --check [--frames N]

Godot binary resolution: --godot, then the GODOT env var, then the pinned
tools/godot/Godot_v4.7.2-stable_win64_console.exe, then godot4/godot on PATH.

Rendering needs a window: Godot's --headless driver has no rasteriser, so get_image() is
empty there. On a display-less Linux host the driver automatically wraps the run in
`xvfb-run -a` (virtual framebuffer) when xvfb-run is installed and DISPLAY is unset:

    xvfb-run -a python tests/era_animation_screenshots.py -Interactive --godot godot4

On Windows the pinned console exe renders windowed directly; the manual capture step is
documented in docs/windows-verification.md and tests/README.md:
    tools/godot/Godot_v4.7.2-stable_win64_console.exe --path game --headless --import
    python tests/era_animation_screenshots.py -Interactive
Verify the PNGs visually on the desktop and mention artifacts/screenshots/ paths in the PR.
"""

import argparse
import os
import shutil
import subprocess
from pathlib import Path

from release_screenshots import check_png

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "artifacts" / "screenshots"
FRAMES = 3
ERAS = (
    ("era0_mythic_dawn", 0),
    ("era1_arcane_empire", 1),
    ("era2_orbital", 2),
)
DEFAULT_GODOT = ROOT / "tools" / "godot" / "Godot_v4.7.2-stable_win64_console.exe"


def frame_paths(name, frames):
    return [OUTPUT / f"{name}_frame{i}.png" for i in range(frames)]


def resolve_godot(argument):
    candidate = argument or os.environ.get("GODOT")
    if candidate:
        return [candidate]
    if DEFAULT_GODOT.exists():
        return [str(DEFAULT_GODOT)]
    for binary in ("godot4", "godot"):
        found = shutil.which(binary)
        if found:
            return [found]
    raise OSError("no Godot binary: pass --godot, set GODOT, or put godot4/godot on PATH")


def run_godot(executable, *args):
    command = list(executable)
    # A capture needs a rasteriser, so it cannot run under Godot's --headless driver. On a
    # display-less Linux host the window goes on a virtual framebuffer instead.
    if not os.environ.get("DISPLAY") and shutil.which("xvfb-run"):
        command = ["xvfb-run", "-a", *command]
    subprocess.run(
        [*command, "--path", "game", *args], cwd=ROOT, timeout=180, check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("-Interactive", action="store_true", dest="capture")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--godot", default=None, help="Godot binary to drive")
    parser.add_argument("--frames", type=int, default=FRAMES,
                        help="frames captured per era (default: %d)" % FRAMES)
    args = parser.parse_args()
    if args.frames < 2:
        raise ValueError("--frames must be at least 2 so motion is evident")
    godot = resolve_godot(args.godot) if args.capture else None
    if args.capture:
        OUTPUT.mkdir(parents=True, exist_ok=True)
        run_godot(godot, "--headless", "--import")
    for name, era in ERAS:
        paths = frame_paths(name, args.frames)
        if args.capture:
            for path in paths:
                path.unlink(missing_ok=True)
            run_godot(
                godot, "--fixed-fps", "60", "--resolution", "1280x720",
                "--script", "res://tests/capture.gd", "--", "--release", "--sim=0.25",
                f"--era={era}", "--lineup=3", "--camera=0.5", f"--burst={args.frames}",
                f"--out={(OUTPUT / (name + '.png')).relative_to(ROOT).as_posix()}",
            )
        seen = set()
        for path in paths:
            check_png(path)
            data = path.read_bytes()
            if data in seen:
                raise ValueError(f"Identical animation frames in {path.name}: no motion evident")
            seen.add(data)
            print(f"PASS {path.relative_to(ROOT)} ({path.stat().st_size} bytes, 1280x720)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        raise SystemExit(f"FAIL {error}") from error
