#!/usr/bin/env bash
# Remove everything this project created: workers, services, network.
set -euo pipefail
cd "$(dirname "$0")/.."
ids=$(docker ps -aq --filter "label=app=worker")
if [ -n "$ids" ]; then docker rm -f $ids; fi
docker compose down --remove-orphans || true
docker network rm orchestrator-net 2>/dev/null || true
echo "Clean."
