"""Load scenarios - Owner: Member 5. Run: locust -f tests/locustfile.py --host http://localhost:8080"""
from locust import HttpUser, between, task


class User(HttpUser):
    wait_time = between(0.1, 0.5)

    @task
    def work(self):
        self.client.get("/api/work")
