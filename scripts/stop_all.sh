#!/bin/bash
# Stop all project-local services (ComfyUI) started by start_comfyui.sh.
cd "$(dirname "$0")/.."
if [ -f reports/comfyui.pid ]; then
  PID=$(cat reports/comfyui.pid)
  kill "$PID" 2>/dev/null && echo "stopped ComfyUI pid $PID" || echo "ComfyUI pid $PID not running"
  rm -f reports/comfyui.pid
fi
# Fallback: anything listening on our port
PIDS=$(ss -ltnp 2>/dev/null | grep ':8188' | grep -o 'pid=[0-9]*' | cut -d= -f2 | sort -u)
for P in $PIDS; do kill "$P" 2>/dev/null && echo "stopped port-8188 pid $P"; done
echo "done"
