#!/usr/bin/env bash
# Makes one worker's /health return 500 by calling POST /fail inside the container.
# Usage: bash tests/failure_scripts/make_unhealthy.sh [container-name]
# To undo by hand: use /recover instead of /fail below.
set -euo pipefail

TARGET="${1:-$(docker ps --filter label=app=worker --format '{{.Names}}' | head -1)}"
if [ -z "$TARGET" ]; then
  echo "No running worker found."; exit 1
fi
echo "$(date +%T) making $TARGET unhealthy"
docker exec "$TARGET" python -c \
  "import urllib.request as u; u.urlopen(u.Request('http://localhost:8000/fail', method='POST'))"
echo "Done. $TARGET /health should now return 500."
