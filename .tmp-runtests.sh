#!/bin/sh
# Temporary test-runner wrapper (deleted after use).
cd /opt/agentops/work/trees/task-566 || exit 1
python3 -m unittest tests.test_passive_xp tests.test_pacing tests.test_ai_pacing -v 2>&1
echo "EXIT_CODE=$?"
