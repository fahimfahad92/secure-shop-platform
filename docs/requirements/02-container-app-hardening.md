# 02 — Container & Application Hardening — Requirements

## Goals

Apply a container and application hardening checklist to all four services (Gateway, User, Product, Order) — hands-on, on real Dockerfiles and real configs, not just notes.

**Relationship to #04 (DevSecOps Pipeline):** per the [build sequence](../roadmap.md#build-sequence), #04 runs *before* this idea and will have already surfaced real findings against v1's unhardened state (Trivy image CVEs, SCA dependency issues, missing non-root user, etc.). This idea's job is to **fix what #04 flagged** plus apply the broader hardening checklist a scanner alone won't catch (non-root user, read-only filesystem, Actuator lockdown, security headers, JVM flags). Division of labor: #04 owns the CI wiring that *finds* problems; #02 owns the Dockerfile/config changes that *fix* them. Don't re-wire CI here — that's already done.

**Sequence:** step 4, after #05 (step 1), the review findings (step 2) and #04 (step 3). #04 Phase 0 creates the plain Dockerfiles and compose entries this step hardens.

**Re-planned 2026-12-26:**

- **Security tests come first (Phase 0).** Eight review findings moved here from step 7, because this step changes the realm, the secrets and the Gateway config that those tests protect.
- **Database access is fixed here (Phase 0b),** not in step 2: findings #5 and #6 moved on 2026-11-29.
- **TLS moved to step 9.** [ADR-0014](../adr/0014-accept-no-tls-local-rnd.md) accepts running without it while the project stays on one machine.

## Scope

All four services get the same treatment — this isn't a new build, it's a pass over existing Dockerfiles/configs:

- `backend/gateway`, `backend/user-service`, `backend/product-service`, `backend/order-service`

## Phased Build Plan

### Phase 0 — Security Tests Before Changes (added 2026-12-26)

Write these before any hardening change, so they catch what the hardening breaks. One file per finding in [`.review/best-practice-findings/`](../../.review/best-practice-findings/README.md):

