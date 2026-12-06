# Mini Container Orchestrator

A small Kubernetes-inspired system: a controller watches load and container health, starts or
stops worker replicas, replaces failed ones, and a gateway routes traffic only to healthy replicas.
Loop: **observe -> decide -> act -> verify**.

## Quick start
```bash
bash scripts/start.sh      # builds the worker image, starts all services
bash scripts/cleanup.sh    # removes everything
```
Needs Docker Desktop (Mac, Windows, Linux). On Windows use Git Bash or WSL. See docs/deployment.md.

## Who owns what
| Folder / file | Owner |
|---|---|
| Dockerfiles, docker-compose.yml, scripts/, config/settings.yaml, .github/, docs/deployment.md, docs/scaling_policy.md | You (DevOps) |
| controller/ | Antar |
| worker/, docker_manager/ | Member 2 |
| gateway/ | Member 3 |
| events/, dashboard/, README.md | Member 4 |
| tests/ | Member 5 |

## Working rules
- Branch per person: `git checkout -b name/part` (for example `antar/controller`). Never push straight to main.
- Open a pull request; CI must be green before merging.
- Do not change docs/interfaces.md without telling everyone.
- Files marked STARTER are placeholders: the owner replaces them.
