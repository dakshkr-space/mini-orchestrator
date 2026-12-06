# Deployment guide (owner: You)

## Prerequisites
- Git, Docker Desktop (Windows: also Git Bash or WSL), VS Code

## Start / stop / clean
- Start: `bash scripts/start.sh`
- Stop: `bash scripts/stop.sh`
- Remove everything: `bash scripts/cleanup.sh`

## Check it works
- http://localhost:8080/health, :9000/health, :8003/health, :8501

## Reading logs
- `docker logs -f controller`

## Security note
The controller mounts /var/run/docker.sock so it can create workers. Whoever controls the
controller controls Docker on the host. Fine for a learning project, not for production.

## Common problems
(add as you hit them)
