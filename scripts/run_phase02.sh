#!/bin/bash
# Rebuild every Phase 02 artefact from scratch, sequentially (one GPU job at a time).
# Cost: roughly 6 minutes of local GPU time. No network, no paid API.
set -e
cd "$(dirname "$0")/.."
PY=tools/venv/Scripts/python.exe
GODOT=tools/godot/Godot_v4.7.2-stable_win64_console.exe

echo "== 1. art direction candidates (Task A) =="
$PY scripts/phase02_generate.py pipelines/phase02_style_candidates.json
$PY scripts/phase02_generate.py pipelines/phase02_style_candidates_r2.json
$PY scripts/phase02_generate.py pipelines/phase02_turnaround.json
$PY scripts/phase02_generate.py pipelines/phase02_turnaround_fix.json

echo "== 2. AI frame animation (Task B, approach 1) =="
$PY scripts/phase02_generate.py pipelines/phase02_walk8.json
$PY scripts/phase02_generate.py pipelines/phase02_idle_attack.json
for a in walk8 idle4 attack5; do
  $PY pipelines/phase02_anim.py "assets/generated/phase02/anim_ai/warrior_side_A_$a" --name "$a" --target-height 192 --fps 10
done

echo "== 3. body parts and rig textures (Task B, approach 2) =="
$PY scripts/phase02_generate.py pipelines/phase02_parts.json
$PY scripts/phase02_generate.py pipelines/phase02_parts_retry.json
$PY scripts/phase02_generate.py pipelines/phase02_parts_retry2.json
$PY pipelines/phase02_rig.py

echo "== 4. Godot captures and report artefacts (Task C) =="
$GODOT --path game --headless --import >/dev/null 2>&1 || true
for team in blue orange; do
  for a in walk idle attack; do
    case $a in walk) n=8;; idle) n=4;; attack) n=5;; esac
    rm -rf "reports/_rigcap_${team}_${a}"
    $GODOT --path game res://scenes/phase02_preview.tscn -- \
      --capture=rig --anim=$a --frames=$n --team=$team \
      --out="$(pwd)/reports/_rigcap_${team}_${a}" > "reports/_godot_${team}_${a}.log" 2>&1 || true
  done
done
rm -rf reports/_rigcap_neutral
$GODOT --path game res://scenes/phase02_preview.tscn -- \
  --capture=rig --anim=walk --frames=8 --team=neutral \
  --out="$(pwd)/reports/_rigcap_neutral" > reports/_godot_neutral.log 2>&1 || true
$GODOT --path game res://scenes/phase02_preview.tscn -- \
  --capture=screen --anim=walk --out="$(pwd)/reports/_screen" > reports/_godot_screen.log 2>&1 || true
cp reports/_screen/preview_walk.png reports/phase02_preview_godot.png 2>/dev/null || true
$PY pipelines/phase02_report.py

echo "== 5. quality gates (Task D) =="
$PY tests/phase02_gates.py
$PY tests/validate_assets.py assets/approved

echo "done. See reports/PHASE_02_REPORT.md"
