# Interfaces (agreed at kickoff - change only after telling everyone)

| Interface | Provided by | Used by | Details |
|---|---|---|---|
| Worker endpoints | Member 2 | Gateway, Controller | GET /api/work, GET /health (200 ok / 500 unhealthy), POST /fail, POST /recover, GET /burn?ms=N |
| DockerManager | Member 2 | Controller | start_replica, stop_replica, remove_replica, list_replicas, is_running, get_cpu_percent |
| Infra conventions | You | Everyone | network `orchestrator-net`, image `worker:latest`, label `app=worker`, worker port 8000, limits in config/settings.yaml |
| Controller API (port 9000) | Antar | Gateway, Dashboard | GET /replicas (healthy list), GET /status |
| Gateway (port 8080) | Member 3 | Users, Controller, Dashboard | any request is routed to a healthy worker; GET /metrics |
| Events service (port 8003) | Member 4 | Controller, Gateway, Dashboard | POST /events {type, message, data}; GET /events?type=&limit= |
| Config | You | Everyone | config/settings.yaml, loaded with `from config.loader import load_settings` |

Event types: SCALE_UP, SCALE_DOWN, UNHEALTHY, RESTART, REPLACED, FAILURE

Note: services run in separate containers, so `log_event` is an HTTP POST to the events service.
