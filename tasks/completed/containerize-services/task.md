# Four Dockerfiles and the full compose stack, only Gateway and login published

| | |
|---|---|
| Reference | Step 3, task 3 of 10 |
| Source | [`docs/requirements/04-devsecops-pipeline.md`](../../../docs/requirements/04-devsecops-pipeline.md) |
| Target repo | secure-shop-platform |
| Target branch | `feat/containerize-services`, from `main` |
| Depends on | container-design, port-renumber |
| Related | #04 Phase 0; T40 (13 High) |
| Stage | done |
| Created | 2027-01-01 |

## Task

- One plain, unhardened `Dockerfile` per service. Step 4 hardens them.
- All four services in `docker/docker-compose.yml`, started in order with health checks.
- Only the Gateway and Keycloak's login port are published, on `127.0.0.1`. A separate debug compose file opens the rest, also on `127.0.0.1`, for Postman, IDE runs and the harness.
- CI builds each image, path-filtered.
- `e2e/` runs against the containers and proves that the other ports are closed (T40).
- `docs/development.md`: run the full stack in Docker. Check Keycloak's memory (ADR-0001 trigger).

Health checks must not use `curl` with `keycloak.localhost`: it connects to its own container (ADR-0017).

From the ADR-0018 review (7.5/10, accepted with an override), to handle here:

- `docker compose up` without `--build` keeps using an old image. Document the right command.
- `docker/.env` has to exist before the first start. `python3 e2e/run.py setup` creates it.
- CI tests one jar and the image build compiles another. The full-stack check has to run against the real images.
- CI runners start without Docker's layer cache. Measure the build time first.
- Copy `pom.xml` and download the dependencies before copying `src`, so later builds reuse that layer.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2027-01-01 | created | Part of the step 3 breakdown |
| analysis | 2027-01-01 | approved | Built and ran the whole stack in a throwaway clone |
| plan | 2027-01-01 | approved | |
| patch | 2027-01-01 | approved | Full-stack check 160 passed, BUG-001 known. Found BUG-002. Chrome login works |
| close | 2027-01-01 | approved | Merge approved by Fahim |
| drill | | optional | Not run yet |
