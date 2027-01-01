# #30: ProductService.delete without a transaction

| | |
|---|---|
| Reference | secure-shop finding #30 |
| Source | `secure-shop-platform/.review/best-practice-findings/README.md` → #30 |
| Target repo | `D:/Rnd Projects/secure-shop-platform` |
| Target branch | `review-findings` |
| Where | `backend/product-service/src/main/java/com/fahim/productservice/service/ProductService.java:50` |
| Depends on | tx-00-adr-no-transactional |
| Related | #22 (hard delete leaves orders.product_id dangling), ADR-0008 |
| Stage | not started |
| Created | 2026-11-08 |

## Task

`delete` (`backend/product-service/src/main/java/com/fahim/productservice/service/ProductService.java:50`) runs in the class-level transaction and hard-deletes the row. Remove the transaction; decide whether a product delete becomes a status (soft delete), which ADR-0008 lists as the cause of dangling `orders.product_id`.

Added 2027-01-01 (`tx-99` part 1): in the same commit, delete `ProductService.delete(Long)` from `STILL_TRANSACTIONAL` in `product-service`'s `TransactionalBanTest`. The test fails until the line is gone.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2026-11-08 | created | Part of the #30 breakdown, one task per method. Start with `/task-workflow tx-product-delete` |
