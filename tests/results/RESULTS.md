# Test Results

| # | Test | Expected | Actual | Pass/Fail | Evidence |
|---|------|----------|--------|-----------|----------|
| 1 | Scale up | 1 to 5 replicas under high load, never above 5 | | | |
| 2 | Scale down | Drops to 1 after 60 s of low load, never below 1 | | | |
| 3 | Routing | Per-replica requests within about 20% | | | |
| 4 | Self-healing | Replaced within about 30 s, gateway keeps serving | | | |
| 5 | Failure isolation | Unhealthy replica gets 0 new requests, failures near 0% | | | |

## Before / after numbers
| Test | Replicas before | Replicas after | Avg latency before (ms) | Avg latency after (ms) | p95 after (ms) |
|------|-----------------|----------------|-------------------------|------------------------|----------------|
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |
| 4 | | | | | |
| 5 | | | | | |

## Notes and issues found
-
