# Analysis — OrderService.create: Product call first, no connection held, row only for a placed order

> **Revised 2026-11-29.** Round 1 recommended "`CREATING` first" (Option A). Fahim chose **Option B**: call Product first and insert the row only when the product exists, the reply is valid and stock is enough. Reason: in an outage, A writes a row for every attempt. Those rows can't be recovered (a retry is a new order) and add nothing the logs don't already have, so the DB should hold real orders only. Correction recorded: under A an outage leaves `FAILED` rows, not `CREATING` ones. `CREATING` stays only after a crash or a DB failure between the two writes. The conclusion stands either way. Round 1 is in git history.

## Summary
`OrderService.create` is still `@Transactional` (`OrderService.java:55`). It calls Product Service while holding a pooled DB connection for up to 5 s (2 s connect + 3 s read), which is T18 / #2. It also trusts the reply's `id`, `price` and `stock` unchecked (#22, T38).

**Chosen: Option B.**
- No `@Transactional`.
- `fetchProduct` runs first, with no connection held.
- The reply is checked, then stock.
- A single `save` inserts a `PENDING` order with its price.
- Every failure writes **nothing**. It answers 400 / 409 / 503 as today and logs one line with the fields ADR-0015 asks for.

This **revises ADR-0015** for order create: no in-flight value, and create's failures go to logs, not rows. The deferred ADR-0016 items stay in this task: product removed → `REJECTED` on `PUT` and confirm, `Clock` instead of `Instant.now()`, one transition helper, and the security tests.

## Current behaviour
- **`create`** (`OrderService.java:55-70`), all inside one transaction:
  1. `fetchProduct(request.productId())`
  2. stock check, which throws `InsufficientStockException`
  3. a new `Order` with `productId = product.id()`: the reply's id, not the requested one (`:65`)
  4. price from the reply (`:67-68`)
  5. `save`

  The transaction manager takes the connection when the method starts, before line 57 (library behaviour, not run; see Root cause).
- **Failure paths**, all on the same transaction:

  | Case | Exception | Response | Rows written |
  |---|---|---|---|
  | Unknown product (Product 404) | `ProductNotFoundException` | 400 | none |
  | Not enough stock | `InsufficientStockException` | 409 | none |
  | Product down or 5xx | `ProductServiceUnavailableException` | 503 | none |

  Handlers: `GlobalExceptionHandler.java:145-166`. No log line on any of them, so today a failed create leaves no trace at all.
- **Reply not checked:**
  - `ProductSnapshot` (`ProductSnapshot.java:11`) has nullable boxed fields.
  - A missing `stock` → NPE at `OrderService.java:58` → Spring's default 500.
  - A missing `price` → NPE at `:68`.
  - A zero or negative price is stored. No DB `CHECK` on prices (`V1__create_orders_table.sql:5-6`).
  - `ProductClient.fetchProduct` (`ProductClient.java:24-44`) maps only HTTP error statuses and `ResourceAccessException`. A malformed JSON body throws another `RestClientException` subtype (inferred, not run), so it's also a 500.
- **Timestamps:** `Order.onCreate` (`Order.java:58-67`) sets `createdAt`, `updatedAt` and `statusChangedAt` from `Instant.now()`, and defaults the status to `PENDING`. The transitions use the `Clock` bean (`OrderConfig.java:274-277`, `OrderService.java:115,126,140`).
- **Schema:**
  - `status` has `CHECK IN ('PENDING','CONFIRMED','CANCELLED')`, an inline unnamed constraint (`V1:7`). Postgres names it `orders_status_check` (inferred from its naming rule; the migration test confirms it).
  - `unit_price` and `total_price` are `NOT NULL`, with no `CHECK`. **Under B they stay `NOT NULL`**: every row is priced.
  - There is no `failure_reason` column.
- **`update` and the transitions:**
  - `update` (`:89-122`) has no transaction. A product that has gone → `ProductNoLongerAvailableException` → 409, and the order stays `PENDING` (`:98-105`).
  - `confirm` (`:125-132`) makes no Product call.
  - `update`, `confirm` and `cancel` each repeat "conditional update → re-read → refuse unless already there" (`:113-121`, `:126-131`, `:141-156`).
- **`REJECTED`:** `update` already refuses anything that isn't `PENDING` (`:91`). The `confirm` / `cancel` queries take only `PENDING` / `CONFIRMED` as sources (`OrderRepository.java:61, 77-79`). So a `REJECTED` order already gets 409 from all three. Only the tests are missing.
- **Response and tests:**
  - `OrderResponse` (`OrderResponse.java:91-99`) has no `failureReason`.
  - Integration tests replace `ProductClient` with `@MockitoBean` and use the real `Clock` (`OrderProductLookupTest.java:35`, `OrderStatusTransitionsTest.java:53`).
  - `OrderControllerSecurityTest` has no `confirm` test for a user role without a scope, and no `cancel` test for a write scope without the user role (`:113-133`).

