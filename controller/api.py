"""Controller status API - Owner: Antar. STARTER: returns empty data so other parts can connect."""
from fastapi import FastAPI

app = FastAPI(title="controller")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/replicas")
def replicas():
    return []  # later: healthy replicas as [{"name":..., "address":..., "port":...}]


@app.get("/status")
def status():
    return {"desired": 0, "actual": 0, "replicas": []}
