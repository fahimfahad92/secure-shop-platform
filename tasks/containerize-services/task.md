# Four Dockerfiles and the full compose stack, only Gateway and login published

| | |
|---|---|
| Reference | Step 3, task 3 of 10 |
| Source | [`docs/requirements/04-devsecops-pipeline.md`](../../docs/requirements/04-devsecops-pipeline.md) |
| Target repo | secure-shop-platform |
| Target branch | `feat/containerize-services`, from `main` |
| Depends on | container-design, port-renumber |
| Related | #04 Phase 0; T40 (13 High) |
| Stage | not started |
| Created | 2027-01-01 |

## Task

- One plain, unhardened `Dockerfile` per service. Step 4 hardens them.
- All four services in `docker/docker-compose.yml`, started in order with health checks.
- Only the Gateway and Keycloak's login port are published, on `127.0.0.1`. A separate debug compose file opens the rest, also on `127.0.0.1`, for Postman, IDE runs and the harness.
- CI builds each image, path-filtered.
- `e2e/` runs against the containers and proves that the other ports are closed (T40).
- `docs/development.md`: run the full stack in Docker. Check Keycloak's memory (ADR-0001 trigger).

Health checks must not use `curl` with `keycloak.localhost`: it connects to its own container (ADR-0017).

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2027-01-01 | created | Part of the step 3 breakdown |
