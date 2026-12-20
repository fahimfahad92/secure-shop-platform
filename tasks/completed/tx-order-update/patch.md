# Patch — #30 + status gap: order update (stock re-checked), confirm and cancel actions; no @Transactional

## What changed
| File | Change |
|---|---|
| `backend/order-service/src/main/resources/db/migration/V3__order_status_changed_at.sql` | New: `status_changed_at TIMESTAMPTZ`, backfilled from `updated_at`, then `NOT NULL`; index on `(status, status_changed_at)` |
| `.../model/Order.java` | `statusChangedAt` field (set in `@PrePersist`) and its getter |
| `.../repository/OrderRepository.java` | `updateQuantity`, `confirm`, `cancel`: `@Modifying @Transactional @Query` conditional updates, each returning the changed row count; `updatedAt` / `statusChangedAt` set in the query |
| `.../service/OrderService.java` | `update` (refused unless `PENDING`; stock re-checked; a removed product → `ProductNoLongerAvailableException`; creation price kept; re-read on 0 rows), new `confirm`, new `cancel` (cutoff = `clock` − `orders.cancel-window`), WARN on each refusal. The `@Transactional` on `update` is removed; the new methods have none. Constructor takes `OrderProperties` and `Clock` |
| `.../controller/OrderController.java` | `POST /orders/{id}/confirm`, `POST /orders/{id}/cancel` |
| `.../dto/UpdateOrderRequest.java` | `quantity` only |
| `.../config/OrderProperties.java` | New: `@ConfigurationProperties("orders")` record, `cancelWindow` (`@NotNull`, must be positive) |
| `.../config/OrderConfig.java` | New: `Clock` bean; enables `OrderProperties` |
| `.../exception/OrderStateConflictException.java`, `ProductNoLongerAvailableException.java` | New; both → 409 |
| `.../exception/GlobalExceptionHandler.java` | 409 handler for both; `HttpMessageNotReadableException` → 400 with the 4-key body, never echoing the payload |
| `.../client/ProductSnapshot.java` | `@JsonIgnoreProperties(ignoreUnknown = true)` |
| `.../resources/application.properties` | `orders.cancel-window=30m`; `spring.jackson.deserialization.fail-on-unknown-properties=true` |
| `docs/adr/0016-order-status-changes-only-through-actions.md` | New, `Proposed`, Impact normal, review record empty |
| `docs/adr/README.md` | Index row 0016 |
| `docs/adr/0015-…md` | Context sentence, the status-model bullet, a Verification line, the Migration path step 2 and Related, all pointing at 0016 |
| `docs/adr/0005-…md` | Verification: the renamed test, plus the new rejection test |
| `docs/services/order-service.md` | Endpoint table, request bodies (no `status`, unknown fields → 400), "Changing an order" section, config rows, V3 row; removed the two "not restricted / no stock re-check" notes |
| `docs/architecture.md` | "Order status" gap row → done with ADR-0016; open: owner self-confirm until payment |
| `docs/threat-model/risk-register.md`, `stride/order-service.md` | T14 evidence: the renamed and new `OrderProductLookupTest` tests |
| `postman/secure-shop-platform.postman_collection.json`, `postman/order-service-curl.md` | `PUT` body without `status`; Confirm and Cancel requests |

Tests (kept in the working tree from step 2):
- `OrderServiceTest`: rewritten `update_*`; new `confirm_*`, `cancel_*`; constructor with a fixed `Clock`.
- `OrderStatusTransitionsTest`: new, 10 integration tests.
- `OrderControllerSecurityTest`: 4 new tests.
- `OrderOwnershipTest`: `PUT` bodies without `status`, plus a confirm.
- `OrderProductLookupTest`: split into `createOrder_pricesFromProductService` and `createOrder_clientSuppliedPrice_returns400AndCreatesNothing`.

## Tests
- **Failing run (step 2):** `./mvnw -B -ntp test-compile` failed with `cannot find symbol` for `OrderProperties`, `OrderStateConflictException`, `ProductNoLongerAvailableException`, `confirm` / `cancel` / `updateQuantity` and `getStatusChangedAt`, and the one-argument `UpdateOrderRequest`.
- **After applying the approved diff:** `./mvnw -B -ntp verify` (order-service) gave 74 tests, 0 failures, 0 errors, BUILD SUCCESS. There were 0 `Apparent connection leak` warnings, and `spotless:check` passed.
- The same result came from a pre-check run before the review, which caught `OrderProductLookupTest` (see Deviations).
- **Gateway suite not run:** no gateway file changed, and its `/orders/**` relay route has no method restriction (`RouteConfig.java:59`, `:72`).
- **Environment:** Docker Desktop was started for Testcontainers and stopped after each run, leaving no `java` process.

## Proposed patch review
- 2026-11-22, during review, Fahim asked that a removed product (on `PUT`) mark the order `REJECTED` with a reason. The answers were 1a (confirm checks the product too), 2a (409) and 3a (code + message), all deferred to `tx-order-create`, where `REJECTED` and `failure_reason` are added. They are recorded in `tx-order-create/task.md`.
- The diff was approved unchanged the same day and applied with `git apply`.
- Fahim said **not to commit yet**: ADR-0016 is reviewed first.

## Deviations from the plan
- **The strict-JSON fallout on `POST /orders`** (found in the pre-check). `OrderProductLookupTest.createOrder_pricesFromProductServiceAndIgnoresClientSuppliedPrice` asserted a client `unitPrice` was ignored; it is now refused with 400.
  - The test is split into `createOrder_pricesFromProductService` and `createOrder_clientSuppliedPrice_returns400AndCreatesNothing`.
  - The evidence lines that named it are updated: ADR-0005 Verification (allowed on an Accepted ADR; the decision is unchanged), T14 in the risk register, and the STRIDE order-service row.
- **`Order.setStatus` kept** (the plan said remove): the unit tests need it to build test orders. No request reaches it.
- **`ClockConfig` → `OrderConfig`:** one class holds the clock and enables `OrderProperties`.
- **Two extra integration tests:** `put_aboveStock_returns409` and `cancel_cancelled_isIdempotentAndConfirmIsRefused`.
- **T15 (register, STRIDE, changelog) and the findings notes (#30, #8) moved to stage 4:** T15's evidence needs the PR number.

## Commits
Target `secure-shop-platform`, branch `review-findings`, pushed 2026-11-22 (no PR yet; Fahim asked to commit and push for the day, before the ADR-0016 grade):
- `80b9880` — feat(order): status_changed_at and conditional status-transition queries
- `b2b3a54` — feat(order)!: confirm and cancel actions; PUT changes quantity only and re-checks stock
- `b483ee5` — docs(adr): add ADR-0016, order status changes only through actions
- `3f03998` — docs(order): order API changes, Postman, T14 evidence

If the grade asks for ADR changes, they go in a follow-up commit on the same branch.