## Reproduction
Docker Desktop was not running, so this was not run. The deterministic test, to be written as the stage 3 failing test, follows the pattern of `PoolTimeoutTest`:
- `hikari.maximum-pool-size=1`, `connection-timeout=250`.
- The `ProductClient` mock blocks on a latch.
- Thread A: `POST /orders`, which blocks inside the Product call.
- Thread B: `GET /orders`.
- **Today:** B gets **503** "Service temporarily unavailable", because A's transaction holds the only connection.
- **After the fix:** B gets **200** with an empty list, since there is no row during the call. Release the latch: A gets 201 `PENDING`, and a second `GET` lists it.

## Root cause
- **The connection is taken when the transaction starts, not at the first query.** `JpaTransactionManager.doBegin` begins the JPA transaction, and Hibernate acquires the JDBC connection then, unless connection handling is set to delay it. Library behaviour, not run here. So the whole method, including the HTTP call, holds one of 5 connections.
- **Pool arithmetic:**
  - Pool of 5 connections, worst-case Product call 5 s.
  - So at most 5 / 5 s = **1 create per second** can be in flight on a slow Product before the 6th caller waits 3 s (`connection-timeout`) and gets 503.
  - Every other endpoint that needs the DB starves with it.
- **No reply checks:** `ProductSnapshot` is a trusting DTO (T38: unauthenticated and unencrypted on the local network).
- **Why "split into two methods with `@Transactional` on one" isn't the fix:** a `this.` call skips the proxy, so the annotation does nothing (SB-JPA-01). You'd need a second bean, which is ADR-0015's rejected Option C+.

## Blast radius
- **Who:** every `POST /orders`, plus every request to Order Service while Product is slow (pool starvation). No frontend yet.
- **API contract:**
  - Create's responses are unchanged: 201 / 400 / 409 / 503. A bad Product reply moves from 500 to 503.
  - `GET` never shows an unpriced or in-flight order.
  - `OrderResponse` gains `failureReason`, set only on `REJECTED` (commit 3).
  - `PUT` and confirm on a removed product end the order `REJECTED`, still 409.
- **DB work per create:** today, one connection for the whole method. After: one `INSERT` in its own short transaction, and nothing during the call.
- **What B gives up:**
  - **No row for a failed attempt.** "How many creates failed, and why" comes from logs, later from step 6c metrics, not from SQL. Failed attempts aren't visible to the user in `GET /orders`, which is no loss: they'd only see "failed, try again".
  - **A crash** after the Product call and before the `INSERT` leaves nothing. The client got no 201, so it retries; that's the same as an outage.
  - **Stock race** between the check and the `INSERT` (T16): unchanged from today, fixed by `reserve-stock` in step 5.
- **What B fixes beyond A:** no stuck-`CREATING` rows to detect, no nullable prices with a status-tied `CHECK`, no `null` prices in list responses, no `DELETE`-races-`CREATING` edge case. ADR-0005's invariant ("a placed order always has a catalog price") stays a plain `NOT NULL`.
- **Step 5 (`reserve-stock`):**
  - Under B the reservation happens before the `INSERT`.
  - If the `INSERT` fails after a successful reservation, the stock is held with no order. Step 5 needs a compensation (release) or a reservation expiry.
  - That's the "two rows atomically" revisit trigger ADR-0015 already names: an outbox or a Saga, decided in step 5. Recorded here so step 5 doesn't rediscover it.
- **Related:**
  - #2, #22 and the order part of #30 are fixed here.
  - #34 is unchanged; its "stuck `CREATING` trace row" sentence goes stale.
  - #35 is still open (step 6a).
  - T18 → Verified, with the test above.
  - T38 gains a control (reply checks) and stays Open.
  - ADR-0015 is revised (see ADR needed). ADR-0016's rules table row "`CREATING`, `FAILED`, `REJECTED`" becomes "`REJECTED`".

