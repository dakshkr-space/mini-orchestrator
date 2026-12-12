import asyncio
import os
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.responses import FileResponse

CONTROLLER_URL = os.getenv("CONTROLLER_URL", "http://localhost:9000")
GATEWAY_URL = os.getenv("GATEWAY_URL", "http://localhost:8080")
EVENTS_URL = os.getenv("EVENTS_URL", "http://localhost:8003")

PAGE = Path(__file__).parent / "index.html"

app = FastAPI(title="dashboard")


async def fetch(client, url):
    try:
        response = await client.get(url)
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError):
        return None


def build_controller(status, replicas):
    if status is None:
        return None
    healthy_names = {r.get("name") for r in replicas or []}
    items = status.get("replicas") or replicas or []
    return {
        "desired": status.get("desired", 0),
        "actual": status.get("actual", 0),
        "replicas": [
            {
                "name": r.get("name"),
                "address": r.get("address"),
                "port": r.get("port"),
                # /status gives "healthy"; fall back to /replicas (healthy-only) if missing
                "healthy": bool(r.get("healthy", r.get("name") in healthy_names)),
            }
            for r in items
        ],
    }


def build_load(metrics):
    if metrics is None:
        return None
    return {
        "rps": metrics.get("total_rps", 0),
        "latency_ms": metrics.get("latency_ms", 0),
        "p95_latency_ms": metrics.get("p95_latency_ms", 0),
        "errors": metrics.get("total_errors", 0),
        "total_requests": metrics.get("total_requests", 0),
    }


def build_share(metrics):
    if metrics is None:
        return None
    # Last-window counts only. per_replica_total still lists removed replicas.
    counts = metrics.get("per_replica") or {}
    total = sum(counts.values())
    window = metrics.get("window_seconds") or 10
    return [
        {
            "name": name,
            "count": count,
            "percent": round(count * 100 / total, 1) if total else 0,
            "rps": round(count / window, 1),
        }
        for name, count in sorted(counts.items())
    ]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/summary")
async def summary():
    async with httpx.AsyncClient(timeout=2.0) as client:
        status, replicas, metrics, events = await asyncio.gather(
            fetch(client, f"{CONTROLLER_URL}/status"),
            fetch(client, f"{CONTROLLER_URL}/replicas"),
            fetch(client, f"{GATEWAY_URL}/metrics"),
            fetch(client, f"{EVENTS_URL}/events?limit=20"),
        )
    return {
        "controller": build_controller(status, replicas),
        "load": build_load(metrics),
        "share": build_share(metrics),
        "events": events,
    }


@app.get("/")
def index():
    return FileResponse(PAGE)