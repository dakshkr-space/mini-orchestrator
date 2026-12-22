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
