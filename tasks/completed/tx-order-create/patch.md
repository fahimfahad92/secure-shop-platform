# Patch — OrderService.create: Product call first, no connection held, row only for a placed order

## What changed
Proposed, not yet applied. The diffs are relative to the `secure-shop-platform` root and apply in order: `patch-proposed-1.diff` → `-2` → `-3`. One diff per planned commit.

| Diff | File | Change |
|---|---|---|
| 1 | `service/OrderService.java` | `transition(userSub, id, change, alreadyDone, refusal)`: conditional update → re-read → 404 / already-there / 409. `update`, `confirm` and `cancel` use it. The cancel window message moves to `cancelWindowClosed`. No behaviour change |
| 2 | `service/OrderService.java` | `create` loses `@Transactional`. `fetchProduct` runs first, then the stock check, then `save(Order.place(…, clock.instant()))`. Each failure logs one line and is rethrown: WARN for `PRODUCT_NOT_FOUND` / `INSUFFICIENT_STOCK`, ERROR with the stack for `PRODUCT_UNAVAILABLE` / `PRODUCT_REPLY_INVALID`. The stored `productId` is the requested one |
| 2 | `client/ProductClient.java` | Catches any other `RestClientException` → `InvalidProductReplyException("unreadable body")`. `validate`: empty body, id mismatch, price null or ≤ 0, stock null or < 0 |
| 2 | `exception/InvalidProductReplyException.java` (new) | Extends `ProductServiceUnavailableException`, so it's 503 through the existing handler. The message names the field, never the body |
| 2 | `exception/ProductServiceUnavailableException.java` | A protected `(String, Throwable)` constructor for the subclass |
| 2 | `model/Order.java` | `@PrePersist onCreate` (`Instant.now()`) is replaced by `Order.place(userSub, productId, quantity, unitPrice, now)` |
| 2 | `db/migration/V4__order_price_positive.sql` (new) | `orders_price_positive CHECK (unit_price > 0 AND total_price > 0)` |
| 3 | `service/OrderService.java` | `rejectProductRemoved`: a conditional reject through `transition`, a WARN, and it returns the 409. `update` uses it on `ProductNotFoundException`. `confirm`: read → `CONFIRMED` returns at once (no Product call) → not `PENDING` refuses → `fetchProduct` (404 rejects; down / invalid → 503) → conditional confirm |
| 3 | `repository/OrderRepository.java` | `reject(id, userSub, reason, now)`: `PENDING` → `REJECTED`, sets `failureReason`, `statusChangedAt`, `updatedAt` |
| 3 | `model/OrderStatus.java` | `REJECTED`, with Javadoc: system-owned, terminal |
| 3 | `model/Order.java` | `failureReason` (`length = 500`), getter only |
| 3 | `dto/OrderResponse.java` | `failureReason` after `status` |
| 3 | `exception/ProductNoLongerAvailableException.java` | The constructor takes `(productId, orderId)`. Message: "Product N is no longer available; order M has been rejected" |
| 3 | `db/migration/V5__order_rejected_status.sql` (new) | Drops and re-adds `orders_status_check` with `REJECTED`. Adds `failure_reason VARCHAR(500)` |

Tests, already in the working tree:

| File | Tests |
|---|---|
| `CreateOrderConnectionTest` (new) | `getOrders_whileCreateWaitsOnProduct_isServed` (T18) |
| `client/ProductClientTest` (new) | 10 tests: valid, 404, 500, id mismatch, price missing / 0 / negative, stock missing / negative, malformed body |
| `OrderSchemaTest` (new) | `insert_zeroOrNegativePrice_violatesCheck`, `insert_rejectedWithReason_isAllowed`, `insert_unknownStatus_violatesCheck` |
| `MutableClock`, `TestClockConfig` (new) | A `@Primary` test clock |
| `OrderProductLookupTest` | Three tests renamed to `…AndWritesNothing`, with before/after row counts. Added `createOrder_invalidProductReply_returns503AndWritesNothing` |
| `OrderStatusTransitionsTest` | `@Import(TestClockConfig)`. Strict `statusChangedAt_isSetOnCreateAndOnEachTransition`. `cancel_confirmedOutsideWindow_returns409` advances the app clock (no Postgres `now()` backdating). Added `put_productRemoved_rejectsOrderAndReturns409`, `confirm_productRemoved_rejectsOrderAndReturns409`, `confirm_productServiceDown_returns503AndStaysPending`, `rejectedOrder_putConfirmCancel_eachReturn409`, `confirm_confirmedOrder_doesNotCallProduct` |
| `service/OrderServiceTest` | Added `create_stampsTimestampsFromTheClock`, `create_productServiceDown_throwsAndPersistsNothing`, `update_productGone_rejectsAndThrows` (replaces `…throwsProductNoLongerAvailable`). The confirm tests are rewritten for read-first: `confirm_pending_checksProductAndConfirms`, `…alreadyConfirmed_isIdempotentWithoutCallingProduct`, `…cancelled_throwsConflictWithoutCallingProduct`, `…notFound_throws`, `…cancelledDuringProductCall_throwsConflict`, `…productGone_rejectsAndThrows`, `…productServiceDown_throwsAndWritesNothing` |
| `OrderControllerSecurityTest` | `confirm_userRoleButNoScope_returns403`, `cancel_writeScopeButNoUserRole_returns403` (guards) |