## Options
| Option | Pros | Cons |
|---|---|---|
| **B. Product call first, then insert one finished `PENDING` row** (chosen) | T18 fixed. The DB holds only real orders. Prices stay `NOT NULL`. No in-flight state, no stuck-row detection, no `null` prices in the API. Smallest migration. One `INSERT` per create | A failed attempt leaves only a log line, not a queryable row. A crash after the call leaves nothing (the client retries). Reverses part of ADR-0015, which needs an edit and a re-grade. In step 5, a reservation that succeeds before a failed `INSERT` needs compensation |
| A. `CREATING` first, then a conditional update to `PENDING` / `REJECTED` / `FAILED` (ADR-0015 as written) | Every attempt is a row (SQL history, user-visible). Records an outage even if logs are lost | An outage writes one `FAILED` row per attempt: unrecoverable and redundant with the logs. Nullable prices plus a status-tied `CHECK`. Stuck `CREATING` rows after a crash. 3 statements per create. `null` prices in list responses |
| C. Keep `@Transactional`, move the call before it | Minimal change | Breaks ADR-0015's no-`@Transactional` rule for an annotation that buys nothing on a single `INSERT`. `tx-99` would need an exception |
| D. Do nothing in step 2 | No work | T18 stays open into steps 3–5. A bad reply stays a 500 |

## Recommendation
**Option B**, in three commits on `review-findings`:
1. **The transition helper**, behaviour-neutral: one private method for "conditional update → re-read → absent 404 / already-there 200 / else 409", used by `update`, `confirm` and `cancel`.
2. **The create rewrite:**
   - Remove `@Transactional` from `create`.
   - Reply checks in `ProductClient` (`id` matches the request, `price` > 0, `stock` ≥ 0, any other `RestClientException` → unavailable), so `update` gets them too.
   - Stock check, then `save`.
   - One log line per failure.
   - `Order` timestamps from the `Clock`.
   - V4 migration: `CHECK (unit_price > 0 AND total_price > 0)`.
   - A controllable `Clock` in the integration tests, with strict assertions.
   - Tests: the T18 test, "nothing written" on each failure, and a bad reply → 503.
3. **Product removed → `REJECTED`** on `PUT` and confirm:
   - V5 (or folded into V4) adds `REJECTED` to the status `CHECK` and a nullable `failure_reason`.
   - `failureReason` in `OrderResponse`.
   - Refusal tests on a `REJECTED` order.
   - The two security tests.

## Decisions for the user
1. **ADR-0015: edit or supersede.**
   - *Recommended: edit*, since it's still `Proposed` (it flips in the step 2 closing PR).
   - What changes:
     - The order example of the in-flight value goes, and create's failures are logged, not stored.
     - Order outcome values: only `REJECTED`, set on existing orders.
     - The "Rejected: inserting the row after the Product call" paragraph flips to "chosen for create, because…".
     - Nullable prices and order stuck-row detection go.
     - Profile `DELETE_PENDING` / `DELETE_FAILED` are untouched: there the row already exists.
   - Then a re-grade of the changed sections with `architecture-kata-reviewer`. Its 9/10 was given for the `CREATING` model.
2. **Failure log line for create** (ADR-0015's logging rule, without an aggregate id):
   - Fields: `sub`, requested `productId`, `quantity`, the outcome code, the dependency, the cause.
   - WARN for `PRODUCT_NOT_FOUND` / `INSUFFICIENT_STOCK`; ERROR for `PRODUCT_UNAVAILABLE` / `PRODUCT_REPLY_INVALID`.
   - *Recommended.*
3. **Bad Product reply** (id mismatch, `price` null or ≤ 0, `stock` null or < 0, malformed body, any other client error): 503 like "unavailable", logged at ERROR, nothing written. *Recommended*, as #22 directs.
4. **Confirm's new Product check:** existence only (a removed product → `REJECTED`, 409). Product down on confirm → 503, nothing written. Not stock (reserved only in step 5, T16). *Recommended.*
5. **Scope:** keep commit 3 (product removed → `REJECTED`, `failure_reason`, security tests) in this task. *Recommended.* Or move it to step 7. Without it, this task adds no new status at all.

**Answered 2026-11-29 (Fahim):** 1 edit ADR-0015 + re-grade · 2 log line as proposed · 3 bad reply → 503, ERROR, nothing written · 4 confirm checks existence only · 5 commit 3 stays in this task. Stock reservation doesn't exist today (T16, step 5); the step 5 compensation note goes to T16 / #03 in stage 4.

## ADR needed?
- **ADR-0015: yes, a revision** (decision 1). Order create moves from "every attempt is a row" to "a row only for a placed order; failures in logs". That's a real alternative that will be questioned ("why not keep the history?"). Answer: unrecoverable rows that only duplicate the logs, plus a priced-row invariant kept as `NOT NULL`. The revisit trigger gains: "failed-create analytics needed beyond logs and metrics".
- **ADR-0016** (`Proposed`): edit.
  - The rules table's system-owned row becomes `REJECTED` only, plus `PENDING` → `REJECTED` (product removed, on `PUT` / confirm).
  - Confirm now calls Product.
  - Verification gets the refusal tests.
- **ADR-0005:** not edited. Its "HTTP call inside the transaction" consequence goes stale, which 0015 already records.
