# Plan — Services in containers

Build what ADR-0017, ADR-0018 and `system.md` describe. Branch: `feat/containerize-services`.

## Steps

1. **Check first:** change `e2e/` to run against containers and see it fail, because there are no images yet.
   - Stage 1, default stack: new scenario `closed_ports` (only `8080` and `9090` open, on `127.0.0.1` only; dev login answers `404`; the Gateway can't reach Postgres), then `browser_login`.
   - Stage 2, with the debug file on top: all other scenarios, unchanged.
   - Starting, stopping and logs go through `docker compose` instead of Java processes. Java is no longer needed for the check.
2. **Dockerfiles:** one per service, multi-stage, with the shared Maven cache. Default root user (step 4).
3. **`.dockerignore`** per service: everything is excluded except `.mvn`, `mvnw`, `pom.xml` and `src` (T47).
4. **`docker/docker-compose.yml`:** the four services, networks `app` and `data`, health checks and start order as in the analysis. Postgres loses its published port. Each container gets only the secrets it needs.
5. **`docker/docker-compose.debug.yml`:** publishes Postgres, Order, Product and User on `127.0.0.1`, and runs the Gateway with the `dev` profile.
6. **CI, `build-service.yml`:**
   - A second job builds the image, next to the tests. Nothing is pushed anywhere.
   - Actions pinned to commit hashes, with the version as a comment (T46).
   - `permissions: contents: read` in every workflow (T46).
   - Measure the image build. Add caching only if it takes over 3 minutes.
7. **ADRs:** results under Verification in 0017 and 0018. In 0018, the cached dependency layer becomes the shared cache. Scores stay.
8. **Threat model:** T40 `Verified` with `closed_ports`; T32 and T42 lose their network path but stay open until step 4; T46 and T47 get their controls; `system.md` changes from "planned" to "today"; changelog entry.
9. **Docs:** `development.md` (run everything in Docker, `--build` after a code change, IDE and Postman with the debug file), README, `e2e/README.md`, `keycloak-setup.md` where it starts the stack.
10. **Step 4 requirements (#02, Phase 1):** record image size before and after; split the jar into layers; health checks have to work without `curl` if the new base image has none.
11. **Follow-up task:** `tasks/full-stack-check-in-ci/`, before `step-3-close`.

## How we know it works

- The full-stack check passes in both stages, BUG-001 the only known issue.
- `closed_ports` fails when a port is opened on purpose.
- The four service test suites still pass.
- All four images build in CI.
- Images contain no secret, source code or Maven.
- The stack starts from a fresh clone with Docker and Python only.
- You log in once in Chrome against the containers.

## Review and commits

- Code and config as `patch-proposed.diff`, tried in a clone first. Docs directly in the files, with a reading list.
- Commits: images and compose; full-stack check; CI; docs, ADRs and threat model; task files. Then one PR.

## Risks and rollback

- **Old containers on another laptop:** the container names stay, so compose replaces them. Data folders are not touched.
- **Ports in use:** a service running in the IDE blocks the container with the same port. The docs name this.
- **Parallel Maven cache:** if a build ever breaks on it, set `sharing=locked`.
- Rollback: revert the PR. The data folders stay usable.

## Out of scope

- Non-root user, smaller base image, image digests, real health endpoints, new passwords: step 4.
- Image scanning: `image-scan`. Full-stack check in CI: its own task.
- BUG-001.
