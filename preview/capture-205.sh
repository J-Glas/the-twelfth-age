#!/usr/bin/env bash
# Run from the repository root on the Linux capture runner.
set -euo pipefail
[[ $# == 1 && $1 == -Interactive ]] || { echo "Usage: bash preview/capture-205.sh -Interactive" >&2; exit 2; }
already_exists() {
    echo 'preview/PR-205.gif already exists; remove it explicitly to recapture' >&2
    exit 1
}
[[ ! -e preview/PR-205.gif ]] || already_exists
head=0e26958d1ccf20aa8a16998e46e2bbde2192c3a9
git diff --exit-code 4137c0d73463422e2030104814a9e6a44203285a "$head" -- game/data
for tool in godot Xvfb xvfb-run ffmpeg ffprobe; do
    command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done
godot --headless --version | grep -F '4.7.2.stable'
work=$(mktemp -d "$PWD/preview/.capture-XXXXXX")
trap 'rm -rf -- "$work"' EXIT
git archive "$head" game | tar -x -C "$work"
export HOME="$work" XDG_DATA_HOME="$work/data" XDG_CACHE_HOME="$work/cache" XDG_CONFIG_HOME="$work/config"
godot --headless --path "$work/game" --import
xvfb-run -a -s '-screen 0 1280x720x24' godot --path "$work/game" --fixed-fps 60 \
    --resolution 1280x720 --windowed --script res://tests/gif_capture.gd -- \
    --outdir="$work/frames" --every=3 --seconds=6 --special-at=270 2>&1 | tee "$work/godot.log"
if grep -Ei 'shader error|shader compilation failed|failed to compile .*shader|SCRIPT ERROR' "$work/godot.log"; then
    exit 1
fi
grep -F 'gif capture done: 120 frames' "$work/godot.log"
gif="$work/PR-205.gif"
ffmpeg -v error -framerate 20 -i "$work/frames/frame_%04d.png" \
    -filter_complex 'split[a][b];[a]palettegen[p];[b][p]paletteuse=dither=bayer' -loop 0 "$gif"
probe() {
    ffprobe -v error -select_streams v:0 -show_entries "stream=$1" -of csv=p=0 "$gif"
}
[[ $(probe width,height) == 1280,720 && $(probe nb_frames) == 120 && $(probe duration) == 6.000000 ]]
mv -n "$gif" preview/
[[ ! -e "$gif" ]] || already_exists
echo "PR #205 — Walking/Hitting — $head"
sha256sum preview/PR-205.gif
echo 'PASS — ffprobe, 1280×720, 120 frames, 6 s. Owner review pending.'
