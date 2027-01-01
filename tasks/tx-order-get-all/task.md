# #30: OrderService.getAll without a transaction

| | |
|---|---|
| Reference | secure-shop finding #30 |
| Source | `secure-shop-platform/.review/best-practice-findings/README.md` → #30 |
| Target repo | `D:/Rnd Projects/secure-shop-platform` |
| Target branch | `review-findings` |
| Where | `backend/order-service/src/main/java/com/fahim/orderservice/service/OrderService.java:49` |
| Depends on | tx-00-adr-no-transactional |
| Related | #3 (pagination of this endpoint), #4 |
| Stage | not started |
| Created | 2026-11-08 |

## Task

`getAll` (`backend/order-service/src/main/java/com/fahim/orderservice/service/OrderService.java:49`) is `@Transactional(readOnly = true)` and returns `findByUserSub`. Remove the annotation; decide whether failed orders (from tx-order-create) appear in the list. **ADR-0015 (2026-11-22): failed orders are listed with their status.** Update 2026-11-29 (`tx-order-create`, ADR-0015 revised): a failed create writes no row, so there are no `CREATING` / `FAILED` orders. Only `REJECTED` orders (product removed, with `failureReason`) are listed among the system-owned statuses.

ADR-0015 (2026-11-22) has no exception, `readOnly` included: the annotation is removed with no replacement. The repository call runs in its own `readOnly` transaction; reads that must agree use one query (join or fetch join).

Added 2027-01-01 (`tx-99` part 1): in the same commit, delete `OrderService.getAll(String)` from `STILL_TRANSACTIONAL` in `order-service`'s `TransactionalBanTest`. The test fails until the line is gone.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2026-11-08 | created | Part of the #30 breakdown, one task per method. Start with `/task-workflow tx-order-get-all` |
