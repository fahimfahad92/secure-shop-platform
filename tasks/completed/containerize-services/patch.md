# Patch — Services in containers

## What changed

| File | Change |
|---|---|
| `backend/*/Dockerfile`, `.dockerignore` | One image per service, shared Maven cache, only the needed files go in |
| `docker/docker-compose.yml` | All six containers, two networks, health checks; only `8080` and `9090` published |
| `docker/docker-compose.debug.yml` | Internal ports on `127.0.0.1`, dev login |
| `.github/workflows/` | Image job, pinned actions, read-only token |
| `e2e/` | Runs against containers in two setups; new scenario `closed_ports`; no Java needed |
| Docs, ADR-0017, ADR-0018, threat model | Today's setup and results; T40 `Verified` |
| `.review/issues/BUG-002-*.md` | Found by the first run in containers |

## Tests

- New check against the old compose file: fails, no service containers.
- `python3 e2e/run.py`: 160 passed, 0 failed, BUG-001 known.
- `closed_ports` fails when the Gateway is published on all interfaces, and when Postgres is published and joins `app`.
- Clean clone with a space in its path: `setup`, `up`, debug file, infrastructure only.

Not tested: Windows, Linux, the curl files and the Postman collection against the containers. The image job runs for the first time with the PR.

## Proposed patch review

Approved 2027-01-01. Fahim asked about Liberica; Temurin stays until step 4 compares base images.

## Deviations from the plan

- `pull_policy: build`, so `up` always rebuilds and `--build` isn't needed.
- `new_order` in `e2e/scenarios.py` reads the order back, because of BUG-002.
- `down` in `e2e/` works by project name, so that it also cleans up after a broken compose file.
