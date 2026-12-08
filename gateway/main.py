"""Gateway / load balancer - Owner: Member 3.

Forwards every request to a healthy worker (round-robin), retries on another worker if one
fails, and exposes GET /metrics. The healthy list comes from the controller's GET /replicas.
"""
import asyncio
import contextlib
import logging
import os
import time
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from gateway.balancer import RoundRobinBalancer
from gateway.metrics import Metrics

CONTROLLER_URL = os.getenv("CONTROLLER_URL", "http://localhost:9000")
REFRESH_SECONDS = 1.5
MAX_ATTEMPTS = 3
RETRY_STATUSES = {502, 503, 504}  # the worker could not serve it, so another one may
# Headers that belong to one connection, or that httpx/Starlette recompute: never copy them.
SKIP_HEADERS = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailer",
    "transfer-encoding", "upgrade", "host", "content-length", "content-encoding",
}

log = logging.getLogger("gateway")
balancer = RoundRobinBalancer()
metrics = Metrics()
client = httpx.AsyncClient(timeout=10.0)


async def refresh_replicas() -> None:
    """Every REFRESH_SECONDS, fetch the healthy list. If the controller is down, keep the old one."""
    while True:
        try:
            resp = await client.get(f"{CONTROLLER_URL}/replicas", timeout=1.0)
            resp.raise_for_status()
            data = resp.json()
            if not isinstance(data, list):
                raise TypeError(f"expected a list, got {type(data).__name__}")
            balancer.update(
                [r for r in data if isinstance(r, dict) and {"name", "address", "port"} <= r.keys()]
            )
        except (httpx.HTTPError, ValueError, TypeError) as e:  # ValueError: body is not JSON
            log.warning("could not refresh replicas, keeping last list: %s", e)
        await asyncio.sleep(REFRESH_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(refresh_replicas())
    yield
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
    await client.aclose()


app = FastAPI(title="gateway", lifespan=lifespan)


# /health and /metrics are declared before the catch-all route so the gateway answers them itself.
@app.get("/health")
def health():
    return {"status": "ok", "healthy_replicas": len(balancer.replicas)}


@app.get("/metrics")
def get_metrics():
    return metrics.snapshot()


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy(path: str, request: Request) -> Response:
    body = await request.body()
    headers = {k: v for k, v in request.headers.items() if k.lower() not in SKIP_HEADERS}
    query = f"?{request.url.query}" if request.url.query else ""
    tried: set[str] = set()

    while len(tried) < MAX_ATTEMPTS:
        replica = balancer.next(exclude=tried)
        if replica is None:
            break
        name = replica["name"]
        tried.add(name)
        url = f"http://{replica['address']}:{replica['port']}/{path}{query}"
        start = time.perf_counter()
        try:
            resp = await client.request(request.method, url, content=body, headers=headers)
        except httpx.TransportError as e:  # connection refused, timeout, reset...
            metrics.record_error()
            log.warning("replica %s failed (%s), retrying on another", name, e)
            continue
        if resp.status_code in RETRY_STATUSES:
            metrics.record_error()
            log.warning("replica %s answered %s, retrying on another", name, resp.status_code)
            continue

        metrics.record(name, (time.perf_counter() - start) * 1000)
        out_headers = {k: v for k, v in resp.headers.items() if k.lower() not in SKIP_HEADERS}
        out_headers["x-served-by"] = name  # shows which replica answered (routing tests, demo)
        return Response(resp.content, status_code=resp.status_code, headers=out_headers)

    if not tried:
        return JSONResponse({"error": "no healthy replicas"}, status_code=503)
    return JSONResponse({"error": f"all replicas failed: {sorted(tried)}"}, status_code=502)
