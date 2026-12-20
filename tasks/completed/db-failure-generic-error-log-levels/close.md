# Close — #31: generic client error on DB failures, log level tells busy from outage

## Review
Scope: the diff of `82e0c92`. I applied the `java-scoped-code-review` and `spring-api-security-review` procedures already loaded in this session.

| Review | Finding | Outcome |
|---|---|---|
| Code, SUGGESTION | During an outage every failed request logs ERROR with the full cause stack, so a long outage means a lot of log volume | Accepted: Fahim's decision 4 (ERROR + stack). Rate-limited logging or metrics belong to step 6 observability |
| Code | SLF4J `log.error("…{}", msg, cause)`: the trailing `Throwable` is logged as the exception, correct. `instanceof` pattern match is fine on Java 21. The `getCause() == null` split matches HikariCP 6.3.2 `createTimeoutException` | No finding |
| Security | Bodies hold only `timestamp`/`status`/`error`/`message`, with no stack, exception name, pool or DB detail, pinned by `GlobalExceptionHandlerTest.assertGenericBody` and `PoolTimeoutTest` (`$.trace`, `$.exception` absent). Logs carry no user input (no log injection), no secrets | No finding |

0 defects, 1 accepted suggestion, 0 security findings.

## Manual check
Run on 2026-11-14: `docker compose up -d postgres`, then product-service from its jar (rebuilt from `82e0c92`).

| Step | Result |
|---|---|
| 1. Healthy: `GET /products` | `200` |
| 2. Postgres stopped: `GET /products` | `503`, `Retry-After: 1`, body `{"timestamp":…,"status":503,"error":"Service Unavailable","message":"Service temporarily unavailable, try again later"}` after 3.02 s. Log: `ERROR … GlobalExceptionHandler : DB unreachable: product-service-pool - Connection is not available, request timed out after 3003ms (total=0, active=0, idle=0, …)` followed by `org.postgresql.util.PSQLException: Connection to localhost:5432 refused…` |
| 3. Postgres started again: `GET /products` | `200` (Hikari reconnected) |

The busy case (WARN `DB pool exhausted`) is covered on a real pool by `PoolTimeoutTest`, whose log shows the WARN line with a healthy DB.

**Shutdown:**
- product-service was killed by PID, and `docker compose down` was run.
- No containers are left, and nothing is listening on 8082.
- 5432 shows `wslrelay.exe` (PID 7488, Docker Desktop's WSL relay), which I didn't start.
- The only `java.exe` is IntelliJ's Maven server (parent `idea64`).

## Docs updated
`secure-shop-platform`, committed in `28106fb`:

| File | Change |
|---|---|
| `docs/development.md` → Database connections | Pool-timeout bullet: the generic `503` message, then two sub-bullets: WARN `DB pool exhausted` (busy) and ERROR `DB unreachable` + cause stack (outage), with the stale-cause note. The "(finding #31)" problem sentence is replaced |
| `.review/best-practice-findings/README.md` | #31 → `Done 2026-11-14 (82e0c92)` in the Status column, plus a `**Status:**` line (behaviour, tests, manual check, task). Section kept |

No threat-model change: T18 is about holding connections, and its status and control are unchanged.

## Commit
`28106fb` — docs: DB failure responses and log levels, mark finding #31 done. Not pushed.

## Source closed
Finding #31 is marked `Done 2026-11-14 (82e0c92)`, with its section kept.

## Follow-ups
- **Log volume during a long outage** (accepted suggestion): step 6 observability, with metrics or rate-limited logging. That's already the stated home for pool metrics in #31's "Also noted" list, so nothing new to track.
- **#7 (one error format, `ProblemDetail`)** should keep the generic-message rule when it reshapes the body. Not added to #7's text yet; say if you want it noted there.
- **#33 (correlation ID in error responses):** a gap found in the drill (Q1). Added to the findings file in `54fdcb7`, to be done with #7.
