# Scaling policy (owner: DevOps / You) - fill this in on Day 1

Antar's code must match this page.

## Inputs the controller observes
- requests per second (from gateway /metrics)
- average latency (from gateway /metrics)
- CPU percent per worker (from DockerManager)
- health of each worker (/health)

## Rules
1. Scale up when ... (see config/settings.yaml scale_up)
2. Scale down when ... for at least the cooldown
3. Never go below min or above max replicas
4. Replace a replica after N consecutive health failures

## State diagram
(draw: Stable -> ScalingUp -> Stable -> ScalingDown, and Healthy -> Suspect -> Unhealthy -> Replaced)

## Why a cooldown?
(explain flapping in your own words)
