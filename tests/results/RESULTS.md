# Test Results

Branch tested: `tomoshi67/local-integration` (local merge of `antar/controller` and
`steve/dashboard` on top of `tomoshi67/testing`).
Date: 2026-12-12. Machine: local laptop, Docker Compose.
Load tool: Locust (`tests/locustfile.py`, 40 users, about 130 requests per second).

Baseline before any test: the controller started `worker-1` by itself, the health check
marked it healthy, and `/api/work` answered 200.

## Summary

| # | Test | Expected | Actual | Result |
|---|------|----------|--------|--------|
| 1 | Scale up | 1 to 5 replicas, never above 5 | 1 to 5 in about 40 s, stopped at 5 | PASS |
| 2 | Scale down | Back to 1, never below 1 | 5 to 1, one step per minute, stopped at 1 | PASS |
| 3 | Routing | Per-replica share within about 20% | 5 workers got 260, 261, 260, 260, 260 requests in 10 s | PASS |
| 4 | Self-healing | Dead worker replaced in about 30 s | Worker stayed in the list, no replacement, latency hit 10 s | FAIL |
| 5 | Failure isolation | Stuck worker gets no traffic, errors near 0 | Removed in 10 s and replaced, 0 failed requests from the client | PASS (with a caveat) |

## Before / after numbers

| Test | Replicas before | Replicas after | Avg latency before (ms) | Avg latency after (ms) | p95 after (ms) |
|------|-----------------|----------------|-------------------------|------------------------|----------------|
| 1 | 1 | 5 | 0.0 (idle, no load) | 4.7 | 7 |
| 2 | 5 | 1 | 4.7 (under load) | 0.0 (idle) | 0.0 (idle) |
| 3 | 5 | 5 | 4.7 | 2.7 | 4.5 |
| 4 | 5 | 5 (no change) | 4.7 | 101 | 230 (max 10 006) |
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

### Test 4 - self-healing (FAIL)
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
Suggested fix (owner: Antar): use `list_replicas(include_stopped=True)` in the health part,
or remove registry entries whose name is missing from the running list.

### Test 5 - failure isolation (PASS, with a caveat)
2 replicas, load running. `docker pause worker-2` at 12:56:26.
- `worker-2` left `/replicas` at 12:56:36, after 10 s (3 failed health checks plus one cycle).
- A replacement was registered at the same time, so the gateway had a healthy target again.
- Client side: 0 failed requests over 6 553 requests.
- Gateway retries rose by about 1 200 during the change; the client did not see them.
- Latency during the change: average 215 ms, p95 520 ms, maximum 10 217 ms. After the
  change it went back to about 7 ms.

Caveat: users see slow responses for about 10 to 15 seconds while the stuck worker is
detected and replaced. Nothing fails, but the delay is visible.

## Open question for the gateway owner
In test 5, `worker-1` was in `/replicas` but received 0 requests for the whole run
(`per_replica_total` for worker-1 did not change). The other workers shared the traffic
evenly. This needs a look from Suraj: either the gateway keeps a stale copy of the list,
or it skips the first entry.

## Notes
- Merging `antar/controller` and `steve/dashboard` into `tomoshi67/local-integration`
  produced no conflicts.
- Unit tests on the merged tree: 38 passed. `ruff check .` clean.
- The dashboard image build failed with a Docker DNS error on this machine
  (`Temporary failure in name resolution` for `files.pythonhosted.org`). Not a code problem.
