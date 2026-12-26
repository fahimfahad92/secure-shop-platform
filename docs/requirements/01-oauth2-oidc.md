# 01 — OAuth2 & OIDC — Requirements

## Goals

**Primary:** internalize OAuth2/OIDC flows hands-on — Authorization Code + PKCE, token validation, refresh rotation, logout, and public-vs-private endpoint design — building on my OAuth2/OIDC study notes. Client Credentials (M2M) is intentionally out of scope here — see [03 — service-to-service security](03-service-to-service-security.md), which covers that grant type in depth.

**Secondary:** this becomes the Spring Boot 3.5 → 4 upgrade practice ground later — the backend services are your own Spring Boot code, so there's something real to migrate. Keycloak stays external and isn't part of that upgrade.

**Future (not in scope now):** a Payment Service is planned down the line, called via M2M (`client_credentials`) — likely from Order Service once an order is placed. Product Service's existence here is partly to set that up: Order Service already calls another internal service (Product Service) to place an order, so when Payment Service arrives, that call site is a natural place to retrofit the M2M pattern properly (client_credentials, scoped token) instead of bolting it on cold. Not building any of this now — just noting why the shape below leaves room for it.

## Architecture (decided)

```
Browser (Next.js)
      │  only ever talks to the Gateway's origin — never sees Keycloak,
      │  User/Product/Order Service directly, and never sees a raw JWT
      ▼
┌──────────────────────┐
│      API Gateway       │  session cookie (HttpOnly) ↔ Keycloak token translation (BFF)
│     (Spring Boot)      │  first-line JWT validation + routing
│  public routes pass    │  private routes require a valid session
│  through unauthenticated│
└──┬──────────┬──────────┬┘
   │          │           │
   ▼          ▼           ▼
┌────────┐ ┌─────────┐ ┌────────┐        ┌───────────┐
│  User   │ │ Product │ │ Order  │◄───────│  Keycloak  │  owns password, tokens, sessions
│ Service │ │ Service │ │Service │        │  (real AS) │  — the only thing that ever sees
└────────┘ └────┬────┘ └───┬────┘        └───────────┘    a credential
                 │          │
                 └──────────┘
         Order Service calls Product Service directly
         (trusted internal call for v1 — see Phase 2)
```

- **Keycloak** — the only place that ever touches a password, issues/refreshes tokens, or manages sessions. Non-negotiable: no self-rolled auth server.
- **User Service** — profile data only: username, address, etc. On registration, it orchestrates two things itself (Gateway stays dumb): (1) calls Keycloak's Admin API to create the credential-holding user, (2) creates the local profile row keyed by the Keycloak user id (`sub`) it gets back. If (2) fails, it deletes the Keycloak user it just created — see its phase for the full compensation behavior.
- **Product Service** — product catalog. `GET` (list/detail) is **public** — no auth required, anyone can browse. Create/update/delete require an authenticated request with an admin role/scope. This is the project's first genuinely public endpoint, alongside everything else being private — the contrast is the point (see Phase 2 and the Gateway phase).
- **Order Service** — order CRUD, every query/mutation scoped to `owner_id = jwt.sub` — never a client-supplied user id (this is the BOLA lesson from the `spring-api-security-review` checklist, free to demonstrate once orders are user-scoped). Placing an order references a `product_id`; Order Service calls Product Service directly to validate the product exists and snapshot its price at order time.
- **API Gateway** — the single origin the frontend calls. This is what satisfies "frontend doesn't know who's managing what": browser JS only ever sees the Gateway's routes and an opaque `HttpOnly` session cookie, never a Keycloak URL and never a raw access/refresh token. Gateway does first-line JWT validation (signature/expiry/issuer, cheap, cached JWKS) **only on routes that require it** — Product Service's public `GET`s pass through unauthenticated, everything else requires a valid session. User/Product/Order Service **still validate independently** where auth applies (zero trust).
- **Next.js frontend** — calls only the Gateway. Login/logout/refresh are Gateway endpoints that set/clear the session cookie; the browser never handles a token directly (the BFF pattern for SPAs). Product browsing works logged-out; placing an order prompts login.

## Stack (decided)

