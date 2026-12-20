# Patch — #31: generic client error on DB failures, log level tells busy from outage

Target: `secure-shop-platform`, branch `review-findings`.

## What changed
| File | Change |
|---|---|
| `backend/*/src/main/java/.../exception/GlobalExceptionHandler.java` (×3) | `isPoolTimeout` → `findPoolTimeout` (returns Hikari's `SQLTransientConnectionException` or `null`). No timeout found: `500` "Internal error" + ERROR with the stack (unchanged). Timeout with no cause: WARN `DB pool exhausted: <msg>`. Timeout with a cause: ERROR `DB unreachable: <msg>` + the cause's stack. Both timeout cases: `503`, `Retry-After: 1`, "Service temporarily unavailable, try again later". Javadoc rewritten: generic-answer rule, the three cases, the stale-cause edge |
| `backend/*/src/test/java/.../exception/GlobalExceptionHandlerTest.java` (×3, new) | Unit test, `OutputCaptureExtension`: `poolBusy_answers503_logsWarn`, `dbUnreachable_answers503_logsError`, `otherFailure_answers500_logsError`. Each body has only `timestamp`/`status`/`error`/`message`, with no `database`, `SQL`, `Exception`, `pool`, stack line or `trace` |
| `backend/*/src/test/java/.../PoolTimeoutTest.java` (×3) | New message; `$.trace` and `$.exception` must not exist |

## Tests
- **Red run** (`spotless:apply test -Dtest='GlobalExceptionHandlerTest,PoolTimeoutTest'`): each service had 4 tests and 3 failures.
  - `PoolTimeoutTest`: expected the new message, got "Database busy, try again".
  - `poolBusy`: the message assertion.
  - `dbUnreachable`: the message assertion, the same line, so the log-level check wasn't reached.
  - `otherFailure`: green, pinning existing behaviour.
- **Green run** (`./mvnw -B -ntp verify`, Spotless included):

  | Service | Tests | `GlobalExceptionHandlerTest` | Result |
  |---|---|---|---|
  | order-service | 45 (+3), 0 failures | 3/3 | BUILD SUCCESS |
  | product-service | 30 (+3), 0 failures | 3/3 | BUILD SUCCESS |
  | user-service | 29 (+3), 0 failures | 3/3 | BUILD SUCCESS |

- **Log samples from the run:**
  - `ERROR ... GlobalExceptionHandler -- DB unreachable: order-service-pool - Connection is not available, ...`
  - `WARN ... GlobalExceptionHandler -- DB pool exhausted: order-service-pool - ...`
  - `PoolTimeoutTest` (real pool, healthy DB) logs `DB pool exhausted`, which confirms a real busy timeout has no cause.
- **Cleanup:** the test containers were reaped and nothing is left.

## Proposed patch review
`patch-proposed.diff` (3 files, +108 −54) was approved by Fahim on 2026-11-14 and applied with `git apply`. The applied diff is byte-identical to the reviewed one.

Plan change before the patch (Fahim): "no stack in the client response" became an explicit test rule (key whitelist + forbidden fragments).

## Deviations from the plan
- **The red run.** The plan expected the outage test to fail on the log level. It failed earlier, on the message assertion at the same line, so the log-level check didn't run until the green run, where it passes.

## Commits
`82e0c92` — fix(api): generic 503 on DB failures, ERROR log when the DB is unreachable (9 files, +429 −57). Not pushed.
