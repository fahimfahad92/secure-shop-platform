# Analysis — Services in containers

## Summary

The design from ADR-0017, ADR-0018 and `system.md` works. I built all four images and ran the full stack in a throwaway clone: it starts in 15 seconds, login works, only the Gateway and Keycloak can be opened, and the Gateway can't reach Postgres. Two things change compared with the drafts: the Maven downloads need a shared cache, and the full-stack check has to run in two stages, because it calls services directly on ports that are now closed.

## Current behaviour

- `docker/docker-compose.yml` runs Postgres and Keycloak. The services run on the host from Maven or the IDE.
- Postgres is published on all interfaces, and the services listen on all interfaces (T40, T32).
- `e2e/stack.py` starts the services as Java processes from jars. It stops one by process id (`product_outage`) and reads their log files (`logs`).
- `e2e/scenarios.py` calls Order, Product and User directly in `fail_closed` and `service_tokens`.
- No service has Actuator, so there is no health endpoint.
- CI (`build-service.yml`): three actions named by tag, no `permissions` block.

## What I ran

2027-01-01, throwaway clone, Docker with 11.6 GiB.

**Build time, all four images in parallel**

| Dockerfile | First build | After a source change | After a `pom.xml` change |
|---|---|---|---|
| Separate `dependency:go-offline` step, as the ADR-0018 review suggested | 360 s | not measured | not measured |
| Shared Maven cache (`RUN --mount=type=cache`) | 59 s | 3 s | 3 s |

`go-offline` downloads every plugin four times, also those the image build never uses. The cache is shared by the four builds and survives a `pom.xml` change. One run each, so network speed plays a part.

**Running stack**

| Check | Result |
|---|---|
| `up --wait` until all six are healthy | 15 s |
| Open on `127.0.0.1` | `8080`, `9090` only |
| Open on the network address | Nothing |
| Gateway → Order, Product, User | Reachable |
| Gateway → Postgres | Not reachable |
| Browser flow by script: login, relay, logout at Keycloak | Works |
| Dev login | `404`, off by default |
| Final image | No source, Maven, compiler or secret; runs as root (T45, step 4) |
| Image size | 549 to 590 MB |
| Memory, all six | About 2.2 GiB; Keycloak about 600 MiB. ADR-0001's trigger doesn't fire |

## Health checks

| Container | Check |
|---|---|
| Postgres | `pg_isready` over TCP. Over the socket it also answers during the first-start setup, before the real server is up |
| Keycloak | Its own readiness endpoint on port `9000`, inside the container only. The image has no `curl`, so the check uses `bash` |
| Services | `curl` to their own port on `localhost`; any HTTP answer counts, also `401` |

The service check only proves that the application is up, not that its database works. Real health endpoints come with Actuator in step 4. `curl` is fine here because it calls `localhost`, not `keycloak.localhost`.

Start order: the three services wait for Postgres, the Gateway waits for Keycloak. Nothing waits for another service.

## Blast radius

- **Daily work changes.** Postgres is no longer open by default. Running a service from the IDE needs the debug file:
  `docker compose -f docker/docker-compose.yml -f docker/docker-compose.debug.yml up -d postgres keycloak`
- **Postman's direct folders and the curl files** need the debug file. The Gateway folder needs it too, for dev login.
- **`docker compose up` now builds and starts everything.** After a code change it needs `--build`, or the old image runs.
- **T40** can move to `Verified`, **T32** and **T42** lose their network path, **T46** and **T47** get their step 3 controls.
- On Linux, programs on the same computer can still reach a container by its internal address. T40 is about the network, so that is acceptable.

## Options

### Full-stack check

| Option | Pros | Cons |
|---|---|---|
| **Two stages: first the default stack (ports closed, dev login off, real login), then the debug file on top for all other scenarios** | Proves T40 on the real setup; existing scenarios stay | Some containers start twice, probably 15 to 20 s more |
| Only the debug stack, and read the default file to check its ports | Faster | Checks a file, not a running system |
| Run the checks inside the container network | No open ports needed | The client has to run in a container; harder to debug |

### Maven downloads

| Option | Pros | Cons |
|---|---|---|
| **Shared cache mount** | 59 s and 3 s | Maven doesn't promise that parallel builds can share a repository folder. It worked here; `sharing=locked` is the fallback, slower |
| `go-offline` layer | Classic, no shared state | 360 s, and again after every `pom.xml` change |

### Images in CI

| Option | Pros | Cons |
|---|---|---|
| **Build the image in a second job of the same workflow** | Path filters stay; runs next to the tests; `image-scan` can use it | Downloads Maven packages again on every run. Time on a runner not measured |
| Full-stack check in CI as well | Would catch what unit tests can't, on every PR | More work and run time; not in this task's scope |

## Recommendation

The first option in each table. ADR-0018 is still `Proposed`, so its line about the cached dependency layer is corrected to the shared cache.

## Decisions (all approved by Fahim 2027-01-01)

1. The full-stack check runs in two stages.
2. The shared Maven cache replaces the separate dependency step.
3. Local work with the IDE or Postman uses the debug file, because the default setup closes those ports.
4. The full-stack check stays out of CI in this task. Adding it becomes its own small task in step 3, before `step-3-close`.

Also approved: measure the image build in CI and cache only if it is slow; image size and jar layers go into the step 4 requirements.

## ADR needed?

No new one. ADR-0017 and ADR-0018 cover it; both get the results under Verification.
