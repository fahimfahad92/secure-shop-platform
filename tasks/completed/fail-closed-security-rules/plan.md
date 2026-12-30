# Plan — Fail-closed security rules

## Approach
Option B from `analysis.md`, all four recommendations approved 2026-12-30:

1. **Digits-only ids** (`{id:\d+}`) in every rule that has an id.
2. **Error dispatch allowed** in Order, Product and User Service. Only `DispatcherType.ERROR`; a direct request to `/error` gets no access.
3. **Product Service** keeps `admin` as its default for unlisted paths.
4. **Gateway** keeps `/orders/**` and `/users/**`. Only its public product routes become exact.

**Added while planning (inferred, not run yet):** `POST /users/register` is public too, so User Service should have the same bug as Product Service: an unexpected error, or malformed JSON, reaches a visitor as `401`. The first test run confirms or refutes it. The change in step 4 covers it either way.

## Steps

### 1. Tests first
"Today" is the expected result before the change. Tests marked *guard* already pass; they catch the mistakes this change could introduce.

**Order Service**, `OrderControllerSecurityTest`:

| Test | Today |
|---|---|
| `unlistedGet_withReadScopeAndUserRole_returns403` (`/orders/all`, `/orders/7/history`) | fails |
| `unlistedPath_withAllScopesAndUserRole_returns403` (`POST /orders/7/refund`, `GET /unlisted`) | fails |
| `unlistedPath_noToken_returns401` | guard |

The existing `OrderStatusTransitionsTest` and `OrderOwnershipTest` prove that the listed routes, `confirm` and `cancel` included, still work.

**Product Service**, `ProductControllerSecurityTest`:

| Test | Today |
|---|---|
| `unlistedGet_noToken_returns401` (`/products/stats`) | fails |
| `unlistedGet_withoutAdminRole_returns403` | fails |

**User Service**, `UserControllerSecurityTest`:

| Test | Today |
|---|---|
| `unlistedPath_withToken_returns403` (`GET /users/all`, `POST /users/me`) | fails |
| `deleteMyProfile_noToken_returns401` | guard, asked for by #18 |
| `deleteMyProfile_withToken_returns204` | guard; no HTTP test covers this route today |

