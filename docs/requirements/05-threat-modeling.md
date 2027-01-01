# 05 — Security Architecture & Threat Modeling — Requirements

> **Done 2026-11-08** (step 1, PR #7), except the stretch phases 4 and 6. Kept as a record; step numbers here are the plan of that time. The living result is [`docs/threat-model/`](../threat-model/README.md) and [`docs/adr/`](../adr/README.md).

> Ports and the Keycloak address in this document are the ones of that time. Today's are in [development.md](../development.md#ports).

> **Refreshed 2026-10-10** against the built v1 (`secure-shop-platform` `main` @ `3afe73f`, after PR #5 Gateway BFF and PR #6 docs). The 2026-08-09 draft predated the BFF design: it had the Gateway validating JWTs and a `/auth/login` endpoint, neither of which exists. Source of truth for the system: `secure-shop-platform/docs/architecture.md` and `docs/services/*.md`.

## Goals

Apply a threat-modeling toolkit (data flow diagram, STRIDE, DREAD, defense in depth) to the system as it is actually built.

**Position in the build sequence:** step 1 of the [build sequence](../roadmap.md#build-sequence) (revised 2026-10-10): #05 → review findings → #04 (Phase 0 containerizes the services) → #02 → #03 → #01 v2. Docs only, never touches application code. It goes first because its ranked risk list tells every later step what to emphasize.

## Deliverable

Inside `secure-shop-platform`, on its own branch:

- `docs/threat-model/` — a living model, split so it can grow (split 2026-10-10):
  - `README.md` — scope, assumptions, DREAD scale, and the **maintenance rules** (permanent IDs, rows never deleted, status lifecycle, update triggers, checks)
  - `system.md` — elements, DFD, flows, trust boundaries, assets
  - `stride/<element>.md` — threats per element group, with *Control today* and *Gap*
  - `risk-register.md` — one row per threat: DREAD initial + residual, Fixed in, Status, Evidence
  - `changelog.md` — one entry per update
- `docs/adr/README.md` + `docs/adr/NNNN-*.md` — the repo's ADR log, started here (Phase 5)
- `docs/architecture.md` → "Design decisions" reduced to links to the ADRs

Nothing here touches `backend/` or `docker/`.

**Risk register columns** (the part that makes the output actionable):

| ID | Threat | Where | STRIDE | DREAD initial | DREAD residual | Fixed in | Status | Evidence |
|---|---|---|---|---|---|---|---|---|

- **Status** follows `Open` → `In progress` → `Mitigated` (PR + residual DREAD) → `Verified` (test name), or `Accepted` (ADR + review date), or `Obsolete`
- **Control today** (in the STRIDE files) names real code or a test (e.g. `OrderRepository#findByIdAndUserSub`, `OrderOwnershipTest`), not a generic statement
- **Fixed in** is one of: step 2 (review findings), step 3 (#04), step 4 (#02), step 5 (#03), step 6 (#01 v2 Phase 5/6/7), or **Accepted** with a link to the Security ADR that says why
- A HIGH risk with no "Fixed in" step is not allowed: either add it to a step's requirements or accept it in an ADR

## What exists today (input for Phase 1)

| Element | Type | Facts that matter for threats |
|---|---|---|
| Browser / Postman | External entity | Holds only `JSESSIONID` (HttpOnly, `SameSite=Lax`) and `XSRF-TOKEN` (readable). No tokens. Plain HTTP on localhost |
| Gateway `:8090` | Process | Spring Cloud Gateway (WebMVC), BFF. Holds the server-side session with access/refresh/ID tokens (in-memory `HttpSession`, single instance). Only rule: "is there a session". Strips `Cookie` and `X-XSRF-TOKEN` before forwarding; relays the access token on private routes. CSRF on writes (cookie + header). Login: Auth Code + PKCE `S256` via `/oauth2/authorization/keycloak`. Dev profile only: `POST /auth/dev-login` (password grant). Unmatched paths: `denyAll` |
| Product Service `:8082` | Process | `GET /products/**` public; `POST/PUT/DELETE` need realm role `admin`. Validates issuer, signature, expiry, `aud=product-service` |
| Order Service `:8080` | Process | Needs scope `orders:read`/`orders:write` + role `user`. Owner = token `sub`, enforced in the query → `404` for others' orders. Price from catalog, never from client. Calls Product Service with **no credentials** |
| User Service `:8083` | Process | `POST /users/register` public (creates Keycloak user via Admin API, then profile row, compensating delete on failure). `/users/me` needs any valid token. Holds `user-service-admin-client` secret (`manage-users`, `view-users`) |
| Keycloak `:8081` | External process + data store | Realm as code (`docker/keycloak/secure-shop-realm.json`), client secrets from `docker/.env`. `start-dev` mode, H2 storage under `docker/keycloak-data/`, bootstrap admin `admin`/`admin` hardcoded in `docker-compose.yml`. Clients: `secure-shop-gateway` (confidential, Auth Code + PKCE), `secure-shop-test-client` (password grant, dev only), `user-service-admin-client` (client credentials) |
| Postgres `:5432` | Data store | One instance, one schema per service, **all services connect as the `postgres` superuser** with credentials in `application.properties` |
| Service ports | — | All three services are reachable directly on localhost, bypassing the Gateway. Design says each service enforces its own rules, so this must not open anything |

Known gaps already documented in `docs/architecture.md` → "Next plans" (model them, don't rediscover them): service-to-service auth, back-channel logout, stock never decremented, client can set order status, no rate limit on registration, no Gateway upstream timeouts, refresh token rotation off, no TLS.

Related input: `secure-shop-platform/.review/best-practice-findings/README.md` — #2 (HTTP call holding a DB connection), #3 (unpaginated public `GET /products`) and #6 (shared DB superuser) are also threats here (DoS, DoS, tampering/elevation). Reference them, they're fixed in step 2.

## Phased Build Plan

### Phase 1 — Data Flow Diagram + Trust Boundaries

Draw the DFD as Mermaid (renders on GitHub, matches `docs/architecture.md`), with trust boundaries drawn as subgraphs:

```
TB1  Internet / Gateway          Browser ↔ Gateway: session + CSRF cookies, plain HTTP today
TB2  Gateway / Services          Gateway → services: Bearer access token (relayed)
TB3  Service / Service           Order → Product: no credentials (v1 by design)
TB4  Services / Postgres         JDBC as superuser, schema per service
TB5  Gateway / Keycloak          Auth Code + PKCE, token refresh, end-session (back channel)
TB6  User Service / Keycloak     Admin API with a client-credentials service account
TB7  Host / direct service ports Services reachable without the Gateway on localhost
```

Also draw the data flows that are easy to miss: token refresh (Gateway → Keycloak), logout (browser redirect and dev-login back-channel), registration compensation (User Service → Keycloak delete).

### Phase 2 — STRIDE per Element

One table per element, one per component. Questions to answer, per element:

- **Gateway** — session fixation/hijack (cookie flags, id rotation on login, no TLS); CSRF coverage of every write, including `POST /logout`; can a public route reach a private upstream path (route order: `GET /products/**` public vs writes relayed)?; dev-login enabled by accident (property + profile guard); tokens leaking to the browser (`/auth/me` shape) or logs; session store is in memory (DoS by session flooding, lost on restart); client-sent `Authorization` header on public routes not stripped (carried-over item)
- **Product Service** — model the public half (`GET`, unauthenticated, unpaginated → DoS) and the admin half (role check, mass assignment via DTOs) separately
- **Order Service** — BOLA: the control is `findByIdAndUserSub` + `OrderOwnershipTest`; tampering with price (blocked: no price field) and status (open: documented gap); DoS via the Product Service call holding a DB connection (review finding #2)
- **User Service** — public registration (enumeration via `409`, abuse with no rate limit); orphaned Keycloak users when compensation fails; Admin API credential scope
- **Order → Product call** — unauthenticated by design; spoofing/tampering on the internal network. This is the case for #03
- **Keycloak** — dev mode + H2, realm export holding `${...}` placeholders only, password grant client exists, refresh rotation off, default client scopes (`orders:*` granted to every client — open nit)
- **Postgres** — shared superuser (elevation/tampering across schemas, review finding #6), credentials in config, pool exhaustion
- **Direct service ports** — confirm every check a request meets at the Gateway is repeated in the service (the design claims this; verify against `SecurityConfig` of each service)

### Phase 3 — DREAD Scoring

Score the Phase 2 threats 1–3 per dimension. Minimum set: the unauthenticated Order → Product call, public registration abuse, unpaginated public catalog, shared DB superuser, dev-login enabled outside local. Rank them, then fill **Fixed in** for each.

### Phase 4 — Defense-in-Depth Review (stretch)

Map the real layers onto a 6-layer model (Network/Perimeter, Edge/Gateway, Application, Service/Business Logic, Data, Audit/Detection). Expected: Edge and Application are strong (BFF, per-service token checks, ownership in queries); Network (no TLS, open ports), Data (shared superuser) and Audit/Detection (no audit log, no trace IDs yet) are thin. Each gap gets a "Fixed in" step.

### Phase 5 — ADRs: Record v1's Decisions (core since 2026-10-10)

Starts the repo's ADR log. First, the one-time **reviewer calibration** from the convention. (Convention: [ADR README](../adr/README.md#when-to-write-one)). `docs/adr/README.md` index first (states `Pass mark: 7/10` and `Target: 8/10`; review flow in the convention), then retroactive ADRs for decisions v1 already made, numbered from `0001`:

| ADR | Category | Notes |
|---|---|---|
| Keycloak as the only Authorization Server, no self-rolled AS | security | |
| BFF: tokens stay in the Gateway, browser holds only a session cookie | security | Source: `docs/architecture.md` → Design decisions |
| Gateway checks only "is there a session"; services enforce scopes, roles, audience, ownership | security | Same source |
| Owner from the token's `sub`, `404` (not `403`) for other users' data | security | Same source |
| Price from the catalog, never from the client | security | Same source |
| Realm as code, secrets as `${...}` placeholders from `docker/.env` | security | Same source |
| Fail at startup on a missing secret | security | Same source |
| Schema per service on one Postgres instance | architecture | Superseded/extended by step 2's per-service roles ADR |
| Order → Product unauthenticated in v1 | security | Consequences = the case for #03; links its risk-register ID |
| Dev login: password grant behind a property + `dev` profile, never shared | security | |
| Realm roles (not client roles/scopes) for `user`/`admin`; audience per service | security | Source: `docs/architecture.md` → Identity model |

Plus one **accepted-risk ADR** per threat from Phase 3 that you decide not to fix (status `Accepted`, residual risk and review date stated).

Once written, `docs/architecture.md` → "Design decisions" shrinks to a list of links to these ADRs (no duplicated reasoning). That doc edit is the one non-`threat-model.md` file this project touches.

### Phase 6 — Worked Threat Models: Registration and Login (stretch)

A worked threat model for each of:

- **Registration:** User Service → Keycloak Admin API → profile row, with the compensating delete and its failure path
- **Login:** Gateway ↔ Keycloak Auth Code + PKCE, session creation, token refresh, logout (browser redirect vs dev-login back-channel)

## Definition of Done

- Phase 1 (DFD with trust boundaries) and Phase 2 (STRIDE for every element above) are done — the core deliverable
- Phase 3 scores at least the five threats listed there, and every scored threat has a **Fixed in** step or an Accepted ADR
- Any new HIGH risk that no step covers is added to that step's file in `docs/requirements/` in the same change
- Phase 5: `docs/adr/README.md` index exists and every ADR in the Phase 5 table is written (or struck with a one-line reason), plus the accepted-risk ADRs
- Phases 4 and 6 are stretch

## References

- [`docs/architecture.md`](../architecture.md), [`docs/services/`](../services/) — the system being modeled
- [01 — OAuth2 and OIDC](01-oauth2-oidc.md) — v1 phases and the "Carried over from Phase 4" list
