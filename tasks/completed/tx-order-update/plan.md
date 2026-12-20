# Plan — #30 + status gap: order update (stock re-checked), confirm and cancel actions; no @Transactional

## Approach
From `analysis.md` (revisions 1–3 and Decisions taken, 2026-11-22).

**API:**
- `PUT /orders/{id}` changes **only** `quantity`, and only while `PENDING`. It re-checks stock with Product Service and keeps the creation price.
- `POST /orders/{id}/confirm` and `POST /orders/{id}/cancel` change status. No request carries a status.

**Rules:**

| From | `PUT` (quantity) | confirm | cancel |
|---|---|---|---|
| `PENDING` | ✅ (409 not enough stock, 409 product gone, 503 Product down) | → `CONFIRMED` | → `CANCELLED` |
| `CONFIRMED` | 409 | 200, no change | → `CANCELLED` within `orders.cancel-window` (30 min) of confirmation; else 409 |
| `CANCELLED` | 409 | 409 | 200, no change |
| `CREATING` / `FAILED` / `REJECTED` (added by `tx-order-create`) | 409 | 409 | 409 |

**Mechanism:**
- **No `@Transactional` in `OrderService`.** Every write is a **conditional update**, a single `UPDATE … WHERE id AND user_sub AND <allowed source state>`, declared on the repository as `@Modifying` with its own `@Transactional`. That's ADR-0015's "each repository call commits on its own"; `tx-99` bans the annotation in `..service..` and `..controller..` only.
- **If 0 rows change**, the service re-reads the order: absent → 404; already in the target state → 200; otherwise → 409, with a message naming the state.
- This removes the detached-`merge` race found in revision 3: a slow `PUT` can no longer write `PENDING` back over a concurrent cancel.
- **The owner triggers the actions** until payment exists (revisit trigger in ADR-0016).

**One choice not raised as a decision:** request bodies reject unknown fields (`spring.jackson.deserialization.fail-on-unknown-properties=true`), so an old client sending `"status"` to `PUT` gets **400**, not a silent 200. This is revision 1's decision 6 recommendation, and it became relevant again when `PUT` was kept. It also makes `POST /orders` strict: a client-sent `unitPrice` gets 400 instead of being silently ignored. `ProductSnapshot` (the Product Service response) is the one place that must stay tolerant, so it gets `@JsonIgnoreProperties(ignoreUnknown = true)`, which matches its existing comment.

