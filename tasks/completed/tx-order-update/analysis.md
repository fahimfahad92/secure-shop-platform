# Analysis — #30: OrderService.update without a transaction, and status out of the request

*Revised 2026-11-22. Fahim's proposal replaced the first pass: remove `status` from the request entirely; status changes only through business actions (confirm, cancel); the code owns the status; error statuses are handled. The first pass recommended refusing system-owned values in a client `status` field (its Option A). That is superseded: with no `status` in the request, nothing needs refusing.*

## Summary
- **The problem:** `PUT /orders/{id}` takes `quantity` and `status`, and sets any status the owner sends. That's the known gap at `docs/architecture.md:361`, and ADR-0015 makes it worse, because `CREATING`, `FAILED` and `REJECTED` are system-owned.
- **The proposal:** `PUT` changes only `quantity`; `POST /orders/{id}/confirm` and `POST /orders/{id}/cancel` change status through rules in the `Order` entity; the client never sends a status, only reads it.
- **What it does:** it closes the client-settable-status gap rather than patching it. The error statuses become simple: every action refuses them with 409.
- **Smaller pieces:** removing `@Transactional` from `update` is safe (one `UPDATE`, explicit `save()`), and the new action methods get none.
- **Recommendation:** do it in this task, with a new ADR-0016, because it's a contract change with real alternatives.

## Current behaviour
- **Endpoint:** `PUT /orders/{id}` → `OrderController.update` (`@Valid @RequestBody UpdateOrderRequest`) → `orderService.update(jwt.getSubject(), id, request)`.
- **Request:** `UpdateOrderRequest(@NotNull @Min(1) Integer quantity, @NotNull OrderStatus status)` (`dto/UpdateOrderRequest.java:7`).
- **`OrderService.update`** (`OrderService.java:60-67`, method-level `@Transactional` since `f7bc552`):
  - `getById` through `this`, so `readOnly` is bypassed; `404` for another user's order
  - `setQuantity`, `setStatus(request.status())`, `setTotalPrice(getUnitPrice() × quantity)`, `save`
  - no transition rules at all: `CANCELLED` → `PENDING` works
- **Statuses:** `OrderStatus` = `PENDING`, `CONFIRMED`, `CANCELLED`; DB `CHECK` on the same three (`V1__create_orders_table.sql:7`); new orders default to `PENDING` (`Order.java:55`). ADR-0015 plans `CREATING`, `FAILED`, `REJECTED`, which `tx-order-create` adds.
- **Security:** `SecurityConfig` maps `GET /orders/**` to `orders:read` + user role, and `anyRequest()` to `orders:write` + user role (`SecurityConfig.java:32-41`). A new `POST /orders/{id}/confirm` falls under `anyRequest()`. Findings #18–#20 plan explicit matchers plus `denyAll()`, so the new paths must be listed then.
- **Gateway:** `relayRoute("orders", path("/orders/**"), …)` (`gateway/.../RouteConfig.java:59`). New sub-paths pass through with no change.
- **Errors:** `GlobalExceptionHandler` builds every body with `body()` (4 keys): 404 not found, 400 validation, 409 insufficient stock, 503 pool. There is no handler for `HttpMessageNotReadableException`.
- **JSON:** Boot's default Jackson setting ignores unknown properties (inferred from Boot defaults; nothing in `order-service` overrides `spring.jackson.*`). After `status` is removed from `UpdateOrderRequest`, an old client sending `{"quantity":3,"status":"CANCELLED"}` would get `200` and **no** cancel.
- **Docs and tests on this path:**
  - `docs/services/order-service.md:38-45` (request and `status` field) and `:124` (the gap)
  - Postman `PUT` example with `"status": "CONFIRMED"`
  - `OrderServiceTest.update_recalculatesTotalPriceAndUpdatesStatus`, `update_ownedBySomeoneElse_throwsAndSavesNothing`
  - `OrderOwnershipTest.update_anotherUsersOrder_returns404AndLeavesItUnchanged`, `ownerCanReadUpdateAndDeleteTheirOwnOrder`

