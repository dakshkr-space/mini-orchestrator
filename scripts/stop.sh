#!/usr/bin/env bash
# Stop the system (keeps the network and images).
set -euo pipefail
cd "$(dirname "$0")/.."
ids=$(docker ps -aq --filter "label=app=worker")
if [ -n "$ids" ]; then docker rm -f $ids; fi
docker compose down
