#!/usr/bin/env bash
set -euo pipefail

TARGET="${1:-$(docker ps --filter label=app=worker --format '{{.Names}}' | head -1)}"
if [ -z "$TARGET" ]; then
  echo "No running worker found."; exit 1
fi
echo "$(date +%T) stopping $TARGET"
docker stop "$TARGET"