## Steps
1. **Tests first** (they fail today because the endpoints, the queries and the column don't exist, or because `PUT` sets status). New test classes:
   - **`OrderServiceTest`** (unit, mocks):
     - `update_pending_checksStockAndChangesQuantityKeepingCreationPrice`
     - `update_notPending_throwsConflictWithoutCallingProduct`
     - `update_insufficientStock_throwsAndWritesNothing`
     - `update_productGone_throwsProductNoLongerAvailable`
     - `update_productServiceDown_throwsAndWritesNothing`
     - `update_statusChangedDuringProductCall_throwsConflict` (the repository returns 0 rows; the re-read shows `CANCELLED`)
     - `update_ownedBySomeoneElse_throwsNotFound`
     - `confirm_pending_confirms`
     - `confirm_alreadyConfirmed_isIdempotent`
     - `confirm_cancelled_throwsConflict`
     - `confirm_notFound_throws`
     - `cancel_pending_cancels`
     - `cancel_confirmedWithinWindow_cancels`
     - `cancel_confirmedAfterWindow_throwsConflict`
     - `cancel_alreadyCancelled_isIdempotent`
     - `cancel_notFound_throws`
   - **`OrderStatusTransitionsTest`** (new, integration with Testcontainers Postgres and MockMvc, real SQL):
     - `confirmThenCancel_withinWindow_endsCancelled`
     - `cancel_confirmedOutsideWindow_returns409` (moves `status_changed_at` back 31 min with `JdbcTemplate`)
     - `confirm_twice_secondIs200AndUnchanged`
     - `put_withStatusField_returns400`
     - `put_onConfirmedOrder_returns409AndLeavesItUnchanged`
     - `put_whileCancelledDuringProductCall_staysCancelled` (the `ProductClient` stub cancels the order through the API, then returns: a deterministic race)
     - `confirm_anotherUsersOrder_returns404`
     - `statusChangedAt_isSetOnCreateAndOnEachTransition`
   - **`OrderControllerSecurityTest`:**
     - `confirm_noToken_returns401`, `cancel_noToken_returns401`
     - `confirm_readScopeOnly_returns403`, `cancel_readScopeOnly_returns403`
   - **Changed tests:**
     - `OrderServiceTest.update_recalculatesTotalPriceAndUpdatesStatus` is replaced by the `update_*` tests above.
     - `OrderOwnershipTest` `PUT` bodies drop `status`.
     - `ownerCanReadUpdateAndDeleteTheirOwnOrder` also calls confirm.

   Run them and record the failing run.
2. **`db/migration/V3__order_status_changed_at.sql`**: `ADD COLUMN status_changed_at TIMESTAMPTZ`, backfill from `updated_at`, then `SET NOT NULL`, and add an index on `(status, status_changed_at)` for ADR-0015's stuck-row query.
3. **`model/Order.java`:**
   - add the `statusChangedAt` field
   - `@PrePersist` sets it
   - remove `setStatus`: nothing outside the repository queries changes status any more
4. **`repository/OrderRepository.java`:** three `@Modifying @Transactional @Query` methods, each returning `int`. All three set `updatedAt` explicitly, because bulk JPQL updates skip `@PreUpdate`.
   - `updateQuantity(id, sub, quantity, totalPrice, now)` with `WHERE … status = PENDING`
   - `confirm(id, sub, now)` with `WHERE … status = PENDING`
   - `cancel(id, sub, now, cutoff)` with `WHERE … (status = PENDING OR (status = CONFIRMED AND statusChangedAt > :cutoff))`
5. **`config/OrderProperties.java`** (new): a `@ConfigurationProperties("orders")` record with `Duration cancelWindow` (default 30 m; `@Validated`, must be positive).
6. **`config/ClockConfig.java`** (new): a `Clock` bean (`Clock.systemUTC()`), so the service uses one clock for `now` and `cutoff`, and unit tests can use a fixed one.
7. **`service/OrderService.java`:**
   - remove the `@Transactional` from `update` (`:60`)
   - rewrite `update`: read the order (404); if not `PENDING`, 409 before calling Product; `fetchProduct`, where `ProductNotFoundException` → `ProductNoLongerAvailableException`; stock check (409); `updateQuantity` with the stored `unitPrice`; if 0 rows, re-read and refuse
   - add `confirm` and `cancel` (conditional update, then the re-read rules), each returning the re-read order
   - a WARN log line on each refusal: order id, `sub`, action, current status

   Neither new method gets `@Transactional`. `create` and `delete` are unchanged (their own tasks).
8. **`exception/OrderStateConflictException.java`** and **`ProductNoLongerAvailableException.java`** (new) → **409** in `GlobalExceptionHandler`, with `body()`'s 4-key shape. Also add a handler for `HttpMessageNotReadableException` → 400 "Malformed or unknown fields in request body", with the same shape, so the new strictness doesn't fall back to Boot's default body. The message never echoes the payload.
9. **`dto/UpdateOrderRequest.java`:** `quantity` only (`@NotNull @Min(1)`).
10. **`controller/OrderController.java`:** `@PostMapping("/{id}/confirm")` and `@PostMapping("/{id}/cancel")`, each returning `200 OrderResponse`, the owner from `jwt.getSubject()`. Security falls under `anyRequest()` (`orders:write` + user role), with no `SecurityConfig` change.
11. **`application.properties`:** `orders.cancel-window=30m`, `spring.jackson.deserialization.fail-on-unknown-properties=true`. **`client/ProductSnapshot.java`:** `@JsonIgnoreProperties(ignoreUnknown = true)`.
12. **ADR-0016:** `docs/adr/0016-order-status-changes-only-through-actions.md`, `Proposed`, Category `architecture`, Impact `normal`, Step 2, Drivers T15, #30, ADR-0015.
    - **Options:** action endpoints with conditional updates (chosen); a `status` field with transition validation; `PATCH /orders/{id}/status`; refusing only system values; `PATCH` vs `POST` for actions; load-modify-save with `@Version` instead of conditional updates.
    - **Decision outcome:** the rules table, the window, idempotency, the owner as trigger until payment.
    - **Residual risk:** an owner can still confirm their own order; lost updates on the *other* services are still #8.
    - **Revisit triggers:** payment (who confirms or cancels), a shipping state (when cancelling must stop), a frontend cart.
    - Graded in a **fresh session**.
13. **ADR-0015** (`Proposed`, edited in place):
    - Status model bullet: "`tx-order-update` has to reject them in `PUT`" → "no request carries a status (ADR-0016)"
    - Verification: the `PUT` line → the ADR-0016 tests
    - Migration path: "Order `update` (rejects system-owned statuses …)" → "Order `update`, `confirm`, `cancel` (ADR-0016)"
    - Related: add 0016
14. **Docs:**
    - `docs/services/order-service.md`: endpoints, the request without `status`, the rules table, the window, the error codes; `:123` (no stock re-check) and `:124` (status gap) are removed
    - `docs/architecture.md:361`: the "Order status" row in Next plans is removed, or marked done with ADR-0016
    - Postman: the `PUT` body without `status`, plus Confirm and Cancel requests
    - `postman/order-service-curl.md`: the same
15. **Threat model:**
    - `risk-register.md` T15: Fixed in `6` → `2`, Status → `Verified`, Evidence = the PR + `OrderStatusTransitionsTest.put_withStatusField_returns400`, `cancel_confirmedOutsideWindow_returns409`, `OrderServiceTest.update_insufficientStock_throwsAndWritesNothing`, residual DREAD. Residual: the owner self-confirms, until payment.
    - `stride/order-service.md` T15: Control today = action endpoints + conditional updates + the stock re-check (names the code and tests); Gap = self-confirm until payment.
    - `changelog.md`: an entry.
16. **Findings file:**
    - #30: progress line (`update` done; `confirm` and `cancel` added with no `@Transactional`)
    - #8: a note that Order status and quantity changes are now conditional updates, so orders no longer need `@Version` for these paths; products and profiles still do
17. **Run** `./mvnw -B -ntp verify` and `spotless:check` for order-service, plus the Gateway's suite (no change expected there).

## Migrations / config
- `V3__order_status_changed_at.sql` (step 2).
- `orders.cancel-window=30m` and `spring.jackson.deserialization.fail-on-unknown-properties=true` in order-service `application.properties`.
- No realm, Gateway or CI changes.

## Docs to update
- New ADR-0016 and its index row.
- ADR-0015: wording in the status model, Verification, Migration path and Related.
- `docs/services/order-service.md`, `docs/architecture.md`, Postman (collection + curl).
- Threat model: T15 register row, the STRIDE file, the changelog.
- Findings file: #30 and #8 notes.
- Task docs:
  - `tx-order-create`: it can rely on "no request sets status". Its `tx-order-update` dependency is met once this merges.
  - `tx-order-get-*`: no change.

## Commits
Target `secure-shop-platform`, branch `review-findings`:
1. `feat(order): status_changed_at and conditional status-transition queries`: V3, `Order`, `OrderRepository`.
2. `feat(order)!: confirm and cancel actions; PUT changes quantity only and re-checks stock`: service, controller, DTO, exceptions, handler, config, Jackson strictness, `ProductSnapshot`, tests. `BREAKING CHANGE: PUT /orders/{id} no longer accepts status`.
3. `docs(adr): add ADR-0016, order status changes only through actions`: ADR-0016, index, ADR-0015 wording.
4. `docs: order API, threat model T15, findings #8 and #30`: service docs, architecture, Postman, threat model, findings.

Interview-Preparation `main`: the task docs (plan, patch, close, drill as they come).

## Risks and rollback
- **API break:** `PUT` without `status`, and unknown fields → 400 on all order request bodies. The clients are Postman and the tests only, and both are updated here. Rollback: revert commit 2; V3 is additive and can stay.
- **Global strict JSON** could reject a legitimate extra field from another caller. The only other inbound caller is the Gateway relaying the browser, with no frontend yet. `ProductSnapshot` stays tolerant on purpose.
- **Bulk JPQL updates skip entity callbacks.** `updatedAt` and `statusChangedAt` are set explicitly in each query, and a test checks `statusChangedAt`.
- **Clock:** the cutoff and `now` both come from the app's `Clock`, not the DB's `now()`, so there's one time source. With several pods, clock skew is small next to a 30 min window.
- **`@Transactional` on repository methods** might be read as breaking ADR-0015. It doesn't: ADR-0015's rule is "each repository call commits on its own", and the ADR-0016 text says so, so the grader sees it.
- **The Product call adds up to 5 s to `PUT`**, the same as `create`. No connection is held during it (no transaction, OSIV off).

## Out of scope
- **The new status values** (`CREATING`, `FAILED`, `REJECTED`) and their tests: `tx-order-create`. The rules here already refuse them, because no conditional update has them as a source state.
- **`DELETE /orders/{id}` vs keeping history:** `tx-order-delete` (noted in its task).
- **Payment-driven confirm and cancel:** #01 v2, the revisit trigger in ADR-0016.
- **`POST /orders` idempotency:** #34.
- **`@Version` for products and profiles:** #8.
- **Stock reservation or decrement:** `architecture.md` Next plans and #03 (step 5).
- **Explicit security matchers:** #18–#20, which must then list `/orders/{id}/confirm` and `/orders/{id}/cancel`.
