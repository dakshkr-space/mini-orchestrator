"""Control loop - Owner: Antar.

Each cycle: OBSERVE -> DECIDE -> ACT -> VERIFY.
"""

import time
import httpx

from config.loader import load_settings
from controller.policy import decide_action, is_high_load
from controller.gateway_client import fetch_gateway_metrics


def run_loop(stop_event=None) -> None:

    # Load configuration.
    settings = load_settings()

    # Initial system state.
    current_replicas = settings["replicas"]["min"]

    # Track consecutive high-load checks.
    high_load_checks = 0

    # Remember the last scaling operation.
    last_scale_time = 0.0

    # Time between controller cycles.
    check_interval = settings["loop"]["check_interval_seconds"]

    cycle_number = 0

    print("Controller started!")

    while stop_event is None or not stop_event.is_set():

        cycle_number += 1

        print(f"\n========== CYCLE {cycle_number} ==========")

        # OBSERVE: Fetch actual metrics from Gateway.
        try:
            metrics = fetch_gateway_metrics()

            total_rps = metrics["total_rps"]
            latency_ms = metrics["latency_ms"]

        except (httpx.HTTPError, KeyError, ValueError, TypeError) as error:
            print("\n[OBSERVE]")
            print(f"Could not obtain valid Gateway metrics: {error}")
            print("Skipping this cycle.")

            time.sleep(check_interval)
            continue

        # Gateway does not currently provide CPU metrics.
        # We will integrate real CPU usage later.
        cpu_percent = 0.0

        print("\n[OBSERVE]")
        print(f"Total RPS: {total_rps}")
        print(f"Latency: {latency_ms} ms")
        print(f"CPU: {cpu_percent}%")
        print(f"Current simulated replicas: {current_replicas}")

        # DECIDE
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

        # ACT: Still simulated until DockerManager is available.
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

        # VERIFY: Currently simulated.
        print("\n[VERIFY]")
        print(f"Actual simulated replicas: {current_replicas}")

        print("\nCycle completed.")

        time.sleep(check_interval)


if __name__ == "__main__":
    run_loop()