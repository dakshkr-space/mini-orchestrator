"""Per-replica consecutive-failure tracking - Owner: Antar."""
class HealthTracker:

    def __init__(self, failure_threshold: int = 3):
        self.failure_threshold = failure_threshold
        self.failures = {}

    def record_check(self, replica_name: str, healthy: bool) -> bool:

        if replica_name not in self.failures:
            self.failures[replica_name] = 0

        if healthy:
            self.failures[replica_name] = 0
        else:
            self.failures[replica_name] += 1

        return self.is_unhealthy(replica_name)

    def is_unhealthy(self, replica_name: str) -> bool:

        failure_count = self.failures.get(replica_name, 0)

        return failure_count >= self.failure_threshold

    def get_failures(self, replica_name: str) -> int:

        return self.failures.get(replica_name, 0)

    def remove_replica(self, replica_name: str) -> None:

        self.failures.pop(replica_name, None)