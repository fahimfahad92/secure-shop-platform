# #30: ProductService.getById without a transaction

| | |
|---|---|
| Reference | secure-shop finding #30 |
| Source | `secure-shop-platform/.review/best-practice-findings/README.md` → #30 |
| Target repo | `D:/Rnd Projects/secure-shop-platform` |
| Target branch | `review-findings` |
| Where | `backend/product-service/src/main/java/com/fahim/productservice/service/ProductService.java:37` |
| Depends on | tx-00-adr-no-transactional |
| Related | ADR-0009 (Order Service calls this endpoint) |
| Stage | not started |
| Created | 2026-11-08 |

## Task

`getById` (`backend/product-service/src/main/java/com/fahim/productservice/service/ProductService.java:37`) is `@Transactional(readOnly = true)`. Remove the annotation. Order Service reads this endpoint for prices.

ADR-0015 (2026-11-22) has no exception, `readOnly` included: the annotation is removed with no replacement. The repository call runs in its own `readOnly` transaction; reads that must agree use one query (join or fetch join).

Added 2027-01-01 (`tx-99` part 1): in the same commit, delete `ProductService.getById(Long)` from `STILL_TRANSACTIONAL` in `product-service`'s `TransactionalBanTest`. The test fails until the line is gone.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2026-11-08 | created | Part of the #30 breakdown, one task per method. Start with `/task-workflow tx-product-get-by-id` |
