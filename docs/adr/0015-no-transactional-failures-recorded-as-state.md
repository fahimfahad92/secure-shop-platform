# 0015. No `@Transactional`; failures recorded as state

| | |
|---|---|
| Status | Accepted |
| Date | 2026-11-22, revised 2026-11-29 (order create inserts after the Product call) |
| Category | architecture |
| Impact | high |
| Deciders | Fahim |
| Step | 2 (review findings) |
| Drivers | Finding #30 (decision), #2 (HTTP call inside a DB transaction), #1 (profile delete can't roll back), #22; T18 (connection pool drained by slow Product calls, 10 Medium), T21 (Keycloak user / profile out of sync, 6 Low) |
| Supersedes | — |
| Superseded by | — |

## Context and problem statement

`OrderService` and `ProductService` were `@Transactional` at class level, so every public method ran in one transaction. `JpaTransactionManager` takes a connection from the pool when the transaction begins and returns it at commit. In `OrderService.create` that window included `productClient.fetchProduct`, an HTTP call to Product Service with a 2 s connect and 3 s read timeout. A slow Product Service therefore held Order Service's connections. Once the pool (5 connections since #29) was empty, `GET /orders`, which never calls Product Service, waited too and then got `503` (T18, finding #2).

A rollback also leaves nothing behind. Nothing shows that a failed attempt was tried, why it failed or how often. The calls that matter most were never inside a DB transaction anyway: Keycloak in `ProfileService.register` and `delete`, and Product Service in `create`. `register` already handles that by compensating and logging instead of rolling back.

What a local transaction protects today: every write method does exactly one write, so no method needs two writes to commit together.

| Method | Statements | Needs local atomicity? |
|---|---|---|
| `create` (Order, Product) | 1 `INSERT` | No: one statement is atomic by itself |
| `update` (Order, Product, Profile) | `SELECT`, then 1 `UPDATE` | No. The risk between the two is a lost update, which a `READ COMMITTED` transaction doesn't prevent either (#8, `@Version`) |
| `delete` (Order, Product) | `SELECT`, then 1 `DELETE` | No, same reason |
| Profile `register` | 1 `INSERT` plus a Keycloak call | Not local: Keycloak was never in the transaction |
| Profile `delete` | 1 `DELETE` plus a Keycloak call | Not local, same reason |

Recording a failure as state can need a second write, and it must be a separate commit. For profile delete: `UPDATE … DELETE_PENDING`, then Keycloak, then `DELETE` (`tx-profile-delete`). The row already exists and outlives a failed attempt, so the first commit is the failure record. For order create, the same pattern would be `INSERT … CREATING`, then Product, then an `UPDATE` to the outcome. That row would exist only to record the attempt. The Decision outcome explains why order create doesn't do this.

`PENDING` is already taken. It is a business state: every new order starts in it, and the `orders.status` `CHECK` allows it. Any "operation in flight" marker therefore needs its own value.

Should services keep using Spring's declarative transactions, or should each repository call commit on its own, with failures recorded in the data?

## Decision drivers

