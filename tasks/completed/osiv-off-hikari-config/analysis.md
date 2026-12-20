# Analysis — #4 + #29: open-in-view off, explicit HikariCP config per service

## Summary
Today all three DB services run Spring Boot's defaults:
- OSIV on: the connection is held until the response is written
- Hikari pool of 10, with 10 idle connections each
- a 30 s wait for a connection
- no leak detection
- the same pool name everywhere

That combination makes connection holds long, slow to fail, and invisible. Recommendation: set `open-in-view=false`, add an explicit small pool per service with a 3 s timeout and a 2 s leak threshold, and map a pool timeout to `503`. Each service also gets a test that proves the mapping. This is config plus one handler per service, and it needs no ADR. It is the precondition and the measuring tool for ADR-0015 (`tx-00`).

## Current behaviour
Verified by reading the three `application.properties` files:

| Setting | order-service | product-service | user-service | Effective value |
|---|---|---|---|---|
| `spring.jpa.open-in-view` | absent | absent | absent | `true` (Boot default; Boot logs a WARN at startup) |
| `spring.datasource.hikari.*` | absent | absent | absent | Hikari defaults: pool 10, `minimum-idle` 10, `connection-timeout` 30 000 ms, `idle-timeout` 600 000, `max-lifetime` 1 800 000, leak detection 0 (off), name `HikariPool-1` |
| DB user | `postgres` / `postgres` | same | same | shared superuser (#6, out of scope) |
| `spring.jpa.show-sql` | `true` | `true` | `true` | #5, out of scope |

Other facts:
- **No lazy associations.** Grep finds no `@OneToMany`, `@ManyToOne`, `@OneToOne`, `@ManyToMany`, `@ElementCollection` or `FetchType` in `backend/*/src/main`.
- **Controllers map entities to DTOs** (`OrderResponse`, `ProductResponse`, `ProfileResponse`) right after the service returns.
- So turning OSIV off can't cause a `LazyInitializationException` today. The only lazy state Hibernate has is proxies, and no code path uses them.
- **Error handlers** (`*/exception/GlobalExceptionHandler.java`) map only domain exceptions and validation. A pool timeout falls through to Boot's `/error`, which returns a `500`.
- **Tests:** `AbstractIntegrationTest` starts one Postgres 16 Testcontainer per JVM, with `@ServiceConnection`. Each cached Spring context builds its own pool. With `minimum-idle` = 10, every context opens 10 connections against the container's `max_connections` of 100.

## Reproduction
Not run (it needs Docker). The planned tests in stage 2 run it. Expected evidence:
- **OSIV:** at startup, the log line `spring.jpa.open-in-view is enabled by default...` (WARN from `JpaBaseConfiguration$JpaWebConfiguration`), and an `openEntityManagerInViewInterceptor` bean in the context.
- **Pool wait:** with `maximum-pool-size=1`, take the single connection in the test, then call `GET /orders`. Today it blocks for 30 s and then returns `500`.

**Baseline run, 2026-11-14** (Docker up): `order-service$ ./mvnw -B -ntp test -Dtest=OrderServiceApplicationTests` → 1 test, BUILD SUCCESS. The log shows:
- `HikariPool-1 - Starting...` (default pool name)
- `WARN ... JpaBaseConfiguration$JpaWebConfiguration : spring.jpa.open-in-view is enabled by default`

Both OSIV and the default pool are confirmed on today's code. The 30 s pool wait was not reproduced; `PoolTimeoutTest` covers it in the patch.

## Root cause
Defaults were never chosen; nobody looked at them. Boot keeps `open-in-view=true` for backward compatibility and only warns about it. Hikari's defaults are sized for a production server, not for 3 services on a laptop sharing one Postgres.

Questions from the findings' "Understand first":
- **`OpenEntityManagerInViewInterceptor`:**
  - it binds an `EntityManager` to the request thread in `preHandle` and closes it in `afterCompletion`
  - Spring's Hibernate adapter uses `DELAYED_ACQUISITION_AND_HOLD`, so the first query's connection stays with that `EntityManager` until `afterCompletion`
  - inferred from the library source, not run
- **`LazyInitializationException` once OSIV is off:** it means some code touched a lazy association after its session closed. The fix is a fetch join, a DTO projection, or loading the data inside the service. None of that applies here today.
- **Why a smaller pool is often faster** (HikariCP "About Pool Sizing"): Postgres runs one process per connection, and throughput peaks at roughly cores × 2 active connections. Extra connections only add context switching. The real limit is the database, not the pool.
- **What leak detection does:** when a connection has been out of the pool longer than the threshold, Hikari logs a WARN with the stack trace of where it was borrowed. It doesn't close or kill the connection. A slow but correct hold triggers it too, which is exactly what ADR-0015 wants to see.
- **`connection-timeout` and the web thread pool:** a request waiting for a connection blocks a Tomcat thread (200 by default). A 30 s wait times 200 threads means one slow DB stalls the whole service. A 3 s timeout frees the thread and returns a clear `503`.
- **How a pool timeout reaches the handler:** Hikari throws `SQLTransientConnectionException`. Services and repositories open a transaction to get the connection, so Spring wraps it as `CannotCreateTransactionException` ("Could not open JPA EntityManager for transaction"), with the Hikari exception in the cause chain. Inferred; the 503 test proves it. The handler should match `CannotCreateTransactionException` and check the cause chain for `SQLTransientConnectionException`, so that a DB that is truly down isn't hidden under the same message.

## Blast radius
- **Changes:** 3 `application.properties` files, 3 `GlobalExceptionHandler`s, a test per service, and `docs/development.md`. The Gateway is untouched (no DB).
- **Behaviour change for clients:** pool exhaustion returns `503` after 3 s instead of `500` after 30 s.
- **Other effects:**
  - the OSIV startup WARN disappears
  - each pool opens 2 connections at startup instead of 10, so tests use about 5× fewer Postgres connections per context
- **Risk:** low. With no lazy associations, OSIV off is safe. A pool of 5 is enough for local use. Concurrent-load tests don't exist.
- **Touches:** T18 (the 3 s fail-fast limits how long requests wait for a connection, but T18 stays Open until `tx-order-create`), #2, #30 (its verification), #6 (step 2's per-service roles can add `CONNECTION LIMIT 5` to match), and #7 (the new 503 uses the existing `body()` shape, so no third shape is added).

## Options

**OSIV**

| Option | Pros | Cons |
|---|---|---|
| **`open-in-view=false` in all three** | A connection is held only inside a transaction; no hidden lazy loading; the startup WARN goes away | Any future lazy association has to be fetched explicitly; that's the point |
| Leave it on | Nothing to change | Cancels #30's benefit; holds connections through serialisation and any code after the first query |

**Hikari values**

| Option | Pros | Cons |
|---|---|---|
| **Explicit small pool: `pool-name=<service>-pool`, `maximum-pool-size=5`, `minimum-idle=2`, `connection-timeout=3000`, `leak-detection-threshold=2000`, keep the `idle-timeout`/`max-lifetime` defaults** | Fail fast; holds become visible; 15 connections max across the 3 services; pools can be told apart in logs | 5 may be too small under a load test (#04 or step 6 will tune it); leak detection logs each slow but legitimate hold |
| Only `pool-name` + leak detection, keep the other defaults | Minimal change | Keeps the 30 s wait and 10 idle connections per service; #29 is half done |
| Values through env vars with these defaults (`${DB_POOL_SIZE:5}`…) | Containers (#04) can override them without a rebuild | Six more placeholders per service for a value nobody changes yet; #04 Phase 0 can add them when it containerises |

**Where leak detection lives**

| Option | Pros | Cons |
|---|---|---|
| **Base `application.properties`** | Always on, in tests too, so ADR-0015's check runs in CI | Would be noisy in production; there is none yet (local R&D, ADR-0014). Revisit when #04 adds deployable profiles |
| A new `dev` profile in each service | Matches the Gateway's `dev` profile (ADR-0010) | Off in tests, so it can't be ADR-0015's check; one more way to run each service |

**Pool timeout → 503**

| Option | Pros | Cons |
|---|---|---|
| **`@ExceptionHandler(CannotCreateTransactionException.class)` that checks the cause chain for `SQLTransientConnectionException` (503 + `Retry-After`), otherwise a 500 with the same body** | Exact; doesn't hide "DB down" as "busy" | A few lines duplicated in 3 handlers (accepted duplication, #13) |
| Map every `DataAccessResourceFailureException` / `CannotCreateTransactionException` to 503 | Simpler | Also turns "Postgres is down" and "wrong password" into a `503`, which hides config errors |

## Recommendation
Take the bold option in each table.

Tests, one or two per service:
1. **Context test:** no `openEntityManagerInViewInterceptor` bean, and the pool name equals `<service>-pool`.
2. **Pool-timeout test** (order-service at least; all three if cheap):
   - `maximum-pool-size=1`, `connection-timeout=250`
   - the test holds the only connection through `DataSource`
   - `GET` an endpoint → `503`
   - It runs in its own context, through `@TestPropertySource`.

`docs/development.md` gets a short table of the values and the reason for each. Updating the findings file's "Suggested order" (4 + 29 now before 30) belongs to stage 4.

What would change this: a load test showing that 5 is too small (then size from the measurement), or production deployment (then move leak detection into a profile).

## Decisions for the user
1. **One grouped task for #4 + #29**, or two separate tasks?
2. **Pool values:** max 5, min-idle 2, timeout 3000 ms, leak threshold 2000 ms, the other defaults kept. OK?
3. **Leak detection in base config**, always on, tests included (recommended), or a `dev` profile?
4. **503 on pool timeout in this task** (as #29 says), using the narrow cause-chain match. OK?
5. **#5 (`show-sql=true`)** is in the same three files. Keep it out (recommended, it's its own finding), or fold it in?

## ADR needed?
No. The findings file's step 2 list marks #4 as not ADR-worthy. #29 is configuration: real alternatives exist, but it is easy to reverse and is tuned later by measurement. ADR-0015 will cite these settings as its precondition (OSIV off) and its check (leak detection), and that is where they get questioned.
