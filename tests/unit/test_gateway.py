"""Gateway tests - Owner: Member 3. Fake replica lists only: no Docker, no real workers."""
import httpx
import pytest
from fastapi.testclient import TestClient

import gateway.main as gw
from gateway.balancer import RoundRobinBalancer
from gateway.metrics import Metrics


def replica(name):
    return {"name": name, "address": name, "port": 8000}


# ---------- balancer ----------

def test_round_robin_order():
    b = RoundRobinBalancer()
    b.update([replica("w1"), replica("w2"), replica("w3")])
    assert [b.next()["name"] for _ in range(6)] == ["w1", "w2", "w3"] * 2


def test_skips_excluded_and_returns_none_when_nothing_left():
    b = RoundRobinBalancer()
    assert b.next() is None
    b.update([replica("w1"), replica("w2")])
    assert b.next(exclude={"w1"})["name"] == "w2"
    assert b.next(exclude={"w1", "w2"}) is None


def test_replica_removed_from_list_gets_nothing():
    b = RoundRobinBalancer()
    b.update([replica("w1"), replica("w2"), replica("w3")])
    b.next()
    b.update([replica("w1"), replica("w3")])  # w2 became unhealthy
    assert {b.next()["name"] for _ in range(10)} == {"w1", "w3"}


# ---------- metrics ----------

def test_metrics_window_and_percentiles():
    now = [0.0]
    m = Metrics(window_seconds=10, clock=lambda: now[0])
    assert m.snapshot()["total_rps"] == 0
    for i in range(1, 101):  # latencies 1..100 ms
        m.record("w1" if i % 2 else "w2", float(i))
    s = m.snapshot()
    assert (s["total_rps"], s["latency_ms"], s["p95_latency_ms"]) == (10.0, 50.5, 95.0)
    assert s["per_replica"] == {"w1": 50, "w2": 50}

    now[0] = 11  # window passed: rates reset, totals kept
    s = m.snapshot()
    assert s["total_rps"] == 0 and s["per_replica"] == {}
    assert s["total_requests"] == 100


# ---------- proxy (main.py) ----------

@pytest.fixture
def gateway(monkeypatch):
    """TestClient with a fake network: replicas named "dead*" refuse connections,
    "busy*" answer 503, any other answers 200 with its own name."""
    def fake_network(request):
        host = request.url.host
        if host.startswith("dead"):
            raise httpx.ConnectError("refused", request=request)
        if host.startswith("busy"):
            return httpx.Response(503)
        return httpx.Response(200, json={
            "handled_by": host, "path": request.url.path,
            "query": request.url.query.decode(), "body": request.content.decode(),
        })

    monkeypatch.setattr(gw, "client", httpx.AsyncClient(transport=httpx.MockTransport(fake_network)))
    monkeypatch.setattr(gw, "balancer", RoundRobinBalancer())
    monkeypatch.setattr(gw, "metrics", Metrics())
    return TestClient(gw.app)  # not used as a context manager: no background controller polling


def test_requests_spread_evenly_only_to_healthy_replicas(gateway):
    gw.balancer.update([replica("w1"), replica("w2"), replica("w3")])  # w4 exists, not healthy
    served = [gateway.get("/api/work").headers["x-served-by"] for _ in range(30)]
    assert {n: served.count(n) for n in set(served)} == {"w1": 10, "w2": 10, "w3": 10}
    assert gw.metrics.snapshot()["per_replica_total"] == {"w1": 10, "w2": 10, "w3": 10}


def test_forwards_method_path_query_and_body(gateway):
    gw.balancer.update([replica("w1")])
    r = gateway.post("/burn?ms=50", content="hello")
    assert r.status_code == 200
    assert r.json() == {"handled_by": "w1", "path": "/burn", "query": "ms=50", "body": "hello"}


def test_retries_on_another_replica_when_one_fails(gateway):
    gw.balancer.update([replica("dead1"), replica("busy1"), replica("w1")])
    for _ in range(3):
        r = gateway.get("/api/work")
        assert r.status_code == 200 and r.headers["x-served-by"] == "w1"
    assert gw.metrics.snapshot()["total_errors"] > 0


def test_503_when_no_healthy_replicas(gateway):
    r = gateway.get("/api/work")
    assert r.status_code == 503


def test_502_when_every_replica_fails(gateway):
    gw.balancer.update([replica("dead1"), replica("busy1")])
    r = gateway.get("/api/work")
    assert r.status_code == 502


def test_gateway_answers_health_and_metrics_itself(gateway):
    gw.balancer.update([replica("w1")])
    assert gateway.get("/health").json() == {"status": "ok", "healthy_replicas": 1}
    assert "total_rps" in gateway.get("/metrics").json()
