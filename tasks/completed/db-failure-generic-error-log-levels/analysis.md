# Analysis — #31: generic client error on DB failures, log level tells busy from outage

## Summary
Today the handler treats every Hikari timeout as "busy": `503` "Database busy, try again", logged at WARN. When Postgres is down, Hikari throws the same exception type, so an outage looks like load to both the client and the developer. Fahim's rule: the client always gets a generic system error with no DB wording, and only the log level differs.

Recommendation, using the cause Hikari attaches to the timeout exception:

| Case | Client gets | Log |
|---|---|---|
| Pool busy (no cause) | `503` + generic message | WARN |
| DB unreachable (cause present) | the same `503` + generic message | ERROR |
| Anything else | `500` + generic message | ERROR with the stack |

Tests: one unit test per handler with a log capture, plus the existing `PoolTimeoutTest` updated to the new message.

## Current behaviour
Same in order, product and user service (`backend/*/src/main/java/.../exception/GlobalExceptionHandler.java`, `handleNoTransaction` and `isPoolTimeout`, added in `97b7dca`). Line numbers are from order-service:
- **Pool-timeout check:** `isPoolTimeout` (`:89`) walks the cause chain for any `SQLTransientConnectionException`.
- **Match:** `log.warn("No database connection free within the pool timeout: {}", mostSpecificCause.message)`, then `503`, `Retry-After: 1`, `"Database busy, try again"` (`:76-82`).
- **No match:** `log.error(..., ex)` and `500` `"Internal error"` (`:85-86`).
- **Javadoc:** says an outage "stays a 500". That's false; see the root cause.
- **Tests:**
  - `PoolTimeoutTest.exhaustedPoolAnswers503` asserts `"Database busy, try again"` (order `:53`, product `:44`, user `:47`)
  - nothing covers the `500` branch or the log level
- **Docs:** `docs/development.md` → Database connections quotes "Database busy, try again" and points to #31.

## Reproduction
Already seen in `osiv-off-hikari-config` stage 4 (2026-11-14). With product-service running and the Postgres container stopped, `GET /products` returned `503`, "Database busy, try again", after 3.08 s, with log `WARN ... No database connection free within the pool timeout: Connection refused: getsockopt`.

## Root cause
Read from the HikariCP 6.3.2 sources (`HikariCP-6.3.2-sources.jar`, the version Boot 3.5.5 manages):
- **How the timeout exception is built** (`HikariPool.createTimeoutException`, `HikariPool.java:700-718`): it always builds `new SQLTransientConnectionException("<pool> - Connection is not available, request timed out after Nms (total=, active=, idle=, waiting=)", sqlState, errorCode, originalException)`, where `originalException = getLastConnectionFailure()`. If that is a `SQLException`, it is also set as `setNextException`.
- **When the last failure is set and cleared** (`PoolBase.java`): `lastConnectionFailure.set(t)` when creating or setting up a new connection fails (`:396`), and when a connection validation fails (`:184`). `set(null)` after a new connection is created successfully (`:377`).
- **So the two cases differ in the cause:**
  - **Busy pool, DB healthy:** the timeout's cause is `null`.
  - **DB unreachable:** the cause is the last connect error (e.g. `PSQLException`, `Connection refused`).

  The handler only checks the exception type, so it can't tell them apart.
- **Edge case:** after a short blip, the cause stays set until Hikari opens a new connection successfully. A pure "busy" timeout right after a blip would therefore log at ERROR. That's the safe direction: it errs towards telling developers.

Why one generic client message: the client can't act differently on "busy" and "down" (both mean retry later), and naming the database tells an attacker about the internals. The distinction only matters to developers, so it belongs in the log.

## Blast radius
- **Code:** 3 handlers, 3 `PoolTimeoutTest`s, 3 new unit tests. `docs/development.md` (the message and the two log levels).
- **API:** the body text of the `503` changes, from "Database busy, try again" to the generic message. Status and shape are unchanged. No client depends on the text: there's no frontend yet, and only the Postman collection, which doesn't assert it.
- **Logs:** an outage now logs at ERROR, so ERROR-based alerting (step 6) will catch it.
- **Touches:** #7 (a single error shape later; the generic message carries over), T18 (no status change).

