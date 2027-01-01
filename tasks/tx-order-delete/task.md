# #30: OrderService.delete without a transaction

| | |
|---|---|
| Reference | secure-shop finding #30 |
| Source | `secure-shop-platform/.review/best-practice-findings/README.md` → #30 |
| Target repo | `D:/Rnd Projects/secure-shop-platform` |
| Target branch | `review-findings` |
| Where | `backend/order-service/src/main/java/com/fahim/orderservice/service/OrderService.java:68` |
| Depends on | tx-00-adr-no-transactional |
| Related | ADR-0004 |
| Stage | not started |
| Created | 2026-11-08 |

## Task

`delete` (`backend/order-service/src/main/java/com/fahim/orderservice/service/OrderService.java:68`) runs in the class-level transaction: owner-scoped lookup, then delete. Remove the transaction; decide whether a delete becomes a status (`CANCELLED`) or stays a hard delete, and what a failure leaves behind.

Note from `tx-order-update` analysis (2026-11-22): with `POST /orders/{id}/cancel` planned, `DELETE` erases the history ADR-0015 keeps. Decide here whether `DELETE` stays, becomes admin-only, or goes.

Added 2027-01-01 (`tx-99` part 1): in the same commit, delete `OrderService.delete(String, Long)` from `STILL_TRANSACTIONAL` in `order-service`'s `TransactionalBanTest`. The test fails until the line is gone.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2026-11-08 | created | Part of the #30 breakdown, one task per method. Start with `/task-workflow tx-order-delete` |
