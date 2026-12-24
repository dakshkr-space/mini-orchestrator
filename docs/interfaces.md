# Interfaces (agreed at kickoff - change only after telling everyone)

| Interface | Provided by | Used by | Details |
|---|---|---|---|
| Worker endpoints | Member 2 | Gateway, Controller | GET /api/work, GET /health (200 ok / 500 unhealthy), POST /fail, POST /recover, GET /burn?ms=N |
| DockerManager | Member 2 | Controller | start_replica, stop_replica, remove_replica, list_replicas, is_running, get_cpu_percent |
| Infra conventions | You | Everyone | network `orchestrator-net`, image `worker:latest`, label `app=worker`, worker port 8000, limits in config/settings.yaml |
| Controller API (port 9000) | Antar | Gateway, Dashboard | GET /replicas (healthy list), GET /status |
| Gateway (port 8080) | Member 3 | Users, Controller, Dashboard | any request is routed to a healthy worker (response header `X-Served-By: <replica name>`); GET /metrics (fields below) |
| Events service (port 8003) | Member 4 | Controller, Gateway, Dashboard | POST /events {type, message, data}; GET /events?type=&limit= |
| Config | You | Everyone | config/settings.yaml, loaded with `from config.loader import load_settings` |

Event types: SCALE_UP, SCALE_DOWN, UNHEALTHY, RESTART, REPLACED, FAILURE

## Gateway GET /metrics

```json
{"total_rps": 42.5, "latency_ms": 18.37, "p95_latency_ms": 61.2, "window_seconds": 10.0,
 "per_replica": {"worker-1": 142, "worker-2": 141}, "per_replica_total": {"worker-1": 5120, "worker-2": 5098},
 "total_requests": 10218, "total_errors": 3}
```

| Field | Meaning |
|---|---|
| `total_rps` | requests per second, whole system, last `window_seconds` |
| `latency_ms` / `p95_latency_ms` | average / 95th-percentile response time in ms, same window |
| `window_seconds` | length of the window (10) |
| `per_replica` | requests each replica handled in the window (counts, not per second) |
| `per_replica_total` | requests per replica since the gateway started (includes removed replicas) |
| `total_requests` / `total_errors` | since start; an error is one failed try that was retried elsewhere |

No traffic: numbers are 0 and `per_replica` is `{}`. Everything resets when the gateway restarts.

Note: services run in separate containers, so `log_event` is an HTTP POST to the events service.
