"""Client for communicating with the Events service."""

import os
import httpx


# Read Events service address from environment variables.
EVENTS_URL = os.getenv(
    "EVENTS_URL",
    "http://localhost:8003"
).rstrip("/")


def send_event(event_type: str, message: str, data: dict | None = None) -> None:
    """Send an event to the Events service."""

    try:
        response = httpx.post(
            f"{EVENTS_URL}/events",
            json={
                "type": event_type,
                "message": message,
                "data": data,
            },
            timeout=2.0,
        )

        response.raise_for_status()

        print(f"Event recorded: {event_type}")

    except httpx.HTTPError as error:
        # Events failure must never stop the Controller.
        print(f"Could not record event: {error}")