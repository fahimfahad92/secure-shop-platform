# Plan — OrderService.create: Product call first, no connection held, row only for a placed order

## Approach
Option B (analysis, approved 2026-11-29):
- `create` loses `@Transactional`.
- It calls Product with no connection held, checks the reply and the stock, then makes one `save` of a priced `PENDING` order.
- A failure writes nothing, answers as today (400 / 409 / 503; a bad reply 503 instead of 500), and logs one line:
  - fields: `sub`, `productId`, `quantity`, outcome code, dependency, cause
  - WARN for `PRODUCT_NOT_FOUND` / `INSUFFICIENT_STOCK`
  - ERROR for `PRODUCT_UNAVAILABLE` / `PRODUCT_REPLY_INVALID`
- Reply checks live in `ProductClient`, so `update` and `confirm` get them too.
- Commit 3 adds the one new status: `PENDING` → `REJECTED` when the product has been removed, on `PUT` and confirm. Confirm checks existence only, and Product down on confirm → 503 with nothing written.
- ADR-0015 is edited (not superseded) and re-graded in stage 4.

Branch: `review-findings` (== `main` @ `c91923a`). Docker Desktop must be running for the integration tests.

## Steps

### Commit 1: transition helper (behaviour-neutral)
1. **Test first:** none new. The existing `OrderServiceTest`, `OrderStatusTransitionsTest` and `OrderOwnershipTest` are the check, so they must stay green unchanged.
2. `OrderService.java`: extract a private `transition(userSub, id, IntSupplier change, OrderStatus target, String action)`. It runs the conditional update, then re-reads the order, then decides:
   - absent → 404 (`getById` throws)
   - 0 rows and already `target` → return the order
   - 0 rows otherwise → `refuse`

   `confirm` uses it. `cancel` uses it and keeps its window-closed message for `CONFIRMED`. `update` uses it with `target = null` (there is no "already there" for a quantity change).

### Commit 2: create rewrite, reply checks, Clock
3. **Tests first** (each fails today, unless marked *guard*):
   - **T18 test:** `CreateOrderConnectionTest.getOrders_whileCreateWaitsOnProduct_isServed`
     - Pool of 1, `connection-timeout=250`.
     - The `ProductClient` mock blocks on a `CountDownLatch`.
     - `POST /orders` runs on an executor. `GET /orders` → 200 and `[]`.
     - Release the latch → the `POST` is 201 `PENDING` → `GET` lists 1.
     - Today the `GET` gets 503.
   - **`ProductClientTest`**, new. It uses `MockRestServiceServer.bindTo(RestClient.builder())`, and the client is built directly, because `ProductClientConfig` would replace the mock's request factory.
     - `fetch_validReply_returnsSnapshot` *guard*
     - `fetch_404_throwsProductNotFound` *guard*
     - `fetch_500_throwsUnavailable` *guard*
     - `fetch_idMismatch_throwsInvalidReply`
     - `fetch_priceMissing_throwsInvalidReply`
     - `fetch_priceZero_throwsInvalidReply`
     - `fetch_priceNegative_throwsInvalidReply`
     - `fetch_stockMissing_throwsInvalidReply`
     - `fetch_stockNegative_throwsInvalidReply`
     - `fetch_malformedBody_throwsInvalidReply`. Today this is a raw `RestClientException`.
   - **`OrderProductLookupTest`:**
     - `createOrder_invalidProductReply_returns503AndWritesNothing`
     - *Guards*, row count 0 after each: `createOrder_unknownProduct_returns400AndWritesNothing`, `createOrder_quantityAboveStock_returns409AndWritesNothing`, `createOrder_productServiceUnreachable_returns503AndWritesNothing`. These replace the three current tests of the same cases.
   - **`OrderServiceTest`:**
     - `create_stampsTimestampsFromTheClock`: `createdAt`, `updatedAt` and `statusChangedAt` all equal the fixed `NOW`.
     - `create_productServiceDown_throwsAndPersistsNothing` *guard*.
   - **`OrderSchemaTest`**, new, JDBC on the migrated schema: `insert_zeroOrNegativePrice_violatesCheck`.
   - **Strict clock** in `OrderStatusTransitionsTest`:
     - `statusChangedAt_isSetOnCreateAndOnEachTransition` advances the test clock between steps and asserts `isEqualTo(clock.instant())`. Today `create` stamps with `Instant.now()`, so it fails.
     - `cancel_confirmedOutsideWindow_returns409` advances the test clock 31 minutes instead of backdating with Postgres `now()`.
