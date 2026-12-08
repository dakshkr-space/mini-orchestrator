"""Load scenarios - Owner: Member 5.

Run through the helper:  bash tests/run_load.sh low|medium|high
Or by hand:  locust -f tests/locustfile.py --host http://localhost:8080

Each simulated user waits 0.1-0.5 s between requests, so one user makes
roughly 3 requests per second. Rough load per scenario:
  low    1 user   ->  ~3 rps   (below scale-down limit of 5 rps per replica)
  medium 10 users -> ~33 rps   (above 20 rps per replica, so scales up to ~2)
  high   40 users -> ~130 rps  (needs the max of 5 replicas)
Set BURN_MS=100 to also send some CPU-heavy /burn requests.
"""
import os
import random

from locust import HttpUser, between, task

BURN_MS = int(os.getenv("BURN_MS", "0"))
BURN_CHANCE = 0.1


class User(HttpUser):
    wait_time = between(0.1, 0.5)

    @task
    def work(self):
        self.client.get("/api/work")
        if BURN_MS and random.random() < BURN_CHANCE:
            self.client.get(f"/burn?ms={BURN_MS}", name="/burn")
