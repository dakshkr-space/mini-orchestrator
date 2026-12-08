"""Stores information about worker replicas."""

from threading import Lock


class ReplicaRegistry:

    def __init__(self):
        # Dictionary containing all registered workers.
        self._replicas = {}

        # Prevents simultaneous updates from different threads.
        self._lock = Lock()

    def register(self, name: str, address: str, port: int):
        """Register a new worker."""

        with self._lock:
            self._replicas[name] = {
                "name": name,
                "address": address,
                "port": port,
                "healthy": True
            }

    def set_health(self, name: str, healthy: bool):
        """Update the health status of a worker."""

        with self._lock:
            if name in self._replicas:
                self._replicas[name]["healthy"] = healthy

    def remove(self, name: str):
        """Remove a worker from the registry."""

        with self._lock:
            self._replicas.pop(name, None)

    def get_healthy(self) -> list:
        """Return only healthy workers in Gateway's expected format."""

        with self._lock:
            return [
                {
                    "name": replica["name"],
                    "address": replica["address"],
                    "port": replica["port"]
                }
                for replica in self._replicas.values()
                if replica["healthy"]
            ]

    def get_all(self) -> list:
        """Return information about all registered workers."""

        with self._lock:
            return [
                replica.copy()
                for replica in self._replicas.values()
            ]

replica_registry = ReplicaRegistry() 
  
"""This object is shared by both the controller to update the health status and apis to access the replicas healthy """