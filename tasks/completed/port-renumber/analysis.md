# Analysis — New ports and Keycloak name

## Summary

Keycloak moves to `keycloak.localhost:9090`, the Gateway to `8080` and Order Service to `8081`. It is configuration, the realm file and documents; no production logic changes. Two ports change owner (`8080` from Order to the Gateway, `8081` from Keycloak to Order), so a missed line reaches the wrong service instead of nothing. Recommendation: one change for everything, with the full-stack check switched to the new addresses first.

## Current behaviour

What has to change, checked with a search over all tracked files:

| Area | Where | Change |
|---|---|---|
| Gateway | `application.properties:3,6,16,23`; comment in `AuthController.java:20` | Own port, issuer, Order's address |
| Order Service | `application.properties:28`, **and no `server.port` at all** | Issuer; add `server.port=8081` |
| Product Service | `application.properties:30` | Issuer |
| User Service | `application.properties:30,38`; `KeycloakAdminPropertiesTest.java:30` | Issuer, admin API address |
| Keycloak | `docker/docker-compose.yml:31` | Port, `KC_HTTP_PORT`, `KC_HOSTNAME` |
| Realm | `secure-shop-realm.json:789,790,798,801,819` | Gateway's redirect, logout and origin addresses |
| Full-stack check | `e2e/stack.py:21-26,35`, `e2e/setup.py` | Addresses, port list, a check that the name resolves |
| Postman | The collection's variables and one description; three curl files | Addresses |
| Documents | README, `architecture.md`, `development.md`, `keycloak-setup.md`, four service docs, `system.md`, `data-flows.md` | Ports and diagrams |

Order Service is the one a search for `8080` misses: it uses Spring Boot's default port and has no line to change. Left alone, it and the Gateway would both want `8080`, and the second to start would fail.

No workflow in `.github/` names a port. Service tests run without a real port or on a random one, and use their own stub servers.

## What a missed line would do

| Left at the old value | Result |
|---|---|
| Gateway → Order at `8080` | The Gateway calls itself. Cookies are stripped before forwarding, so the answer should be `401` although the user is logged in |
| A service's issuer at `localhost:8081` | It asks Order Service for the signing keys. Every token is refused |
| Realm redirect at `8090` | Keycloak refuses the login: invalid redirect address |
| A curl example for Order at `8080` | Reaches the Gateway: `401` with a valid token |

These are derived from the configuration, not run. None of them exposes data, but a `401` points at the token instead of the port. The full-stack check covers the first three.

## Existing local data

- **This Mac:** no `docker/keycloak-data/`, no `docker/postgres-data/` and no `docker/.env`. Nothing to migrate.
- **Another laptop with a `keycloak-data/` folder:** it keeps the old redirect addresses, so browser login fails. Two ways out:
  - Edit the Gateway client in the admin console (root, admin, redirect, logout and origin addresses). Keeps all users.
  - Re-import the realm. Deletes every registered user; `testuser` and `adminuser` come back with the same ids.
- **Postgres is unaffected.** Orders and profiles are tied to the user's `sub`, which doesn't contain an address.

## Blast radius

- All four services change, so CI runs all four builds. The full-stack check isn't in CI and has to run locally.
- Every developer's Postman variables and bookmarks go stale. Re-importing the collection fixes Postman.
- **Conflict with step 4:** #02 Phase 2 plans health and metrics on a separate port `8081`. That is now Order's main port, so the plan needs another number.
- Accepted ADRs (0001, 0006) and dated review records name the old ports. They stay as written.

## Options

| Option | Pros | Cons |
|---|---|---|
| **Everything in one change** | The stack is never half moved; one full-stack run proves it | Larger diff, though almost all of it is addresses |
| Keycloak first, then Gateway and Order | Smaller steps | The Gateway's configuration and docs are edited twice; two full-stack runs |
| Do it inside `containerize-services` | One change fewer | A failure could come from the ports or from the containers |

## Recommendation

One change. Order of work:

1. Switch `e2e/` to the new addresses and see it fail.
2. Change the configuration and the realm until it passes.
3. Update the documents.
4. Search again for the old ports and explain every remaining hit.

## Decisions (all approved by Fahim 2027-01-01)

1. **Keycloak bound to `127.0.0.1` now.** ADR-0017 decides it and this task edits that line anyway. Postgres follows in `containerize-services`.
2. **Old design documents** (`01-phase-4-*.md`, `05-threat-modeling.md`) describe finished work. Leave their ports and add one line at the top that points to the current ones.
3. **Step 4's management port:** change the plan from `8081` to `8090`, which this task frees. The same number works in every service.

## ADR needed?

No. ADR-0017 covers the Keycloak address, and port numbers are easy to change. The threat model needs the new ports in `system.md` and a changelog entry; no threat is added or re-scored.
