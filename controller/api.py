"""Controller status API - Owner: Antar."""

from fastapi import FastAPI

from controller.registry import replica_registry

app = FastAPI(title="controller")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/replicas")
def replicas():
    """Return only healthy workers to the Gateway."""

    return replica_registry.get_healthy()


@app.get("/status")
def status():
    """Return information about all registered workers."""

    all_replicas = replica_registry.get_all()

    return {
        "desired": 0,
        "actual": len(all_replicas),
        "replicas": all_replicas
    }