**All three services**, new `ErrorDispatchTest` (`RANDOM_PORT` and a real HTTP call, because MockMvc doesn't perform the error dispatch; the service bean is a mock that throws):

| Test | Today |
|---|---|
| Order: `unexpectedError_withToken_returns500` (`GET /orders`) | guard against a bare `denyAll()` |
| Product: `unexpectedErrorOnPublicRead_noToken_returns500` | fails with `401` |
| User: `unexpectedErrorOnRegister_noToken_returns500` | expected to fail with `401` |
| User: `malformedJsonOnRegister_noToken_returns400` | expected to fail with `401` |
| Each: `directRequestToError_noToken_returns401` | guard |

**Gateway**, `GatewayRoutingTest`:

| Test | Today |
|---|---|
| `unlistedProductGet_withoutSession_returns401_andNothingIsForwarded` | fails |
| `unlistedProductGet_withSession_relaysTheAccessToken` | fails |

The existing `publicProductRead_…` and `productList_isPublicToo` prove that public reads stay public.

Run each module and record the failing results.

### 2. Order Service — `backend/order-service/.../config/SecurityConfig.java`
- `dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()`
- Read scope + `user`: `GET /orders`, `GET /orders/{id:\d+}`
- Write scope + `user`: `POST /orders`; `PUT`, `DELETE /orders/{id:\d+}`; `POST /orders/{id:\d+}/confirm`; `POST /orders/{id:\d+}/cancel`
- `anyRequest().denyAll()`

The two access rules become local variables, so each is written once.

### 3. Product Service — `backend/product-service/.../config/SecurityConfig.java`
- Error dispatch allowed
- Public: `GET /products`, `GET /products/{id:\d+}`
- `anyRequest().hasRole("admin")` unchanged

### 4. User Service — `backend/user-service/.../config/SecurityConfig.java`
- Error dispatch allowed
- `POST /users/register` public, unchanged
- `authenticated()`: `GET`, `PUT`, `DELETE /users/me`
- `anyRequest().denyAll()`

### 5. Gateway — `backend/gateway/.../config/SecurityConfig.java` and `RouteConfig.java`
- Both use the same two public patterns, `/products` and `/products/{id:\d+}`, from one shared constant, so they can't drift apart.
- `publicRoute` accepts several patterns.
- `product-write` also takes `GET` and is renamed `products`, since it no longer carries only writes. The public route is still matched first.

### 6. Verify
`./mvnw -B -ntp verify` in all four modules (includes Spotless). **Docker must be running**: three modules use Testcontainers. It was down on 2026-12-30.

## Migrations / config
None. No Flyway, properties, realm or CI change.

## Docs to update (stage 4)

| File | Change |
|---|---|
| `docs/adr/0003-*.md` | "Scheduled hardening" items 1, 2 and 5 move to Decision outcome and Verification, with digits-only ids, `confirm` / `cancel` and the error dispatch recorded. Gateway and service rule tables, "Today only Product fails closed" and the fail-open residual risk corrected. The wildcard risk is narrowed, not dropped: a listed route whose query forgets `sub` stays open until #20. Items 3 and 4 say step 4 |
| `docs/adr/0009-*.md` | Verification line that quotes `GET /products/**` |
| `docs/architecture.md` | Access table and the public-read paragraph |
| `docs/services/` (`gateway`, `order-service`, `product-service`, `user-service`) | Rule and route lists; the `403` / `401` answer for unlisted paths and non-numeric ids |
| `docs/threat-model/` | `system.md` (F4 and the availability row); a new register row, see the decision below; STRIDE files; changelog; threat count |
| `.review/best-practice-findings/` | #18 and #19 marked done and moved to `done/`, index updated |
| `docs/roadmap.md`, `README.md` | Step 2: #18 and #19 no longer left; finding count |

Files under `docs/requirements/` describe the original design and stay as they are.

## Commits
1. `fix(order): deny endpoints without a security rule (#18, #19)`
2. `fix(product): make only the two catalog reads public (#19)`
3. `fix(user): deny endpoints without a security rule (#18)`
4. `fix(gateway): make only the two catalog reads public (#19)`
5. `docs: record fail-closed security rules (ADR-0003, #18, #19)`, with the task files

Each code commit carries its own tests. All go in one PR.

## Risks and rollback

| Risk | Guard |
|---|---|
| A real endpoint is missing from a list and answers `403` | The lists come from the controllers. Every listed route has an HTTP test with a valid caller |
| Allowing the error dispatch exposes something | It only covers Spring's internal forward. The body is Boot's default, with no exception message or stack trace. `directRequestToError_noToken_returns401` covers direct calls |
| Gateway and Product Service disagree during a rollout | Either order is safe: at worst an unlisted `GET` answers `401`. No such endpoint exists today |

**Rollback:** revert the commit for that module. No data or config is involved.

## Out of scope
- Route manifest and cross-user test: #20, step 4
- `PUT /products/{id}` without `admin`: #16, step 4
- Removing the order scopes from the realm defaults: T17, step 4
- A catch-all exception handler and one error format: #7, step 6a

## Decision taken (2026-12-30): add T44
**Threat model row.** The repo rule wants an updated risk register row for every security fix, but no existing threat covers "a new endpoint is open by default".
- **Add T44** (*recommended*), DREAD-scored at close and set to `Verified` with the tests above. It keeps the rule intact and gives steps 5 and 6 something to check against.
- **Extend T13's evidence** instead. Smaller, but T13 is only about reading another user's orders, so Product, User and Gateway would not fit.
