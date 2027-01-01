# Risk Register

One row per threat. Details of each threat: the STRIDE file in "Where". Scoring, statuses and rules: [README.md](README.md).

**Scoring basis (2026-10-10):** v1 as if it ran unchanged in a shared, network-reachable environment (the intended deployment, not just one laptop). DREAD columns read `D/R/E/A/D = total`; bands 12–15 **High**, 8–11 **Medium**, 5–7 **Low**. Threats that v1 already controls *and* proves with a test are `Verified (v1)` and not scored: the score would only describe what happens if the control broke. **Residual** is filled when a fix lands.

## Top risks

| Rank | ID | Threat | DREAD | Fixed in |
|---|---|---|---|---|
| 1 | T25 | Password guessing, no brute-force protection | 15 High | 4 |
| 1 | T27 | Keycloak admin console `admin`/`admin` on the network | 15 High | 4 |
| 1 | T32 | Postgres `postgres`/`postgres` on the network | 15 High | 4 |
| 1 | T42 | Anyone acts as the operator with default credentials | 15 High | 4 |
| 5 | T12 | Unpaginated anonymous catalog reads | 14 High | 6a → 6d |
| 5 | T20 | Registration abuse | 14 High | 6 |
| 7 | T5 | Session flooding via login start | 13 High | 6 |
| 7 | T19 | Username enumeration on registration | 13 High | 6 |
| 7 | T40 | Direct service calls bypass the Gateway | 13 High → 6 Low | 3 (`Verified`) |
| 7 | T43 | Seeded admin with a known password in every realm import | 13 High | 4 |
| 11 | T1 | Session cookie readable on the network | 12 High | Accepted ([ADR-0014](../adr/0014-accept-no-tls-local-rnd.md)) |
| 11 | T26 | Password grant live at Keycloak via test client | 12 High | 4 |
| 11 | T37 | No TLS on any flow | 12 High | Accepted ([ADR-0014](../adr/0014-accept-no-tls-local-rnd.md)) |

Thirteen High as first scored, one of them (T40) fixed: eleven with a step, two (T1, T37) to be accepted because TLS is out of scope for this local R&D project. Order → Product (T38), which #05 set out to score, lands at **8 Medium**: it needs a position on the internal network, which v1 doesn't give away (see the notes below).

## Register

