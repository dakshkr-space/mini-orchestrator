"""Worker service - STARTER VERSION. Owner: Member 2 (extend this file)."""
import os
import time

from fastapi import FastAPI, Response

app = FastAPI(title="worker")
NAME = os.getenv("HOSTNAME", "worker")
state = {"healthy": True}


@app.get("/health")
def health(response: Response):
    if not state["healthy"]:
        response.status_code = 500
        return {"status": "unhealthy", "name": NAME}
    return {"status": "ok", "name": NAME}


@app.get("/api/work")
def work():
    return {"handled_by": NAME, "time": time.time()}


@app.post("/fail")
def fail():
    state["healthy"] = False
    return {"healthy": False}


@app.post("/recover")
def recover():
    state["healthy"] = True
    return {"healthy": True}


@app.get("/burn")
def burn(ms: int = 100):
    end = time.time() + ms / 1000
    while time.time() < end:
        pass
    return {"burned_ms": ms, "handled_by": NAME}
