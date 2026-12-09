#!/bin/bash
# Phase 03 post-processing: select -> refine -> deterministic idle -> teams -> QA -> anatomy -> evidence.
# No GPU work happens here; it only consumes what scripts/phase03_produce.py generated.
# Usage: bash scripts/run_phase03.sh [specs-dir]
set -u
cd "$(dirname "$0")/.."
PY=tools/venv/Scripts/python.exe
OUT=assets/phase03
mkdir -p reports "$OUT"

echo "== candidate selection (all units, all cycles) =="
$PY tests/phase03_select.py --all || exit 1

echo "== deterministic refinement (walk, attack, hit, death) =="
for unit_dir in assets/generated/phase03/selected/*/; do
  unit=$(basename "$unit_dir")
  for cycle in walk attack hit death; do
    [ -d "$unit_dir$cycle" ] || continue
    case "$cycle" in
      death) fps=8 ;;
      *) fps=10 ;;
    esac
    # A death cycle's median frame is not a standing frame, so normalising its own
    # median to --height blows the standing frames up against the rest of the unit
    # (measured: up to 1.31x). Take the scale from walk: one scale per unit.
    SCALE_FROM=""
    [ "$cycle" = "death" ] && SCALE_FROM="--scale-from assets/generated/phase03/selected/$unit/walk"
    echo "-- $unit / $cycle (fps $fps)"
    $PY pipelines/phase021_refine.py "assets/generated/phase03/selected/$unit/$cycle" \
        --name "$cycle" --cell 256 --height 192 --fps "$fps" $SCALE_FROM \
        --out "$OUT/$unit" --palette 48 --outline 3 || echo "refine failed for $unit/$cycle"
  done
done

echo "== deterministic idle (one accepted drawing + breath) =="
$PY pipelines/phase03_idle.py || exit 1

echo "== one horizontal registration anchor per cycle (D74) =="
$PY pipelines/phase03_register.py || exit 1

echo "== team variants =="
$PY pipelines/phase03_teams.py || exit 1

echo "== automated QA =="
$PY tests/phase03_qa.py || true

echo "== anatomy probe (declared open faces) =="
$PY tests/phase03_anatomy.py || true

echo "== evidence and acceptance page =="
$PY pipelines/phase03_evidence.py || exit 1

echo "done"