| ID | Threat | Where | STRIDE | DREAD initial | DREAD residual | Fixed in | Status | Evidence |
|---|---|---|---|---|---|---|---|---|
| T1 | Session cookie read off the network (no TLS) | [gateway](stride/gateway.md) | S | 3/2/2/2/3 = **12 High** | | Accepted ([ADR-0014](../adr/0014-accept-no-tls-local-rnd.md), review 2027-05-06) | Accepted | `Secure` cookie needs TLS, so it goes too |
| T2 | Session fixation | [gateway](stride/gateway.md) | S | — | | 4 (add test, finding #15; moved from step 2, tests go before the hardening) | Mitigated (v1) | Spring Security session id change on login; `DevLoginController.startSession` |
| T3 | CSRF on writes; login CSRF on dev login | [gateway](stride/gateway.md) | T | — | | — | Verified (v1) | `GatewayRoutingTest.write_withSessionButNoCsrfToken_returns403_andNothingIsForwarded`, `AuthFlowTest.logout_withoutCsrfToken_returns403`. Dev-login login CSRF: dev profile only |
| T4 | Tokens leak to browser or downstream | [gateway](stride/gateway.md) | I | — | | 6 (strip client `Authorization` on public routes, carried-over list) | Verified (v1) | `AuthFlowTest.me_withSession_returnsUserAndRoles_butNoToken`, `DevLoginTest.validCredentials_createSession_andReturnUserWithoutTokens`, `GatewayRoutingTest.publicProductRead_isForwardedWithoutAnyBrowserCredentials` |
| T5 | Session flooding via login start | [gateway](stride/gateway.md) | D | 2/3/3/3/2 = **13 High** | | 6 (rate limit + session cap) | Open | |
| T6 | No upstream timeouts | [gateway](stride/gateway.md) | D | 2/2/2/3/1 = 10 Medium | | 6 | Open | |
| T7 | Dev login enabled outside local | [gateway](stride/gateway.md) | E | 3/1/2/3/2 = 11 Medium | | 4 (startup guard) | Open | |
| T8 | Public route reaches private behaviour | [gateway](stride/gateway.md) | E | — | | — | Verified (v1) | `GatewayRoutingTest.unknownPath_isDenied_withOrWithoutSession`, `productWrite_needsASession_unlikeProductRead` |
| T9 | Non-admin changes the catalog | [product-service](stride/product-service.md) | E | — | | 4 (add `PUT` test, finding #16; moved from step 2, tests go before the hardening) | Mitigated (v1) | `ProductControllerSecurityTest.createProduct_withoutAdminRole_returns403`, `deleteProduct_withoutAdminRole_returns403`; `PUT` untested |
| T10 | Token for another service accepted (Product) | [product-service](stride/product-service.md) | S | — | | — | Verified (v1) | `TokenValidationTest.adminTokenForAnotherService_returns401`, `publicRead_withTokenForAnotherService_returns401` |
| T11 | Mass assignment on products | [product-service](stride/product-service.md) | T | — | | — | Verified (v1) | `CreateProductRequest`/`UpdateProductRequest` records; `ProductControllerSecurityTest.createProduct_withAdminRole_invalidPayload_returns400` |
| T12 | Unpaginated anonymous catalog reads | [product-service](stride/product-service.md) | D | 2/3/3/3/3 = **14 High** | | 6a (pagination, finding #3; moved from step 2, it changes the API contract) → 6d (rate limit) | Open | |
| T13 | BOLA on orders | [order-service](stride/order-service.md) | E | — | | — | Verified (v1) | `OrderOwnershipTest.getById_anotherUsersOrder_returns404NotForbidden`, `update_anotherUsersOrder_returns404AndLeavesItUnchanged`, `delete_anotherUsersOrder_returns404AndKeepsIt` |
| T14 | Client sets its own price | [order-service](stride/order-service.md) | T | — | | — | Verified (v1) | `OrderProductLookupTest.createOrder_pricesFromProductService`, `createOrder_clientSuppliedPrice_returns400AndCreatesNothing` (a price field is refused, since ADR-0016) |
| T15 | Client sets order status / quantity without stock check | [order-service](stride/order-service.md) | T | 2/3/3/1/2 = 11 Medium | 1/3/3/1/2 = 10 Medium (owner still self-confirms until payment exists) | 2 (`tx-order-update`; moved from step 6: #30 needed the status rules first, [ADR-0016](../adr/0016-order-status-changes-only-through-actions.md)) | Verified | `OrderStatusTransitionsTest.put_withStatusField_returns400`, `put_aboveStock_returns409`, `put_onConfirmedOrder_returns409AndLeavesItUnchanged`, `put_whileCancelledDuringProductCall_staysCancelled`, `cancel_confirmedOutsideWindow_returns409`` |
| T16 | Overselling (stock never decremented) | [order-service](stride/order-service.md) | T | 2/2/2/2/2 = 10 Medium | | 5 (`reserve-stock`) | Open | Note for step 5 (2026-11-29, `tx-order-create`): the order row is now inserted only after the Product call ([ADR-0015](../adr/0015-no-transactional-failures-recorded-as-state.md), order create). A reservation that succeeds before a failed `INSERT` would hold stock with no order, so `reserve-stock` needs a release (compensation) or a reservation expiry |
| T17 | Admin service account token nearly accepted by Order | [order-service](stride/order-service.md) | S | 2/1/1/1/1 = 6 Low | | 4 (realm: drop `orders:*` from realm default scopes) | Open | Blocked today by audience: `TokenValidationTest.tokenForAnotherService_returns401` |
| T18 | Connection pool drained by slow Product calls | [order-service](stride/order-service.md) | D | 2/2/2/3/1 = 10 Medium | 1/2/2/3/1 = 9 Medium (a slow Product still holds request threads, not connections; no circuit breaker, #37, step 6c) | 2 (finding #2, `tx-order-create`, PR #16) | Verified | `CreateOrderConnectionTest.getOrders_whileCreateWaitsOnProduct_isServed` |
| T19 | Username enumeration on registration | [user-service](stride/user-service.md) | I | 1/3/3/3/3 = **13 High** | | 6 (rate limit; generic message decided in the rate-limit ADR) | Open | |
| T20 | Registration abuse | [user-service](stride/user-service.md) | D | 2/3/3/3/3 = **14 High** | | 6 (rate limit) | Open | |
| T21 | Keycloak user / profile out of sync | [user-service](stride/user-service.md) | T | 2/1/1/1/1 = 6 Low | | 7 (finding #1; moved from step 2, done with the other `tx-*` tasks) | Open | Register path: `ProfileServiceTest.register_profileWriteFails_deletesTheKeycloakUserAgainAndRethrows` |
| T22 | New user's password in logs | [user-service](stride/user-service.md) | I | — | | — | Verified (v1) | `RegisterRequest.toString()` masks it; no request-body logging |
| T23 | Stolen admin-client secret (can it grant `admin`?) | [user-service](stride/user-service.md) | E | 3/1/2/3/1 = 10 Medium | | 4 (secrets delivery) | Open | **Open question:** verify against a running Keycloak whether `manage-users` can map the `admin` realm role. If yes, re-score D and A |
| T24 | Mass assignment on profiles | [user-service](stride/user-service.md) | T | — | | — | Verified (v1) | `UserControllerSecurityTest.updateMyProfile_changesOnlyProfileFields` |
| T25 | Password guessing (no brute-force protection, no policy, no MFA) | [keycloak](stride/keycloak.md) | S | 3/3/3/3/3 = **15 High** | | 4 (realm hardening) → 6 (MFA, stretch) | Open | |
| T26 | Password grant live at Keycloak via test client | [keycloak](stride/keycloak.md) | S | 3/2/2/3/2 = **12 High** | | 4 (realm hardening: test client out of non-dev imports) | Open | |
| T27 | Keycloak admin console `admin`/`admin` on the network | [keycloak](stride/keycloak.md) | E | 3/3/3/3/3 = **15 High** | | 4 (credentials from `.env`, port bound to localhost) | Open | |
| T28 | No login or admin events | [keycloak](stride/keycloak.md) | R | 2/3/1/3/1 = 10 Medium | | 4 (realm: events on) | Open | |
| T29 | Stolen refresh token usable up to 10 h | [keycloak](stride/keycloak.md) | E | 3/1/1/1/1 = 7 Low | | 6 (Phase 6 rotation) | Open | |
| T30 | Keycloak down | [keycloak](stride/keycloak.md) | D | 2/2/2/3/1 = 10 Medium | | Accepted ([ADR-0012](../adr/0012-accept-single-keycloak-instance.md), review 2027-04-24) | Accepted | Single instance by design for this project. Includes loss of `docker/keycloak-data/` (no backup, by decision) |
| T31 | Shared Postgres superuser | [data-stores](stride/data-stores.md) | E/T | 3/1/2/3/2 = 11 Medium | | 4 (finding #6; moved from step 2, done with the secrets work) | Open | |
| T32 | Postgres `postgres`/`postgres` on the network | [data-stores](stride/data-stores.md) | E | 3/3/3/3/3 = **15 High** | | 4 (credentials, per-service roles, port not published; finding #6 moved from step 2) | Open | Port closed since step 3 (`closed_ports`); credentials remain |
| T33 | PII stored unencrypted | [data-stores](stride/data-stores.md) | I | 2/1/2/3/1 = 9 Medium | | Accepted ([ADR-0013](../adr/0013-accept-unencrypted-pii-at-rest.md), review 2027-04-24) | Accepted | Revisit trigger: any real deployment |
| T34 | Tokens exposed by a Gateway memory dump | [data-stores](stride/data-stores.md) | I | 3/1/1/3/1 = 9 Medium | | 4 (Actuator lockdown keeps `heapdump` off) | Open | No Actuator on the classpath today |
| T35 | Host files leak (Keycloak H2, `.env`) | [data-stores](stride/data-stores.md) | I | 3/1/2/3/1 = 10 Medium | | 3 (secret scanning) → 4 (Docker secrets) | Open | `.env`, `keycloak-data/` gitignored |
| T36 | No change history in the database | [data-stores](stride/data-stores.md) | R | 1/2/2/3/1 = 9 Medium | | 6 (Phase 7 audit logging) | Open | |
| T37 | No TLS on any flow | [data-flows](stride/data-flows.md) | I/T | 3/2/2/3/2 = **12 High** | | Accepted ([ADR-0014](../adr/0014-accept-no-tls-local-rnd.md), review 2027-05-06) | Accepted | |
| T38 | Order price from an unauthenticated, unencrypted reply | [data-flows](stride/data-flows.md) | S/T | 2/1/1/3/1 = 8 Medium | | 5 (M2M auth: Product Service knows the caller); reply integrity Accepted ([ADR-0014](../adr/0014-accept-no-tls-local-rnd.md), review 2027-05-06) | Open | Service auth doesn't protect the reply; a forged `price` stays possible on the local network. Since PR #16 (finding #22, 2026-11-29) Order Service validates the reply (`id` matches, `price` > 0, `stock` ≥ 0; `ProductClientTest`) and `orders` has `CHECK (unit_price > 0 AND total_price > 0)` (`OrderSchemaTest`). That limits the damage (no zero or negative price, no other product's id) but not the likelihood: a forged, plausible price still passes, so no re-score ([ADR-0009](../adr/0009-order-to-product-unauthenticated-in-v1.md)) |
| T39 | Signing keys fetched over plain HTTP | [data-flows](stride/data-flows.md) | S | 3/1/1/3/1 = 9 Medium | | Accepted ([ADR-0014](../adr/0014-accept-no-tls-local-rnd.md), review 2027-05-06) | Accepted | |
| T40 | Direct service calls bypass Gateway-only controls | [data-flows](stride/data-flows.md) | E | 2/3/3/3/2 = **13 High** | 2/1/1/1/1 = 6 Low | 3 (Phase 0: only the Gateway and Keycloak published) | Verified | `closed_ports` in `e2e/scenarios.py`. Run by hand until the full-stack check is in CI |
| T41 | User denies an action (no audit trail) | [external-entities](stride/external-entities.md) | R | 1/2/2/2/1 = 8 Medium | | 6 (Phase 7 audit logging) | Open | |
| T42 | Anyone acts as the operator with default credentials | [external-entities](stride/external-entities.md) | S | 3/3/3/3/3 = **15 High** | | 4 (same fix as T27, T32) | Open | Not reachable from the network since step 3; credentials remain |
| T43 | Seeded `adminuser`/`test` (and `testuser`/`test`) in every realm import | [keycloak](stride/keycloak.md) | S | 2/3/3/3/2 = **13 High** | | 4 (realm hardening: seeded users out of non-dev imports, with T26) | Open | Dev-only fixtures by decision ([ADR-0006](../adr/0006-realm-as-code-secrets-as-placeholders.md)); acceptable only while the realm is imported on a developer machine. Found by the ADR review (round 1) |
| T44 | A new endpoint is open until someone writes a rule for it | [data-flows](stride/data-flows.md) | E | 2/1/2/2/1 = 8 Medium | 2/1/1/1/1 = 6 Low | 2 (findings #18, #19) | Verified | `OrderControllerSecurityTest.unlistedPath_withAllScopesAndUserRole_returns403`, `ProductControllerSecurityTest.unlistedGet_noToken_returns401`, `UserControllerSecurityTest.unlistedPath_withToken_returns403`, `GatewayRoutingTest.unlistedProductGet_withoutSession_returns401_andNothingIsForwarded` |
| T45 | Code execution in a service runs as root in its container | [containers-and-ci](stride/containers-and-ci.md) | E | 3/1/1/3/2 = 10 Medium | | 4 (#02 Phases 1 and 4) | Open | Unhardened on purpose until then ([ADR-0018](../adr/0018-multi-stage-dockerfile-per-service.md)) |
| T46 | GitHub action or base image replaced under the same tag | [containers-and-ci](stride/containers-and-ci.md) | T | 3/1/2/3/2 = 11 Medium | | 3 (actions pinned to commits, read-only `permissions`) → 4 (base image digests) | Open | Step 3 part done: `build-service.yml` and its callers. Base images remain |
| T47 | Secret in an image layer | [containers-and-ci](stride/containers-and-ci.md) | I | 3/1/2/3/1 = 10 Medium | | 3 (`.dockerignore`, secrets only at runtime, image scan) | Open | `.dockerignore` and runtime secrets done; scans remain |

## Notes on the scores

- **DREAD rewards "easy" over "bad".** T19 (username enumeration, 13) outranks T23 (stolen admin secret, 10) because enumeration is trivial and public while the secret is hard to get. In practice T23 is the more serious threat if its open question resolves badly. The register keeps the DREAD order; this note is the judgment on top.
- **Damage for denial of service** (T5, T12, T18, T20): scored 2 (a service outage, no data lost), never 3.
- **T38 at 8:** forging Product Service's reply needs a man-in-the-middle position on the internal network. That rarely happens until the network is shared, but when it does, every order is mispriced. #03 adds service-to-service authentication, because its `reserve-stock` write makes an unauthenticated channel a real problem. That closes the spoofing half (anyone calling Product Service as Order Service). The tampering half (a forged reply) needs TLS, which is out of scope for this local R&D project, so it stays as an accepted risk ([ADR-0014](../adr/0014-accept-no-tls-local-rnd.md)).
- **Four 15s share one root cause:** default credentials on reachable ports (T25 partly, T27, T32, T42). One change in step 4 (credentials from `.env`, ports bound to localhost or not published) closes three of them.
- **Accepted (T30, T33; T1, T37, T39 and half of T38):** ADR-0012, ADR-0013 and ADR-0014, accepted 2026-11-08 when the step 1 (#05) PR merged (ADR-0014 with an approver override). T38 stays `Open`: its spoofing half is fixed in step 5. All of these are accepted for local use only and reopen in step 9 (AWS).