## Reproduction
`PUT /orders/{id}` with `{"quantity":1,"status":"PENDING"}` on a `CANCELLED` order succeeds and revives it. `OrderServiceTest.update_recalculatesTotalPriceAndUpdatesStatus` shows a free status change by design (`PENDING` → `CONFIRMED` from the request). No new run is needed: the code path is a plain `setStatus(request.status())`.

## Root cause
- **Status is modelled as data, not behaviour.** It's a field the client writes, so every rule (who may confirm, what is terminal) would have to be validated against arbitrary input. Action endpoints invert that: the client states an intent, and the entity decides whether the transition is allowed. That makes it a whitelist of allowed transitions rather than a blacklist of forbidden values. New values (`CREATING`, `FAILED`, `REJECTED`) are refused automatically, because no action leads out of them.
- **The transaction:** not needed for one `UPDATE`.
  - `findByIdAndUserSub` runs in the repository's read-only transaction (inferred for derived queries).
  - `save` on the detached entity becomes a `merge`: a `SELECT` by id plus an `UPDATE`.
  - Lost updates (two tabs, cancel vs. quantity change) are #8, as before.
- **A failed action records nothing** beyond a WARN log line. Each action is one statement with no in-flight phase, so ADR-0015's status model doesn't apply.

## Blast radius
- **API contract change** (order-service, through the Gateway):
  - `PUT` body loses `status`
  - two new endpoints
  - transition errors become `409`

  No frontend exists yet (step 6), so the only clients are the Postman collection and the tests.
- **Code:**
  - `Order`: transition methods
  - `OrderService`: `update`, `confirm`, `cancel`, none of them `@Transactional`
  - `OrderController`: two endpoints
  - `UpdateOrderRequest`: `quantity` only, unknown fields rejected
  - a new exception and its handler entry
  - V3 migration for `status_changed_at`
- **Docs:** ADR-0016 (new); ADR-0015 Verification and Migration path wording (still `Proposed`, so editable); `order-service.md`; `architecture.md:361` (gap closed); Postman.
- **Unblocks `tx-order-create`:** once no request can set or change a status, `CREATING` / `FAILED` / `REJECTED` rows are safe by construction, and `tx-order-create` only adds the values and its flow.
- **Touches:** #8 (lost updates; not fixed), #18–#20 (explicit matchers must list the new paths), #34 (action idempotency, see decision 5), T-none (no threat-model element changes: same service, same auth).

## Options

| Option | Pros | Cons |
|---|---|---|
| **A. Action endpoints** (proposed): `PUT` = `quantity` only; `POST /orders/{id}/confirm`, `POST /orders/{id}/cancel`; transitions as methods on `Order` | The client can't express an illegal status. Each rule lives in one entity method and is unit-testable without Spring. New system values are refused with no extra code. Intent-revealing API: logs and audit see "cancel", not "status=CANCELLED". It closes the `architecture.md` gap | A contract change, plus more endpoints. Each new transition needs an endpoint |
| B. Keep `status` in `PUT`, validate transitions (a state machine on the requested value) | One endpoint; small change for clients | The client still has to understand statuses. The rules are a matrix of (current, requested) pairs, and system values need an explicit blacklist that every new value must join |
| C. `PATCH /orders/{id}/status` with a body `{"status": …}` plus transition rules | Separates status from other fields | Same as B: the client sends a target status and the rules validate it; only the URL differs |
| D. Refuse only system-owned values (the first analysis pass) | Smallest change | Leaves the gap (an owner can confirm or revive), and the client still has to understand statuses |

## Recommendation
**A, in this task, with ADR-0016.** Rules:

| From | `PUT` (quantity) | `confirm` | `cancel` |
|---|---|---|---|
| `PENDING` | ✅ | → `CONFIRMED` | → `CANCELLED` |
| `CONFIRMED` | 409 | 200, no change (idempotent) | → `CANCELLED` |
| `CANCELLED` | 409 | 409 | 200, no change (idempotent) |
| `CREATING`, `FAILED`, `REJECTED` (from `tx-order-create`) | 409 | 409 | 409 |

