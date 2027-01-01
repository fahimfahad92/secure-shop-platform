# 04 — DevSecOps Pipeline for a Spring Boot Service — Requirements

## Goals

Wire a real "shift left" security pipeline around `secure-shop-platform`, hands-on: four controls (SAST, SCA, container image scanning, DAST) plus secret scanning and supply-chain checks.

**Relationship to #02 (Container Hardening) and #05 (Threat Modeling):** per the [build sequence](../roadmap.md#build-sequence) (revised 2026-10-10), this is step 3: after #05 (step 1) and the review findings (step 2), *before* #02, against v1's still-unhardened state. The review findings that later steps build on are fixed first, so this pipeline's baseline shows what scanners find, not issues already on the list. That's deliberate — the pipeline should surface real findings (missing non-root user, exposed Actuator, dependency CVEs) rather than confirming a clean slate. **This idea's job is to wire the pipeline and observe/document its findings — not to fix them.** Fixing what it finds is #02's job. #05's threat-model output (a prioritized risk list) can inform which findings matter most here, but this idea doesn't depend on #05 being finished first, just benefits from it.

## Scope

All four `secure-shop-platform` services, plus the repo overall for secret scanning:

- `backend/gateway`, `backend/user-service`, `backend/product-service`, `backend/order-service`
- Path-filtered CI per service, matching the monorepo CI decision already made for this repo — a change under `backend/order-service/**` shouldn't re-scan the other three

## Phased Build Plan

### Phase 0 — Containerize the Services (added 2026-10-10)

Today `docker/docker-compose.yml` runs only Postgres and Keycloak; the four services run from the IDE or `./mvnw spring-boot:run`, and none has a Dockerfile. Phase 4 (image scan), Phase 5 (DAST against the stack) and all of #02's Dockerfile/compose hardening assume containers exist, so this comes first.

- One `Dockerfile` per service under `backend/<service>/`. Plain and **unhardened on purpose**: simple multi-stage ([ADR-0018](../adr/0018-multi-stage-dockerfile-per-service.md)), default (root) user, no runtime flags. #02 hardens them; Phase 4 needs real findings to report
- Add the four services to `docker/docker-compose.yml`, wired to Postgres and Keycloak by container hostname instead of `localhost` (issuer URI, datasource URLs, `*-service.base-url`), secrets from `docker/.env` as today
- **Publish only the Gateway and Keycloak** (threat T40, DREAD 13; decided 2027-01-01), both on `127.0.0.1`: `8080` and `9090`. Services and Postgres have no published ports, so nothing can call a service around the Gateway. Keycloak's admin console shares its port with the login page. A separate debug compose file publishes the rest on `127.0.0.1`
- Two networks: `app` (Gateway, services, Keycloak) and `data` (services, Postgres)
- Keycloak issuer gotcha: the token's `iss` must match what each service expects, whether the caller is the browser or a container. Everyone uses `http://keycloak.localhost:9090` ([ADR-0017](../adr/0017-one-keycloak-address-for-browser-and-containers.md))
- Startup order: services wait for Postgres and Keycloak (`depends_on` with `condition: service_healthy`)
- CI builds each image (path-filtered, same as the existing per-service workflows) so later phases have something to scan
- `docs/development.md` gets a "run the full stack in Docker" section. This also closes the open v1 done-criterion in #01 (README documents running the full compose stack with all four services)

Done when: `docker compose up` starts all six containers, a browser login through the Gateway works, and one public plus one private call succeed end to end.

### Phase 1 — Secret Scanning (fastest, runs first)

- Gitleaks + TruffleHog in CI, plus a pre-commit hook locally
- Catches the exact mistake this project is most exposed to: a Keycloak client secret or DB password accidentally committed in `application.yml` or `docker-compose.yml`

### Phase 2 — SAST

- Semgrep with `p/java`, `p/spring-boot`, `p/owasp-top-ten`, `p/secrets` rulesets, one job per service (path-filtered)
- SpotBugs + FindSecBugs in each service's Maven build

### Phase 3 — SCA

- OWASP Dependency-Check across all four Maven modules, `failBuildOnCVSS=7`
- Dependabot or Renovate configured for the repo (weekly PRs for vulnerable/outdated deps)

### Phase 4 — Container Image Scan

- Trivy against each of the four Dockerfiles/images once built in CI — `severity CRITICAL,HIGH`, SARIF uploaded
- This is the phase whose findings #02 (Container Hardening) is specifically going to fix — expect real hits here (root user, outdated base image) since #02 hasn't run yet

### Phase 4b — ADR and Threat Model Lint (small, added 2026-10-10)

