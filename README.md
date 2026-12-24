# Mini Container Orchestrator

A small Kubernetes-inspired system: a controller watches load and container health, starts or
stops worker replicas, replaces failed ones, and a gateway routes traffic only to healthy replicas.
Loop: **observe -> decide -> act -> verify**.

## Quick start
```bash
bash scripts/start.sh      # builds the worker image, starts all services
bash scripts/cleanup.sh    # removes everything
```
Needs Docker Desktop (Mac, Windows, Linux). On Windows use Git Bash or WSL. See docs/deployment.md.

## Who owns what
| Folder / file | Owner |
|---|---|
| Dockerfiles, docker-compose.yml, scripts/, config/settings.yaml, .github/, docs/deployment.md, docs/scaling_policy.md | You (DevOps) |
| controller/ | Antar |
| worker/, docker_manager/ | Member 2 |
| gateway/ | Member 3 |
| events/, dashboard/, README.md | Member 4 |
| tests/ | Member 5 |

## Working rules
- Branch per person: `git checkout -b name/part` (for example `antar/controller`). Never push straight to main.
- Open a pull request; CI must be green before merging.
- Do not change docs/interfaces.md without telling everyone.
- Files marked STARTER are placeholders: the owner replaces them.

## Gateway (Member 3)
The front door on port 8080. Every request that is not `/health` or `/metrics` is forwarded to a
worker, with the same method, path, query and body.

- **Healthy list:** every 1.5 s the gateway reads the controller's `GET /replicas`. Only replicas in
  that list get traffic. If the controller is down, the gateway keeps the last list it got.
- **Round-robin:** requests go to the healthy replicas in turn (worker-1, worker-2, worker-3, ...).
- **Retry:** if a replica refuses the connection, times out or answers 502/503/504, the same request
  is tried on another replica (at most 3 tries). Users get 503 when no replica is healthy and 502
  when every try failed.
- **`X-Served-By` header:** each response names the replica that answered.
- **`GET /metrics`:** load over the last 10 s plus totals (fields in `docs/interfaces.md`). The
  controller reads it to scale; the dashboard shows it.

Code: `gateway/main.py` (forwarding, retry, polling), `gateway/balancer.py` (round-robin),
`gateway/metrics.py` (numbers). Tests: `tests/unit/test_gateway.py`. Run alone:
`CONTROLLER_URL=http://localhost:9000 uvicorn gateway.main:app --port 8080`.
