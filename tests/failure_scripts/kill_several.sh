#!/usr/bin/env bash
# Kills N worker containers at once (default 2) to test recovery from multiple failures.
# Usage: bash tests/failure_scripts/kill_several.sh [N]
set -euo pipefail

N="${1:-2}"
TARGETS="$(docker ps --filter label=app=worker --format '{{.Names}}' | head -n "$N")"
if [ -z "$TARGETS" ]; then
  echo "No running workers found."; exit 1
fi
echo "$(date +%T) killing: $(echo $TARGETS | tr '\n' ' ')"
docker kill $TARGETS
