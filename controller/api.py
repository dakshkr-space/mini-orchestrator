"""Controller status API - Owner: Antar."""

import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI

from controller.registry import replica_registry
from controller.main import run_loop
from config.loader import load_settings


# Create a stop signal for the background thread.
stop_event = threading.Event()

# Variable to store our background thread.
control_thread = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global control_thread

    print("Starting Controller background thread...")

    # Create the background thread.
    control_thread = threading.Thread(
        target=run_loop,
        args=(stop_event,),
        daemon=True
    )

    # Start the thread.
    control_thread.start()

    yield  
    #this pauses the lifespan function but run loop executes independently 


    # Signal the thread to stop.
    print("Stopping Controller background thread...")
    stop_event.set()

    # Wait for the thread to finish.
    control_thread.join(timeout=10)


app = FastAPI(title="controller", lifespan=lifespan)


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
    settings = load_settings()
    all_replicas = replica_registry.get_all()

    return {
        "desired": settings["replicas"]["min"],
        "actual": len(all_replicas),
        "replicas": all_replicas
    }