# #30: ProductService.create without a transaction

| | |
|---|---|
| Reference | secure-shop finding #30 |
| Source | `secure-shop-platform/.review/best-practice-findings/README.md` → #30 |
| Target repo | `D:/Rnd Projects/secure-shop-platform` |
| Target branch | `review-findings` |
| Where | `backend/product-service/src/main/java/com/fahim/productservice/service/ProductService.java:22` |
| Depends on | tx-00-adr-no-transactional |
| Related | ADR-0005 |
| Stage | not started |
| Created | 2026-11-08 |

## Task

`create` (`backend/product-service/src/main/java/com/fahim/productservice/service/ProductService.java:22`) runs in the class-level transaction; a single insert. Remove it; decide what a failed create records (a single insert either happens or not, so likely a log line only).

Added 2027-01-01 (`tx-99` part 1): in the same commit, delete `ProductService.create(CreateProductRequest)` from `STILL_TRANSACTIONAL` in `product-service`'s `TransactionalBanTest`. The test fails until the line is gone.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2026-11-08 | created | Part of the #30 breakdown, one task per method. Start with `/task-workflow tx-product-create` |
