"""Control loop - Owner: Antar.

Each cycle: OBSERVE -> DECIDE -> ACT -> VERIFY.
"""

import time

from config.loader import load_settings
from controller.policy import decide_action, is_high_load


def get_fake_metrics(cycle_number: int) -> dict:
    """Generate fake system metrics for Day 1 testing."""

    if cycle_number <= 8:
        return {
            "total_rps": 100,
            "latency_ms": 300,
            "cpu_percent": 50,
        }

    return {
        "total_rps": 4,
        "latency_ms": 100,
        "cpu_percent": 20,
    }


def run_loop() -> None:

    # Load configuration from settings.yaml
    settings = load_settings()

    # Initial system state
    current_replicas = settings["replicas"]["min"]

    # Track consecutive high-load checks
    high_load_checks = 0

    # Remember when the last scaling operation happened
    last_scale_time = 0.0

    # Read the interval between controller cycles
    check_interval = settings["loop"]["check_interval_seconds"]

    cycle_number = 0

    print("Controller started!")

    while True:

        cycle_number += 1

        print(f"\n========== CYCLE {cycle_number} ==========")

        # ---------------------------------
        # 1. OBSERVE
        # ---------------------------------

        metrics = get_fake_metrics(cycle_number)

        total_rps = metrics["total_rps"]
        latency_ms = metrics["latency_ms"]
        cpu_percent = metrics["cpu_percent"]

        print("\n[OBSERVE]")
        print(f"Total RPS: {total_rps}")
        print(f"Latency: {latency_ms} ms")
        print(f"CPU: {cpu_percent}%")
        print(f"Current replicas: {current_replicas}")

        # ---------------------------------
        # 2. DECIDE
        # ---------------------------------

        scale_up = settings["scale_up"]
        scale_down = settings["scale_down"]

        overloaded = is_high_load(
            total_rps,
            current_replicas,
            latency_ms,
            cpu_percent,
            scale_up["rps_per_replica"],
            scale_up["latency_ms"],
            scale_up["cpu_percent"],
        )

        if overloaded:
            high_load_checks += 1
        else:
            high_load_checks = 0

        current_time = time.monotonic()

        seconds_since_last_scale = current_time - last_scale_time

        action = decide_action(
            total_rps=total_rps,
            current_replicas=current_replicas,
            latency_ms=latency_ms,
            cpu_percent=cpu_percent,
            high_load_checks=high_load_checks,
            seconds_since_last_scale=seconds_since_last_scale,
            min_replicas=settings["replicas"]["min"],
            max_replicas=settings["replicas"]["max"],
            scale_up_rps=scale_up["rps_per_replica"],
            scale_up_latency=scale_up["latency_ms"],
            scale_up_cpu=scale_up["cpu_percent"],
            required_consecutive_checks=scale_up["consecutive_checks"],
            scale_down_rps=scale_down["rps_per_replica"],
            cooldown_seconds=scale_down["cooldown_seconds"],
        )

        print("\n[DECIDE]")
        print(f"Consecutive high-load checks: {high_load_checks}")
        print(f"Decision: {action}")

        # ---------------------------------
        # 3. ACT
        # ---------------------------------

        print("\n[ACT]")

        if action == "scale_up":

            current_replicas += 1
            last_scale_time = current_time
            high_load_checks = 0

            print("Simulated scale UP: added one replica.")

        elif action == "scale_down":

            current_replicas -= 1
            last_scale_time = current_time

            print("Simulated scale DOWN: removed one replica.")

        else:

            print("No scaling operation required.")

        # ---------------------------------
        # 4. VERIFY
        # ---------------------------------

        print("\n[VERIFY]")
        print(f"Actual simulated replicas: {current_replicas}")

        print("\nCycle completed.")

        # Wait before starting the next cycle
        time.sleep(check_interval)


if __name__ == "__main__":
    run_loop()