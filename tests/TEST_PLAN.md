# Test Plan - Mini Container Orchestrator (Member 5)

Gateway: http://localhost:8080 | Controller: http://localhost:9000 | Events: http://localhost:8003 | Dashboard: http://localhost:8501

Values below come from config/settings.yaml (starting guesses, tuned later):
- replicas: min 1, max 5
- control loop every 5 s
- scale up: > 20 requests/sec per replica for 3 checks in a row (about 15 s), or latency > 500 ms, or CPU > 70%
- scale down: < 5 requests/sec per replica for 60 s
- health: checked every 3 s, replaced after 3 consecutive failures (about 9 s)

## Before every test
1. `bash scripts/start.sh`, wait 20 s.
2. Second terminal: `bash tests/watch_status.sh <test-name>` (logs replica count).
3. Open the dashboard and keep it visible for screenshots.
4. After the test: `bash scripts/cleanup.sh`.

## Test 1: Scale up
- Goal: high load adds replicas, never above max (5).
- Setup: system just started, 1 replica (min), no traffic.
- Steps: `bash tests/run_load.sh high` (40 users, about 130 rps).
- Expected: replica count rises from 1 toward 5 within about 60 s of load starting, never exceeds 5. Events show SCALE_UP.
- Evidence: status log, dashboard screenshots before and after, `high_*_stats.csv`, GET /events output.

## Test 2: Scale down
- Goal: replicas drop after load stays low for the cooldown, never below min (1).
- Setup: continue right after Test 1 with 4-5 replicas.
- Steps: let Locust finish, then `bash tests/run_load.sh low` (about 3 rps).
- Expected: after about 60 s of low load, replicas start to drop and settle at 1. Events show SCALE_DOWN. No drop before the cooldown has passed.
- Evidence: status log with timestamps, dashboard screenshots, events.

## Test 3: Routing (even spread)
- Goal: requests are spread evenly across healthy replicas.
- Setup: 3 or more replicas running (get there with the medium or high scenario).
- Steps: run `bash tests/run_load.sh medium`, then `curl -s localhost:8080/metrics`.
- Expected: per-replica request counts within about 20% of each other.
- Evidence: /metrics output saved to tests/results/, dashboard per-replica share screenshot.

## Test 4: Self-healing
- Goal: a stopped or crashed container is replaced automatically.
- Setup: 2 or more replicas, light traffic running.
- Steps: `bash tests/failure_scripts/stop_container.sh`; then `bash tests/failure_scripts/kill_several.sh 2`.
- Expected: replica count returns to the desired number within about 30 s each time. Events show UNHEALTHY / RESTART / REPLACED. Gateway keeps serving (very few failed requests).
- Evidence: `docker ps` before and after, status log, events, Locust failure count.

## Test 5: Failure isolation
- Goal: an unhealthy worker gets no traffic and does not hurt users.
- Setup: 3 or more replicas, medium load running.
- Steps: `bash tests/failure_scripts/make_unhealthy.sh`, then watch /metrics and the dashboard.
- Expected: that replica's request count stops growing after it is marked unhealthy (within about 10 s), Locust failure rate stays near 0%, and the controller replaces it.
- Evidence: two /metrics snapshots 30 s apart, Locust stats CSV, events.

## Notes
- If a test fails, record what actually happened in tests/results/RESULTS.md, then re-run after the owner fixes it.
- Do not edit other people's files. Report bugs to the owner (controller: Antar, worker/docker_manager: Member 2, gateway: Member 3, events/dashboard: Member 4, infra: DevOps).
