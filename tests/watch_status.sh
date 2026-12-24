#!/usr/bin/env bash
set -uo pipefail

NAME="${1:-run}"
CONTROLLER="${CONTROLLER:-http://localhost:9000}"
mkdir -p tests/results
LOG="tests/results/status_${NAME}.log"

echo "Logging to $LOG (Ctrl+C to stop)"
while true; do
  echo "$(date +%T) $(curl -s --max-time 2 "$CONTROLLER/status" || echo 'controller unreachable')" | tee -a "$LOG"
  sleep 5
done
