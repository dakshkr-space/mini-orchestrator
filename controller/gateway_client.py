"""Client for communicating with the Gateway."""

import os

import httpx

# Read Gateway address from environment variables.
GATEWAY_URL = os.getenv(
    "GATEWAY_URL",
    "http://localhost:8080"
).rstrip("/")


def fetch_gateway_metrics() -> dict:
    """Fetch current load metrics from the Gateway."""

    response = httpx.get(
        f"{GATEWAY_URL}/metrics",
        timeout=2.0
    )

    # Raise an error if Gateway responds with an HTTP error.
    response.raise_for_status()

    # Convert JSON response into a Python dictionary.
    metrics = response.json()

    return metrics