| Decision | Choice | Why |
|---|---|---|
| Language | Java 21 | matches current repo baseline |
| Framework | Spring Boot 3.5.x (all backend services) | stated requirement; upgrade-to-4 target for later |
| Frontend | Next.js | stated requirement; talks only to the Gateway |
| Domain | Product catalog (public browse) + user-scoped Orders (private) | Orders give a natural `orders:read`/`orders:write` scope pair; Product Service added to exercise public vs private access through the same Gateway |
| Build tool | Maven | confirmed |
| Database | One PostgreSQL instance, separate schema per service (`user_schema`, `product_schema`, `order_schema`) | confirmed — easier to visualize together in DBeaver than juggling multiple instances/connections |
| Authorization Server | Keycloak only — no self-rolled AS | confirmed, non-negotiable |
| Repo | One GitHub repo, internal monorepo | `/frontend` (Next.js), `/backend/gateway`, `/backend/user-service`, `/backend/product-service`, `/backend/order-service` |

## Phased Build Plan

Each phase is a milestone. Backend-first through the Gateway phase (matches "basic CRUD API first, build around it"); Gateway and frontend come in once there's something real to front.

### Phase 0 — Bootstrap (no auth yet)

- Order Service: Spring Boot 3.5, Java 21, Maven, CRUD REST API for `Order`
- PostgreSQL via docker-compose
- No security — the "before" baseline every later phase secures

### Phase 1 — Order Service becomes a Resource Server (AS = Keycloak)

- Add Keycloak to docker-compose
- Order Service validates JWTs against Keycloak's JWKS, requires `orders:read`/`orders:write` scopes
- Tokens obtained manually (Keycloak admin console / test realm) for now — no User Service yet
- Verify 401/403 behavior with curl/Postman

### Phase 2 — Product Service (public catalog)

- Spring Boot service: CRUD for `Product` (name, price, description, stock, etc.)
- `GET /products` and `GET /products/{id}` require **no authentication at all** — the deliberate public case
- `POST`/`PUT`/`DELETE` require an admin role/scope (still validated independently by Product Service, not just trusted from the Gateway)
- Order Service calls Product Service directly when placing an order (plain internal HTTP call for v1 — trusted network, no auth between them yet). This call site is the flagged future M2M retrofit point (see Goals — Future)

### Phase 3 — User Service (profile + registration orchestration)

- Spring Boot service: CRUD for profile data (username, address, etc.), keyed by Keycloak `sub`
- `/register` endpoint: calls Keycloak Admin API to create the credential-holding user, then creates the local profile row with the returned `sub`
- **Registration consistency (confirmed):** if the local profile write fails after the Keycloak user was already created, User Service compensates by deleting the Keycloak user it just created (via Admin API) — otherwise that email/username is stuck in Keycloak and the user gets a confusing "already exists" error on their next registration attempt. If the compensating delete itself fails (e.g. Keycloak unreachable), log it loudly as an orphaned Keycloak user needing manual cleanup — this residual edge case is what the Outbox stretch phase exists to close properly, but simple synchronous compensation is the v1 behavior.
- Order Service now checks ownership via `sub` on every request

### Phase 4 — API Gateway (BFF)

> **Status:** done 2026-10-04, merged as PR #5. Open follow-ups moved to step 6b, see "Carried over from Phase 4" there.

> Detailed design (2026-10-03): [01-phase-4-gateway-design.md](01-phase-4-gateway-design.md). It makes `/users/register` public at the Gateway, adds CSRF, and replaces the `/auth/**` and "first-line JWT validation" bullets below, which don't fit a BFF.

- Single entry point for all client traffic: routes `/auth/**` → Keycloak token endpoint, `/users/**` → User Service, `/products/**` → Product Service, `/orders/**` → Order Service
- **Public vs private routing (new capability, the point of adding Product Service):** `GET /products/**` passes through with no session check; every other route requires a valid session cookie. This is the first time the Gateway has to distinguish "authenticate this" from "let it through" instead of gating everything uniformly
- Holds the session: on login, calls Keycloak's token endpoint, stores the resulting tokens server-side, sets an `HttpOnly`/`Secure` session cookie on the browser — browser never sees a JWT
- Resolves the session cookie → attaches `Authorization: Bearer <token>` on every proxied request that requires one
- First-line JWT validation (fast path) before proxying private routes — downstream services validate again independently (see the Gateway description above)

#### Keycloak cleanup + identity model (decided 2026-09-27)