A CI job (path filter `docs/adr/**`, `docs/threat-model/**`) that checks the ADR log against the [ADR convention](../adr/README.md#when-to-write-one) and the risk register against the [Threat Model Convention](../threat-model/README.md#maintaining-the-model). A short script (shell, or a small Java/Node script) is enough; no new tool needed.

Threat model checks:

- every `T…` in `stride/*.md` has exactly one row in `risk-register.md` and vice versa; IDs unique
- `Status` is one of `Open`, `In progress`, `Mitigated`, `Verified`, `Accepted`, `Obsolete`, or `Mitigated (v1)` / `Verified (v1)` (pre-existing controls: evidence is code or a test, no PR or score needed)
- every High (DREAD ≥ 12) has a "Fixed in" step or status `Accepted`
- `Mitigated` rows name a PR and a residual DREAD; `Verified` rows name a test (`Class.method`) that exists in the repo
- `Accepted` rows link an ADR that exists and states a review date
- `changelog.md` changed whenever `system.md`, `stride/` or the register changed (same PR)

ADR checks:

- every `docs/adr/NNNN-*.md` has a row in `docs/adr/README.md` and vice versa; numbers unique and sequential
- required header fields present (`Status`, `Date`, `Category`, `Impact`, `Deciders`, `Step`, `Drivers`); `Status` is one of `Proposed`, `Accepted`, `Superseded by NNNN`
- required sections present, including **One-minute answer** and **Review**
- `Supersedes` / `Superseded by` links point both ways
- every `Accepted` ADR has a review record whose last row is `ACCEPT` with a score ≥ the index's pass mark, or an `OVERRIDE` row plus the `Accepted with override` header; `Impact: high` ADRs also show `Defense: passed`

Fails the build on a violation, same as the other gates.

### Phase 4c — First Security Code Review (added 2026-12-26)

Scanners miss logic flaws such as broken ownership checks. Run `/spring-api-security-review` on all four services and record each result in [`.review/security-findings/`](../../.review/security-findings/README.md), linked to a threat ID. Like the scanners, this phase only finds; step 4 fixes the serious ones.

### Phase 5 — DAST (stretch)

- OWASP ZAP baseline scan against the whole docker-compose stack, hitting the Gateway's origin (the only thing actually exposed) — both the public product-browse path and an authenticated flow if a test user/token is scripted

### Phase 6 — Supply Chain (stretch)

- SBOM generation (CycloneDX) per service
- cosign signing of built images, verified at "deploy" (even just a local verify step, no real cluster needed yet)

## ADRs

Per the [ADR convention](../adr/README.md#when-to-write-one), in `docs/adr/`:

| Phase | ADR | Category |
|---|---|---|
| 0 | Keycloak hostname/issuer strategy when the browser reaches Keycloak as `localhost:8081` and containers as `keycloak:8080` (`KC_HOSTNAME`, backchannel options, or one hostname everywhere) | architecture |
| 0 | Image build approach: Dockerfile per service vs Buildpacks (`spring-boot:build-image`) vs Jib | architecture |
| 2–3 | Scanner choice: Semgrep vs CodeQL for SAST; OWASP Dependency-Check vs Trivy fs vs Snyk for SCA (incl. why the rejected ones) | security |
| 1–4 | Gate policy: what fails a build (secret found, CVSS ≥ 7, image CRITICAL/HIGH), how suppressions are recorded, who approves them, how long they last | security |
| 6 | Only if done: SBOM format and image signing (CycloneDX vs SPDX, cosign keyless vs key pair) | security |

## Definition of Done

- ADRs: every row above that applies is written (Accepted), or struck with a one-line reason
- Threat model updated (see [Threat Model Convention](../threat-model/README.md#maintaining-the-model)): this step's threats `Mitigated`/`Verified` or moved with a reason, new elements/flows/threats added, changelog entry written
- Phase 0: all four services run in docker-compose alongside Postgres and Keycloak, images built in CI
- Phase 4b: ADR and threat-model lint runs on changes under `docs/adr/` and `docs/threat-model/`, and passes on everything written so far (steps 1–3)
- GitHub Actions workflow(s) with path-filtered triggers per service, running secret-scan + SAST + SCA + image-scan on every relevant push/PR
- Findings visible (SARIF upload to GitHub Security tab, or a plain report artifact) — not just "pipeline passed/failed" with no detail
- A documented baseline: what the pipeline found against v1's unhardened state, to compare against once #02 lands
- Phase 4c: every service reviewed, results in `.review/security-findings/`, each with a threat ID and a step
- Phase 5 (DAST) and Phase 6 (supply chain) are stretch, not required for "done"

## References

- [02 — container and application hardening](02-container-app-hardening.md) — what step 4 fixes based on this pipeline's findings
- [OWASP DevSecOps Guideline](https://owasp.org/www-project-devsecops-guideline/)