4. **Test support:**
   - `MutableClock` (test, extends `Clock`, `set` / `advance`).
   - `TestClockConfig`: `@TestConfiguration` with a `@Primary` `MutableClock` bean. It's a different bean name, so no bean-definition override is needed.
   - Imported by the integration tests that read time.
5. `client/InvalidProductReplyException.java` (new) extends `ProductServiceUnavailableException`, so the existing 503 handler covers it. Its message names the product and the broken field, never the raw body.
6. `ProductClient.java`:
   - Catch `RestClientException`, not only `ResourceAccessException`, → unavailable. A deserialization failure → `InvalidProductReplyException`.
   - Then `validate(requestedId, snapshot)`: `id` equals the request, `price` non-null and > 0, `stock` non-null and ≥ 0.
7. `Order.java`:
   - Replace `@PrePersist onCreate` (`Instant.now()`) with a factory `Order.place(userSub, productId, quantity, unitPrice, Instant now)`. It sets the status `PENDING`, the total, and all three timestamps.
   - `@PreUpdate` stays. No production path updates through `save` since ADR-0016; recorded under Out of scope.
8. `OrderService.java` `create`:
   - Remove `@Transactional`.
   - `fetchProduct`, catching to log and rethrow:
     - `ProductNotFoundException` → WARN `PRODUCT_NOT_FOUND`
     - `InvalidProductReplyException` → ERROR `PRODUCT_REPLY_INVALID`
     - `ProductServiceUnavailableException` → ERROR `PRODUCT_UNAVAILABLE`
   - Stock check → WARN `INSUFFICIENT_STOCK`.
   - `orderRepository.save(Order.place(userSub, request.productId(), …, clock.instant()))`. The stored `productId` is the requested one, already checked to equal the reply's.
9. `V4__order_price_positive.sql`: `ALTER TABLE orders ADD CONSTRAINT orders_price_positive CHECK (unit_price > 0 AND total_price > 0);`