## Tests
- **Failing run (step 2):**
  - `./mvnw -B -ntp test-compile` failed with `cannot find symbol` for `InvalidProductReplyException`, `OrderStatus.REJECTED` and `OrderRepository.reject`.
  - Then, with the 3 test files that don't compile set aside for one run (`-Dtest=CreateOrderConnectionTest,OrderSchemaTest,OrderStatusTransitionsTest`):
    - `CreateOrderConnectionTest.getOrders_whileCreateWaitsOnProduct_isServed`: **`Status expected:<200> but was:<503>`**. T18 reproduced: the create's transaction held the only connection during the Product call.
    - `statusChangedAt_isSetOnCreateAndOnEachTransition`: `expected: 2026-11-29T10:00:00Z` (create stamped `Instant.now()`).
    - The commit 3 tests failed, e.g. `confirm_productRemoved…`: `expected:<409> but was:<200>`.
    - `OrderSchemaTest` didn't start (`WebEnvironment.NONE` has no `HttpSecurity`). That's a test bug, fixed to `MOCK`.
- **Pre-check before review:**
  - All three diffs applied: `./mvnw -B -ntp verify` gave **101 tests, 0 failures, 0 errors, BUILD SUCCESS**, Spotless check passed, and 0 `Apparent connection leak` warnings.
  - One test bug was found and fixed first: `rejectedOrder_putConfirmCancel_eachReturn409` re-stubbed with `given(mock.call())` while the mock was still stubbed to throw. It now uses `willReturn(…).given(…)`.
  - The new log lines appear as designed, e.g. `Order create for user refused: INSUFFICIENT_STOCK (product 1, quantity 4, dependency product-service): …`.
- **Diffs checked:** production code reset to `HEAD`, then `git apply --check` + `git apply` of 1 → 2 → 3, then `diff -r` against the tested tree. The Java files are identical; the two SQL files differ only in CRLF line endings. Production code reset to `HEAD` again.
- **Environment:** Docker Desktop was started for Testcontainers, then stopped. No container, `java` or Docker process left.

## Proposed patch review
Approved 2026-11-29 as proposed (three diffs, three commits). No changes asked for.

## Applied
- `patch-proposed-1.diff` applied alone with the **original** tests (new tests stashed): `./mvnw -B -ntp verify`, 74 tests, 0 failures, BUILD SUCCESS. The refactor is behaviour-neutral.
- `-2` and `-3` applied, new tests restored: `./mvnw -B -ntp verify`, **101 tests, 0 failures, 0 errors**, Spotless passed, 0 `Apparent connection leak` warnings. Same as the pre-check; no deviation from the reviewed diffs.
- Docker Desktop started for the runs and stopped after them; no container, `java` or Docker process left.

## Deviations from the plan
- `InvalidProductReplyException` is in `exception/`, not `client/`, next to `ProductServiceUnavailableException` and the other mapped exceptions.
- `OrderSchemaTest` holds the commit 2 test (price) and the commit 3 tests (status). When committing, the commit 3 tests go in with commit 3.
- One diff per commit (`patch-proposed-1/2/3.diff`) instead of one `patch-proposed.diff`, so each planned commit can be reviewed alone.

## Commits
On `review-findings`, pushed, merged to `main` as PR #16 (`11e2351`, 2026-11-29; CI `build / order-service` green):
- `633e8cf` refactor(order): one helper for conditional status transitions
- `67931e6` fix(order): call Product Service before saving and check its reply (#2, #22, T18)
- `6d3560d` feat(order): reject an order whose product was removed (ADR-0016)

Each tree was tested on its own: 1 = 74 tests (original suite), 2 = 89 (temporary `git worktree`), 3 = 101. Commit 2 got versions of `OrderServiceTest`, `OrderStatusTransitionsTest` and `OrderSchemaTest` without the commit 3 tests (`OrderSchemaTest` without the `failure_reason` column, which V5 adds).
