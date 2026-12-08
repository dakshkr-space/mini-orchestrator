#!/usr/bin/env bash
# Usage: bash tests/watch_status.sh <name>
# Logs controller /status every 5 s with a timestamp. Press Ctrl+C to stop.
# Run it in a second terminal while a test runs: this is your replica-count evidence.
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
