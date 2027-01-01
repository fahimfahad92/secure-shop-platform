# secure-shop-platform

A small online shop backend, built to explore OAuth2, OpenID Connect and API security hands-on. Four Spring Boot services sit behind one API Gateway, and Keycloak is the only place users log in.

The browser never sees a token. It holds a session cookie, the Gateway keeps the tokens, and each service checks the token it receives on every request.

```mermaid
flowchart LR
    B[Browser / Postman] -- session cookie --> G[Gateway :8080]
    G -- bearer token --> P[Product Service :8082]
    G -- bearer token --> O[Order Service :8081]
    G -- bearer token --> U[User Service :8083]
    O -- product lookup --> P
    G -. login, tokens .-> K[(Keycloak :9090)]
    U -. Admin API .-> K
    P --> DB[(Postgres :5432)]
    O --> DB
    U --> DB
```

## Services

| Service | Port | What it owns | Docs |
|---|---|---|---|
| Gateway | 8080 | Login, the user's session and tokens, routing | [gateway.md](docs/services/gateway.md) |
| Product Service | 8082 | Product catalog. Anyone can browse, only admins can change it | [product-service.md](docs/services/product-service.md) |
| Order Service | 8081 | Orders. Each user sees only their own | [order-service.md](docs/services/order-service.md) |
| User Service | 8083 | Registration and user profiles | [user-service.md](docs/services/user-service.md) |
| Keycloak | 9090 | Users, passwords, roles, tokens | [keycloak-setup.md](docs/keycloak-setup.md) |

## Quick start

You need Docker and JDK 21.

```bash
cp docker/.env.example docker/.env        # fill in the three client secrets (any random strings)
docker compose -f docker/docker-compose.yml up -d
set -a; . docker/.env; set +a

cd backend/product-service && ./mvnw spring-boot:run   # one terminal per service
cd backend/order-service   && ./mvnw spring-boot:run
cd backend/user-service    && ./mvnw spring-boot:run
cd backend/gateway         && ./mvnw spring-boot:run -Dspring-boot.run.profiles=dev
```

Then import the Postman collection in [`postman/`](postman/) and run the **Gateway (BFF)** folder. Log in as `testuser` / `test` or `adminuser` / `test`.

Full details, tests and CI: [development.md](docs/development.md).

## Documentation

| Read this | Covers |
|---|---|
| [Architecture](docs/architecture.md) | How the parts fit, the identity model, and step-by-step request flows with sequence diagrams |
| [Gateway](docs/services/gateway.md) | Login, session, token relay, CSRF, logout, dev login |
| [Product Service](docs/services/product-service.md) | Public reads, admin writes |
| [Order Service](docs/services/order-service.md) | Per-user orders, pricing from the catalog |
| [User Service](docs/services/user-service.md) | Registration across Keycloak and Postgres |
| [Keycloak setup](docs/keycloak-setup.md) | Import the realm, or build it by hand click by click |
| [Roadmap](docs/roadmap.md) | Build order and why, where security issues are fixed, the AWS step |
| [Requirements](docs/requirements/README.md) | What each part must do, and when it counts as done |
| [Development](docs/development.md) | Running, testing, Postman, formatting, CI |

## Roadmap

v1 was built in phases 0–4. Phases 5–8 group the numbered steps that follow. Step numbers run 1–9 across all phases, and other docs (findings, ADRs, tasks) refer to them by number. Step 6 is split into 6a–6e, so a reference to "step 6" means the whole phase 6. Steps run in order, and each one merges before the next starts. The reasons for this order, and where each security issue is fixed, are in [docs/roadmap.md](docs/roadmap.md).

| Phase | Step | Status | Adds |
|---|---|---|---|
| Phase 0 | — | Done | Order Service, plain CRUD, no auth |
| Phase 1 | — | Done | Keycloak, Order Service validates JWTs and scopes |
| Phase 2 | — | Done | Product Service, public reads, admin writes, order pricing from the catalog |
| Phase 3 | — | Done | User Service, registration, orders scoped to their owner |
| Phase 4 | — | Done | Cleaner Keycloak model (realm roles, audience per service, realm as code), API Gateway (BFF) |
| Phase 5: Hardening | Step 1 | Done | Threat model ([docs/threat-model](docs/threat-model/README.md)) and ADR-0001 to 0014 ([docs/adr](docs/adr/README.md)) |
| | Step 2 | Done | Review findings that later steps build on ([.review/best-practice-findings/README.md](.review/best-practice-findings/README.md), `Scheduled` column): 38 findings, 7 done. No `@Transactional`, failures recorded as row status (#30, ADR-0015); order status changes only through confirm / cancel (ADR-0016). Order create holds no connection during the Product call and stores only placed orders (#2, #22, PR #16). A new endpoint is refused until it gets a security rule (#18, #19, ADR-0003). A test fails on any new `@Transactional` (`tx-99` part 1), and a [full-stack check](e2e/README.md) runs the whole system with real Keycloak. The other findings move to their step or to step 7 |
| | Step 3 | In progress | DevSecOps pipeline: containerize the services, secret scan, SAST, SCA, image scan, first security code review (finds only) |
| | Step 4 | Planned | Container and app hardening: security tests first, then database roles, realm, secrets, Actuator, headers, and what step 3 found |
| | Step 5 | Planned | Service-to-service auth: Order → Product with Client Credentials, `reserve-stock`, audience pinning |
| Phase 6: Full app | Step 6a | Planned | API contract, before any UI code: pagination, `ProblemDetail` errors, correlation ID, `Idempotency-Key` on `POST /orders`, optimistic locking (`409` / `ETag`) |
| | Step 6b | Planned | Next.js frontend through the Gateway only: browse, register, login / logout, place and manage own orders |
| | Step 6c | Planned | Resilience and observability: tracing, metrics, timeouts, retry and circuit breaker on the Order → Product call |
| | Step 6d | Planned | API hardening: rate limits, audit logging |
| | Step 6e | Planned | Payment-driven order status: payment, not the owner, confirms an order (ADR-0016) |
| Phase 7: Cleanup and upgrade | Step 7 | Planned | Cleanup in one go: the remaining review findings and tech debt (the other `tx-*` methods, code smells, docs items) |
| | Step 8 | Planned | Upgrade to Spring Boot 4 and Java 25 |
| Phase 8: Deployment | Step 9 | Planned | AWS: production decisions (TLS, session store, identity provider), Terraform, ECS |

## Stack

Java 21, Spring Boot 3.5, Spring Security, Spring Cloud Gateway (Server Web MVC), PostgreSQL 16 with Flyway, Keycloak 26, Testcontainers, GitHub Actions.
