# #30: OrderService.create, CREATING first (in-flight, not business PENDING), Product call without a connection

| | |
|---|---|
| Reference | secure-shop finding #30 + #2 + #22 |
| Source | `secure-shop-platform/.review/best-practice-findings/README.md` → #30, #2, #22 |
| Target repo | `D:/Rnd Projects/secure-shop-platform` |
| Target branch | `review-findings` |
| Where | `backend/order-service/src/main/java/com/fahim/orderservice/service/OrderService.java:32` |
| Depends on | tx-00-adr-no-transactional; tx-order-update (must land first or in the same PR: `PUT` has to refuse system-owned statuses and terminal rows before any `FAILED` / `REJECTED` row exists, ADR-0015 → Migration path) |
| Related | #2 (HTTP call inside a DB transaction), #22 (reply validation), T38, ADR-0009, ADR-0005 |
| Stage | done |
| Created | 2026-11-08 |

## Task

`create` (`backend/order-service/src/main/java/com/fahim/orderservice/service/OrderService.java:32`) runs inside the class-level transaction and calls Product Service while holding a DB connection (#2). Target per #30 / #2's revised direction: save the order as `PENDING`, call Product Service with no connection held, then set `CONFIRMED` with the price or `REJECTED`/`FAILED` with a reason. Fold in #22's reply checks (`id` matches, `price` > 0, `stock` >= 0). Needs a migration (status values, `failure_reason`, price `CHECK`).

ADR-0015 (round 2 revise, 2026-11-22): the order starts as `CREATING` (in-flight, system-owned), not the business `PENDING`. Success → `PENDING`; Product unavailable → `FAILED`; unknown product / no stock → `REJECTED`. Migration adds `CREATING`, `FAILED`, `REJECTED` to the `CHECK`, plus `failure_reason` and `status_changed_at`. Prices: `unit_price` / `total_price` nullable, with `CHECK (status IN ('CREATING','FAILED','REJECTED') OR (unit_price IS NOT NULL AND total_price IS NOT NULL))` and a migration test for it. Stuck rows: `status = 'CREATING'` older than 1 minute.

Decided in `tx-order-update` review (Fahim, 2026-11-22), to do here, not there:
- **Product removed → order `REJECTED`.** When `PUT /orders/{id}` (quantity) finds the product gone (Product answers 404), the order becomes `REJECTED` with a `failure_reason`, by a conditional update `WHERE status = PENDING`. Today (after `tx-order-update`) it answers 409 "product no longer available" and the order stays `PENDING`.
- **Confirm checks the product too** (1a): `POST /orders/{id}/confirm` calls Product Service, and a removed product rejects the order the same way. A remote call of up to 5 s on confirm, accepted for consistency.
- **Response: 409** (2a), "Product N is no longer available; the order has been rejected". `GET` shows `REJECTED` and the reason.
- **Reason format** (3a): a stable code plus a message, e.g. `PRODUCT_REMOVED: Product 7 is no longer available`. The same format for create's reasons (`PRODUCT_UNAVAILABLE`, `INSUFFICIENT_STOCK`).
- `OrderResponse` gains `failureReason`. ADR-0016's rules table and ADR-0015's status model (an existing order can end `REJECTED`, still terminal) are updated with it.
- Unchanged: Product Service down → 503, nothing written; not enough stock on `PUT` → 409, the order stays `PENDING`.

From `tx-order-update` stage 4 (2026-11-28):
- `status_changed_at` already exists (V3, with an index on `(status, status_changed_at)`); this task's migration doesn't add it again.
- No request sets status any more (ADR-0016): `PUT` takes the quantity only, confirm / cancel are conditional updates. The `tx-order-update` dependency is met once its PR merges.
- **Review finding (to do here):** `Order.onCreate` (`@PrePersist`) sets `statusChangedAt` with `Instant.now()`, while transitions use the `Clock` bean. The stuck-`CREATING` check (older than 1 minute) is measured from that creation time, so set it from the `Clock` when `create` is rewritten.

From the PR #12 reviews (2026-11-28, `java-scoped-code-review` + `spring-api-security-review` on `diff 12`):
- **Clock in tests:** `OrderStatusTransitionsTest.statusChangedAt_isSetOnCreateAndOnEachTransition` asserts `isAfterOrEqualTo` with the real clock, so it passes even if a transition doesn't set `statusChangedAt`. `cancel_confirmedOutsideWindow_returns409` backdates with Postgres `now()` while the app uses the JVM `Clock`. Fix both with a controllable `Clock` bean in the integration tests and strict assertions, together with the `onCreate` → `Clock` fix above.
- **One transition helper:** `update`, `confirm` and `cancel` repeat "conditional update → re-read → refuse unless already there" (Duplicated Code → Extract Function). `REJECTED` here would add a fourth copy, so extract the helper first.
- **Reply checks cover `update` too:** finding #22 now names `update` as a second caller trusting `stock` (T38). If #22's reply validation lands here, put it where the reply is read, so `create` and `update` both get it.
- **Security tests for the actions:** add `confirm_userRoleButNoScope_returns403` and `cancel_writeScopeButNoUserRole_returns403` to `OrderControllerSecurityTest` (today only the read-scope and no-token refusals are tested).

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2026-11-08 | created | Part of the #30 breakdown, one task per method. Start with `/task-workflow tx-order-create` |
| analysis | 2026-11-29 | done, awaiting approval | `analysis.md`: Option A (CREATING first, three short repository calls), three commits (transition helper → create rewrite + V4 → product removed → REJECTED). 7 decisions open. Reproduction (pool of 1, latched Product mock, parallel `GET /orders` → 503 today) written as stage 3's failing test; not run, Docker was down |
| analysis | 2026-11-29 | revised, awaiting approval | Fahim chose Option B: Product call first, insert a `PENDING` row only on success; failures logged, nothing written (no `CREATING`, prices stay `NOT NULL`). Revises ADR-0015 for order create (edit + re-grade). Correction noted: under A an outage leaves `FAILED` rows, not `CREATING`. 5 decisions open |
| analysis | 2026-11-29 | decisions answered | All 5 as recommended (ADR-0015 edit + re-grade, log line, bad reply 503, confirm existence only, commit 3 in scope). Awaiting go for the plan |
| analysis | 2026-11-29 | approved | |
| plan | 2026-11-29 | done, awaiting approval | `plan.md`: 3 code commits (helper → create rewrite + reply checks + Clock + V4 price CHECK → REJECTED on PUT/confirm + V5) + docs commit; ProductClientTest via MockRestServiceServer; T18 test with pool of 1 + latch |
| plan | 2026-11-29 | approved | |
| patch | 2026-11-29 | proposed diffs, awaiting review | Tests in the working tree (T18 test fails 503 today). `patch-proposed-1/2/3.diff`, pre-check 101 tests green, 0 leak warnings; production code reverted to HEAD |
| patch | 2026-11-29 | applied, commits awaiting approval | Diffs approved and applied; diff 1 alone green on the original 74 tests; all three 101 green |
| patch | 2026-11-29 | approved, merged | 3 commits `633e8cf`, `67931e6`, `6d3560d`; PR #16 merged (`11e2351`) on request, before stage 4. Next: stage 4 (review, ADR-0015 edit + re-grade, threat model, findings) in a docs PR |
| close | 2026-11-29 | docs written, awaiting approval | Review: 4 findings → #36, #37, #38 + #35 note. ADR-0015 revised (B2), ADR-0016 updated, T18 Verified, T38 control, T16/#03 note, #2 + #22 Done. Open: ADR re-grade, commits |
| close | 2026-11-29 | approved | ADR re-grade skipped (Fahim) |
| drill | 2026-11-29 | skipped | Fahim |
