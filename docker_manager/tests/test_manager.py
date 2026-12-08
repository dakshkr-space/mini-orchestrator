"""Unit tests for DockerManager using a mocked Docker client (no Docker needed).

Run from the project root:  python -m pytest docker_manager/tests -v
"""

from unittest.mock import MagicMock

import pytest

from docker_manager import DockerManager, ReplicaError


class NotFound(Exception):
    """Stands in for docker.errors.NotFound."""


def make_container(name, status="running", host_port="32768"):
    c = MagicMock()
    c.name = name
    c.status = status
    c.attrs = {
        "State": {
            "Running": status == "running",
            "StartedAt": "2026-12-08T10:00:00Z",
            "ExitCode": 0,
        },
        "NetworkSettings": {"Ports": {"8000/tcp": [{"HostIp": "0.0.0.0", "HostPort": host_port}]}},
    }
    return c


@pytest.fixture
def client():
    cl = MagicMock()
    cl.networks.list.return_value = [MagicMock()]  # network already exists
    cl.containers.list.return_value = []
    cl.containers.get.side_effect = NotFound()
    return cl


@pytest.fixture
def manager(client):
    m = DockerManager(client=client)
    m._NotFound = NotFound  # make the manager treat our fake as "not found"
    return m


# ---------- start ----------


def test_start_replica_uses_conventions(manager, client):
    client.containers.run.return_value = make_container("worker-1")
    info = manager.start_replica("worker-1")

    _, kwargs = client.containers.run.call_args
    assert client.containers.run.call_args[0][0] == "worker:latest"
    assert kwargs["name"] == "worker-1"
    assert kwargs["network"] == "orchestrator-net"
    assert kwargs["labels"] == {"app": "worker"}
    assert kwargs["environment"] == {"REPLICA_NAME": "worker-1"}
    assert kwargs["ports"] == {"8000/tcp": None}
    assert kwargs["nano_cpus"] == 500_000_000
    assert kwargs["mem_limit"] == "128m"
    assert kwargs["detach"] is True
    assert info["address"] == "worker-1" and info["port"] == 8000
    assert info["host_port"] == 32768


def test_start_replica_picks_next_free_name(manager, client):
    client.containers.list.return_value = [make_container("worker-1"), make_container("worker-3")]
    client.containers.run.return_value = make_container("worker-2")
    info = manager.start_replica()
    assert info["name"] == "worker-2"  # fills the gap


def test_start_replica_creates_missing_network(manager, client):
    client.networks.list.return_value = []
    client.containers.run.return_value = make_container("worker-1")
    manager.start_replica("worker-1")
    client.networks.create.assert_called_once_with("orchestrator-net", driver="bridge")


def test_start_replica_refuses_if_already_running(manager, client):
    client.containers.get.side_effect = None
    client.containers.get.return_value = make_container("worker-1", "running")
    with pytest.raises(ReplicaError):
        manager.start_replica("worker-1")
    client.containers.run.assert_not_called()


def test_start_replica_replaces_stale_stopped_container(manager, client):
    stale = make_container("worker-1", "exited")
    client.containers.get.side_effect = None
    client.containers.get.return_value = stale
    client.containers.run.return_value = make_container("worker-1")
    manager.start_replica("worker-1")
    stale.remove.assert_called_once_with(force=True)
    client.containers.run.assert_called_once()


def test_start_replica_wraps_docker_errors(manager, client):
    client.containers.run.side_effect = RuntimeError("image not found")
    with pytest.raises(ReplicaError):
        manager.start_replica("worker-1")


# ---------- stop / remove ----------


def test_stop_replica(manager, client):
    c = make_container("worker-1")
    client.containers.get.side_effect = None
    client.containers.get.return_value = c
    assert manager.stop_replica("worker-1") is True
    c.stop.assert_called_once_with(timeout=5)


def test_stop_missing_replica_returns_false(manager):
    assert manager.stop_replica("worker-9") is False


def test_remove_replica(manager, client):
    c = make_container("worker-1")
    client.containers.get.side_effect = None
    client.containers.get.return_value = c
    assert manager.remove_replica("worker-1") is True
    c.remove.assert_called_once_with(force=True)


def test_remove_missing_replica_returns_false(manager):
    assert manager.remove_replica("worker-9") is False


# ---------- list / inspect / is_running ----------


def test_list_replicas_filters_by_label_and_sorts(manager, client):
    client.containers.list.return_value = [make_container("worker-2"), make_container("worker-1")]
    replicas = manager.list_replicas()
    assert [r["name"] for r in replicas] == ["worker-1", "worker-2"]
    _, kwargs = client.containers.list.call_args
    assert kwargs["filters"] == {"label": "app=worker"}
    assert kwargs["all"] is False
    assert replicas[0]["address"] == "worker-1" and replicas[0]["port"] == 8000


def test_inspect_replica(manager, client):
    client.containers.get.side_effect = None
    client.containers.get.return_value = make_container("worker-1")
    info = manager.inspect_replica("worker-1")
    assert info["running"] is True and info["status"] == "running"


def test_inspect_missing_returns_none(manager):
    assert manager.inspect_replica("nope") is None


def test_is_running(manager, client):
    client.containers.get.side_effect = None
    client.containers.get.return_value = make_container("worker-1", "exited")
    assert manager.is_running("worker-1") is False
    client.containers.get.return_value = make_container("worker-1", "running")
    assert manager.is_running("worker-1") is True


def test_is_running_missing_container(manager):
    assert manager.is_running("worker-9") is False


# ---------- CPU ----------


def _stats(total, pre_total, system, pre_system, cpus=2):
    return {
        "cpu_stats": {
            "cpu_usage": {"total_usage": total},
            "system_cpu_usage": system,
            "online_cpus": cpus,
        },
        "precpu_stats": {"cpu_usage": {"total_usage": pre_total}, "system_cpu_usage": pre_system},
    }


def test_cpu_percent_formula():
    # container used 50 of 1000 system ticks on 2 CPUs -> 0.05 * 2 * 100 = 10%
    assert DockerManager.cpu_percent_from_stats(_stats(150, 100, 2000, 1000)) == 10.0


def test_cpu_percent_zero_when_no_delta():
    assert DockerManager.cpu_percent_from_stats(_stats(100, 100, 1000, 1000)) == 0.0


def test_cpu_percent_zero_on_missing_fields():
    assert DockerManager.cpu_percent_from_stats({}) == 0.0


def test_get_cpu_percent_reads_container_stats(manager, client):
    c = make_container("worker-1")
    c.stats.return_value = _stats(150, 100, 2000, 1000)
    client.containers.get.side_effect = None
    client.containers.get.return_value = c
    assert manager.get_cpu_percent("worker-1") == 10.0
    c.stats.assert_called_once_with(stream=False)


def test_get_cpu_percent_missing_container(manager):
    assert manager.get_cpu_percent("worker-9") == 0.0
