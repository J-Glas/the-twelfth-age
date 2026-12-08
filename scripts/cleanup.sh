#!/bin/bash
# Cleanup: stop services and remove transient caches. Keeps tools/, models and docs.
# Does NOT delete model weights or venvs (see docs/DEPENDENCIES.md for reinstall).
cd "$(dirname "$0")/.."
bash scripts/stop_all.sh
rm -rf tools/comfyui/output/* tools/comfyui/temp 2>/dev/null
find . -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null
rm -f reports/_*.log
echo "cleanup done (services stopped, transient output removed)"
