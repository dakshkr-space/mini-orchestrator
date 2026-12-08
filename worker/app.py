"""Worker service: the stateless web app that each replica runs.

Endpoints (agreed interface, section 3 of the team document):
    GET  /api/work        normal request
    GET  /health          200 if healthy, 500 if not
    POST /fail            make /health start failing
    POST /recover         make /health healthy again
    GET  /burn?ms=N       burn CPU for N milliseconds

Run locally:  uvicorn app:app --host 0.0.0.0 --port 8000
"""

import os
import socket
import threading
import time

from fastapi import FastAPI, HTTPException, Query

app = FastAPI(title="worker")

# Replica name is passed in by DockerManager (env REPLICA_NAME); fall back to hostname.
REPLICA_NAME = os.getenv("REPLICA_NAME") or socket.gethostname()
STARTED_AT = time.time()

# Failure flag. A lock keeps changes safe if requests arrive in parallel.
_state_lock = threading.Lock()
_healthy = True
_request_count = 0

MAX_BURN_MS = 10_000  # safety cap so one call cannot hog a CPU forever


@app.get("/api/work")
def work():
    """Normal request. Returns which replica answered (useful to see load balancing)."""
    global _request_count
    with _state_lock:
        _request_count += 1
        count = _request_count
    return {"replica": REPLICA_NAME, "requests_served": count, "ok": True}


@app.get("/health")
def health():
    with _state_lock:
        healthy = _healthy
    if not healthy:
        raise HTTPException(status_code=500, detail="unhealthy")
    return {
        "status": "healthy",
        "replica": REPLICA_NAME,
        "uptime_seconds": round(time.time() - STARTED_AT, 1),
    }


@app.post("/fail")
def fail():
    """Make /health return 500 until /recover is called."""
    global _healthy
    with _state_lock:
        _healthy = False
    return {"replica": REPLICA_NAME, "healthy": False}


@app.post("/recover")
def recover():
    global _healthy
    with _state_lock:
        _healthy = True
    return {"replica": REPLICA_NAME, "healthy": True}


@app.get("/burn")
def burn(ms: int = Query(100, ge=1, le=MAX_BURN_MS)):
    """Keep the CPU busy for `ms` milliseconds (to simulate load)."""
    end = time.perf_counter() + ms / 1000.0
    x = 0
    while time.perf_counter() < end:
        x += 1  # pointless work, on purpose
    return {"replica": REPLICA_NAME, "burned_ms": ms}
