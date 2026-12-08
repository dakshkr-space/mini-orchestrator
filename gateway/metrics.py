"""Requests/sec, latency, per-replica counts - Owner: Member 3.

Rates and latencies cover the last `window_seconds` (a sliding window), so they follow the
current load. Totals count everything since the gateway started.
"""
import math
import time
from collections import Counter, deque


class Metrics:
    def __init__(self, window_seconds: float = 10.0, clock=time.monotonic) -> None:
        self.window = window_seconds
        self._clock = clock
        self._samples: deque[tuple[float, str, float]] = deque()  # (time, replica, latency_ms)
        self.total_requests = 0
        self.total_errors = 0
        self.per_replica_total: Counter[str] = Counter()

    def record(self, replica: str, latency_ms: float) -> None:
        """A request answered by `replica`."""
        self._samples.append((self._clock(), replica, latency_ms))
        self.total_requests += 1
        self.per_replica_total[replica] += 1

    def record_error(self) -> None:
        """A forward attempt that failed (connection error, timeout or 502/503/504)."""
        self.total_errors += 1

    def snapshot(self) -> dict:
        cutoff = self._clock() - self.window
        while self._samples and self._samples[0][0] < cutoff:
            self._samples.popleft()

        latencies = sorted(s[2] for s in self._samples)
        n = len(latencies)
        return {
            "total_rps": round(n / self.window, 2),
            "latency_ms": round(sum(latencies) / n, 2) if n else 0.0,  # average
            "p95_latency_ms": round(latencies[math.ceil(0.95 * n) - 1], 2) if n else 0.0,
            "window_seconds": self.window,
            "per_replica": dict(Counter(s[1] for s in self._samples)),  # requests in the window
            "per_replica_total": dict(self.per_replica_total),
            "total_requests": self.total_requests,
            "total_errors": self.total_errors,
        }
