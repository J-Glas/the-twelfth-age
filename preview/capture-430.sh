#!/usr/bin/env bash
# Run from the repository root after committing the fix on the Linux capture runner.
set -euo pipefail
[[ ${1:-} == -Interactive ]] || { echo "Requires -Interactive" >&2; exit 1; }
for tool in godot xvfb-run ffmpeg ffprobe; do
    command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done
head=$(git rev-parse HEAD)
git diff --exit-code 7d8adf4 "$head" -- game/data
git cat-file -e "$head:game/tests/gif_capture.gd"
godot --headless --version | grep -F '4.7.2.stable'
work=$(mktemp -d "$PWD/preview/.capture-XXXXXX")
trap 'rm -rf -- "$work"' EXIT
git archive "$head" game | tar -x -C "$work"
godot --headless --path "$work/game" --import
xvfb-run -a -s '-screen 0 1280x720x24' godot --path "$work/game" --fixed-fps 60 \
    --resolution 1280x720 --windowed --script res://tests/gif_capture.gd -- \
    --outdir="$work/frames" --every=2 --seconds=6 --special-at=270
ffmpeg -v error -framerate 30 -i "$work/frames/frame_%04d.png" -c:v libx264 \
    -pix_fmt yuv420p -crf 16 -movflags +faststart -metadata comment="$head" "$work/out.mp4"
probe() {
    ffprobe -v error -select_streams v:0 -show_entries "stream=$1" -of csv=p=0 "$work/out.mp4"
}
[[ $(probe nb_frames) == 180 && $(probe duration) == 6.000000 ]]
mv -n "$work/out.mp4" "preview/$head.mp4"
[[ ! -e "$work/out.mp4" ]]
echo "Captured preview/$head.mp4 from $head"
