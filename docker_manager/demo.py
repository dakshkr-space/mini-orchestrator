"""Short script that proves DockerManager works against real Docker.

Needs: Docker running, `pip install docker`, and the worker image built:
    docker build -t worker:latest worker/
Run from the project root:
    python -m docker_manager.demo
"""

import time

from docker_manager import DockerManager


def main():
    m = DockerManager()

    print("Starting a replica...")
    info = m.start_replica()  # worker-1
    name = info["name"]
    print(info)

    time.sleep(3)  # give the app a moment to boot
    print("running?      ", m.is_running(name))
    print("inspect:      ", m.inspect_replica(name))
    print("cpu %:        ", m.get_cpu_percent(name))
    print("all replicas: ", m.list_replicas())

    print("Stopping...")
    m.stop_replica(name)
    print("running?      ", m.is_running(name))

    print("Removing...")
    m.remove_replica(name)
    print("all replicas: ", m.list_replicas(include_stopped=True))


if __name__ == "__main__":
    main()
