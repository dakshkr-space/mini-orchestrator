"""Round-robin over healthy replicas - Owner: Member 3.

The replica list comes from the controller's GET /replicas, which only returns healthy
replicas, so anything not in the list never receives traffic.
"""


class RoundRobinBalancer:
    def __init__(self) -> None:
        self._replicas: list[dict] = []
        self._next = 0

    def update(self, replicas: list[dict]) -> None:
        """Replace the healthy replica list (each item: {"name", "address", "port"})."""
        self._replicas = list(replicas)

    @property
    def replicas(self) -> list[dict]:
        return list(self._replicas)

    def next(self, exclude: set[str] | frozenset[str] = frozenset()) -> dict | None:
        """Return the next replica in turn, skipping names in `exclude`. None if none is left."""
        n = len(self._replicas)
        for _ in range(n):
            replica = self._replicas[self._next % n]
            self._next = (self._next + 1) % n
            if replica["name"] not in exclude:
                return replica
        return None