- **Quantity changes only while `PENDING`.** This is also what keeps `getUnitPrice().multiply(...)` away from unpriced rows.
- **Error statuses** (`FAILED`, `REJECTED`, and in-flight `CREATING`): every action answers 409, and the message names the state and `failure_reason`. A retry is a new order (ADR-0015). That's how the error statuses are handled: nothing in the API can move a row out of them.
- **A repeated action** that is already in its target state returns 200 with the current order. That makes a retry after a lost response safe for these two actions (one piece of #34; `POST /orders` itself stays #34).
- **`UpdateOrderRequest` rejects unknown fields**, so an old client's `"status"` gets 400 instead of a silent 200.
- **Every transition sets `status_changed_at`** (ADR-0015), so V3 adds the column, backfilled from `updated_at`.
- **New status values stay in `tx-order-create`:** the whitelist doesn't need them.
- **No `@Transactional`** on `update`, `confirm` or `cancel`.

What would change it: if confirm should belong to the system or an admin rather than the owner (decision 3), or if a cancel after confirm should be blocked (decision 4).

## Decisions for the user
1. **Scope:** do it in this task, keeping the slug and changing the title, with `tx-order-create` still depending on it *(recommended)*? Or as a separate task that replaces this one?
2. **Endpoints:** `POST /orders/{id}/confirm` and `POST /orders/{id}/cancel`, with `PUT` for `quantity` only *(recommended)*? Alternatives: `PATCH`, or verbs under `/actions/`.
3. **Who confirms:** the **owner**, as a checkout step, until payment exists *(recommended; revisit trigger: payment or admin fulfilment in #01 v2)*, or admin-only now?
4. **Transitions:** quantity only in `PENDING`; cancel from `PENDING` **or** `CONFIRMED` (no shipping state yet; revisit when one exists); every action on `CREATING` / `FAILED` / `REJECTED` → 409 *(recommended)*?
5. **A repeated action on the same target state:** 200 with no change, idempotent *(recommended)*, or 409?
6. **An old client sending `status` in `PUT`:** 400 by rejecting unknown fields *(recommended)*, or ignore it?
7. **`status_changed_at` in this task's V3** *(recommended)*, with the new status values left to `tx-order-create`?
8. **ADR-0016**, "Order status changes only through action endpoints; status is read-only to clients" (Category `architecture`, Impact `normal`: one service, no trust boundary), graded in a fresh session *(recommended)*?

## ADR needed?
**Yes: ADR-0016.**
- **Hard to reverse:** a public API contract the step 6 frontend will build on.
- **Real alternatives:** B, C and D.
- **Will be questioned:** "why not just validate the status field?"
- **ADR-0015:** stays the decision on transactions and the status model. Only its Verification line ("`PUT` with a system-owned status is refused") and its Migration path wording ("update rejects system-owned statuses") change, to point at ADR-0016's rule: no status in any request. 0015 is `Proposed`, so it's edited in place, not superseded.
- **`architecture.md`:** the "Order status" row in Next plans is resolved by ADR-0016.

## Revision 2 (2026-11-22): drop `PUT /orders/{id}` entirely

Fahim asked why `update` is needed at all if confirm and cancel exist. Checked against the code, it isn't:

| Fact | Where | Consequence of removing `PUT` |
|---|---|---|
| After status moves to actions, `PUT` only changes `quantity`, and only while `PENDING` | the rules above | The only lost capability is editing a placed order; cancel and re-order covers it |
| **`PUT` skips the stock check**: quantity 2 → 1000 is never checked against Product Service | `OrderService.update` (no `productClient` call); `docs/services/order-service.md:123` | **A hole closed**: every quantity goes through `create`'s stock check |
| `PUT` reprices with the stored `unitPrice` | `OrderService.java:65` (`getUnitPrice().multiply(...)`) | A re-order gets the current catalog price (ADR-0005) |
| `PUT` is a write path with its own lost-update risk (#8) | `OrderService.update` read → save | One write path fewer to protect |
| No frontend yet; clients are Postman and tests | `postman/`, `OrderServiceTest`, `OrderOwnershipTest` | The contract break costs only those |

**Revised recommendation:** Option **A′**. **Remove** `PUT /orders/{id}`, `OrderService.update` and `UpdateOrderRequest`, and add `POST /orders/{id}/confirm` and `POST /orders/{id}/cancel`:
- the transition rules (the table above, minus its `PUT` column) live on `Order`;
- error statuses (`CREATING`, `FAILED`, `REJECTED`) refuse both actions with 409;
- a repeated action in its target state is idempotent (200);
- `status_changed_at` comes in V3;
- no `@Transactional` on either action.

This also makes decision 6 (unknown fields in `PUT`) moot. A `PUT` now answers **405** because `GET` and `DELETE` exist on the path (inferred from Spring MVC; a test confirms it).

**Option added to the table:**

| Option | Pros | Cons |
|---|---|---|
| **A′. Actions only, no `PUT`** | Closes the stock-check bypass; re-orders use the catalog price; one write path fewer (#8); the client never edits a placed order | Removes an endpoint (contract break; only Postman and tests use it). Editing a placed order means cancel + new order |

**Noted for `tx-order-delete`, not changed here:** with `cancel` available, `DELETE /orders/{id}` erases the history ADR-0015 keeps. Whether `DELETE` stays (or becomes admin-only, or goes) is that task's decision.

**Decisions, renumbered:**
1. **Scope:** in this task (slug kept, title changed) *(recommended)*?
2. **Endpoints:** remove `PUT`; add `POST /orders/{id}/confirm` and `POST /orders/{id}/cancel` *(recommended)*?
3. **Who confirms:** the owner, until payment exists *(recommended)*, or admin-only?
4. **Transitions:** cancel from `PENDING` or `CONFIRMED`; both actions on `CREATING` / `FAILED` / `REJECTED` → 409 *(recommended)*?
5. **A repeated action:** 200 with no change *(recommended)*, or 409?
6. **`status_changed_at` in V3**, with the new status values left to `tx-order-create` *(recommended)*?
7. **ADR-0016**, "Orders change status only through action endpoints; placed orders are not edited", Impact normal, graded in a fresh session *(recommended)*?

## Revision 3 (2026-11-22): Fahim's decisions, plus the questions they raise

**Decided:**

| # | Decision |
|---|---|
| Scope | All in this task: `update`, `confirm`, `cancel`, finalized before `tx-order-create` |
| `PUT /orders/{id}` | **Kept**, for `quantity` only, and it **re-checks stock with Product Service** (closes the bypass at `order-service.md:123`) |
| Confirm / cancel | Separate endpoints that change only the status; Fahim prefers **`PATCH`** (see question B) |
| Who triggers them | For now the owner; payment-driven confirm and cancel come later (#01 v2). Revisit trigger: payment |
| Cancel after confirm | Allowed only **within a time window** after confirmation, not after |
| Repeats | **Idempotent**: an action already in its target state returns 200 with no change |
| Error statuses | `CREATING`, `FAILED`, `REJECTED` refuse every action (409), as in revision 1 |

**What `PUT` with a stock check changes.** `update` now makes a remote call. Under ADR-0015 that's fine: read the order (commit), call Product with no connection held, then write. There's no partial state to record, so no in-flight status: on failure nothing is written (503 Product unavailable, 409 not enough stock).

But it opens a real race (verified against the code path; not run). `save()` on the detached entity `merge`s **every column**, including the `status` read before the Product call. If the owner cancels in another tab during that call (up to 5 s), the `PUT`'s `merge` writes `PENDING` back over `CANCELLED`. The same is true of a slow `confirm` or `cancel`. With no transaction and no `@Version` (#8), read-then-save is unsafe for anything that changes status.

**Fix: conditional updates** (a compare-and-set in one statement), instead of load-modify-save:
- `confirm`: `UPDATE orders SET status='CONFIRMED', status_changed_at=now() WHERE id=? AND user_sub=? AND status='PENDING'`
- `cancel`: `… SET status='CANCELLED' … WHERE … AND (status='PENDING' OR (status='CONFIRMED' AND status_changed_at > :cutoff))`
- `update`: `… SET quantity=?, total_price=? … WHERE … AND status='PENDING'`

If one row is updated, it's done. If zero, re-read the order and decide:
- already in the target state → 200 (idempotent)
- not found or another owner → 404
- anything else → 409, with a message naming the state

These are Spring Data `@Modifying` repository methods. They need a transaction, which the repository method declares itself (`@Transactional` on the repository interface). That's exactly ADR-0015's "each repository call commits on its own"; the `tx-99` ban covers `..service..` and `..controller..` only. It also gives atomic transitions without #8: the `WHERE status = …` is the optimistic check.

**Questions this raises:**

A. **Price on `PUT`.** The Product call returns the current price too. Should a quantity change keep the price from creation (`unitPrice` unchanged, as today) or reprice at the current catalog price? *Recommended: keep the creation price.* The price the customer saw when placing the order shouldn't move because they changed the quantity, and ADR-0005 holds either way, since both prices come from the catalog. Repricing would surprise the customer.

B. **`PATCH` vs `POST` for confirm / cancel.** Both work technically, and the Gateway forwards `PATCH` (`RouteConfig.java:72`, no method restriction). Things to weigh:
- `PATCH` means "apply a partial change to this resource", usually with a body describing the change (`PATCH /orders/{id}` with `{"status": …}`), which would bring the client-sent status back.
- On an action sub-path with no body (`PATCH /orders/{id}/cancel`), it's an uncommon mix.
- The common convention for actions is `POST` (Stripe `POST /v1/payment_intents/{id}/cancel`, Google AIP-136 `POST …:cancel`).
- Idempotency doesn't decide it: HTTP doesn't define `PATCH` as idempotent either, and these actions are idempotent by design whichever verb is used.

*Recommended: `POST /orders/{id}/confirm`, `POST /orders/{id}/cancel`.* If you prefer `PATCH`, it's `PATCH /orders/{id}/confirm` and `PATCH /orders/{id}/cancel` with no body, and the ADR records why.

C. **The cancel window.** How long after confirmation may a `CONFIRMED` order be cancelled? *Recommended:* a property `orders.cancel-window`, default **30 minutes**. The window is measured from `status_changed_at`, which for a `CONFIRMED` row is the confirm time, so V3 must add that column (decision 6 earlier, now required). Past the window, cancel → 409 "cancel window closed".

D. **Product gone on `PUT`.** If the product was deleted after the order was placed, Product answers 404. Map it to 409 "product no longer available" (*recommended*: the order exists, but the change isn't possible), or reuse `create`'s 400 mapping?

E. **ADR-0016**, "Order status changes only through action endpoints; status is read-only to clients; transitions are conditional updates". Impact normal, graded in a fresh session. *Recommended: yes.*

**Revised table:**

| From | `PUT` (quantity, stock re-checked) | confirm | cancel |
|---|---|---|---|
| `PENDING` | ✅ (409 no stock, 503 Product down) | → `CONFIRMED` | → `CANCELLED` |
| `CONFIRMED` | 409 | 200, no change | → `CANCELLED` if within the window; else 409 |
| `CANCELLED` | 409 | 409 | 200, no change |
| `CREATING` / `FAILED` / `REJECTED` | 409 | 409 | 409 |

## Decisions taken (Fahim, 2026-11-22)

| # | Answer |
|---|---|
| A | `PUT` keeps the creation price (`unitPrice` unchanged); Product is called only for stock |
| B | `POST /orders/{id}/confirm`, `POST /orders/{id}/cancel` |
| C | `orders.cancel-window`, default 30 minutes, measured from `status_changed_at` (the confirm time); V3 adds `status_changed_at` |
| D | Product gone on `PUT` → 409 "product no longer available" |
| E | ADR-0016, Impact normal, graded in a fresh session |

Together with revision 3: conditional `@Modifying` repository updates for all three operations; no `@Transactional` in the service; error statuses refuse everything (409); idempotent repeats (200); the owner triggers actions until payment exists. New status values stay in `tx-order-create`.
