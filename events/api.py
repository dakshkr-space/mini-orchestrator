"""Events service - Owner: Member 4. STARTER: in-memory only (move to store.py / file / SQLite)."""
from datetime import UTC, datetime

from fastapi import FastAPI

app = FastAPI(title="events")
_events: list[dict] = []


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/events")
def add_event(event: dict):
    event["time"] = datetime.now(UTC).isoformat()
    _events.append(event)
    return event


@app.get("/events")
def list_events(type: str | None = None, limit: int = 100):
    items = [e for e in _events if type is None or e.get("type") == type]
    return items[-limit:]
