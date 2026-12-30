# Analysis — Fail-closed security rules

## Summary
In User and Order Service, an endpoint nobody wrote a rule for is open to every logged-in user (#18). Wildcard rules make any new `GET` under `/products` public and any new `GET` under `/orders` readable with the normal read scope (#19).

The fix suggested in the findings is right in direction but has two gaps, both confirmed by a test run:
1. **`/orders/{id}` also matches `/orders/all`.** The leak that #19 describes would still be there. The id has to be limited to digits: `/orders/{id:\d+}`.
2. **`denyAll()` also blocks Spring's internal error page.** A real `500` would reach the client as `403`. The error dispatch has to be allowed.

**Recommendation:** Option B: exact rules with digits-only ids, `denyAll()` for the rest, and the error dispatch allowed.

## Current behaviour

| Deployable | Rule today | A new endpoint without a rule |
|---|---|---|
| User (`SecurityConfig.java:25-28`) | `POST /users/register` public, rest `authenticated()` | Open to any token with its audience |
| Order (`SecurityConfig.java:32-41`) | `GET /orders/**` read scope + `user`; rest write scope + `user` | Open to every logged-in user: both scopes and the role are realm defaults (ADR-0003, ADR-0011) |
| Product (`SecurityConfig.java:26-29`) | `GET /products/**` public, rest `admin` | A `GET` under `/products` is public; anything else needs `admin` |
| Gateway (`SecurityConfig.java:53-73`) | `GET /products/**` public; `/products/**`, `/orders/**`, `/users/**`, `/auth/me` need a session; rest `denyAll()` | A `GET` under `/products` is public |
| Gateway (`RouteConfig.java:41`) | `GET /products/**` forwarded without a token | A future admin `GET` never gets its token, so it always answers `401` |

**Endpoints that exist** (from the controllers):
- **Order:** `GET`, `POST /orders`; `GET`, `PUT`, `DELETE /orders/{id}`; `POST /orders/{id}/confirm`; `POST /orders/{id}/cancel`
- **Product:** `GET`, `POST /products`; `GET`, `PUT`, `DELETE /products/{id}`
- **User:** `POST /users/register`; `GET`, `PUT`, `DELETE /users/me`

Finding #18 and ADR-0003 list the Order endpoints **without `confirm` and `cancel`**, which came later (ADR-0016). Following that list as written would make both answer `403`.

No service has Actuator, so there are no health endpoints to allow yet. Every id is a `Long`.

## Reproduction
Run 2026-12-26 as a throwaway test in Order Service, since deleted: a real HTTP port, stub controllers, the same rule shapes as the real configs, a fake token decoder and no database. It left out the realm role. It shows how the matchers behave; it is not a run of the real services.

| Request | Today | `{id}` + `denyAll()` | Digits + `denyAll()` | Digits + `denyAll()` + error dispatch allowed |
|---|---|---|---|---|
| `GET /orders/7`, token | 200 | 200 | 200 | 200 |
| `GET /orders/all` (new, no rule), token | **200, leak** | **200, leak** | 403 | 403 |
| `GET /products/stats` (new, no rule), no token | **200, leak** | **200, leak** | 401 | 401 |
| Order endpoint that throws, token | 500 | **403** | **403** | 500 |
| Public product endpoint that throws, no token | **401** | **401** | **401** | 500 |
| `GET /orders/abc`, token | 400 | 403 | 403 | 403 |
| `PATCH /orders/7`, token | 405 | 403 | 403 | 403 |
| `HEAD /products/7`, no token | 401 | 401 | 401 | 401 |
| `GET /nothing`, token | 404 | 403 | 403 | 403 |

**Extra bug found:** the "public product endpoint that throws" row is wrong today too. When Product Service fails unexpectedly on a public read, a visitor gets `401` instead of `500`, because the internal error page needs `admin`. The column for allowed error dispatch fixes it.

The existing suites use MockMvc, which doesn't perform the error dispatch, so they can't see either error problem. They were not run: Docker was down.

## Root cause
- **Permissive defaults.** `anyRequest()` was written as the rule for known endpoints, so it also covers unknown ones.
- **A path variable matches any single segment.** `{id}` in a security rule knows nothing about the controller's `Long`. Spring MVC itself prefers the literal `/orders/all` handler, while the security rule for `/orders/{id}` lets the request through first.
- **Spring Security also checks error dispatches.** An unhandled exception is forwarded internally to `/error`, and that forward goes through the same rules. The `GlobalExceptionHandler` classes have no catch-all, so unexpected exceptions do take that path.

## Blast radius
- **Today:** no known leak. Every existing endpoint has a suitable rule and acts on the caller's `sub`. This is protection for the endpoints steps 5 and 6 add.
- **Normal use:** unchanged. Every current endpoint and every Postman request keeps its rule. Order → Product calls `GET /products/{id}` with a number.
- **Answers that change:** unknown paths, unsupported methods and non-numeric ids answer `403` with a token and `401` without one, instead of `404`, `405` and `400`. That is what ADR-0003 accepts for unlisted endpoints; the non-numeric id is new.
- **Cost:** each new endpoint needs a line in the service's config. Forgetting it gives a `403` in the first test, which is the safe failure.
- **Not covered:** a new endpoint with a correct rule whose query forgets the owner. That is #20's cross-user test (step 4).

## Options

| Option | Pros | Cons |
|---|---|---|
| **A. The findings' fix:** `{id}` rules + `denyAll()` | Simple, matches ADR-0003's wording | `/orders/all` and `/products/stats` still leak. Real errors become `403` |
| **B. Digits-only ids + `denyAll()` + error dispatch allowed** (recommended) | Closes the leak #19 describes. Real errors keep their status. Fixes the `401`-instead-of-`500` bug | Slightly noisier patterns. Moving to UUID ids would mean changing them. `GET /orders/abc` gives `403`, not `400` |
| **C. Rules on methods** (`@PreAuthorize`) + `denyAll()` | The rule sits next to the endpoint | Doesn't replace the path rules that public routes need. A forgotten annotation is open again unless a test checks it. Two places to read |
| **D. Wait for #20's route manifest** | Catches a missing rule at build time | Planned for step 4. It reports a gap but doesn't close it at runtime. Works best on top of B |

## Recommendation
**Option B**, services and Gateway in one PR:
- **Order, User:** one rule per existing endpoint, `confirm` and `cancel` included, then `anyRequest().denyAll()`
- **Product:** public only for `GET /products` and `GET /products/{id:\d+}`. The `admin` default stays: it already fails closed
- **All three services:** allow `DispatcherType.ERROR` only. A direct request to `/error` still gets no access
- **Gateway:** the same two exact public product routes in `SecurityConfig` and `RouteConfig`. Every other `/products/**` request needs a session and carries the token, so a future admin `GET` works
- **Tests:** an unlisted path is refused in each service, `/orders/all` and `/products/stats` are refused, `deleteMyProfile_noToken_returns401`, `confirm` and `cancel` still work, and one real-port test per service that an unexpected exception stays a `500`

**What would change this:** a plan to move ids to UUID soon, or a need for `400` on malformed ids.

## Decisions for the user
1. **Digits-only ids** (`{id:\d+}`), accepting `403` / `401` for `/orders/abc` instead of `400`. *Recommended.*
2. **Allow the internal error dispatch** in all three services, which also fixes the `401`-instead-of-`500` bug in Product Service. *Recommended.* Leaving it out means unexpected errors look like permission problems.
3. **Product Service default:** keep `admin` for everything unlisted (*recommended*, no gain in changing it), or switch to `denyAll()` so all three look the same.
4. **Gateway `/orders/**` and `/users/**`:** keep the wildcards there (*recommended*). They only require a session, and the services now refuse anything unlisted. Exact rules would mean updating two deployables for each new endpoint, which ADR-0003 decided against.

## ADR needed?
**No new ADR.** ADR-0003 already decided fail-closed defaults and exact matchers. In stage 4 it gets the update finding #18 and #19 ask for: items 1, 2 and 5 of "Scheduled hardening" move to Decision outcome and Verification, with the digits-only pattern, the `confirm` / `cancel` routes and the error dispatch recorded. Items 3 and 4 stay scheduled under #20, now step 4.