Phases 1–3 built the realm by hand in the admin console, one piece at a time. Where that left things:
- `order-service-client` is the only user-facing client. It's really a password-grant test client, but it's named after a service.
- The `orders:*` scopes are attached to that client.
- `product-admin` is an admin role for one service only.
- None of it can be recreated without redoing the console steps.

Phase 4 cleans this up in one pass, before the Gateway is built on top of it. Old names are removed, not kept alongside the new ones.

**Principles:**
- **Clients = callers, not APIs.** One client per application that gets tokens. Adding a service adds scopes to existing clients, never a new user-facing client.
- **Scopes = what the app may do for the user** (delegation). **Roles = who the user is** (entitlement). **`sub` = which rows are theirs** (ownership). Private endpoints check all three where they apply.
- **Roles are realm roles, not client roles.** A role describes the person, so it belongs to the user in the realm, not to a client. It appears in `realm_access.roles` in every token that user gets, whichever client they logged in through.
- **Every user gets one common role (`user`). Admins share one common role (`admin`).** Split into finer roles only when a real need appears.
- **Every service-to-service caller gets its own dedicated role.** No two services share a role, so one service's access can be revoked or audited without touching another.
- **The realm is code.** It's exported to the repo and imported when Keycloak starts, not rebuilt by hand.

**Target realm (`secure-shop`):**

| Kind | Name | Purpose | Notes |
|---|---|---|---|
| Client | `secure-shop-gateway` | **New.** The BFF's login client for real traffic | Confidential, Standard flow (Authorization Code) + PKCE `S256`, redirect URI = Gateway callback. Direct access grants **off**. Default scopes `orders:read`, `orders:write`. Audience mapper |
| Client | `secure-shop-test-client` | **Replaces `order-service-client`.** Password-grant token source for Postman/curl only | Confidential, Direct access grants **on**, everything else off. Same scopes and audience mapper as the gateway client, so test tokens match real ones. Dev realm only, never in a production realm |
| Client | `user-service-admin-client` | Unchanged. User Service's service account for the Keycloak Admin API | Client credentials; `manage-users` + `view-users` on `realm-management` only. Already follows the "dedicated role per service" pattern |
| Client scope | `orders:read`, `orders:write` | Unchanged | Type Default, Include in token scope **on**. Attached to both user-facing clients |
| Realm role | `user` | **New.** Every normal user | Added to `default-roles-secure-shop`, so existing users and anyone created via `/users/register` get it automatically (no User Service code change) |
| Realm role | `admin` | **New.** Shared by all admins | Assigned directly to admin users (`adminuser`). Not a default role |
| Realm role | `product-admin` | **Deleted** | Replaced by `admin` |
| Client scope | `secure-shop-audience` | **New.** Holds three Audience mappers that add `order-service`, `product-service` and `user-service` to `aud` | Attached as Default to both user-facing clients, so the audience is defined once instead of per client |
| Service-account roles | e.g. `svc-order-service` | **Decided; built in project #03** | One dedicated role per M2M caller |
| Required action | Verify Profile | Stays **off** | Captured in the export so the "Account is not fully set up" error doesn't have to be debugged again |

Admins aren't tied to a client. `adminuser` logs in through `secure-shop-gateway` like everyone else, and the token carries `admin` because the **user** holds it.

**Realm as code:**
- Export the finished realm to `docker/keycloak/secure-shop-realm.json`, and start Keycloak with `start-dev --import-realm` using that file, so `docker compose up` on a clean machine produces the full realm
- Client secrets are **not** committed. The export holds placeholders, and real values come from environment variables or a one-off console step documented in the README
- Seed users (`testuser`, `adminuser`) may be included with dev-only passwords, clearly marked as such
- `docker/keycloak-data/` stops being the source of truth. Wiping it and restarting must give the same realm

**Service changes:**
- **Order Service:** add `KeycloakRealmRoleConverter` so `ROLE_*` authorities exist. `GET` needs `SCOPE_orders:read` + `ROLE_user`; writes need `SCOPE_orders:write` + `ROLE_user`. Ownership via `sub` is unchanged
- **Product Service:** write endpoints check `ROLE_admin` instead of `ROLE_product-admin`
- **All three services:** add an audience validator, so each rejects tokens that don't have its own name in `aud`
- **Tests:** update test JWTs and authorities (`ROLE_user`, `ROLE_admin`, `aud`), and add negative cases: `user` role without the scope → 403, scope without the `user` role → 403, wrong `aud` → 401
- **Docs:** README, `postman/*.md` and the Postman collection switch to `secure-shop-test-client` and `admin`. `order-service-client` and `product-admin` no longer appear anywhere in the repo

