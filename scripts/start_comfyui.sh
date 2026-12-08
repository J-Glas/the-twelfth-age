#!/bin/bash
# Start ComfyUI (asset-generation backend) bound to localhost only.
# Logs: reports/comfyui.log
cd "$(dirname "$0")/.."
LOG=reports/comfyui.log
mkdir -p reports
nohup tools/comfyui/venv/Scripts/python.exe tools/comfyui/main.py \
  --listen 127.0.0.1 --port 8188 --disable-auto-launch \
  >> "$LOG" 2>&1 &
echo $! > reports/comfyui.pid
echo "ComfyUI starting on http://127.0.0.1:8188 (pid $(cat reports/comfyui.pid))"