### Commit 3: product removed → REJECTED
10. **Tests first:**
    - `OrderStatusTransitionsTest`:
      - `put_productRemoved_rejectsOrderAndReturns409`: the `GET` afterwards shows `REJECTED` and `failureReason = "PRODUCT_REMOVED: Product 1 is no longer available"`.
      - `confirm_productRemoved_rejectsOrderAndReturns409`
      - `confirm_productServiceDown_returns503AndStaysPending`
      - `rejectedOrder_putConfirmCancel_eachReturn409`: ADR-0016's refusal row. The order is made `REJECTED` through the `PUT` flow, not by SQL.
      - `confirm_confirmedOrder_doesNotCallProduct`: idempotent confirm stays cheap.
    - `OrderServiceTest`: `update_productGone_rejectsAndThrows` (replaces `update_productGone_throwsProductNoLongerAvailable`), `confirm_productGone_rejectsAndThrows`, `confirm_productServiceDown_throwsAndWritesNothing`.
    - `OrderSchemaTest`: `insert_rejectedWithReason_isAllowed`, `insert_unknownStatus_violatesCheck`.
    - `OrderControllerSecurityTest` (from the PR #12 review), *guards*: `confirm_userRoleButNoScope_returns403`, `cancel_writeScopeButNoUserRole_returns403`.
11. `V5__order_rejected_status.sql`:
    - `DROP CONSTRAINT orders_status_check` (no `IF EXISTS`, so a wrong inferred name fails the migration loudly)
    - `ADD CONSTRAINT orders_status_check CHECK (status IN ('PENDING','CONFIRMED','CANCELLED','REJECTED'))`
    - `ADD COLUMN failure_reason VARCHAR(500)`
12. `OrderStatus.java`: add `REJECTED`, with a Javadoc saying it is system-owned and terminal (ADR-0015).
13. `Order.java`: `failureReason` field and getter (no setter).
14. `OrderRepository.java`: `reject(id, userSub, reason, now)`. It's `@Modifying @Transactional`, and sets `status = REJECTED, failureReason, statusChangedAt, updatedAt WHERE id AND userSub AND status = PENDING`.
15. `OrderService.java`:
    - **`update`:** on `ProductNotFoundException`, `transition(…reject…, REJECTED, "reject")` with reason `PRODUCT_REMOVED: Product N is no longer available`, then throw `ProductNoLongerAvailableException`. Its message becomes "Product N is no longer available; order M has been rejected".
    - **`confirm`:**
      1. Read the order. If `CONFIRMED`, return it (no Product call). If not `PENDING`, `refuse`.
      2. `fetchProduct`: 404 → reject as above, 409. Unavailable or invalid → 503, nothing written.
      3. Then the conditional `confirm` through `transition`.
16. `OrderResponse.java`: add `failureReason`, `null` unless `REJECTED`.

### After each commit
17. `./mvnw -B -ntp verify` in `backend/order-service` (Spotless included). Then shut down per the shut-down rule: `docker ps` shows no leftover Testcontainers, and no stray `java` process.

## Migrations / config
- `V4__order_price_positive.sql` (commit 2). **Before applying to the local dev DB:** `SELECT count(*) FROM order_schema.orders WHERE unit_price <= 0 OR total_price <= 0` must be 0, or the migration fails at startup. Tests run on a fresh container.
- `V5__order_rejected_status.sql` (commit 3).
- No property changes. The test-only pool settings go in `@TestPropertySource` on `CreateOrderConnectionTest`.

## Docs to update (stage 4)
- **ADR-0015** (edit, `Proposed`):
  - Status model: the in-flight example becomes profile `DELETE_PENDING` only. Order outcomes become `REJECTED` only, set on an existing order. The nullable-prices paragraph is removed.
  - "Rejected: inserting the row after the Product call" becomes "Order create: insert after the Product call", with the reason.
  - Stuck-row section: profile only.
  - Update the one-minute answer, Consequences, Verification (test names), Migration path, and Revisit trigger ("failed-create analytics needed beyond logs and metrics").
  - Then a re-grade with `architecture-kata-reviewer adr`. Report at `.review/adr/0015-round4-<date>.md`, and update the index score.
- **ADR-0016:**
  - The rules table row "`CREATING`, `FAILED`, `REJECTED`" becomes `REJECTED`, plus `PENDING` → `REJECTED` on `PUT` / confirm (product removed).
  - Confirm calls Product.
  - Verification: the commit 3 tests.
- **Threat model:**
  - T18 → `Verified`, with the T18 test, in the risk register, `stride/order-service.md` and the changelog.
  - T38: a control is added (reply checks, `ProductClientTest`) and it stays Open, in `stride/data-flows.md`.
  - T16: a note that step 5's `reserve-stock` needs a release or an expiry when the order `INSERT` fails after a reservation.
- **Findings:**
  - #2 → Done, `git mv` to `done/`.
  - #22 → Done, `done/`.
  - #30 gets a progress pointer.
  - #34: its "stuck `CREATING` trace row" sentence becomes "a crash leaves nothing; the double submit stays".
- `docs/services/order-service.md`: the create flow, the error table (bad reply → 503), `REJECTED` and `failureReason`, the confirm Product check, V4 / V5 in the migrations table.
- `project-ideas/03-service-to-service-m2m-security/requirements.md`: the same `reserve-stock` compensation note as T16.
- `tasks/tx-order-get-all/task.md`: the "failed orders are listed" note becomes "no failed create rows exist (Option B); `REJECTED` orders are listed".

## Commits
1. `refactor(order): one helper for conditional status transitions`
2. `fix(order): call Product Service before saving and check its reply (#2, #22, T18)`
3. `feat(order): reject an order whose product was removed (ADR-0016)`
4. `docs: ADR-0015 order create inserts after the Product call; T18 verified; #2, #22 done` (stage 4)

## Risks and rollback
- **Existing local rows** with price ≤ 0 break V4 at startup. Run the count query first, and fix or delete any such row.
- **Inferred constraint name** `orders_status_check`: if it's wrong, V5 fails in the tests (fresh container), not silently.
- **Behaviour change on confirm:** it now makes a Product call of up to 5 s. Decided on 2026-11-22. Confirm stays connection-free during the call.
- **The `@Primary` test clock** could leak into a test that expects real time. Only test classes that import it get it.
- **Rollback:** revert the commits. V4 and V5 are forward-only, so a revert also needs `V6` to drop the constraints and the column. For a local dev DB, `flyway clean` is acceptable.

## Out of scope
- #34 idempotency key: step 6a.
- #35 `Order.setStatus`: step 6a.
- T16 stock reservation: step 5. The compensation note is added in stage 4.
- `@PreUpdate` still using `Instant.now()`: no production `save` updates an order since ADR-0016. Goes with #35 in step 6a, noted in #35's file in stage 4.
- `getAll` / `getById` `readOnly` and `delete`'s `@Transactional`: `tx-order-get-all`, `tx-order-get-by-id`, `tx-order-delete`.
- `ProblemDetail` error shape (#7): step 6a.
