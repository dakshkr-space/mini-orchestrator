# Test Results

Branch tested: `tomoshi67/local-integration` (local merge of `antar/controller`,
`steve/dashboard` and `tomoshi67/testing`).
First round: 2026-12-12. Re-test after the controller health fix: 2026-12-15.
Machine: local laptop (WSL Ubuntu), Docker Compose.
Load tool: Locust (`tests/locustfile.py`, 40 users, about 130 requests per second).

Baseline before any test: the controller started `worker-1` by itself, the health check
marked it healthy, and `/api/work` answered 200.

## Summary

| # | Test | Expected | Actual | Result |
|---|------|----------|--------|--------|
| 1 | Scale up | 1 to 5 replicas, never above 5 | 1 to 5 in about 40 s, stopped at 5 | PASS |
| 2 | Scale down | Back to 1, never below 1 | 5 to 1, one step per minute, stopped at 1 | PASS |
| 3 | Routing | Per-replica share within about 20% | 5 workers got 260, 261, 260, 260, 260 requests in 10 s | PASS |
| 4 | Self-healing | Dead worker removed and replaced quickly | Round one: stale worker stayed 70 s (FAIL). After fix: replaced in under 5 s, 0 failed requests | PASS (after fix) |
| 5 | Failure isolation | Stuck worker gets no traffic, errors near 0 | Removed in 10 s and replaced, 0 failed requests from the client | PASS (with a caveat) |

## Before / after numbers

| Test | Replicas before | Replicas after | Avg latency before (ms) | Avg latency after (ms) | p95 after (ms) |
|------|-----------------|----------------|-------------------------|------------------------|----------------|
| 1 | 1 | 5 | 0.0 (idle, no load) | 4.7 | 7 |
| 2 | 5 | 1 | 4.7 (under load) | 0.0 (idle) | 0.0 (idle) |
| 3 | 5 | 5 | 4.7 | 2.7 | 4.5 |
| 4 (round one) | 5 | 5 (no change) | 4.7 | 101 | 230 (max 10 006) |
| 4 (after fix) | 5 | 5 (worker-6 replaces worker-5) | 4.7 | 4.7 | 7 (max 150) |
| 5 | 2 | 4 (replacement + scale up) | 45 | 215 | 520 (max 10 217) |

## Details

### Test 1 - scale up (PASS)
Load: 40 users, 180 s. Replicas went 1, 2, 3, 4, 5 between 12:22:01 and 12:22:42.
The count never went above 5. 16 565 requests, 0 failed, average 4.7 ms, p95 7 ms,
about 127 requests per second.

### Test 2 - scale down (PASS)
Load stopped. First drop 5 to 4 at 12:23:58, then one replica per minute (the 60 s
cooldown), down to 1. The count never went below 1.

### Test 3 - routing (PASS)
Load running, 5 replicas. In the last 10 s window at 12:31:12:
worker-1 260, worker-2 261, worker-3 260, worker-4 260, worker-5 260.
Even split, well inside the 20% rule. Average latency 2.7 ms, p95 4.5 ms.

### Test 4 - self-healing

#### Round one, before the fix (FAIL)
5 replicas, load running. `docker stop worker-1` at 12:44:54.
- `worker-1` stayed in `/replicas` for the whole observation (70 s).
- No replacement container was started.
- A new `worker-5` appeared at 12:45:10, but that was scale-up (130 rps over 4 workers),
  not healing. The stopped worker was still counted as healthy.
- The gateway kept sending traffic to the dead worker: p95 230 ms, 98th percentile 1100 ms,
  maximum 10 006 ms. Average latency went from 4.7 ms to 101 ms.
- Client side: 0 failed requests, because the gateway retried.

Cause: the health loop in `controller/main.py` iterates `docker_manager.list_replicas()`.
That function lists only running containers, so a stopped worker is never checked, never
marked unhealthy, and never removed from the registry.
Fix by the owner (Antar), commit `c3eace8 "Resolved health monitoring issues"`: each
controller cycle compares the running Docker workers with `replica_registry`, removes
stale names, and registers missing ones.

#### Re-test after the fix (PASS), 2026-12-15
Fresh stack on the merged branch. The running controller container contains the fix
(`/app/controller/main.py:134`, `REMOVING STALE REPLICA FROM REGISTRY`).
Load: 40 users, 240 s, 5 workers. `docker stop worker-5` at 03:12:09.
- `worker-5` left `/replicas` and `worker-6` took its place between 03:12:06 and 03:12:11,
  so under 5 s.
- Controller log: `REMOVING STALE REPLICA FROM REGISTRY: worker-5`.
- The count stayed at 5 the whole time. It never went above 5.
- `/replicas` at 03:12:26 and 03:13:12: worker-1, 2, 3, 4, 6, all healthy.
- Locust: 30 955 requests, 0 failed, average 4.7 ms, p95 7 ms, maximum 150 ms,
  about 129 requests per second.
- Gateway at about 03:12:2x: 130.7 requests per second, average 2.62 ms, p95 4.47 ms.
  `total_errors` was 106 of 20 980 requests (0.5%). Locust saw 0 failed requests.
  The gateway retried those 106,
