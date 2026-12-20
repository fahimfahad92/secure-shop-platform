# Patch — #4 + #29: open-in-view off, explicit HikariCP config per service

Target: `secure-shop-platform`, branch `review-findings`.

## What changed
| File | Change |
|---|---|
| `backend/{order,product,user}-service/src/main/resources/application.properties` | `spring.jpa.open-in-view=false`; `spring.datasource.hikari.pool-name=<service>-pool`, `maximum-pool-size=5`, `minimum-idle=2`, `connection-timeout=3000`, `leak-detection-threshold=2000`, each with a comment pointing to #4 / #29 / ADR-0015 |
| `backend/*/src/main/java/.../exception/GlobalExceptionHandler.java` (×3) | slf4j logger; `@ExceptionHandler(CannotCreateTransactionException.class)` → if the cause chain holds a `SQLTransientConnectionException`: `503` with `Retry-After: 1` and "Database busy, try again", logged at WARN without the stack; otherwise `500` "Internal error", logged at ERROR with the stack. Same `body()` shape as the other handlers |
| `backend/*/src/test/java/.../<Service>ApplicationTests.java` (×3) | `openInViewIsOff` (no `OpenEntityManagerInViewInterceptor` bean) and `poolIsConfigured` (pool name and the 4 values) |
| `backend/*/src/test/java/.../PoolTimeoutTest.java` (×3, new) | Pool of 1 with a 250 ms timeout; the test holds the only connection, then expects `GET /orders` / `/products` / `/users/me` to return `503`, `Retry-After: 1` and the body `status` + `message` |

## Tests
- **Red run** (before the production change, `./mvnw -B -ntp spotless:apply test -Dtest='*ApplicationTests,PoolTimeoutTest'`): each service had 4 tests, 2 failures and 1 error.
  - `openInViewIsOff`: the interceptor bean was present.
  - `poolIsConfigured`: expected `<service>-pool`, got `HikariPool-1`.
  - `exhaustedPoolAnswers503`: `CannotCreateTransactionException: Could not open JPA EntityManager for transaction` was unhandled.
- **Green run** (`./mvnw -B -ntp verify`, Spotless check included):

  | Service | Tests | Result |
  |---|---|---|
  | order-service | 42, 0 failures, 0 errors | BUILD SUCCESS |
  | product-service | 27, 0 failures, 0 errors | BUILD SUCCESS |
  | user-service | 26, 0 failures, 0 errors | BUILD SUCCESS |

- **Log checks across the three verify runs:**
  - 0 `open-in-view is enabled` WARNs (before: 1 per context)
  - 0 `Connection leak detection triggered` WARNs
  - `<service>-pool - Start completed` in each service
  - the 503 path logs `No database connection free within the pool timeout: order-service-pool - Connection is not available, request timed out after 264ms`, and the same for the other two services
- **Cleanup:** test containers were reaped by Ryuk after the runs. No `java.exe` and no Testcontainers container is left.

## Proposed patch review
`patch-proposed.diff` (6 files, +156) was approved by Fahim on 2026-11-14 with no changes. It was applied with `git apply`. Afterwards, `git diff -- backend/*/src/main` is byte-identical to the reviewed diff.

While I was drafting it, a CRLF mismatch kept the logger field from being inserted. The pre-review `test-compile` caught it, and it was fixed before the review, so the reviewed diff already includes the fix.

## Deviations from the plan
- **The tests ran after `spotless:apply`.** The red run used `spotless:apply test` instead of plain `test`, so the new tests were formatted before they ran. This has no effect on the results.
- **One commit instead of two:** both findings touch the same `application.properties` and `*ApplicationTests` files, so the planned split needed hunk-level staging. Fahim chose a single commit on 2026-11-14.

## Commits
`97b7dca` — feat(db): disable open-in-view, explicit HikariCP pool per service (12 files, +408). Not pushed.
