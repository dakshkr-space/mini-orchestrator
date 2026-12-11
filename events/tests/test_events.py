import pytest
from fastapi.testclient import TestClient

from events import store
from events.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def temp_file(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "EVENTS_FILE", str(tmp_path / "events.jsonl"))


def test_write_and_read():
    saved = store.log_event("SCALE_UP", "went from 2 to 3", {"replicas": 3})
    events = store.get_events()
    assert len(events) == 1
    assert events[0] == saved
    assert saved["id"] and saved["time"]


def test_newest_first():
    store.log_event("SCALE_UP", "first")
    store.log_event("SCALE_DOWN", "second")
    messages = [e["message"] for e in store.get_events()]
    assert messages == ["second", "first"]


def test_filter_by_type():
    store.log_event("SCALE_UP", "a")
    store.log_event("FAILURE", "b")
    store.log_event("SCALE_UP", "c")
    events = store.get_events(type="SCALE_UP")
    assert len(events) == 2
    assert all(e["type"] == "SCALE_UP" for e in events)


def test_limit():
    for i in range(5):
        store.log_event("RESTART", f"event {i}")
    events = store.get_events(limit=2)
    assert [e["message"] for e in events] == ["event 4", "event 3"]


def test_empty_when_no_file():
    assert store.get_events() == []


def test_api_post_and_get():
    response = client.post("/events", json={"type": "scale_up", "message": "hi"})
    assert response.status_code == 200
    assert response.json()["type"] == "SCALE_UP"
    listed = client.get("/events", params={"type": "scale_up"}).json()
    assert len(listed) == 1


def test_api_rejects_unknown_type():
    response = client.post("/events", json={"type": "banana", "message": "hi"})
    assert response.status_code == 422


def test_health():
    assert client.get("/health").json() == {"status": "ok"}