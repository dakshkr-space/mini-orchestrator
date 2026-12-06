"""DockerManager - Owner: Member 2. Uses the Docker SDK for Python.

Conventions (from config/settings.yaml): image worker:latest, network orchestrator-net,
label app=worker, container port 8000. Keep these function names - the controller calls them.
"""


def start_replica(name: str) -> dict:
    """Start a worker container called `name`. Return {'name', 'address', 'port'}."""
    raise NotImplementedError


def stop_replica(name: str) -> None:
    raise NotImplementedError


def remove_replica(name: str) -> None:
    raise NotImplementedError


def list_replicas() -> list[dict]:
    """Return all containers labelled app=worker with their status."""
    raise NotImplementedError


def is_running(name: str) -> bool:
    raise NotImplementedError


def get_cpu_percent(name: str) -> float:
    raise NotImplementedError
