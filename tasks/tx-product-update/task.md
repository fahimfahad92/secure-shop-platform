# #30: ProductService.update without a transaction

| | |
|---|---|
| Reference | secure-shop finding #30 |
| Source | `secure-shop-platform/.review/best-practice-findings/README.md` → #30 |
| Target repo | `D:/Rnd Projects/secure-shop-platform` |
| Target branch | `review-findings` |
| Where | `backend/product-service/src/main/java/com/fahim/productservice/service/ProductService.java:41` |
| Depends on | tx-00-adr-no-transactional |
| Related | #8 (optimistic locking), #16 (admin-only test) |
| Stage | not started |
| Created | 2026-11-08 |

## Task

`update` (`backend/product-service/src/main/java/com/fahim/productservice/service/ProductService.java:41`) runs in the class-level transaction: read, change, save. Keep an explicit `save()`; lost updates need #8, not a transaction.

Added 2027-01-01 (`tx-99` part 1): in the same commit, delete `ProductService.update(Long, UpdateProductRequest)` from `STILL_TRANSACTIONAL` in `product-service`'s `TransactionalBanTest`. The test fails until the line is gone.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2026-11-08 | created | Part of the #30 breakdown, one task per method. Start with `/task-workflow tx-product-update` |
