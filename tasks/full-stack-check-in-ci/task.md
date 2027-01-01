# Run the full-stack check in CI

| | |
|---|---|
| Reference | Step 3, added 2027-01-01 during `containerize-services` |
| Source | User decision in [`containerize-services`](../completed/containerize-services/task.md) |
| Target repo | secure-shop-platform |
| Target branch | `ci/full-stack-check-in-ci`, from `main` |
| Depends on | containerize-services; before `step-3-close` |
| Related | T40; ADR-0017 (check after a Java or base image change) |
| Stage | not started |
| Created | 2027-01-01 |

## Task

`python3 e2e/run.py` runs on a PR that touches `backend/`, `docker/` or `e2e/`. Today it runs by hand only, so `closed_ports` (T40) and the ADR-0017 rule depend on someone remembering it.

Open points: run time on a runner, whether `keycloak.localhost` resolves there, and keeping the service logs as an artifact when it fails.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2027-01-01 | created | |
