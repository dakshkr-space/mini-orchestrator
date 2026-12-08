#!/usr/bin/env bash
# Stops one running worker container (simulates a crash / manual stop).
# Usage: bash tests/failure_scripts/stop_container.sh [container-name]
set -euo pipefail

TARGET="${1:-$(docker ps --filter label=app=worker --format '{{.Names}}' | head -1)}"
if [ -z "$TARGET" ]; then
  echo "No running worker found."; exit 1
fi
echo "$(date +%T) stopping $TARGET"
docker stop "$TARGET"