Step-by-step console instructions: [01-phase-4-keycloak-cleanup-steps.md](01-phase-4-keycloak-cleanup-steps.md).

**Cleanup order:**
1. Create the new realm objects.
2. Switch the services and tests.
3. Switch Postman and the docs.
4. Delete `order-service-client` and `product-admin`.
5. Export the realm.
6. Wipe `keycloak-data/` and confirm the import reproduces the realm.

**Phases 0–4 = v1 (backend-complete, driven via curl/Postman through the Gateway — including testing both a public product-browse call and a private order-placement call). v2 = steps 6b–6d of the [Build Sequence](../roadmap.md#build-sequence) (was Phases 5–7; renamed 2026-11-29 so "phase" means one thing across the roadmap).**

### Step 6b — Next.js Frontend (v2, was Phase 5)

- Talks only to the Gateway's origin
- Product browsing works logged-out (public); placing an order prompts login (private) — the frontend illustration of the public/private split
- Register / login / logout / refresh via Gateway session endpoints — no token handling in browser JS
- Order CRUD UI, scoped to the logged-in user

#### Carried over from Phase 4 (deferred 2026-10-04)

Left open when Phase 4 merged (PR #5). Pick these up when the frontend work starts. Pure verification items (end-to-end refresh, the Postman Gateway run) were dropped: the frontend testing covers them.

- **Finish the Gateway Q&A:** walk through `devlogin/` and the gateway tests (`auth/` and `config/` done 2026-10-04)
- **Gateway follow-ups from the Q&A** (none are bugs today):
  - `/auth/me` still answers 200 after a refresh failure, while every API call answers 401. Invalidate the session on refresh failure, or treat any API 401 as "log in again" in the frontend
  - public routes don't strip a client-sent `Authorization` header
  - no connect/read timeouts or `503` mapping for upstream calls
  - `@AuthenticationPrincipal(errorOnInvalidType = true)` on `/auth/me`
  - no unit test for `LoginFailureHandler`
  - `KeycloakRoles`: an `EncryptedJWT` would cause an NPE outside the `ParseException` catch; empty roles are silent (no log)
  - `KeycloakOidcUserService.USERNAME_CLAIM` duplicates the `user-name-attribute` property; `"ROLE_"` is defined in two places
  - refresh race when two requests refresh at once, only matters once Keycloak refresh token rotation is on (step 6c)
  - no OIDC back-channel logout
- **User Service:** `ProfileService.delete()` comment says the profile delete can be rolled back, but the method isn't transactional. If the Keycloak delete fails, the profile is already gone. Fix the code or the comment. **Tracked as review finding #1, fixed in step 7** (task `tx-profile-delete`).

### Step 6c — Depth topics (v2, stretch, was Phase 6; pick freely)

- Refresh token rotation + reuse detection (now the Gateway's responsibility, since it holds the session)
- Logout: refresh revocation + OIDC RP-initiated logout + back-channel logout
- MFA/TOTP layered on the login flow
- Multi-tenant JWKS switching
- Outbox pattern applied to the User Service registration consistency gap flagged in its phase

#### Resilience & Observability (added 2026-10-03)

Comes after projects #05 → #04 → #02 → #03 (v2 resumes only after those). That ordering matters here: #03 rewrites the Order → Product call (adds a `client_credentials` token fetch and a stock-reservation `POST`), so the resilience work below targets the post-#03 call sites instead of being built twice.

Build in this order. Each step is visible in the dashboards from step 1.

1. **Observability baseline**
   - `grafana/otel-lgtm` container in `docker/docker-compose.yml` (Grafana on `3001:3000` so it doesn't clash with Next.js on `3000`; OTLP on `4317`/`4318`).
   - All four services: Actuator + Micrometer Tracing (OTel bridge) + OTLP exporter for traces, `micrometer-registry-otlp` for metrics. Services push over OTLP, so no `/actuator/prometheus` endpoint has to be exposed. This stays within #02's Actuator lockdown
   - JSON console logs carrying `traceId` (Boot structured logging). Log shipping to Loki is a follow-up step, not required
   - Done when: one order placement shows as a single trace Gateway → Order → Product in Tempo, and `http_server_requests` metrics show per service in Grafana
   - This also delivers the correlation/trace id part of step 6d's "Distributed audit logging". Step 6d keeps only the audit part (who did what, when)

2. **HikariCP tuning**: small step, not a sub-phase of its own
   - Explicit `maximum-pool-size`, `minimum-idle`, `connection-timeout` per service, sized against Postgres `max_connections` (all services share one instance)
   - `leak-detection-threshold` in the dev profile only
   - Grafana panel for `hikaricp_connections_active` / `_pending` / `_timeout`
   - Honest scope: at this load the pool isn't under pressure. The point is knowing the knobs and reading the metrics, not fixing a problem

3. **Retry + circuit breaker (Resilience4j)**
   - **Retry** only where repeating a call is safe:
     - Order → Product `GET /products/{id}`: retry on `ResourceAccessException` and 5xx, never on `ProductNotFoundException`. Exponential backoff with jitter, max 3 attempts, total time under the caller's own timeout
     - User Service → Keycloak **compensating delete** (`DELETE` is idempotent). Shrinks the orphaned-Keycloak-user window from Phase 3
     - The `client_credentials` token fetch added by #03
     - **Not** Keycloak create-user (`POST`), and **not** #03's stock-reservation `POST` unless it carries an idempotency key first
   - **Circuit breaker** on Order → Product only. `ProductNotFoundException` is ignored (a business 404 must not trip the breaker)
   - **No fallback price.** When the breaker is open, order placement fails fast with `503`. A cached/stale price would break Phase 2's rule that price comes from the catalog, never the client. Write this trade-off down in the ADR
   - Default Resilience4j aspect order puts Retry outside CircuitBreaker. Confirm retries don't keep hammering an open breaker (`CallNotPermittedException` must not be retried)

4. **Fault injection (lightweight chaos)**
   - Toxiproxy between Order Service and Product Service: in docker-compose for manual runs, and via Testcontainers' Toxiproxy module for automated tests
   - Scenarios: added latency past the read timeout, connection reset, Product Service fully down, then recovery
   - Tests assert: retries happen and stop, breaker opens after the threshold, half-open probe closes it on recovery, order placement returns `503` (not `500`, not a hang)
   - Watch the same scenarios live in Grafana (breaker state, retry counts, latency)
   - Out of scope: Chaos Monkey / Litmus / steady-state experiments. No k8s, one instance per service, no production. Nothing for them to act on

**Rejected: DB read replicas.** One Postgres instance, tiny load, schema per service. A replica would add read-after-write bugs (place an order, `GET /orders` hits a lagging replica, list is empty) that then need routing logic to undo. Revisit only for Product Service's public catalog, and only if a load test shows a need. Better as an architecture kata than code here.

### Step 6d — API & Microservices Security Hardening (v2, stretch, was Phase 7)

Based on the OWASP API Security Top 10 — only the pieces that fit this project's actual shape as-is (no mTLS, no service mesh, no Kafka, no Vault, no OPA — none of those match this project, so they're left out rather than force-fitted). Everything below attaches to a component that already exists:

- **Mass assignment (API3):** audit User Service, Product Service, and Order Service — requests bind to dedicated DTOs, never the JPA entity directly, so a client can't slip in fields like a role flag, order status, or product price that shouldn't be client-settable
- **Broken function-level authz (API5), sharpened by Product Service:** confirm Product Service's write endpoints actually reject a non-admin token, not just an anonymous request — the easy mistake once `GET` is intentionally public is forgetting to keep `POST`/`PUT`/`DELETE` gated
- **Unrestricted resource consumption (API4):** pagination on `GET /products` and `GET /orders` is done earlier, in step 6a (review finding #3). Here: rate limiting at the Gateway on `/oauth2/authorization/keycloak` (login start, which creates a session per call — threat T5), `/users/register` (T20) and the public `GET /products` (T12), plus a cap on concurrent unauthenticated sessions (T5). The rate-limit ADR also decides whether registration keeps answering "username taken" (T19 enumeration) or returns a generic response. Rate limits only work once services aren't reachable around the Gateway (T40, step 3)
- **Security misconfiguration (API8):** lock down Actuator endpoints on all four services (no `/actuator/env`, `/actuator/heapdump` exposed); CORS configured properly on the Gateway, since it's the only origin the frontend is meant to call
- **Log injection / sensitive data in logs (API8 family):** audit all four services' logs — confirm no JWT, password, or PII ever gets logged (Gateway is the highest-risk one, since it's the thing holding tokens)
- **Input validation:** Bean Validation on every DTO across all four services — baseline hygiene, cheap to add while building
- **Distributed audit logging:** trace id propagation itself comes from step 6c's Observability baseline; this item is the audit content on top of it. Each service logs who/what/when with a correlation/trace id threaded through the Gateway → downstream call, including the internal Order→Product call — natural fit since the project is already multi-service, and it's a light addition on top of the token relay already built in the Gateway phase

### ADRs for v2 (steps 6b–6d)

Per the [ADR convention](../adr/README.md#when-to-write-one), in `docs/adr/`. v1's decisions are recorded retroactively in #05 (step 1); these are the new ones v2 makes:

| Step | ADR | Category |
|---|---|---|
| 6b | Frontend ↔ Gateway integration: Next.js rendering mode (server components vs client fetch), same-origin vs reverse proxy, how the session cookie and `XSRF-TOKEN` reach server-side vs client-side calls | architecture |
| 6b | Session expiry UX: what the frontend does on `401` (incl. the carried-over `/auth/me` vs API 401 mismatch) | architecture |
| 6c | Refresh token rotation + reuse detection, and how the Gateway handles two requests refreshing at once | security |
| 6c | Logout model: RP-initiated + back-channel logout | security |
| 6c | Observability stack: `grafana/otel-lgtm`, OTLP push instead of `/actuator/prometheus` (keeps step 4's Actuator lockdown) | architecture |
| 6c | Retry policy: which calls may be retried (idempotent only) and which never are | architecture |
| 6c | **No fallback price** when Product Service is down: breaker open → `503`, never a cached price | architecture |
| 6c | **Rejected:** DB read replicas (read-after-write bugs, no load need) | architecture |
| 6c | Only if done: MFA/TOTP, multi-tenant JWKS, Outbox for registration consistency | security / architecture |
| 6d | Rate limiting: where (Gateway), algorithm, keys (IP vs session vs user), limits for `/users/register` and public `GET /products` | security |
| 6d | Audit logging: what is logged (who/what/when), what never is (tokens, passwords, PII), retention | security |
| 6d | CORS policy at the Gateway (single allowed origin) | security |

## Definition of Done

**v1 (Phases 0–4) — backend only, driven via curl/Postman:**
- Order CRUD API fully protected by Order Service's own JWT validation, ownership scoped to `sub`
- Product Service: `GET` endpoints work with no auth at all; write endpoints correctly reject non-admin tokens; Order Service successfully calls Product Service when placing an order
- User Service: registration creates both a Keycloak user and a local profile row (with compensating delete on partial failure, per above); profile CRUD works
- API Gateway: session-cookie login/logout/refresh works end-to-end; browser never receives a raw token; Gateway correctly proxies to all three downstream services, and correctly lets public `GET /products/**` calls through without a session
- Keycloak cleanup per Phase 4:
  - users log in through `secure-shop-gateway` (Authorization Code + PKCE), and `secure-shop-test-client` is the only password-grant client
  - every user holds `user`; admins hold `admin`
  - `order-service-client` and `product-admin` are gone
  - Order Service rejects a token missing `ROLE_user` (403), and every service rejects a token without its own `aud` (401)
  - the realm is imported from a committed export
- Repo README documents how to run the full docker-compose stack (Keycloak + Postgres + all four services) and the end-to-end flow via curl/Postman, including one public call and one private call

**v2 does not follow v1 directly.** Steps 1–5 and 6a of the [build sequence](../roadmap.md#build-sequence) come first.

**v2 (steps 6b–6d):**
- Next.js frontend: browse products logged-out, register, login, logout, place/view/manage own orders — all through the Gateway only
- Step 6c (depth topics) and step 6d (API/microservices security hardening) are both stretch within v2, not required to call v2 done
- ADRs: every 6b row in "ADRs for v2" is written; 6c/6d rows are written for whatever parts of those phases get built (or struck with a one-line reason)
- Threat model updated (see [Threat Model Convention](../threat-model/README.md#maintaining-the-model)): this step's threats `Mitigated`/`Verified` or moved with a reason, new elements/flows/threats added, changelog entry written

## References

- [RFC 6749 — OAuth 2.0](https://datatracker.ietf.org/doc/html/rfc6749)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
