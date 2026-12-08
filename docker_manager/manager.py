"""DockerManager: start, stop, remove, list, inspect and measure worker replicas.

Used by the controller. Conventions come from the infrastructure owner
(section 3 of the team document); they can be overridden with environment
variables so nobody has to edit code if a convention changes:

    ORCH_NETWORK   default "orchestrator-net"
    ORCH_IMAGE     default "worker:latest"
    ORCH_LABEL     default "app=worker"
    ORCH_PORT      default 8000
    ORCH_CPU       default 0.5     (CPU limit per worker, in cores)
    ORCH_MEM       default "128m"  (memory limit per worker)
"""
import os
import re
from typing import Any, Dict, List, Optional

NAME_PREFIX = "worker-"


class ReplicaError(Exception):
    """Raised when a replica operation cannot be completed."""


def _default_client():
    # Imported here so the module (and its unit tests) load without Docker installed.
    import docker

    return docker.from_env()


def _not_found_exception():
    try:
        from docker.errors import NotFound

        return NotFound
    except ImportError:  # only when docker SDK is absent (tests use fakes)
        class NotFound(Exception):
            pass

        return NotFound


class DockerManager:
    def __init__(
        self,
        client=None,
        network: Optional[str] = None,
        image: Optional[str] = None,
        label: Optional[str] = None,
        port: Optional[int] = None,
        cpu_limit: Optional[float] = None,
        mem_limit: Optional[str] = None,
    ):
        self.client = client or _default_client()
        self.network = network or os.getenv("ORCH_NETWORK", "orchestrator-net")
        self.image = image or os.getenv("ORCH_IMAGE", "worker:latest")
        label = label or os.getenv("ORCH_LABEL", "app=worker")
        self.label_key, self.label_value = label.split("=", 1)
        self.port = int(port or os.getenv("ORCH_PORT", 8000))
        self.cpu_limit = float(cpu_limit or os.getenv("ORCH_CPU", 0.5))
        self.mem_limit = mem_limit or os.getenv("ORCH_MEM", "128m")
        self._NotFound = _not_found_exception()

    # ---------- helpers ----------

    @property
    def _label_filter(self) -> str:
        return f"{self.label_key}={self.label_value}"

    def _get(self, name: str):
        """Return the container object or None if it does not exist."""
        try:
            return self.client.containers.get(name)
        except self._NotFound:
            return None

    def next_name(self) -> str:
        """Next free name: worker-1, worker-2, ... (fills gaps, never reuses a live name)."""
        used = set()
        for c in self.client.containers.list(all=True, filters={"label": self._label_filter}):
            m = re.fullmatch(rf"{re.escape(NAME_PREFIX)}(\d+)", c.name)
            if m:
                used.add(int(m.group(1)))
        n = 1
        while n in used:
            n += 1
        return f"{NAME_PREFIX}{n}"

    def _ensure_network(self) -> None:
        if not self.client.networks.list(names=[self.network]):
            self.client.networks.create(self.network, driver="bridge")

    def _host_port(self, container) -> Optional[int]:
        """Host port Docker assigned to the worker port, or None."""
        try:
            container.reload()
            bindings = container.attrs["NetworkSettings"]["Ports"].get(f"{self.port}/tcp")
            if bindings:
                return int(bindings[0]["HostPort"])
        except (KeyError, IndexError, TypeError, ValueError):
            pass
        return None

    # ---------- public interface (agreed with the controller) ----------

    def start_replica(self, name: Optional[str] = None) -> Dict[str, Any]:
        """Start a worker container. If name is None, picks the next free worker-N.

        Reuses an existing stopped container with that name; refuses if it is already running.
        Returns {"name", "address", "port", "host_port", "status"}.
        """
        name = name or self.next_name()
        existing = self._get(name)
        if existing is not None:
            existing.reload()
            if existing.status == "running":
                raise ReplicaError(f"{name} is already running")
            existing.remove(force=True)  # stale stopped container: replace it

        self._ensure_network()
        try:
            container = self.client.containers.run(
                self.image,
                name=name,
                detach=True,
                network=self.network,
                labels={self.label_key: self.label_value},
                environment={"REPLICA_NAME": name},
                ports={f"{self.port}/tcp": None},  # None = Docker picks a free host port
                nano_cpus=int(self.cpu_limit * 1_000_000_000),
                mem_limit=self.mem_limit,
            )
        except Exception as exc:
            raise ReplicaError(f"could not start {name}: {exc}") from exc

        return {
            "name": name,
            # Containers on the same network reach each other by name.
            "address": name,
            "port": self.port,
            "host_port": self._host_port(container),
            "status": container.status,
        }

    def stop_replica(self, name: str, timeout: int = 5) -> bool:
        """Stop a running replica. Returns True if it was stopped, False if not found."""
        container = self._get(name)
        if container is None:
            return False
        try:
            container.stop(timeout=timeout)
        except Exception as exc:
            raise ReplicaError(f"could not stop {name}: {exc}") from exc
        return True

    def remove_replica(self, name: str) -> bool:
        """Stop (if needed) and delete a replica. Returns True if removed, False if not found."""
        container = self._get(name)
        if container is None:
            return False
        try:
            container.remove(force=True)
        except Exception as exc:
            raise ReplicaError(f"could not remove {name}: {exc}") from exc
        return True

    def list_replicas(self, include_stopped: bool = False) -> List[Dict[str, Any]]:
        """List worker containers carrying our label."""
        containers = self.client.containers.list(
            all=include_stopped, filters={"label": self._label_filter}
        )
        replicas = [
            {
                "name": c.name,
                "address": c.name,
                "port": self.port,
                "host_port": self._host_port(c),
                "status": c.status,
            }
            for c in containers
        ]
        return sorted(replicas, key=lambda r: r["name"])

    def inspect_replica(self, name: str) -> Optional[Dict[str, Any]]:
        """Details for one replica, or None if it does not exist."""
        container = self._get(name)
        if container is None:
            return None
        container.reload()
        state = container.attrs.get("State", {})
        return {
            "name": container.name,
            "status": container.status,
            "running": bool(state.get("Running")),
            "started_at": state.get("StartedAt"),
            "exit_code": state.get("ExitCode"),
            "host_port": self._host_port(container),
        }

    def is_running(self, name: str) -> bool:
        container = self._get(name)
        if container is None:
            return False
        container.reload()
        return container.status == "running"

    def get_cpu_percent(self, name: str) -> float:
        """CPU usage of a replica as a percent of ONE core (can exceed 100 on multi-core limits).

        Uses the same formula as `docker stats`. Returns 0.0 if the container is
        missing, not running, or the stats are not ready yet.
        """
        container = self._get(name)
        if container is None:
            return 0.0
        try:
            stats = container.stats(stream=False)
        except Exception:
            return 0.0
        return self.cpu_percent_from_stats(stats)

    @staticmethod
    def cpu_percent_from_stats(stats: Dict[str, Any]) -> float:
        try:
            cpu = stats["cpu_stats"]
            pre = stats["precpu_stats"]
            cpu_delta = cpu["cpu_usage"]["total_usage"] - pre["cpu_usage"]["total_usage"]
            system_delta = cpu["system_cpu_usage"] - pre["system_cpu_usage"]
            online = cpu.get("online_cpus") or len(cpu["cpu_usage"].get("percpu_usage") or [1])
        except (KeyError, TypeError):
            return 0.0
        if system_delta <= 0 or cpu_delta < 0:
            return 0.0
        return round((cpu_delta / system_delta) * online * 100.0, 2)
