# Test Results

Branch tested: `tomoshi67/local-integration` (local merge of `antar/controller`, `suraj/gateway`,
`steve/events`, `steve/dashboard` on top of `tomoshi67/testing`).
Date: 2026-12-08. Nothing from this branch is pushed.

| # | Test | Expected | Actual | Pass/Fail | Evidence |
|---|------|----------|--------|-----------|----------|
| 1 | Scale up | 1 to 5 replicas under high load, never above 5 | No worker container is ever created, so the replica count stays at 0 | Blocked | `logs/2026-12-08_integration_smoke.txt` |
| 2 | Scale down | Drops to 1 after 60 s of low load, never below 1 | Nothing to scale down: 0 replicas | Blocked | `logs/2026-12-08_integration_smoke.txt` |
| 3 | Routing | Per-replica requests within about 20% | Gateway has no replica list, answers 503 to every request | Blocked | `logs/2026-12-08_integration_smoke.txt` |
| 4 | Self-healing | Replaced within about 30 s, gateway keeps serving | No replica to stop or replace | Blocked | `logs/2026-12-08_integration_smoke.txt` |
| 5 | Failure isolation | Unhealthy replica gets 0 new requests, failures near 0% | No replica to make unhealthy | Blocked | `logs/2026-12-08_integration_smoke.txt` |

Blocked means the test could not be run because of missing code in two other parts, not because
the test failed. Re-run all five once the two blockers below are fixed.

## Integration smoke test (2026-12-08) - what was actually verified

Run with `bash scripts/start.sh`, after 20 s:

| Check | Result |
|-------|--------|
| `docker ps` | 4 containers up: controller, gateway, events, dashboard |
| `GET localhost:8501/health` | `{"status":"ok"}` |
| `GET localhost:8501/api/summary` | JSON with zeros: `desired 0`, `actual 0`, `replicas []`, `rps 0.0`, `events []` |
| `GET localhost:9000/status` | `{"desired":0,"actual":0,"replicas":[]}` |
| `GET localhost:9000/replicas` | `[]` |
| `GET localhost:8080/api/work` | `503 {"error":"no healthy replicas"}` |
| `docker ps --filter label=app=worker` | empty - no workers created |
| `dashboard` container | OK after adding fastapi, uvicorn, httpx to `dashboard/requirements.txt` and starting it with uvicorn |

Code health on the same merged tree: `ruff check .` passes, `pytest tests/unit events/tests
controller` gives 18 passed.

## Before / after numbers
| Test | Replicas before | Replicas after | Avg latency before (ms) | Avg latency after (ms) | p95 after (ms) |
|------|-----------------|----------------|-------------------------|------------------------|----------------|
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |
| 4 | | | | | |
| 5 | | | | | |

## Blockers

1. **Controller does not run its control loop.** The container starts `controller/api.py` (still the
   starter: `/replicas` returns `[]`, `/status` returns zeros). The observe-decide-act loop is in
   `controller/main.py` and is never started; it also uses `get_fake_metrics()` instead of reading the
   gateway and calling `DockerManager`. Owner: Antar.
2. **`docker_manager/manager.py` is still all `raise NotImplementedError`.** No code can create,
   list or inspect a worker container. Owner: Member 2 (nothing pushed yet).

Consequence for testing: the gateway asks the controller for the healthy replica list every 1-2 s,
gets an empty list, and answers `503 {"error":"no healthy replicas"}` on every `/api/work` request.
Load tests will show 100% failures until blocker 1 and 2 are fixed. Do not change the test scripts to
hide this.

## Notes and issues found
- Merging `antar/controller`, `suraj/gateway`, `steve/events` and `steve/dashboard` into
  `tomoshi67/testing` produced no conflicts. (`steve/events` comes in with `steve/dashboard`, which
  contains that commit, so it is not listed separately by git.)
- Dashboard container used to crash with `ModuleNotFoundError: No module named 'httpx'`: `dashboard/app.py`
  is now a FastAPI app but `dashboard/requirements.txt` only listed streamlit and requests, and the
  Dockerfile still started it with `streamlit run`. Fixed locally with `fastapi`, `uvicorn`, `httpx`
  in requirements and `uvicorn dashboard.app:app --host 0.0.0.0 --port 8501` as the command. Owner:
  Member 4 / DevOps - needs to be fixed on their branch too.
- `tests/results/` all five tests stay "Blocked" until both blockers are fixed; then re-run in the
  order of TEST_PLAN.md (1, 2, 3, 4, 5).

## Update 2026-12-09 - Member 2's worker branch landed

- `bhanu/worker-dockermanager` pushed: `DockerManager` (start/stop/remove/list/inspect/CPU stats),
  worker API with `/health`, `/fail`, `/recover`, `/burn`, and `worker/Dockerfile`.
- Verified on that branch: `pytest docker_manager/tests` -> 20 passed, `ruff` clean.
- `scripts/start.sh` already builds `worker:latest`, so no infrastructure change is needed.
- **Blocker 2 is now resolved in code.** Blocker 1 stands: the controller container still starts
  `controller/api.py`, and `controller/main.py` still uses `get_fake_metrics()` and never calls
  `DockerManager`. Scaling therefore still cannot be tested.
- Five tests remain Blocked. They can all run as soon as the controller loop is wired to the
  gateway metrics and `DockerManager`. Owner: Antar.

## Replica lifecycle verified against Docker (2026-12-09)

`python -m docker_manager.demo` on the merged tree:

| Step | Result |
|---|---|
| Start | `worker-1` created, status `running`, host port 32771 |
| Inspect | `running: true`, `exit_code: 0` |
| CPU | 0.1% |
| List | 1 replica returned |
| Stop | `is_running -> false` |
| Remove | 0 replicas returned |

Full output: `logs/2026-12-09_docker_manager_demo.txt`.

Replicas can genuinely be created, measured and destroyed on real Docker. What is still missing is
only the controller calling `DockerManager`, so tests 1-5 stay Blocked until the loop is wired - but
no longer because the container layer is a stub. DockerManager unit tests: 20 passed, ruff clean.
