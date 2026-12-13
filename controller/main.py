"""Control loop - Owner: Antar.

Each cycle: OBSERVE -> DECIDE -> ACT -> VERIFY.
"""

import time

import httpx

from config.loader import load_settings
from controller.events_client import send_event
from controller.gateway_client import fetch_gateway_metrics
from controller.health import HealthTracker
from controller.policy import decide_action, is_high_load
from controller.registry import replica_registry
from docker_manager import DockerManager, ReplicaError


def run_loop(stop_event=None) -> None:

    # Load configuration.
    settings = load_settings()

    # Initialize DockerManager using worker configuration.
    worker_config = settings["worker"]

    docker_manager = DockerManager(
        network=worker_config["network"],
        image=worker_config["image"],
        label=worker_config["label"],
        port=worker_config["port"],
        cpu_limit=worker_config["cpu_limit"],
        mem_limit=worker_config["memory_limit"],
    )

    # Discover existing running Worker containers.
    replicas = docker_manager.list_replicas()


    # Get actual replica count.
    current_replicas = len(replicas)

    print(f"Discovered {current_replicas} running Worker replicas.")

    # Bootstrap: ensure minimum replicas are available.
    min_replicas = settings["replicas"]["min"]

    while current_replicas < min_replicas:

        try:
            info = docker_manager.start_replica()

            replica_registry.register(
              info["name"],
              info["address"],
              info["port"]
        )
            print("REGISTERED REPLICA:", replica_registry.get_all())
            current_replicas += 1

            print(f"Bootstrap: started {info['name']}")

        except ReplicaError as error:
            print(f"Bootstrap failed: {error}")
            break
    

    replicas = docker_manager.list_replicas()

    # Synchronize Docker containers with ReplicaRegistry.
    for replica in replicas:
        replica_registry.register(
            replica["name"],
            replica["address"],
            replica["port"]
        )


    # Track consecutive high-load checks.
    high_load_checks = 0

    # Remember the last scaling operation.
    last_scale_time = 0.0

    # Time between controller cycles.
    check_interval = settings["loop"]["check_interval_seconds"]

    # Initialize replica health monitoring.
    health_settings = settings["health"]

    health_tracker = HealthTracker(
    failure_threshold=health_settings["failure_threshold"]
   )

    health_check_interval = health_settings["check_interval_seconds"]
    last_health_check = 0.0

    cycle_number = 0

    print("Controller started!")

    while stop_event is None or not stop_event.is_set():

        cycle_number += 1
        
        # Refresh actual replica count from Docker.
        replicas = docker_manager.list_replicas()
        current_replicas = len(replicas)

        # Reconcile registry with actual Docker containers....this is done coz list_replicas only returns working containers...therefore the stopped workers remain in registry as true and dont get a chance to update their status...therefore they are removed from the registry....
        all_replicas = docker_manager.list_replicas(include_stopped=True)

        running_names = {r["name"] for r in replicas}

        for registered in replica_registry.get_all():
          name = registered["name"]

        if name not in running_names:
          print(f"REMOVING STALE REPLICA FROM REGISTRY: {name}")
          replica_registry.remove(name)
          health_tracker.remove_replica(name)


        # HEALTH MONITORING
        current_time = time.monotonic()

        if current_time - last_health_check >= health_check_interval:

          last_health_check = current_time

          print("\n[HEALTH CHECK]")

          for replica in replicas:

            name = replica["name"]
            address = replica["address"]
            port = replica["port"]

            try:
              response = httpx.get(
                f"http://{address}:{port}/health",
                timeout=health_settings["timeout_seconds"]
            )

              healthy = response.status_code == 200

            except httpx.HTTPError:
              healthy = False

            # Record this health-check result.
            unhealthy = health_tracker.record_check(name, healthy)

            # Update the replica registry.
            replica_registry.set_health(name, healthy)

            if healthy:
              print(f"{name}: HEALTHY")

            else:
              failures = health_tracker.get_failures(name)

              print(
                f"{name}: UNHEALTHY "
                f"({failures}/{health_settings['failure_threshold']} failures)"
            )

            if unhealthy:

              print(f"WARNING: {name} is unhealthy!")
              print(f"Attempting to replace {name}...")

              replacement = None

              try:
              # 1. Start a replacement worker.
                replacement = docker_manager.start_replica()

                new_name = replacement["name"]
                new_address = replacement["address"]
                new_port = replacement["port"]

                print(f"Started replacement: {new_name}")

             # 2. Verify that the replacement is healthy.
                replacement_healthy = False

                for attempt in range(3):
                  try:
                    response = httpx.get(
                    f"http://{new_address}:{new_port}/health",
                    timeout=health_settings["timeout_seconds"]
                )

                    if response.status_code == 200:
                      replacement_healthy = True
                      break

                  except httpx.HTTPError:
                    pass

                  time.sleep(1)

                if not replacement_healthy:
                  raise ReplicaError(
                  f"Replacement {new_name} failed health checks"
            )

             # 3. Register the healthy replacement.
                replica_registry.register(
                  new_name,
                  new_address,
                  new_port
        )
                print("REGISTERED REPLICA:", replica_registry.get_all())
                replica_registry.set_health(new_name, True)

                print("REGISTRY AFTER HEALTH CHECK:", replica_registry.get_all())

                print(f"Replacement {new_name} is healthy.")

                try:
            # 4. Remove the old unhealthy worker.
                  docker_manager.stop_replica(name)
                  docker_manager.remove_replica(name)

                except ReplicaError:
            # If old worker removal fails, clean up
            # the new worker so we can retry later.
                  replica_registry.remove(new_name)

                  try:
                    docker_manager.stop_replica(new_name)
                    docker_manager.remove_replica(new_name)
                  except ReplicaError:
                    print(f"WARNING: Could not clean up {new_name}")

                  raise

             # 5. Remove the old worker from the registry.
                replica_registry.remove(name)
                health_tracker.remove_replica(name)

                print(
            f"SELF-HEALING SUCCESS: "
            f"Replaced {name} with {new_name}"
           )

                send_event(
            "FAILURE",
            f"Replaced unhealthy replica {name} with {new_name}",
            {
                "old_replica": name,
                "new_replica": new_name
            }
         )

              except ReplicaError as error:
                print(f"SELF-HEALING FAILED for {name}: {error}")




        print(f"\n========== CYCLE {cycle_number} ==========")

        

        # Gateway does not currently provide CPU metrics.
        # We will integrate real CPU usage later.
        cpu_percent = 0.0

        
        # Handle zero running replicas. This is done if the initial bootstrapping fails due to failure of worker image building...Also if any worker crashes while run loop executes and it goes below min it restores it....
        if current_replicas < min_replicas:

            print("\n[OBSERVE]")
            print("Replica count below minimum")
            print("Attempting to restore minimum replicas...")

            min_replicas = settings["replicas"]["min"]

            while current_replicas < min_replicas:
                try:
                  info = docker_manager.start_replica()

                  replica_registry.register(
                  info["name"],
                  info["address"],
                  info["port"]
            )
                  print("REGISTERED REPLICA:", replica_registry.get_all())
                  current_replicas += 1

                  print(f"Recovery: started {info['name']}")

                  send_event(
                    "RESTART",
                    f"Minimum replica recovery: started {info['name']}",
                    {
                      "replica": info["name"],
                      "reason": "running replicas below minimum",
                      "replicas": current_replicas,
                    },
                  )

                except ReplicaError as error:
                  print(f"Recovery failed: {error}")
                  break

            if stop_event is None:
              time.sleep(check_interval)
            else:
              stop_event.wait(check_interval)

            continue


        # OBSERVE: Fetch metrics from Gateway.
        try:
            metrics = fetch_gateway_metrics()

            total_rps = metrics["total_rps"]
            latency_ms = metrics["latency_ms"]

        except (httpx.HTTPError, KeyError, ValueError, TypeError) as error:

            print("\n[OBSERVE]")
            print(f"Could not obtain valid Gateway metrics: {error}")
            print("Skipping this cycle.")

            if stop_event is None:
                time.sleep(check_interval)
            else:
                stop_event.wait(check_interval)

            continue

        print("\n[OBSERVE]")
        print(f"Total RPS: {total_rps}")
        print(f"Latency: {latency_ms} ms")
        print(f"CPU: {cpu_percent}%")
        print(f"Current replicas: {current_replicas}")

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

        # ACT: Perform actual Docker operations.
        if action == "scale_up":

            try:
                info = docker_manager.start_replica()

                replica_registry.register(
                    info["name"],
                    info["address"],
                    info["port"]
                )
                print("REGISTERED REPLICA:", replica_registry.get_all())

                last_scale_time = current_time
                high_load_checks = 0

                print(f"Scale UP successful: started {info['name']}")

                send_event(
                    "SCALE_UP",
                    f"Started new replica: {info['name']}",
                    {
                     "replica": info["name"],
                     "replicas": current_replicas + 1,
                    },
                )

            except ReplicaError as error:
                print(f"Scale UP failed: {error}")
                send_event(
                 "FAILURE",
                 f"Scale UP failed: {error}",
                 {"operation": "scale_up"},
                )

        elif action == "scale_down":

            try:
                replicas = docker_manager.list_replicas()

                if len(replicas) > settings["replicas"]["min"]:

                    replica = replicas[-1]
                    name = replica["name"]

                    docker_manager.stop_replica(name)
                    docker_manager.remove_replica(name)

                    replica_registry.remove(name)

                    last_scale_time = current_time

                    print(f"Scale DOWN successful: removed {name}")

                    send_event(
                       "SCALE_DOWN",
                       f"Removed replica: {name}",
                       {
                        "replica": name,
                        "replicas": len(replicas) - 1,
                       },
                    )

                else:
                    print("Scale DOWN skipped: minimum replica limit reached.")

            except ReplicaError as error:
                print(f"Scale DOWN failed: {error}")
                send_event(
                 "FAILURE",
                 f"Scale DOWN failed: {error}",
                {"operation": "scale_down"},
              )

        else:
            print("No scaling operation required.")

        # VERIFY: Check actual Docker containers.
        print("\n[VERIFY]")

        actual_replicas = docker_manager.list_replicas()

        current_replicas = len(actual_replicas)

        print(f"Actual running replicas: {current_replicas}")

        for replica in actual_replicas:
            print(f"  - {replica['name']}: {replica['status']}")

        print("\nCycle completed.")

        if stop_event is None:
            time.sleep(check_interval)
        else:
            stop_event.wait(check_interval)


if __name__ == "__main__":
    run_loop()