from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, field_validator

from events import store

app = FastAPI(title="events")


class EventIn(BaseModel):
    type: str
    message: str
    data: Any = None

    @field_validator("type")
    @classmethod
    def check_type(cls, value):
        value = value.strip().upper()
        if value not in store.ALLOWED_TYPES:
            raise ValueError(f"type must be one of {store.ALLOWED_TYPES}")
        return value


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/events")
def add_event(event: EventIn):
    return store.log_event(event.type, event.message, event.data)


@app.get("/events")
def list_events(type: str | None = None, limit: int = 50):
    if type is not None:
        type = type.strip().upper()
    limit = max(1, min(limit, 500))
    return store.get_events(type, limit)