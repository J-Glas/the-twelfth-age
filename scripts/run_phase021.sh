#!/bin/bash
# Rebuild every Phase 02.1 artefact. Sequential GPU work, ~5 minutes on the 4060 Ti.
# Stage T1 (targeted edits) is measured by its benchmark; the shipped pipeline is T2+T3.
set -e
cd "$(dirname "$0")/.."
PY=tools/venv/Scripts/python.exe

echo "== T2: reference-conditioned cycles at 768 px (plus a second seed for the walk) =="
$PY scripts/phase02_generate.py pipelines/phase021_reference.json --stage 021_ref
$PY scripts/phase02_generate.py pipelines/phase021_reference_b.json --stage 021_ref_b

echo "== T2 selection =="
$PY tests/phase021_select.py --anim walk --frames 8 \
  --source assets/generated/phase021/anim_ref/ref_walk8:walk_right \
  --source assets/generated/phase021/anim_ref_b/ref2_walk8:walk_right \
  --out assets/generated/phase021/selected/walk
$PY tests/phase021_select.py --anim idle --frames 4 \
  --source "assets/generated/phase021/anim_ref/ref_idle4:idle_right" \
  --out assets/generated/phase021/selected/idle
$PY tests/phase021_select.py --anim attack --frames 5 \
  --source "assets/generated/phase021/anim_ref/ref_attack5:attack_right" \
  --out assets/generated/phase021/selected/attack

echo "== T3: deterministic refinement =="
$PY pipelines/phase021_refine.py assets/generated/phase021/selected/walk --name walk --fps 10
$PY pipelines/phase021_refine.py assets/generated/phase021/selected/idle --name idle --fps 6 --substitute 3=1
$PY pipelines/phase021_refine.py assets/generated/phase021/selected/attack --name attack --fps 8

echo "== T1 benchmark (targeted single-frame editing) =="
$PY scripts/phase021_t1_benchmark.py

echo "== benchmark, evidence, gates =="
$PY tests/phase021_benchmark.py
$PY pipelines/phase021_evidence.py
$PY tests/phase02_gates.py
$PY tests/validate_assets.py assets/approved
echo "done. See reports/PHASE_02_1_REPORT.md"
