"""Control loop - Owner: Antar.

Each cycle: OBSERVE (gateway metrics, CPU, worker /health) -> DECIDE (policy.py)
-> ACT (docker_manager) -> VERIFY (new replica healthy, log event).
"""


def run_loop() -> None:
    raise NotImplementedError
