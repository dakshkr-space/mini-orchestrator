"""Scaling rules (pure functions, easy to unit test) - Owner: Antar."""
"""Scaling rules (pure functions, easy to unit test) - Owner: Antar."""


def is_high_load(
    total_rps: float,
    current_replicas: int,
    latency_ms: float,
    cpu_percent: float,
    rps_threshold: float,
    latency_threshold: float,
    cpu_threshold: float,
) -> bool:
    """Check whether the system is experiencing high load."""

    if current_replicas <= 0:
        raise ValueError("Current replicas must be greater than zero")

    rps_per_replica = total_rps / current_replicas

    return (
        rps_per_replica > rps_threshold
        or latency_ms > latency_threshold
        or cpu_percent > cpu_threshold
    )


def is_low_load(
    total_rps: float,
    current_replicas: int,
    rps_threshold: float,
) -> bool:
    """Check whether the system is experiencing low load."""

    if current_replicas <= 0:
        raise ValueError("Current replicas must be greater than zero")

    rps_per_replica = total_rps / current_replicas

    return rps_per_replica < rps_threshold


def decide_action(
    total_rps: float,
    current_replicas: int,
    latency_ms: float,
    cpu_percent: float,
    high_load_checks: int,
    seconds_since_last_scale: float,
    min_replicas: int,
    max_replicas: int,
    scale_up_rps: float,
    scale_up_latency: float,
    scale_up_cpu: float,
    required_consecutive_checks: int,
    scale_down_rps: float,
    cooldown_seconds: float,
) -> str:
    """Decide whether to scale up, scale down, or do nothing."""

    overloaded = is_high_load(
        total_rps,
        current_replicas,
        latency_ms,
        cpu_percent,
        scale_up_rps,
        scale_up_latency,
        scale_up_cpu,
    )

    # Scale UP
    if overloaded:
        if (
            high_load_checks >= required_consecutive_checks
            and current_replicas < max_replicas
        ):
            return "scale_up"

        return "no_action"

    # Scale DOWN
    underloaded = is_low_load(
        total_rps,
        current_replicas,
        scale_down_rps,
    )

    if (
        underloaded
        and current_replicas > min_replicas
        and seconds_since_last_scale >= cooldown_seconds
    ):
        return "scale_down"

    return "no_action"





    """ python3 -m py_compile controller/policy.py

    // python3 -c "from controller.policy import decide_action; print(decide_action(100, 4, 200, 50, 3, 10, 1, 5, 20, 500, 70, 3, 5, 60))"
scale_up
"""