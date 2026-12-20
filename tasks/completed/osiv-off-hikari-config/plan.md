# Plan — #4 + #29: open-in-view off, explicit HikariCP config per service

## Approach
Fahim's decisions from 2026-11-14:
1. One grouped task.
2. Pool values: max 5, min-idle 2, `connection-timeout` 3000 ms, leak threshold 2000 ms; `idle-timeout` and `max-lifetime` keep their defaults.
3. Leak detection always on, in the base `application.properties`.
4. Pool timeout → `503` in this task, matched narrowly on the cause chain.
5. #5 (`show-sql`) stays out.

The same change goes into order-, product- and user-service. Target repo `secure-shop-platform`, branch `review-findings`. It is already checked out with a clean tree.

## Steps
For each service: `order-service`, then `product-service`, then `user-service`. Paths are relative to `backend/<service>/`.

1. **Tests first.** Each one must fail on today's code:
   - **`<Service>ApplicationTests.openInViewIsOff`:** no `OpenEntityManagerInViewInterceptor` bean in the context (`getBeanNamesForType` is empty). This reuses the existing `contextLoads` context, so it costs no new context.
   - **`<Service>ApplicationTests.poolIsConfigured`:** the `DataSource` is a `HikariDataSource` with:
     - pool name `<service>-pool`
     - max 5, min-idle 2
     - `connection-timeout` 3000, leak threshold 2000
   - **`PoolTimeoutTest.exhaustedPoolAnswers503`:** a new class extending `AbstractIntegrationTest`, `@SpringBootTest` + `@AutoConfigureMockMvc`, with `@TestPropertySource(properties = {"spring.datasource.hikari.maximum-pool-size=1", "spring.datasource.hikari.minimum-idle=1", "spring.datasource.hikari.connection-timeout=250"})`. 250 ms is Hikari's floor. The test takes the only connection with `try (Connection held = dataSource.getConnection())`, then calls one DB endpoint. It expects:
     - status `503`
     - the existing body shape: `status`, `error`, `message`
     - a `Retry-After` header

     Endpoints:
     - order: `GET /orders` with a `jwt()` carrying `SCOPE_orders:read` + `ROLE_user` (as `OrderOwnershipTest`)
     - product: `GET /products` (public)
     - user: `GET /users/me` with a `jwt()` (as `UserControllerSecurityTest`)

     Today it returns `500`.
   - Run `./mvnw -B -ntp test -Dtest='*ApplicationTests,PoolTimeoutTest'` and record the failures in one line.
2. **`src/main/resources/application.properties`.** Add a block after the `spring.jpa.*` lines:
   ```properties
   # No Open Session in View: a connection is held only while a repository call (or a transaction) runs,
   # not for the whole request. Finding #4; precondition for ADR-0015 (no @Transactional).
   spring.jpa.open-in-view=false

   # HikariCP, sized for 3 services on one local Postgres. Finding #29; values in docs/development.md.
   spring.datasource.hikari.pool-name=<service>-pool
   spring.datasource.hikari.maximum-pool-size=5
   spring.datasource.hikari.minimum-idle=2
   # Fail fast with 503 instead of tying up a web thread for Hikari's default 30 s.
   spring.datasource.hikari.connection-timeout=3000
   # Logs a WARN with the borrowing stack trace for any connection held over 2 s. On in every
   # environment, tests included: it is how ADR-0015 checks that no connection is held across slow work.
   spring.datasource.hikari.leak-detection-threshold=2000
   ```
3. **`src/main/java/.../exception/GlobalExceptionHandler.java`.** Add one handler:
   - `@ExceptionHandler(CannotCreateTransactionException.class)`
   - If the cause chain holds a `SQLTransientConnectionException`, return `503` with `Retry-After: 1` and the message `"Database busy, try again"`. No pool or SQL details go to the client.
   - Otherwise, log at ERROR and return `500` with the same `body()` shape and the message `"Internal error"`.
   - The cause-chain walk is a private `static boolean isPoolTimeout(Throwable)`, copied into each service (accepted duplication, #13). There is no shared module.
4. **Run the full suite per service:** `./mvnw -B -ntp verify`, Spotless included; run `spotless:apply` first if formatting fails. Record the pass counts.
5. **Grep check:** in the test output, no `open-in-view is enabled by default` WARN, and no `Connection leak detection triggered` WARN. A leak WARN would mean an existing test holds a connection for over 2 s. Investigate it and record it; don't raise the threshold.

## Migrations / config
No Flyway changes. Config is the three `application.properties` files only. CI is unchanged; it already runs `verify` with Testcontainers.

## Docs to update
In stage 4:
- **`docs/development.md`:** a new `## Database connections` section before `## Tests`. A table of the 6 settings, each value, and why. How to read a leak-detection WARN. That a pool timeout returns `503`.
- **`.review/best-practice-findings/README.md`:**
  - delete sections ## 4 and ## 29 and their table rows
  - change "Suggested order" so that 4 + 29 come before 30
  - in #30, fix direction step 5: say the check now exists
- **`docs/threat-model/stride/order-service.md`, T18 row:** add "3 s pool timeout → 503; leak detection at 2 s" to Control today. T18 stays **Open**, because the HTTP call is still inside the transaction until `tx-order-create`.
- **`docs/threat-model/risk-register.md`** changelog entry, if the threat-model README requires one for a Control change. Check it in stage 4.
- **`Interview-Preparation/project-ideas/README.md`:** the "Last updated" line mentions the new order (4 + 29 → 30).
- **ADRs:** none. ADR-0015 (`tx-00`) will cite these settings.

## Commits
In `secure-shop-platform` on `review-findings`, after showing `git diff --stat`:
1. `fix(db): disable open-in-view in order, product and user service` — the properties line + `openInViewIsOff` tests (#4)
2. `feat(db): explicit HikariCP pool per service, 503 on pool timeout` — the Hikari block, the handlers, `poolIsConfigured` + `PoolTimeoutTest` (#29)
3. Stage 4: `docs: record DB connection settings, close findings #4 and #29`

Task files go to `Interview-Preparation` `main`, after asking.

## Risks and rollback
| Risk | Likelihood | Mitigation |
|---|---|---|
| OSIV off breaks a code path that relied on lazy loading | very low: no lazy associations exist (grep, analysis) | full suite; a `LazyInitializationException` would show up in the integration tests |
| `CannotCreateTransactionException` isn't the wrapper that reaches the handler (inferred in analysis) | medium | `PoolTimeoutTest` proves it. If another wrapper shows up (e.g. `DataAccessResourceFailureException`), add it to the same handler with the same cause check, and record it as a deviation |
| Leak detection floods test logs | low | step 5 grep; a hit is a finding, not noise |
| Pool of 5 is too small under parallel tests | low: tests run sequentially | revisit under #04 or step 6 load tests |

Rollback: revert commits 1–2. No data or schema change.

## Out of scope
- #5 `show-sql` (its own finding)
- #6 per-service DB roles and `CONNECTION LIMIT`
- env-var overrides for pool values (#04 Phase 0)
- removing `@Transactional` (#30, the `tx-*` tasks)
- T18 closure (`tx-order-create`)
- #7's single error shape (the new handler reuses today's shape)
