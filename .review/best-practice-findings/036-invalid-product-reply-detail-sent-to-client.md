# 36 — An invalid Product reply's detail is sent to the client

| | |
|---|---|
| Status | Open |
| Severity | MINOR |
| Rule | SB-API-03 |
| Service | order-service |

**Where:** `backend/order-service/src/main/java/com/fahim/orderservice/exception/InvalidProductReplyException.java` (the message). It's returned by the existing 503 handler, `GlobalExceptionHandler#handleProductServiceUnavailable`, which copies `ex.getMessage()` into the body. Found by `java-scoped-code-review diff 16` on 2026-11-29 (finding 1).

**What:** a bad Product Service reply answers `503` with, for example, `"Product Service sent an invalid reply for product 7: id 8 does not match the requested product"`. The older unavailable messages (`"Product Service returned 500 while looking up product 1"`, `"... is unreachable ..."`) already name the dependency. This one also says which field of the internal reply was wrong.

**Why it matters:** the client can't act on it; its only move is to retry later. It is internal detail beyond the "generic client error" rule from #31 (no DB detail, no stack trace; only the log level tells causes apart). Sensitivity is low, since product ids are public catalog data.

**Fix direction:**
- The 503 handler answers with one generic message for every Product failure (e.g. "Product catalog temporarily unavailable, try again later").
- The detail stays in the log, where `OrderService.logCreateFailed` already writes it at ERROR.
- Do it together with #7 (`ProblemDetail`) in step 6a, so the error shape changes once.
- Test: `createOrder_invalidProductReply_returns503AndWritesNothing` also asserts that the body doesn't contain the field name.

**Understand first:** #31's rule and its log-level split. Why an error body is a contract for the client, while the log is for developers.

**Links:** #7, #22, #31, `tasks/tx-order-create`.
