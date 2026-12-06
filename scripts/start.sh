#!/usr/bin/env bash
# Start the whole system. Run from anywhere: bash scripts/start.sh
set -euo pipefail
cd "$(dirname "$0")/.."
docker network inspect orchestrator-net >/dev/null 2>&1 || docker network create orchestrator-net
docker build -t worker:latest -f worker/Dockerfile .
docker compose up -d --build
echo "Gateway:    http://localhost:8080/health"
echo "Controller: http://localhost:9000/health"
echo "Events:     http://localhost:8003/health"
echo "Dashboard:  http://localhost:8501"