- **No connection held across remote or slow code.** A connection should be out of the pool only while a statement runs.
- **Failures stay visible.** A failed operation on an existing row leaves the row with a status, a reason and a time. A failed attempt to create a row is visible in the log.
- **Rows mean something.** A row is a real thing (an order that was placed, a profile that exists), not a trace of an attempt that can't be resumed.
- **One rule that a test can enforce.** It should be checked by ArchUnit, not by review.
- **Honesty about what a local transaction covers.** It never covered the remote calls or lost updates (#8).

## Considered options

| Option | Pros | Cons |
|---|---|---|
| **A. No `@Transactional`, with one exception:** a local multi-statement unit (read or write) with no remote call inside may use a method-level transaction | Keeps atomicity where it is cheap: an order and its lines, or a future outbox row and its entity. Reads that must agree can use `REPEATABLE_READ` | Two rules to learn. `tx-99`'s ArchUnit rule needs an allow-list, and the exception tends to grow. No write needs it today |
| **B. No `@Transactional` and no exception** (chosen) | One rule, trivially enforced. Every write today is a single `save` or `delete`, so it costs nothing now | A future multi-row write needs a status for each partial state, or a new ADR. An outbox is impossible without a transaction, which is the revisit trigger |
| C. Keep transactions and ban only remote calls inside them (the ADR originally planned for #2): split `create` into an orchestrator and a `@Transactional` persist method on another bean | Smallest change; conventional Spring; atomic local writes | A failure still leaves no trace on an existing row (profile delete, #1), the main reason for #30. The ban on remote calls is easy to break without noticing, because a call two levels down is still inside the transaction |
| C+. **C plus a status column:** the orchestrator (`OrderService`, no transaction) writes through a `@Transactional` writer bean (`OrderWriter`), calls Product with no transaction open, then records the outcome through the writer in a second transaction | Fixes both problems. Keeps atomic local writes for the day a step writes two rows (an outbox event with its order) | **Today it buys nothing:** every step is one statement (see the table above), so the writer's `@Transactional` wraps single statements that are already atomic. **It costs a second class per service:** the writer must be a separate bean, because a `this.` call skips the proxy and the annotation silently does nothing (SB-JPA-01). **Its guard can't be automated:** ArchUnit can check annotations, but not that no remote call runs inside a transaction (the call can sit two layers down), so the rule falls back to review, with Hikari leak detection catching it only after the fact. **It is the original bug's shape:** one added call in `OrderWriter.confirm` brings T18 back. It is Option A with the default reversed ("transactions, except around remote calls" instead of "none, except local units") |
| D. Do nothing | No work | T18 stays open; #1 and #2 stay unfixed |

**Why B over C+ and A:** both of them pay a class per service, and a rule that is harder to enforce, in exchange for multi-row atomicity. Nothing in the code needs that today. B gives the same fixes with one class per service and a rule that one ArchUnit test enforces. The ban is not meant to last forever: the first write that needs two rows to commit together is the revisit trigger, and A (with an enforceable allow-list) is the planned successor.

### Order create: insert after the Product call (revised 2026-11-29)

Within B, order create had two shapes. Both hold no connection during the Product call.

| Option | Pros | Cons |
|---|---|---|
| **B1. In-flight row first** (this ADR until 2026-11-29): `INSERT … CREATING`, then Product, then a conditional `UPDATE` to `PENDING` / `REJECTED` / `FAILED` with a reason | Every attempt is a row: SQL history, visible to the user in `GET /orders`. An outage is recorded even if the logs are lost | An outage writes one `FAILED` row per attempt. These rows can't be resumed (a retry is a new order) and carry nothing the log line doesn't. `unit_price` / `total_price` become nullable, with a status-tied `CHECK`. A crash between the two writes leaves a stuck `CREATING` row that needs detection. 3 statements per create. `null` prices in list responses |
| **B2. Row only for a placed order** (chosen, `tx-order-create`): call Product, check the reply and the stock, then one `INSERT` of a priced `PENDING` order | The table holds orders, not attempts. Prices stay `NOT NULL` (plus `CHECK > 0`), so 0005's invariant is a plain column constraint. No in-flight value, no stuck rows, no `null` prices in the API. One statement per create | A failed create is a log line, not a queryable row (metrics in step 6c, #38). A crash after the Product call leaves nothing: the client got no `201` and retries, the same as for an outage |

**Why B2:** the row in B1 is a record of an attempt, not of an order. In an outage it multiplies by traffic, and the user can do nothing with it except try again. The connection fix is the same in both. B2 removes the nullable prices, the stuck-row detection and the status-tied `CHECK` that B1 needed only to support those rows. The record-as-state rule still applies where a row already exists and a failure changes it: an order whose product is removed becomes `REJECTED` (0016), and a failed profile delete becomes `DELETE_FAILED`.

## Decision outcome

**Option B.** Services don't use `@Transactional`: not on classes, not on methods, and not as `readOnly`.

- **Each repository call commits on its own.** Spring Data's `SimpleJpaRepository` runs each call in its own short transaction (`readOnly` for queries) and returns the connection at commit.
- **`spring.jpa.open-in-view=false`** is part of the rule. With OSIV on, the request-scoped `EntityManager` would keep the first query's connection until the response is written, with or without `@Transactional`.
- **Every change is saved explicitly** with `save()`, `delete()` or a conditional `@Modifying` update. Nothing relies on dirty checking, because there is no persistence context that outlives the call.
- **Reads that must agree** use one query (a join or a fetch join), never a method transaction.
- **A failure on an existing row is recorded as state; a failed create is logged** (B2 above). Order create inserts its row only after Product Service has answered, the reply is valid and the stock is enough.
- **Status model: three kinds of value in one `status` column.**

  | Kind | Meaning | Examples | Who sets it |
  |---|---|---|---|
  | **In-flight** | A multi-step operation on an existing row has started and not finished | Profile `DELETE_PENDING`. Orders have none: create writes no row until it is done | The system only, as the operation's first commit |
  | **Outcome of the attempt** | The operation ended badly | Order `REJECTED` (its product was removed, 0016); profile `DELETE_FAILED` | The system only, with `failure_reason` as `CODE: message` |
  | **Business lifecycle** | The aggregate's normal states, unchanged by this ADR | Order `PENDING` → `CONFIRMED` / `CANCELLED` | As today |

  - **No in-flight value reuses a business value.**
  - **In-flight and outcome values are system-owned.** No client request can set them, and no client request can move a row out of an in-flight value. Since [0016](0016-order-status-changes-only-through-actions.md) no request carries a status at all: status changes only through confirm and cancel, each a conditional update whose allowed source states never include an in-flight or outcome value.
  - **Order outcome values are terminal.** Once an order is `REJECTED`, nothing updates it again, neither a client request nor the code.
  - **The one retryable outcome is profile `DELETE_FAILED`.** The profile still exists and there is one per user (`username` is `UNIQUE`), so a retry can't be a new row. A new delete request moves the same row back to `DELETE_PENDING`, and the previous `failure_reason` is logged before it is overwritten.
  - **Order prices are always set.** Every order row is a placed order, so `unit_price` and `total_price` stay `NOT NULL`, with `CHECK (unit_price > 0 AND total_price > 0)` (V4, finding #22).
  - **Every status change sets `status_changed_at`.**
  - Each aggregate's concrete values and its Flyway migration are decided in its own task. Orders: `REJECTED` and `failure_reason` (V5, `tx-order-create`). Profiles: `tx-profile-delete`.
  - **Rejected alternative:** a separate `operation_state` column next to the business `status`. It separates the two concerns completely, but gives two columns that must agree, and every query and index would have to filter on both. One column with disjoint value sets gives the same separation at the query level (`status IN (<in-flight values>)`).
- **Outcome and in-flight rows are listed with their status** in list endpoints such as `GET /orders` (a `REJECTED` order with its `failureReason`). The history is the point.
- **Retention:** outcome rows are kept. A purge rule waits for the revisit trigger.
- **Logging.**
  - **A recorded failure** logs the aggregate id, the owner's `sub`, the new status, the failing dependency and the cause.
  - **A failed create** has no aggregate id, so it logs the owner's `sub`, the requested `productId` and `quantity`, an outcome code (`PRODUCT_NOT_FOUND`, `INSUFFICIENT_STOCK`, `PRODUCT_UNAVAILABLE`, `PRODUCT_REPLY_INVALID`) and the dependency.
  - Both log at WARN for an expected rejection, and at ERROR with the cause for an outage or a bad reply.
  - The request ID joins these fields once #33 adds it.
- **Stuck in-flight rows** (profiles only; order create has no in-flight row). When the failure itself can't be written (the DB is down, or the process dies between the first commit and the final write), the row stays `DELETE_PENDING` with no reason. Such rows are found with `status IN (<in-flight values>) AND status_changed_at < now() - <threshold>`, and the failed write is logged at ERROR. The threshold is well above the longest the operation can take (the Keycloak call's timeout), at 1 minute. Business `PENDING` orders are never in that query, because waiting is normal for them. There is no reaper yet.

## One-minute answer

Our services don't use `@Transactional`. Each repository call commits on its own, so a DB connection is out of the pool only while one statement runs. We did this because a transaction held a connection through a remote call, and one slow dependency could drain the pool. When an operation on an existing row fails, the row keeps a status and a reason instead of being rolled back: an order whose product disappeared becomes `REJECTED`. A failed order create writes nothing. We call Product Service first and insert only a real, priced order, because a row for every failed attempt can't be resumed and only repeats the log. The cost: two writes are no longer atomic, which is fine while every write is one row, and a failed create shows in logs and metrics, not in SQL.

## Consequences

### Positive

- A connection leaves the pool only for one statement. A slow Product or Keycloak call can't hold it. T18 is fixed for order create (`tx-order-create`, PR #16, `CreateOrderConnectionTest`).
- A failure on an existing row is a row state that can be queried, counted and shown to the user.
- The orders table holds only orders: every row is priced, with no in-flight or attempt rows to filter out.
- One rule, enforced by ArchUnit (`tx-99`) with no allow-list.
- The same pattern as `ProfileService.register` (compensate and record), now applied everywhere.

### Negative (residual risk)

- **No atomic multi-row writes.** Two `save` calls commit separately, so a crash between them leaves half the change. Today no method needs two writes to commit together (see the table in the Context), so nothing is affected. The first feature that does is the revisit trigger, not a workaround.
- **A failed create is not in SQL.** "How many creates failed and why" comes from logs, and from a metric in step 6c (#38). During a Product outage, one ERROR line with a stack per attempt is the only record (#38).
- **Step 5 `reserve-stock`:** with the row inserted after the Product call, a reservation that succeeds before a failed `INSERT` holds stock with no order. Step 5 needs a release or a reservation expiry. That is also this ADR's "two rows atomically" revisit trigger (T16).
- **Stuck in-flight rows** (profiles) when the failure can't be recorded. They are detected (in-flight value + 1-minute threshold + ERROR log), not repaired. Alerting comes with step 6c observability.
- **More status values to keep straight.** Each aggregate's `status` mixes business and system-owned values. A mistake (such as a client allowed to set `REJECTED`) breaks the model silently. The rules above and the per-task tests (`rejectedOrder_putConfirmCancel_eachReturn409`) are the guard.
- **No consistent snapshot across two reads.** Harmless while every read is one query. Under Postgres' default `READ COMMITTED`, a method transaction wouldn't have given one either.
- **Lost updates** are not prevented. A transaction never prevented them; optimistic locking (`@Version`, #8) does.
- **Outcome rows grow** without a purge rule.
- **`save` on a detached entity becomes `merge`:** a SELECT plus an UPDATE for each write.
- **Row-level security costs more.** The RLS migration path in [0003](0003-gateway-checks-session-services-enforce-rules.md) and [0004](0004-owner-from-token-sub-404-for-others.md) sets the caller's `sub` with `SET LOCAL` per transaction. With one transaction per repository call, that has to happen inside every repository call, for example in a connection-preparing hook.
- **[0005](0005-price-from-the-catalog-never-from-the-client.md)'s consequence "The HTTP call runs inside the database transaction"** is stale since `tx-order-create` (PR #16). 0005 is Accepted and its decision doesn't change, so it is not edited; this ADR records the change.

## Verification

- `OrderServiceApplicationTests`, `ProductServiceApplicationTests` and `UserServiceApplicationTests`: `openInViewIsOff` and `poolIsConfigured`.
- `spring.datasource.hikari.leak-detection-threshold=2000` in every service's `application.properties`, so a connection held for over 2 s logs a leak warning, in tests too. PR #16's suite logged none.
- Order create (`tx-order-create`, PR #16):
  - **No connection held during the Product call:** `CreateOrderConnectionTest.getOrders_whileCreateWaitsOnProduct_isServed`. With a pool of 1 and a blocked Product call, a parallel `GET /orders` got `503` before and gets `200` after.
  - **A failed create writes nothing:** `OrderProductLookupTest.createOrder_unknownProduct_returns400AndWritesNothing`, `…quantityAboveStock_returns409AndWritesNothing`, `…productServiceUnreachable_returns503AndWritesNothing`, `…invalidProductReply_returns503AndWritesNothing`.
  - **Prices:** `OrderSchemaTest.insert_zeroOrNegativePrice_violatesCheck`.
  - **Timestamps from the `Clock`:** `OrderServiceTest.create_stampsTimestampsFromTheClock`, `OrderStatusTransitionsTest.statusChangedAt_isSetOnCreateAndOnEachTransition`.
- `REJECTED` is system-owned and terminal (0016): `OrderStatusTransitionsTest.rejectedOrder_putConfirmCancel_eachReturn409`; `OrderSchemaTest.insert_rejectedWithReason_isAllowed`, `insert_unknownStatus_violatesCheck`.
- **No new `@Transactional`** (`tx-99` part 1, step 2): `TransactionalBanTest.onlyListedMethodsAreTransactional` in Order, Product and User Service. It compares every annotated class and method outside `..repository..` with an exact list of the ten methods that still carry the annotation, so a new one fails and so does a stale entry. It covers Spring's and `jakarta`'s annotation, but not programmatic transactions (`TransactionTemplate`), of which there are none. `TransactionalBanTest.productionClassesAreScanned` guards against an empty scan.
- Planned:
  - the remaining per-method tasks of finding #30, each removing one annotation (Profile `delete` with `DELETE_PENDING` / `DELETE_FAILED` tests)
  - `tx-99-archunit-no-transactional` part 2, step 7: the list is empty and the test is the plain ban.

## Migration path

1. Prep: class-level annotations moved onto each method, with no behaviour change (this ADR's PR).
2. Per method, one task each:
   - **Order:**
     - `update`, `confirm` and `cancel` ([0016](0016-order-status-changes-only-through-actions.md)): done, PR #12.
     - `create`: done, PR #16. Product call first, a row only for a placed order. Also #22's reply checks, the price `CHECK`, and `REJECTED` + `failure_reason` for a removed product.
     - `getAll`, `getById`, `delete`: open.
   - **Product:** `create`, `getAll`, `getById`, `update`, `delete`.
   - **Profile:** `register`, `getBySub`, `update`, and `delete` (with #1: `DELETE_PENDING` / `DELETE_FAILED`).
3. `tx-99`: the ArchUnit rule. Part 1 (freeze list, no new `@Transactional`) in step 2: done. Part 2 (plain ban) in step 7 after the last method task. Then finding #30 is closed.

Reversal: put the annotations back. The status columns stay useful either way. No data step is needed for orders, because every row is priced.

## Revisit trigger

- **A feature needs two rows written atomically:** an outbox row with its entity, order lines, or a stock reservation with its order (step 5). Write a superseding ADR, most likely Option A: `@Transactional` allowed only on `*Writer` classes, which ArchUnit checks may not depend on any `*Client` (remote call) class. Consider a Saga orchestrator if the unit spans services.
- **Failed-create analysis is needed beyond logs and metrics** (e.g. support must show a user their failed attempts): reconsider B1, an in-flight order row first.
- **Stuck in-flight rows show up** in step 6c observability (any in-flight row older than 1 minute): add a reaper that marks them failed with reason `stale`.
- **A failure table passes 1 M rows:** add a retention or purge rule.
- **Row-level security is adopted:** settle where `SET LOCAL` runs.

## Related

- [0003](0003-gateway-checks-session-services-enforce-rules.md), [0004](0004-owner-from-token-sub-404-for-others.md): the RLS migration path (see Negative)
- [0005](0005-price-from-the-catalog-never-from-the-client.md): the "HTTP call inside the transaction" consequence this ADR makes stale
- [0008](0008-schema-per-service-on-one-postgres.md): one Postgres, schema per service; the pool limits that T18 is about
- [0016](0016-order-status-changes-only-through-actions.md): order status changes only through actions, as conditional updates; `REJECTED` for a removed product
- Findings #1, #2, #4, #8, #21, #22, #29, #31, #33, #37, #38 in [`.review/best-practice-findings/README.md`](../../.review/best-practice-findings/README.md)

## Review record

| Round | Date | Reviewer | Score | Verdict |
|---|---|---|---|---|
| 1 | 2026-11-22 | architecture-kata-reviewer | 8/10 | ACCEPT PENDING DEFENSE |
| 2 | 2026-11-22 | architecture-kata-reviewer | 8.5/10 | REVISE (defense failed: in-flight vs business `PENDING` not separated) |
| 3 | 2026-11-22 | architecture-kata-reviewer | 9/10 | ACCEPT (Defense: passed 2026-11-22) |
| 4 | 2026-11-29 | — | not graded | Order-create revision (B2): re-grade skipped by Fahim; round 3 score (9) stands for the rest |
| Accepted | 2027-01-01 | Fahim | 9/10 | Step 2 closed. The order-create revision was not graded, but it is built and tested (PR #16) |
