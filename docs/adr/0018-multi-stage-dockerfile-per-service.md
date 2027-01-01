# 0018. One multi-stage Dockerfile per service

| | |
|---|---|
| Status | Proposed. Override approved: 7.5/10, 2027-01-01, reason: Fahim chose to skip the round 1 revision; its required changes stay open as known gaps |
| Date | 2027-01-01 |
| Category | architecture |
| Impact | normal |
| Deciders | Fahim |
| Step | 3 (#04 Phase 0) |
| Drivers | #04 Phase 0 and Phase 4; #02 Phase 1; T45, T46, T47 |
| Supersedes | — |
| Superseded by | — |

## Context and problem statement

The four services have no container images. Step 3 needs images to run the full stack and to scan. Step 4 then hardens them: non-root user, smaller base image, health check, JVM flags.

How are the images built?

## Decision drivers

- A new laptop runs the stack with Docker alone
- The image always matches the source it was built from
- Each layer is visible, because hardening it is the point of step 4
- CI builds one service without touching the others

## Considered options

| Option | Pros | Cons |
|---|---|---|
| **Multi-stage Dockerfile per service: build with Maven on a JDK, run on a JRE** | Only Docker needed; image always built from current source; build tools stay out of the final image; every line is ours to harden | CI compiles twice, once for the tests and once for the image; four almost identical files |
| Dockerfile that copies a jar built outside | Smallest file; no second compile | Needs Java and a Maven build first; a stale jar goes into the image without a warning |
| Buildpacks (`spring-boot:build-image`) | No Dockerfile; non-root by default; rebases onto patched base images | Hides what step 4 is meant to teach; large builder image; `docker compose build` can't use it |
| Jib | Fast, no Docker daemon, good layers | One more Maven plugin in four builds; hides the layers; `docker compose build` can't use it |

## Decision outcome

**Chosen: one multi-stage `Dockerfile` in each `backend/<service>/`.**

- Build stage: JDK 21 and the service's own Maven wrapper. Tests are skipped here, because CI runs them in their own job and they need Docker (Testcontainers)
- Runtime stage: a JRE 21 image and the jar, nothing else
- Both stages use Eclipse Temurin for now, because CI runs the tests on it too. Step 4 compares it with smaller images (Temurin Alpine, Liberica slim, distroless)
- The four builds share one Maven download cache (`RUN --mount=type=cache`)
- Compose rebuilds on every `up` (`pull_policy: build`), so an old image doesn't run by accident
- **Unhardened on purpose until step 4:** default root user, no runtime flags. The image scan needs a real starting point (#04)
- A `.dockerignore` per service that lets in only what the build needs (T47)
- No secret is a build argument or an `ENV` line. Secrets arrive when the container starts

## One-minute answer

Each service has its own Dockerfile that compiles the code in one stage and runs it on a JRE in the next, so a new laptop needs only Docker and the image always matches the source. Buildpacks would give us a hardened image for free, but hardening it ourselves is what the next step is about. The cost is that CI compiles each service twice and we keep four similar files in step.

## Consequences

### Positive

- `docker compose up` is the whole setup, once `docker/.env` exists
- The compiler, Maven and the source stay out of the final image

### Negative (residual risk)

- **Runs as root** until step 4 (T45, 10 Medium)
- **Base images are named by tag**, so their content can change between builds (T46, 11 Medium). Digests come in step 4
- **The first build is slow**, because Maven downloads every dependency. Later builds use the shared cache, also after a `pom.xml` change. Maven doesn't promise that parallel builds can share its folder; if that ever breaks a build, set `sharing=locked`
- **Four files can drift apart.** Accepted: shared code is finding #13, step 7

## Verification

Checked on 2027-01-01 (`containerize-services`):

- All four images build from a clean clone with Docker alone; `docker/.env` has to exist to start them
- The full-stack check passes against the containers
- No source code, Maven or `.env` in the final images; no secret in the Gateway image's history
- All four built at once: 360 s with a separate `dependency:go-offline` step, 59 s with the shared cache. One run each

## Migration path

Moving to Buildpacks or Jib later means deleting the Dockerfiles and changing the CI build step. The services don't change.

## Revisit trigger

- Build time in CI becomes a problem
- Keeping the four files in step costs more than it teaches, after step 4

## Review record

| Round | Date | Reviewer | Score | Verdict |
|---|---|---|---|---|
| 1 | 2027-01-01 | architecture-kata-reviewer | 7.5/10 | REVISE |
| — | 2027-01-01 | Fahim (approver) | 7.5/10 | OVERRIDE. Round 1 score stands. Known gaps: no reasons for rejecting the alternatives, shared Dockerfile not considered, tested jar is not the shipped jar, stale image without `--build`, `docker/.env` not mentioned, wrong reference to finding #13 |