## Options

**Classify busy vs. outage**

| Option | Pros | Cons |
|---|---|---|
| **`SQLTransientConnectionException` found; `getCause() != null` → outage, otherwise busy** | Uses exactly what Hikari sets (source-verified); no extra calls | Depends on a Hikari detail (stable since 2.x, but not an API contract); the stale cause after a blip (see root cause) |
| Ask the pool: `HikariPoolMXBean` active vs. total connections | Independent of the exception | Racy (state changes between the timeout and the check); needs the pool bean in the handler |
| Don't classify: one log level for all | Simplest | Fails Fahim's requirement |

**Status code for an outage**

| Option | Pros | Cons |
|---|---|---|
| **`503` for both busy and outage** | Both are temporary and the right client move is the same (retry later); the client can't tell them apart, as required | A load balancer that treats `503` as "back off" also backs off on an outage; fine here |
| `500` for an outage | Matches the (wrong) Javadoc | The client then sees a difference that leaks "something else broke"; `500` reads as a bug, not an outage |

**Client message**

| Option | Pros | Cons |
|---|---|---|
| **`503`: "Service temporarily unavailable, try again later"; `500`: "Internal error" (unchanged)** | Generic, no DB wording, still actionable | Two messages, but they belong to two different statuses |
| One message for both 503 and 500 | One string | "Try again" on a `500` suggests a retry that won't help |

**`Retry-After`**

| Option | Pros | Cons |
|---|---|---|
| **Keep `1`** | Unchanged contract; no client honours it today | Shorter than the 3 s pool wait (#31's suggestion) |
| `3` (= `connection-timeout`) | Matches the pool wait | One more change in this task; marginal benefit until there is a client |

**Tests**

| Option | Pros | Cons |
|---|---|---|
| **Unit-test the handler directly** (`new GlobalExceptionHandler()`, build each exception by hand) plus Spring Boot's `OutputCaptureExtension` for the log level; keep `PoolTimeoutTest` for the real-pool path | Covers busy, outage and the `500` branch deterministically; fast; no container restarts | The outage exception is hand-built (the shape follows the Hikari source above), not produced by a real dead DB |
| Integration test with a dead DB (stop the shared Testcontainer, or point at a closed port) | Real path | Stopping the shared container breaks the other test classes; a closed port fails context startup (Flyway) first. Fragile |

## Recommendation
The bold option in each table:
- **Handler:** find the `SQLTransientConnectionException` in the chain. Then:
  - **no cause:** WARN "DB pool exhausted: …" (message only, no stack), `503`
  - **cause present:** ERROR "DB unreachable: …" with the cause (stack included), `503`
  - **neither:** ERROR with the stack, `500` "Internal error"
- Both `503`s carry the same generic message, "Service temporarily unavailable, try again later", and `Retry-After: 1`.
- Fix the Javadoc.
- **Tests:** `GlobalExceptionHandlerTest` per service with three cases (busy, outage, other), each asserting status, body and log level. `PoolTimeoutTest` asserts the new message.
- **Docs:** `docs/development.md`.
- **Close-out:** #31 marked Done.

What would change this: if alerting later needs a metric rather than a log level (step 6), add a counter per case; the classification stays.

## Decisions for the user
1. **Status for an outage:** `503` like busy (recommended), or `500`?
2. **Client message for the `503`:** "Service temporarily unavailable, try again later" (recommended), or your wording?
3. **`Retry-After`:** keep `1` (recommended), or `3`?
4. **Outage log:** ERROR with the full cause stack on every failed request (recommended: outages are rare and the stack shows host and port), or the message only?

## ADR needed?
No. It's error-mapping behaviour inside the existing approach (#29). #7's ADR (one error format) will carry the generic-message rule if it becomes an API contract.
