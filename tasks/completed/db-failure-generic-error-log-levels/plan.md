# Plan — #31: generic client error on DB failures, log level tells busy from outage

## Approach
Fahim approved the recommendations on 2026-11-14:
1. An outage answers `503`, like a busy pool.
2. The `503` message is "Service temporarily unavailable, try again later".
3. `Retry-After` stays `1`.
4. An outage logs at ERROR with the cause's stack trace.

The handler sorts each failure to open a transaction into one of three cases, using the cause Hikari attaches to its timeout exception:

| Case | Response | Log |
|---|---|---|
| busy (no cause) | `503` + generic message | WARN, message only |
| outage (cause present) | the same `503` | ERROR + stack |
| other | `500` "Internal error" | ERROR + stack |

The same change goes into order-, product- and user-service. Target: `secure-shop-platform`, branch `review-findings`.

## Steps
Per service: order, product, user. Paths under `backend/<service>/`.

1. **Tests first:**
   - **New `src/test/java/.../exception/GlobalExceptionHandlerTest.java`.** A plain unit test with no Spring context, `@ExtendWith(OutputCaptureExtension.class)`, `new GlobalExceptionHandler()`. Exceptions are built the way `HikariPool.createTimeoutException` builds them (HikariCP 6.3.2 source):
     - **`poolBusy_answers503_logsWarn`:** `CannotCreateTransactionException("Could not open JPA EntityManager for transaction", new SQLTransientConnectionException("<svc>-pool - Connection is not available, request timed out after 3000ms (total=5, active=5, idle=0, waiting=1)"))`. Expect:
       - status `503` and `Retry-After: 1`
       - body `status` 503 and `message` "Service temporarily unavailable, try again later"
       - the output contains `WARN` and `DB pool exhausted`, and does not contain `ERROR`
     - **`dbUnreachable_answers503_logsError`:** the same, but the `SQLTransientConnectionException` has as its cause `new SQLException("Connection to localhost:5432 refused", "08001")`. Expect:
       - the same status, header and body
       - the output contains `ERROR`, `DB unreachable` and `Connection to localhost:5432 refused`
     - **`otherFailure_answers500_logsError`:** `CannotCreateTransactionException("...", new IllegalStateException("boom"))`. Expect `500`, message "Internal error", and an output containing `ERROR`.
     - **All three, no stack in the response (Fahim, 2026-11-14):** the body has exactly the keys `timestamp`, `status`, `error` and `message`. It never contains a stack trace (`	at `, `trace`), an exception class name (`Exception`), "database", "SQL" or the pool name. The stack trace goes to the server log only (ERROR cases).
   - **`PoolTimeoutTest.exhaustedPoolAnswers503`:** the expected message changes to "Service temporarily unavailable, try again later". Also add `jsonPath("$.trace").doesNotExist()` and `jsonPath("$.exception").doesNotExist()`.
   - Run `./mvnw -B -ntp spotless:apply test -Dtest='GlobalExceptionHandlerTest,PoolTimeoutTest'` and record the failures. Expected: the message assertions fail in all four tests, the outage test also fails on the log level (WARN today), and the `500` test passes already (it pins existing behaviour).
2. **Proposed patch (review stop):** `GlobalExceptionHandler.java` in the 3 services:
   - `isPoolTimeout(Throwable)` is replaced by `findPoolTimeout(Throwable)`, which returns the `SQLTransientConnectionException` or `null`.
   - `handleNoTransaction`:
     - **found, cause `null`:** `log.warn("DB pool exhausted: {}", timeout.getMessage())`
     - **found, cause present:** `log.error("DB unreachable: {}", timeout.getMessage(), timeout.getCause())`
     - **both:** `503`, `Retry-After: 1`, body `body(SERVICE_UNAVAILABLE, "Service temporarily unavailable, try again later")`
     - **not found:** unchanged, `log.error("Could not open a database transaction", ex)` + `500` "Internal error"
   - The Javadoc is rewritten: the client gets the same generic answer for busy and outage; the log level tells them apart; why (internals stay hidden, and the client's action is the same).
   - The diff goes to `tasks/db-failure-generic-error-log-levels/patch-proposed.diff`, checked with Spotless and `test-compile`, then reverted. Stop for review.
3. **After approval:** apply the diff, then run `./mvnw -B -ntp verify` per service.

## Migrations / config
None.

## Docs to update
In stage 4:
- **`docs/development.md` → Database connections:** the pool-timeout bullet gets the generic message and the two log levels (WARN `DB pool exhausted`, ERROR `DB unreachable` + cause). The "Today a stopped Postgres also shows up this way … (finding #31)" sentence is removed.
- **`.review/best-practice-findings/README.md`:** #31 → `Done <date> (<commit>)` with a `**Status:**` line (Status column convention).
- **Threat model:** none. No control or status change; T18 is about holding connections, not error text.

## Commits
1. `fix(api): generic 503 on DB failures, ERROR log when the DB is unreachable` — handlers + tests, 3 services
2. In stage 4, with the docs: `docs: DB failure responses and log levels, mark finding #31 done`

#32 (from `ci-testcontainers-docker-api`) also goes into the findings file in its own stage 4. Whichever task closes first commits first; each commit touches only its own finding.

## Risks and rollback
| Risk | Mitigation |
|---|---|
| A future Hikari no longer attaches the last failure as the cause | `GlobalExceptionHandlerTest` pins the shape from the 6.3.2 source; on a Hikari bump, rerun the stopped-Postgres manual check (stage 4) |
| The log-capture test is brittle against the log format | Assert only the level token and the message fragments, not the full line |
| The stale cause after a short blip logs a busy timeout at ERROR | Accepted (it errs towards telling developers); stated in the Javadoc |

Rollback: revert commit 1.

## Out of scope
- #7 (one error format, `ProblemDetail`)
- metrics per case (step 6)
- `Retry-After` tuning
- the Gateway (no DB)
