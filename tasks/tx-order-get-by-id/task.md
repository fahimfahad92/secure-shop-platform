# #30: OrderService.getById without a transaction

| | |
|---|---|
| Reference | secure-shop finding #30 |
| Source | `secure-shop-platform/.review/best-practice-findings/README.md` → #30 |
| Target repo | `D:/Rnd Projects/secure-shop-platform` |
| Target branch | `review-findings` |
| Where | `backend/order-service/src/main/java/com/fahim/orderservice/service/OrderService.java:54` |
| Depends on | tx-00-adr-no-transactional |
| Related | ADR-0004 (owner-scoped lookup), #21 |
| Stage | not started |
| Created | 2026-11-08 |

## Task

`getById` (`backend/order-service/src/main/java/com/fahim/orderservice/service/OrderService.java:54`) is `@Transactional(readOnly = true)` over `findByIdAndUserSub`. Remove the annotation; keep the owner-scoped `404`.

ADR-0015 (2026-11-22) has no exception, `readOnly` included: the annotation is removed with no replacement. The repository call runs in its own `readOnly` transaction; reads that must agree use one query (join or fetch join).

Added 2027-01-01 (`tx-99` part 1): in the same commit, delete `OrderService.getById(String, Long)` from `STILL_TRANSACTIONAL` in `order-service`'s `TransactionalBanTest`. The test fails until the line is gone.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2026-11-08 | created | Part of the #30 breakdown, one task per method. Start with `/task-workflow tx-order-get-by-id` |
