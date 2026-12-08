#!/usr/bin/env bash
# Usage: bash tests/run_load.sh low|medium|high
# Runs one repeatable load scenario and saves CSV results to tests/results/.
# Needs the stack running (bash scripts/start.sh) and the venv active.
set -euo pipefail

HOST="${HOST:-http://localhost:8080}"
SCENARIO="${1:-}"

case "$SCENARIO" in
  low)    USERS=1;  RATE=1; TIME=90s  ;;
  medium) USERS=10; RATE=2; TIME=2m   ;;
  high)   USERS=40; RATE=5; TIME=3m   ;;
  *) echo "Usage: bash tests/run_load.sh low|medium|high"; exit 1 ;;
esac

mkdir -p tests/results
STAMP="$(date +%Y%m%d_%H%M%S)"
OUT="tests/results/${SCENARIO}_${STAMP}"

echo "Scenario=$SCENARIO users=$USERS spawn=$RATE/s time=$TIME host=$HOST"
locust -f tests/locustfile.py --headless \
  -u "$USERS" -r "$RATE" -t "$TIME" \
  --host "$HOST" --csv "$OUT" --only-summary
echo "Saved: ${OUT}_stats.csv"