- **Gateway:** session id changes at login (#15, T2); dev-login guard and startup failure (#23)
- **Services:** `PUT /products/{id}` without `admin` (#16, T9); token from the wrong issuer (#17); route manifest and cross-user ownership (#20); repositories narrowed so unscoped methods don't exist (#21)
- **Realm:** the settings the ADRs rely on, checked by a test (#24); `admin-cli` direct access grants off (#26, with T26 in Phase 7)

### Phase 0b — Database Least Privilege (moved from step 2)

- One Postgres role per service with rights only on its own schema, credentials from the environment (#6, T31, T32)
- `show-sql` off in the base config (#5)
- ADR: schema per service with roles vs database per service; which rights each role gets (DML only, separate Flyway owner role or not). Extends or supersedes [ADR-0008](../adr/0008-schema-per-service-on-one-postgres.md)

### Phase 1 — Dockerfile Hardening

For each of the four services:
- Multi-stage build: JDK in a builder stage (done in step 3), JRE-only in the runtime stage. Compare Temurin Alpine, Liberica slim and distroless on size, scan findings and the full-stack check, which has to pass because of the Keycloak name ([ADR-0017](../adr/0017-one-keycloak-address-for-browser-and-containers.md)). CI tests on the same Java vendor
- Record the image size before and after (step 3: 549 to 590 MB). Split the jar into layers, so a code change replaces only a small part
- Non-root user (`appuser:appgroup`, UID/GID 1001) — never run as root
- `HEALTHCHECK` against `/actuator/health` (or orchestrator probes if the base image has no shell). Step 3's health checks use `curl`, which a small image may not have
- JVM flags baked into `ENTRYPOINT`: `-XX:+UseContainerSupport`, `-XX:MaxRAMPercentage=75.0`, `-Djava.security.egd=file:/dev/./urandom`, JNDI/Log4Shell mitigations, TLS renegotiation rejection

### Phase 2 — Actuator Lockdown

For each of the four services:
- Actuator on a separate port (`8090`), bound to loopback only (was `8081`, which is Order Service's port since 2027-01-01)
- `management.endpoints.web.exposure.include` explicitly lists `health,info,metrics,prometheus` — never `*`
- `show-details: when-authorized` on the health endpoint — no DB/disk details leaked to unauthenticated callers
- A dedicated `SecurityFilterChain` for the management port: health probe unauthenticated (orchestrator needs it), everything else requires a monitoring role

### Phase 3 — Security Response Headers (Gateway-focused)

The Gateway is the single public origin — full header set belongs there: HSTS, CSP (`default-src 'self'`, no wildcard), `X-Frame-Options: deny`, `X-Content-Type-Options`, Referrer-Policy, Permissions-Policy. User/Product/Order Service can carry the same defensively but aren't public-facing, so this is lower priority for them.

### Phase 4 — Runtime Hardening (docker-compose)

For each of the four services' compose entries:
- `security_opt: no-new-privileges:true`
- `read_only: true` root filesystem, with a `tmpfs` mount for `/tmp` (`noexec,nosuid`)
- `cap_drop: ALL`
- `user: "1001:1001"`

### Phase 5 — Secrets Out of the Image

Audit `docker-compose.yml` for anything baked into an image layer or a plain env var that shouldn't be (Keycloak client secrets, DB password, Gateway session-signing key). Move to Docker secrets (`secrets:` block, `_FILE` env var convention) or a gitignored `.env` — never in a Dockerfile `ENV` line, never committed.

### Phase 6 — Spring Boot Hardening Checklist (stretch)

- `server.error.include-stacktrace: never` and friends — no stack traces in error responses (should already be handled by `@RestControllerAdvice` from earlier phases, this is a verification pass)
- Empty `server-header` — don't reveal Tomcat version
- H2 console disabled (not used here, but verify it's off if ever added for local testing)

### Phase 7 — Keycloak Realm & Infrastructure Defaults (added 2026-10-10 from the threat model)

The threat model's highest risks are defaults, not code. Required, not stretch: these close four of the twelve High threats.

- **Default credentials off the network** (T27, T32, T42 — DREAD 15): Keycloak bootstrap admin and Postgres superuser credentials come from `docker/.env`, never hardcoded in `docker-compose.yml`; Postgres and Keycloak's admin port not published, or bound to `127.0.0.1` only
- **Brute-force protection and password policy** (T25 — 15): realm `bruteForceProtected: true` with sensible lockout, a password policy matching `RegisterRequest` (length 8+ at minimum), checked by logging in with a wrong password N times
- **Password-grant client out of non-dev imports** (T26 — 12): `secure-shop-test-client` exists only in a dev realm overlay, or direct access grants off by default; the Gateway's dev profile documents how to turn it on
- **Keycloak events on** (T28): login and admin events enabled with a retention period
- **Realm default client scopes** (T17): remove `orders:read`/`orders:write` from the realm defaults; assign them only to the clients that need them
- **Dev-login startup guard** (T7): the Gateway refuses to start with `secure-shop.dev-login.enabled=true` unless the `dev` profile is active
- **Stolen admin-client secret** (T23): settle the open question (can `manage-users` grant `admin`?); if yes, restrict the service account further (fine-grained permissions) or accept it in an ADR

### Phase 8 — TLS (moved to step 9, 2026-12-26)

Accepted as a risk for local use in [ADR-0014](../adr/0014-accept-no-tls-local-rnd.md) (T1, T37, T39 and the reply-integrity half of T38). Its revisit trigger is any deployment outside a developer laptop, which is [step 9](../roadmap.md#step-9-aws-deployment). What it has to cover then:

- TLS on the Gateway's public listener; session cookie gets `Secure`; HSTS from Phase 3 now means something
- TLS (or an equivalent private, encrypted network) between Gateway, services and Keycloak, so JWKS (T39) and the internal Order → Product call (T38) aren't plain HTTP
- Local certificates: `mkcert` or a self-signed CA, documented in `docs/development.md`; Keycloak `sslRequired` revisited

## ADRs

Per the [ADR convention](../adr/README.md#when-to-write-one), in `docs/adr/`:

| Phase | ADR | Category |
|---|---|---|
| 1 | Runtime base image: distroless vs Liberica JRE slim/musl vs Temurin JRE; consequence for healthchecks (no shell in distroless) and debugging | security |
| 2 | Actuator on a separate management port bound to loopback, explicit endpoint allowlist, monitoring role | security |
| 3 | Gateway security headers, especially the CSP policy (and what it must allow once the Next.js frontend exists in step 6) | security |
| 5 | Secrets delivery: Docker secrets with the `_FILE` convention vs gitignored `.env`; what moves to a real secret store later | security |
| 7 | Keycloak realm baseline: brute-force/lockout values, password policy, events retention, dev-only clients as an overlay | security |
| 0b | Per-service Postgres roles: schema plus roles vs database per service; rights per role; Flyway owner role or not | security |

If a hardening change alters an earlier decision (e.g. step 2's DB role rights), write a new ADR that supersedes it rather than editing the old one.

## Definition of Done

- ADRs: every row above is written (Accepted), or struck with a one-line reason
- Threat model updated (see [Threat Model Convention](../threat-model/README.md#maintaining-the-model)): this step's threats `Mitigated`/`Verified` or moved with a reason, new elements/flows/threats added, changelog entry written

- All four services: multi-stage, non-root Dockerfiles
- Actuator locked down on all four (loopback-only, explicit endpoint allowlist)
- Gateway carries full security headers
- docker-compose runtime hardening (`cap_drop: ALL`, `read_only`, `no-new-privileges`) applied to all four
- No secrets baked into any image or committed in plain text
- #04's pipeline (already wired) shows CRITICAL/HIGH findings drop to zero, or each remaining one has a documented, dated suppression
- Phase 0 and 0b done: findings #5, #6, #15, #16, #17, #20, #21, #23, #24, #26 closed; T2 and T9 `Verified`; T31 and T32 at least `Mitigated`
- Serious findings from step 3's scans and security review are fixed, each with a test
- Phase 7 done: threats T25, T26, T27, T42 and T43 at least `Mitigated` in the threat model's risk register, with residual DREAD

## References

- [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html)
