import json
import os
import threading
import uuid
from datetime import UTC, datetime

EVENTS_FILE = os.getenv("EVENTS_FILE", "events/data/events.jsonl")

ALLOWED_TYPES = ["SCALE_UP", "SCALE_DOWN", "UNHEALTHY", "RESTART", "REPLACED", "FAILURE"]

_lock = threading.Lock()


def log_event(type, message, data=None):
    event = {
        "id": uuid.uuid4().hex[:8],
        "type": type,
        "message": message,
        "data": data,
        "time": datetime.now(UTC).isoformat(),
    }
    folder = os.path.dirname(EVENTS_FILE)
    with _lock:
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(EVENTS_FILE, "a") as f:
            f.write(json.dumps(event) + "\n")
    return event


def get_events(type=None, limit=50):
    with _lock:
        if not os.path.exists(EVENTS_FILE):
            return []
        with open(EVENTS_FILE) as f:
            lines = f.readlines()
    events = []

    for line in lines:
      if not line.strip():
        continue

      try:
        events.append(json.loads(line))
      except json.JSONDecodeError:
        continue
    if type is not None:
        events = [e for e in events if e["type"] == type]
    events.reverse()
    return events[:limit]